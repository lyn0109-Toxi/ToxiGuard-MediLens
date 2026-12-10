"""Nora's little pharmacy: product-bound activities and an ingredient passport."""
from __future__ import annotations

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st

from pharmacy import (
    GENERAL_FOOD_IDEAS, NUTRITION_SOURCE, QUESTION_OPTIONS, QUIZZES,
    add_learning, amount_text, compare_ingredients, earn_quiz, empty_learning,
    food_guidance, learning_key, localized, medicine_tour_steps, product_key,
    question_card, restore_learning, has_explicit_non_oral_form, non_oral_food_note,
    is_safe_source_url,
)

ART = Path(__file__).parent / 'assets' / 'mobile' / 'play'
ACTIVITY_ART = {
    'tour': ('ingredient-island-v3.png', '약 탐험', 'Explore', '성분과 근거를 살펴봐요', 'Meet ingredients and their evidence'),
    'compare': ('compare-pair-v3.png', '성분 비교', 'Compare', '제품별 이름과 함량을 나란히', 'Keep each product’s names and amounts separate'),
    'passport': ('passport-book-v3.png', '성분 도감', 'Passport', '알아본 성분과 지식 스티커', 'Ingredients explored and knowledge stickers'),
}
FEATURES = {
    'tour': ('약 탐험', 'Explore'), 'compare': ('성분 비교', 'Compare'),
    'passport': ('성분 도감', 'Passport'), 'food': ('음식·좋은 식사', 'Food & meals'),
    'questions': ('약사 질문', 'Questions'),
}


@lru_cache(maxsize=12)
def _image_uri(path):
    return 'data:image/png;base64,' + b64encode(Path(path).read_bytes()).decode('ascii')


def activity_cards_html(lang='ko', feature=None):
    cards = []
    for key, (filename, ko, en, note_ko, note_en) in ACTIVITY_ART.items():
        if feature and feature != key:
            continue
        path = ART / filename
        if not path.is_file():
            continue
        cards.append('<article class="ml-pharmacy-card" data-activity="' + key + '">'
                     + '<img class="ml-pharmacy-art" alt="" src="' + _image_uri(str(path)) + '">'
                     + '<div><h4>' + escape(_t(lang, ko, en)) + '</h4><p>'
                     + escape(_t(lang, note_ko, note_en)) + '</p></div></article>')
    return '<div class="ml-pharmacy-cards">' + ''.join(cards) + '</div>' if cards else ''


def _t(lang, ko, en):
    return ko if lang == "ko" else en


def _key(product):
    return sha256(product_key(product).encode()).hexdigest()[:14]


def _dirty():
    from medilens_storage import mark_dirty
    mark_dirty()


def _source(url, lang, key=None):
    if not is_safe_source_url(url):
        return
    parsed = urlparse(url)
    ko_label = '제품 레이블 보기' if parsed.hostname == 'dailymed.nlm.nih.gov' else '제품 허가자료 보기'
    st.link_button(_t(lang, ko_label, "Read the product label"), url,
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


def _select_feature(key, feature):
    st.session_state[f'ml_pharmacy_feature_{key}'] = feature


def _select_tour_step(key, step):
    st.session_state[f'ml_pharmacy_tour_step_{key}'] = step


def _launchers(product, lang, selected):
    key = _key(product)
    with st.container(key=f'ml_pharmacy_launch_grid_{key}'):
        with st.container(key=f'ml_pharmacy_featured_{key}'):
            for column, feature in zip(st.columns(3), ('tour', 'compare', 'passport')):
                filename, ko, en, note_ko, note_en = ACTIVITY_ART[feature]
                active = selected == feature
                with column:
                    with st.container(key=f'ml_pharmacy_launch_{feature}_{key}'):
                        path = ART / filename
                        art = ('<img class="ml-pharmacy-launch-art" alt="" src="' + _image_uri(str(path)) + '">' if path.is_file() else '')
                        st.markdown('<div class="ml-pharmacy-launch-visual" aria-hidden="true" data-feature="'
                                    + feature + '" data-active="' + str(active).lower() + '">'
                                    + art + '<div class="ml-pharmacy-launch-copy"><h4>' + escape(_t(lang, ko, en))
                                    + '</h4><p>' + escape(_t(lang, note_ko, note_en)) + '</p></div>'
                                    + '<span class="ml-pharmacy-launch-status">' + escape(_t(lang, '열려 있어요', 'Open') if active else _t(lang, '눌러서 열기', 'Open activity'))
                                    + '</span></div>', unsafe_allow_html=True)
                        st.button(_t(lang, ko, en), key=f'ml_pharmacy_open_{feature}_{key}',
                                  on_click=_select_feature, args=(key, feature),
                                  type='primary' if active else 'secondary', width='stretch',
                                  help=_t(lang, note_ko, note_en))
        with st.container(key=f'ml_pharmacy_secondary_{key}'):
            for column, feature in zip(st.columns(2), ('food', 'questions')):
                with column:
                    with st.container(key=f'ml_pharmacy_launch_{feature}_{key}'):
                        label = (_t(lang, '음식·생활 주의', 'Food & everyday precautions')
                                 if feature == 'food' and has_explicit_non_oral_form(product) else _t(lang, *FEATURES[feature]))
                        st.button(label, key=f'ml_pharmacy_open_{feature}_{key}',
                                  on_click=_select_feature, args=(key, feature), width='stretch',
                                  type='primary' if selected == feature else 'secondary',
                                  icon=':material/restaurant:' if feature == 'food' else ':material/chat_bubble:')


def _food(product, lang):
    key = _key(product)
    non_oral = has_explicit_non_oral_form(product)
    us = product.get('market') == 'US'
    choices = {"goodfoods": ("좋은 음식", "Meal ideas"), "coffee": ("커피", "Coffee"),
               "milk": ("우유", "Milk"), "grapefruit": ("자몽", "Grapefruit"),
               "alcohol": ("술", "Alcohol"), "meal": ("식사", "Meals")}
    if non_oral:
        choices['goodfoods'] = ('제품 안내', 'Product guidance')
        st.info(non_oral_food_note(lang, product.get('market')))
    saved_key = f"ml_pharmacy_food_saved_{key}"
    widget_key = f"ml_pharmacy_food_{key}"
    mode = st.radio(_t(lang, "음식·음료를 골라 주세요", "Choose a food or drink"), choices,
                    horizontal=True, format_func=lambda item: _t(lang, *choices[item]),
                    index=list(choices).index(st.session_state.get(saved_key, "goodfoods")),
                    key=widget_key, on_change=_remember_choice, args=(widget_key, saved_key))
    general = mode == "goodfoods"
    guidance = food_guidance(product, ("all" if non_oral else "meal") if general else mode, lang)
    with st.container(border=True):
        st.subheader((_t(lang, "이 제품의 음식·생활 관련 레이블" if us else "이 제품의 음식·생활 관련 허가자료", "Food & everyday precautions in this label") if non_oral else
                      _t(lang, "이 약에 확인된 식사 안내", "Meal guidance found for this product")) if general
                     else _t(lang, "레이블 음식 안내" if us else "허가자료 음식 안내", "Food notes from this product's label"))
        if guidance["status"] == "label":
            for i, statement in enumerate(guidance["statements"]):
                st.write(statement["text"])
                _source(statement["sourceUrl"], lang, f"ml_food_source_{key}_{i}")
        else:
            st.info(_t(lang, "자료 확인 필요 · 현재 자료에서 이 항목의 안내를 확인하지 못했어요.",
                       "More information needed · No guidance about this topic was verified in this record."))
            st.caption(_t(lang, "안내가 없다고 음식·음료와 관련한 주의가 없다는 뜻은 아니에요.",
                          "Missing guidance does not establish that there are no food or drink precautions."))
            _source(product.get("sourceUrl"), lang, f"ml_food_source_{key}")
    if general and not non_oral:
        st.markdown("#### " + _t(lang, "일반 식생활 아이디어", "General meal ideas"))
        st.caption(_t(lang, "약효를 높이거나 부작용을 치료하는 추천 음식이 아니에요. 알레르기·식사 제한·치료식은 의료진과 확인해 주세요.",
                      "General nutrition ideas do not establish benefit with this medicine. Ask your care team about allergies, restrictions or prescribed diets."))
        for column, (title, description) in zip(st.columns(3), GENERAL_FOOD_IDEAS):
            with column:
                with st.container(border=True):
                    st.markdown("**" + localized(title, lang) + "**")
                    st.write(localized(description, lang))
        st.link_button("MedlinePlus · Nutrition", NUTRITION_SOURCE, key=f"ml_food_general_source_{key}")
    question = (_t(lang, "이 제품을 사용할 때 음식·음료·생활에서 확인할 주의가 있나요?", "Which food, drink or everyday precautions should I check for this product?") if general and non_oral else
                _t(lang, "이 약을 사용할 때 제 식사나 식단에서 확인할 점이 있나요?",
                   "What should I check about meals or my diet with this medicine?") if general else
                _t(lang, f"이 약을 사용할 때 {choices[mode][0]} 관련해서 주의할 점이 있나요?",
                   f"What should I check about {choices[mode][1].lower()} with this medicine?"))
    st.button(_t(lang, "약사 질문에 추가", "Add to pharmacist questions"), key=f"ml_food_ask_{key}",
              on_click=_ask, args=(product, question), icon=":material/chat_bubble:")


def _tour(product, lang):
    key = _key(product)
    steps = medicine_tour_steps(product, lang)
    selected = st.session_state.get(f'ml_pharmacy_tour_step_{key}', 'ingredients')
    labels = {'ingredients': ('성분', 'Ingredients'), 'cautions': ('부작용·주의', 'Precautions'), 'food': ('음식', 'Food')}
    with st.container(key=f'ml_pharmacy_tour_steps_{key}'):
        for index, (column, step) in enumerate(zip(st.columns(3), steps)):
            with column:
                st.button(str(index + 1) + ' · ' + _t(lang, *labels[step['id']]),
                          key=f'ml_pharmacy_tour_step_open_{step["id"]}_{key}',
                          type='primary' if selected == step['id'] else 'secondary', width='stretch',
                          on_click=_select_tour_step, args=(key, step['id']))
    st.caption(_t(lang, ('레이블' if product.get('market') == 'US' else '허가자료') + '의 환자군·병용요법·발생 빈도는 원문의 해당 조건에서 확인하세요.',
                  'Patient groups, treatment regimens and reported rates apply only in their original label context.'))
    index, step = next((index, step) for index, step in enumerate(steps) if step['id'] == selected)
    with st.container(border=True, key=f'ml_pharmacy_tour_page_{key}'):
        st.caption(_t(lang, f'노라와 한 걸음 · {index + 1} / {len(steps)}', f'One step with Nora · {index + 1} / {len(steps)}'))
        st.markdown(f"#### {index + 1} · {step['title']}")
        if step["needsVerification"]:
            st.caption(_t(lang, "원문 확인이 필요해요", "Check the original label"))
        for text in step["body"]:
            st.write(text)
        for source_index, url in enumerate(step["sources"]):
            _source(url, lang, f"ml_tour_source_{key}_{index}_{source_index}")
    if selected != 'ingredients':
        return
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
    st.caption(_t(lang, "같은 기록명·역할 또는 명시된 검토 관계만 연결합니다. 염·수화물·별칭을 일괄 제거하지 않으며 함량을 더하지 않습니다.",
                  "Connect exact recorded names and roles or explicitly reviewed relationships. Salt, hydrate and alias qualifiers are preserved; quantities are not added."))
    left, right = st.columns(2)
    left.metric(_t(lang, "공통 주성분", "Shared actives"), comparison["activeCount"])
    right.metric(_t(lang, "공통 첨가제", "Shared excipients"), comparison["excipientCount"])
    for index, pair in enumerate(comparison["shared"]):
        with st.container(border=True):
            st.markdown("**" + localized(pair["left"].get("name"), lang) + "**")
            if pair['match']['kind'] == 'reviewed':
                relationship = pair['match']['relationship']
                st.info(_t(lang, '검토한 성분 관계 · ', 'Reviewed ingredient connection · ') + localized(relationship['explanation'], lang))
                with st.expander(_t(lang, '이 연결의 검토 근거', 'Evidence for this reviewed connection')):
                    st.caption(relationship['reviewedOn'])
                    for source_index, source in enumerate(relationship['sources']):
                        _source(source['url'], lang, f'ml_compare_review_{key}_{index}_{source_index}')
            for side, column, current in zip(("left", "right"), st.columns(2), (product, other)):
                with column:
                    st.caption(localized(current.get("name"), lang))
                    st.caption(' · '.join(filter(None, [current.get('market'), localized(current.get('form'), lang)])))
                    st.write(localized(pair[side].get('name'), lang))
                    st.write(amount_text(pair[side], lang))
                    if pair[side].get("note"):
                        st.caption(localized(pair[side]["note"], lang))
                    _source(pair[side].get("sourceUrl") or current.get("sourceUrl"), lang,
                            f"ml_compare_source_{key}_{index}_{side}")
                    declarations = pair[side].get('declarations') or []
                    if declarations:
                        with st.expander(_t(lang, '원문 함량·표시 기준', 'Original declarations & bases')):
                            for declaration_index, declaration in enumerate(declarations):
                                st.write({field: value for field, value in declaration.items() if field != 'sourceUrl'})
                                _source(declaration.get('sourceUrl'), lang, f'ml_compare_declaration_{key}_{index}_{side}_{declaration_index}')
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
    if cards := activity_cards_html(lang, feature='passport'):
        st.markdown(cards, unsafe_allow_html=True)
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
    selected = st.session_state.get(f'ml_pharmacy_feature_{key}')
    st.markdown('### ' + _t(lang, "노라의 작은 약국", "Nora's little pharmacy"))
    _launchers(product, lang, selected)
    if selected not in FEATURES:
        st.caption(_t(lang, '활동 카드를 눌러 시작해요. 선택한 내용이 바로 아래에 열려요.',
                      'Choose an activity card. It opens directly below.'))
        return
    with st.container(key=f'ml_pharmacy_panel_{key}', border=True):
        st.subheader(_t(lang, *FEATURES[selected]))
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
