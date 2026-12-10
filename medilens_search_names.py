"""Reviewed search spellings, never a product or ingredient-equivalence rule.

Only a name sent to a source search is connected. Returned labels, NDCs, salts,
forms, quantities and source wording are never translated, merged or replaced.
"""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata


STANDARD_NAMES = Path(__file__).parent / 'mfds_mobile' / 'mfds-standard-names.json'
BRANDS = (
    ('Jardiance', ('자디앙', '자디앙정'), 'https://www.health.kr/drug/2014081300012'),
    ('Cozaar', ('코자', '코자정'), 'https://www.health.kr/drug/A11A5950A0003'),
    ('Lipitor', ('리피토', '리피토정'), 'https://www.health.kr/drug/A11ABBBBB1504'),
    ('Tylenol', ('타이레놀', '타이레놀정'), 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092'),
)
INGREDIENTS = (
    ('Metformin', ('메트포르민',), 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=198500321'),
    ('Empagliflozin', ('엠파글리플로진',), 'https://www.health.kr/drug/2014081300012'),
    ('Losartan', ('로사르탄',), 'https://www.health.kr/drug/A11A5950A0003'),
    ('Atorvastatin', ('아토르바스타틴',), 'https://www.health.kr/drug/A11ABBBBB1504'),
)


def _normal(value):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', value).casefold())


@lru_cache(maxsize=1)
def _index():
    result = {}

    def add(spelling, english, kind, title, url):
        key = _normal(spelling)
        record = {'name': english, 'kind': kind, 'source': {'title': title, 'url': url}}
        if record not in result.setdefault(key, []):
            result[key].append(record)

    standard = json.loads(STANDARD_NAMES.read_text())
    source = standard['source']
    for pair in standard['entries']:
        if len(pair) == 2 and all(isinstance(value, str) and value.strip() for value in pair):
            ko, en = pair
            add(ko, en, 'ingredient', source['title'], source['url'])
    for english, spellings, url in BRANDS:
        for spelling in spellings:
            add(spelling, english, 'brand', 'Reviewed product name', url)
    for english, spellings, url in INGREDIENTS:
        for spelling in spellings:
            add(spelling, english, 'ingredient', 'Reviewed ingredient search name', url)
    return result


def resolve_search_name(query, market='US', scope='all'):
    """Connect a full reviewed Korean name, preserving any quantity suffix.

    Unknown and qualified chemical names remain unchanged. A quantity in a
    DailyMed query still is not a verified strength filter.
    """
    result = {'originalQuery': query, 'resolvedQuery': query, 'changed': False,
              'status': 'unchanged', 'kind': None, 'sources': [], 'candidates': []}
    if not isinstance(query, str) or market != 'US' or not re.search('[가-힣]', query):
        return result
    text = unicodedata.normalize('NFKC', query).strip()
    index = _index()
    records = index.get(_normal(text))
    suffix = ''
    if records is None:
        # Split only an explicitly numeric trailing query; preserve every digit,
        # unit, denominator and form suffix. Never strip a chemical qualifier.
        matches = []
        for match in re.finditer(r'(?<![0-9])[0-9]', text):
            prefix, remainder = text[:match.start()].strip(), text[match.start():]
            found = index.get(_normal(prefix))
            if found and re.fullmatch(r'[0-9][0-9.,/ +%a-zA-Zµμ가-힣-]*', remainder):
                matches.append((len(_normal(prefix)), found, remainder))
        if matches:
            _, records, suffix = max(matches, key=lambda match: match[0])
    if not records:
        return result
    names = list(dict.fromkeys(record['name'] for record in records))
    kinds = {record['kind'] for record in records}
    result['candidates'] = names
    result['sources'] = list({record['source']['url']: record['source'] for record in records}.values())
    if len({_normal(name) for name in names}) != 1 or len(kinds) != 1:
        result['status'] = 'ambiguous'
        return result
    kind = records[0]['kind']
    result['kind'] = kind
    if (scope in ('active', 'generic') and kind == 'brand') or (scope == 'brand' and kind == 'ingredient'):
        result['status'] = 'scope-mismatch'
        return result
    result['resolvedQuery'] = names[0] + (' ' + suffix if suffix else '')
    result.update(changed=result['resolvedQuery'] != query, status='resolved')
    return result
