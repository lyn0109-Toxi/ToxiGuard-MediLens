"""Build the Korean case-study PDF from captured public-label evidence."""
from pathlib import Path
from xml.sax.saxutils import escape
import json

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = ROOT / 'output/pdf/medilens-us-case-study-2026-12-09.pdf'
pdfmetrics.registerFont(TTFont('AppleGothic', '/System/Library/Fonts/Supplemental/AppleGothic.ttf'))
INK, TEAL = colors.HexColor('#173743'), colors.HexColor('#167c7e')
BODY = ParagraphStyle('body', fontName='AppleGothic', fontSize=9.3, leading=14.2, textColor=INK, wordWrap='CJK', spaceAfter=7)
SMALL = ParagraphStyle('small', parent=BODY, fontSize=7.5, leading=11, spaceAfter=4)
TITLE = ParagraphStyle('title', parent=BODY, fontSize=24, leading=34, spaceAfter=16)
HEAD = ParagraphStyle('head', parent=BODY, fontSize=15, leading=22, textColor=TEAL, spaceBefore=10, spaceAfter=10)
SOURCE_HEAD = ParagraphStyle('source-head', parent=HEAD, fontSize=10.5, leading=15, spaceBefore=2, spaceAfter=3)
story = []


def p(text, style=BODY):
    return Paragraph(escape(text).replace('\n', '<br/>'), style)


def add(text, style=BODY):
    story.append(p(text, style))


def table(rows, widths):
    rendered = [[p(str(cell), SMALL) for cell in row] for row in rows]
    t = Table(rendered, colWidths=widths, hAlign='LEFT', repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#d8eeee')),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f1f7f7')]),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 8), ('RIGHTPADDING', (0, 0), (-1, -1), 8),
        ('TOPPADDING', (0, 0), (-1, -1), 7), ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
        ('LINEBELOW', (0, 0), (-1, 0), .7, TEAL),
    ]))
    story.extend([t, Spacer(1, 10)])


cases = {f.stem.replace('-audit', ''): json.loads(f.read_text()) for f in (HERE / 'live').glob('*-audit.json')}
validation = json.loads((HERE / 'live/FINAL_VALIDATION.json').read_text())
order = ['tylenol-tablet', 'children-tylenol', 'metoprolol-er', 'tacrolimus', 'tacrolimus-ointment', 'docetaxel', 'prednisolone-acetate', 'paxlovid-kit']
labels = ['Tylenol Extra Strength', "Children's Tylenol", 'Metoprolol succinate ER', 'Tacrolimus capsule', 'Tacrolimus ointment', 'Docetaxel injection', 'Pred Forte eye drops', 'Paxlovid kit']

add('MediLENS\n미국 제품 케이스 스터디', TITLE)
add('2026년 12월 9일 · America/Chicago\n대상: toxiguard-medilens.streamlit.app · 모바일 웹 기능', SMALL)
add('7개 지원 레이블 · 14개 세부 품목\n성분 수치 162행 원문 일치', HEAD)
add('DailyMed에서 실제 검색한 레이블 8개를 조사했습니다. 7개는 정확한 제품 NDC별로 열고 저장·백업을 검증했으며, Paxlovid 키트는 지원하지 않는 중첩 구조로 분류했습니다. 별도로 Allegra 검색·모바일 화면·지갑·도감·질문을 브라우저에서 확인했습니다.')
add('수정한 문제', HEAD)
table([
    ['항목', '확인한 문제 → 개선'],
    ['적응증 누락\n실제 레이블', 'Metoprolol·Tacrolimus·Docetaxel의 하위 절이 용도 안내에서 누락됨 → 하위 절 제목과 환자군·병용요법 조건까지 원문 보존'],
    ['포장 스캔\n합성 경계 사례', '같은 NDC에 상충하는 수치가 오면 마지막 제품으로 덮일 수 있음 → 상충 자료 거절, 반환 SPL·페이지 완전성 검사'],
    ['백업 복원\n합성 경계 사례', '국가·set ID·NDC·출처가 서로 달라도 통과 → 현재 SPL 자료의 식별자와 근거 출처를 함께 검증, 이전 저장 예시 호환 유지'],
    ['출처·표시', '잘못된 URL의 화면 중단 방지, 명시적 미확인 함량 상태 유지, 키트 미지원과 통신 실패 안내 구분'],
], [105, 400])
add('확인 범위', HEAD)
add('공식 공개 데이터 조회 → 캡처 원문 재실행 → 자동 기능 검사 → 로컬 실제 브라우저 → 배포 후 공개 앱 확인 순으로 구분했습니다. 이 검사는 제품 기능과 원문 보존에 대한 검증이며 개별 환자의 복용 적합성 판정은 포함하지 않습니다.')
story.append(PageBreak())

add('실제 미국 제품별 결과', TITLE)
rows = [['제품 / 사용 경로', '정확한 NDC 및 원문 함량', '결과']]
for key, name in zip(order, labels):
    d = cases[key]
    if d['products']:
        products = d['products']
        source = '\n'.join(x['ndc'] + ': ' + x['strength'] for x in products)
        route = ', '.join(products[0]['routes'])
        rows.append([name + '\n' + route, source, '통과\n저장·복원'])
    else:
        rows.append([name + '\nKIT / PART', 'SPL 내 중첩 구성 12개\n단일 제품으로 합치지 않음', '미지원 안내\n원문 연결'])
table(rows, [119, 314, 72])
add('수치 해석을 바꾸지 않았습니다', HEAD)
add('서방정은 METOPROLOL SUCCINATE 성분명과 METOPROLOL TARTRATE 수치 기준을 분리해 보존합니다. Tacrolimus와 Docetaxel도 ANHYDROUS 기준을 표시합니다. 서로 다른 기준·제형·농도를 합산하거나 임의로 환산하지 않습니다.', SMALL)
add('Docetaxel 첨가제는 원문에 있는 POLYSORBATE 80 520 mg / 1 mL, CITRIC ACID MONOHYDRATE 7 mg / 1 mL, ALCOHOL 395 mg / 1 mL를 유지했습니다. 다른 제품의 미공개 수치는 0으로 바꾸지 않습니다.', SMALL)
story.append(PageBreak())

add('기능별 확인 결과', TITLE)
table([
    ['기능', '확인한 동작 / 결과', '검사 방법'],
    ['검색·제품 선택', '브랜드·주성분 검색, 레이블 선택 후 정확한 NDC·제형·함량 확인. 실패 시 한국 자료로 대체하지 않음.', '실제 API + AppTest\nAllegra 브라우저'],
    ['상세·함량·경고', '162개 성분 수치 원문 대조. 하위 적응증·박스 경고·긴 환자군 원문 보존.', 'XML 직접 대조\n캡처 재실행'],
    ['포장 NDC', '82725-1202-1의 실제 SPL 내 포장 코드 정확 일치. 충돌·잘못된 반환·불완전 페이지는 거절.', '실제 API + 회귀'],
    ['지갑·백업', '14품목 각각 저장·JSON 복원. 사용 중 토글, 삭제·되돌리기 상태 유지. 대표 7품목 혼합 지갑 통과.', '도메인 검사\n브라우저 내보내기'],
    ['오늘의 케어', '비경구 전용 지갑의 식사 연결 억제, 혼합 경로 및 개별 식단 검토 우선. 원문을 자르지 않음.', '실제 캡처 + 회귀'],
    ['음식·탐험', '해당 제품 레이블 문장만 연결. 없는 항목은 미확인. Allegra fruit juices 문구를 특정 음식 안전 판정으로 바꾸지 않음.', '실제 캡처\n로컬 브라우저'],
    ['성분 비교', '정확/검토한 이름 연결 구분. 염·수화물 임의 통합 없음. 각 제품 수치·분모·기준 보존.', '도메인 + AppTest'],
    ['도감·퀴즈', '성분 전체 발견·중복 억제·학습 백업. 수량이나 복용 기록을 학습 보상으로 저장하지 않음.', '회귀 + 브라우저'],
    ['약사 질문', '중복을 제거하고 최대 3개 유지. 정확한 제품과 출처를 카드에 포함.', '회귀 + 브라우저'],
    ['모바일·언어', '390×844에서 지갑·제품 그래픽 확인. 한/영 전환 시 미국 국가·검색어 유지.', '브라우저 + AppTest'],
], [85, 306, 114])
add('저장 한도와 남은 확인 범위', HEAD)
add('지갑은 기존 100개·1.5MB 한도를 유지합니다. 대표 7품목은 580,037 bytes로 통과했습니다. 이번 긴 레이블 변형을 모두 넣는 순서에서는 12개 이후 한도를 만났으며, 다음 저장을 원자적으로 거절하고 원문은 줄이지 않았습니다.', SMALL)
add('물리적인 iPhone·Android 카메라 촬영과 권한 허용은 수행하지 않았습니다. 바코드 해석·사진 경계·NDC 대조는 자동 검사 범위입니다. DailyMed 공개 SPL은 미국 전체 유통·승인 목록이나 FDA 승인 판정 기능을 뜻하지 않습니다.', SMALL)
story.append(PageBreak())

add('다시 확인할 수 있는 출처', TITLE)
add('보고서 날짜는 사용자 지역(Chicago)을 기준으로 했습니다. 수집 메타데이터의 UTC 날짜가 12월 10일인 것은 시차 때문입니다. 조회 시각·전체 SHA-256·검사 결과는 case-studies/2026-12-09/us-followup/live/에 보관했습니다.', SMALL)
for key, name in zip(order, labels):
    d = cases[key]
    add(name, SOURCE_HEAD)
    add('SPL ' + d['setid'], SMALL)
    url = d['sourceUrl']
    story.append(Paragraph('<link href="' + escape(url, {'"': '&quot;'}) + '" color="#167c7e">DailyMed 원문 열기</link>', SMALL))
    observed = d.get('sourceObserved', {})
    add('조회 ' + observed.get('observedAt', '') + '\nSHA-256 ' + observed.get('sha256', ''), SMALL)
add('재현', SOURCE_HEAD)
add('웹 전체: python -m pytest -q tests/\n원문 재검증: live/revalidate_captured.py\n활동 검사: pharmacy/run_cases.py\n최종 테스트 결과: test-validation.json', SMALL)


def footer(canvas, doc):
    canvas.setStrokeColor(colors.HexColor('#c4dddd'))
    canvas.line(45, 37, A4[0] - 45, 37)
    canvas.setFont('AppleGothic', 8)
    canvas.setFillColor(INK)
    canvas.drawString(45, 23, 'MediLENS · US case study · 2026-12-09')
    canvas.drawRightString(A4[0] - 45, 23, str(doc.page))


OUTPUT.parent.mkdir(parents=True, exist_ok=True)
SimpleDocTemplate(str(OUTPUT), pagesize=A4, rightMargin=45, leftMargin=45,
                  topMargin=39, bottomMargin=51, title='MediLENS 미국 제품 케이스 스터디',
                  author='ToxiGuard / MediLENS').build(story, onFirstPage=footer, onLaterPages=footer)
print(OUTPUT)
