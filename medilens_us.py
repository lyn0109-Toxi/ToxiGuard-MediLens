"""DailyMed SPL adapter for the mobile workspace's evidence-preserving products.

Search returns labels; a label may contain several distinct NDC products. Never
choose one of those products, merge their strengths, or substitute another label.
API contract: https://dailymed.nlm.nih.gov/dailymed/webservices-help/v2/spls_api.cfm
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from uuid import UUID

from composition import SourceError, load_label, search_labels
from label_safety import safety_model
from medilens_search_names import resolve_search_name


class USUnavailable(SourceError):
    """The selected DailyMed source could not be read or identified exactly."""


class UnsupportedProductStructure(USUnavailable):
    """The SPL was read, but has no supported standalone product structure."""


class UnsupportedScopeError(ValueError):
    """DailyMed's drug-name search cannot perform an excipient-name search."""


SCOPE_NOTE = {
    'ko': 'DailyMed에 공개된 SPL 라벨을 검색합니다. 미국의 모든 허가·유통 품목을 포괄하거나 FDA 승인 여부를 판정하는 검색은 아닙니다.',
    'en': 'Searches published DailyMed SPL labels. This is not a complete U.S. approval or marketed-product database and does not establish FDA approval.',
}
EXCIPIENT_LIMITATION = {
    'ko': '미국 첨가제 검색은 지원하지 않습니다. 제품명으로 라벨을 찾고 정확한 품목을 선택한 뒤 첨가제를 확인하세요.',
    'en': 'U.S. excipient-name search is not supported. Find a product label, select the exact product, then inspect its inactive ingredients.',
}


def _localized(value):
    # Keep unreviewed English source wording in both fields; never invent a translation.
    text = str(value or '').strip()
    return {'en': text, 'ko': text}


def _setid(value):
    if not isinstance(value, str):
        raise ValueError('Enter a valid DailyMed SPL set ID.')
    try:
        parsed = str(UUID(value))
    except (ValueError, AttributeError):
        raise ValueError('Enter a valid DailyMed SPL set ID.') from None
    if value.lower() != parsed:
        raise ValueError('Enter a hyphenated DailyMed SPL set ID.')
    return parsed


def _label_url(setid):
    return 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + setid


def _integer(value):
    if isinstance(value, bool):
        raise ValueError('Invalid page metadata')
    if isinstance(value, int) and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r'\d+', value):
        return int(value)
    raise ValueError('Invalid page metadata')


def search_products(query, page=1, scope='all'):
    """Search brand/generic label names, returning explicit label candidates.

    DailyMed documents drug_name/name_type and page metadata, but no dosage
    predicate. A strength-bearing query is sent as entered, never interpreted as
    a verified strength filter. The UI can suggest searching the brand alone.
    """
    if scope == 'excipient':
        raise UnsupportedScopeError(EXCIPIENT_LIMITATION['en'])
    name_types = {'all': 'both', 'active': 'generic', 'generic': 'generic', 'brand': 'brand'}
    if scope not in name_types:
        raise ValueError('Unsupported U.S. search scope.')
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 500 or not any(c.isalnum() for c in query):
        raise ValueError('Enter a brand or generic name with 2–500 characters.')
    if type(page) is not int or not 1 <= page <= 10000:
        raise ValueError('Enter a valid page number.')
    try:
        search_name = resolve_search_name(query.strip(), market='US', scope=scope)
        if search_name['status'] in ('scope-mismatch', 'ambiguous'):
            return {'products': [], 'page': page, 'hasMore': False, 'metadata': {
                'searchName': search_name, 'searchBlocked': True,
                'scopeNote': copy.deepcopy(SCOPE_NOTE), 'searchType': name_types[scope],
                'labelCandidates': True}}
        result = search_labels(search_name['resolvedQuery'], page=page, name_type=name_types[scope])
        metadata = copy.deepcopy(result.get('metadata', {}))
        current = _integer(metadata.get('current_page', page))
        if current != page:
            raise ValueError('DailyMed returned another page')
        total_pages = _integer(metadata['total_pages']) if 'total_pages' in metadata else None
        next_page = metadata.get('next_page')
        has_more = page < total_pages if total_pages is not None else next_page not in (None, '', 'null')
        if has_more and next_page not in (None, '', 'null') and _integer(next_page) != page + 1:
            raise ValueError('DailyMed returned inconsistent pagination')
        products, seen = [], {}
        for row in result['data']:
            setid = _setid(row['setid'])
            title = str(row['title']).strip()
            if not title:
                raise ValueError('Missing DailyMed label title')
            if setid in seen:
                if seen[setid] != title:
                    raise ValueError('Conflicting DailyMed label identity')
                continue
            seen[setid] = title
            # The search resource supplies a label title, not a structured maker.
            # Preserve its final bracketed labeler wording without calling it a manufacturer.
            labeler = re.search(r'\[([^\[\]]+)\]\s*$', title)
            products.append({'id': setid, 'setid': setid, 'market': 'US', 'name': _localized(title),
                             'maker': labeler[1].strip() if labeler else '', 'makerRole': 'labeler',
                             'sourceName': 'DailyMed · SPL', 'sourceUrl': _label_url(setid),
                             'labelVersion': str(row.get('spl_version') or ''),
                             'publishedDate': str(row.get('published_date') or ''), 'isLabel': True})
        metadata.update(observedAt=datetime.now(timezone.utc).isoformat(), scopeNote=copy.deepcopy(SCOPE_NOTE),
                        sourceUrl=result.get('url', ''), searchType=name_types[scope], labelCandidates=True,
                        searchName=search_name)
        return {'products': products, 'page': page, 'hasMore': has_more, 'metadata': metadata}
    except (SourceError, ValueError, TypeError, KeyError) as exc:
        raise USUnavailable('DailyMed search could not be read or verified. Retry or open the official source.') from exc


def _scalar(value, *, zero=False):
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        number = Decimal(value.strip())
        return number.is_finite() and (number >= 0 if zero else number > 0)
    except InvalidOperation:
        return False


def _quantity_text(quantity):
    numerator = quantity.get('numerator') or {}
    denominator = quantity.get('denominator') or {}
    return f"numerator: {numerator.get('value', '')} {numerator.get('unit', '')}; denominator: {denominator.get('value', '')} {denominator.get('unit', '')}"


def _ingredient(raw, source, sections=()):
    name = str(raw.get('name') or '').strip()
    if not name:
        raise USUnavailable('A structured ingredient has no recorded name.')
    quantity = copy.deepcopy(raw.get('quantity') or {})
    numerator, denominator = quantity.get('numerator') or {}, quantity.get('denominator') or {}
    nv, nu = numerator.get('value', ''), numerator.get('unit', '')
    dv, du = denominator.get('value', ''), denominator.get('unit', '')
    basis_substance = str(raw.get('basis') or '')
    known_active_basis = not raw.get('active') or bool(basis_substance.strip())
    recorded = _scalar(nv, zero=True) and bool(nu) and _scalar(dv) and bool(du) and known_active_basis
    supplied = any(str(value).strip() for value in (nv, nu, dv, du))
    status = 'confirmed' if recorded else 'unavailable' if supplied else 'not-published'
    result = {'name': _localized(name), 'kind': 'active' if raw.get('active') else 'excipient',
              'amount': None, 'amountStatus': status, 'sourceUrl': source,
              'quantity': quantity, 'unii': raw.get('unii'), 'splClass': raw.get('class_code', ''),
              'strengthBasis': raw.get('basis'), 'activeMoieties': copy.deepcopy(raw.get('active_moieties') or []),
              'referenceSubstance': raw.get('reference_substance') or ''}
    notes = []
    if raw.get('active') and not known_active_basis:
        notes.append('The substance to which the active amount applies could not be verified from the SPL strength-basis code.')
    if raw.get('active') and basis_substance and basis_substance.casefold() != name.casefold():
        notes.append(f'Amount basis substance: {basis_substance}. This quantity is not a separate measured amount of {name}.')
    if raw.get('quantity_origin'):
        origin = raw['quantity_origin']
        result['quantityOrigin'] = copy.deepcopy(origin)
        notes.append('Amount recovered from this label’s explicit Drug Facts statement: ' + str(origin.get('title') or origin.get('code') or ''))
    if recorded:
        basis = f"{dv} {'unit' if du == '1' else du}"
        amount = f'{nv} {nu} / {basis}'
        # The structured quantity can belong to a moiety/reference substance,
        # rather than the named salt. Keep that distinction in every amount
        # display, including selection cards and wallet/compare summaries.
        if raw.get('active') and basis_substance.casefold() != name.casefold():
            amount += f' (amount basis: {basis_substance})'
        result['amount'] = _localized(amount)
        declaration = {'amount': nv, 'unit': nu, 'basis': basis,
            'equivalent': f'Amount basis substance: {basis_substance}' if basis_substance and basis_substance.casefold() != name.casefold() else '',
            'note': 'SPL structured quantity; original numerator and denominator retained.',
            'sourceUrl': source}
        origin = raw.get('quantity_origin')
        if origin:
            statements = [section['text'] for section in sections
                          if section.get('code') == origin.get('code')
                          and section.get('id', '') == origin.get('id', '')
                          and section.get('title', '') == origin.get('title', '') and section.get('text')]
            if len(statements) == 1:
                declaration['sourceText'] = statements[0]
        result['declarations'] = [declaration]
    elif supplied:
        notes.append('A complete amount and denominator could not be verified. Original SPL quantity: ' + _quantity_text(quantity))
    if notes:
        result['note'] = _localized('\n'.join(notes))
    return result


def _summaries(record, raw_product, source):
    model = safety_model(record, raw_product)
    if not model.get('available'):
        if not record.get('sections'):
            return [], []
        raise USUnavailable('The selected structured product does not belong to this label.')
    result, seen = [], set()
    groups = [('food', 'food'), ('adverse', 'adverse'), ('do_not_use', 'precaution'),
              ('interactions', 'precaution'), ('precautions', 'precaution'), ('stop_use', 'precaution')]
    for original_kind, kind in groups:
        for entry in model['groups'][original_kind]:
            text = str(entry.get('text') or '').strip()
            key = kind, entry.get('id', ''), text
            if not text or key in seen:
                continue
            seen.add(key)
            title = str(entry.get('title') or entry.get('display_name') or '').strip()
            contextual = f'{title}\n{text}' if title else text
            result.append({'kind': kind, 'text': _localized(contextual), 'sourceUrl': source,
                           'sourceText': text, 'sectionTitle': title, 'sectionCode': entry.get('code', ''),
                           'sectionId': entry.get('id', ''), 'scope': 'label-wide'})
    # Boxed warnings are not represented by label_safety.CODES; retain them explicitly.
    boxed = []
    for section in record.get('sections', []):
        if section.get('code') != '34066-1' or not str(section.get('text') or '').strip():
            continue
        text = str(section['text']).strip()
        title = str(section.get('title') or 'BOXED WARNING').strip()
        entry = {'kind': 'precaution', 'text': _localized(f'{title}\n{text}'), 'sourceUrl': source,
                 'sourceText': text, 'sectionTitle': title, 'sectionCode': '34066-1',
                 'sectionId': section.get('id', ''), 'scope': 'label-wide', 'boxedWarning': True}
        boxed.append(entry)
    return boxed + result, boxed


def _product_id(setid, raw):
    ndc = str(raw.get('ndc') or '').strip()
    if ndc and re.fullmatch(r'\d{4,5}-\d{3,4}', ndc):
        return f'{setid}:{ndc}', ndc, 'product NDC'
    # No index-based IDs: product ordering can change between label versions.
    # Without a product NDC, use a labeled fingerprint, not an invented NDC.
    identity = {key: raw.get(key) for key in ('name', 'generic', 'form', 'routes', 'manufacturer')}
    fields = ('name', 'unii', 'class_code', 'active', 'basis', 'quantity', 'active_moieties', 'reference_substance')
    identity['ingredients'] = sorted(({key: item.get(key) for key in fields} for item in raw.get('ingredients', [])),
                                     key=lambda value: json.dumps(value, ensure_ascii=False, sort_keys=True))
    digest = hashlib.sha256(json.dumps(identity, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]
    return f'{setid}:record-{digest}', '', 'structured-record fingerprint; no product NDC verified'


def product_from_record(record, index):
    """Convert one exact structured product from an already retrieved SPL."""
    try:
        setid = _setid(record['setid'])
        if type(index) is not int or not 0 <= index < len(record['products']):
            raise ValueError('Invalid structured product selection')
        raw = record['products'][index]
        source = _label_url(setid)
        identity, ndc, identity_basis = _product_id(setid, raw)
        ingredients = [_ingredient(item, source, record.get('sections', ())) for item in raw['ingredients']]
        if not ingredients or not any(item['kind'] == 'active' for item in ingredients):
            raise USUnavailable('No supported structured active ingredient record was found.')
        original_form = str(raw.get('form') or '').strip()
        routes = [str(route).strip() for route in raw.get('routes', []) if str(route).strip()]
        form = ' · '.join(filter(None, [original_form, ', '.join(routes)])) or 'Form unverified'
        active = [item for item in ingredients if item['kind'] == 'active']
        strength = ' + '.join(f"{item['name']['en']}: {item['amount']['en'] if item['amount'] else 'amount not published' if item['amountStatus'] == 'not-published' else 'amount not verified'}" for item in active)
        summaries, boxed = _summaries(record, raw, source)
        result = {'id': identity, 'setid': setid, 'market': 'US', 'name': _localized(raw.get('name') or raw.get('generic') or record.get('title')),
                  'form': _localized(form), 'strength': _localized(strength),
                  'art': 'capsule' if 'CAPSULE' in original_form.upper() else 'tablet' if 'TABLET' in original_form.upper() else 'vial' if 'VIAL' in original_form.upper() else 'neutral',
                  'terms': [str(value) for value in (raw.get('name'), raw.get('generic'), ndc) if value],
                  'sourceName': 'DailyMed · SPL' + (f" v{record['version']}" if record.get('version') else ''),
                  'sourceUrl': source, 'ingredients': ingredients, 'summaries': summaries, 'labelStatus': 'verified' if record.get('sections') else 'partial',
                  'maker': raw.get('manufacturer') or raw.get('labeler') or '',
                  'makerRole': 'manufacturer' if raw.get('manufacturer') else 'labeler',
                  'ndc': ndc, 'packageNdcs': copy.deepcopy(raw.get('package_ndcs') or []), 'identityBasis': identity_basis,
                  'sourceProductCode': str(raw.get('ndc') or ''),
                  'routes': routes, 'sourceForm': original_form, 'release': raw.get('release', 'unspecified'),
                  'labelVersion': str(record.get('version') or ''), 'labelEffectiveDate': str(record.get('effective_date') or ''),
                  'retrievedAt': str(record.get('retrieved_at') or ''), 'labelProductCount': len(record['products']),
                  'labelScope': _localized('Label-wide sections; this label contains multiple products. Confirm applicability to the selected NDC.' if len(record['products']) > 1 else 'Sections belong to this product label; original patient groups and treatment conditions remain applicable.'),
                  'scopeNote': copy.deepcopy(SCOPE_NOTE), 'boxedWarnings': boxed,
                  'inactiveNarrative': copy.deepcopy(record.get('inactive_narrative') or [])}
        # SPL indication bodies can live entirely in child sections, or begin
        # in a parent then continue with indication-specific treatment groups.
        # Keep each full source body and heading rather than only the parent's
        # preamble (which can be absent altogether).
        indications = [section for section in record.get('sections', [])
                       if (section.get('code') == '34067-9' or '34067-9' in section.get('parent_codes', []))
                       and section.get('text')]
        if indications:
            result['indication'] = _localized('\n\n'.join((str(section.get('title') or '') + '\n' + section['text']).strip() for section in indications))
            result['indicationSourceUrl'] = source
        return result
    except USUnavailable:
        raise
    except (ValueError, TypeError, KeyError, IndexError) as exc:
        raise USUnavailable('The selected DailyMed structured product could not be verified.') from exc


def products_from_record(record):
    """Return separate NDC products without combining a kit or strength variants."""
    if not isinstance(record, dict) or not isinstance(record.get('products'), list):
        raise USUnavailable('The label’s structured products could not be verified.')
    if not record['products']:
        raise UnsupportedProductStructure('This label has no supported standalone structured products. Open its original SPL.')
    products, by_id = [], {}
    for index in range(len(record['products'])):
        product = product_from_record(record, index)
        previous = by_id.get(product['id'])
        if previous is not None:
            left = {key: value for key, value in previous.items() if key != 'packageNdcs'}
            right = {key: value for key, value in product.items() if key != 'packageNdcs'}
            if left != right:
                raise USUnavailable('Conflicting structured products share the same DailyMed product identity.')
            previous['packageNdcs'] = sorted(set(previous['packageNdcs'] + product['packageNdcs']))
        else:
            products.append(product)
            by_id[product['id']] = product
    return products


def load_products(setid):
    """Fetch the exact selected label and expose each separate structured product."""
    setid = _setid(setid)
    try:
        record = load_label(setid)
        if _setid(record['setid']) != setid:
            raise USUnavailable('DailyMed returned another SPL identity.')
        return products_from_record(record)
    except USUnavailable:
        raise
    except (SourceError, ValueError, TypeError, KeyError) as exc:
        raise USUnavailable('The selected DailyMed label could not be loaded. Retry or open its official source.') from exc
