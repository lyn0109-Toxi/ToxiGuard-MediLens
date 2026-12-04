"""Brief condition/action pairs grounded in explicit selected-label wording."""

# Every fragment in a rule must appear together in one precautions section.
# A product name, ingredient name, or mention of a condition does not qualify.
RULES = (
    (
        (
            'children and teenagers who have or are recovering from chicken pox or flu-like symptoms should not use this product',
        ),
        ('수두·독감 유사 증상이 있는 어린이·청소년', '증상이 있거나 회복 중이라면 사용하지 마세요.'),
        ('Children and teens with chickenpox or flu-like symptoms', 'Do not use during symptoms or recovery.'),
    ),
    (
        ('do not use if you have ever had an allergic reaction to this product or any of its ingredients',),
        ('제품이나 성분에 알레르기가 있었던 경우', '이 제품을 사용하지 마세요.'),
        ('Past allergy to this product or an ingredient', 'Do not use this product.'),
    ),
    (
        (
            'may cause severe stomach bleeding. the chance is higher if you',
            'are age 60 or older',
            'have had stomach ulcers or bleeding problems',
            'take a blood thinning (anticoagulant) or steroid drug',
            'take other drugs containing prescription or nonprescription nsaids',
            'have 3 or more alcoholic drinks every day while using this product',
            'take more or for a longer time than directed',
        ),
        (
            '위장 출혈 위험이 더 큰 경우',
            '60세 이상, 위궤양·출혈 병력, 항응고제(혈액 응고를 줄이는 약)·스테로이드·다른 소염진통제 복용, '
            '복용 중 매일 술을 3잔 이상 마시는 경우, 표시된 용량이나 기간을 넘긴 경우에는 위장 출혈 위험이 더 큽니다.',
        ),
        (
            'Higher risk of stomach bleeding',
            'Risk is higher at age 60 or older, after ulcers or bleeding, with blood thinners, steroids or other NSAIDs, '
            'with three or more alcoholic drinks daily during use, or when taking more or using longer than directed.',
        ),
    ),
    (
        ('severe liver damage may occur if you take', 'with other drugs containing acetaminophen'),
        ('아세트아미노펜 중복 복용', '같은 성분이 든 약을 함께 사용하면 심각한 간 손상 위험이 있습니다.'),
        ('Acetaminophen in another medicine', 'Using another medicine with the same ingredient can cause severe liver damage.'),
    ),
    (
        (
            'if pregnant or breast-feeding',
            'ask a health professional before use',
            'not to use aspirin at 20 weeks or later in pregnancy unless definitely directed to do so by a doctor',
        ),
        ('임신·수유 중', '사용 전 의료 전문가에게 문의하세요. 임신 20주 이후에는 의사가 명시적으로 지시한 경우에만 사용하세요.'),
        ('Pregnancy or breastfeeding', 'Ask a health professional before use. At 20 weeks of pregnancy or later, use only if specifically directed by a doctor.'),
    ),
    (
        ('if pregnant or breast-feeding', 'ask a health professional before use'),
        ('임신·수유 중', '사용 전에 의료 전문가에게 문의하세요.'),
        ('Pregnancy or breastfeeding', 'Ask a health professional before use.'),
    ),
    (
        (
            'if sore throat is severe, persists for more than 2 days',
            'is accompanied or followed by fever, headache, rash, nausea, or vomiting, consult a doctor promptly',
        ),
        (
            '목이 아플 때',
            '목 통증이 심하거나 2일 넘게 지속되거나, 발열·두통·발진·메스꺼움·구토가 함께 또는 뒤이어 나타나면 신속히 의사에게 문의하세요.',
        ),
        (
            'Sore throat',
            'Consult a doctor promptly if it is severe, lasts more than two days, or comes with or is followed by fever, headache, rash, nausea or vomiting.',
        ),
    ),
    (
        ('ask a doctor before use if you have kidney disease', 'your doctor should determine if you need a different dose'),
        ('신장 질환이 있는 경우', '사용 전에 의사에게 문의하세요. 의사가 용량 조정이 필요한지 판단합니다.'),
        ('Kidney disease', 'Ask a doctor before use. They should decide whether you need a different dose.'),
    ),
    (
        (
            'ask a doctor before use if you have liver disease heart disease diabetes high blood pressure thyroid disease',
            'trouble urinating due to an enlarged prostate gland',
            'persistent or chronic cough',
            'cough that occurs with too much phlegm',
        ),
        (
            '특정 질환이 있거나 기침이 오래갈 때',
            '간·심장·갑상선 질환, 당뇨, 고혈압, 전립선 비대로 인한 배뇨 곤란, 오래가는 기침이나 가래가 많은 기침이 있으면 사용 전에 의사에게 문의하세요.',
        ),
        (
            'Existing health condition or persistent cough',
            'Ask a doctor before use if you have liver, heart or thyroid disease, diabetes, high blood pressure, trouble urinating from an enlarged prostate, a persistent cough or a cough with a lot of phlegm.',
        ),
    ),
    (
        ('limit the use of caffeine-containing medications, foods, or beverages while taking this product',),
        ('카페인이 든 약·음식·음료', '이 제품을 복용하는 동안 다른 카페인 섭취를 줄이세요.'),
        ('Other sources of caffeine', 'Limit caffeine-containing medicines, foods and drinks while taking this product.'),
    ),
    (
        (
            'remove contact lens before using',
            'do not touch tip of container to any surface',
            'replace cap after using',
        ),
        ('렌즈 착용 및 용기 오염', '사용 전 렌즈를 빼고 용기 끝이 다른 표면에 닿지 않게 하세요. 사용 후 뚜껑을 닫으세요.'),
        ('Contact lenses and keeping the tip clean', 'Remove lenses before use, keep the tip from touching any surface, and replace the cap afterward.'),
    ),
    (
        (
            'following abrupt cessation',
            'myocardial infarction have occurred',
            "warn patients not to interrupt therapy without their physician's advice",
        ),
        ('복용을 중단하려는 경우', '의사와 상의 없이 갑자기 끊지 마세요. 협심증 악화나 심근경색이 보고됐습니다.'),
        ('Stopping treatment', 'Do not stop suddenly without speaking to your doctor. Worsened angina and heart attacks have been reported.'),
    ),
    (
        (
            'may prevent early warning signs of hypoglycemia',
            'especially in patients with diabetes mellitus or children and patients who are fasting',
            'if severe hypoglycemia occurs, patients should be instructed to seek emergency treatment',
        ),
        (
            '저혈당을 알아차리기 어려운 경우',
            '초기 신호가 가려질 수 있습니다. 특히 당뇨가 있거나, 어린이이거나, 금식 중이면 주의하세요. 심한 저혈당이면 응급 진료를 받으세요.',
        ),
        (
            'Low blood sugar may be harder to notice',
            'Early signs may be masked, especially in people with diabetes, children and people fasting. Seek emergency treatment for severe low blood sugar.',
        ),
    ),
    (
        ('to avoid operating automobiles and machinery', "until the patient's response to therapy", 'has been determined'),
        ('운전·기계 조작', '이 약에 몸이 어떻게 반응하는지 알기 전에는 운전이나 기계 조작을 피하세요.'),
        ('Driving or using machinery', 'Avoid driving or using machinery until you know how this medicine affects you.'),
    ),
    (
        ('to inform the physician or dentist before any type of surgery', 'taking metoprolol succinate extended-release tablets'),
        ('수술을 앞둔 경우', '메토프로롤 서방정을 복용 중이라고 수술 전 의사나 치과의사에게 알리세요.'),
        ('Upcoming surgery', 'Tell your doctor or dentist before surgery that you take extended-release metoprolol.'),
    ),
)


def precaution_points(entries, lang):
    """Return a localized set of points matched to the current label only."""
    sections = [
        ' '.join(f'{entry.get("title", "")} {entry["text"]}'.casefold().replace('’', "'").split())
        for entry in entries
    ]
    points = {}
    if any(entry['text'].strip().casefold().rstrip('.') == 'for external use only' for entry in entries):
        title, action = ('외용 전용', '먹거나 마시지 마세요.') if lang == 'ko' else ('External use only', 'Do not take by mouth.')
        points[title] = action
    for fragments, ko, en in RULES:
        if any(all(fragment in section for fragment in fragments) for section in sections):
            title, action = ko if lang == 'ko' else en
            # The more specific pregnancy rule precedes the general rule.
            points.setdefault(title, action)
    return list(points.items())
