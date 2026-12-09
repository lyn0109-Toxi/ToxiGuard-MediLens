"""Nora's little pharmacy: product-bound activities and an ingredient passport."""
from __future__ import annotations

from hashlib import sha256
from html import escape
import json
from urllib.parse import urlparse

import streamlit as st

from pharmacy import (
    GENERAL_FOOD_IDEAS, NUTRITION_SOURCE, QUESTION_OPTIONS, QUIZZES,
    add_learning, amount_text, compare_ingredients, earn_quiz, empty_learning,
    food_guidance, learning_key, localized, medicine_tour_steps, product_key,
    question_card, restore_learning,
)


def _t(lang, ko, en):
    return ko if lang == "ko" else en


def _key(product):
    return sha256(product_key(product).encode()).hexdigest()[:14]


def _dirty():
    from medilens_storage import mark_dirty
    mark_dirty()


def _source(url, lang, key=None):
    if isinstance(url, str) and urlparse(url).scheme in ("https", "http"):
        st.link_button(_t(lang, "제품 허가자료 보기", "Read the product label"), url,
                       icon=":material/open_in_new:", key=key)


def _progress():
    if "ml_learning" not in st.session_state:
        st.session_state.ml_learning = empty_learning()
    return st.session_state.ml_learning


def remember_product(product):
    """Keep only the current browser session's opened products for comparison."""
    products = dict(st.session_state.get("ml_pharmacy_products", {}))
    products[product_key(product)] = product
    st.session_state.ml_pharmacy_products = dict(list(products.items())[-100:])


def _ask(product, question):
    key = _key(product)
    existing = st.session_state.get(f"ml_pharmacy_extra_{key}", [])
    st.session_state[f"ml_pharmacy_extra_{key}"] = list(dict.fromkeys(existing + [question]))[-3:]
    identifier = "extra_" + sha256(question.encode()).hexdigest()[:12]
    saved_key = f"ml_question_saved_{key}"
    selected = st.session_state.get(saved_key, [])
    st.session_state[saved_key] = [value for value in selected if value != identifier][:2] + [identifier]
    st.session_state[f"ml_question_revision_{key}"] = st.session_state.get(f"ml_question_revision_{key}", 0) + 1
    st.session_state[f"ml_pharmacy_feature_{key}"] = "questions"


def _remember_choice(widget_key, saved_key):
    st.session_state[saved_key] = st.session_state[widget_key]


def _food(product, lang):
    key = _key(product)
    choices = {"goodfoods": ("좋은 음식", "Meal ideas"), "coffee": ("커피", "Coffee"),
               "milk": ("우유", "Milk"), "grapefruit": ("자몽", "Grapefruit"),
               "alcohol": ("술", "Alcohol"), "meal": ("식사", "Meals")}
    saved_key = f"ml_pharmacy_food_saved_{key}"
    widget_key = f"ml_pharmacy_food_{key}"
    mode = st.radio(_t(lang, "음식·음료를 골라 주세요", "Choose a food or drink"), choices,
                    horizontal=True, format_func=lambda item: _t(lang, *choices[item]),
                    index=list(choices).index(st.session_state.get(saved_key, "goodfoods")),
                    key=widget_key, on_change=_remember_choice, args=(widget_key, saved_key))
    general = mode == "goodfoods"
    guidance = food_guidance(product, "meal" if general else mode, lang)
    with st.container(border=True):
        st.subheader(_t(lang, "이 약에 확인된 식사 안내", "Meal guidance found for this product") if general
                     else _t(lang, "허가자료 음식 안내", "Food notes from this product's label"))
        if guidance["status"] == "label":
            for i, statement in enumerate(guidance["statements"]):
                st.write(statement["text"])
                _source(statement["sourceUrl"], lang, f"ml_food_source_{key}_{i}")
        else:
            st.info(_t(lang, "자료 확인 필요 · 현재 자료에서 이 항목의 안내를 확인하지 못했어요.",
                       "More information needed · No guidance about this topic was verified in this record."))
            st.caption(_t(lang, "안내가 없다고 함께 먹어도 안전하다는 뜻은 아니에요.",
                          "Missing guidance does not establish that the combination is safe."))
            _source(product.get("sourceUrl"), lang, f"ml_food_source_{key}")
    if general:
        st.markdown("#### " + _t(lang, "일반 식생활 아이디어", "General meal ideas"))
        st.caption(_t(lang, "약효를 높이거나 부작용을 치료하는 추천 음식이 아니에요. 알레르기·식사 제한·치료식은 의료진과 확인해 주세요.",
                      "General nutrition ideas do not establish benefit with this medicine. Ask your care team about allergies, restrictions or prescribed diets."))
        for column, (title, description) in zip(st.columns(3), GENERAL_FOOD_IDEAS):
            with column:
                with st.container(border=True):
                    st.markdown("**" + localized(title, lang) + "**")
                    st.write(localized(description, lang))
        st.link_button("MedlinePlus · Nutrition", NUTRITION_SOURCE, key=f"ml_food_general_source_{key}")
    question = (_t(lang, "이 약을 사용할 때 제 식사나 식단에서 확인할 점이 있나요?",
                   "What should I check about meals or my diet with this medicine?") if general else
                _t(lang, f"이 약을 사용할 때 {choices[mode][0]} 관련해서 주의할 점이 있나요?",
                   f"What should I check about {choices[mode][1].lower()} with this medicine?"))
    st.button(_t(lang, "약사 질문에 추가", "Add to pharmacist questions"), key=f"ml_food_ask_{key}",
              on_click=_ask, args=(product, question), icon=":material/chat_bubble:")


def _tour(product, lang):
    key = _key(product)
    for index, step in enumerate(medicine_tour_steps(product, lang)):
        with st.container(border=True):
            st.markdown(f"#### {index + 1} · {step['title']}")
            if step["needsVerification"]:
                st.caption(_t(lang, "원문 확인이 필요해요", "Check the original label"))
            for text in step["body"]:
                st.write(text)
            for source_index, url in enumerate(step["sources"]):
                _source(url, lang, f"ml_tour_source_{key}_{index}_{source_index}")
    st.markdown("#### " + _t(lang, "성분을 도감에 담아 보세요", "Discover ingredients for your passport"))
    progress = _progress()
    known = {learning_key(item) for item in progress["entries"]}
    for index, item in enumerate(product.get("ingredients", [])):
        label = localized(item.get("name"), lang)
        role = _t(lang, "주성분", "Active") if item.get("kind") == "active" else _t(lang, "첨가제", "Excipient")
        st.button(f"{label} · {role}" + (" ✓" if learning_key(item) in known else " +"),
                  disabled=learning_key(item) in known, key=f"ml_discover_{key}_{index}",
                  on_click=_discover, args=(item,))
    st.button(_t(lang, "전체 성분 도감에 담기", "Discover all ingredients"),
              key=f"ml_discover_all_{key}", on_click=_discover_all, args=(product,))


def _discover(item):
    st.session_state.ml_learning = add_learning(_progress(), item)
    _dirty()


def _discover_all(product):
    progress = _progress()
    for item in product.get("ingredients", []):
        progress = add_learning(progress, item)
    st.session_state.ml_learning = progress
    _dirty()


def _compare(product, lang):
    key = _key(product)
    candidates = {product_key(p): p for p in st.session_state.get("ml_pharmacy_products", {}).values()
                  if product_key(p) != product_key(product)}
    wallet = st.session_state.get("ml_wallet", {})
    entries = wallet.get("entries", []) if isinstance(wallet, dict) else []
    if isinstance(entries, dict):
        entries = list(entries.values())
    for entry in entries:
        other = entry.get("product", {}) if isinstance(entry, dict) else {}
        if other.get("id") and product_key(other) != product_key(product):
            candidates[product_key(other)] = other
    if not candidates:
        st.info(_t(lang, "비교할 다른 품목을 검색해서 한 번 열어 주세요. 열어 본 품목의 현재 자료를 비교할 수 있어요.",
                   "Open another product to compare its recorded ingredients here."))
        return
    saved_key = f"ml_compare_saved_{key}"
    widget_key = f"ml_compare_product_{key}"
    previous = st.session_state.get(saved_key)
    chosen = st.selectbox(_t(lang, "비교할 품목", "Compare with"), candidates,
                          format_func=lambda value: localized(candidates[value].get("name"), lang),
                          index=list(candidates).index(previous) if previous in candidates else 0,
                          key=widget_key, on_change=_remember_choice, args=(widget_key, saved_key))
    other = candidates[chosen]
    comparison = compare_ingredients(product, other)
    st.caption(_t(lang, "같은 이름·같은 역할로 기록된 성분만 연결합니다. 염·수화물·별칭을 임의로 같게 처리하거나 함량을 더하지 않습니다.",
                  "Matches require the same recorded name and role. Salts, hydrates and aliases are not merged, and quantities are not added."))
    left, right = st.columns(2)
    left.metric(_t(lang, "공통 주성분", "Shared actives"), comparison["activeCount"])
    right.metric(_t(lang, "공통 첨가제", "Shared excipients"), comparison["excipientCount"])
    for index, pair in enumerate(comparison["shared"]):
        with st.container(border=True):
            st.markdown("**" + localized(pair["left"].get("name"), lang) + "**")
            for side, column, current in zip(("left", "right"), st.columns(2), (product, other)):
                with column:
                    st.caption(localized(current.get("name"), lang))
                    st.write(amount_text(pair[side], lang))
                    if pair[side].get("note"):
                        st.caption(localized(pair[side]["note"], lang))
                    _source(pair[side].get("sourceUrl") or current.get("sourceUrl"), lang,
                            f"ml_compare_source_{key}_{index}_{side}")
    if not comparison["shared"]:
        st.info(_t(lang, "현재 기록에서 같은 성분 이름을 찾지 못했어요.", "No identical recorded ingredient names were found."))
    st.warning(_t(lang, "이름이 겹치지 않아도 병용 안전을 뜻하지 않습니다. 함께 사용할지는 약사에게 확인하세요.",
                  "A lack of shared names does not establish safe use together. Ask a pharmacist."))
    question = _t(lang, f"{localized(product.get('name'), lang)}와 {localized(other.get('name'), lang)}의 성분을 함께 확인해 주실 수 있나요?",
                  f"Could you review the ingredients of {localized(product.get('name'), lang)} and {localized(other.get('name'), lang)} together?")
    st.button(_t(lang, "비교 질문을 약사 질문에 추가", "Add a comparison question"),
              key=f"ml_compare_ask_{key}", on_click=_ask, args=(product, question))


def _earn(quiz_id, answer):
    st.session_state.ml_learning = earn_quiz(_progress(), quiz_id, answer)
    _dirty()


def _clear_learning():
    st.session_state.ml_learning = empty_learning()
    _dirty()


def render_passport(lang="ko", *, key_prefix="ml_passport"):
    """May also be called from the home view, outside a selected product."""
    progress = _progress()
    st.subheader(_t(lang, "나의 성분 도감", "My ingredient passport"))
    st.caption(_t(lang, "성분명·역할과 지식 스티커를 저장해요. 제품별 함량과 복용 기록은 도감에 저장하지 않아요.",
                  "Save names, roles and knowledge stickers. Product quantities and dose-taking records do not belong in the passport."))
    if not progress["entries"]:
        st.info(_t(lang, "약 탐험에서 성분을 도감에 담아 보세요.", "Discover ingredients in Explore to start your passport."))
    for item in progress["entries"]:
        st.write(localized(item.get("name"), lang) + " · " +
                 (_t(lang, "주성분", "Active") if item.get("kind") == "active" else _t(lang, "첨가제", "Excipient")))
    st.markdown("#### " + _t(lang, "지식 스티커", "Knowledge stickers"))
    for quiz in QUIZZES:
        if quiz["id"] in progress["earnedQuizIds"]:
            st.success("✓ " + localized(quiz["sticker"], lang))
            continue
        with st.container(border=True):
            answer = st.radio(localized(quiz["question"], lang), [choice[0] for choice in quiz["choices"]],
                              index=None, format_func=lambda value, quiz=quiz: localized(dict(quiz["choices"])[value], lang),
                              key=f"{key_prefix}_quiz_{quiz['id']}")
            if st.button(_t(lang, "정답 확인", "Check answer"), disabled=answer is None,
                         key=f"{key_prefix}_submit_{quiz['id']}"):
                if answer == quiz["correctId"]:
                    _earn(quiz["id"], answer)
                    st.rerun()
                st.info(localized(quiz["explanation"], lang))
    if progress["entries"] or progress["earnedQuizIds"]:
        st.button(_t(lang, "도감과 스티커 비우기", "Clear passport and stickers"),
                  on_click=_clear_learning, key=f"{key_prefix}_clear")


def _questions(product, lang):
    key = _key(product)
    extra = st.session_state.get(f"ml_pharmacy_extra_{key}", [])
    questions = {identifier: localized(text, lang) for identifier, text in QUESTION_OPTIONS}
    questions.update({"extra_" + sha256(value.encode()).hexdigest()[:12]: value for value in extra})
    saved_key = f"ml_question_saved_{key}"
    revision = st.session_state.get(f"ml_question_revision_{key}", 0)
    widget_key = f"ml_question_selection_{key}_{revision}"
    selection = st.multiselect(_t(lang, "약사에게 물어볼 질문을 최대 3개 골라 주세요", "Choose up to three questions for your pharmacist"),
                               questions, default=[value for value in st.session_state.get(saved_key, []) if value in questions][:3], max_selections=3,
                               format_func=lambda identifier: questions[identifier], key=widget_key,
                               on_change=_remember_choice, args=(widget_key, saved_key))
    if not selection:
        st.caption(_t(lang, "질문을 고르면 큰 글씨 카드로 정리해 드려요.", "Choose a question to prepare a clear question card."))
        return
    card = question_card(product, [questions[identifier] for identifier in selection], lang)
    heading = _t(lang, "약사님, 함께 확인해 주세요", "Questions for my pharmacist")
    html = (f'<article class="ml-pharmacist-card"><h3>{escape(heading)}</h3>'
            f'<h2>{escape(card["name"])}</h2><p>{escape(card["maker"])} · {escape(card["id"])}</p>'
            f'<p>{escape(card["activeNames"])}</p><ol>'
            + "".join(f"<li>{escape(text)}</li>" for text in card["questions"]) + "</ol></article>")
    st.markdown(html, unsafe_allow_html=True)
    st.caption(_t(lang, "이 화면을 약사에게 보여 주세요. 다른 약·영양제와 알레르기도 함께 알려 주세요.",
                  "Show this screen to your pharmacist, along with your other medicines, supplements and allergies."))
    content = "\n".join([heading, card["name"], card["maker"], card["id"], card["activeNames"], "", *[f"{i + 1}. {q}" for i, q in enumerate(card["questions"])], "", card["sourceUrl"]])
    st.download_button(_t(lang, "질문 카드 저장", "Save question card"), content,
                       file_name="medilens-pharmacist-questions.txt", mime="text/plain", key=f"ml_question_download_{key}")
    _source(card["sourceUrl"], lang, f"ml_question_source_{key}")


def render_pharmacy(product, lang="ko"):
    remember_product(product)
    key = _key(product)
    st.markdown('<style>.ml-pharmacist-card{padding:1.5rem;border:1px solid #c5dfd4;border-radius:20px;background:#f5fbf8;color:#234740}.ml-pharmacist-card li{font-size:1.2rem;line-height:1.7;margin:.7rem 0}.ml-pharmacist-card h2{font-size:1.4rem}</style>', unsafe_allow_html=True)
    with st.expander(_t(lang, "노라의 작은 약국 · 음식·탐험·비교·도감·약사 질문", "Nora's little pharmacy · Food, explore, compare, passport & questions")):
        features = {"food": ("음식·좋은 식사", "Food & meals"), "tour": ("약 탐험", "Explore"),
                    "compare": ("성분 비교", "Compare"), "passport": ("성분 도감", "Passport"),
                    "questions": ("약사 질문", "Questions")}
        selected = st.radio(_t(lang, "궁금한 것부터 살펴봐요", "Follow your curiosity"), features,
                            horizontal=True, format_func=lambda value: _t(lang, *features[value]),
                            key=f"ml_pharmacy_feature_{key}")
        if selected == "food":
            _food(product, lang)
        elif selected == "tour":
            _tour(product, lang)
        elif selected == "compare":
            _compare(product, lang)
        elif selected == "passport":
            render_passport(lang, key_prefix=f"ml_passport_{key}")
        else:
            _questions(product, lang)
