"""A short navigation index over the selected product's complete label evidence.

This module does not summarize event rates, infer a patient's risk, or determine
whether a mentioned symptom was caused by the medicine. Its bilingual topic
words only help readers find original adverse-reaction passages. All original
records remain attached to their source category and are never truncated.
"""
from __future__ import annotations

import hashlib
import re

from pharmacy import is_safe_source_url


_CATEGORIES = (
    ('boxed', '박스 경고', 'Boxed warning', 'shield'),
    ('adverse', '이상반응 원문', 'Adverse-reaction passages', 'body'),
    ('do_not_use', '사용하지 않는 조건', 'Do-not-use conditions', 'hand'),
    ('interactions', '함께 쓰는 약 확인', 'Other medicines', 'medicine'),
    ('stop_use', '중단·상담 조건', 'Stop-use / consultation', 'chat'),
    ('precautions', '그 밖의 주의사항', 'Other precautions', 'eye'),
)

# These are vocabulary translations for a source index, not clinical rules.
# Names of diseases, patient groups and transplantation are intentionally absent.
# The presence of a word does not establish incidence, causation or applicability.
_TOPIC_WORDS = (
    (r'\bdiarrh(?:ea|oea)\b', '설사', 'diarrhea'),
    (r'\bnausea\b', '메스꺼움', 'nausea'),
    (r'\bvomiting\b', '구토', 'vomiting'),
    (r'\bheadaches?\b', '두통', 'headache'),
    (r'\bdizziness\b', '어지러움', 'dizziness'),
    (r'\bfatigue\b|\btiredness\b', '피로', 'fatigue'),
    (r'\brash(?:es)?\b', '발진', 'rash'),
    (r'\bpruritus\b|\bitching\b', '가려움', 'itching'),
    (r'\bconstipation\b', '변비', 'constipation'),
    (r'\binsomnia\b|\bsleeplessness\b', '불면', 'insomnia'),
    (r'\bdrowsiness\b|\bsomnolence\b', '졸림', 'drowsiness'),
    (r'\btremor\b', '떨림', 'tremor'),
    (r'\bmyalgia\b|\bmuscle pain\b', '근육통', 'muscle pain'),
    (r'\bdyspnea\b|\bshortness of breath\b', '호흡곤란', 'shortness of breath'),
)


def _local(value, lang):
    """Select a source string without changing its wording or whitespace."""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        for key in (lang, 'en', 'ko'):
            text = value.get(key)
            if isinstance(text, str) and text.strip():
                return text
    return ''


def _url(value):
    return value if is_safe_source_url(value) else ''


def _category(entry, market=None):
    code = str(entry.get('sectionCode') or '')
    if entry.get('boxedWarning') is True or code == '34066-1':
        return 'boxed'
    if entry.get('kind') == 'adverse':
        return 'adverse'
    if entry.get('kind') != 'precaution':
        return None
    if code in ('34070-3', '50570-1'):
        return 'do_not_use'
    if code in ('34073-7', '50568-5'):
        return 'interactions'
    if code == '50566-9':
        return 'stop_use'
    # In U.S. PLR-style prescribing information, section 7 is Drug
    # Interactions (FDA labeling FAQ, Full Prescribing Information Table C).
    # SPL children often use the unclassified code instead of repeating the
    # parent interaction code. Use only that explicit code + English 7.x
    # heading, never a number or a medicine word occurring in body text.
    title = str(entry.get('sectionTitle') or '').strip()
    if (market == 'US' and code == '42229-5'
            and re.match(r'^7\.\d+(?:\.\d+)*[ \t]+[A-Za-z]', title)
            and not re.search(r'[\u1100-\u11ff\u3130-\u318f\uac00-\ud7a3\u3040-\u30ff\u3400-\u9fff]', title)):
        return 'interactions'
    return 'precautions'


def _has_indexable_mention(text, pattern):
    """Skip plainly negated or cross-reference-only mentions.

    This is deliberately conservative vocabulary indexing. It is not clinical
    negation detection. Even accepted mentions are labelled only as source words.
    Uncertain passages and every excluded mention stay available in full.
    """
    for match in re.finditer(pattern, text, re.I):
        # Limit a negation to this sentence and preceding clause. This can omit
        # an index word; it can never remove the underlying original record.
        before = text[max(0, match.start() - 120):match.start()]
        before = re.split(r'[.!?;\n]', before)[-1]
        if re.search(r'\b(?:no|not|without|neither|absence of|denies|denied)\b', before, re.I):
            continue
        if re.search(r'\b(?:see|refer to|reference(?:s)?)\b', before, re.I):
            continue
        after = text[match.end():match.end() + 70]
        after = re.split(r'[.!?;\n]', after)[0]
        if re.match(r'\s+(?:was|were|is|are)\s+(?:not|absent)\b', after, re.I):
            continue
        return True
    return False


def _topics(entries, lang):
    words = []
    for pattern, ko, en in _TOPIC_WORDS:
        if any(_has_indexable_mention(entry['sourceText'], pattern) for entry in entries):
            words.append(ko if lang == 'ko' else en)
    return words[:6]


def build_label_topics(product, lang='ko'):
    """Return compact source-category cards with complete, unmodified evidence.

    Result keys: ``cards``, ``counts``, ``sourceCount``, ``scopeNote``,
    ``available``. A card has ``id/title/body/icon/topics/entries``. Each entry
    has ``id/title/text/sourceText/sourceUrl/sectionCode/sectionId/scope``,
    ``sourceIsOriginal`` and ``boxedWarning``. ``topics`` are non-exhaustive source vocabulary only.
    Counts mean source records, never people, frequency, severity or risk.
    """
    lang = 'ko' if lang == 'ko' else 'en'
    ko = lang == 'ko'
    product = product if isinstance(product, dict) else {}
    groups = {key: [] for key, *_ in _CATEGORIES}
    seen = set()
    summaries = product.get('summaries')
    raw_entries = list(summaries) if isinstance(summaries, list) else []
    warnings = product.get('boxedWarnings')
    if isinstance(warnings, list):
        raw_entries += warnings
    for raw in raw_entries:
        if not isinstance(raw, dict):
            continue
        kind = _category(raw, product.get('market'))
        if kind is None:
            continue
        text = _local(raw.get('text'), lang)
        original = raw.get('sourceText')
        original_provided = isinstance(original, str) and bool(original.strip())
        original = original if original_provided else text
        if not text.strip() and not original.strip():
            continue
        title = str(raw.get('sectionTitle') or '')
        source = _url(raw.get('sourceUrl')) or _url(product.get('sourceUrl'))
        code = str(raw.get('sectionCode') or '')
        section_id = str(raw.get('sectionId') or '')
        identity = (kind, section_id, code, title, text, original, source)
        if identity in seen:
            continue
        seen.add(identity)
        identifier = hashlib.sha256(repr(identity).encode('utf-8')).hexdigest()[:16]
        groups[kind].append({
            'id': identifier, 'title': title, 'text': text or original,
            'sourceText': original, 'sourceUrl': source,
            'sourceIsOriginal': original_provided or product.get('market') != 'KR',
            'sectionCode': code, 'sectionId': section_id,
            'scope': str(raw.get('scope') or 'label-wide'),
            'boxedWarning': kind == 'boxed',
        })
    cards = []
    for key, title_ko, title_en, icon in _CATEGORIES:
        entries = groups[key]
        if not entries:
            continue
        topics = _topics(entries, lang) if key == 'adverse' else []
        count = len(entries)
        if key == 'boxed':
            body = ('중요 경고 원문을 먼저 확인하세요. 적용 환자군과 치료 조건을 함께 읽어 주세요.' if ko
                    else 'Read the boxed warning first, including its patient groups and treatment conditions.')
        elif key == 'adverse' and topics:
            body = ('레이블의 이상반응 항목을 모았어요. 아래 주제와 원문을 함께 살펴보세요.' if ko
                    else 'Explore the label’s adverse-reaction passages using the topics and sources below.')
        elif key == 'adverse':
            body = (f'이상반응 관련 원문 {count}개. 환자군·비교군·발생 빈도를 원문에서 확인하세요.' if ko
                    else f'{count} adverse-reaction source records. Review their patient groups, comparators and reported rates.')
        else:
            bodies = {
                'do_not_use': ('사용하지 말아야 할 조건이 기재돼 있어요. 자신에게 적용되는 조건인지 원문을 확인하세요.',
                               'The label lists do-not-use conditions. Read the original to check which conditions apply.'),
                'interactions': ('함께 쓰는 약에 관한 원문이에요. 약 이름과 병용 조건을 확인해 주세요.',
                                 'Source passages about other medicines. Check the named drugs and conditions of combined use.'),
                'stop_use': ('중단하거나 상담해야 하는 조건을 원문에서 확인하세요. 모든 사람에게 중단을 지시하는 뜻은 아니에요.',
                             'Read the specific stop-use or consultation conditions. This is not an instruction for everyone to stop treatment.'),
                'precautions': ('환자군·상황별 주의 원문이에요. 제목을 눌러 적용 조건을 확인해 주세요.',
                                'Source precautions for particular groups and situations. Open the passages to check their conditions.'),
            }
            body = bodies[key][0 if ko else 1]
        cards.append({'id': key, 'title': title_ko if ko else title_en, 'body': body,
                      'icon': icon, 'topics': topics, 'entries': entries})
    available = bool(cards)
    if not cards:
        cards.append({'id': 'unverified', 'title': '자료 확인 필요' if ko else 'Evidence needs review',
                      'body': ('확인된 이상반응·주의 원문이 없어요. 주의할 점이 없다는 뜻은 아니며 제품 레이블을 확인해 주세요.' if ko
                               else 'No adverse-reaction or precaution text was verified. This does not mean there are no precautions. Check the product label.'),
                      'icon': 'eye', 'topics': [], 'entries': []})
    return {
        'cards': cards, 'counts': {key: len(value) for key, value in groups.items()},
        'sourceCount': sum(len(value) for value in groups.values()),
        'scopeNote': ('레이블 원문을 찾기 위한 간단한 안내예요. 단어 목록은 일부만 표시하며 발생률·위험 순위·개인별 부작용 예측이 아니에요. 환자군·요법과 전체 원문을 함께 확인하세요.' if ko
                      else 'A brief index to the label, not an exhaustive list, event rate, risk ranking or personal side-effect prediction. Check patient groups, regimens and full source passages.'),
        'available': available,
    }
