"""Reviewed, general ingredient actions for an illustrated three-step guide.

The foundational 17 records were checked on 2026-12-12. Explicit expansion
catalogs add primary-source records checked on 2026-12-13. This module does not
infer product indications, absorption routes, dose, time to effect, efficacy
magnitude or a patient's diagnosis. The site is an educational illustration
category, not an exhaustive map of every action or adverse effect. Animation
names are closed presentation choices and carry no quantitative information.

Only explicitly active ingredients with an exact reviewed spelling are mapped.
Foundational and catalog spelling allowlists are explicit; no salt/grade words
are removed. Inactive and unreviewed ingredients have no bodily-action steps.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import re

from ingredient_briefs import _BRIEFS, _name
from ingredient_mechanism_contexts import route_mechanism
from pharmacy import is_safe_source_url


SITES = frozenset({'kidney', 'liver', 'heart', 'brain', 'immune', 'nose', 'cell',
                   'stomach', 'intestine', 'lung', 'bone', 'thyroid', 'eye', 'microbe', 'urinary'})
MOTIONS = frozenset({'excrete', 'reduce', 'move', 'block', 'pulse', 'quiet', 'growth',
                     'release', 'relax', 'bind', 'retain'})
CHECKED_AT = '2026-12-13'


# key -> (site, motion, title ko/en, organ ko/en, summary ko/en,
#         three steps ko/en, source URL). All prose is paraphrased.
_MECHANISMS = {
    'acetaminophen': (
        'brain', 'quiet',
        ('통증 감각·체온 조절', 'Pain sensing and temperature'),
        ('통증·체온 조절 신경계', 'Pain and temperature pathways'),
        ('통증을 느끼는 방식과 체온 조절에 작용해요. 정확한 원리는 완전히 밝혀지지 않았어요.',
         'It changes pain sensing and temperature regulation. Its exact mechanism is not fully understood.'),
        (('통증·체온 신호', '감각·체온 조절', '통증·열 완화'),
         ('Pain and heat signals', 'Sensing and temperature', 'Pain and fever relief')),
        'https://www.cancer.gov/publications/dictionaries/cancer-drug/def/acetaminophen'),
    'ibuprofen': (
        'cell', 'reduce',
        ('통증·염증 신호를 줄여요', 'Less pain and inflammation signaling'),
        ('여러 조직의 통증·염증 신호', 'Pain and inflammation in body tissues'),
        ('통증·열·염증을 일으키는 물질이 만들어지는 것을 줄여요.',
         'It reduces the production of substances that cause pain, fever and inflammation.'),
        (('조직의 염증 신호', '원인 물질 생성 ↓', '통증·열·염증 완화'),
         ('Tissue inflammation', 'Less signal production', 'Less pain, fever, swelling')),
        'https://medlineplus.gov/druginfo/meds/a682159.html'),
    'aspirin': (
        'cell', 'block',
        ('혈소판이 덜 뭉치게 해요', 'Platelets clump less'),
        ('혈액 속 혈소판', 'Platelets in the blood'),
        ('혈소판이 뭉치는 작용을 줄여요. 통증·열을 줄이는 쓰임도 있어 목적은 제품·용량에 따라 달라요.',
         'It reduces platelet clumping. It also relieves pain and fever; the purpose depends on the product and dose.'),
        (('혈액 속 혈소판', '서로 뭉치는 작용 ↓', '혈전 형성 ↓'),
         ('Blood platelets', 'Less clumping', 'Less clot formation')),
        'https://medlineplus.gov/bloodthinners.html'),
    'caffeine': (
        'brain', 'pulse',
        ('중추신경계를 자극해요', 'Central nervous system stimulation'),
        ('뇌·중추신경계', 'Brain and central nervous system'),
        ('중추신경계를 자극해 더 깨어 있는 느낌을 줄 수 있어요. 제품마다 포함된 목적은 달라요.',
         'It stimulates the central nervous system and can increase wakefulness. Its purpose varies by product.'),
        (('중추신경계', '신경계 자극', '각성 작용'),
         ('Central nervous system', 'Nervous system stimulation', 'More wakefulness')),
        'https://medlineplus.gov/caffeine.html'),
    'tacrolimus': (
        'immune', 'quiet',
        ('면역세포의 활성화를 줄여요', 'Less immune-cell activation'),
        ('면역세포', 'Immune cells'),
        ('면역세포를 활성화하는 신호를 억제해 면역 반응을 낮춰요. 용도는 제형별 원문을 확인해요.',
         'It inhibits signals that activate immune cells, reducing immune activity. Uses depend on the dosage form.'),
        (('면역세포의 신호', '활성화 신호 억제', '면역 반응 ↓'),
         ('Immune-cell signals', 'Less cell activation', 'Less immune activity')),
        'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=bd9fea26-0236-d437-c7df-4b7636210875'),
    'docetaxel': (
        'cell', 'growth',
        ('세포가 나뉘는 과정을 막아요', 'Cell division is inhibited'),
        ('분열하는 세포', 'Dividing cells'),
        ('세포 분열을 방해해 암세포의 성장을 억제해요. 정상 세포에도 영향을 줄 수 있어요.',
         'It inhibits cell division, slowing cancer-cell growth. Normal cells can also be affected.'),
        (('분열하는 세포', '세포 분열 방해', '암세포 성장 억제'),
         ('Dividing cells', 'Division inhibited', 'Slower cancer-cell growth')),
        'https://www.cancer.gov/about-cancer/treatment/drugs/docetaxel'),
    'fexofenadine': (
        'immune', 'block',
        ('히스타민의 작용을 막아요', 'Histamine effects are blocked'),
        ('알레르기 반응 신호', 'Allergy signaling'),
        ('알레르기 증상을 일으키는 히스타민의 작용을 막아 증상을 줄여요.',
         'It blocks the effects of histamine, helping reduce allergy symptoms.'),
        (('히스타민 신호', '히스타민 작용 차단', '알레르기 증상 완화'),
         ('Histamine signal', 'Histamine effects blocked', 'Fewer allergy symptoms')),
        'https://medlineplus.gov/druginfo/meds/a697035.html'),
    'telmisartan': (
        'heart', 'block',
        ('혈관을 조이는 신호를 막아요', 'Vessel-tightening signals are blocked'),
        ('혈관', 'Blood vessels'),
        ('혈관을 조이는 물질의 작용을 막아 혈관이 이완되고 혈압이 낮아지도록 도와요.',
         'It blocks a vessel-tightening signal, allowing blood vessels to relax and helping lower blood pressure.'),
        (('혈관을 조이는 신호', '신호의 작용 차단', '혈관 이완·혈압 ↓'),
         ('Vessel-tightening signal', 'Signal effects blocked', 'Relaxed vessels, lower BP')),
        'https://medlineplus.gov/druginfo/meds/a601249.html'),
    'metformin': (
        'liver', 'reduce',
        ('간에서 만드는 당을 줄여요', 'The liver makes less glucose'),
        ('간·인슐린에 반응하는 조직', 'Liver and insulin-responsive tissues'),
        ('간에서 만드는 당을 줄이고 인슐린에 대한 몸의 반응을 높여 혈당 조절을 도와요.',
         'It reduces glucose production in the liver and improves the body’s response to insulin.'),
        (('간의 당 생성', '만들어지는 당 ↓', '혈당 조절 도움'),
         ('Liver glucose production', 'Less glucose made', 'Better blood sugar control')),
        'https://medlineplus.gov/druginfo/meds/a696005.html'),
    'insulin lispro': (
        'cell', 'move',
        ('혈액의 당이 조직으로 이동해요', 'Glucose moves from blood into tissues'),
        ('혈액·몸의 조직', 'Blood and body tissues'),
        ('인슐린을 보충해 혈액 속 당이 조직으로 들어가 에너지로 쓰이도록 도와요.',
         'It replaces insulin and helps glucose move from the blood into tissues for energy.'),
        (('혈액 속 당', '조직으로 당 이동', '혈당 ↓'),
         ('Glucose in the blood', 'Glucose enters tissues', 'Lower blood sugar')),
        'https://medlineplus.gov/druginfo/meds/a697021.html'),
    'dextromethorphan': (
        'brain', 'quiet',
        ('뇌의 기침 신호를 줄여요', 'The brain’s cough signaling is reduced'),
        ('기침을 일으키는 뇌의 부위', 'The brain’s cough pathway'),
        ('기침을 일으키는 뇌 부위의 활동을 줄여 기침을 잠시 완화해요. 원인을 치료하지는 않아요.',
         'It reduces activity in the brain’s cough pathway for temporary relief. It does not treat the cause.'),
        (('뇌의 기침 신호', '해당 부위 활동 ↓', '기침 일시 완화'),
         ('Brain cough signaling', 'Less pathway activity', 'Temporary cough relief')),
        'https://medlineplus.gov/druginfo/meds/a682492.html'),
    'pseudoephedrine': (
        'nose', 'reduce',
        ('코 안의 혈관을 좁혀요', 'Nasal blood vessels narrow'),
        ('코 안의 혈관', 'Blood vessels in the nose'),
        ('코 안의 혈관을 좁혀 코막힘을 줄여요. 감기나 알레르기의 원인을 치료하지는 않아요.',
         'It narrows blood vessels in the nose to ease congestion. It does not treat the underlying cause.'),
        (('코 안의 혈관', '혈관이 좁아짐', '코막힘 완화'),
         ('Nasal blood vessels', 'Vessels narrow', 'Less congestion')),
        'https://medlineplus.gov/druginfo/meds/a682619.html'),
    'chlorpheniramine': (
        'immune', 'block',
        ('히스타민의 작용을 막아요', 'Histamine effects are blocked'),
        ('알레르기 반응 신호', 'Allergy signaling'),
        ('히스타민의 작용을 막아 콧물·재채기 같은 알레르기 증상을 줄여요.',
         'It blocks histamine effects, helping reduce allergy symptoms such as a runny nose and sneezing.'),
        (('히스타민 신호', '히스타민 작용 차단', '콧물·재채기 완화'),
         ('Histamine signal', 'Histamine effects blocked', 'Less runny nose, sneezing')),
        'https://medlineplus.gov/druginfo/meds/a682543.html'),
    'empagliflozin': (
        'kidney', 'excrete',
        ('당을 소변으로 더 내보내요', 'More glucose leaves in urine'),
        ('신장의 당 재흡수 통로', 'Glucose reabsorption in the kidneys'),
        ('신장에서 당을 다시 흡수하는 SGLT2의 작용을 막아 소변으로 당이 더 빠져나가게 해요.',
         'It blocks kidney SGLT2 glucose reabsorption, allowing more glucose to leave in urine.'),
        (('신장의 당 재흡수', 'SGLT2 작용 차단', '소변으로 당 배출 ↑'),
         ('Kidney glucose reabsorption', 'SGLT2 action blocked', 'More glucose in urine')),
        'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=59ed43d9-b4e0-72a2-e063-6394a90a327d'),
    'losartan': (
        'heart', 'block',
        ('혈관을 조이는 신호를 막아요', 'Vessel-tightening signals are blocked'),
        ('혈관', 'Blood vessels'),
        ('혈관을 조이는 물질의 작용을 막아 혈관이 이완되고 혈압이 낮아지도록 도와요.',
         'It blocks a vessel-tightening signal, allowing blood vessels to relax and helping lower blood pressure.'),
        (('혈관을 조이는 신호', '신호의 작용 차단', '혈관 이완·혈압 ↓'),
         ('Vessel-tightening signal', 'Signal effects blocked', 'Relaxed vessels, lower BP')),
        'https://medlineplus.gov/druginfo/meds/a695008.html'),
    'atorvastatin': (
        'liver', 'reduce',
        ('콜레스테롤 생성을 줄여요', 'Less cholesterol is made'),
        ('간의 콜레스테롤 생성 과정', 'Cholesterol production in the liver'),
        ('간에서 콜레스테롤을 만드는 효소의 작용을 막아 콜레스테롤 생성을 줄여요.',
         'It blocks an enzyme used to make cholesterol in the liver, reducing cholesterol production.'),
        (('간의 콜레스테롤 생성', '생성 효소의 작용 ↓', '콜레스테롤 생성 ↓'),
         ('Liver cholesterol production', 'Less enzyme activity', 'Less cholesterol made')),
        'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=1272aada-9a5b-4397-bb65-9398927aa325'),
    'metoprolol': (
        'heart', 'quiet',
        ('심박수를 낮추도록 도와요', 'The heart rate slows'),
        ('심장·혈관', 'Heart and blood vessels'),
        ('베타차단 작용으로 심박수를 낮추고 혈압 조절을 도와요. 쓰임은 제품·제형마다 달라요.',
         'Its beta-blocking action slows heart rate and helps lower blood pressure. Uses vary by product and form.'),
        (('심장·혈관', '베타차단 작용', '심박수·혈압 ↓'),
         ('Heart and blood vessels', 'Beta-blocking action', 'Lower heart rate and BP')),
        'https://medlineplus.gov/druginfo/meds/a682864.html'),
}


_BY_NAME = {
    _name(alias): names[0]
    for names, *_ in _BRIEFS
    for alias in names
    if names[0] in _MECHANISMS
}


_CATALOG_FILES = ('ingredient_mechanisms_cardiometabolic.json',
                  'ingredient_mechanisms_common.json',
                  'ingredient_mechanisms_nutrients.json')


def _load_catalog():
    """Load reviewed static records; never infer an identity from a drug class.

    New mechanisms are explicit data records with their own bilingual source-
    checked explanation. All rendering choices and paths remain closed enums.
    A conflicting alias or malformed record is a release error, not a reason to
    silently assign the first ingredient's pharmacology.
    """
    records = {}
    for filename in _CATALOG_FILES:
        raw = json.loads(Path(__file__).with_name(filename).read_text())
        if not isinstance(raw, list):
            raise ValueError('Mechanism catalog must be a list: ' + filename)
        for record in raw:
            key = record.get('key') if isinstance(record, dict) else None
            if not isinstance(key, str) or not re.fullmatch(r'[a-z][a-z0-9 -]{0,79}', key):
                raise ValueError('Invalid mechanism key in ' + filename)
            if key in records or key in _MECHANISMS:
                raise ValueError('Duplicate mechanism identity: ' + key)
            if record.get('site') not in SITES or record.get('motion') not in MOTIONS:
                raise ValueError('Unreviewed rendering choice: ' + key)
            if not is_safe_source_url(record.get('sourceUrl')):
                raise ValueError('Unsafe mechanism source: ' + key)
            date.fromisoformat(record['checkedAt'])
            aliases = record.get('aliases')
            if not isinstance(aliases, list) or not aliases or any(not isinstance(x, str) or not x.strip() for x in aliases):
                raise ValueError('Missing explicit mechanism spellings: ' + key)
            for field in ('title', 'organ', 'summary'):
                for language in ('ko', 'en'):
                    value = record.get(field, {}).get(language)
                    if not isinstance(value, str) or not value.strip() or len(value) > 240:
                        raise ValueError('Invalid bilingual mechanism text: ' + key)
            for language in ('ko', 'en'):
                steps = record.get('steps', {}).get(language)
                if not isinstance(steps, list) or len(steps) != 3 or any(not isinstance(x, str) or not x.strip() or len(x) > 60 for x in steps):
                    raise ValueError('Invalid mechanism steps: ' + key)
            for alias in aliases:
                normalized = _name(alias)
                if normalized in _BY_NAME and _BY_NAME[normalized] != key:
                    raise ValueError('Conflicting mechanism spelling: ' + alias)
                _BY_NAME[normalized] = key
            records[key] = record
    return records


_CATALOG = _load_catalog()

# Additional spellings are individually reviewed, never created by removing a
# hydrate/salt qualifier. DailyMed explicitly describes the monohydrate:
# https://dailymed.nlm.nih.gov/dailymed/fda/fdaDrugXsl.cfm?setid=5d31ccd0-661c-cbbd-e063-6294a90a4364&type=display
# The exact Korean/English pair is also in the bundled MFDS standard-name data.
_REVIEWED_ALIAS_UPDATES = {
    'dextromethorphan hydrobromide monohydrate': 'dextromethorphan',
    'dextromethorphan hydrobromide hydrate': 'dextromethorphan',
    '덱스트로메토르판브롬화수소산염수화물': 'dextromethorphan',
}
for _alias, _identity in _REVIEWED_ALIAS_UPDATES.items():
    if _name(_alias) in _BY_NAME and _BY_NAME[_name(_alias)] != _identity:
        raise ValueError('Conflicting reviewed spelling: ' + _alias)
    _BY_NAME[_name(_alias)] = _identity


def mechanism_catalog():
    """Return independent reviewed expansion records for coverage and QA."""
    return deepcopy(list(_CATALOG.values()))


def mechanism_count():
    """Count reviewed substances, without counting spellings as extra drugs."""
    return len(_MECHANISMS) + len(_CATALOG)


def _source(value):
    return value if is_safe_source_url(value) else ''


def ingredient_mechanism(item, product=None, lang='ko'):
    """Return a new, source-bound general action or a non-animated fallback.

    ``steps`` contains three short explanatory phrases for reviewed actives;
    it is empty for other roles. ``site`` and ``motion`` are ``none`` for those
    fallbacks. No clinical conclusion is inferred from a product indication.
    """
    item = item if isinstance(item, dict) else {}
    product = product if isinstance(product, dict) else {}
    position = 0 if lang == 'ko' else 1
    fallback_source = _source(item.get('sourceUrl')) or _source(product.get('sourceUrl'))
    if item.get('kind') == 'active':
        names = item.get('name')
        candidates = names.values() if isinstance(names, dict) else (names,)
        keys = {_BY_NAME[_name(candidate)] for candidate in candidates
                if _name(candidate) in _BY_NAME}
        # Conflicting recognized translated names do not silently choose a
        # different ingredient's mechanism based on dictionary insertion order.
        if len(keys) == 1:
            key = next(iter(keys))
            contextual = route_mechanism(key, product, lang)
            if contextual is not None:
                return contextual
            if key in _CATALOG:
                record = _CATALOG[key]
                language = 'ko' if position == 0 else 'en'
                return {'key': key, 'title': record['title'][language], 'organ': record['organ'][language],
                        'summary': record['summary'][language], 'steps': list(record['steps'][language]),
                        'site': record['site'], 'motion': record['motion'], 'sourceUrl': record['sourceUrl'],
                        'scope': 'general-ingredient'}
            site, motion, title, organ, summary, steps, source = _MECHANISMS[key]
            return {'key': key, 'title': title[position], 'organ': organ[position],
                    'summary': summary[position], 'steps': list(steps[position]),
                    'site': site, 'motion': motion, 'sourceUrl': source,
                    'scope': 'general-ingredient'}
    inactive = item.get('kind') == 'excipient'
    return {
        'key': '', 'site': 'none', 'motion': 'none', 'steps': [],
        'title': ('약을 구성하는 첨가제' if inactive else '몸속 작용 확인 필요') if position == 0 else
                 ('Formulation ingredient' if inactive else 'Body action needs review'),
        'organ': '',
        'summary': (('이 제품의 첨가제로 기재돼 있어요. 이 성분만의 몸속 치료 작용이나 구체적인 기능은 확인되지 않았어요.' if inactive else
                     '이 성분의 몸속 작용 그림은 아직 확인되지 않았어요. 선택한 제품의 원문을 확인해 주세요.') if position == 0 else
                    ('Listed as an inactive ingredient. A separate bodily treatment action or specific formulation function is not established here.' if inactive else
                     'An illustrated body action is not verified for this ingredient. Check the selected product’s original label.')),
        'sourceUrl': fallback_source, 'scope': 'listed-excipient' if inactive else 'unverified',
    }
