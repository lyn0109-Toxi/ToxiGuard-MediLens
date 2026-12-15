"""Conservative, source-linked highlights for a medicine's safety cards.

No network, drug-name inference or patient-risk estimate is used. Reviewed
bilingual phrases require explicit source assertions or directives. Uncertain
passages stay whole-sentence extracts; long/ambiguous records are explicitly
marked for source review. Every point retains the complete original entry.
"""
from __future__ import annotations

import hashlib
import re

from pharmacy import is_safe_source_url
from medilens_label_topics import _has_indexable_mention


_HEADLINES = {
    'boxed': ('중요 경고 핵심', 'Key boxed warnings'),
    'adverse': ('이상반응 핵심', 'Key reported reactions'),
    'do_not_use': ('사용 금기 핵심', 'Key do-not-use conditions'),
    'interactions': ('병용 시 확인할 점', 'Key combination checks'),
    'stop_use': ('중단·상담이 필요한 때', 'When to stop or seek advice'),
    'precautions': ('주의사항 핵심', 'Key precautions'),
    'unverified': ('자료 확인 필요', 'Evidence needs review'),
}


def _matching_text(text):
    """Ignore PDF/SPL word-spacing artifacts only in matching copies.

    The original entry and selected source sentence are never normalized: they
    remain exact evidence, including nonbreaking spaces and soft hyphens.
    """
    return text.replace('\u00ad', '').replace('\u00a0', ' ')


def _has(pattern, text):
    return bool(re.search(pattern, _matching_text(text), re.I))


def _units(text):
    """Return whole source sentences without cutting a numeric/exception clause."""
    output, start = [], 0
    for boundary in re.finditer(r'[.!?][\)\]"”\']*\s+(?=[A-Z가-힣])', text):
        prefix = text[start:boundary.start() + 1]
        if re.search(r'(?:\b(?:e\.g|i\.e|vs|Dr|Mr|Mrs|etc)|(?:\b[A-Za-z]\.)+[A-Za-z])\.$', prefix):
            continue
        output.append(text[start:boundary.end()].strip())
        start = boundary.end()
    output.append(text[start:].strip())
    return [unit for unit in output if unit]


def _positive(text):
    """Decline ambiguous/negated assertions rather than infer clinical negation."""
    return not _has(r'\b(?:no|not|without|neither|absence of|no evidence|not been established|has not been established|'
                    r'causal relationship|not reported|were not|was not|did not|'
                    r'not associated|without evidence|not increased|not increase|'
                    r'no increased|no increase|refer to|see section)\b', text)


def _directive_conflict(text):
    """Decline a paraphrase if its target instruction/condition is negated."""
    return _has(r'\bdo not\s+(?:avoid|stop|seek|ask)|'
                r'\b(?:not|never|without)\s+(?:currently\s+|now\s+)?(?:pregnant|breast.?feeding|taking|allergic|hypersensitiv)|'
                r'\bno history of\s+(?:allerg|hypersensitiv)|'
                r'\b(?:no|not)\s+(?:allergic reaction|hypersensitivity|signs of stomach bleeding|eye pain|vision changes)', text)


def _context(text, title='', explicit=''):
    if explicit:
        return explicit
    tags = []
    for pattern, label in (
        (r'kidney transplant', '신장이식 환자'),
        (r'liver transplant', '간이식 환자'),
        (r'heart transplant', '심장이식 환자'),
        (r'\badults?\b', '성인'),
        (r'children|pediatric', '소아'),
        (r'adolescents?|teenagers?', '청소년'),
        (r'young adults?', '젊은 성인'),
        (r'abnormal liver function|hepatic impairment', '간기능 이상'),
        (r'renal impairment|kidney impairment', '신장기능 저하'),
        (r'prior.*platinum|previous.*platinum', '이전 백금계 치료 이력'),
        (r'non.small cell lung', '비소세포폐암'),
        (r'higher doses|high doses', '높은 용량의 치료'),
        (r'immunosuppressants?', '면역억제제 사용'),
        (r'clinical trials?|clinical studies', '임상시험 조건'),
        (r'postmarketing|post-marketing', '시판 후 보고'),
    ):
        if _has(pattern, text):
            tags.append(label)
    if tags:
        return ' · '.join(tags[:4])
    if 0 < len(title) <= 85 and re.search(r'[가-힣]', title):
        return title
    return '원문에 명시된 대상·조건 확인'


def _entries(card):
    raw = card.get('entries')
    if not isinstance(raw, list):
        return []
    entries = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        text = item.get('sourceText')
        if not isinstance(text, str) or not text.strip():
            text = item.get('text')
        if not isinstance(text, str) or not text.strip():
            continue
        identifier = item.get('id')
        identifier = identifier if isinstance(identifier, str) and identifier else hashlib.sha256(text.encode()).hexdigest()[:16]
        title = item.get('title') if isinstance(item.get('title'), str) else ''
        url = item.get('sourceUrl')
        entries.append({'id': identifier, 'text': text, 'title': title,
                        'url': url if is_safe_source_url(url) else ''})
    return entries


def _point(entry, sentence, title, text, lang, *, context='', kind='reviewed-summary', score=10):
    ko = lang == 'ko'
    return {'title': title[0 if ko else 1], 'text': text[0 if ko else 1],
            'sourceEntryId': entry['id'], 'sourceUrl': entry['url'],
            'sourceText': entry['text'], 'sourceSentence': sentence,
            'context': _context(sentence, entry['title'], context) if ko else
                       (entry['title'] if len(entry['title']) <= 100 else 'Check the source patient groups and conditions'),
            'kind': kind, '_score': score}


def _semaglutide_thyroid_warning(entry, lang):
    """Translate explicit boxed statements, keeping animal and human evidence apart.

    The mixed assertion/uncertainty passage cannot use the general positive-only
    matcher. Each reviewed phrase below requires its complete source assertion;
    neither a product name nor the warning heading is sufficient.
    """
    text = entry['text']
    matching = re.sub(r'\s+', ' ', _matching_text(text)).strip()
    boundary = r'(?:^|[•.!?]\s*)'
    flags = re.I
    points = []

    def clause(pattern):
        found = re.search(boundary + pattern, matching, flags)
        if not found:
            return None
        # Conditions attached to a matched assertion must not disappear.
        end = re.search(r'\.(?:\s|$)', matching[found.end():])
        tail = matching[found.end():found.end() + end.start()] if end else matching[found.end():]
        if _has(r'\bunless\b|\bexcept\b|\bonly if\b|\bif\b|\bwhen\b|\bprovided\b', found.group(0) + tail):
            return None
        return found

    rodent = clause(r'In rodents, semaglutide causes '
                    r'(?P<dose>dose-dependent and treatment-duration-dependent )?'
                    r'thyroid C-cell tumors(?: at clinically relevant exposures)?\.')
    human = clause(r'It is unknown whether [^.!?]{1,160} causes? thyroid C-cell tumors,? '
                   r'including medullary thyroid carcinoma \(MTC\),? in humans as (?:the )?'
                   r'human relevance of semaglutide-induced rodent thyroid C-cell tumors '
                   r'has not been determined')
    # A sentence-boundary match may share the rodent sentence's final period.
    if rodent and human and -1 <= human.start() - rodent.end() <= 8:
        dose = bool(rodent.group('dose'))
        points.append(_point(entry, text,
            ('설치류 종양 관찰·사람 영향 미확인', 'Rodent tumors; human relevance unknown'),
            (('설치류에서 용량·투여기간에 따라 갑상선 C세포 종양이 관찰됐어요. '
              if dose else '설치류에서 갑상선 C세포 종양이 관찰됐어요. ')
             + '사람에게도 생기는지는 확인되지 않았어요.',
             ('In rodents, thyroid C-cell tumors were observed in a dose- and duration-dependent manner. '
              if dose else 'Thyroid C-cell tumors were observed in rodents. ')
             + 'Whether this occurs in humans remains unknown.'),
            lang, score=0, context='설치류 실험 결과와 사람에서의 미확인 위험을 구분'))

    contraindication = clause(r'[^.!?•]{1,100}\b(?:are|is) contraindicated in patients with '
                             r'a personal or family history of MTC or in patients with '
                             r'Multiple Endocrine Neoplasia syndrome type 2\s*\(MEN\s*2\)')
    if contraindication and _positive(contraindication.group(0)):
        points.append(_point(entry, text,
            ('MTC 병력·MEN 2는 금기', 'MTC history or MEN 2 is a contraindication'),
            ('본인 또는 가족의 갑상선 수질암(MTC) 병력이 있거나, 다발성 내분비 종양증 2형(MEN 2)이 있으면 사용 금기예요.',
             'A personal or family history of medullary thyroid carcinoma (MTC), or MEN 2, is a contraindication.'),
            lang, score=1, context='원문에 명시된 MTC 병력·MEN 2 조건'))

    counseling = clause(r'Counsel patients regarding the potential risk for MTC with the use of '
                        r'[^.!?]{1,100} and inform them of symptoms of thyroid tumors '
                        r'\(e\.g\., a mass in the neck, dysphagia, dyspnea, persistent hoarseness\)')
    monitoring = clause(r'Routine monitoring of serum calcitonin or using thyroid ultrasound '
                        r'is of uncertain value for early detection of MTC in patients treated with '
                        r'[^.!?]{1,100}')
    if counseling:
        context = ('정기 칼시토닌 검사·갑상선 초음파의 MTC 조기 발견 가치는 불확실해요.'
                   if monitoring else '원문에 명시된 갑상선 종양 관련 증상 안내')
        points.append(_point(entry, text,
            ('갑상선 관련 증상 안내', 'Thyroid-related symptom counseling'),
            ('목의 멍울·삼킴곤란·호흡곤란·지속되는 쉰 목소리가 안내 대상 증상으로 기재돼요.',
             'The label says to counsel about a neck mass, difficulty swallowing, breathing difficulty and persistent hoarseness.'),
            lang, score=2, context=context))
        if monitoring and lang != 'ko':
            points[-1]['context'] = 'Routine calcitonin monitoring or thyroid ultrasound has uncertain value for early MTC detection.'
    elif monitoring:
        points.append(_point(entry, text,
            ('정기 검사의 조기 발견 가치 불확실', 'Uncertain value of routine monitoring'),
            ('정기적인 칼시토닌 검사나 갑상선 초음파의 MTC 조기 발견 가치는 불확실하다고 설명해요.',
             'The label describes uncertain value of routine calcitonin monitoring or thyroid ultrasound for early MTC detection.'),
            lang, score=3, context='검사가 불필요하다는 뜻은 아니며 원문의 적용 조건 확인'))
    return points


def _reviewed(entry, category, lang):
    """The templates describe the source message, never a user's eligibility."""
    points, text = [], entry['text']
    if category == 'boxed':
        points.extend(_semaglutide_thyroid_warning(entry, lang))
    units = _units(text)

    def add(patterns, title, wording, *, score=10, positive=True, context='', categories=None, whole=False,
            allow_exception=False):
        if categories is not None and category not in categories:
            return
        options = [text] if whole else units
        for unit in options:
            support = (entry['title'] + ' ' + unit) if whole else unit
            if category in ('do_not_use', 'interactions', 'stop_use', 'precautions') and _directive_conflict(support):
                continue
            matching_support = _matching_text(support)
            exception_text = (re.sub(r'\bunless a permanent pacemaker is in place\b', '', matching_support, flags=re.I)
                              if allow_exception else matching_support)
            if _has(r'\bunless\b|\bexcept\b|\bonly if\b', exception_text):
                continue
            if all(_has(pattern, support) for pattern in patterns) and (not positive or _positive(unit)):
                points.append(_point(entry, unit, title, wording, lang, context=context, score=score))
                return

    # A topical calcineurin warning must never inherit the capsule risk claim.
    add([r'long.term safety', r'not.*established'],
        ('장기 안전성 미확립', 'Long-term safety is not established'),
        ('장기간 사용의 안전성이 확립되지 않았다고 경고해요.',
         'The label states that long-term safety has not been established.'),
        positive=False, score=0, categories={'boxed'})
    add([r'causal relationship.*not.*established', r'rare cases of malignanc', r'reported'],
        ('종양 보고·인과관계 미확립', 'Malignancy reports; causality unestablished'),
        ('드문 종양 사례가 보고됐지만 인과관계는 확립되지 않았다고 설명해요.',
         'Rare malignancy cases were reported, but a causal relationship has not been established.'),
        positive=False, score=1, categories={'boxed'})
    add([r'continuous long.term use', r'(?:should be avoided|avoid)'],
        ('지속적인 장기 사용 피하기', 'Avoid continuous long-term use'),
        ('지속적인 장기 사용은 피하라는 안내가 있어요.',
         'The label advises avoiding continuous long-term use.'),
        score=2, categories={'boxed'}, context='원문에 지정된 제형·적용 부위 조건')

    add([r'increased risk', r'serious infections', r'malignanc'],
        ('심각한 감염·종양 위험 경고', 'Serious infection and malignancy warning'),
        ('원문은 해당 면역억제 치료에서 심각한 감염·종양 위험 증가를 경고해요.',
         'The source warns of increased serious infection and malignancy risk with the stated immunosuppressive treatment.'),
        score=0, categories={'boxed'}, context='원문에 기재된 면역억제제·치료 조건')
    add([r'treatment.related mortality', r'increased in patients', r'liver function|higher doses|platinum'],
        ('특정 치료 조건의 사망 위험', 'Mortality warning in specified conditions'),
        ('간기능 이상·높은 용량 등 원문에 지정된 조건에서 치료 관련 사망 위험이 증가한다고 경고해요.',
         'Treatment-related mortality is increased under specified conditions, including abnormal liver function or higher doses.'),
        score=0, categories={'boxed'})
    add([r'Do not administer Docetaxel Injection to patients with neutrophil counts',
         r'<\s*1500\s*cells\s*/\s*mm\s*(?:3|³)'],
        ('호중구 수치 제한', 'Neutrophil-count restriction'),
        ('호중구 수치가 원문 기준보다 낮으면 도세탁셀을 투여하지 않는 조건이에요.',
         'The source says not to administer docetaxel below the stated neutrophil threshold.'),
        positive=False, score=1, categories={'boxed'}, context='원문 기준: <1500 cells/mm³')
    add([r'Do not administer Docetaxel Injection', r'history of severe hypersensitivity reactions',
         r'docetaxel or to other drugs formulated with polysorbate 80'],
        ('심한 과민반응 병력', 'History of severe hypersensitivity'),
        ('도세탁셀 또는 폴리소르베이트 80 제제에 심한 과민반응 병력이 있으면 투여하지 않는 조건이에요.',
         'Do not administer with a history of severe hypersensitivity to docetaxel or drugs formulated with polysorbate 80.'),
        positive=False, score=2, categories={'boxed'}, context='원문에 지정된 약·제형의 심한 과민반응 병력')
    add([r'Severe fluid retention occurred', r'despite.*dexamethasone premedication'],
        ('전처치 후에도 체액저류 보고', 'Fluid retention despite premedication'),
        ('덱사메타손 전처치에도 심한 체액저류가 보고됐다고 설명해요.',
         'The source reports severe fluid retention despite dexamethasone premedication.'),
        score=3, categories={'boxed', 'precautions'}, context='원문에 명시된 치료·전처치 조건의 보고')
    add([r'lactic acidosis', r'fatal|death|life.threatening|risk'],
        ('젖산산증 관련 중요 경고', 'Important lactic-acidosis warning'),
        ('원문은 젖산산증과 그 심각한 결과를 경고해요. 위험 요인·발생 조건을 함께 확인해요.',
         'The source warns about lactic acidosis and serious outcomes; its risk factors and conditions remain important.'),
        score=1, categories={'boxed', 'precautions'})
    add([r'increas(?:e|ed|es).{0,50}risk', r'cardiovascular thrombotic|myocardial infarction|stroke'],
        ('심혈관 사건 위험 경고', 'Cardiovascular-event warning'),
        ('원문에 심혈관 사건 위험 증가에 관한 경고가 있어요. 치료 기간·환자군 조건을 함께 확인해요.',
         'The source warns of increased cardiovascular-event risk, with treatment and patient-group conditions.'),
        score=2, categories={'boxed', 'precautions'})
    add([r'increas(?:e|ed|es).{0,50}risk', r'gastrointestinal', r'bleeding|ulceration|perforation'],
        ('위장관 출혈·손상 경고', 'Gastrointestinal bleeding or injury warning'),
        ('원문에 위장관 출혈·궤양 등 심각한 손상 위험 경고가 있어요.',
         'The source warns about serious gastrointestinal injury, including bleeding or ulcers.'),
        score=3, categories={'boxed', 'precautions'})
    add([r'suicid(?:al|ality)', r'increas(?:e|ed|es).{0,65}risk'],
        ('자살 생각·행동 관련 경고', 'Suicidal-thought and behavior warning'),
        ('원문에 지정된 연령·치료 조건에서 자살 생각·행동 위험 증가를 경고해요.',
         'The source warns about increased suicidal thoughts or behavior in its specified age and treatment groups.'),
        score=1, categories={'boxed', 'precautions'})
    add([r'abrupt cessation', r'exacerbations of angina', r'myocardial infarction'],
        ('갑작스러운 중단 관련 위험', 'Risk with abrupt discontinuation'),
        ('일부 베타차단제를 갑자기 중단한 뒤 협심증 악화·심근경색이 보고됐다고 설명해요.',
         'The source reports worsening angina and some heart attacks after abrupt cessation of certain beta blockers.'),
        score=1, categories={'boxed', 'precautions'}, context='갑작스러운 중단의 위험 · 중단 방법은 의료진과 확인')
    add([r'assess for ketoacidosis', r'regardless of.*blood glucose', r'patients.*signs and symptoms.*metabolic acidosis'],
        ('혈당과 별개로 케톤산증 확인', 'Assess ketoacidosis regardless of glucose'),
        ('심한 대사성 산증에 맞는 증상이 있으면 혈당 수치와 관계없이 케톤산증을 평가하라는 안내예요.',
         'With symptoms consistent with severe metabolic acidosis, the source says to assess ketoacidosis regardless of blood glucose.'),
        score=0, categories={'precautions'}, context='원문에 지정된 대사성 산증 의심 증상이 있는 경우')
    add([r'impaired renal function', r'elderly', r'loop diuretics', r'(?:increased|higher) risk.*volume depletion'],
        ('특정 환자군의 체액량 감소 위험', 'Volume depletion in specified risk groups'),
        ('신장기능 저하·고령·루프이뇨제 사용 등 원문에 지정된 조건에서 체액량 감소 위험이 높아질 수 있어요.',
         'Volume-depletion risk may be higher with the stated renal-function, age or loop-diuretic conditions.'),
        score=1, categories={'precautions'}, context='신장기능 기준·연령·이뇨제 병용 조건은 원문 확인')
    add([r'risk of hypoglycemia', r'increas', r'in combination with insulin secretagogues.*or insulin|with insulin secretagogues or insulin'],
        ('인슐린·분비촉진제 병용 시 저혈당', 'Hypoglycemia with insulin-related therapy'),
        ('인슐린이나 인슐린 분비촉진제와 함께 쓸 때 저혈당 위험이 높아질 수 있다고 설명해요.',
         'The source describes increased hypoglycemia risk with insulin or insulin secretagogues.'),
        score=2, categories={'precautions', 'interactions'})

    # Explicit, source-defined do-not-use conditions retain their exceptions.
    directive = _has(r'do not use|contraindicat', entry['title'] + ' ' + text) and not _has(r'not contraindicated', text)
    if category == 'do_not_use' and directive:
        # This full reviewed contraindication list contains an exception for
        # sick-sinus syndrome only. It must not suppress the separate severe
        # bradycardia/AV-block/shock/heart-failure conditions, nor extend that
        # pacemaker exception to those other conditions.
        known_cardiac_list = [r'severe bradycardia', r'second or third degree heart block',
                              r'cardiogenic shock', r'decompensated heart failure',
                              r'sick sinus syndrome\s*\(unless a permanent pacemaker is in place\)']
        add(known_cardiac_list,
            ('심한 서맥·2·3도 심장차단', 'Severe bradycardia or second-/third-degree block'),
            ('심한 서맥이나 2·3도 심장차단이 사용 금기 조건으로 기재돼 있어요.',
             'Severe bradycardia and second- or third-degree heart block are listed as contraindications.'),
            positive=False, score=0, allow_exception=True,
            context='심박동기 예외가 붙은 동기능부전 조건과 구분')
        add(known_cardiac_list,
            ('심인성 쇼크·비보상성 심부전', 'Cardiogenic shock or decompensated heart failure'),
            ('심인성 쇼크나 비보상성 심부전이 사용 금기 조건으로 기재돼 있어요.',
             'Cardiogenic shock and decompensated heart failure are listed as contraindications.'),
            positive=False, score=1, allow_exception=True,
            context='원문에 명시된 심장 상태의 금기 조건')
        add([r'MAOI|monoamine oxidase inhibitor', r'2 weeks after stopping|two weeks after stopping', r'now taking|currently taking'],
            ('MAOI 복용 중·중단 후 2주', 'MAOI use and the two-week interval'),
            ('MAOI를 복용 중이거나 중단 후 2주 이내인 경우 사용하지 않는 조건이에요.',
             'Do-not-use conditions include taking an MAOI now or being within two weeks after stopping it.'),
            positive=False, score=0, whole=True, context='현재 복용 여부와 중단 후 기간 확인')
        add([r'with any other drug containing acetaminophen'],
            ('아세트아미노펜 중복 사용 금기', 'Do not combine acetaminophen products'),
            ('아세트아미노펜이 든 다른 약과 함께 사용하지 말라는 조건이에요.',
             'The label says not to use this with another medicine containing acetaminophen.'),
            positive=False, score=1, whole=True, context='처방약·일반약을 포함한 성분 중복')
        add([r'if.*(?:allergic reaction|hypersensitivity)|patients with.*hypersensitivity|history of.*hypersensitivity|^\s*Hypersensitivity to'],
            ('과민반응·알레르기 병력', 'Hypersensitivity or allergy history'),
            ('원문에 지정된 약·성분에 과민반응이 있는 경우 사용 금기 조건이 있어요.',
             'Do-not-use conditions include hypersensitivity to the medicines or ingredients specified in the source.'),
            positive=False, score=4, context='알레르기 대상 성분·제형은 근거에서 확인')
        add([r'severe bradycardia'],
            ('심한 서맥', 'Severe bradycardia'),
            ('심한 서맥이 사용 금기 조건으로 기재돼 있어요.',
             'Severe bradycardia is listed as a contraindication.'),
            positive=False, score=1)
        add([r'sick sinus syndrome', r'unless.*permanent pacemaker'],
            ('동기능부전과 심박동기 예외', 'Sick-sinus and pacemaker exception'),
            ('동기능부전은 금기 조건이며, 영구 심박동기가 있는 경우의 예외가 함께 기재돼요.',
             'Sick-sinus syndrome is a contraindication, with an exception when a permanent pacemaker is in place.'),
            positive=False, score=2, context='심박동기 예외는 동기능부전 조건에 해당', allow_exception=True)
        add([r'neutrophil counts', r'<\s*1500\s*cells\s*/\s*mm\s*(?:3|³)'],
            ('호중구 수치 제한', 'Neutrophil-count restriction'),
            ('호중구 수치가 원문 기준보다 낮으면 사용 금기 조건이에요.',
             'Neutrophil counts below the stated source threshold are a contraindication.'),
            positive=False, score=1, context='원문 기준: <1500 cells/mm³')
        add([r'solution changes colou?r|becomes cloudy'],
            ('용액 변색·혼탁', 'Discolored or cloudy solution'),
            ('용액 색이 변하거나 뿌옇게 된 경우 사용하지 않는 조건이에요.',
             'Do not use if the solution changes color or becomes cloudy.'),
            positive=False, score=0)

    if category == 'stop_use':
        add([r'allergic reaction occurs[.!?]\s*Seek medical help right away[.!?]'],
            ('알레르기 반응 발생', 'An allergic reaction occurs'),
            ('알레르기 반응이 생기면 중단하고 즉시 의료 도움을 받으라는 안내예요.',
             'If an allergic reaction occurs, the source says to stop use and seek medical help right away.'),
            positive=False, whole=True, score=0, context='알레르기 반응이 생기는 경우')
        add([r'signs of stomach bleeding', r'vomit blood|bloody or black stools'],
            ('위출혈 징후 발생', 'Signs of stomach bleeding'),
            ('토혈·혈변·검은 변 등 위출혈 징후는 중단·상담 조건으로 기재돼요.',
             'Signs such as vomiting blood or bloody/black stools are listed as stop-use and consultation conditions.'),
            positive=False, whole=True, score=1, context='원문에 열거된 출혈 징후가 있는 경우')
        add([r'eye pain', r'changes in vision'],
            ('눈 통증·시력 변화', 'Eye pain or vision changes'),
            ('눈 통증이나 시력 변화가 생기는 경우 중단·상담 안내가 있어요.',
             'The source advises stopping and seeking advice if eye pain or vision changes occur.'),
            positive=False, whole=True, score=1, context='악화·지속 기간 등 나머지 조건도 원문 확인')
        add([r'pain, nasal congestion or cough gets worse or lasts more than 7 days'],
            ('통증·코막힘·기침 악화 또는 7일 초과', 'Worse pain, congestion or cough; over seven days'),
            ('통증·코막힘·기침이 악화되거나 7일 넘게 지속되면 중단·상담 조건이에요.',
             'Worsening pain, congestion or cough, or persistence over seven days, is a stop-use and consultation condition.'),
            positive=False, whole=True, score=2, context='통증·코막힘·기침의 악화·지속 기간 조건')
        add([r'fever gets worse or lasts more than 3 days'],
            ('발열 악화 또는 3일 초과', 'Worse fever or fever over three days'),
            ('발열이 악화되거나 3일 넘게 지속되면 중단·상담 조건이에요.',
             'Worsening fever or fever lasting more than three days is a stop-use and consultation condition.'),
            positive=False, whole=True, score=3, context='발열의 악화·지속 기간 조건')
        add([r'worsens or persists for more than 72 hours'],
            ('악화 또는 72시간 초과 지속', 'Worsening or persistence over 72 hours'),
            ('상태가 악화되거나 72시간 넘게 지속되면 중단·상담 조건이에요.',
             'Worsening or persistence beyond 72 hours is a stop-use and consultation condition.'),
            positive=False, whole=True, score=2, context='원문에 지정된 증상의 악화·지속 기간 조건')

    if category in ('interactions', 'precautions'):
        add([r'strong inhibitors of CYP2D6', r'double metoprolol concentrations'],
            ('CYP2D6 억제제 병용 시 농도 상승', 'Metoprolol levels rise with CYP2D6 inhibitors'),
            ('강한 CYP2D6 억제제와 함께 쓸 때 메토프로롤 농도가 높아질 수 있다고 설명해요.',
             'The source explains that strong CYP2D6 inhibitors can increase metoprolol concentrations.'),
            score=1, context='원문에 지정된 CYP2D6 억제제를 함께 쓰는 경우')
        add([r'concomitant use with beta.blockers', r'increase the risk of bradycardia'],
            ('일부 병용약과 서맥 위험', 'Bradycardia risk with specified combinations'),
            ('원문에 지정된 약을 베타차단제와 함께 쓸 때 서맥 위험이 높아질 수 있다고 설명해요.',
             'The source describes increased bradycardia risk when its specified drugs are combined with beta blockers.'),
            score=2, context='약 이름·병용 조건을 원문에서 함께 확인')
        add([r'blood levels of tacrolimus may increase', r'concomitant use with cannabidiol'],
            ('칸나비디올 병용 시 농도 상승', 'Tacrolimus levels may rise with cannabidiol'),
            ('칸나비디올과 함께 쓸 때 타크로리무스 혈중농도가 높아질 수 있다고 설명해요.',
             'The source says tacrolimus blood levels may rise with concomitant cannabidiol.'),
            score=1, context='칸나비디올(CBD)을 함께 사용하는 경우')
        add([r'docetaxel', r'concomitant use', r'inhibit CYP3A4', r'increase exposure', r'should be avoided'],
            ('CYP3A4 억제제 병용 피하기', 'Avoid specified CYP3A4-inhibitor combinations'),
            ('도세탁셀과 CYP3A4 억제제를 함께 쓰면 노출량이 늘어날 수 있어 병용을 피하라는 안내예요.',
             'The source advises avoiding docetaxel with CYP3A4-inhibiting drugs because exposure may increase.'),
            score=1, context='원문에 지정된 CYP3A4 억제제 병용 조건')
        add([r'warfarin', r'ask a doctor or pharmacist before use'],
            ('와파린 복용 시 사전 상담', 'Check before use with warfarin'),
            ('와파린을 복용하고 있다면 사용 전 의사·약사와 확인하라는 안내예요.',
             'The source says to ask a doctor or pharmacist before use if taking warfarin.'),
            positive=False, whole=True, score=1, context='와파린을 복용 중인 경우')
        add([r'^\s*Avoid grapefruit(?: or grapefruit juice)?\s*[.!?]\s*$'],
            ('자몽·자몽주스 피하기', 'Avoid grapefruit products'),
            ('자몽 또는 자몽주스를 피하라는 안내가 있어요.',
             'The source advises avoiding grapefruit or grapefruit juice.'),
            positive=False, score=2)
        add([r'ask a doctor before use', r'liver disease'],
            ('간질환이 있는 경우', 'Existing liver disease'),
            ('간질환이 있다면 사용 전 의사와 확인하라는 조건이 있어요.',
             'The source says to ask a doctor before use if you have liver disease.'),
            positive=False, whole=True, score=3, context='간질환이 있는 경우의 사용 전 확인')
        add([r'ask a doctor before use if you have kidney disease'],
            ('신장질환이 있으면 사용 전 상담', 'Ask before use with kidney disease'),
            ('신장질환이 있다면 사용 전 의사와 확인하라는 안내예요.',
             'The source says to ask a doctor before use if you have kidney disease.'),
            positive=False, whole=True, score=1, context='신장질환이 있는 경우의 사용 전 상담')
        add([r'Do not use if you have ever had an allergic reaction'],
            ('알레르기 병력 시 사용하지 않기', 'Do not use with the stated allergy history'),
            ('이 약이나 그 성분에 알레르기 반응을 겪은 적이 있으면 사용하지 말라는 안내예요.',
             'The source says not to use if you have ever had an allergic reaction to this product or its ingredients.'),
            positive=False, score=0, context='원문에 지정된 약·성분의 알레르기 병력')
        add([r'do not take at the same time as aluminum or magnesium antacids'],
            ('알루미늄·마그네슘 제산제와 시간 구분', 'Do not take simultaneously with specified antacids'),
            ('알루미늄·마그네슘 제산제와 동시에 복용하지 말라는 안내예요.',
             'The source says not to take it at the same time as aluminum or magnesium antacids.'),
            positive=False, score=2)
        add([r'do not take with fruit juices'],
            ('과일주스와 함께 복용하지 않기', 'Do not take with fruit juices'),
            ('과일주스와 함께 복용하지 말라는 안내가 있어요.',
             'The source says not to take it with fruit juices.'),
            positive=False, score=3)
        add([r'if pregnant or breast.?feeding,?\s*ask a health professional before use'],
            ('임신·수유 중 사전 확인', 'Check before use in pregnancy or breastfeeding'),
            ('임신·수유 중이면 사용 전 의료전문가와 확인하라는 안내예요.',
             'The source says to ask a health professional before use if pregnant or breastfeeding.'),
            positive=False, whole=True, score=3, context='임신 또는 수유 중인 경우')

    # Reported reactions, not incidence labels or a claim of personal causation.
    if category == 'adverse':
        groups = (
            (('nausea', '메스꺼움'), ('diarrh(?:ea|oea)', '설사'), ('vomiting', '구토'), ('constipation', '변비')),
            (('dizziness', '어지러움'), ('headache', '두통'), ('fatigue|tiredness', '피로'), ('somnolence|drowsiness', '졸림')),
            (('rash', '발진'), ('pruritus|itching', '가려움'), ('dyspnea|shortness of breath', '호흡곤란')),
        )
        for group_number, group in enumerate(groups):
            for unit in units:
                if not _positive(unit) or _has(r'\brats?\b|\bmice\b|\banimals?\b|\bin vitro\b|\bunless\b|\bexcept\b|\bonly if\b', unit):
                    continue
                if not _has(r'adverse (?:reactions?|events?)|side effects?|reported|observed', unit):
                    continue
                # A list consisting only of references is not an occurrence assertion.
                if _has(r'discussed.*elsewhere|described.*elsewhere|described in.*sections|discussed in.*sections|\[see', unit) and not _has(r'(?:were|was|have been) reported|most common|most frequent|observed in', unit):
                    continue
                names = [(pattern, name) for pattern, name in group
                         if _has_indexable_mention(unit, r'\b(?:' + pattern + r')\b')]
                if not names:
                    continue
                ko_names = '·'.join(name for _, name in names[:3])
                en_names = ', '.join(re.search(r'\b(?:' + pattern + r')\b', unit, re.I).group(0).lower() for pattern, _ in names[:3])
                points.append(_point(entry, unit,
                    (ko_names + ' 보고', 'Reports of ' + en_names),
                    ('원문 이상반응 항목에 ' + ko_names + ' 등이 보고돼 있어요. 빈도·대상군은 원문 조건을 따릅니다.',
                     'The source reaction passage reports ' + en_names + '; rates and patient groups depend on the original context.'),
                    lang, score=5 + group_number))
                break
    return points


def _extract(entry, lang, category=None):
    if category == 'boxed' and lang == 'ko' and not re.search(r'[가-힣]', entry['text']):
        # Do not silently present an untranslated English passage as a Korean
        # highlight. The complete English evidence remains linked separately.
        return _point(entry, entry['text'],
                      ('한국어 요약 확인 필요', 'Korean summary needs review'),
                      ('이 경고는 한국어 요약이 준비되지 않았어요. 공식 영어 원문에서 전체 내용을 확인해 주세요.',
                       'A reviewed Korean summary is not available. Review the complete official English source.'),
                      lang, kind='source-needed', score=90,
                      context='공식 영어 원문의 대상·예외·기간 확인')
    # Whole sentences only: no ellipses, substrings or detached "unless" clauses.
    units = _units(entry['text'])
    # Action-bearing statements help more than a short technical opening such
    # as "X is a CYP3A4 substrate". They remain complete source sentences.
    units.sort(key=lambda unit: 0 if _has(r'\bavoid|\bmonitor|\bask|\bstop|\bseek|\bcontraindicat|should not|do not', unit) else 1)
    for unit in units:
        if not 24 <= len(unit) <= 340:
            continue
        matching = _matching_text(unit).strip()
        heading = _matching_text(entry['title']).strip()
        if heading and matching.rstrip('.:!?').casefold() == heading.rstrip('.:!?').casefold():
            continue
        if re.fullmatch(r'(?:BOXED\s+)?WARNING(?:\s*[:.—-]\s*|\s+)[^a-z가-힣]+', matching):
            continue
        if _has(r'^(?:see|refer to|table\s*\d|figure\s*\d)|^\d+(?:\.\d+)?\s*$', unit):
            continue
        if _has(r'^(?:however|therefore|in addition|these|this|such|it|they)\b', unit):
            continue
        return _point(entry, unit,
                      ('원문 핵심문장', 'Key source sentence'), (unit, unit), lang,
                      kind='source-extract', score=50)
    return _point(entry, entry['text'],
                  ('조건·수치가 긴 항목', 'A condition-rich source passage'),
                  ('대상·예외·수치 조건이 긴 항목이에요. 연결된 원문 전체에서 조건을 확인해 주세요.',
                   'This passage contains detailed conditions, exceptions or numbers. Open its complete source to review them.'),
                  lang, kind='source-needed', score=90)


def summarize_label_card(card, lang='ko'):
    """Return at most three short highlights tied to complete original entries.

    ``kind`` is ``reviewed-summary``, ``source-extract`` or ``source-needed``.
    ``sourceText`` always preserves the entire original source entry; its ID
    selects the source record in the renderer. Counts refer to source records,
    not the number of conditions, occurrence rates or clinical significance.
    """
    card = card if isinstance(card, dict) else {}
    lang = 'ko' if lang == 'ko' else 'en'
    category = card.get('id')
    entries = _entries(card)
    candidates = []
    for index, entry in enumerate(entries):
        reviewed = _reviewed(entry, category, lang)
        for point in reviewed or [_extract(entry, lang, category)]:
            candidates.append((point['_score'], index, point))
    candidates.sort(key=lambda item: (item[0], item[1]))
    points, seen = [], set()
    for _, _, point in candidates:
        identity = (point['title'], point['text'])
        if identity in seen:
            continue
        seen.add(identity)
        points.append({key: value for key, value in point.items() if key != '_score'})
        if len(points) == 3:
            break
    covered = len({point['sourceEntryId'] for point in points if point['kind'] != 'source-needed'})
    headline = _HEADLINES.get(category, ('원문 핵심', 'Source highlights'))
    return {'headline': headline[0 if lang == 'ko' else 1], 'points': points,
            'sourceCount': len(entries), 'coveredEntryCount': covered,
            'remainingEntryCount': max(0, len(entries) - covered),
            'scopeNote': ('선택한 레이블 원문의 일부 핵심 내용이에요. 대상·예외·기간 조건과 전체 원문을 함께 확인하세요.' if lang == 'ko' else
                          'Selected highlights from this label. Review patient groups, exceptions, time conditions and the full source.'),
            'available': bool(entries)}
