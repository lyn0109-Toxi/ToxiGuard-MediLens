"""Reviewed product-level label excerpts; never supplement a different product."""
from dataclasses import dataclass
from html import escape as h
import re
import os
import unicodedata
from decimal import Decimal
from hashlib import sha256
from urllib.parse import urlencode
import streamlit as st
from ingredient_map import render_map
from label_safety_ui import mfds_safety_html
from medilens_motion import art, ingredient_stage
from mfds_live import MFDSUnavailable, search as mfds_search, active_strengths
from mfds_public import public_search_url, search as mfds_public_search
from mfds_public_detail import load_detail as mfds_public_detail

@dataclass(frozen=True)
class Label:
    market: str
    id: str
    name: str
    mg: int
    agency: str
    link: str
    safety_link: str
    sections: str
    avoid: tuple
    with_food: tuple
    adverse: tuple
    serious: tuple
    note: tuple = ('','')
    ingredients: tuple = ()
    inactive: tuple = ()
    names: tuple = ()
    related_queries: tuple = ()
    dosage_form: tuple = ('정제', 'Tablet')

M = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=199801016'
J = 'https://www.pmda.go.jp/PmdaSearch/iyakuDetail/780069_4490023F1024_1_25'
I = 'https://www.hpra.ie/find-a-medicine/for-human-use/authorised-medicines/details/17989'
P = 'https://assets.hpra.ie/products/Human/17989/db1a4ce6-040d-4438-bece-65c95588ba91.pdf'
UNSPECIFIED = ('원문에서 이 항목의 별도 지침을 확인하지 못했습니다. 안전하다는 뜻은 아닙니다.',
               'No separate instruction was confirmed in this label. That does not mean it is safe.')
RECORDS = (
    Label('KR','199801016','알레그라정120밀리그람 (한독)',120,'MFDS',M,M,'원료약품 및 분량 · 용법용량 · 사용상의 주의사항',
          ('자몽·오렌지·사과 주스와 함께 복용하면 약효가 줄어들 수 있다고 설명합니다.',
           'The label notes that taking it with grapefruit, orange or apple juice can reduce its effect.'),
          ('식사 전, 물과 함께 복용하도록 안내합니다.','The label directs use with water before a meal.'),
          ('임상시험에서 두통(3% 초과), 졸림·어지러움·메스꺼움(각 1–3%)이 보고됐으며, 빈도는 위약과 유사했습니다.',
           'Trials reported headache (>3%) and drowsiness, dizziness, and nausea (1–3% each), with rates similar to placebo.'),
          ('쇼크·아나필락시스, 간기능 장애·황달이 별도 경고에 포함됩니다.',
           'The label separately flags shock/anaphylaxis and liver dysfunction/jaundice.'),
          inactive=(('스테아르산마그네슘','Magnesium stearate'),('폴리에틸렌글리콜400','Polyethylene glycol 400'),
                    ('카르나우바납','Carnauba wax'),('미결정셀룰로오스','Microcrystalline cellulose'),
                    ('히프로멜로오스','Hypromellose'),('크로스카르멜로오스나트륨','Croscarmellose sodium'),
                    ('포비돈','Povidone'),('적색산화철혼합물','Red iron oxide mixture'),('산화티탄','Titanium dioxide'),
                    ('황색산화철혼합물','Yellow iron oxide mixture'),('전호화전분','Pregelatinized starch'),
                    ('콜로이달실리콘디옥사이드','Colloidal silicon dioxide'))),
    *tuple(Label('JP',code,f'アレグラ錠{mg}mg (サノフィ)',mg,'PMDA',J,J,'§3.1 · §6 · §11 · §16.2',
           UNSPECIFIED,('식사와 관련한 별도 복용 지침은 확인되지 않았습니다. §16.2의 식이 약동학 결과는 복용 지침이 아닙니다.',
                        'No separate meal instruction was confirmed. The food-effect study in §16.2 is not a dosing instruction.'),
           ('두통·졸림·어지러움·메스꺼움 등이 0.1% 이상 5% 미만 범주에 기재되어 있습니다.',
            'Headache, sleepiness, dizziness, and nausea are among reactions listed at 0.1% to under 5%.'),
           ('쇼크·아나필락시스, 간기능 장애·황달 등이 중대한 이상반응으로 따로 기재되어 있습니다(빈도 불명).',
            'Serious reactions include shock/anaphylaxis and liver dysfunction/jaundice (frequency unknown).'))
           for mg,code in ((30,'4490023F2020'),(60,'4490023F1024'))),
    Label('IE','PA23180/003/002','Telfast 120 mg film-coated tablets',120,'HPRA',I,P,'SmPC §2, §4.8 · PIL §3–4',
          UNSPECIFIED,('환자용 설명서는 식사 전, 물과 함께 복용하도록 안내합니다.',
                       'The patient leaflet directs use with water before a meal.'),
          ('두통·졸림·메스꺼움·어지러움은 흔하게, 피로는 흔하지 않게 보고됐습니다. SmPC는 임상시험 빈도가 위약과 유사했다고 설명합니다.',
           'Headache, drowsiness, nausea, and dizziness were common; fatigue was uncommon. The SmPC describes trial incidence as similar to placebo.'),
          ('얼굴·입술·혀·목의 부종이나 호흡곤란은 즉시 도움을 받아야 할 알레르기 반응으로 안내합니다.',
           'The leaflet flags swelling of the face, lips, tongue or throat or breathing difficulty as possible signs of an allergic reaction requiring prompt help.'),
          ('염산염 120 mg은 유리형 펙소페나딘 112 mg에 해당합니다. 두 수치를 더하지 않습니다.',
           '120 mg of the hydrochloride is equivalent to 112 mg of fexofenadine, not an additional ingredient.'),
          dosage_form=('필름코팅정', 'Film-coated tablet')),
    Label('KR','197900277','게보린정 (삼진제약)',0,'MFDS',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=197900277',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=197900277',
          '원료약품 및 분량 · 용법용량 · 사용상의 주의사항',
          ('함께 술을 마시지 않도록 안내합니다. 매일 정기적으로 술을 세 잔 이상 마시는 경우 복용 전 의사·약사와 상의하라는 간손상 경고가 있습니다.',
           'Do not take with alcohol. The label separately warns of liver injury and advises regular drinkers of three or more drinks daily to consult a doctor or pharmacist before use.'),
          ('성인 용법에서 빈속 복용을 피하도록 안내합니다. 특정 음식 추천은 아닙니다.',
           'Adult directions say to avoid taking it on an empty stomach. No specific food is recommended.'),
          ('구역·구토·식욕부진·발진 등이 기재되어 있습니다. 이 복합제의 빈도로 해석할 수 있는 수치는 제시하지 않습니다.',
           'The label lists reactions including nausea, vomiting, loss of appetite and rash. No rates are shown for this combination.'),
          ('호흡곤란이나 부종이 동반되는 심한 알레르기 반응, 위장 출혈, 중증 피부 반응은 즉시 복용을 중단하고 의료진과 상의해야 할 신호입니다.',
           'The label flags severe allergic reactions with breathing difficulty or swelling, gastrointestinal bleeding, and severe skin reactions as reasons to stop use and seek medical advice.'),
          ingredients=(('아세트아미노펜','Acetaminophen',300),('카페인무수물','Anhydrous caffeine',50),
                       ('이소프로필안티피린','Isopropylantipyrine',150)),
          inactive=(('스테아르산마그네슘','Magnesium stearate'),('저치환도히드록시프로필셀룰로오스','Low-substituted hydroxypropyl cellulose'),
                    ('코치닐추출색소','Cochineal extract color'),('미결정셀룰로오스','Microcrystalline cellulose'),
                    ('실리콘디옥시드','Silicon dioxide'),('전분글리콜산나트륨','Sodium starch glycolate'),
                    ('히드록시프로필셀룰로오스','Hydroxypropyl cellulose')),
          names=('게보린','게보린정','Geborin','Geborin Tab','Geborin Tablet')),
    Label('KR','200810700','펜잘큐정 (종근당)',0,'MFDS',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200810700',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200810700',
          '원료약품 및 분량 · 용법용량 · 사용상의 주의사항',
          ('허가사항은 복용 중 음주를 피하도록 안내하며, 평소 매일 술을 세 잔 이상 마시는 사람에게는 간손상 위험 때문에 복용 전 상담을 권합니다.',
           'The label says to avoid alcohol during use. People who regularly drink three or more drinks daily are advised to consult a clinician or pharmacist because of liver risk.'),
          ('빈속 복용을 피하도록 안내합니다. 특정 음식을 추천하지는 않습니다.',
           'The label advises against use on an empty stomach; it does not recommend a specific food.'),
          ('발진, 가려움, 구역·구토, 변비, 위통, 어지러움 등이 중단하고 상담할 반응으로 기재되어 있습니다. 이 목록은 발생 빈도를 뜻하지 않습니다.',
           'Rash, itching, nausea or vomiting, constipation, stomach pain and dizziness are among reactions flagged for stopping use and seeking advice. This list does not establish frequency.'),
          ('심한 알레르기·피부 반응과 위장 출혈은 즉시 진료가 필요한 신호입니다. 다른 아세트아미노펜 함유 제품과 함께 복용하지 말라는 경고가 있습니다.',
           'Severe allergic or skin reactions and gastrointestinal bleeding need prompt medical attention. The label warns against combining with other acetaminophen-containing products.'),
          ingredients=(('아세트아미노펜','Acetaminophen',300),('카페인무수물','Anhydrous caffeine',50),
                       ('에텐자미드','Ethenzamide',200)),
          inactive=(('크로스카멜로오스나트륨','Croscarmellose sodium'),('전분글리콜산나트륨','Sodium starch glycolate'),
                    ('황색 203호','Yellow No. 203'),('스테아르산마그네슘','Magnesium stearate'),
                    ('히드록시프로필셀룰로오스','Hydroxypropyl cellulose')),
          names=('펜잘큐정','펜잘큐','Penzal Q','Penzal Q Tab.','Penzal Q Tablet','Penzal'),
          related_queries=('펜잘정',)),

    Label('KR','202106092','타이레놀정500밀리그람 (켄뷰코리아판매)',500,'MFDS',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092',
          '원료약품 및 분량 · 용법용량 · 사용상의 주의사항',
          ('복용 중 음주하지 말라고 안내합니다. 평소 매일 술을 세 잔 이상 마신다면 간손상 위험 때문에 복용 전 상담이 필요하다는 경고가 있습니다.',
           'Avoid alcohol during use. The label warns of liver risk and advises consulting a clinician or pharmacist first if you regularly drink three or more drinks daily.'),
          UNSPECIFIED,
          ('구역·구토, 식욕부진, 발진 등이 허가사항에 기재돼 있습니다. 이 예시 목록은 발생 빈도를 뜻하지 않습니다.',
           'The label lists reactions such as nausea, vomiting, loss of appetite and rash. These examples do not establish frequency.'),
          ('호흡곤란이나 얼굴 부종을 동반하는 알레르기 반응, 중증 피부 반응은 즉시 도움을 받아야 할 신호입니다. 다른 아세트아미노펜 제품과 함께 복용하지 말라고 안내합니다.',
           'Allergic reactions with trouble breathing or facial swelling and severe skin reactions warrant immediate help. The label warns against combining with other acetaminophen products.'),
          ingredients=(('아세트아미노펜','Acetaminophen',500),),
          inactive=(('전분글리콜산나트륨','Sodium starch glycolate'),('스테아르산마그네슘','Magnesium stearate'),
                    ('오파드라이흰색(YS-1-7027)','White Opadry (YS-1-7027)'),('옥수수전분','Corn starch'),
                    ('카르나우바납','Carnauba wax'),('전호화전분','Pregelatinized starch'),('분말셀룰로오스','Powdered cellulose')),
          names=('타이레놀','타이레놀정','타이레놀정 500 mg','타이레놀 500 mg','타이레놀정 500밀리그램',
                 '타이레놀정500밀리그람(아세트아미노펜)','Tylenol','Tylenol 500','Tylenol 500 mg',
                 'Tylenol Tablet','Tylenol 500 mg Tablet','Tylenol Tablet 500 mg','Tylenol 500 mg film-coated tablet')),

    Label('KR','200108429','아스피린프로텍트정 100 mg (바이엘코리아)',100,'MFDS',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200108429',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200108429',
          '원료약품 및 분량 · 장용 필름코팅정 · 용법용량 · 사용상의 주의사항',
          ('허가사항은 알코올을 함께 섭취하면 위장관 점막 손상과 출혈 위험이 커질 수 있다고 설명합니다.',
           'The label warns that alcohol can increase gastrointestinal injury and bleeding.'),
          ('이 장용정은 충분한 물과 함께 식전에 복용할 수 있다고 안내합니다. 장용 코팅을 손상시키지 마세요.',
           'The label says this enteric-coated product can be taken before food with plenty of water. Do not damage the coating.'),
          ('속쓰림, 위통, 구역 등의 보고가 허가사항에 있습니다. 이 목록은 발생 빈도를 뜻하지 않습니다.',
           'The label reports reactions including heartburn, stomach pain and nausea. This list does not establish frequency.'),
          ('심한 알레르기 반응이나 출혈 증상은 즉시 진료가 필요한 신호입니다.',
           'A severe allergic reaction or signs of bleeding require prompt medical attention.'),
          ('장용 필름코팅정입니다. 바이엘아스피린정 500 mg과 제형·함량 및 허가 용도가 다릅니다.',
           'Enteric-coated tablet. It differs from the Bayer 500 mg tablet in formulation, strength and approved uses.'),
          ingredients=(('아스피린','Aspirin',100),),
          inactive=(('셀룰로오스분말','Powdered cellulose'),('옥수수전분','Corn starch'),('시트르산트리에틸','Triethyl citrate'),
                    ('탤크','Talc'),('메타아크릴산·아크릴산에틸공중합체(1:1) 분산액30%','Methacrylic acid–ethyl acrylate copolymer (1:1) dispersion 30%')),
          names=('아스피린프로텍트','아스피린프로텍트정','아스피린프로텍트정100밀리그람','아스피린프로텍트정100밀리그램',
                 '아스피린프로텍트100 mg','아스피린100mg','Aspirin Protect','Aspirin Protect 100','Aspirin Protect 100 mg',
                 'Aspirin Protect Tab. 100mg','Aspirin Protect 100 mg tablet','Aspirin 100 mg','Bayer Aspirin',
                 'Bayer Aspirin Protect','Bayer Aspirin Protect 100 mg','Bayer Aspirin Protect 100 mg tablet'),
          dosage_form=('장용 필름코팅정', 'Enteric-coated tablet')),
    Label('KR','200008591','바이엘아스피린정 500 mg (바이엘코리아)',500,'MFDS',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200008591',
          'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200008591',
          '원료약품 및 분량 · 일반 정제 · 용법용량 · 사용상의 주의사항',
          ('알코올은 위장관 손상과 출혈 위험을 높일 수 있습니다. 평소 매일 술을 세 잔 이상 마신다면 복용 전 상담하라는 경고가 있습니다.',
           'Alcohol may increase gastrointestinal injury and bleeding. The label advises consulting a clinician or pharmacist before use if you regularly drink three or more drinks daily.'),
          UNSPECIFIED,
          ('속쓰림, 위통, 구역, 귀울림 등이 허가사항에 보고되어 있습니다. 이 목록은 발생 빈도를 뜻하지 않습니다.',
           'The label lists reactions including heartburn, stomach pain, nausea and ringing in the ears. This list does not establish frequency.'),
          ('위장관 출혈이나 호흡곤란을 동반한 심한 알레르기 반응은 즉시 진료가 필요한 신호입니다.',
           'Gastrointestinal bleeding or a severe allergic reaction with breathing difficulty requires prompt medical attention.'),
          ('일반 정제입니다. 아스피린프로텍트 장용정 100 mg과 제형·함량 및 허가 용도가 다릅니다.',
           'Standard tablet. It differs from Aspirin Protect 100 mg in formulation, strength and approved uses.'),
          ingredients=(('아스피린','Aspirin',500),),
          inactive=(('옥수수전분','Corn starch'),('분말셀룰로오스','Powdered cellulose')),
          names=('바이엘아스피린','바이엘아스피린정','바이엘아스피린정500밀리그람','바이엘아스피린정500밀리그램',
                 '아스피린정500 mg','아스피린500mg','Bayer Aspirin','Bayer Aspirin 500','Bayer Aspirin 500 mg',
                 'Bayer Aspirin 500 mg tablet','Aspirin 500 mg','Aspirin tablet 500 mg')),

)
# Map only reviewed MFDS item codes and their exact active names to the
# corresponding substance registry identity. These UNIIs are not MFDS fields.
_REVIEWED_MFDS_STRUCTURE_IDS = {
    ('197900277', '아세트아미노펜', 'Acetaminophen'): '362O9ITL9D',
    ('197900277', '카페인무수물', 'Anhydrous caffeine'): '3G6A5W338E',
    ('200810700', '아세트아미노펜', 'Acetaminophen'): '362O9ITL9D',
    ('200810700', '카페인무수물', 'Anhydrous caffeine'): '3G6A5W338E',
    ('202106092', '아세트아미노펜', 'Acetaminophen'): '362O9ITL9D',
    ('200108429', '아스피린', 'Aspirin'): 'R16CO5Y76E',
    ('200008591', '아스피린', 'Aspirin'): 'R16CO5Y76E',
}

PORTALS = {
    'KR': ('MFDS', 'https://nedrug.mfds.go.kr/'),
    'JP': ('PMDA', 'https://www.pmda.go.jp/PmdaSearch/iyakuSearch/'),
    'IE': ('HPRA', 'https://www.hpra.ie/find-a-medicine'),
}
_FEXOFENADINE_NAMES = ('fexofenadine','fexofenadine hydrochloride','fexofenadine hcl','펙소페나딘',
                       '펙소페나딘염산염','펙소페나딘 염산염','フェキソフェナジン','フェキソフェナジン塩酸塩')

def norm(s):
    return re.sub(r'[^\w]+', '', unicodedata.normalize('NFKC', s).casefold())

# Explicit search names for the reviewed active ingredients. No partial or fuzzy
# ingredient matching: hydrated/salt variants are not substituted by spelling rules.
_INGREDIENT_NAMES = (
    ('아스피린','aspirin','아세틸살리실산','acetylsalicylic acid'),
    ('아세트아미노펜','acetaminophen','파라세타몰','paracetamol'),
    ('카페인무수물','무수카페인','anhydrous caffeine','caffeine anhydrous','카페인','caffeine'),
    ('에텐자미드','ethenzamide'),
    ('이소프로필안티피린','isopropylantipyrine','propyphenazone','프로피페나존'),
)

def _ingredient_index(labels):
    names = {norm(n) for ko_name, en_name, _ in labels for n in (ko_name, en_name)}
    for group in _INGREDIENT_NAMES:
        spellings = {norm(n) for n in group}
        if names & spellings:
            names |= spellings
    return names

def _korean_product_prefix(q, names):
    # A suggestion only, not confirmation of identity. Keep numeric queries exact.
    minimum = 2 if re.search(r'[가-힣]', q) else 3
    return len(q) >= minimum and q.isalpha() and any(name.startswith(q) for name in names)

_MG = r"([0-9]{1,5}(?:\.[0-9]{1,3})?)\s*(?:mg|밀리그람|밀리그램|ミリグラム)"
_TABLET = r"tablets?|tab\.?|정|錠"
_MG_QUERY = re.compile(rf"(.+?){_MG}(?:\s*(?:{_TABLET}))?$", re.I)
_LEADING_MG_QUERY = re.compile(rf"{_MG}\s+(.+)$", re.I)
# All records in the reviewed set are tablets. Do not drop specific qualifiers
# such as ER, EC, syrup, capsule, or salt terms to force a hit.
_TABLET_SUFFIX = re.compile(r"(?:\s+(?:tablets?|tab\.?)|정|錠)$", re.I)
_DECIMAL_OR_COMMA = re.compile(r"[0-9][.,][0-9]")
_FEXO_SALT = frozenset(norm(a) for a in (
    'fexofenadine hydrochloride', 'fexofenadine hcl', '펙소페나딘염산염', 'フェキソフェナジン塩酸塩'))
_ALLEGRA = frozenset(norm(a) for a in (
    'Allegra', 'Allegra Tablet', 'Allegra Tab', '알레그라', '알레그라정', 'アレグラ', 'アレグラ錠'))

def _qualified_query(phrase):
    trailing = _MG_QUERY.fullmatch(phrase)
    if trailing:
        raw_base, amount = trailing.groups()
        # Do not misread the tail of a longer number as a new strength.
        if re.search(r"[0-9.,]$", raw_base.rstrip()):
            return "", None
    else:
        leading = _LEADING_MG_QUERY.fullmatch(phrase)
        if not leading:
            return "", None
        amount, raw_base = leading.groups()
    return norm(_TABLET_SUFFIX.sub("", raw_base.rstrip())), Decimal(amount)

def _ingredient_strength_match(base, amount, ingredients):
    if not base or amount is None:
        return False
    return any(base in _ingredient_index((ingredient,)) and amount == ingredient[2] for ingredient in ingredients)

def matches(market, query, *, name_type='both'):
    if name_type not in ('both', 'brand', 'generic'):
        raise ValueError('Unknown drug name type')
    q = norm(query.strip())
    if not q:
        return ()
    phrase = unicodedata.normalize("NFKC", query).strip()
    base, amount = _qualified_query(phrase)
    segmented_number = bool(_DECIMAL_OR_COMMA.search(phrase))
    # Do not collapse punctuation inside digits to retrieve a different strength.
    if segmented_number and not base:
        return ()
    fexofenadine_names = {norm(name) for name in _FEXOFENADINE_NAMES}
    allegra_market = market in ('JP', 'KR')
    found = []
    for r in RECORDS:
        if r.market != market:
            continue
        names = {norm(r.name),norm(r.id),*(norm(n) for n in r.names)}
        if r.ingredients:
            active_match = q in _ingredient_index(r.ingredients) or _ingredient_strength_match(base, amount, r.ingredients)
            brand_strength_matches = len(r.ingredients) == 1 and amount == r.ingredients[0][2] and base in names
        else:
            brand_names = _ALLEGRA if allegra_market else {'telfast'}
            active_match = q in fexofenadine_names or (amount == r.mg and base in _FEXO_SALT)
            brand_strength_matches = amount == r.mg and base in brand_names
            names |= brand_names
            if market == 'KR':
                names |= {norm(f'Allegra {r.mg} mg {suffix}') for suffix in ('Tablet', 'Tab')}
                names |= {norm(f'Allegra {suffix} {r.mg} mg') for suffix in ('Tablet', 'Tab')}
            bases = ('allegra', '알레그라', 'アレグラ', 'アレグラ錠', '알레그라정') if allegra_market else ('telfast',)
            for name in bases:
                names |= {norm(f'{name}{r.mg}{s}') for s in ('mg', '밀리그람', '밀리그램', '')}
        product_match = ((not segmented_number and q in names) or brand_strength_matches
                         or (market == 'KR' and _korean_product_prefix(q, names)))
        if (name_type != 'generic' and product_match) or (name_type != 'brand' and active_match):
            found.append(r)
    return tuple(found)

def is_related(record, query):
    term = norm(query.strip())
    return bool(term) and any(term == norm(name) for name in record.related_queries)

def related_matches(market, query, *, name_type='both'):
    """Different registered products suggested by a narrowly reviewed name."""
    if name_type not in ('both', 'brand'):
        return ()
    return tuple(r for r in RECORDS if r.market == market and is_related(r, query))


def _query_key(query):
    # A different submitted phrase requires a fresh choice even if the results match.
    return sha256(query.encode()).hexdigest()[:16]


def mfds_destination(query, *, name_type='both'):
    """Open the authority's own search and leave ranking/matching to it."""
    term = query.strip()[:128]
    if not term:
        return 'https://nedrug.mfds.go.kr/searchDrug'
    if re.fullmatch(r'[0-9]{9}',term):
        return 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?' + urlencode({'itemSeq':term})
    if name_type != 'both':
        return public_search_url(term, name_type=name_type)
    return 'https://nedrug.mfds.go.kr/searchDrug?' + urlencode({'itemName':term,'searchYn':'true'})


def _mfds_candidate_labels(row, lang):
    name = row['ITEM_NAME']
    english = row.get('ITEM_ENG_NAME') or ''
    if lang == 'en' and re.search(r'[A-Za-z]', english) and norm(english) != norm(name):
        name = f'{english} ({name})'
    related = ''
    if row.get('ACTIVE_MATCH_KIND') == 'related' and row.get('MATCHED_ACTIVE'):
        actual = ' / '.join(row['MATCHED_ACTIVE'])
        related = f'등록 성분(관련 형태): {actual}' if lang == 'ko' else f'Registered active (related form): {actual}'
    return name, related


def format_mfds_candidate(row, lang):
    name, related = _mfds_candidate_labels(row, lang)
    return ' · '.join(filter(None, (name, row['ITEM_SEQ'], row['ENTP_NAME'], related)))


def _mfds_secret():
    def setting(name):
        if name in os.environ:
            return os.environ[name]
        try:
            return st.secrets.get(name, "")
        except FileNotFoundError:
            return ""
    if str(setting("MFDS_LIVE_ENABLED")).strip().lower() not in {"true", "1"}:
        return ""
    return str(setting("MFDS_SERVICE_KEY")).strip()


@st.cache_data(ttl=3600, max_entries=512, show_spinner=False)
def _mfds_lookup(query, _secret):
    return mfds_search(query, _secret)

def mfds_candidates(query):
    """Share the same source and access rules in overview and country detail."""
    key = _mfds_secret()
    if not key:
        return [], False, 'disabled'
    try:
        rows, truncated = _mfds_lookup(query.strip(), key)
        return rows, truncated, 'ok'
    except MFDSUnavailable:
        return [], False, 'unavailable'


@st.cache_data(ttl=3600, max_entries=512, show_spinner=False)
def _mfds_public_lookup(query, name_type, page):
    return mfds_public_search(query, name_type, page)


def mfds_public_candidates(query, name_type='both', page=1):
    query = query.strip()
    if not query:
        return [], False, 'idle'
    try:
        rows, has_more = _mfds_public_lookup(query, name_type, page)
    except MFDSUnavailable:
        return [], False, 'unavailable'
    return rows, has_more, 'ok'


@st.cache_data(ttl=3600, max_entries=256, show_spinner=False)
def _mfds_public_detail(code, lang):
    return mfds_public_detail(code, lang)


def _set_mfds_page(query, name_type, page):
    st.session_state['ml_mfds_page'] = (query, name_type, page)


def _mfds_page_controls(query, name_type, page, has_more, lang):
    if page == 1 and not has_more:
        return
    ko = lang == 'ko'
    previous, label, following = st.columns([1, 1, 1])
    previous.button('이전 페이지' if ko else 'Previous page',
                    disabled=page == 1, key='ml_mfds_previous', width='stretch',
                    on_click=_set_mfds_page, args=(query, name_type, page - 1))
    label.caption(f'페이지 {page}' if ko else f'Page {page}')
    following.button('다음 페이지' if ko else 'Next page',
                     disabled=not has_more or page == 999, key='ml_mfds_next', width='stretch',
                     on_click=_set_mfds_page, args=(query, name_type, page + 1))


def _render_mfds_public(rows, lang, page, query, name_type):
    ko = lang == 'ko'
    by_code = {row['ITEM_SEQ']: row for row in rows}
    code = st.selectbox(
        '식약처 품목에서 포장과 일치하는 제품 선택' if ko else 'Choose the exact product from the MFDS registry',
        list(by_code), index=None,
        format_func=lambda item: format_mfds_candidate(by_code[item], lang),
        key=f'ml_mfds_public:{page}:{name_type}:{_query_key(query)}:' + ':'.join(by_code),
    )
    if code is None:
        return False
    item = by_code[code]
    name, related = _mfds_candidate_labels(item, lang)
    source = mfds_destination(code)
    st.subheader(name)
    st.caption(f'MFDS · {item["ENTP_NAME"]} · {code}')
    if related:
        st.caption(related)
    elif item.get('ACTIVE_MATCH_KIND') == 'exact' and item.get('MATCHED_ACTIVE'):
        actual = ' / '.join(item['MATCHED_ACTIVE'])
        st.caption(f'등록 성분: {actual}' if ko else f'Registered active: {actual}')
    st.link_button(
        '식약처 품목 원문 · 원료약품 및 분량·주의사항' if ko else 'Official MFDS product record · ingredients and precautions',
        source,
    )
    try:
        with st.spinner('식약처 품목 원문 확인 중…' if ko else 'Checking the original MFDS record…'):
            detail = _mfds_public_detail(code, lang)
        if detail['item_code'] != code:
            raise MFDSUnavailable('Product detail does not match the selection')
    except MFDSUnavailable:
        st.warning('선택한 품목의 원료약품 및 분량을 확인하지 못했습니다. 식약처 원문을 확인하세요.' if ko else
                   'Ingredient data could not be verified for this product. Check the original MFDS record.')
        st.caption('선택한 품목의 레이블 요약을 확인하지 못했습니다.' if ko else
                   'A label summary could not be verified for the selected product.')
        names = item.get('ACTIVE_NAMES', ())
        if names:
            st.caption('검색 목록에서 확인한 주성분명입니다. 함량과 첨가제는 품목 원문을 확인하세요.' if ko else
                       'Active ingredient names from the registry listing. Check the product record for amounts and excipients.')
            actives = [
                {'name': name, 'quantity': {'numerator': {'value': '', 'unit': ''},
                                            'denominator': {'value': '', 'unit': ''}}}
                for name in names
            ]
            _render_regional_map(item['ITEM_NAME'], code, source, lang, actives,
                                 reported_form=item.get('DOSAGE_FORM'), evidence_kind='registry')
        return True
    actives, excipients = detail['actives'], detail['excipients']
    sections = detail.get('label_sections', [])
    if sections:
        jump = '음식·부작용 레이블 요약 보기' if ko else 'See food and side-effect summary'
        st.markdown(f'[{jump}](#medilens-mfds-summary)')
    if not actives or any(not (item['quantity']['numerator']['value'] or item.get('declared_strengths'))
                          for item in actives):
        st.info('일부 주성분 함량 또는 표시 기준을 확인하지 못했습니다. 식약처 원문을 확인하세요.' if ko else
                'Some active ingredient amounts or their bases could not be verified. Check the original MFDS record.')
    if not excipients:
        st.caption('이 조회에서 첨가제 목록을 확인하지 못했습니다.' if ko else
                   'This lookup did not verify an excipient list.')
    if actives or excipients:
        _render_regional_map(detail['name'], code, source, lang, actives, excipients,
                             reported_form=detail.get('form'), evidence_kind='public')
    st.markdown(mfds_safety_html(sections, source, lang), unsafe_allow_html=True)
    return True


_DOSAGE_FORMS = {
    'TABLET': ('정제', 'Tablet'),
    'CAPSULE': ('캡슐', 'Capsule'),
    'INJECTION PEN': ('프리필드펜 주사제', 'Prefilled injection pen'),
    'ORAL LIQUID': ('경구용 액제', 'Oral liquid'),
    'OPHTHALMIC DROPS': ('점안액', 'Eye drops'),
    'TOPICAL CREAM': ('외용 크림제', 'Topical cream'),
    'TOPICAL OINTMENT': ('외용 연고제', 'Topical ointment'),
    'INJECTION VIAL': ('바이알 주사제', 'Injection vial'),
    'DRY SYRUP': ('건조시럽제', 'Dry syrup'),
}


def _render_regional_map(name, code, link, lang, actives, inactive=(), *,
                         agency='MFDS', reviewed_form=None, reported_form=None, evidence_kind='live'):
    units = {i['quantity']['denominator']['unit'] for i in actives}
    if reviewed_form:
        form = 'TABLET'
    elif reported_form in _DOSAGE_FORMS:
        form = reported_form
    elif units in ({'정'}, {'tablet'}):
        form = 'TABLET'
    elif units in ({'캡슐'}, {'capsule'}):
        form = 'CAPSULE'
    else:
        form = ''
    display_form = reviewed_form or _DOSAGE_FORMS.get(form, ('', ''))[0 if lang == 'ko' else 1]
    ingredients = []
    for items, active in ((actives, True), (inactive, False)):
        for item in items:
            numerator = item['quantity']['numerator'].copy()
            denominator = item['quantity']['denominator'].copy()
            if numerator['unit'] == 'μg':
                numerator['unit'] = 'µg'
            if denominator['unit'] in ('정', 'tablet', '캡슐', 'capsule'):
                denominator['unit'] = '1'
            ingredients.append({
                **item,
                'active': active,
                'basis': item['name'] if active and numerator['value'] else None,
                'quantity': {'numerator': numerator, 'denominator': denominator},
            })
    product = {'name': name, 'form': form, 'display_form': display_form, 'ingredients': ingredients}
    record = {'agency': agency, 'item_code': code, 'source_url': link, 'evidence_kind': evidence_kind}
    render_map(product, record, lang)


def _render_mfds_live(rows, truncated, lang, *, query='', name_type='both'):
    t = lambda a,b: a if lang == "ko" else b
    if truncated:
        st.caption(t('일부 결과만 표시합니다. 제품명을 더 구체적으로 입력하거나 품목기준코드로 검색하세요.',
                     'Showing a limited set. Refine the product name or use the exact item code.'))
    labels = {r["ITEM_SEQ"]: r for r in rows}
    code = st.selectbox(t('식약처 검색 결과에서 포장과 일치하는 제품 선택',
                        'Choose the exact product from MFDS'),
                        list(labels), index=None,
                        format_func=lambda c: f'{labels[c]["ITEM_NAME"]} · {labels[c]["ENTP_NAME"]} · {c}',
                        key=f'ml_mfds_live:{name_type}:{_query_key(query)}:' + ':'.join(labels))
    if code is None:
        return False
    r = labels[code]
    st.subheader(r["ITEM_NAME"])
    st.caption(t('식약처 품목허가정보 · 등록된 주성분과 표시 함량. 복용량 안내가 아닙니다.',
                 'MFDS product record · active ingredients and declared strengths, not dosing advice.'))
    ingredients = active_strengths(r, lang)
    if not ingredients or any(not a["quantity"]["numerator"]["value"] for a in ingredients):
        st.info(t('함량이나 기준 단위를 안전하게 확인하지 못했습니다. 원료약품 및 분량 항목을 확인하세요.',
                  'The amount or its basis could not be verified. Check the original product composition.'))
    if ingredients:
        _render_regional_map(r["ITEM_NAME"], code, mfds_destination(code), lang, ingredients)
    st.caption(t('이 조회에서 부형제 목록을 확인하지 못했습니다. 품목 원문의 원료약품 및 분량을 확인하세요.',
                 'This lookup did not verify the excipient list. See Ingredients and amounts in the product record.'))
    source = mfds_destination(code)
    st.link_button(t('식약처 품목 원문 · 첨가제 및 주의사항', 'Official MFDS record · excipients and precautions'), source)
    try:
        detail = _mfds_public_detail(code, lang)
    except MFDSUnavailable:
        detail = {}
    sections = detail.get('label_sections', []) if detail.get('item_code') == code else []
    st.markdown(mfds_safety_html(sections, source, lang), unsafe_allow_html=True)
    return True


def _render_mfds_catalog(lang, submitted, name_type, reviewed):
    ko = lang == 'ko'
    saved_query, saved_type, saved_page = st.session_state.get('ml_mfds_page', ('', '', 1))
    page = saved_page if (saved_query, saved_type) == (submitted, name_type) else 1
    with st.spinner('식약처 공개 품목 검색 중…' if ko else 'Searching public MFDS records…'):
        rows, has_more, status = mfds_public_candidates(submitted, name_type, page)
    reviewed_codes = {record.id for record in reviewed}
    if status == 'unavailable':
        st.warning('식약처 공개 품목 검색을 완료하지 못했습니다. 공식 검색 또는 검토 자료를 이용하세요.' if ko else
                   'The public MFDS lookup did not complete. Use the official search or the reviewed results.')
        if page == 1 and name_type != 'generic':
            fallback, truncated, _ = mfds_candidates(submitted)
            fallback = [row for row in fallback if row['ITEM_SEQ'] not in reviewed_codes]
            if fallback:
                st.caption('식약처 인증 API 품목' if ko else 'MFDS authenticated API results')
                return True, _render_mfds_live(fallback, truncated, lang, query=submitted, name_type=name_type)
        _mfds_page_controls(submitted, name_type, page, False, lang)
        return False, False
    rows = [row for row in rows if row['ITEM_SEQ'] not in reviewed_codes]
    _mfds_page_controls(submitted, name_type, page, has_more, lang)
    if not rows:
        can_navigate = has_more or page > 1
        if can_navigate:
            st.caption('이 페이지에 표시할 공개 품목이 없습니다.' if ko else
                       'No public registry results to display on this page.')
        return can_navigate, False
    st.caption('식약처 공개 품목 검색 결과' if ko else 'Public MFDS registry results')
    return True, _render_mfds_public(rows, lang, page, submitted, name_type)


def render_regional(market, lang, submitted, *, name_type='both'):
    ko = lang == 'ko'
    t = lambda k,e: k if ko else e
    agency,url = PORTALS[market]
    form_name = 'ml_regional_' + market
    if market == 'KR':
        st.info(t('식약처(MFDS) 공개 품목을 검색합니다. 확인된 경우 품목별 원료약품 및 분량을 표시합니다.',
                  'Search the public MFDS registry. Verified ingredients and amounts are shown for the selected product.'))
        st.link_button(t('의약품안전나라에서 검색', 'Search MFDS Drug Safety Korea'),
                       mfds_destination(submitted, name_type=name_type))
    else:
        st.info(t(f'{agency} 공식 원문을 확인한 일부 제품입니다. 국가 전체 제품 검색이 아니며 다른 국가 레이블로 대체하지 않습니다.',
                  f'Selected products reviewed against {agency} documents. This is not a national database search and does not substitute foreign labels.'))
        st.link_button(t(f'{agency} 공식 검색',f'Open {agency} search'), url)
    if not submitted:
        return
    results = matches(market, submitted, name_type=name_type)
    suggestions = tuple(r for r in related_matches(market, submitted, name_type=name_type) if r not in results)
    catalog_results, catalog_selected = (False, False)
    if market == 'KR':
        catalog_results, catalog_selected = _render_mfds_catalog(lang, submitted, name_type, results + suggestions)
    if catalog_selected:
        return
    if suggestions:
        st.info(t('관련 제품이 있습니다. 검색한 이름과 동일하다고 확인한 것은 아니니 포장의 정확한 제품명을 확인하세요.',
                  'Related products are available. They are not an exact name match. Check the name on your package.'))
        results += suggestions
    if catalog_results and not results:
        return
    if not results:
        st.warning(t('앱이 검토한 목록에 일치 제품이 없습니다. 국내에 허가된 제품이 없다는 뜻은 아닙니다.',
                     'No product matched the reviewed list. This does not mean that no product is authorized in Korea.') if market == 'KR'
                   else t('일치하는 검증 제품이 없습니다. 위 공식 검색을 이용하세요.',
                          'No reviewed product matched. Use the regulator’s search above.'))
        return
    if market == 'KR':
        st.caption(t('별도로 검토한 공식 라벨 요약', 'Separately reviewed official label summaries'))
    if len(results) > 1:
        st.caption(t('성분이 같아도 함량·제형·허가 용도가 다를 수 있습니다. 포장에 적힌 제품을 선택하세요.',
                     'Products with the same ingredient may have different strengths, forms and approved uses. Choose the name printed on your package.'))
    n = st.selectbox(t('포장과 일치하는 제품·함량 선택', 'Choose the exact product and strength'),
        range(len(results)), index=None, format_func=lambda i: f'{results[i].name} · {results[i].id}' +
        (t(' · 관련 제품', ' · Related product') if is_related(results[i], submitted) else ''),
        key=f'{form_name}:{name_type}:{_query_key(submitted)}:' + ':'.join(r.id for r in results))
    if n is None:
        return
    r = results[n]
    def esc(k,e):
        return h(t(k,e))
    def pair(v):
        return h(v[0 if ko else 1])
    def ingredient(k,e,mg=None):
        item = {'name':t(k,e),'quantity':{'numerator':{'value':str(mg) if mg is not None else '', 'unit':'mg' if mg is not None else ''},
                                        'denominator':{'value':'1' if mg is not None else '', 'unit':'1' if mg is not None else ''}}}
        if r.market == 'KR' and mg is not None:
            unii = _REVIEWED_MFDS_STRUCTURE_IDS.get((r.id, k, e))
            if unii:
                item['unii'] = unii
        return item
    active=[ingredient(*item) for item in (r.ingredients or (('펙소페나딘염산염','Fexofenadine hydrochloride',r.mg),))]
    inactive=[ingredient(*item) for item in r.inactive]
    st.subheader(r.name)
    st.caption(f'{agency} · {r.id} · {r.sections}')
    st.caption(t('함량은 1정 기준이며 복용량 권장이 아닙니다.', 'Strength per tablet is not a dosing recommendation.'))
    _render_regional_map(r.name, r.id, r.link, lang, active, inactive, agency=r.agency,
                         reviewed_form=t(*r.dosage_form), evidence_kind='reviewed')
    if not inactive:
        st.caption(t('이 자료에서 확인된 부형제 목록이 없습니다.', 'This reviewed record does not include a verified excipient list.'))
    html = (
        '<div class="ml-quick-grid"><article class="ml-quick-card ingredients">'+art('ingredient','ml-card-image')
        +f'<h3>{esc("성분 · 1정 함량","Ingredient · strength per tablet")}</h3>'
        +ingredient_stage(active,lang,inactive)+f'<p>{pair(r.note)}</p></article>'
        +f'<section class="ml-food-panel"><h3>{esc("노라의 식탁 · 선택한 레이블","NORA’s food guide · selected label")}</h3><div class="ml-food-columns">'
        +f'<article class="ml-food-tray ml-food-avoid"><header>{art("juice","ml-food-header-art")}<h4>{esc("피해야 하거나 주의할 음식·음료","Food and drink to avoid or check")}</h4></header><p>{pair(r.avoid)}</p></article>'
        +f'<article class="ml-food-tray ml-food-with"><header>{art("meal","ml-food-header-art")}<h4>{esc("함께 먹는 법","Food and meal instructions")}</h4></header><p>{pair(r.with_food)}</p></article></div></section>'
        +f'<article class="ml-quick-card adverse">{art("adverse","ml-card-image")}<h3>{esc("보고된 부작용","Reported side effects")}</h3><p>{pair(r.adverse)}</p>'
        +f'<h4>{esc("중대한 이상반응 · 원문 별도 확인","Serious reactions · review source separately")}</h4><p>{pair(r.serious)}</p></article></div>'
    )
    st.markdown(html, unsafe_allow_html=True)
    st.link_button(t('품목·함량 공식 원문','Official product and strength source'), r.link)
    if r.safety_link != r.link:
        st.link_button(t('환자용 설명서 원문','Official patient leaflet'),r.safety_link)
    st.caption(t('요약은 모든 부작용·음식 상호작용을 포함하지 않습니다. 개인별 복용은 약사나 의료진에게 확인하세요.',
                 'This summary does not cover every side effect or food interaction. Ask a pharmacist or clinician about personal use.'))
