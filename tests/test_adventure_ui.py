"""Real widget flows for the independent learning expedition.

Synthetic progress only; these tests do not read a browser or a patient's data.
"""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from medilens_adventure import CODEX, DISTRICTS, EVENTS, empty_adventure, resolve_event
from medilens_storage import empty_wallet


def expedition_app(*, progress=None):
    seed = '' if progress is None else f'st.session_state.setdefault("ml_adventure", {progress!r})\n'
    return AppTest.from_string(
        'import streamlit as st\n'
        'from medilens_adventure_ui import render_adventure\n'
        + seed
        + 'lang = st.selectbox("Test language", ["ko", "en"], key="test_language")\n'
        'render_adventure(lang)\n', default_timeout=10,
    ).run()


def screen_text(app):
    return '\n'.join(str(item.value) for kind in ('markdown', 'caption', 'info', 'success', 'warning')
                     for item in getattr(app, kind))


def select_event(app, event):
    app.button(key='ml_adventure_district_' + event['districtId']).click().run()
    app.selectbox(key='ml_adventure_event_' + event['districtId']).select(event['id']).run()


def answer_event(app, event, answer):
    app.radio(key='ml_adventure_answer_' + event['id']).set_value(answer).run()
    app.button(key='ml_adventure_submit_' + event['id']).click().run()


class DelayedDeviceBridge:
    """Emulate the component delivering its write acknowledgement on a later rerun."""
    def __init__(self):
        self.saved = {'wallet': empty_wallet(),
                      'learning': {'version': 1, 'entries': [], 'earnedQuizIds': []},
                      'adventure': empty_adventure()}
        self.pending = None
        self.acknowledged = []

    def __call__(self, *, command, payload, **kwargs):
        if command:
            if self.pending != command:
                self.pending = command
                previous = deepcopy(self.saved)
                self.saved = deepcopy(payload)
                return {'data': previous, 'today': '2026-12-10'}
            self.acknowledged.append(command)
            return {'ack': command, 'today': '2026-12-10'}
        return {'data': deepcopy(self.saved), 'today': '2026-12-10'}


class AdventureWidgetTests(TestCase):
    def healthy(self, app):
        self.assertFalse(app.exception, [item.value for item in app.exception])

    def test_every_district_is_available_immediately_and_choice_starts_unselected(self):
        app = expedition_app()
        self.healthy(app)
        for district in DISTRICTS:
            with self.subTest(district=district['id']):
                button = app.button(key='ml_adventure_district_' + district['id'])
                self.assertFalse(button.disabled)
                button.click().run()
                self.healthy(app)
                events = [event for event in EVENTS if event['districtId'] == district['id']]
                chosen = app.selectbox(key='ml_adventure_event_' + district['id']).value
                self.assertIn(chosen, [event['id'] for event in events])
                self.assertIsNone(app.radio(key='ml_adventure_answer_' + chosen).value)
                self.assertTrue(app.button(key='ml_adventure_submit_' + chosen).disabled)
        self.assertEqual(app.session_state['ml_adventure'], empty_adventure())

    def test_correct_choice_discovers_one_card_and_star_without_repeat_rewards(self):
        event = EVENTS[0]
        app = expedition_app()
        answer_event(app, event, event['correctId'])
        self.healthy(app)
        saved = deepcopy(app.session_state['ml_adventure'])
        self.assertEqual(saved['completedEventIds'], [event['id']])
        self.assertEqual(saved['unlockedCodexIds'], list(event['codexIds']))
        self.assertIn('지식별 +1', screen_text(app))
        self.assertIn(event['explanation']['ko'], screen_text(app))
        self.assertIn(event['sourceUrl'], [link.proto.url for link in app.get('link_button')])
        app.button(key='ml_adventure_submit_' + event['id']).click().run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure'], saved)
        self.assertNotIn('지식별 +1', screen_text(app))
        self.assertIn('이미 모은 별', screen_text(app))

    def test_wrong_choice_explanation_and_answer_survive_district_switch(self):
        event = EVENTS[0]
        wrong = next(choice['id'] for choice in event['choices'] if choice['id'] != event['correctId'])
        app = expedition_app()
        answer_event(app, event, wrong)
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure'], empty_adventure())
        app.button(key='ml_adventure_district_tower').click().run()
        app.button(key='ml_adventure_district_' + event['districtId']).click().run()
        self.healthy(app)
        self.assertEqual(app.radio(key='ml_adventure_answer_' + event['id']).value, wrong)
        self.assertIn(event['explanation']['ko'], screen_text(app))
        self.assertIn('해설을 읽고', screen_text(app))
        app.radio(key='ml_adventure_answer_' + event['id']).set_value(event['correctId']).run()
        self.assertNotIn(event['explanation']['ko'], screen_text(app))
        app.button(key='ml_adventure_submit_' + event['id']).click().run()
        self.assertEqual(app.session_state['ml_adventure']['completedEventIds'], [event['id']])

    def test_next_event_changes_visible_event_and_finishing_area_keeps_other_areas_open(self):
        app = expedition_app()
        camp_events = [event for event in EVENTS if event['districtId'] == 'camp']
        for index, event in enumerate(camp_events):
            self.assertEqual(app.selectbox(key='ml_adventure_event_camp').value, event['id'])
            answer_event(app, event, event['correctId'])
            self.healthy(app)
            if index < len(camp_events) - 1:
                app.button(key='ml_adventure_next').click().run()
                self.healthy(app)
        self.assertIn('이 구역을 모두 탐험했어요', screen_text(app))
        self.assertFalse(any(button.key == 'ml_adventure_next' for button in app.button))
        app.button(key='ml_adventure_district_forest').click().run()
        self.healthy(app)
        self.assertEqual(app.selectbox(key='ml_adventure_event_forest').value, 'forest-active')

    def test_codex_filters_search_and_related_event_open_exact_cross_district_event(self):
        app = expedition_app()
        event = EVENTS[0]
        answer_event(app, event, event['correctId'])
        app.segmented_control(key='ml_adventure_mode').set_value('codex').run()
        app.segmented_control(key='ml_adventure_codex_scope').set_value('collected').run()
        self.healthy(app)
        self.assertEqual(len(app.expander), 1)
        self.assertIn(CODEX[0]['title']['ko'], app.expander[0].label)
        self.assertIn(CODEX[0]['detail']['ko'], screen_text(app))
        app.segmented_control(key='ml_adventure_codex_scope').set_value('missing').run()
        app.text_input(key='ml_adventure_codex_query').set_value('자몽').run()
        self.healthy(app)
        self.assertEqual(len(app.expander), 1)
        self.assertIn('자몽', app.expander[0].label)
        app.button(key='ml_adventure_card_grapefruit-check').click().run()
        self.healthy(app)
        self.assertEqual(app.segmented_control(key='ml_adventure_mode').value, 'map')
        self.assertEqual(app.session_state['ml_adventure_district'], 'garden')
        self.assertEqual(app.selectbox(key='ml_adventure_event_garden').value, 'garden-grapefruit')
        self.assertIn('자몽 정원지기', screen_text(app))
        with self.assertRaises(KeyError):
            app.session_state['ml_adventure_requested_event']

    def test_language_switch_preserves_event_answer_feedback_and_selected_district(self):
        event = next(event for event in EVENTS if event['id'] == 'bridge-details')
        app = expedition_app()
        select_event(app, event)
        wrong = next(choice['id'] for choice in event['choices'] if choice['id'] != event['correctId'])
        answer_event(app, event, wrong)
        feedback = deepcopy(app.session_state['ml_adventure_feedback'])
        app.selectbox(key='test_language').set_value('en').run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure_district'], 'bridge')
        self.assertEqual(app.selectbox(key='ml_adventure_event_bridge').value, event['id'])
        self.assertEqual(app.radio(key='ml_adventure_answer_' + event['id']).value, wrong)
        self.assertEqual(app.session_state['ml_adventure_feedback'], feedback)
        self.assertIn(event['explanation']['en'], screen_text(app))
        app.selectbox(key='test_language').set_value('ko').run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure_feedback'], feedback)
        self.assertIn(event['explanation']['ko'], screen_text(app))

    def test_completed_collection_can_be_revisited_without_extra_rewards(self):
        progress = empty_adventure()
        for event in EVENTS:
            progress = resolve_event(progress, event['id'], event['correctId'])
        app = expedition_app(progress=progress)
        self.healthy(app)
        self.assertIn(f'탐험 완료 {len(EVENTS)}/{len(EVENTS)}', app.get('progress')[0].proto.text)
        self.assertIn(EVENTS[0]['explanation']['ko'], screen_text(app))
        answer_event(app, EVENTS[0], EVENTS[0]['correctId'])
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure'], progress)
        app.segmented_control(key='ml_adventure_mode').set_value('codex').run()
        app.segmented_control(key='ml_adventure_codex_scope').set_value('missing').run()
        self.healthy(app)
        self.assertFalse(app.expander)
        self.assertTrue(any('맞는 카드가 없어요' in item.value for item in app.info))

    def test_passport_entry_opens_real_map_through_mobile_navigation(self):
        app = AppTest.from_string(
            'import streamlit as st\n'
            'st.session_state["ml_storage_restored"] = True\n'
            'from medilens_mobile_ui import render_mobile\n'
            'render_mobile("ko")\n', default_timeout=10,
        ).run()
        self.healthy(app)
        app.segmented_control(key='ml_mobile_view').set_value('passport').run()
        app.button(key='ml_passport_adventure').click().run()
        self.healthy(app)
        self.assertEqual(app.segmented_control(key='ml_mobile_view').value, 'adventure')
        self.assertTrue(app.button(key='ml_adventure_district_camp'))
        self.assertIn('작은 약국 탐험대', screen_text(app))
        self.assertEqual(app.session_state['ml_learning']['entries'], [])
        app.segmented_control(key='ml_mobile_view').set_value('passport').run()
        self.healthy(app)
        self.assertTrue(app.button(key='ml_passport_adventure'))

    def test_reward_explanation_stays_on_completed_event_through_storage_ack_and_later_reruns(self):
        bridge = DelayedDeviceBridge()
        with patch('medilens_storage._bridge', side_effect=bridge):
            app = AppTest.from_string(
                'import streamlit as st\n'
                'from medilens_storage import render_storage\n'
                'from medilens_adventure_ui import render_adventure\n'
                'lang = st.selectbox("Test language", ["ko", "en"], key="test_language")\n'
                'if render_storage(lang):\n'
                '    render_adventure(lang)\n', default_timeout=10,
            ).run()
            event = EVENTS[0]
            answer_event(app, event, event['correctId'])
            self.healthy(app)
            self.assertTrue(app.session_state['ml_storage_pending'])
            self.assertFalse(bridge.acknowledged)
            for phase in ('awaiting acknowledgement', 'acknowledged', 'unrelated rerun'):
                with self.subTest(phase=phase):
                    self.healthy(app)
                    self.assertEqual(app.selectbox(key='ml_adventure_event_camp').value, event['id'])
                    self.assertEqual(app.session_state['ml_adventure']['completedEventIds'], [event['id']])
                    self.assertEqual(app.session_state['ml_adventure']['unlockedCodexIds'], list(event['codexIds']))
                    self.assertIn(event['title']['ko'], screen_text(app))
                    self.assertIn(event['explanation']['ko'], screen_text(app))
                    self.assertIn('지식별 +1', screen_text(app))
                    self.assertIn(event['sourceUrl'], [link.proto.url for link in app.get('link_button')])
                    app.run()
            self.assertTrue(bridge.acknowledged)
            self.assertEqual(bridge.saved['adventure'], app.session_state['ml_adventure'])
            app.selectbox(key='test_language').set_value('en').run()
            self.healthy(app)
            self.assertEqual(app.selectbox(key='ml_adventure_event_camp').value, event['id'])
            self.assertIn(event['explanation']['en'], screen_text(app))
            self.assertIn('Knowledge star +1', screen_text(app))
            # Hiding the map genuinely disposes its widget state, just as a
            # browser-side identity change can. The completed selection and
            # reward explanation must survive the next widget mount too.
            app.segmented_control(key='ml_adventure_mode').set_value('codex').run()
            app.segmented_control(key='ml_adventure_mode').set_value('map').run()
            self.healthy(app)
            self.assertEqual(app.selectbox(key='ml_adventure_event_camp').value, event['id'])
            self.assertIn(event['explanation']['en'], screen_text(app))
            self.assertIn('Knowledge star +1', screen_text(app))
            app.button(key='ml_adventure_next').click().run()
            self.healthy(app)
            self.assertEqual(app.selectbox(key='ml_adventure_event_camp').value, 'camp-source')

