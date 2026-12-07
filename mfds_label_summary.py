"""Select brief, source-scoped points from an exact MFDS product record."""
import re


_ADVERSE = re.compile(r'^(?:\d+\.\s*)?(?:약물\s*)?이상\s*(?:반응|사례)\s*\.?$')
_FOOD = re.compile(r'자몽|과일\s*주스|음주|알코올(?:은|을|과|이|\s*음료)|(?<![가-힣])술을|식사|식전|식후|공복|빈\s*속')
_FOOD_ACTION = re.compile(r'복용|투여|상의|상담|흡수|효과|혈중농도|피하')
_STOP = re.compile(r'(?:복용|사용|투여)(?:을|를)?\s*(?:즉시\s*|즉각\s*)?(?:중단|중지)')

# Match the full context in one official paragraph. Do not carry advice between items.
_REVIEWED = (
    ('food', 'directions', '', ('식사와 관계없이', '언제라도 투여할 수 있다'),
     '식사와 관계없이 투여할 수 있습니다.', 'The label allows use with or without meals.'),
    ('food', 'directions', '', ('아무때나 공복에 복용해야 한다',),
     '공복에 복용하도록 안내합니다.', 'The label directs you to take it on an empty stomach.'),
    ('food', 'directions', '', ('식사 또는 음료를 마시거나 다른 경구 의약품을 복용하기 전', '적어도 30분을 기다려야'),
     '복용 후 음식·음료 또는 다른 먹는 약을 섭취하기까지 최소 30분을 기다리세요.',
     'Wait at least 30 minutes after taking it before food, drink or other oral medicines.'),
    ('food', 'precautions', '상호작용', ('자몽주스 섭취시', '혈중농도가 상승', '신장애 등의 이상반응'),
     '자몽주스는 혈중 약물 농도를 높여 신장 이상 등 부작용의 위험을 높일 수 있습니다.',
     'Grapefruit juice can raise drug levels and increase the risk of adverse reactions such as kidney problems.'),
    ('food', 'precautions', '경고', ('매일 세잔 이상 정기적으로 술을 마시는', '의사 또는 약사와 상의', '위장출혈'),
     '매일 술을 3잔 이상 마시는 사람은 이 약이나 다른 해열진통제 복용 전 의사·약사와 상의하세요. 위장 출혈 위험이 있습니다.',
     'People who routinely have three or more drinks daily should ask a doctor or pharmacist before using this or another pain reliever or fever reducer. Stomach bleeding can occur.'),
    ('food', 'directions', '', ('만 12세 이상 청소년', '공복시 투여는 피하는 것이 바람직하다'),
     '12세 이상 청소년의 용법에서는 공복 복용을 피하도록 안내합니다.',
     'The directions for adolescents aged 12 and older advise avoiding use on an empty stomach.'),
    ('food', 'patient', '약 또는 음식', ('자몽주스, 오렌지 및 사과주스', '효과를 감소', '물과 함께 복용'),
     '자몽·오렌지·사과 주스는 약효를 떨어뜨릴 수 있습니다. 물과 함께 복용하도록 안내합니다.',
     'Grapefruit, orange and apple juice can reduce the effect. The MFDS guide recommends taking it with water.'),
    ('adverse', 'precautions', _ADVERSE, ('가장 빈번히 나타나는 이상반응은 진전, 두통, 설사, 고혈압, 구역 그리고 신기능 장애', '타크로리무스'),
     '허가자료가 인용한 일반형 타크로리무스 연구에서 손떨림, 두통, 설사, 고혈압, 메스꺼움, 신장 기능 이상이 자주 보고됐습니다.',
     'Studies of the immediate-release form cited in the label commonly reported tremor, headache, diarrhea, high blood pressure, nausea and kidney problems.'),
    ('adverse', 'precautions', _ADVERSE, ('성인 환자', '가장 빈번하게 보고된 약물이상반응은 오심, 설사, 변비 및 구토'),
     '성인 임상시험에서는 메스꺼움, 설사, 변비, 구토 같은 소화기 증상이 가장 자주 보고됐습니다.',
     'In adult trials, the most frequently reported effects were digestive symptoms such as nausea, diarrhea, constipation and vomiting.'),
    ('adverse', 'precautions', _ADVERSE, ('다른 경구 혈당 강하제의 병용요법', '구역 (매우 흔하게), 설사 (매우 흔하게) 및 구토 (흔하게)'),
     '단독 또는 다른 먹는 혈당강하제와 함께 사용한 임상시험에서 메스꺼움·설사는 매우 흔하게, 구토는 흔하게 보고됐습니다.',
     'In trials of use alone or with other oral diabetes medicines, nausea and diarrhea were very common and vomiting was common.'),
    ('precautions', 'precautions', '경고', ('면역억제제의 사용으로 인한 감염에 대한 감수성의 증가', '림프종의 발생 가능성', '치료 경험이 있는 의사'),
     '감염과 림프종 위험 때문에 면역억제 치료 경험이 있는 의료진의 관찰이 필요하다고 경고합니다.',
     'The label warns of infection and lymphoma risk and calls for monitoring by clinicians experienced in immunosuppression.'),
    ('precautions', 'precautions', '경고', ('타크로리무스 일반형 제제', '서방형 타크로리무스', '이식 전문가의 엄격한 감독'),
     '일반형과 서방형을 바꿔 복용하면 이식 거부 등 중대한 문제가 생길 수 있습니다. 제형 변경은 이식 전문가 감독하에 이뤄져야 합니다.',
     'Mixing up immediate-release and extended-release formulations can cause serious harm, including transplant rejection. Formulation changes require transplant specialist oversight.'),
    ('stop_use', 'precautions', '복용을 즉각 중지', ('위장출혈', '혈변', '토혈', '흑변'),
     '혈변, 피를 토하거나 검은 변이 나오면 복용을 즉시 중단하고 의료진이나 약사에게 문의하세요.',
     'If you have blood in your stool, vomit blood, or pass black stools, stop taking this medicine and consult a clinician or pharmacist.'),
    ('stop_use', 'precautions', '신중히 투여', ('만약 췌장염이 의심되면', '투여를 중단시켜야', '급성 췌장염이 확진되면 이 약을 재투여하지 않는다'),
     '췌장염이 의심되면 투여를 중단하고, 급성 췌장염이 확인된 경우 다시 사용하지 않도록 안내합니다.',
     'The label directs stopping treatment if pancreatitis is suspected and says to avoid restarting if acute pancreatitis is confirmed.'),
)


def _excerpt_category(kind, heading, text):
    """Use complete short excerpts only, keeping instructions in their label category."""
    if kind == 'patient':
        if '이상반응' in heading:
            return 'stop_use' if _STOP.search(text) else 'adverse'
        if '반드시 알아야' in heading or '사용상 주의사항' in heading:
            if _STOP.search(text):
                return 'stop_use'
            if not (_FOOD.search(text) and _FOOD_ACTION.search(text)):
                return 'precautions'
        if '약 또는 음식' not in heading:
            return None
    elif kind == 'precautions':
        if ('중지하고' in heading or '중단하고' in heading) and len(heading) <= 150:
            return 'stop_use'
        if _ADVERSE.fullmatch(heading):
            if ('아래와 같다' not in text
                    and re.search(r'가장\s*(?:빈번|흔).{0,55}(?:이상\s*반응|약물이상반응|보고)', text)):
                return 'adverse'
            return None
        if re.match(r'^\d+\.\s*다음 환자에는 (?:투여하지 말|신중히 투여)', heading):
            return 'precautions'
        if not ('상호작용' in heading or re.fullmatch(r'(?:\d+\.\s*)?경고', heading)):
            return None
    elif kind != 'directions':
        return None

    if _FOOD.search(text) and _FOOD_ACTION.search(text):
        # Unreviewed directions often depend on the preceding age/indication block.
        if kind != 'directions' or re.match(r'이 약은\s+(?:식사와|공복에)', text):
            return 'food'
    return None


def label_points(sections, lang):
    """Return localized takeaways plus exact prose, headings and section links."""
    reviewed = {key: [] for key in ('food', 'adverse', 'stop_use', 'precautions')}
    excerpts = {key: [] for key in reviewed}
    for section in sections:
        kind = section['kind']
        for block in section['blocks']:
            heading, text = block['heading'], block['text']
            item = {**block, 'anchor': section['anchor'], 'title': section['title']}
            matched = False
            for key, section_kind, scope, fragments, ko, en in _REVIEWED:
                in_scope = scope in heading if isinstance(scope, str) else bool(scope.fullmatch(heading))
                if kind == section_kind and in_scope and all(fragment in text for fragment in fragments):
                    reviewed[key].append({**item, 'summary': ko if lang == 'ko' else en})
                    matched = True
                    break
            if not matched and 12 <= len(text) <= 240 and not text.endswith(('참조', ':')):
                key = _excerpt_category(kind, heading, text)
                if key:
                    excerpts[key].append({**item, 'summary': ''})

    points = {}
    for key in reviewed:
        selections = {}
        for item in [*reviewed[key], *excerpts[key]]:
            selections.setdefault(item['summary'] or item['text'], item)
        points[key] = list(selections.values())[:2]
    return points
