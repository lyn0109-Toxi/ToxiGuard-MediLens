"""Nora's little pharmacy: product-bound activities and an ingredient passport."""
from __future__ import annotations

from base64 import b64encode
import copy
from functools import lru_cache
from hashlib import sha256
from html import escape
import json
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st
from medilens_identity import APP_NAME

from pharmacy import (
    GENERAL_FOOD_IDEAS, NUTRITION_SOURCE, QUESTION_OPTIONS, QUIZZES,
    add_learning, amount_text, compare_ingredients, earn_quiz, empty_learning,
    food_guidance, learning_key, localized, medicine_tour_steps, product_key,
    question_card, restore_learning, has_explicit_non_oral_form, non_oral_food_note,
    is_safe_source_url,
    match_ingredient_identity,
)

ART = Path(__file__).parent / 'assets' / 'mobile' / 'play'
ACTIVITY_ART = {
    'tour': ('medicine-guide-v4.png', '약 정보', 'Medicine guide', '성분·음식·주의사항 확인', 'Ingredients, food notes and precautions'),
    'compare': ('medicine-compare-v4.png', '성분 비교', 'Compare', '제품별 성분과 함량 비교', 'Compare each product’s ingredients and amounts'),
    'passport': ('passport-book-v3.png', '성분 도감', 'Passport', '알아본 성분과 지식 스티커', 'Ingredients explored and knowledge stickers'),
}
FEATURES = {
    'tour': ('약 정보', 'Medicine guide'), 'compare': ('성분 비교', 'Compare'),
    'passport': ('성분 도감', 'Passport'), 'food': ('음식·좋은 식사', 'Food & meals'),
    'questions': ('약사 질문', 'Questions'),
}
COMPACT_ACTIVITY_ART = {
    'compare': (ART / 'medicine-compare-v4.png', '성분 비교', 'Compare'),
    'food': (ART.parent / 'wallet' / 'meal-vegetable-rice.png', '음식 안내', 'Food notes'),
    'questions': (ART.parent / 'illustrations' / 'nora-guide-v2.png', '약사 질문', 'Questions'),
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


def _choose_question(product, identifier, text=None, context=None):
    key = _key(product)
    texts = {'extra_' + sha256(value.encode()).hexdigest()[:12]: value
             for value in st.session_state.get(f'ml_pharmacy_extra_{key}', [])}
    if text is not None:
        texts[identifier] = text
    valid = {item[0] for item in QUESTION_OPTIONS} | set(texts)
    if identifier not in valid:
        return
    saved_key = f"ml_question_saved_{key}"
    selected = list(dict.fromkeys(value for value in st.session_state.get(saved_key, []) if value in valid))
    status = 'already' if identifier in selected else 'replaced' if len(selected) >= 3 else 'added'
    if identifier not in selected:
        selected = (selected + [identifier])[-3:]
    st.session_state[saved_key] = selected
    retained = [value for value in selected if value in texts]
    retained += [value for value in reversed(texts) if value not in retained]
    st.session_state[f'ml_pharmacy_extra_{key}'] = [texts[value] for value in retained[:3]]
    contexts = dict(st.session_state.get(f'ml_question_context_{key}', {}))
    if context:
        contexts[identifier] = copy.deepcopy(context)
    st.session_state[f'ml_question_context_{key}'] = {value: contexts[value] for value in set(selected) | set(retained[:3]) if value in contexts}
    st.session_state[f'ml_question_feedback_{key}'] = status
    st.session_state[f"ml_question_revision_{key}"] = st.session_state.get(f"ml_question_revision_{key}", 0) + 1
    st.session_state[f"ml_pharmacy_feature_{key}"] = "questions"


def _ask(product, question, context=None):
    _choose_question(product, 'extra_' + sha256(question.encode()).hexdigest()[:12], question, context)


def _toggle_question(product, identifier):
    key = _key(product)
    selected = list(st.session_state.get(f'ml_question_saved_{key}', []))
    if identifier in selected:
        st.session_state[f'ml_question_saved_{key}'] = [value for value in selected if value != identifier]
        st.session_state[f'ml_question_feedback_{key}'] = 'removed'
        st.session_state[f'ml_question_revision_{key}'] = st.session_state.get(f'ml_question_revision_{key}', 0) + 1
    else:
        _choose_question(product, identifier)


def _find_medicine():
    st.session_state['ml_mobile_requested_view'] = 'search'
    st.session_state.pop('ml_mobile_product', None)


def _find_comparison_product(product):
    remember_product(product)
    st.session_state['ml_pharmacy_compare_anchor'] = product_key(product)
    _find_medicine()


def comparison_product_label(product, lang='ko'):
    return ' · '.join(str(value) for value in [localized(product.get('name'), lang),
        localized(product.get('strength'), lang), localized(product.get('form'), lang),
        product.get('market'), product.get('ndc') or product.get('id')] if value)


def _remember_choice(widget_key, saved_key):
    st.session_state[saved_key] = st.session_state[widget_key]


def _select_feature(key, feature):
    st.session_state[f'ml_pharmacy_feature_{key}'] = feature


def _select_tour_step(key, step):
    st.session_state[f'ml_pharmacy_tour_step_{key}'] = step


def _set_compact_passport(key, opened):
    st.session_state[f'ml_pharmacy_compact_passport_open_{key}'] = opened


def _compact_tools(product, lang, key):
    """Three optional tools without repeating the product's main information."""
    saved = st.session_state.get(f'ml_pharmacy_feature_{key}')
    # Old tour/passport selections remain available in the full workspace, but
    # must not automatically expand duplicate information in the compact view.
    selected = saved if saved in COMPACT_ACTIVITY_ART else None
    with st.container(key=f'ml_pharmacy_compact_{key}'):
        for column, (feature, (path, ko, en)) in zip(st.columns(3), COMPACT_ACTIVITY_ART.items()):
            with column:
                with st.container(key=f'ml_pharmacy_launch_{feature}_{key}'):
                    active = selected == feature
                    art = ('<img class="ml-pharmacy-launch-art" alt="" src="'
                           + _image_uri(str(path)) + '">' if path.is_file() else '')
                    st.markdown('<div class="ml-pharmacy-launch-visual" aria-hidden="true" data-feature="'
                                + feature + '" data-active="' + str(active).lower() + '">'
                                + art + '<div class="ml-pharmacy-launch-copy"><h4>'
                                + escape(_t(lang, ko, en)) + '</h4></div></div>', unsafe_allow_html=True)
                    st.button(_t(lang, ko, en), key=f'ml_pharmacy_open_{feature}_{key}',
                              on_click=_select_feature, args=(key, feature),
                              type='primary' if active else 'secondary', width='stretch')
    if selected is not None:
        with st.container(key=f'ml_pharmacy_panel_{key}', border=True):
            st.subheader(_t(lang, *COMPACT_ACTIVITY_ART[selected][1:]))
            if selected == 'compare':
                _compare(product, lang)
            elif selected == 'food':
                _food(product, lang)
            else:
                _questions(product, lang)
    passport_open = st.session_state.get(f'ml_pharmacy_compact_passport_open_{key}') is True
    with st.expander(_t(lang, '성분 도감', 'Ingredient passport'), expanded=passport_open):
        if passport_open:
            st.button(_t(lang, '도감 닫기', 'Close passport'), key=f'ml_compact_passport_close_{key}',
                      on_click=_set_compact_passport, args=(key, False))
            render_passport(lang, key_prefix=f'ml_compact_passport_{key}', product=product)
        else:
            st.button(_t(lang, '도감 열기', 'Open passport'), key=f'ml_compact_passport_open_{key}',
                      on_click=_set_compact_passport, args=(key, True))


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
    choices = {"goodfoods": ("식생활 아이디어", "Meal ideas"), "coffee": ("커피", "Coffee"),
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
    question = (_t(lang, '이 제품을 사용할 때 음식·음료·생활에서 확인할 주의가 있나요?',
                   'Which food, drink or everyday precautions should I check for this product?') if general and non_oral else
                _t(lang, '이 약을 사용할 때 제 식사나 식단에서 확인할 점이 있나요?',
                   'What should I check about meals or my diet with this medicine?') if general else
                _t(lang, f'이 약을 사용할 때 {choices[mode][0]} 관련해서 주의할 점이 있나요?',
                   f'What should I check about {choices[mode][1].lower()} with this medicine?'))
    st.button(_t(lang, '이 내용을 약사 질문에 담기', 'Add to pharmacist questions'), key=f'ml_food_ask_{key}',
              on_click=_ask, args=(product, question), icon=':material/chat_bubble:', width='stretch')
    guidance = food_guidance(product, ("all" if non_oral else "meal") if general else mode, lang)
    with st.container(border=True):
        st.subheader((_t(lang, "이 제품의 음식·생활 관련 레이블" if us else "이 제품의 음식·생활 관련 허가자료", "Food & everyday precautions in this label") if non_oral else
                      _t(lang, "레이블에서 찾은 식사 관련 원문", "Meal-related wording in this label")) if general
                     else _t(lang, "레이블 음식 안내" if us else "허가자료 음식 안내", "Food notes from this product's label"))
        st.caption(_t(lang, '원문에 기재된 소아·성인 등 대상군과 용법 조건을 함께 확인하세요. 개인 맞춤 복약 지시가 아닙니다.',
                      'Check the original patient group, including pediatric or adult use, and all directions. This is not a personalized instruction.'))
        if guidance["status"] == "label":
            for i, statement in enumerate(guidance["statements"]):
                if len(statement['text']) > 400:
                    with st.expander(_t(lang, f'관련 원문 전체 보기 {i + 1}', f'Read complete label note {i + 1}')):
                        st.write(statement['text'])
                        _source(statement['sourceUrl'], lang, f'ml_food_source_{key}_{i}')
                else:
                    st.write(statement['text'])
                    _source(statement['sourceUrl'], lang, f'ml_food_source_{key}_{i}')
        else:
            st.info(_t(lang, "자료 확인 필요 · 현재 자료에서 이 항목의 안내를 확인하지 못했어요.",
                       "More information needed · No guidance about this topic was verified in this record."))
            st.caption(_t(lang, "안내가 없다고 음식·음료와 관련한 주의가 없다는 뜻은 아니에요.",
                          "Missing guidance does not establish that there are no food or drink precautions."))
            _source(product.get("sourceUrl"), lang, f"ml_food_source_{key}")
    if general and not non_oral:
        profile = st.session_state.get('ml_wallet', {}).get('profile', {})
        if profile.get('careNeeds') or profile.get('foodAllergies'):
            st.info(_t(lang, '설정한 건강 상태·식품 알레르기는 개별 식단 검토가 필요해 일반 식생활 아이디어를 보류합니다. 의료진·영양사와 확인하세요.',
                       'Your health or food-allergy settings need individual diet review. General meal ideas are withheld; check with your care team.'))
            return
        st.markdown("#### " + _t(lang, "일반 식생활 아이디어", "General meal ideas"))
        st.caption(_t(lang, "약효를 높이거나 부작용을 치료하는 추천 음식이 아니에요. 알레르기·식사 제한·치료식은 의료진과 확인해 주세요.",
                      "General nutrition ideas do not establish benefit with this medicine. Ask your care team about allergies, restrictions or prescribed diets."))
        for column, (title, description) in zip(st.columns(3), GENERAL_FOOD_IDEAS):
            with column:
                with st.container(border=True):
                    st.markdown("**" + localized(title, lang) + "**")
                    st.write(localized(description, lang))
        st.link_button("MedlinePlus · Nutrition", NUTRITION_SOURCE, key=f"ml_food_general_source_{key}")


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
        if product.get('market') == 'US' and selected == 'cautions':
            from medilens_label_graphics import render_label_graphics
            render_label_graphics(product, lang, bool(st.session_state.get('medilens_background_motion', True)))
        elif product.get('market') == 'US' and selected == 'ingredients':
            from ingredient_briefs import ingredient_brief
            for ingredient_index, item in enumerate(product.get('ingredients', [])):
                if item.get('kind') != 'active':
                    continue
                brief = ingredient_brief(item, product, lang)
                st.write(localized(item.get('name'), lang) + ' · ' + brief['title'])
                st.write(brief['text'])
                if brief['sourceUrl']:
                    st.link_button(_t(lang, '성분 설명 근거', 'Ingredient explanation source'), brief['sourceUrl'],
                                   key=f'ml_tour_brief_{key}_{ingredient_index}')
            st.caption(_t(lang, '일반 성분 설명입니다. 복합제 전체 용도를 개별 성분의 효능으로 해석하지 마세요.',
                          'General ingredient education. A combination product’s uses are not assigned to each ingredient.'))
            if localized(product.get('indication'), lang):
                with st.expander(_t(lang, '이 제품의 용도 원문', 'Uses stated in this product label')):
                    st.write(localized(product['indication'], lang))
        elif product.get('market') == 'US':
            st.caption(_t(lang, '해당 제품의 안내 원문을 필요한 만큼 펼쳐 보세요.',
                          'Expand the product’s source passages as needed.'))
            for source_index, text in enumerate(step['body']):
                with st.expander(_t(lang, f'관련 원문 {source_index + 1}', f'Source passage {source_index + 1}')):
                    st.write(text)
        else:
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
    st.button(_t(lang, '나의 도감 열기', 'Open my passport'), key=f'ml_tour_passport_{key}',
              on_click=_select_feature, args=(key, 'passport'))


def _discover(item):
    _discover_all({'ingredients': [item]})


def _discover_all(product):
    progress = _progress()
    before = len(progress['entries'])
    known = {learning_key(item) for item in progress['entries']}
    unique = {learning_key(item) for item in product.get('ingredients', [])}
    for item in product.get("ingredients", []):
        progress = add_learning(progress, item)
    st.session_state.ml_learning = progress
    added = len(progress['entries']) - before
    st.session_state['ml_learning_feedback'] = {'added': added, 'already': len(unique & known),
        'limit': max(0, len(unique - known) - added)}
    if added:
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
        st.button(_t(lang, '비교할 다른 약 찾기', 'Find another medicine to compare'), key=f'ml_compare_find_{key}',
                  on_click=_find_comparison_product, args=(product,), type='primary', width='stretch')
        return
    saved_key = f"ml_compare_saved_{key}"
    widget_key = f"ml_compare_product_{key}"
    previous = st.session_state.get(saved_key)
    chosen = st.selectbox(_t(lang, "비교할 품목", "Compare with"), candidates,
                          format_func=lambda value: comparison_product_label(candidates[value], lang),
                          index=list(candidates).index(previous) if previous in candidates else 0,
                          key=widget_key, on_change=_remember_choice, args=(widget_key, saved_key))
    other = candidates[chosen]
    comparison = compare_ingredients(product, other)
    for index, (column, current) in enumerate(zip(st.columns(2), (product, other))):
        with column:
            with st.container(border=True, key=f'ml_compare_identity_{key}_{index}'):
                st.caption(_t(lang, '지금 보고 있는 약' if index == 0 else '비교할 약', 'Current product' if index == 0 else 'Compared product'))
                st.markdown('**' + localized(current.get('name'), lang) + '**')
                st.write(localized(current.get('strength'), lang))
                st.caption(' · '.join(filter(None, [current.get('market'), localized(current.get('form'), lang), current.get('ndc') or current.get('id')])))
                if current.get('example'):
                    st.caption(_t(lang, '저장된 예시 자료', 'Saved example record'))
                _source(current.get('sourceUrl'), lang, f'ml_compare_product_source_{key}_{index}')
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
    for side, current, counterpart in (('left', product, other), ('right', other, product)):
        unique = [item for item in current.get('ingredients', [])
                  if not any(match_ingredient_identity(item, other_item) for other_item in counterpart.get('ingredients', []))]
        if not unique:
            continue
        with st.expander(_t(lang, f"{localized(current.get('name'), lang)}에만 기록된 성분 · {len(unique)}개",
                            f"Recorded only in {localized(current.get('name'), lang)} · {len(unique)}")):
            for index, item in enumerate(unique):
                with st.container(border=True):
                    role = _t(lang, '주성분', 'Active') if item.get('kind') == 'active' else _t(lang, '첨가제', 'Excipient')
                    st.markdown('**' + localized(item.get('name'), lang) + '** · ' + role)
                    st.write(amount_text(item, lang))
                    if item.get('note'):
                        st.caption(localized(item['note'], lang))
                    _source(item.get('sourceUrl') or current.get('sourceUrl'), lang, f'ml_compare_unique_{key}_{side}_{index}')
                    for declaration in item.get('declarations', []):
                        st.write({field: value for field, value in declaration.items() if field != 'sourceUrl' and value})
    st.button(_t(lang, '비교할 다른 약 더 찾기', 'Find another medicine to compare'), key=f'ml_compare_find_{key}',
              on_click=_find_comparison_product, args=(product,), width='stretch')
    st.warning(_t(lang, "이름이 겹치지 않아도 병용 안전을 뜻하지 않습니다. 함께 사용할지는 약사에게 확인하세요.",
                  "A lack of shared names does not establish safe use together. Ask a pharmacist."))
    question = _t(lang, f"{comparison_product_label(product, lang)}와 {comparison_product_label(other, lang)}의 성분을 함께 확인해 주실 수 있나요?",
                  f"Could you review the ingredients of {comparison_product_label(product, lang)} and {comparison_product_label(other, lang)} together?")
    context = [{field: current.get(field) for field in ('id', 'market', 'name', 'strength', 'form', 'ndc', 'sourceUrl')}
               for current in (product, other)]
    st.button(_t(lang, "비교 질문을 약사 질문에 추가", "Add a comparison question"),
              key=f"ml_compare_ask_{key}", on_click=_ask, args=(product, question, context))


def _earn(quiz_id, answer):
    st.session_state.ml_learning = earn_quiz(_progress(), quiz_id, answer)
    _dirty()


def _submit_quiz(quiz_id, answer):
    quiz = next(item for item in QUIZZES if item['id'] == quiz_id)
    feedback = dict(st.session_state.get('ml_quiz_feedback', {}))
    feedback[quiz_id] = {'answer': answer, 'correct': answer == quiz['correctId']}
    st.session_state['ml_quiz_feedback'] = feedback
    if answer == quiz['correctId']:
        _earn(quiz_id, answer)


def _reset_quiz_feedback(quiz_id):
    feedback = dict(st.session_state.get('ml_quiz_feedback', {}))
    feedback.pop(quiz_id, None)
    st.session_state['ml_quiz_feedback'] = feedback


def _clear_learning():
    st.session_state['ml_learning_undo'] = {'learning': copy.deepcopy(_progress()),
        'feedback': copy.deepcopy(st.session_state.get('ml_quiz_feedback', {}))}
    st.session_state.ml_learning = empty_learning()
    st.session_state['ml_quiz_feedback'] = {}
    st.session_state['ml_quiz_revision'] = st.session_state.get('ml_quiz_revision', 0) + 1
    st.session_state.pop('ml_learning_feedback', None)
    _dirty()


def _undo_learning():
    undo = st.session_state.get('ml_learning_undo')
    if not undo:
        return
    previous, current = undo['learning'], _progress()
    if len({learning_key(item) for item in previous['entries'] + current['entries']}) > 300:
        st.session_state['ml_learning_feedback'] = {'undoLimit': True}
        return
    restored = copy.deepcopy(previous)
    for item in current['entries']:
        restored = add_learning(restored, item)
    restored['earnedQuizIds'] = list(dict.fromkeys(previous['earnedQuizIds'] + current['earnedQuizIds']))
    st.session_state.ml_learning = restored
    st.session_state['ml_quiz_feedback'] = {**undo.get('feedback', {}), **st.session_state.get('ml_quiz_feedback', {})}
    st.session_state.pop('ml_learning_undo', None)
    st.session_state.pop('ml_learning_feedback', None)
    st.session_state['ml_quiz_revision'] = st.session_state.get('ml_quiz_revision', 0) + 1
    _dirty()


def _learning_notice(lang):
    result = st.session_state.get('ml_learning_feedback')
    if not result:
        return
    if result.get('undoLimit'):
        st.warning(_t(lang, '합치면 도감 한도 300개를 넘어 되돌리지 못했어요. 현재 기록과 이전 기록은 그대로 보관 중입니다.',
                      'Restoring would exceed 300 ingredients. Your current and previous records are both retained.'))
    else:
        st.success(_t(lang, f"새로 담은 성분 {result['added']}개 · 이미 담긴 성분 {result['already']}개",
                      f"{result['added']} new ingredients · {result['already']} already in your passport"))
        if result['limit']:
            st.warning(_t(lang, f"도감 한도 300개로 {result['limit']}개는 추가하지 않았어요. 기존 기록은 유지합니다.",
                          f"{result['limit']} ingredients were not added because the 300-entry passport is full. Existing records are preserved."))


def render_passport(lang="ko", *, key_prefix="ml_passport", product=None):
    """May also be called from the home view, outside a selected product."""
    progress = _progress()
    st.subheader(_t(lang, "나의 성분 도감", "My ingredient passport"))
    st.caption(_t(lang, f"알아본 성분 {len(progress['entries'])} / 300 · 지식 스티커 {len(progress['earnedQuizIds'])}개",
                  f"{len(progress['entries'])} / 300 ingredients explored · {len(progress['earnedQuizIds'])} knowledge stickers"))
    st.caption(_t(lang, "성분명·역할과 지식 스티커를 저장해요. 제품별 함량과 복용 기록은 도감에 저장하지 않아요.",
                  "Save names, roles and knowledge stickers. Product quantities and dose-taking records do not belong in the passport."))
    if product is not None:
        known = {learning_key(item) for item in progress['entries']}
        remaining = len({learning_key(item) for item in product.get('ingredients', [])} - known)
        st.button(_t(lang, f'이 제품 성분 {remaining}개 도감에 담기' if remaining else '이 제품 성분은 모두 담겨 있어요 ✓',
                     f'Add {remaining} ingredients from this product' if remaining else 'All ingredients from this product are saved ✓'),
                  key=f'{key_prefix}_add_current', on_click=_discover_all, args=(product,),
                  disabled=remaining == 0, type='primary', width='stretch')
    _learning_notice(lang)
    if st.session_state.get('ml_learning_undo'):
        st.info(_t(lang, '도감을 비웠어요. 이 세션에서 이전 기록을 되돌릴 수 있어요.',
                   'The passport was cleared. You can restore the previous records in this session.'))
        st.button(_t(lang, '도감 비우기 되돌리기', 'Undo clearing passport'), key=f'{key_prefix}_undo', on_click=_undo_learning)
    if not progress['entries']:
        st.info(_t(lang, "약 탐험에서 성분을 도감에 담아 보세요.", "Discover ingredients in Explore to start your passport."))
        if product is None:
            st.button(_t(lang, '성분을 알아볼 약 찾기', 'Find a medicine to explore'), key=f'{key_prefix}_find', on_click=_find_medicine)
    else:
        query = st.text_input(_t(lang, '도감에서 성분 찾기', 'Find an ingredient in your passport'), key=f'{key_prefix}_search')
        entries = [item for item in progress['entries'] if query.casefold() in localized(item.get('name'), lang).casefold()]
        pages = max(1, (len(entries) + 11) // 12)
        page = st.selectbox(_t(lang, '도감 페이지', 'Passport page'), range(pages),
                            format_func=lambda value: f'{value + 1} / {pages}',
                            key=f'{key_prefix}_page_' + sha256(query.encode()).hexdigest()[:8]) if pages > 1 else 0
        if not entries:
            st.caption(_t(lang, '일치하는 성분이 없어요. 다른 이름으로 찾아보세요.', 'No matching ingredient. Try another recorded name.'))
        for item in entries[page * 12:(page + 1) * 12]:
            st.write(localized(item.get('name'), lang) + ' · ' +
                     (_t(lang, '주성분', 'Active') if item.get('kind') == 'active' else _t(lang, '첨가제', 'Excipient')))
    st.markdown("#### " + _t(lang, "지식 스티커", "Knowledge stickers"))
    for quiz in QUIZZES:
        if quiz["id"] in progress["earnedQuizIds"]:
            st.success("✓ " + localized(quiz["sticker"], lang))
            st.caption(localized(quiz['explanation'], lang))
            continue
        with st.container(border=True):
            feedback = st.session_state.get('ml_quiz_feedback', {}).get(quiz['id'])
            options = [choice[0] for choice in quiz['choices']]
            previous = feedback.get('answer') if feedback else None
            answer = st.radio(localized(quiz["question"], lang), [choice[0] for choice in quiz["choices"]],
                              index=options.index(previous) if previous in options else None,
                              format_func=lambda value, quiz=quiz: localized(dict(quiz["choices"])[value], lang),
                              key=f"{key_prefix}_quiz_{quiz['id']}_{st.session_state.get('ml_quiz_revision', 0)}",
                              on_change=_reset_quiz_feedback, args=(quiz['id'],))
            st.button(_t(lang, '정답 확인', 'Check answer'), disabled=answer is None,
                      key=f"{key_prefix}_submit_{quiz['id']}", on_click=_submit_quiz, args=(quiz['id'], answer))
            if feedback:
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
    selected_ids = st.session_state.get(saved_key, [])
    short = {'together': ('다른 약과 함께', 'Other medicines'), 'meals': ('식사 방법', 'Meals'),
             'avoid': ('음식·음료', 'Food & drink'), 'effects': ('부작용', 'Side effects'),
             'excipients': ('첨가제·알레르기', 'Excipients & allergies')}
    st.caption(_t(lang, '버튼으로 질문을 고르세요. 다시 누르면 선택을 해제해요. 최대 3개까지 담을 수 있어요.',
                  'Tap a topic to add or remove a question. Keep up to three.'))
    with st.container(key=f'ml_question_quick_{key}', horizontal=True):
        for identifier, _ in QUESTION_OPTIONS:
            chosen = identifier in selected_ids
            st.button(('✓ ' if chosen else '+ ') + _t(lang, *short[identifier]),
                      key=f'ml_question_add_{identifier}_{key}', type='primary' if chosen else 'secondary',
                      on_click=_toggle_question, args=(product, identifier), width='content')
    feedback = st.session_state.get(f'ml_question_feedback_{key}')
    notices = {'added': ('질문 카드에 담았어요.', 'Added to your question card.'),
               'already': ('이미 카드에 있는 질문이에요.', 'This question is already in your card.'),
               'removed': ('질문을 카드에서 뺐어요.', 'Removed from your question card.'),
               'replaced': ('최대 3개에 맞춰 가장 먼저 고른 질문을 새 질문으로 바꿨어요.',
                            'Replaced the oldest selected question to keep the latest three.')}
    if feedback in notices:
        st.success(_t(lang, *notices[feedback]))
    revision = st.session_state.get(f"ml_question_revision_{key}", 0)
    widget_key = f"ml_question_selection_{key}_{revision}"
    selection = st.multiselect(_t(lang, "약사에게 물어볼 질문을 최대 3개 골라 주세요", "Choose up to three questions for your pharmacist"),
                               questions, default=[value for value in st.session_state.get(saved_key, []) if value in questions][:3], max_selections=3,
                               format_func=lambda identifier: questions[identifier], key=widget_key,
                               on_change=_remember_choice, args=(widget_key, saved_key))
    if not selection:
        st.caption(_t(lang, "질문을 고르면 큰 글씨 카드로 정리해 드려요.", "Choose a question to prepare a clear question card."))
        return
    st.caption(_t(lang, f'선택한 질문 {len(selection)} / 3', f'Selected questions {len(selection)} / 3'))
    card = question_card(product, [questions[identifier] for identifier in selection], lang)
    heading = _t(lang, "약사님, 함께 확인해 주세요", "Questions for my pharmacist")
    html = (f'<article class="ml-pharmacist-card"><h3>{escape(heading)}</h3>'
            f'<h2>{escape(card["name"])}</h2><p>{escape(card["maker"])} · {escape(card["id"])}</p>'
            f'<p>{escape(comparison_product_label(product, lang))}</p>'
            f'<p>{escape(card["activeNames"])}</p><ol>'
            + "".join(f"<li>{escape(text)}</li>" for text in card["questions"]) + "</ol></article>")
    st.markdown(html, unsafe_allow_html=True)
    context_products = {}
    contexts = st.session_state.get(f'ml_question_context_{key}', {})
    for identifier in selection:
        for current in contexts.get(identifier, []):
            context_products[product_key(current)] = current
    if context_products:
        st.markdown('#### ' + _t(lang, '함께 확인할 제품과 원문', 'Products and sources to review together'))
        for index, current in enumerate(context_products.values()):
            st.write(comparison_product_label(current, lang))
            _source(current.get('sourceUrl'), lang, f'ml_question_context_source_{key}_{index}')
    st.caption(_t(lang, "이 화면을 약사에게 보여 주세요. 다른 약·영양제와 알레르기도 함께 알려 주세요.",
                  "Show this screen to your pharmacist, along with your other medicines, supplements and allergies."))
    content = "\n".join([heading, card["name"], card["maker"], card["id"], comparison_product_label(product, lang), card["activeNames"], "",
        *[f"{i + 1}. {q}" for i, q in enumerate(card["questions"])], "", card["sourceUrl"],
        *['\n' + comparison_product_label(current, lang) + '\n' + str(current.get('sourceUrl') or '') for current in context_products.values()]])
    st.download_button(_t(lang, "질문 카드 저장", "Save question card"), content,
                       file_name=f"{APP_NAME.lower()}-pharmacist-questions.txt", mime="text/plain", key=f"ml_question_download_{key}")
    _source(card["sourceUrl"], lang, f"ml_question_source_{key}")


def render_pharmacy(product, lang="ko", *, compact=False):
    remember_product(product)
    key = _key(product)
    st.markdown('<style>.ml-pharmacist-card{padding:1.5rem;border:1px solid #c5dfd4;border-radius:20px;background:#f5fbf8;color:#234740}.ml-pharmacist-card li{font-size:1.2rem;line-height:1.7;margin:.7rem 0}.ml-pharmacist-card h2{font-size:1.4rem}</style>', unsafe_allow_html=True)
    if compact:
        _compact_tools(product, lang, key)
        return
    selected = st.session_state.get(f'ml_pharmacy_feature_{key}')
    st.markdown('### ' + _t(lang, "필요한 정보 바로 보기", "Useful information"))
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
            _learning_notice(lang)
            _tour(product, lang)
        elif selected == "compare":
            _compare(product, lang)
        elif selected == "passport":
            render_passport(lang, key_prefix=f"ml_passport_{key}", product=product)
        else:
            _questions(product, lang)
