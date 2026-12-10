"""A small, accessible learning map; every interaction is a native widget."""
from __future__ import annotations

from base64 import b64encode
from functools import lru_cache
from hashlib import sha256
from html import escape
from pathlib import Path

import streamlit as st

from medilens_adventure import (
    CODEX, DISTRICTS, EVENTS, empty_adventure, resolve_event,
)
from pharmacy import localized


def _t(lang, ko, en):
    return ko if lang == 'ko' else en


@lru_cache(maxsize=1)
def _map_image():
    path = Path(__file__).parent / 'assets/mobile/play/adventure-map-v1.png'
    return 'data:image/png;base64,' + b64encode(path.read_bytes()).decode('ascii')


def _progress():
    if 'ml_adventure' not in st.session_state:
        st.session_state['ml_adventure'] = empty_adventure()
    return st.session_state['ml_adventure']


def open_adventure():
    st.session_state['ml_mobile_requested_view'] = 'adventure'


def _district(district_id):
    st.session_state['ml_adventure_district'] = district_id


def _open_event(event_id):
    event = next(item for item in EVENTS if item['id'] == event_id)
    _district(event['districtId'])
    st.session_state['ml_adventure_mode'] = 'map'
    st.session_state['ml_adventure_requested_event'] = event_id


def _remember_event(district_id, widget_key):
    # Completion badges and translated option labels can recreate a selectbox.
    # Its durable selection must outlive the transient widget and storage ack.
    st.session_state['ml_adventure_selected_' + district_id] = st.session_state[widget_key]


def _check_event(event_id, answer):
    before = _progress()
    event = next(item for item in EVENTS if item['id'] == event_id)
    st.session_state['ml_adventure_selected_' + event['districtId']] = event_id
    correct = answer == event['correctId']
    feedback = dict(st.session_state.get('ml_adventure_feedback', {}))
    feedback[event_id] = {'answer': answer, 'correct': correct,
                          'new': correct and event_id not in before['completedEventIds']}
    st.session_state['ml_adventure_feedback'] = feedback
    after = resolve_event(before, event_id, answer)
    if after != before:
        st.session_state['ml_adventure'] = after
        from medilens_storage import mark_dirty
        mark_dirty()


def _clear_feedback(event_id):
    feedback = dict(st.session_state.get('ml_adventure_feedback', {}))
    feedback.pop(event_id, None)
    st.session_state['ml_adventure_feedback'] = feedback


def map_html(lang, district_id):
    # Landmarks correspond to the generated original map, not invisible hit areas.
    positions = ((19, 57), (20, 25), (50, 20), (51, 49), (81, 26), (83, 55))
    pins = ''.join(
        f'<span class="ml-adventure-pin" data-current="{str(district["id"] == district_id).lower()}" '
        f'style="left:{x}%;top:{y}%" aria-hidden="true">{index}</span>'
        for index, (district, (x, y)) in enumerate(zip(DISTRICTS, positions), 1)
    )
    return ('<div class="ml-adventure-map"><img src="' + _map_image() + '" alt="'
            + escape(_t(lang, '길로 이어진 캠프·숲·광산·다리·정원·탑의 탐험 지도',
                        'An island with a camp, forest, mine, bridge, garden and tower connected by trails'))
            + '">' + pins + '<span class="ml-adventure-spark" aria-hidden="true">✦</span></div>')


def _event_view(lang, district, progress):
    events = [item for item in EVENTS if item['districtId'] == district['id']]
    ids = [item['id'] for item in events]
    widget_key = 'ml_adventure_event_' + district['id']
    saved_key = 'ml_adventure_selected_' + district['id']
    requested = st.session_state.pop('ml_adventure_requested_event', None)
    if requested in ids:
        st.session_state[saved_key] = requested
    selected = st.session_state.get(saved_key, st.session_state.get(widget_key))
    if selected not in ids:
        selected = next((eid for eid in ids if eid not in progress['completedEventIds']), ids[0])
    st.session_state[saved_key] = selected
    st.session_state[widget_key] = selected
    chosen = st.selectbox(_t(lang, '이 구역 이벤트', 'Events in this area'), ids,
                          format_func=lambda eid: ('✓ ' if eid in progress['completedEventIds'] else '')
                          + localized(next(item for item in events if item['id'] == eid)['title'], lang),
                          key=widget_key, on_change=_remember_event, args=(district['id'], widget_key))
    event = next(item for item in events if item['id'] == chosen)
    complete = chosen in progress['completedEventIds']
    with st.container(border=True, key='ml_adventure_event_panel'):
        st.caption(_t(lang, '완료한 이벤트 · 다시 읽을 수 있어요' if complete else '짧은 이벤트 · 정답을 찾으면 카드와 별을 모아요',
                          'Completed · revisit any time' if complete else 'A short event · discover a card and a star'))
        st.markdown('### ' + localized(event['title'], lang))
        st.write(localized(event['prompt'], lang))
        choices = {item['id']: localized(item['label'], lang) for item in event['choices']}
        feedback = st.session_state.get('ml_adventure_feedback', {}).get(chosen)
        previous = feedback.get('answer') if feedback else None
        answer = st.radio(_t(lang, '어떻게 할까요?', 'What would you do?'), list(choices),
                          index=list(choices).index(previous) if previous in choices else None,
                          format_func=choices.get, key='ml_adventure_answer_' + chosen,
                          on_change=_clear_feedback, args=(chosen,))
        st.button(_t(lang, '선택 확인', 'Check choice'), key='ml_adventure_submit_' + chosen,
                  disabled=answer is None, on_click=_check_event, args=(chosen, answer),
                  type='primary', width='stretch')
        if feedback:
            if feedback['correct']:
                st.success(_t(lang, '새 카드 발견! 지식별 +1' if feedback['new'] else '이미 모은 별이에요. 설명을 다시 살펴봐요.',
                              'New card discovered! Knowledge star +1' if feedback['new'] else 'You already earned this star. Revisit the explanation.'))
            else:
                st.info(_t(lang, '해설을 읽고 한 번 더 골라 보세요.', 'Read the explanation and try another choice.'))
        if feedback or complete:
            st.write(localized(event['explanation'], lang))
            st.link_button(_t(lang, '근거 읽기', 'Read the source'), event['sourceUrl'], icon=':material/open_in_new:')
            rewards = [item for item in CODEX if item['id'] in event['codexIds']]
            if complete:
                for card in rewards:
                    st.markdown('**' + card['icon'] + ' ' + localized(card['title'], lang) + '**')
                    st.caption(localized(card['summary'], lang))
        following = next((eid for eid in ids if eid != chosen and eid not in progress['completedEventIds']), None)
        if following:
            st.button(_t(lang, '다음 이벤트 →', 'Next event →'), key='ml_adventure_next',
                      on_click=_open_event, args=(following,), width='stretch')
        elif all(eid in progress['completedEventIds'] for eid in ids):
            st.success(_t(lang, '이 구역을 모두 탐험했어요! 지도에서 다른 곳을 골라 보세요.',
                          'Area explored! Choose another place on the map.'))


def _codex_view(lang, progress):
    st.caption(_t(lang, '이벤트에서 발견한 지식 카드예요. 제품에서 모은 실제 성분은 기존 성분 도감에 그대로 있어요.',
                      'Knowledge cards discovered in events. Your product ingredient passport remains separate.'))
    query = st.text_input(_t(lang, '카드 이름·내용 찾기', 'Search card names and contents'), key='ml_adventure_codex_query')
    scope = st.segmented_control(_t(lang, '카드 보기', 'Show cards'), ['all', 'collected', 'missing'],
                                 default='all', required=True, key='ml_adventure_codex_scope',
                                 format_func=lambda value: {'all': _t(lang, '전체', 'All'), 'collected': _t(lang, '모은 카드', 'Collected'),
                                                            'missing': _t(lang, '미발견', 'Undiscovered')}[value])
    unlocked = set(progress['unlockedCodexIds'])
    cards = [card for card in CODEX if (scope != 'collected' or card['id'] in unlocked)
             and (scope != 'missing' or card['id'] not in unlocked)
             and query.casefold() in ' '.join(localized(card[field], lang) for field in ('title', 'summary', 'detail')).casefold()]
    st.caption(_t(lang, f'{len(cards)}개 카드', f'{len(cards)} cards'))
    if not cards:
        st.info(_t(lang, '맞는 카드가 없어요. 다른 검색어나 보기 옵션을 골라 주세요.', 'No matching cards. Try another search or filter.'))
        return
    pages = (len(cards) + 5) // 6
    page = st.selectbox(_t(lang, '카드 페이지', 'Card page'), range(pages),
                        format_func=lambda n: f'{n + 1} / {pages}',
                        key='ml_adventure_codex_page_' + sha256((query + str(scope)).encode()).hexdigest()[:8]) if pages > 1 else 0
    for card in cards[page * 6:(page + 1) * 6]:
        found = card['id'] in unlocked
        with st.expander(('✓ ' if found else '◇ ') + card['icon'] + ' ' + localized(card['title'], lang)):
            st.write(localized(card['summary'], lang))
            if found:
                st.write(localized(card['detail'], lang))
                st.link_button(_t(lang, '카드 출처', 'Card source'), card['sourceUrl'], key='ml_adventure_source_' + card['id'])
            else:
                st.caption(_t(lang, '관련 이벤트를 풀면 카드가 펼쳐져요.', 'Complete its event to discover the full card.'))
            event = next((event for event in EVENTS if card['id'] in event['codexIds']), None)
            if event:
                st.button(_t(lang, '관련 이벤트 열기', 'Open related event'), key='ml_adventure_card_' + card['id'],
                          on_click=_open_event, args=(event['id'],), width='stretch')


def render_adventure(lang='ko'):
    progress = _progress()
    completed = len(progress['completedEventIds'])
    collected = len(progress['unlockedCodexIds'])
    st.markdown('<header class="ml-adventure-heading"><span class="ml-adventure-kicker">NORA’S ADVENTURE</span><h2>'
                + _t(lang, '작은 약국 탐험대', 'Little pharmacy expedition') + '</h2><p>'
                + _t(lang, '길을 고르고, 수수께끼를 풀고, 지식을 모아요.', 'Choose a path, solve a puzzle, collect a discovery.')
                + '</p><div class="ml-adventure-hud"><span>✦ ' + _t(lang, '지식별', 'Stars')
                + f' <strong>{completed} / {len(EVENTS)}</strong></span><span>▤ ' + _t(lang, '발견 카드', 'Cards')
                + f' <strong>{collected} / {len(CODEX)}</strong></span></div></header>', unsafe_allow_html=True)
    st.progress(completed / max(1, len(EVENTS)), text=_t(lang, f'탐험 완료 {completed}/{len(EVENTS)}', f'Events completed {completed}/{len(EVENTS)}'))
    mode = st.segmented_control(_t(lang, '탐험 보기', 'Expedition view'), ['map', 'codex'], required=True,
                                default='map', key='ml_adventure_mode',
                                format_func=lambda value: _t(lang, '탐험 지도', 'Adventure map') if value == 'map' else _t(lang, '수집 카드 도감', 'Card collection'))
    if mode == 'codex':
        _codex_view(lang, progress)
        return
    district_id = st.session_state.get('ml_adventure_district', DISTRICTS[0]['id'])
    district = next((item for item in DISTRICTS if item['id'] == district_id), DISTRICTS[0])
    st.markdown(map_html(lang, district['id']), unsafe_allow_html=True)
    st.caption(_t(lang, '지도 아래 구역 버튼을 눌러 이동해요. 모든 구역은 지금 탐험할 수 있어요.',
                      'Use the area buttons below the map. Every area is ready to explore.'))
    with st.container(key='ml_adventure_districts'):
        columns = st.columns(2)
        for index, area in enumerate(DISTRICTS):
            ids = [item['id'] for item in EVENTS if item['districtId'] == area['id']]
            count = sum(eid in progress['completedEventIds'] for eid in ids)
            with columns[index % 2]:
                st.button(f'{index + 1}. ' + localized(area['name'], lang) + f' · {count}/{len(ids)}',
                          key='ml_adventure_district_' + area['id'], on_click=_district, args=(area['id'],),
                          type='primary' if area['id'] == district['id'] else 'secondary', width='stretch')
    st.caption(localized(district['description'], lang))
    _event_view(lang, district, progress)
