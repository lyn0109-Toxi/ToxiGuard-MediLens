"""Evidence-preserving wallet and conservative daily-care planning."""
import copy
from datetime import datetime, timezone
import hashlib
import re
import unicodedata

from medilens_storage import empty_wallet, valid_wallet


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
    notes, grouped, names, food_texts = [], {}, {}, []
    for entry in active:
        product = entry['product']
        summaries = [s for s in product.get('summaries', []) if local(s.get('text'), lang).strip()]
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
            for language in ('ko', 'en'):
                name = normalize_name(ingredient['name'].get(language, ''))
                if name:
                    group = names.setdefault((language, name), {'ingredient': ingredient, 'entries': {}})
                    group['entries'][entry['key']] = entry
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
    duplicates, seen = [], set()
    for group in names.values():
        keys = frozenset(group['entries'])
        ingredient = group['ingredient']
        identity = (keys, tuple(sorted(normalize_name(v) for v in ingredient['name'].values())))
        if len(keys) > 1 and identity not in seen:
            seen.add(identity)
            duplicates.append({'ingredient': local(ingredient['name'], lang), 'entries': list(group['entries'].values())})
    menus, status = [], 'empty-wallet'
    if active:
        profile = state['profile']
        if profile['careNeeds']:
            status = 'needs-review'
        else:
            menus = [m for m in MEALS if (not profile['vegetarian'] or m['vegetarian'])
                     and not set(m['allergens']).intersection(profile['foodAllergies'])
                     and not any(re.search(m['mentions'], text, re.I) for text in food_texts)]
            status = 'general' if menus else 'no-matching-menu'
            if menus:
                seed = today + ':' + '|'.join(sorted(e['key'] for e in active))
                offset = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(menus)
                menus = menus[offset:] + menus[:offset]
    return {'activeCount': len(active), 'notes': notes, 'duplicates': duplicates, 'menus': menus, 'menuStatus': status}
