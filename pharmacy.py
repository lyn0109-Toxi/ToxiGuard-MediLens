"""Source-bound learning activities shared by the Streamlit pharmacy views.

Ported from the mobile foodGuide, ingredientComparison and learningContent models.
These helpers never turn a missing label statement into a compatibility decision.
"""
from __future__ import annotations

import copy
import json
import re
import unicodedata
from urllib.parse import urlsplit


def localized(value, lang="ko"):
    if isinstance(value, dict):
        return str(value.get(lang) or value.get("en" if lang == "ko" else "ko") or "").strip()
    return str(value or "").strip()


def is_safe_source_url(value):
    if not isinstance(value, str) or not value or re.search(r'[\x00-\x20\x7f]', value):
        return False
    try:
        parsed = urlsplit(value)
        return (parsed.scheme == 'https' and bool(parsed.hostname) and not parsed.username
                and not parsed.password and (parsed.port is None or parsed.port > 0))
    except ValueError:
        return False


def product_key(product):
    return f"{product.get('market') or product.get('country', '')}:{product.get('id', '')}"


def normalize_name(value):
    """Retain punctuation, chemical qualifiers, salts and hydrates."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(value or "")).lower())


def same_ingredient(left, right):
    if left.get("kind") != right.get("kind"):
        return False
    for lang in ("ko", "en"):
        left_name = normalize_name((left.get("name") or {}).get(lang))
        right_name = normalize_name((right.get("name") or {}).get(lang))
        if left_name and left_name == right_name:
            return True
    return False


# Closed names copied from mobile/ingredientIdentity.ts. This is deliberately
# not a rule for removing parentheses, salt/hydrate names or material grades.
REVIEWED_INGREDIENT_RELATIONSHIPS = ({
    "id": "mfds-acetaminophen-micronized", "kind": "active", "reviewedOn": "2026-12-09",
    "members": (
        {"id": "acetaminophen", "names": {"ko": ("아세트아미노펜",), "en": ("Acetaminophen", "아세트아미노펜")}},
        {"id": "acetaminophen-micronized", "names": {"ko": ("아세트아미노펜(미분화)",), "en": ("아세트아미노펜(미분화)",)}},
    ),
    "explanation": {
        "ko": "검토한 아세트아미노펜·아세트아미노펜(미분화) 표기 및 명시된 한·영문 이름만 연결합니다. 원문 표기·제형·함량·기준은 제품별로 그대로 유지합니다.",
        "en": "A reviewed connection limited to the listed acetaminophen, micronized acetaminophen and Korean/English names. Original names, forms, amounts and bases remain separate.",
    },
    "sources": (
        {"itemId": "202106092", "url": "https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092#scroll_02"},
        {"itemId": "202200525", "url": "https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202200525#scroll_02"},
    ),
},)


def prepare_ingredient_identity(item):
    names = item.get("name") or {}
    keys = {(language, normalize_name(names.get(language))) for language in ("ko", "en")
            if normalize_name(names.get(language))}
    reviewed = []
    for rule in REVIEWED_INGREDIENT_RELATIONSHIPS:
        if item.get("kind") != rule["kind"]:
            continue
        member_ids = {member["id"] for member in rule["members"]
                      if any((language, normalize_name(name)) in keys
                             for language, values in member["names"].items() for name in values)}
        if member_ids:
            reviewed.append({"relationship": rule, "memberIds": member_ids})
    return {"ingredient": item, "exactKeys": {(item.get("kind"), *key) for key in keys}, "reviewed": reviewed}


def match_prepared_ingredients(left, right):
    if left["ingredient"].get("kind") != right["ingredient"].get("kind"):
        return None
    if left["exactKeys"].intersection(right["exactKeys"]):
        return {"kind": "exact"}
    for membership in left["reviewed"]:
        other = next((value for value in right["reviewed"]
                      if value["relationship"]["id"] == membership["relationship"]["id"]), None)
        if other:
            # These translations are expressly listed in the closed rule; no
            # general synonym expansion or chemical equivalence is inferred.
            return {"kind": "reviewed", "relationship": membership["relationship"],
                    "connection": "listed-translation" if membership["memberIds"] == other["memberIds"] else "listed-material-form"}
    return None


def match_ingredient_identity(left, right):
    return match_prepared_ingredients(prepare_ingredient_identity(left), prepare_ingredient_identity(right))


def compare_ingredients(left, right):
    shared = []
    right_identities = [prepare_ingredient_identity(item) for item in right.get("ingredients", [])]
    for item in left.get("ingredients", []):
        identity = prepare_ingredient_identity(item)
        matches = [{"left": item, "right": other["ingredient"], "match": match}
                   for other in right_identities if (match := match_prepared_ingredients(identity, other))]
        match = next((pair for pair in matches if pair["match"]["kind"] == "exact"), matches[0] if matches else None)
        if match and not any(match_ingredient_identity(pair["left"], item) for pair in shared):
            shared.append(match)
    return {
        "shared": shared,
        "activeCount": sum(pair["left"].get("kind") == "active" for pair in shared),
        "excipientCount": sum(pair["left"].get("kind") == "excipient" for pair in shared),
        "exactCount": sum(pair["match"]["kind"] == "exact" for pair in shared),
        "reviewedCount": sum(pair["match"]["kind"] == "reviewed" for pair in shared),
        "hasActiveRecords": all(any(item.get("kind") == "active" and localized(item.get("name"))
                                    for item in product.get("ingredients", [])) for product in (left, right)),
    }


def has_explicit_non_oral_form(product):
    """Use an explicit form or recorded route, never a quantity denominator."""
    form = localized(product.get("form"), "ko") + " " + localized(product.get("form"), "en")
    routes = product.get("routes") or []
    if isinstance(routes, list):
        form += " " + " ".join(route for route in routes if isinstance(route, str))
    form = unicodedata.normalize("NFKC", form).casefold()
    return bool(re.search(r"주사|injection|injectable|intravenous|점안|ophthalmic|eye\s*drops|외용|topical|ointment", form))


def non_oral_food_note(lang="ko", market=None):
    source_name = '레이블' if market == 'US' else '허가사항'
    return ("주사·점안·외용 제형의 자료입니다. 이 제품을 음식과 함께 먹는 방법이나 제품과 연계한 메뉴를 제안하지 않습니다. " + source_name + "의 음식·음료·생활 주의를 확인하세요."
            if lang == "ko" else "This record has an injection, eye-drop or topical form. It does not give instructions for taking it with food or suggest meals linked to it. Review the food, drink and everyday precautions in its label.")


_FOOD_MENTIONS = {
    "coffee": re.compile(r"커피|카페인|\bcoffee\b|\bcaffeine\b|\bcaffeinated\b", re.I),
    "milk": re.compile(r"우유|유제품|\bmilk\b|\bdairy\b", re.I),
    "grapefruit": re.compile(r"자몽|\bgrapefruit\b", re.I),
    "alcohol": re.compile(r"음주|알코올|알콜|주류|주정|(?:^|[\s·,(])술(?:[은을과에이도의,\s.!?]|$)|\balcohol(?:ic)?\b|\bethanol\b", re.I),
    "meal": re.compile(r"식사|식전|식후|공복|식중|음식(?:물)?과|\bmeals?\b|\bwith(?:out)? food\b|\bempty stomach\b|\bbreakfast\b|\blunch\b|\bdinner\b", re.I),
}


def food_guidance(product, category, lang="ko"):
    statements, seen = [], set()
    pattern = _FOOD_MENTIONS.get(category)
    if pattern is None and category != "all":
        return {"status": "unverified", "statements": []}
    for summary in product.get("summaries", []):
        if summary.get("kind") != "food":
            continue
        text = localized(summary.get("text"), lang)
        source = summary.get("sourceUrl") or product.get("sourceUrl") or ""
        key = (re.sub(r"\s+", " ", text), source)
        if not text or not is_safe_source_url(source) or (pattern is not None and not pattern.search(text)) or key in seen:
            continue
        seen.add(key)
        statements.append({"text": text, "sourceUrl": source, "sourceName": product.get("sourceName", "")})
    return {"status": "label" if statements else "unverified", "statements": statements}


NUTRITION_SOURCE = "https://medlineplus.gov/nutrition.html"
GENERAL_FOOD_IDEAS = (
    ({"ko": "다양한 채소", "en": "A variety of vegetables"},
     {"ko": "식사에 여러 종류의 채소를 곁들여 보세요.", "en": "Include different vegetables in your meals."}),
    ({"ko": "통곡물", "en": "Whole grains"},
     {"ko": "통곡물이 포함된 식사를 생각해 보세요.", "en": "Consider whole-grain foods as part of a varied meal."}),
    ({"ko": "콩·두부 등 단백질 식품", "en": "Beans, tofu and protein foods"},
     {"ko": "콩·두부 등 다양한 단백질 식품을 식사에 활용해 보세요.", "en": "Vary your protein foods, including options such as beans and tofu."}),
)

QUIZZES = (
    {"id": "amount-not-zero", "question": {"ko": "첨가제 함량이 ‘수치 미공개’라면, 0이라는 뜻일까요?", "en": "Does ‘Amount not published’ mean an excipient amount is zero?"},
     "choices": (("zero", {"ko": "네, 0이라는 뜻이에요", "en": "Yes, it means zero"}), ("not-stated", {"ko": "아니요, 공개된 수치가 없어요", "en": "No, the quantity is not stated"})),
     "correctId": "not-stated", "explanation": {"ko": "수치 미공개는 공개 허가자료에 양이 기재되지 않았다는 뜻이에요.", "en": "The public label does not state a quantity."}, "sticker": {"ko": "함량 탐정", "en": "Amount detective"}},
    {"id": "read-the-label", "question": {"ko": "음식 주의 안내를 찾지 못했을 때는 어떻게 할까요?", "en": "What should you do when a food precaution is not available?"},
     "choices": (("assume-safe", {"ko": "어떤 음식이든 괜찮다고 생각해요", "en": "Assume every food is fine"}), ("check-label", {"ko": "원문을 보고 약사에게 확인해요", "en": "Check the label and ask a pharmacist"})),
     "correctId": "check-label", "explanation": {"ko": "안내가 없다는 것과 안전하다는 것은 달라요. 원문과 약사에게 확인해요.", "en": "Missing information is not proof of safety. Check the label and ask a pharmacist."}, "sticker": {"ko": "근거 탐험가", "en": "Label explorer"}},
    {"id": "ask-pharmacist", "question": {"ko": "두 약에서 같은 주성분을 찾았어요. 다음 행동은?", "en": "You found the same active ingredient in two medicines. What next?"},
     "choices": (("ask-first", {"ko": "함께 쓰기 전에 약사에게 물어봐요", "en": "Ask a pharmacist before using them together"}), ("change-alone", {"ko": "혼자 복용량을 바꿔요", "en": "Change the doses on your own"})),
     "correctId": "ask-first", "explanation": {"ko": "약 이름과 복용 중인 제품을 함께 보여주며 물어보세요.", "en": "Show the medicine names and the products you use when you ask."}, "sticker": {"ko": "질문 준비 완료", "en": "Ready to ask"}},
)


def empty_learning():
    return {"version": 1, "entries": [], "earnedQuizIds": []}


def learning_key(item):
    return str(item.get("kind", "")) + ":" + normalize_name(localized(item.get("name"), "ko"))


def clean_learning_entry(item):
    if not isinstance(item, dict) or item.get("kind") not in ("active", "excipient"):
        return None
    names = item.get("name")
    if not isinstance(names, dict) or not all(isinstance(names.get(lang), str) for lang in ("ko", "en")):
        return None
    names = {lang: names[lang].strip()[:500] for lang in ("ko", "en")}
    if not any(names.values()):
        return None
    # Amounts and source-specific claims belong to each product, never the passport.
    return {"kind": item["kind"], "name": names, "amount": None}


def add_learning(progress, item):
    result = copy.deepcopy(progress)
    cleaned = clean_learning_entry(item)
    if cleaned and not any(learning_key(entry) == learning_key(cleaned) for entry in result["entries"]):
        # Reaching capacity must never silently evict the user's older records.
        if len(result["entries"]) >= 300:
            return result
        result["entries"].append(cleaned)
    return result


def earn_quiz(progress, quiz_id, answer):
    result = copy.deepcopy(progress)
    quiz = next((q for q in QUIZZES if q["id"] == quiz_id), None)
    if quiz and quiz["correctId"] == answer and quiz_id not in result["earnedQuizIds"]:
        result["earnedQuizIds"].append(quiz_id)
    return result


def restore_learning(raw):
    result = empty_learning()
    if not isinstance(raw, str) or len(raw) > 700_000:
        return result
    try:
        saved = json.loads(raw)
    except (ValueError, TypeError):
        return result
    if not isinstance(saved, dict) or saved.get("version") != 1 or not isinstance(saved.get("entries"), list) or not isinstance(saved.get("earnedQuizIds"), list):
        return result
    for item in saved["entries"][-300:]:
        result = add_learning(result, item)
    valid_ids = {q["id"] for q in QUIZZES}
    result["earnedQuizIds"] = list(dict.fromkeys(item for item in saved["earnedQuizIds"] if isinstance(item, str) and item in valid_ids))
    return result


def amount_text(item, lang="ko"):
    amount = item.get("amount")
    if amount:
        if isinstance(amount, dict) and "value" in amount:
            return " ".join(str(amount.get(key) or "") for key in ("value", "unit", "basis")).strip()
        return localized(amount, lang)
    if item.get("amountStatus") == "not-published":
        return "수치 미공개" if lang == "ko" else "Amount not published"
    return "조회 필요" if lang == "ko" else "Verification needed"


QUESTION_OPTIONS = (
    ("together", {"ko": "다른 약·영양제와 함께 사용해도 될까요?", "en": "Can I use this with my other medicines or supplements?"}),
    ("meals", {"ko": "식사는 어떻게 하고, 어떤 음식을 선택하면 좋을까요?", "en": "How should I plan meals and choose foods while using this medicine?"}),
    ("avoid", {"ko": "피하거나 주의해야 할 음식·음료가 있나요?", "en": "Are there foods or drinks I should avoid or be careful with?"}),
    ("effects", {"ko": "어떤 부작용을 살피고, 나타나면 어떻게 해야 하나요?", "en": "Which side effects should I watch for, and what should I do if they occur?"}),
    ("excipients", {"ko": "첨가제나 제 알레르기 때문에 확인할 점이 있나요?", "en": "Is there anything to check about excipients or my allergies?"}),
)


def question_card(product, questions, lang="ko"):
    name = localized(product.get("name"), lang)
    actives = " · ".join(localized(item.get("name"), lang) for item in product.get("ingredients", []) if item.get("kind") == "active")
    cleaned = list(dict.fromkeys(str(q).strip() for q in questions if str(q).strip()))[:3]
    return {"name": name, "id": str(product.get("id", "")), "maker": localized(product.get("maker") or product.get("manufacturer"), lang), "activeNames": actives, "questions": cleaned, "sourceUrl": product.get("sourceUrl", "")}


# The reviewed educational role descriptions used by the mobile app.
_INGREDIENT_ROLES = [(['acetaminophen', 'paracetamol', '아세트아미노펜', '파라세타몰'],
  {'en': 'Acetaminophen helps relieve pain and reduce fever.', 'ko': '아세트아미노펜은 통증을 줄이고 열을 내리는 성분이에요.'}),
 (['ibuprofen', '이부프로펜'],
  {'en': 'Ibuprofen helps reduce pain, fever, and inflammation.', 'ko': '이부프로펜은 통증, 열, 염증을 줄이는 성분이에요.'}),
 (['aspirin', 'acetylsalicylic acid', '아스피린', '아세틸살리실산'],
  {'en': 'Aspirin can ease pain and lower fever. In some products it helps prevent blood clots.',
   'ko': '아스피린은 통증과 열을 줄여요. 일부 제품은 혈전이 생기는 것을 예방하는 데 쓰여요.'}),
 (['caffeine', 'caffeine anhydrous', 'anhydrous caffeine', '카페인', '카페인무수물', '무수카페인'],
  {'en': 'Caffeine is a stimulant. Some headache medicines include it to help the pain relievers work.',
   'ko': '카페인은 각성 성분이에요. 일부 두통약에서는 진통제의 효과를 돕기 위해 함께 사용해요.'}),
 (['tacrolimus', 'tacrolimus hydrate', 'tacrolimus monohydrate', '타크로리무스', '타크로리무스수화물', '타크로리무스일수화물'],
  {'en': 'Tacrolimus calms part of the immune response. Its use depends on the dosage form.',
   'ko': '타크로리무스는 면역 반응을 낮추는 성분이에요. 먹는 약과 바르는 약은 쓰임이 달라요.'}),
 (['docetaxel',
   'docetaxel anhydrous',
   'docetaxel hydrate',
   'docetaxel trihydrate',
   '도세탁셀',
   '무수도세탁셀',
   '도세탁셀무수물',
   '도세탁셀수화물',
   '도세탁셀삼수화물'],
  {'en': 'Docetaxel is a chemotherapy medicine that prevents cells from dividing.',
   'ko': '도세탁셀은 세포가 분열하는 과정을 막는 항암 성분이에요.'}),
 (['fexofenadine', 'fexofenadine hydrochloride', '펙소페나딘', '펙소페나딘염산염', '염산펙소페나딘'],
  {'en': 'Fexofenadine is an antihistamine that helps relieve allergy symptoms.',
   'ko': '펙소페나딘은 알레르기 증상을 완화하는 항히스타민 성분이에요.'}),
 (['telmisartan', '텔미사르탄'],
  {'en': 'Telmisartan relaxes blood vessels to help lower blood pressure.',
   'ko': '텔미사르탄은 혈관을 이완시켜 혈압을 낮추는 성분이에요.'}),
 (['metformin', 'metformin hydrochloride', '메트포르민', '메트포르민염산염', '염산메트포르민'],
  {'en': 'Metformin helps control blood sugar in people with type 2 diabetes.',
   'ko': '메트포르민은 제2형 당뇨병의 혈당 조절을 돕는 성분이에요.'}),
 (['insulin lispro', '인슐린리스프로', '인슐린라이스프로'],
  {'en': 'Insulin lispro is a fast-acting insulin used to lower blood sugar.',
   'ko': '인슐린리스프로는 빠르게 작용해 혈당을 낮추는 인슐린이에요.'}),
 (['dextromethorphan', 'dextromethorphan hydrobromide', '덱스트로메토르판', '덱스트로메토르판브롬화수소산염'],
  {'en': 'Dextromethorphan helps reduce coughing.', 'ko': '덱스트로메토르판은 기침을 줄이는 성분이에요.'}),
 (['pseudoephedrine', 'pseudoephedrine hydrochloride', '슈도에페드린', '슈도에페드린염산염'],
  {'en': 'Pseudoephedrine helps relieve a stuffy nose.', 'ko': '슈도에페드린은 코막힘을 완화하는 성분이에요.'}),
 (['chlorpheniramine', 'chlorpheniramine maleate', '클로르페니라민', '클로르페니라민말레산염'],
  {'en': 'Chlorpheniramine is an antihistamine that helps relieve a runny nose and sneezing.',
   'ko': '클로르페니라민은 콧물과 재채기를 줄이는 항히스타민 성분이에요.'})]


def ingredient_explanation(item, lang="ko", product=None):
    normalize_role = lambda value: re.sub(r"[\s-]+", "", unicodedata.normalize("NFKC", value).lower())
    names = item.get("name", {})
    for aliases, description in _INGREDIENT_ROLES:
        known = {normalize_role(alias) for alias in aliases}
        if any(normalize_role(str(names.get(language) or "")) in known for language in ("ko", "en")):
            return localized(description, lang)
    indication = localized((product or {}).get("indication"), lang)
    if indication:
        if (product or {}).get('market') == 'US':
            heading = "레이블에 기재된 용도" if lang == "ko" else "Uses stated in this product label"
        else:
            heading = "이 제품의 허가 효능·효과 발췌" if lang == "ko" else "From the approved uses of this product"
        return heading + "\n" + indication
    return ""


def medicine_tour_steps(product, lang="ko"):
    ko = lang == "ko"
    active = next((item for item in product.get("ingredients", []) if item.get("kind") == "active"), None)
    role = ingredient_explanation(active, lang, product) if active else ""
    fallback = ("이 자료에서 주성분을 확인하지 못했어요. 제품 원문을 함께 확인해요." if ko else "An active ingredient was not verified here. Check the product label.")
    if active:
        fallback = ((localized(active.get("name"), lang) + "이 주성분으로 표시돼 있어요. 이 제품에서의 역할은 원문을 함께 확인해요.") if ko else (localized(active.get("name"), lang) + " is listed as an active ingredient. Check its use in the product label."))
    result = [{"id": "ingredients", "title": "어떤 성분이 들어 있을까요?" if ko else "Meet the ingredients", "body": [role or fallback], "needsVerification": not bool(role), "sources": [product.get("indicationSourceUrl") or product.get("sourceUrl", "")]}]
    for key, kinds, title in (("cautions", ("adverse", "precaution"), "부작용·주의" if ko else "Side effects & precautions"), ("food", ("food",), "이 제품의 음식 안내" if ko else "This product’s food notes")):
        summaries = [item for item in product.get("summaries", []) if item.get("kind") in kinds and localized(item.get("text"), lang)]
        result.append({"id": key, "title": title, "body": [localized(item["text"], lang) for item in summaries] or ["확인된 요약이 없어요. 제품 원문과 약사에게 확인해 주세요." if ko else "No verified summary is available. Check the label and ask a pharmacist."], "needsVerification": not bool(summaries), "sources": list(dict.fromkeys(item.get("sourceUrl") or product.get("sourceUrl", "") for item in summaries)) or [product.get("sourceUrl", "")]})
    return result
