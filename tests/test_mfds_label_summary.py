from label_safety_ui import mfds_safety_html
from mfds_label_summary import label_points


def section(kind, title, anchor, *blocks):
    return {'kind': kind, 'title': title, 'anchor': anchor,
            'blocks': [{'heading': heading, 'text': text} for heading, text in blocks]}


def test_food_guidance_is_tied_to_the_actual_section_and_formulation():
    injection = section('directions', '용법용량', 'scroll_04',
                        ('투여방법', '이 약은 주 1회 투여하며 식사와 관계없이 하루 중 언제라도 투여할 수 있다.'))
    tablet = section('directions', '용법용량', 'scroll_04',
                     ('투여방법', '이 약은 하루 중 아무때나 공복에 복용해야 한다.'),
                     ('투여방법', '식사 또는 음료를 마시거나 다른 경구 의약품을 복용하기 전 적어도 30분을 기다려야 한다.'))
    professional = section('precautions', '사용상의주의사항', 'scroll_05',
                           ('12. 전문가를 위한 정보', tablet['blocks'][0]['text']),
                           ('1. 경고', '이 약을 투여 받은 환자에서 위장관천공이 발생한 것으로 의심되면 수술을 고려한다.'))
    assert [p['summary'] for p in label_points([injection, professional], 'ko')['food']] == [
        '식사와 관계없이 투여할 수 있습니다.',
    ]
    assert [p['summary'] for p in label_points([tablet], 'en')['food']] == [
        'The label directs you to take it on an empty stomach.',
        'Wait at least 30 minutes after taking it before food, drink or other oral medicines.',
    ]


def test_patient_stop_wording_stays_separate_from_reported_effects():
    question = '이 약은 어떤 이상반응이 나타날 수 있습니까?'
    warnings = section('patient', 'e약은요 정보', 'scroll_99',
                       (question, '호흡곤란이 나타나는 경우 복용을 즉각 중지하고 의사 또는 약사와 상의하십시오.'),
                       (question, '두통, 졸음, 어지러움이 나타날 수 있습니다.'))
    points = label_points([warnings], 'ko')
    assert '호흡곤란' in points['stop_use'][0]['text']
    assert len(points['adverse']) == 1
    assert '호흡곤란' not in points['adverse'][0]['text']
    assert not points['food']


def test_html_has_exact_section_links_and_escapes_source_text():
    warnings = section('patient', 'e약은요 정보', 'scroll_99',
                       ('이 약은 어떤 이상반응이 나타날 수 있습니까?', '두통과 눈부심에 대한 원문 설명입니다. <img src=x>'))
    source = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200400463'
    html = mfds_safety_html([warnings], source, 'en')
    assert source + '#scroll_99' in html
    assert 'Reported side effects' in html
    assert '<img src=x>' not in html
    assert '&lt;img src=x&gt;' in html
