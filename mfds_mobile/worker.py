"""Normalize exact MFDS registry and composition records for the mobile API."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlencode
from .transport import build_opener



from .mfds_live import BASE, CODE, MAX_BYTES, PAGE_SIZE, MFDSUnavailable, NoRedirect, active_strengths, normalized
from .mfds_public import search as public_search
from .mfds_public_detail import _basis, _compact_basis, load_detail
from .mfds_label_summary import label_points
from .excipients import known_material, material_key, search_excipients
from .barcodes import canonical_barcode, search_barcode
from .search_queries import (
    ACTIVE_ALIASES, BRAND_ALIASES, FORM_TITLE, Strength, alias, brand_name_matches, clean_title,
    compact_korean_name, magnitude, normalize_search, numeric, parse_query, title_matches,
)


DETAIL = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq='
PUBLIC_SOURCE = 'MFDS · 의약품안전나라'
KEYED_SOURCE = 'MFDS · 품목허가정보 API'
MAX_STRENGTH_DETAILS = 5
MAX_REGISTRY_PAGE = 999
FORMS = {
    'TABLET': ('Tablet', '정제', 'tablet'),
    'CAPSULE': ('Capsule', '캡슐', 'capsule'),
    'INJECTION VIAL': ('Injection vial', '바이알 주사제', 'vial'),
    'INJECTION PEN': ('Prefilled injection pen', '프리필드펜 주사제', 'neutral'),
    'ORAL LIQUID': ('Oral liquid', '경구용 액제', 'neutral'),
    'ORAL SUSPENSION': ('Oral suspension', '경구용 현탁액', 'neutral'),
    'INTRAVENOUS SOLUTION': ('Intravenous solution', '정맥주사용 용액', 'neutral'),
    'OPHTHALMIC DROPS': ('Eye drops', '점안액', 'neutral'),
    'TOPICAL CREAM': ('Topical cream', '외용 크림제', 'neutral'),
    'TOPICAL OINTMENT': ('Topical ointment', '외용 연고제', 'neutral'),
    'DRY SYRUP': ('Dry syrup', '건조시럽제', 'neutral'),
}
ANCHORS = {'scroll_03', 'scroll_04', 'scroll_05', 'scroll_99'}
API_ROSTER_ROW = re.compile(r'\[[A-Za-z0-9]+\]\s*([^|]+)')
VIAL_NAME_EN = re.compile(r'\bvial\s+(?:inj\.?|injection)\b', re.I)
VIAL_NAME_KO = re.compile(r'바이알주(?:사제?)?(?=\s|\(|$)')


def localized(en, ko=None):
    return {'en': en, 'ko': en if ko is None else ko}


def cleaned(value):
    return ' '.join(value.split()) if isinstance(value, str) else ''


def keyed_search(query, key, page):
    """Read the official authorized finished-drug API; credentials stay in this request."""
    exact = CODE.fullmatch(query) is not None
    field = 'item_seq' if exact else 'item_name'
    params = {'serviceKey': unquote(key), field: query, 'type': 'json',
              'pageNo': page, 'numOfRows': PAGE_SIZE}
    try:
        with build_opener(NoRedirect()).open(f'{BASE}?{urlencode(params)}', timeout=5) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError()
        result = json.loads(raw)
        status = str(result['header']['resultCode'])
        if status == '03':
            return [], False
        if status not in {'0', '00'}:
            raise ValueError()
        body = result['body']
        rows = body.get('items') or []
        total = int(body['totalCount'])
        if not isinstance(rows, list) or len(rows) > PAGE_SIZE or total < 0:
            raise ValueError()
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        raise MFDSUnavailable('MFDS credentialed lookup unavailable') from None

    by_code, conflicts = {}, set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        code, name, maker = (cleaned(str(row.get(field) or ''))
                             for field in ('ITEM_SEQ', 'ITEM_NAME', 'ENTP_NAME'))
        if not CODE.fullmatch(code) or not name or not maker:
            continue
        if row.get('CANCEL_NAME') != '정상' or row.get('CANCEL_DATE'):
            continue
        if (exact and code != query) or (not exact and normalized(query) not in normalized(name)):
            continue
        record = {field: row[field] for field in ('MATERIAL_NAME', 'MAIN_ITEM_INGR', 'ITEM_ENG_NAME')
                  if isinstance(row.get(field), str)}
        record.update(ITEM_SEQ=code, ITEM_NAME=name, ENTP_NAME=maker)
        match = cleaned(record.get('MAIN_ITEM_INGR'))
        if match and all(API_ROSTER_ROW.fullmatch(entry) for entry in match.split('|')):
            record['ACTIVE_NAMES'] = tuple(dict.fromkeys(
                cleaned(entry) for entry in API_ROSTER_ROW.findall(match) if cleaned(entry)
            ))
        if code in by_code and record != by_code[code]:
            conflicts.add(code)
        by_code[code] = record
    return [row for code, row in by_code.items() if code not in conflicts], total > page * PAGE_SIZE


def candidate(row, source=PUBLIC_SOURCE):
    code = row['ITEM_SEQ']
    ko = row['ITEM_NAME']
    english_name = cleaned(row.get('ITEM_ENG_NAME'))
    result = {
        'id': code, 'market': 'KR', 'name': localized(english_name or ko, ko),
        'maker': row['ENTP_NAME'], 'activeNames': list(row.get('ACTIVE_NAMES', ())),
        'sourceName': source, 'sourceUrl': DETAIL + code,
    }
    if row.get('ACTIVE_MATCH_KIND') in {'exact', 'related'}:
        result['match'] = row['ACTIVE_MATCH_KIND']
        result['matchedActiveNames'] = list(row.get('MATCHED_ACTIVE', ()))
    if row.get('MATCHED_EXCIPIENTS'):
        result['matchedExcipientNames'] = row['MATCHED_EXCIPIENTS']
        result['ingredientSourceUrl'] = result['sourceUrl'] + '#scroll_02'
    if row.get('INDEX_AS_OF'):
        result['indexedOn'] = row['INDEX_AS_OF']
    return result


def registry_search(query, name_type, page, key):
    keyed_supported = key and (CODE.fullmatch(query) or (name_type != 'generic' and re.search('[가-힣]', query)))
    prefer_keyed = keyed_supported and (CODE.fullmatch(query) or name_type == 'brand')
    if prefer_keyed:
        try:
            rows, more = keyed_search(query, key, page)
            if rows or more:
                return [candidate(row, KEYED_SOURCE) for row in rows], more
        except MFDSUnavailable:
            pass
    if keyed_supported and not prefer_keyed:
        with ThreadPoolExecutor(max_workers=1) as executor:
            keyed = executor.submit(keyed_search, query, key, page)
            try:
                rows, more = public_search(query, name_type=name_type, page=page)
            except MFDSUnavailable:
                fallback, more = keyed.result()
                return [candidate(row, KEYED_SOURCE) for row in fallback], more
            try:
                extra, _ = keyed.result()
            except MFDSUnavailable:
                extra = []
        # Page orders differ. Keep the public page and enrich only matching identities.
        by_code = {row['ITEM_SEQ']: row for row in extra}
        for row in rows:
            same = by_code.get(row['ITEM_SEQ'])
            if same and same.get('ITEM_ENG_NAME') and not row.get('ITEM_ENG_NAME') and all(
                normalized(same[field]) == normalized(row[field]) for field in ('ITEM_NAME', 'ENTP_NAME')
            ):
                row['ITEM_ENG_NAME'] = same['ITEM_ENG_NAME']
    else:
        rows, more = public_search(query, name_type=name_type, page=page)
    return [candidate(row) for row in rows], more


def registry_lookup(term, branch, page, key):
    rows, more = registry_search(term, branch, page, key)
    compact = compact_korean_name(term)
    if not rows and not more and compact != term:
        return registry_search(compact, branch, page, key)
    return rows, more


def verify_declared_strength(candidate, parsed):
    try:
        detail = load_detail(candidate['id'], 'ko')
    except MFDSUnavailable:
        return None
    if (normalized(detail['name']) != normalized(candidate['name']['ko'])
            or normalized(detail['maker']) != normalized(candidate['maker'])):
        return None
    declared = detail['actives']
    registered_names = {material_key(name) for name in candidate['activeNames']}
    if not declared or {material_key(item['name']) for item in declared} != registered_names:
        return None
    # An exact registry match identifies a chemical name, not a product-title
    # number. For a combination product, resolve that same named ingredient
    # through reviewed bilingual names before looking at its own declarations.
    targets = {material_key(name)
               for term in (parsed.name, *candidate.get('matchedActiveNames', ()))
               for name in (known_material(term) or (term,))}
    matching = [item for item in declared if material_key(item['name']) in targets]
    if not matching and len(declared) == 1 and candidate.get('match') == 'exact':
        matching = declared
    if len(matching) != 1:
        return None
    active = matching[0]
    if parsed.form:
        known_form = {'TABLET': 'tablet', 'CAPSULE': 'capsule', 'INJECTION VIAL': 'injection',
                      'INJECTION PEN': 'injection', 'INTRAVENOUS SOLUTION': 'injection'}.get(detail.get('form'))
        if known_form and known_form != parsed.form:
            return []
        if not known_form and not any(FORM_TITLE[parsed.form].search(clean_title(title))
                                      for title in candidate['name'].values()):
            return None
    declarations = normalize_ingredient(active, 'active', candidate['sourceUrl']).get('declarations', ())
    if not declarations:
        return None
    requested = parsed.strength
    matches = []
    verified_amount = unresolved_basis = False
    for item in declarations:
        try:
            amount = magnitude(item['amount'], item['unit'])
        except (KeyError, ArithmeticError):
            continue
        verified_amount = True
        if (amount,) != requested.amounts:
            continue
        if requested.basis:
            count, unit, _ = _basis(item['basis'], 'ko')
            if not count:
                unresolved_basis = True
                continue
            if (numeric(count), unit) != requested.basis:
                continue
        matches.append(item)
    return matches if matches or (verified_amount and not unresolved_basis) else None


def filter_active_strengths(rows, parsed, strength_check):
    if len(parsed.strength.amounts) != 1:
        return []
    eligible = [row for row in rows if row.get('activeNames') and row.get('matchedActiveNames')]
    exact = [row for row in eligible if row['match'] == 'exact']
    # Related salts/hydrates stay useful in an unqualified name search. A title
    # strength is not evidence of the requested chemical's declared quantity.
    matched = {}
    checks = sorted(exact, key=lambda row: not title_matches(row, parsed))[:MAX_STRENGTH_DETAILS]
    unverified = len(eligible) - len(checks)
    if checks:
        with ThreadPoolExecutor(max_workers=MAX_STRENGTH_DETAILS) as executor:
            found = executor.map(verify_declared_strength, checks, [parsed] * len(checks))
            for row, declarations in zip(checks, found):
                if declarations is None:
                    unverified += 1
                elif declarations:
                    matched[row['id']] = {**row, 'matchedStrengthDeclarations': declarations}
    if strength_check is not None:
        strength_check['unverifiedCount'] = unverified
    return [matched[row['id']] for row in eligible if row['id'] in matched]


def search_branch(parsed, branch, page, key, strength_check=None):
    term = alias(BRAND_ALIASES if branch == 'brand' else ACTIVE_ALIASES, parsed.name)
    if branch == 'generic' and parsed.strength is not None and not isinstance(parsed.strength, Strength):
        return [], False
    rows, more = registry_lookup(term, branch, page, key)
    if parsed.strength is None:
        return rows, more
    if branch == 'brand':
        rows = [row for row in rows if brand_name_matches(row, term)]
        return [row for row in rows if title_matches(row, parsed)], more
    return filter_active_strengths(rows, parsed, strength_check), more


def merge_search_rows(products, ingredients):
    rows = {row['id']: row for row in products}
    for active in ingredients:
        product = rows.get(active['id'])
        if product is None:
            rows[active['id']] = active
        elif all(normalized(left) == normalized(right) for left, right in (
            (product['name']['ko'], active['name']['ko']), (product['maker'], active['maker']),
        )):
            rows[active['id']] = active
        else:
            del rows[active['id']]
    return list(rows.values())


def registered_active_search(query, page, key, known=None):
    """Search the entered spelling and one reviewed canonical spelling, if different."""
    names = known or (query,)
    term = names[0] if re.search('[가-힣]', query) else names[1] if len(names) > 1 else query
    if material_key(normalize_search(term)) == material_key(normalize_search(query)):
        return registry_lookup(query, 'generic', page, key)
    # Retain identities registered under the entered alias as well as those
    # found under its reviewed canonical name. Never infer another synonym.
    with ThreadPoolExecutor(max_workers=1) as executor:
        entered = executor.submit(registry_lookup, query, 'generic', page, key)
        canonical, canonical_more = registry_lookup(term, 'generic', page, key)
        original, original_more = entered.result()
    return merge_search_rows(original, canonical), original_more or canonical_more


def literal_active_search(query, page, key, known=None):
    """Keep concentrations and grades that belong to a complete registered name."""
    names = known or (query,)
    targets = {material_key(normalize_search(name)) for name in names}
    rows, more = registered_active_search(query, page, key, known)
    # A dose query must not bypass declared-amount verification merely because
    # an upstream search returns a loose match for its full text. Preserve '%'
    # and other name punctuation when checking whole registered ingredient names.
    return [row for row in rows if row.get('match') == 'exact' and any(
        material_key(normalize_search(name)) in targets for name in row.get('matchedActiveNames', ())
    )], more


def search_active_products(query, parsed, page, key, strength_check=None, known=None):
    if parsed.strength is None:
        if known:
            return registered_active_search(query, page, key, known)
        return search_branch(parsed, 'generic', page, key, strength_check)
    if not isinstance(parsed.strength, Strength):
        return literal_active_search(query, page, key, known)
    # A number with a unit can also be part of an official material name, such
    # as a 20% solution. Search that literal name as well as the requested dose.
    with ThreadPoolExecutor(max_workers=1) as executor:
        literal = executor.submit(literal_active_search, query, page, key, known)
        doses, doses_more = search_branch(parsed, 'generic', page, key, strength_check)
        names, names_more = literal.result()
    return merge_search_rows(doses, names), doses_more or names_more


def search_products(query, name_type, page, key, strength_check=None):
    parsed = parse_query(query)
    known = known_material(query)
    if name_type == 'generic':
        return search_active_products(query, parsed, page, key, strength_check, known)
    if name_type != 'both':
        return search_branch(parsed, name_type, page, key, strength_check)
    if (parsed.strength is None and not known and alias(BRAND_ALIASES, parsed.name) == parsed.name
            and alias(ACTIVE_ALIASES, parsed.name) == parsed.name):
        return registry_lookup(parsed.name, name_type, page, key)
    with ThreadPoolExecutor(max_workers=2) as executor:
        brand = executor.submit(search_branch, parsed, 'brand', page, key)
        ingredients, ingredients_more = search_active_products(query, parsed, page, key, strength_check, known)
        products, products_more = brand.result()
    return merge_search_rows(products, ingredients), products_more or ingredients_more


def excipient_coverage(rows, unverified):
    coverage = {'kind': 'verified-label-excipients', 'unverifiedCount': unverified}
    dates = {row.get('INDEX_AS_OF') for row in rows}
    if len(dates) == 1 and (date := next(iter(dates))):
        coverage['indexedOn'] = date
    return coverage


def search_page(request, key):
    query, name_type, page = (request[field] for field in ('query', 'nameType', 'page'))
    if request.get('source') == 'snapshot':
        from .ingredient_index import IndexUnavailable
        from .snapshot_search import search_snapshot
        try:
            rows, more, metadata = search_snapshot(query, name_type, page, request.get('product', ''),
                aliases=known_material(query) or (), path=os.environ.get('MFDS_INGREDIENT_INDEX') or None)
        except IndexUnavailable:
            raise MFDSUnavailable('MFDS snapshot is unavailable') from None
        return {'products': [candidate(row) for row in rows], 'page': page, 'hasMore': more,
                'snapshot': metadata}
    if name_type == 'excipient':
        rows, more, unverified = search_excipients(query, page, request.get('product', ''))
        return {'products': [candidate(row) for row in rows], 'page': page, 'hasMore': more,
                'coverage': excipient_coverage(rows, unverified)}
    strength_check = {}
    if name_type != 'all':
        rows, more = search_products(query, name_type, page, key, strength_check)
        result = {'products': rows, 'page': page, 'hasMore': more}
        if strength_check.get('unverifiedCount'):
            result['strengthCoverage'] = strength_check
        return result

    exact_code = bool(CODE.fullmatch(query))
    if exact_code and page > MAX_REGISTRY_PAGE:
        return {'products': [], 'page': page, 'hasMore': False}
    if not exact_code:
        # Every ingredient spelling needs both sources, even when it also
        # matches a product name, contains a concentration, or is absent from
        # the reviewed alias lists. Excipient matching uses the full query.
        # Run the lookups concurrently to retain their individual deadlines.
        with ThreadPoolExecutor(max_workers=1) as executor:
            extra = executor.submit(search_excipients, query, page)
            return search_all_page(query, page, key, exact_code, strength_check, extra)
    return search_all_page(query, page, key, exact_code, strength_check)


def search_all_page(query, page, key, exact_code, strength_check, extra_lookup=None):
    product_source_unavailable = False
    try:
        rows, more = (search_products(query, 'both', page, key, strength_check)
                      if page <= MAX_REGISTRY_PAGE else ([], False))
    except MFDSUnavailable:
        if exact_code:
            raise
        rows, more = [], False
        product_source_unavailable = True
    result = {'products': rows, 'page': page, 'hasMore': more}
    if strength_check.get('unverifiedCount'):
        result['strengthCoverage'] = strength_check
    if exact_code:
        return result
    try:
        checked = extra_lookup.result() if extra_lookup else search_excipients(query, page)
        extra, excipient_more, unverified = checked
    except MFDSUnavailable:
        if product_source_unavailable:
            raise
        result['coverage'] = {**excipient_coverage([], 0), 'sourceUnavailable': True}
        return result
    coverage = excipient_coverage(extra, unverified)
    if product_source_unavailable:
        coverage['productSourceUnavailable'] = True
    result['coverage'] = coverage
    by_id = {row['id']: row for row in rows}
    for raw in extra:
        excipient = candidate(raw)
        existing = by_id.get(excipient['id'])
        if existing is None:
            by_id[excipient['id']] = excipient
        elif (normalized(existing['name']['ko']) == normalized(excipient['name']['ko'])
                and normalized(existing['maker']) == normalized(excipient['maker'])):
            existing['matchedExcipientNames'] = excipient['matchedExcipientNames']
            existing['ingredientSourceUrl'] = excipient['ingredientSourceUrl']
            if 'indexedOn' in excipient:
                existing['indexedOn'] = excipient['indexedOn']
        else:
            coverage['unverifiedCount'] += 1
    result.update(products=list(by_id.values()), hasMore=more or excipient_more)
    return result


def exact_candidate(code, key):
    """Distinguish confirmed absence from an upstream error, preferring public names."""
    failed = False
    try:
        rows, _ = public_search(code, page=1)
        if len(rows) == 1:
            return rows[0], PUBLIC_SOURCE
    except MFDSUnavailable:
        failed = True
    if key:
        try:
            rows, _ = keyed_search(code, key, 1)
            if len(rows) == 1:
                return rows[0], KEYED_SOURCE
            failed = False  # A successful exact lookup can confirm no current product.
        except MFDSUnavailable:
            pass
    if failed:
        raise MFDSUnavailable('MFDS item identity lookup unavailable')
    return None, PUBLIC_SOURCE


def amount_text(value, unit, en_basis, ko_basis):
    return localized(f'{value} {unit} {en_basis}', f'{ko_basis} {value} {unit}')


def declared_basis(row):
    basis = row['basis']
    ko = row.get('display_basis')
    if ko:
        en = 'per mL' if row.get('source_anchor') == 'scroll_05' and basis == '1 mL' else _compact_basis(basis, 'en')
        return en or f'({basis})', ko
    if row['unit'] == 'vol%' and basis == '부피 기준':
        return '(by volume)', '(부피 기준)'
    return f'({basis})', f'({basis})'


def normalize_ingredient(item, kind, url):
    name = item['name']
    ingredient = {'name': localized(name), 'kind': kind, 'amount': None,
                  'sourceUrl': f'{url}#scroll_02',
                  'amountStatus': item.get('amount_status', 'unavailable')}
    rows = item.get('declared_strengths', ())
    if rows:
        statements, amounts, notes = [], [], []
        for row in rows:
            en_basis, ko_basis = declared_basis(row)
            amounts.append(amount_text(row['amount'], row['unit'], en_basis, ko_basis))
            evidence = {key: row[key] for key in ('amount', 'unit', 'basis', 'equivalent', 'note')}
            anchor = row.get('source_anchor')
            evidence['sourceUrl'] = f'{url}#{anchor}' if anchor in ANCHORS else ingredient['sourceUrl']
            if row.get('source_text'):
                evidence['sourceText'] = row['source_text']
            statements.append(evidence)
            note = ' · '.join(filter(None, [row['equivalent'], row['note'], row.get('source_text', '')]))
            if note:
                notes.append(note)
        ingredient['amount'] = {lang: '\n'.join(amount[lang] for amount in amounts) for lang in ('en', 'ko')}
        ingredient['amountStatus'] = 'confirmed'
        ingredient['declarations'] = statements
        if notes:
            ingredient['note'] = localized('\n'.join(notes))
        if len({statement['sourceUrl'] for statement in statements}) == 1:
            ingredient['sourceUrl'] = statements[0]['sourceUrl']
        return ingredient

    quantity = item.get('quantity', {})
    amount = quantity.get('numerator', {})
    basis = quantity.get('denominator', {})
    value, unit, count, measure = (amount.get('value'), amount.get('unit'), basis.get('value'), basis.get('unit'))
    if value and unit and count and measure:
        en_measure = {'정': 'tablet', '캡슐': 'capsule'}.get(measure, measure)
        en_basis = f'per {en_measure}' if count == '1' else f'per {count} {en_measure}'
        ko_basis = f'{count}{measure}당' if measure in {'정', '캡슐'} else f'{count} {measure}당'
        ingredient['amount'] = amount_text(value, unit, en_basis, ko_basis)
        ingredient['amountStatus'] = 'confirmed'
        ingredient['declarations'] = [{'amount': value, 'unit': unit, 'basis': ko_basis,
                                      'equivalent': '', 'note': '', 'sourceUrl': ingredient['sourceUrl']}]
    elif value and unit:
        ingredient['amount'] = localized(f'{value} {unit} (basis not disclosed)', f'{value} {unit} (표시 기준 미공개)')
        ingredient['amountStatus'] = 'confirmed'
    return ingredient


def product_from_detail(detail, exact):
    code, name, maker = (detail[key] for key in ('item_code', 'name', 'maker'))
    url = DETAIL + code
    en_name = ''
    if exact and normalized(exact['ITEM_NAME']) == normalized(name) and normalized(exact['ENTP_NAME']) == normalized(maker):
        en_name = cleaned(exact.get('ITEM_ENG_NAME'))
    form = detail['form']
    if not form and (VIAL_NAME_EN.search(en_name) or VIAL_NAME_KO.search(name)):
        form = 'INJECTION VIAL'
    form_en, form_ko, art = FORMS.get(form, ('Form unverified', '제형 미확인', 'neutral'))
    ingredients = [normalize_ingredient(item, kind, url)
                   for kind, items in (('active', detail['actives']), ('excipient', detail['excipients']))
                   for item in items]
    if len(detail['actives']) == 1 and ingredients[0]['amount'] and len(ingredients[0].get('declarations', ())) == 1:
        strength = ingredients[0]['amount']
    elif any(ingredient['amount'] for ingredient in ingredients if ingredient['kind'] == 'active'):
        strength = localized('See labeled amounts', '허가 함량 확인')
    else:
        strength = localized('Active strength unverified', '주성분 함량 미확인')
    product = {
        'id': code, 'market': 'KR', 'name': localized(en_name or name, name), 'maker': maker,
        'form': localized(form_en, form_ko), 'strength': strength, 'art': art, 'terms': [],
        'sourceName': PUBLIC_SOURCE, 'sourceUrl': url, 'ingredients': ingredients, 'labelStatus': 'verified',
    }
    add_label_content(product, detail.get('label_sections', ()))
    return product


def add_label_content(product, sections):
    for section in sections:
        if section['kind'] != 'indications' or section['anchor'] != 'scroll_03':
            continue
        text = '\n'.join(dict.fromkeys(block['text'] for block in section['blocks'] if block['text']))
        if text:
            product['indication'] = localized(text[:599].rstrip() + '…' if len(text) > 600 else text)
            product['indicationSourceUrl'] = product['sourceUrl'] + '#scroll_03'
            if len(text) > 600:
                product['indicationExcerpt'] = True
            break

    en_points, ko_points = (label_points(sections, lang) for lang in ('en', 'ko'))
    summaries = []
    for kind in ('food', 'adverse', 'precautions'):
        for en, ko in zip(en_points[kind], ko_points[kind]):
            if en['text'] != ko['text'] or en['anchor'] != ko['anchor'] or en['anchor'] not in ANCHORS:
                continue
            heading = en.get('heading') or en.get('title') or ''
            block_id = hashlib.sha256((str(heading) + '\n' + en['text']).encode('utf-8')).hexdigest()[:16]
            summaries.append({
                'kind': 'precaution' if kind == 'precautions' else kind,
                'text': localized(en['summary'] or en['text'], ko['summary'] or ko['text']),
                'sourceText': en['text'],
                'sectionTitle': heading,
                'sectionId': f"{en['anchor']}-{block_id}",
                'sourceUrl': f"{product['sourceUrl']}#{en['anchor']}",
            })
    if summaries:
        product['summaries'] = summaries


def partial_product(row, source, key):
    product = candidate(row, source)
    code, url = product['id'], product['sourceUrl']
    api_row = row if source == KEYED_SOURCE else None
    if key and api_row is None:
        try:
            candidates, _ = keyed_search(code, key, 1)
            if len(candidates) == 1 and all(normalized(candidates[0][field]) == normalized(row[field])
                                            for field in ('ITEM_NAME', 'ENTP_NAME')):
                api_row = candidates[0]
        except MFDSUnavailable:
            pass
    ingredients = []
    if api_row:
        if strengths := active_strengths(api_row, 'ko'):
            ingredients = [normalize_ingredient(item, 'active', url) for item in strengths]
        product['sourceName'] = KEYED_SOURCE
    if not ingredients:
        ingredients = [{'name': localized(name), 'kind': 'active', 'amount': None, 'sourceUrl': url,
                        'amountStatus': 'unavailable'}
                       for name in product['activeNames']]
    return {**product, 'form': localized('Form unverified', '제형 미확인'),
            'strength': localized('Partial MFDS record', '식약처 조회 정보 일부'), 'art': 'neutral',
            'terms': [], 'ingredients': ingredients, 'labelStatus': 'partial'}


def snapshot_identity(code):
    """Read optional name enrichment without another remote identity request."""
    from contextlib import closing
    import sqlite3
    try:
        from .ingredient_index import IndexUnavailable, open_index
    except ImportError:
        return None
    try:
        path = os.environ.get('MFDS_INGREDIENT_INDEX', '').strip() or None
        with closing(open_index(path)) as database:
            row = database.execute('SELECT code, name, english_name, company FROM products WHERE code = ?',
                                   (code,)).fetchone()
        return {'ITEM_SEQ': row['code'], 'ITEM_NAME': row['name'], 'ITEM_ENG_NAME': row['english_name'],
                'ENTP_NAME': row['company']} if row else None
    except (IndexUnavailable, OSError, sqlite3.Error):
        return None


def get_product(code, key):
    try:
        # load_detail verifies the exact code, official URL and product identity.
        # A second registry lookup is only necessary when that detail is absent.
        detail = load_detail(code, 'ko')
    except MFDSUnavailable:
        row, source = exact_candidate(code, key)
        return partial_product(row, source, key) if row else None
    return product_from_detail(detail, snapshot_identity(code))


def handle(request, key):
    if request['action'] == 'barcode':
        barcode = canonical_barcode(request['barcode'])
        return {'status': 200, 'body': {
            'barcode': barcode, 'products': [candidate(row) for row in search_barcode(barcode)],
        }}
    if request['action'] == 'search':
        return {'status': 200, 'body': search_page(request, key)}
    if request['action'] == 'detail':
        product = get_product(request['id'], key)
        if product is not None:
            return {'status': 200, 'body': {'product': product}}
        return {'status': 404, 'body': {'error': {'code': 'NOT_FOUND', 'message': 'No current MFDS product matched this code.'}}}
    raise ValueError('Unknown request action')


def main():
    try:
        request = json.loads(sys.stdin.read(2048))
        key = os.environ.get('MFDS_SERVICE_KEY', '').strip()
        response = handle(request, key)
    except Exception:
        response = {'status': 502, 'body': {'error': {
            'code': 'MFDS_UNAVAILABLE', 'message': 'The MFDS source could not be reached or verified.',
        }}}
    print(json.dumps(response, ensure_ascii=False))


if __name__ == '__main__':
    main()
