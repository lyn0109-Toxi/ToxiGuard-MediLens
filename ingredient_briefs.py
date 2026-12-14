"""Short, sourced ingredient education for the ingredient selection panel.

``ingredient_brief(item, product=None, lang='ko')`` returns a new dictionary
with ``title``, ``text``, ``scope`` and ``sourceUrl``.  A reviewed role is general
ingredient education, not this product's indication or a patient's treatment.
The closed spelling lists do not establish chemical identity, interchangeability
or strength equivalence.  Unlisted salts, grades and qualifiers are not removed.
The product's indication is never used as an individual ingredient's efficacy.

Source pages and the paraphrased educational roles were checked 2026-12-12.
No clinical dosing, incidence, treatment recommendation or network call is made.
"""
from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit


# (explicit names, (Korean title, English title), (Korean text, English text), source)
_BRIEFS = (
    (('acetaminophen', 'paracetamol', '아세트아미노펜', '파라세타몰'),
     ('통증·열 완화', 'Pain and fever relief'),
     ('통증을 줄이고 열을 내리는 성분이에요.',
      'Acetaminophen helps relieve pain and reduce fever.'),
     'https://medlineplus.gov/druginfo/meds/a681004.html'),
    (('ibuprofen', '이부프로펜'),
     ('통증·열·염증 완화', 'Pain, fever and inflammation'),
     ('통증과 열, 염증을 줄이는 비스테로이드성 소염진통 성분이에요.',
      'Ibuprofen is an NSAID that helps reduce pain, fever and inflammation.'),
     'https://medlineplus.gov/druginfo/meds/a682159.html'),
    (('aspirin', 'acetylsalicylic acid', '아스피린', '아세틸살리실산'),
     ('통증 완화·혈소판 작용', 'Pain relief and platelet effects'),
     ('통증·열·염증을 줄이는 성분이에요. 일부 제품은 혈전 예방에 쓰이며, 목적은 제품·용량에 따라 달라요.',
      'Aspirin helps relieve pain, fever and inflammation. Some products reduce blood clotting; the purpose depends on the product and dose.'),
     'https://medlineplus.gov/druginfo/meds/a682878.html'),
    (('caffeine', 'caffeine anhydrous', 'anhydrous caffeine', '카페인', '카페인무수물', '무수카페인'),
     ('각성 작용', 'Stimulant action'),
     ('뇌와 신경계를 자극하는 성분이에요. 일부 진통제에도 포함되며, 제품마다 쓰임이 달라요.',
      'Caffeine stimulates the central nervous system. Some pain relievers also contain it; its purpose varies by product.'),
     'https://medlineplus.gov/caffeine.html'),
    (('tacrolimus', 'tacrolimus hydrate', 'tacrolimus monohydrate', '타크로리무스', '타크로리무스수화물', '타크로리무스일수화물'),
     ('면역 반응 조절', 'Immune response'),
     ('면역 반응을 낮추는 성분이에요. 선택한 제품의 제형에 따른 용도와 주의사항을 원문에서 확인해요.',
      'Tacrolimus reduces immune activity. Check the selected product’s label for the uses and precautions of its dosage form.'),
     'https://medlineplus.gov/druginfo/meds/a601117.html'),
    (('docetaxel', 'docetaxel anhydrous', 'docetaxel hydrate', 'docetaxel trihydrate',
      '도세탁셀', '무수도세탁셀', '도세탁셀무수물', '도세탁셀수화물', '도세탁셀삼수화물'),
     ('암세포 성장 억제', 'Cancer cell growth'),
     ('암세포의 성장과 퍼짐을 억제하는 항암 성분이에요. 적용 암종과 병용요법은 제품 원문에서 확인해요.',
      'Docetaxel is a chemotherapy medicine that slows cancer cell growth and spread. The cancer type and treatment combination depend on the label.'),
     'https://medlineplus.gov/druginfo/meds/a696031.html'),
    (('fexofenadine', 'fexofenadine hydrochloride', '펙소페나딘', '펙소페나딘염산염', '염산펙소페나딘'),
     ('알레르기 증상 완화', 'Allergy symptom relief'),
     ('알레르기 증상을 일으키는 히스타민의 작용을 막는 항히스타민 성분이에요.',
      'Fexofenadine is an antihistamine that helps relieve allergy symptoms by blocking histamine.'),
     'https://medlineplus.gov/druginfo/meds/a697035.html'),
    (('telmisartan', '텔미사르탄'),
     ('혈압 조절', 'Blood pressure control'),
     ('혈관을 조이는 물질의 작용을 막아 혈압을 낮추는 성분이에요.',
      'Telmisartan blocks a signal that tightens blood vessels, helping lower blood pressure.'),
     'https://medlineplus.gov/druginfo/meds/a601249.html'),
    (('metformin', 'metformin hydrochloride', '메트포르민', '메트포르민염산염', '염산메트포르민'),
     ('혈당 조절', 'Blood sugar control'),
     ('제2형 당뇨병의 혈당 조절을 돕는 성분이에요. 간에서 만드는 당을 줄이고 인슐린에 대한 반응을 높여요.',
      'Metformin helps control blood sugar in type 2 diabetes by reducing liver glucose production and improving the response to insulin.'),
     'https://medlineplus.gov/druginfo/meds/a696005.html'),
    (('insulin lispro', '인슐린리스프로', '인슐린라이스프로'),
     ('빠른 혈당 조절', 'Fast-acting insulin'),
     ('빠르게 작용하는 인슐린 성분으로, 혈액의 당이 조직으로 이동하도록 도와 혈당을 낮춰요.',
      'Insulin lispro is a fast-acting insulin that helps move sugar from the blood into body tissues.'),
     'https://medlineplus.gov/druginfo/meds/a697021.html'),
    (('dextromethorphan', 'dextromethorphan hydrobromide', '덱스트로메토르판', '덱스트로메토르판브롬화수소산염'),
     ('기침 증상 완화', 'Cough symptom relief'),
     ('기침을 줄이는 성분이에요. 기침의 원인을 치료하거나 회복을 빠르게 하는 약은 아니에요.',
      'Dextromethorphan temporarily reduces coughing. It does not treat the cause of the cough or speed recovery.'),
     'https://medlineplus.gov/druginfo/meds/a682492.html'),
    (('pseudoephedrine', 'pseudoephedrine hydrochloride', '슈도에페드린', '슈도에페드린염산염'),
     ('코막힘 증상 완화', 'Nasal congestion relief'),
     ('코 안의 혈관을 좁혀 코막힘을 줄이는 성분이에요. 증상의 원인을 치료하는 약은 아니에요.',
      'Pseudoephedrine narrows blood vessels in the nasal passages to ease congestion. It does not treat the underlying cause.'),
     'https://medlineplus.gov/druginfo/meds/a682619.html'),
    (('chlorpheniramine', 'chlorpheniramine maleate', '클로르페니라민', '클로르페니라민말레산염'),
     ('알레르기 증상 완화', 'Allergy symptom relief'),
     ('히스타민의 작용을 막아 콧물·재채기 등 알레르기 증상을 줄이는 성분이에요.',
      'Chlorpheniramine blocks histamine to help relieve allergy symptoms such as a runny nose and sneezing.'),
     'https://medlineplus.gov/druginfo/meds/a682543.html'),
    (('empagliflozin', '엠파글리플로진'),
     ('혈당·심장·신장 관련 작용', 'Blood sugar, heart and kidney uses'),
     ('소변으로 당 배출을 늘려 혈당을 낮추는 SGLT2 억제제예요. 일부 환자의 심부전·신장질환에도 쓰여요.',
      'Empagliflozin is an SGLT2 inhibitor that lowers blood sugar by increasing glucose loss in urine. It is also used for certain heart and kidney conditions.'),
     'https://medlineplus.gov/druginfo/meds/a614043.html'),
    (('losartan', 'losartan potassium', '로사르탄', '로사르탄칼륨'),
     ('혈압 조절', 'Blood pressure control'),
     ('혈관을 조이는 물질의 작용을 막아 혈압을 낮추는 성분이에요. 일부 당뇨병성 신장질환에도 쓰여요.',
      'Losartan helps lower blood pressure by blocking a signal that tightens blood vessels. It is also used for certain diabetic kidney conditions.'),
     'https://medlineplus.gov/druginfo/meds/a695008.html'),
    (('atorvastatin', 'atorvastatin calcium', 'atorvastatin calcium trihydrate',
      '아토르바스타틴', '아토르바스타틴칼슘', '아토르바스타틴칼슘삼수화물'),
     ('콜레스테롤 조절', 'Cholesterol control'),
     ('몸에서 콜레스테롤을 만드는 과정을 줄이는 스타틴 성분이에요. 일부 환자의 심혈관 사건 예방에도 쓰여요.',
      'Atorvastatin is a statin that reduces cholesterol production. It is also used to reduce cardiovascular events in certain patients.'),
     'https://medlineplus.gov/druginfo/meds/a600045.html'),
    (('metoprolol', 'metoprolol succinate', '메토프로롤', '메토프로롤숙신산염', '메토프롤롤', '메토프롤롤숙신산염'),
     ('심박수·혈압 조절', 'Heart rate and blood pressure'),
     ('심박수를 낮추고 혈압을 조절하는 베타차단 성분이에요. 제품별 제형과 용도는 원문에서 확인해요.',
      'Metoprolol is a beta blocker that slows heart rate and helps lower blood pressure. Uses and release forms vary by product.'),
     'https://medlineplus.gov/druginfo/meds/a682864.html'),
)


def _name(value):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', value).casefold()).strip() if isinstance(value, str) else ''


_BY_NAME = { _name(alias): (titles, texts, source)
             for names, titles, texts, source in _BRIEFS for alias in names }


def _source(value):
    if not isinstance(value, str) or re.search(r'[\s\x00-\x1f\x7f]', value):
        return ''
    try:
        parts = urlsplit(value)
        return value if parts.scheme in ('http', 'https') and parts.hostname and not (parts.username or parts.password) else ''
    except ValueError:
        return ''


def ingredient_brief(item, product=None, lang='ko'):
    """Return a compact role without attributing product-wide uses to a part.

    ``scope`` is ``general-ingredient`` for a reviewed, explicitly active name,
    ``listed-excipient`` for an explicitly inactive role, or ``unverified``.
    ``sourceUrl`` for a reviewed role is its general education source; the exact
    product source remains separate in the calling UI. No input is mutated.
    """
    item = item if isinstance(item, dict) else {}
    product = product if isinstance(product, dict) else {}
    korean = lang == 'ko'
    position = 0 if korean else 1
    fallback_source = _source(item.get('sourceUrl')) or _source(product.get('sourceUrl'))
    if item.get('kind') == 'excipient':
        return {
            'title': '첨가제' if korean else 'Inactive ingredient',
            'text': ('첨가제로 기재된 성분이에요. 이 제품에서의 구체적인 기능이나 별도 치료 효능은 여기서 확인되지 않았어요.' if korean else
                     'Listed as an inactive ingredient. Its specific function and a separate therapeutic use are not established here; check this product’s label.'),
            'scope': 'listed-excipient', 'sourceUrl': fallback_source,
        }
    names = item.get('name')
    candidates = names.values() if isinstance(names, dict) else (names,)
    if item.get('kind') == 'active':
        # The full reviewed registry resolves translated-name conflicts and
        # supplies the same role in product, comparison and guide views.
        # Local import avoids a module cycle: mechanisms shares only the
        # foundational spelling data and normalizer defined above.
        from ingredient_mechanisms import ingredient_mechanism
        mechanism = ingredient_mechanism(item, product, lang)
        for candidate in candidates if mechanism['scope'] == 'general-ingredient' else ():
            reviewed = _BY_NAME.get(_name(candidate))
            if reviewed:
                titles, texts, source = reviewed
                return {'title': titles[position], 'text': texts[position],
                        'scope': 'general-ingredient', 'sourceUrl': source}
        if mechanism['scope'] == 'general-ingredient':
            return {'title': mechanism['title'], 'text': mechanism['summary'],
                    'scope': mechanism['scope'], 'sourceUrl': mechanism['sourceUrl']}
    return {
        'title': '역할 확인 필요' if korean else 'Role needs review',
        'text': ('이 성분의 간단한 역할 설명을 아직 확인하지 못했어요. 선택한 제품의 원문을 확인해 주세요.' if korean else
                 'A brief role for this ingredient has not been verified here. Check the selected product’s original label.'),
        'scope': 'unverified', 'sourceUrl': fallback_source,
    }
