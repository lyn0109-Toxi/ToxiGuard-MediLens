"""Small, source-linked label-reading quests; independent of medicine use.

Every district and event is available immediately. Rewards record learning only,
never medication use, product suitability, dosage or a compatibility decision.
"""
from __future__ import annotations

import json


def _text(ko, en):
    return {"ko": ko, "en": en}


SOURCES = {
    "otc": ("FDA · Drug Facts", "https://www.fda.gov/drugs/understanding-over-counter-medicines/over-counter-drug-facts-label"),
    "labels": ("FDA · Prescription medicine labeling", "https://www.fda.gov/drugs/fdas-labeling-resources-human-prescription-drugs/frequently-asked-questions-about-labeling-prescription-medicines"),
    "strength": ("FDA · Strength expression", "https://www.fda.gov/drugs/electronic-drug-registration-and-listing-system-edrls/strength-conversion-drug-listing"),
    "generic": ("FDA · Generic drugs", "https://www.fda.gov/drugs/generic-drugs/generic-drugs-questions-answers"),
    "dailymed": ("NLM · About DailyMed", "https://dailymed.nlm.nih.gov/dailymed/about-dailymed.cfm"),
    "food": ("FDA · Food and drug interactions", "https://www.fda.gov/drugs/resources-drugs/drug-interactions-what-you-should-know"),
    "grapefruit": ("FDA · Grapefruit and medicines", "https://www.fda.gov/consumers/consumer-updates/grapefruit-juice-and-some-drugs-dont-mix"),
    "alcohol": ("NIH NIAAA · Alcohol and medicines", "https://www.niaaa.nih.gov/publications/brochures-and-fact-sheets/harmful-interactions-mixing-alcohol-with-medicines"),
    "questions": ("NLM MedlinePlus · Medicine questions", "https://medlineplus.gov/ency/patientinstructions/000535.htm"),
}

DISTRICTS = (
    {"id": "camp", "icon": "⌂", "name": _text("기초 캠프", "Base camp"), "description": _text("이름과 원문부터", "Start with names and sources"), "color": "#406e62"},
    {"id": "forest", "icon": "♧", "name": _text("성분 숲", "Ingredient forest"), "description": _text("성분의 역할 찾기", "Find ingredient roles"), "color": "#39744d"},
    {"id": "mine", "icon": "◇", "name": _text("함량 광산", "Quantity mine"), "description": _text("숫자와 기준 읽기", "Read numbers with their bases"), "color": "#8b6428"},
    {"id": "bridge", "icon": "⋈", "name": _text("비교 다리", "Comparison bridge"), "description": _text("다름을 그대로 보기", "Keep differences visible"), "color": "#64588d"},
    {"id": "garden", "icon": "❀", "name": _text("식사 정원", "Food garden"), "description": _text("음식 안내의 근거 찾기", "Find evidence for food advice"), "color": "#98703c"},
    {"id": "tower", "icon": "✦", "name": _text("질문 탑", "Question tower"), "description": _text("약사와 나눌 질문 준비", "Prepare questions for a pharmacist"), "color": "#3c7182"},
)


def _card(identifier, district, icon, ko, en, summary_ko, summary_en, detail_ko, detail_en, source):
    source_name, source_url = SOURCES[source]
    return {"id": identifier, "districtId": district, "icon": icon, "title": _text(ko, en),
            "summary": _text(summary_ko, summary_en), "detail": _text(detail_ko, detail_en),
            "sourceName": source_name, "sourceUrl": source_url}


CODEX = (
    _card("product-name", "camp", "⌂", "이름표 나침반", "Name compass", "제품명 다음은 함량·제형", "Name, then strength and form",
          "제품명만 보지 말고 함량과 제형도 원문에서 함께 찾아요.", "Read the strength and dosage form alongside the product name.", "labels"),
    _card("source-window", "camp", "▤", "원문 창", "Source window", "요약 뒤의 자료 열기", "Open the source behind a summary",
          "DailyMed는 회사가 FDA에 제출한 레이블 자료를 공개해요. 원문의 범위와 제품을 확인해요.", "DailyMed publishes company-submitted labeling. Check which product and record you opened.", "dailymed"),
    _card("brand-check", "camp", "⚑", "이름 닮은꼴", "Look-alike names", "비슷한 이름도 다시 확인", "Recheck similar names",
          "비슷한 브랜드 이름의 일반약도 주성분이 다를 수 있어요. 매번 성분표를 읽어요.", "OTC products with similar brand names can have different active ingredients. Read the label each time.", "otc"),
    _card("active-role", "forest", "✧", "주성분 씨앗", "Active seed", "의도한 약효를 내는 성분", "The intended therapeutic ingredient",
          "Drug Facts의 Active ingredient에서 주성분 이름과 단위당 양을 찾아요.", "Find active ingredient names and amounts per dosage unit in Drug Facts.", "otc"),
    _card("excipient-role", "forest", "♧", "첨가제 잎", "Excipient leaf", "결합제·색소·향료 등", "Binders, colors and flavors",
          "Inactive ingredients도 성분 목록이에요. 이름을 확인할 수 있고 질문에 활용할 수 있어요.", "Inactive ingredients are listed too. Read their names and bring questions about them.", "otc"),
    _card("original-name", "forest", "⌕", "원문 이름 렌즈", "Original-name lens", "성분의 긴 이름도 보존", "Keep the full ingredient name",
          "화면에서 줄인 이름만으로 판단하지 말고 원문의 성분 표기를 함께 확인해요.", "Use the original ingredient wording rather than relying only on a shortened screen label.", "labels"),
    _card("amount-basis", "mine", "◇", "기준 돌", "Basis gem", "mg와 ‘무엇당’을 함께", "Read mg together with per what",
          "1정당 양과 1mL당 양은 기준이 달라요. 숫자·단위·기준을 한 묶음으로 읽어요.", "Per-tablet and per-mL amounts have different bases. Keep number, unit and basis together.", "strength"),
    _card("missing-amount", "mine", "?", "빈칸 수정", "Unknown crystal", "미기재를 0으로 바꾸지 않기", "A blank is not a measured zero",
          "앱에서 ‘수치 미공개’는 확인할 숫자가 없다는 표시예요. 실제 함량을 추정하지 않아요.", "The app's 'amount not published' marks a missing figure. It does not estimate a quantity.", "otc"),
    _card("form-route", "mine", "▱", "제형 표지판", "Form signpost", "먹는 약과 다른 경로 구분", "Notice form and route",
          "제형과 투여 경로는 레이블에 따로 표시돼요. 함량의 분모만 보고 경로를 추정하지 않아요.", "Labels identify dosage form and route separately. An amount's denominator alone does not establish the route.", "labels"),
    _card("shared-active", "bridge", "⋈", "공통 성분 다리", "Shared-name bridge", "겹친 이름은 질문의 출발점", "A shared name starts a question",
          "겹친 성분을 찾았다면 함께 쓰는 문제는 제품 자료와 함께 약사에게 질문해요.", "If ingredient names overlap, bring both product records to a pharmacist for a use-together question.", "food"),
    _card("separate-products", "bridge", "▣", "두 제품 지도", "Two-product map", "각 제품의 정보를 따로", "Keep each product's details",
          "성분이 비슷해 보여도 함량·제형·경로·첨가제까지 제품별로 확인해요.", "Compare each product's strength, form, route and inactive ingredients as well as active names.", "generic"),
    _card("label-version", "bridge", "↻", "새 레이블 책갈피", "Label bookmark", "같은 이름도 자료 다시 보기", "Revisit the label",
          "일반약의 성분이나 주의 문구는 바뀔 수 있어요. 이전에 본 기억 대신 현재 원문을 열어요.", "OTC ingredients and warnings can change. Reopen the label instead of relying on memory.", "otc"),
    _card("food-source", "garden", "❀", "식사 근거 꽃", "Food-evidence flower", "음식 안내는 제품 원문에서", "Look for product-specific food wording",
          "음식·음료와 약의 상호작용은 제품별로 확인해요. 안내를 못 찾으면 약사에게 물어요.", "Check product-specific food and drink information. Ask a pharmacist when it is unclear.", "food"),
    _card("grapefruit-check", "garden", "◉", "자몽 돋보기", "Grapefruit glass", "일부 약은 자몽 영향 확인", "Some medicines need a grapefruit check",
          "자몽은 일부 약에 영향을 줄 수 있어요. 모든 약으로 일반화하지 말고 해당 제품을 확인해요.", "Grapefruit can affect some medicines. Check the specific product rather than applying one rule to all medicines.", "grapefruit"),
    _card("alcohol-question", "garden", "◌", "음주 질문 방울", "Alcohol question drop", "술 관련 주의도 확인", "Check alcohol precautions too",
          "술과 일부 약을 함께 쓰면 해로울 수 있어요. 레이블과 약사에게 해당 제품의 주의를 확인해요.", "Alcohol can be harmful with some medicines. Check the label and ask a pharmacist about the specific product.", "alcohol"),
    _card("medicine-list", "tower", "☷", "전체 목록 두루마리", "Full-list scroll", "다른 약·영양제도 함께", "Include other medicines and supplements",
          "약사에게 처방약·일반약·비타민·허브 등 함께 쓰는 제품을 알려 주세요.", "Tell your pharmacist about prescription and OTC medicines, vitamins and herbal products you use.", "food"),
    _card("effects-question", "tower", "✦", "변화 관찰 별", "Observation star", "예상 변화와 연락 기준 질문", "Ask what to expect and when to call",
          "어떤 부작용을 살피고 언제 연락해야 하는지 질문 목록에 적어 두어요.", "Write down questions about side effects to watch for and when to contact your provider.", "questions"),
    _card("clear-directions", "tower", "☏", "질문 전달 열쇠", "Question key", "모호한 안내는 다시 묻기", "Ask when instructions are unclear",
          "낯선 용어나 애매한 사용 방법은 약사에게 물어보고 답을 적어 두어요.", "Ask about unfamiliar terms or unclear directions and write down the answers.", "questions"),
)


def _event(identifier, district, ko, en, prompt_ko, prompt_en, correct_id, choices, explanation_ko, explanation_en, card):
    reward = next(item for item in CODEX if item["id"] == card)
    return {"id": identifier, "districtId": district, "title": _text(ko, en),
            "prompt": _text(prompt_ko, prompt_en),
            "choices": tuple({"id": value, "label": _text(label_ko, label_en)} for value, label_ko, label_en in choices),
            "correctId": correct_id, "explanation": _text(explanation_ko, explanation_en),
            "codexIds": (card,), "sourceUrl": reward["sourceUrl"], "sourceName": reward["sourceName"]}


EVENTS = (
    _event("camp-name", "camp", "길 잃은 이름표", "The lost name tag", "노라가 제품명만 적었어요. 무엇을 더 볼까요?", "Nora noted only a product name. What else belongs beside it?", "read-details",
           (("read-details", "함량과 제형", "Strength and form"), ("box-color", "상자 색깔만", "Only the box color")),
           "이름·함량·제형을 함께 확인하면 제품을 더 구체적으로 알아볼 수 있어요.", "Read the product's name, strength and form together.", "product-name"),
    _event("camp-source", "camp", "원문 문 열기", "Open the source gate", "요약 화면에 원문 링크가 보여요. 다음 탐험은?", "A summary has a source link. Where next?", "open-source",
           (("guess", "요약만 보고 추측", "Guess from the summary"), ("open-source", "제품 원문 열기", "Open the product source")),
           "원문에서 제품과 표시 내용을 직접 확인해요.", "Check the product and its labeling in the source record.", "source-window"),
    _event("camp-lookalike", "camp", "쌍둥이 간판", "Twin signboards", "브랜드 이름이 비슷한 두 일반약을 발견했어요.", "Two OTC products have similar brand names.", "check-actives",
           (("same", "주성분도 같다고 가정", "Assume the same actives"), ("check-actives", "각각의 주성분 확인", "Read each active ingredient")),
           "비슷한 브랜드 이름에도 다른 주성분이 있을 수 있어요.", "Similar brand names can hide different active ingredients.", "brand-check"),
    _event("forest-active", "forest", "빛나는 씨앗", "The glowing seed", "미국 일반약의 주성분은 어느 칸에서 찾을까요?", "Where does an OTC Drug Facts label list active ingredients?", "active",
           (("active", "Active ingredient", "Active ingredient"), ("inactive", "Inactive ingredients", "Inactive ingredients")),
           "Active ingredient에는 주성분과 단위당 양이 표시돼요.", "Active ingredient gives the active substance and amount per dosage unit.", "active-role"),
    _event("forest-leaf", "forest", "숲의 조력자", "The forest helpers", "결합제·색소·향료 같은 성분은 어느 목록에서 볼까요?", "Where can binders, colors and flavors appear?", "inactive",
           (("inactive", "첨가제 목록", "Inactive ingredient list"), ("directions", "사용 횟수만", "Only the use frequency")),
           "Inactive ingredients에서 첨가제의 이름도 찾아볼 수 있어요.", "The inactive ingredient list names ingredients such as these.", "excipient-role"),
    _event("forest-full-name", "forest", "긴 이름 수집가", "The full-name collector", "성분 이름이 길어서 화면에서 줄였어요. 비교할 때는?", "A long ingredient name is shortened on screen. For comparison?", "keep-original",
           (("cut", "짧은 별명만 사용", "Use only the nickname"), ("keep-original", "원문의 전체 이름 확인", "Check the full original wording")),
           "줄인 표시와 원문을 구분해 전체 성분명을 확인해요.", "Check the full ingredient wording in the original label.", "original-name"),
    _event("mine-basis", "mine", "숫자 광맥", "The number seam", "함량에 숫자와 mg가 보였어요. 무엇을 더 읽을까요?", "You found a number and mg. What else matters?", "basis",
           (("basis", "1정당·1mL당 같은 기준", "The per-tablet or per-mL basis"), ("number-only", "숫자 크기만", "Only the size of the number")),
           "같은 숫자라도 기준이 다르면 같은 표시가 아니에요.", "An amount needs its unit and denominator, not just its number.", "amount-basis"),
    _event("mine-unknown", "mine", "물음표 수정", "The question crystal", "앱에 ‘수치 미공개’라고 적혀 있어요.", "The app says 'amount not published'.", "unknown",
           (("zero", "함량은 0이라고 기록", "Record a quantity of zero"), ("unknown", "공개 수치가 없다고 기록", "Record that no figure is available")),
           "없는 숫자를 만들어 넣지 않아요. ‘미공개’와 0을 구분해요.", "Keep a missing figure distinct from a measured zero.", "missing-amount"),
    _event("mine-route", "mine", "갈림길 표지판", "The route sign", "어떻게 쓰는 제형인지 알아보려면?", "How do you check the medicine's form and route?", "route",
           (("denominator", "mg/mL만 보고 추측", "Guess from mg/mL alone"), ("route", "제형·투여 경로 칸 확인", "Read dosage form and route")),
           "양의 기준과 투여 경로는 구분해서 읽어요.", "Read dosage form and route separately from strength expression.", "form-route"),
    _event("bridge-overlap", "bridge", "겹친 이름의 다리", "The overlapping-name bridge", "두 제품에 같은 주성분 이름이 보였어요.", "Two products list the same active name.", "ask-both",
           (("ask-both", "두 제품을 보여 주며 약사에게 질문", "Ask a pharmacist with both products"), ("decide", "이름만 보고 병용 결정", "Decide use together from the name")),
           "비교 결과를 질문의 출발점으로 활용해요.", "Use the comparison to prepare a product-specific pharmacist question.", "shared-active"),
    _event("bridge-details", "bridge", "둘로 나뉜 지도", "The two-part map", "성분 이름이 비슷한 두 제품에서 더 볼 것은?", "What else should stay visible for two products?", "separate",
           (("separate", "각 제품의 함량·제형·첨가제", "Each strength, form and inactive list"), ("merge", "이름만 합친 목록", "One merged list of names")),
           "각 제품의 상세 정보를 그대로 두고 비교해요.", "Keep each product's details separate while comparing.", "separate-products"),
    _event("bridge-update", "bridge", "움직이는 책갈피", "The moving bookmark", "전에 읽었던 일반약을 다시 확인해요.", "You revisit an OTC product you read before.", "reopen",
           (("memory", "예전 기억만 사용", "Rely only on memory"), ("reopen", "현재 레이블 다시 열기", "Reopen the current label")),
           "성분이나 주의 문구가 바뀔 수 있어 현재 자료를 확인해요.", "Ingredients or warnings can change; check the current label.", "label-version"),
    _event("garden-food", "garden", "메뉴의 빈칸", "The missing menu note", "제품의 음식 안내를 찾지 못했어요.", "You cannot find food guidance for this product.", "verify",
           (("all-fine", "모든 음식이 괜찮다고 결론", "Conclude every food is fine"), ("verify", "원문 확인 후 약사에게 질문", "Check the label and ask a pharmacist")),
           "음식·음료 관련 질문도 해당 제품의 자료로 확인해요.", "Use product-specific information for food and drink questions.", "food-source"),
    _event("garden-grapefruit", "garden", "자몽 정원지기", "The grapefruit keeper", "자몽과 약에 대한 말이 서로 달라요.", "You hear different claims about grapefruit and medicines.", "specific",
           (("specific", "해당 제품의 주의 확인", "Check the specific product's warning"), ("all", "모든 약에 같은 규칙 적용", "Apply one rule to every medicine")),
           "자몽은 일부 약에 영향을 줘요. 해당 제품 기준으로 확인해요.", "Grapefruit affects some medicines; check the specific product.", "grapefruit-check"),
    _event("garden-alcohol", "garden", "술잔 앞의 질문", "A question before the glass", "술 관련 주의가 궁금해졌어요.", "You have an alcohol-related question.", "ask",
           (("guess", "인터넷의 짧은 별점으로 판단", "Decide from a short online rating"), ("ask", "레이블과 약사에게 제품별 확인", "Check the label and ask a pharmacist")),
           "술과 일부 약의 조합은 해로울 수 있어 제품별로 확인해요.", "Some alcohol–medicine combinations can be harmful. Check the particular medicine.", "alcohol-question"),
    _event("tower-list", "tower", "빠진 두루마리", "The missing scroll", "약사에게 보여 줄 제품 목록에 무엇을 포함할까요?", "What belongs on a product list for a pharmacist?", "all-products",
           (("prescription", "처방약만", "Only prescription medicines"), ("all-products", "일반약·비타민·허브도", "OTC medicines, vitamins and herbs too")),
           "함께 쓰는 다른 제품도 알려 주면 질문의 맥락을 전달할 수 있어요.", "Include the other products you use when discussing interactions.", "medicine-list"),
    _event("tower-effects", "tower", "관찰 별자리", "The observation constellation", "예상할 변화를 묻는 질문으로 알맞은 것은?", "Which question helps you know what to expect?", "effects",
           (("effects", "어떤 부작용을 살피고 언제 연락하나요?", "What side effects should I watch for, and when should I call?"), ("none", "질문할 필요가 없겠죠?", "There is no need for questions, right?")),
           "살필 변화와 연락 기준을 미리 질문 목록에 적어 두어요.", "Prepare questions about effects to watch for and when to contact your provider.", "effects-question"),
    _event("tower-clear", "tower", "마지막 질문 열쇠", "The final question key", "사용 방법에 모르는 용어가 있어요.", "The directions contain a term you do not understand.", "clarify",
           (("guess", "뜻을 추측해 사용", "Guess its meaning"), ("clarify", "약사에게 묻고 답을 적기", "Ask a pharmacist and note the answer")),
           "모호한 안내는 질문으로 풀고, 들은 답을 기록해요.", "Ask for clarification and write down what you learn.", "clear-directions"),
)

_EVENTS_BY_ID = {item["id"]: item for item in EVENTS}
_CODEX_IDS = {item["id"] for item in CODEX}


def empty_adventure():
    """A fresh independent learning record, without product or patient data."""
    return {"version": 1, "completedEventIds": [], "unlockedCodexIds": []}


def _valid_ids(value, allowed):
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(item for item in value[:1000] if isinstance(item, str) and item in allowed))


def restore_adventure(raw):
    """Sanitize a JSON string or decoded backup without retaining extra data."""
    if isinstance(raw, str):
        if len(raw) > 100_000:
            return empty_adventure()
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            return empty_adventure()
    if not isinstance(raw, dict) or type(raw.get("version")) is not int or raw.get("version") != 1:
        return empty_adventure()
    result = empty_adventure()
    result["completedEventIds"] = _valid_ids(raw.get("completedEventIds"), _EVENTS_BY_ID)
    result["unlockedCodexIds"] = _valid_ids(raw.get("unlockedCodexIds"), _CODEX_IDS)
    # A completed event always carries its card, including old or partial backups.
    for identifier in result["completedEventIds"]:
        for card_id in _EVENTS_BY_ID[identifier]["codexIds"]:
            if card_id not in result["unlockedCodexIds"]:
                result["unlockedCodexIds"].append(card_id)
    return result


def resolve_event(progress, event_id, choice_id):
    """Return new progress; incorrect/unknown choices earn no persistent reward."""
    result = restore_adventure(progress)
    event = _EVENTS_BY_ID.get(event_id) if isinstance(event_id, str) else None
    if not event or choice_id != event["correctId"]:
        return result
    if event_id not in result["completedEventIds"]:
        result["completedEventIds"].append(event_id)
    for card_id in event["codexIds"]:
        if card_id not in result["unlockedCodexIds"]:
            result["unlockedCodexIds"].append(card_id)
    return result


def district_events(district_id):
    """All district events are open, independent of date or prior completion."""
    return tuple(item for item in EVENTS if item["districtId"] == district_id)


def adventure_summary(progress):
    saved = restore_adventure(progress)
    completed = set(saved["completedEventIds"])
    return {
        "completedEvents": len(completed), "totalEvents": len(EVENTS),
        "unlockedCards": len(saved["unlockedCodexIds"]), "totalCards": len(CODEX),
        "stars": len(completed),
        "districts": {district["id"]: {
            "completed": sum(event["id"] in completed for event in district_events(district["id"])),
            "total": len(district_events(district["id"])),
        } for district in DISTRICTS},
    }
