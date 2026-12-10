"""Evidence-preserving wallet and conservative daily-care planning."""
import copy
from datetime import datetime, timezone
import hashlib
import re
import unicodedata

from medilens_storage import empty_wallet, valid_wallet
from pharmacy import has_explicit_non_oral_form, prepare_ingredient_identity


def local(value, lang='ko'):
    if isinstance(value, dict):
        return str(value.get(lang) or value.get('en' if lang == 'ko' else 'ko') or '')
    return str(value or '')


def product_key(product):
    return f"{product['market']}:{product['id']}"


def save_product(state, product):
    result = copy.deepcopy(state)
    key = product_key(product)
    existing = next((e for e in result['entries'] if e['key'] == key), None)
    entry = {'key': key, 'product': copy.deepcopy(product), 'active': True,
             'savedAt': existing['savedAt'] if existing else datetime.now(timezone.utc).isoformat()}
    if existing:
        result['entries'][result['entries'].index(existing)] = entry
    else:
        result['entries'].append(entry)
    return valid_wallet(result)


def normalize_name(value):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value).casefold())


MEALS = [
    {'id': 'vegetable-rice', 'name': {'ko': '알록달록 채소밥', 'en': 'Colourful vegetable rice'},
     'ingredients': {'ko': '쌀밥 · 당근 · 애호박 · 버섯', 'en': 'Cooked rice · carrots · zucchini · mushrooms'},
     'allergens': [], 'vegetarian': True,
     'mentions': r'쌀(?:밥)?|백미|당근|애호박|버섯|채소|\brice\b|\bcarrots?\b|\bzucchini\b|\bmushrooms?\b|\bvegetables?\b'},
    {'id': 'tofu-plate', 'name': {'ko': '두부와 채소 한 접시', 'en': 'Tofu and vegetable plate'},
     'ingredients': {'ko': '두부 · 브로콜리 · 쌀밥', 'en': 'Tofu · broccoli · cooked rice'},
     'allergens': ['soy'], 'vegetarian': True,
     'mentions': r'쌀(?:밥)?|백미|두부|대두|콩|브로콜리|채소|\brice\b|\btofu\b|\bsoy(?:beans?)?\b|\bbeans?\b|\bbroccoli\b|\bvegetables?\b'},
    {'id': 'chicken-plate', 'name': {'ko': '닭고기와 채소 한 접시', 'en': 'Chicken and vegetable plate'},
     'ingredients': {'ko': '익힌 닭고기 · 당근 · 애호박 · 쌀밥', 'en': 'Cooked chicken · carrots · zucchini · cooked rice'},
     'allergens': [], 'vegetarian': False,
     'mentions': r'쌀(?:밥)?|백미|닭(?:고기)?|당근|애호박|채소|\brice\b|\bchicken\b|\bcarrots?\b|\bzucchini\b|\bvegetables?\b'},
]


def daily_care(state, lang, today):
    active = [e for e in state['entries'] if e['active']]
    notes, grouped, records, food_texts = [], {}, [], []
    with_notes = 0
    for entry in active:
        product = entry['product']
        summaries = [s for s in product.get('summaries', []) if local(s.get('text'), lang).strip()]
        with_notes += bool(summaries)
        for summary in summaries:
            text = local(summary['text'], lang)
            key = (summary['kind'], text)
            if key not in grouped:
                grouped[key] = {'kind': summary['kind'], 'text': text, 'products': [], 'sources': []}
                notes.append(grouped[key])
            grouped[key]['products'].append(local(product['name'], lang))
            grouped[key]['sources'].append(summary.get('sourceUrl') or product['sourceUrl'])
            if summary['kind'] == 'food':
                food_texts.extend(local(summary['text'], language) for language in ('ko', 'en'))
        ingredients = [i for i in product['ingredients'] if i['kind'] == 'active']
        for ingredient in ingredients:
            records.append({'entry': entry, 'ingredient': ingredient,
                            'identity': prepare_ingredient_identity(ingredient)})
        if not summaries or product.get('labelStatus') == 'partial' or not ingredients or not any(s['kind'] == 'food' for s in summaries):
            if not summaries:
                text = '저장 자료에 확인된 주의·음식 요약이 없습니다.' if lang == 'ko' else 'This saved record has no verified precaution or food summary.'
            elif product.get('labelStatus') == 'partial':
                text = '일부만 조회된 자료입니다. 현재 허가자료에서 전체 성분과 주의사항을 확인하세요.' if lang == 'ko' else 'This is a partial record. Check the current label for complete ingredients and precautions.'
            elif not ingredients:
                text = '저장 자료에서 주성분을 확인하지 못했습니다.' if lang == 'ko' else 'An active ingredient was not verified in this saved record.'
            else:
                text = '저장 자료에서 음식 안내를 확인하지 못했습니다.' if lang == 'ko' else 'Food guidance was not verified in this saved record.'
            notes.append({'kind': 'unverified', 'text': text, 'products': [local(product['name'], lang)], 'sources': [product['sourceUrl']]})
    # Union only exact names or members explicitly listed in the reviewed rule.
    # Every resulting row still points at its original product and evidence.
    parents = list(range(len(records)))

    def find(index):
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def join(left, right):
        parents[find(right)] = find(left)

    exact_index, reviewed_index, reviewed_connections = {}, {}, []
    for index, record in enumerate(records):
        for key in record['identity']['exactKeys']:
            if key in exact_index:
                join(exact_index[key], index)
            else:
                exact_index[key] = index
        for membership in record['identity']['reviewed']:
            rule = membership['relationship']
            old = reviewed_index.setdefault(rule['id'], [])
            if old:
                join(old[0], index)
                if not records[old[0]]['identity']['exactKeys'].intersection(record['identity']['exactKeys']):
                    reviewed_connections.append((index, rule))
            old.append(index)
    groups = {}
    for index, record in enumerate(records):
        groups.setdefault(find(index), []).append(record)
    duplicates = []
    for root, group in groups.items():
        entries = {row['entry']['key']: row['entry'] for row in group}
        if len(entries) < 2:
            continue
        rule = next((rule for index, rule in reviewed_connections if find(index) == root), None)
        names = list(dict.fromkeys(local(row['ingredient']['name'], lang) for row in group))
        duplicates.append({
            'ingredient': ' / '.join(names), 'entries': list(entries.values()),
            'match': {'kind': 'reviewed', 'relationship': rule} if rule else {'kind': 'exact'},
            'explanation': local(rule['explanation'], lang) if rule else '',
            'records': [{'entry': row['entry'], 'ingredient': row['ingredient'],
                         'form': row['entry']['product'].get('form'), 'amount': row['ingredient'].get('amount'),
                         'sourceUrl': row['ingredient'].get('sourceUrl') or row['entry']['product']['sourceUrl']}
                        for row in group],
        })
    menus, status = [], 'empty-wallet'
    only_non_oral = bool(active) and all(has_explicit_non_oral_form(entry['product']) for entry in active)
    if active:
        profile = state['profile']
        if profile['careNeeds']:
            status = 'needs-review'
        elif only_non_oral:
            status = 'no-matching-menu'
        else:
            menus = [m for m in MEALS if (not profile['vegetarian'] or m['vegetarian'])
                     and not set(m['allergens']).intersection(profile['foodAllergies'])
                     and not any(re.search(m['mentions'], text, re.I) for text in food_texts)]
            status = 'general' if menus else 'no-matching-menu'
            if menus:
                seed = today + ':' + '|'.join(sorted(e['key'] for e in active))
                offset = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(menus)
                menus = menus[offset:] + menus[:offset]
    reasons = {
        'empty-wallet': ('사용 중인 약을 지갑에 담으면 저장된 주의사항을 확인할 수 있습니다.', 'Save the medicines you currently use to review their recorded precautions.'),
        'needs-review': ('선택한 건강 상태·치료식은 개별 식단 검토가 필요해 자동 메뉴를 보류합니다. 의료진·영양사와 확인하세요.', 'Your selected health needs or prescribed diet require individual nutrition review. Automatic meal ideas are paused; consult your care team or dietitian.'),
        'no-matching-menu': (('먹지 않는 제형으로 명시된 제품만 등록되어 있습니다. 이 제품들과 연계한 식사 메뉴를 제안하지 않습니다. 제품별 사용 주의와 원문을 확인하세요.', 'Your current products have explicitly non-oral forms. Meal ideas are not linked to them. Review each product’s precautions and label.') if only_non_oral else
                             ('식품 제외 조건 또는 저장한 음식 안내로 제시할 메뉴가 없습니다. 원문과 실제 재료를 확인하세요.', 'Your exclusions or saved food guidance leave no available menu ideas. Review the original labels and actual ingredients.')),
        'general': ('일반 식사 아이디어이며 약효·부작용 개선이나 약·음식 궁합을 확인한 메뉴가 아닙니다. 실제 재료·소스·양념·교차접촉은 따로 확인하세요.', 'General meal ideas do not establish improved drug effects, side effects or food compatibility. Check actual ingredients, sauces, seasonings and cross-contact separately.'),
    }
    return {'activeCount': len(active), 'notes': notes, 'duplicates': duplicates, 'menus': menus, 'menuStatus': status,
            'menuReason': reasons[status][0 if lang == 'ko' else 1], 'onlyNonOral': only_non_oral,
            'duplicateCount': len(duplicates), 'summaryCoverage': {'withNotes': with_notes, 'withoutNotes': len(active) - with_notes}}
