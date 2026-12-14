"""Small, reviewed route distinctions; no route is inferred from a brand name.

Only exact structured routes select a variant. Missing, mixed and unknown routes
keep the ingredient's general mechanism. Source form, indication and free label
text never act as route evidence. Reviewed 2026-12-13.
"""
from __future__ import annotations

import unicodedata


def _key(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split()) if isinstance(value, str) else ''


_GROUPS = {
    'nasal': ('NASAL', 'INTRANASAL', '비강', '비강내'),
    'inhalation': ('RESPIRATORY (INHALATION)', 'INHALATION', 'ORAL INHALATION', '흡입', '흡입용'),
    'vascular': ('SUBLINGUAL', 'TRANSDERMAL', 'INTRAVENOUS', '설하', '경피', '정맥'),
    'rectal': ('RECTAL', 'INTRA-ANAL', 'INTRA ANAL', '항문', '항문내', '직장'),
}
_ROUTES = {_key(route): group for group, routes in _GROUPS.items() for route in routes}


def _route_group(product):
    product = product if isinstance(product, dict) else {}
    values = product.get('routes')
    if not isinstance(values, list) or not values:
        raw = product.get('route')
        values = list(raw.values()) if isinstance(raw, dict) else [raw]
    # Even a single unexplained companion route makes this ambiguous.
    if not values or any(not _key(value) or _key(value) not in _ROUTES for value in values):
        return None
    groups = {_ROUTES[_key(value)] for value in values}
    return next(iter(groups)) if len(groups) == 1 else None


# (site, motion, title ko/en, organ ko/en, summary ko/en, steps ko/en, source)
_VARIANTS = {
    ('ipratropium', 'nasal'): (
        'nose', 'reduce',
        ('코에서 만드는 점액을 줄여요', 'Less nasal mucus is made'),
        ('코 안의 분비샘', 'Mucus-producing glands in the nose'),
        ('항콜린 작용으로 코의 점액 분비를 줄여 콧물을 완화해요. 코막힘을 줄이는 작용은 아니에요.',
         'Its anticholinergic action reduces nasal mucus and a runny nose. It does not relieve nasal congestion.'),
        (('코의 분비 신호', '점액 분비 ↓', '콧물 완화'),
         ('Nasal secretion signals', 'Less mucus produced', 'Less runny nose')),
        'https://medlineplus.gov/druginfo/meds/a618013.html'),
    ('ipratropium', 'inhalation'): (
        'lung', 'relax',
        ('기도의 근육을 이완해요', 'Airway muscles relax'),
        ('폐로 공기가 드나드는 기도', 'Airways carrying air to the lungs'),
        ('기도를 조이는 콜린성 신호의 작용을 막아 공기가 더 쉽게 드나들도록 도와요.',
         'It blocks cholinergic tightening of the airways, helping air move in and out more easily.'),
        (('기도를 조이는 신호', '신호 작용 차단', '기도 근육 이완'),
         ('Airway-tightening signals', 'Signal effects blocked', 'Airway muscles relax')),
        'https://medlineplus.gov/druginfo/meds/a695021.html'),
    ('nitroglycerin', 'vascular'): (
        'heart', 'relax',
        ('혈관을 이완해 심장 부담을 줄여요', 'Vessels relax, reducing heart workload'),
        ('심장·혈관의 평활근', 'Smooth muscle in blood vessels'),
        ('혈관을 이완해 심장이 해야 하는 일을 줄여요. 선택한 제품의 용도는 원문에서 확인해요.',
         'It relaxes blood vessels, reducing the work the heart needs to do. Check the selected product’s uses.'),
        (('혈관의 평활근', '혈관 이완', '심장 부담 ↓'),
         ('Vessel smooth muscle', 'Vessels relax', 'Less heart workload')),
        'https://medlineplus.gov/druginfo/meds/a682346.html'),
    ('nitroglycerin', 'rectal'): (
        'intestine', 'relax',
        ('항문 주위 압력을 낮춰요', 'Less pressure around the anus'),
        ('항문 주위 평활근', 'Smooth muscle around the anus'),
        ('항문 주위 평활근을 이완해 압력을 낮춰요. 심장용 제품의 설명과 구분해요.',
         'It relaxes smooth muscle around the anus and lowers local pressure. This differs from heart-product uses.'),
        (('항문 주위 평활근', '평활근 이완', '국소 압력 ↓'),
         ('Anal smooth muscle', 'Smooth muscle relaxes', 'Lower local pressure')),
        'https://www.accessdata.fda.gov/drugsatfda_docs/label/2024/021359Orig1s005lbl.pdf'),
}


def route_mechanism(key, product, lang='ko'):
    """Return a new general educational variant or None for ambiguous routes."""
    variant = _VARIANTS.get((key, _route_group(product)))
    if variant is None:
        return None
    site, motion, titles, organs, summaries, steps, source = variant
    position = 0 if lang == 'ko' else 1
    return {'key': key, 'title': titles[position], 'organ': organs[position],
            'summary': summaries[position], 'steps': list(steps[position]),
            'site': site, 'motion': motion, 'sourceUrl': source,
            'scope': 'general-ingredient'}
