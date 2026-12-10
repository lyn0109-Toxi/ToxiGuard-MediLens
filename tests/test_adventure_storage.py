"""Adventure progress stays separate while using the existing device bridge."""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from medilens_adventure import empty_adventure, resolve_event
from medilens_storage import empty_wallet
from pharmacy import empty_learning


class MemoryDeviceBridge:
    def __init__(self, data=None):
        self.saved = deepcopy(data)
        self.writes = []

    def __call__(self, *, command, payload, **kwargs):
        if command:
            self.saved = json.loads(json.dumps(payload, ensure_ascii=False, allow_nan=False))
            self.writes.append(deepcopy(self.saved))
            return {'ack': command, 'today': '2026-12-10'}
        return {'data': deepcopy(self.saved), 'today': '2026-12-10'}


def completed_adventure():
    return resolve_event(empty_adventure(), 'camp-name', 'read-details')


def storage_app(initial=None):
    return AppTest.from_string(
        'import streamlit as st\n'
        'from medilens_storage import render_storage, mark_dirty\n'
        'from medilens_adventure import resolve_event\n'
        'if not st.session_state.get("test_initialized"):\n'
        f'    st.session_state.update({initial or {}!r})\n'
        '    st.session_state["test_initialized"] = True\n'
        'def complete_event():\n'
        '    st.session_state["ml_adventure"] = resolve_event(st.session_state.ml_adventure, "camp-name", "read-details")\n'
        '    mark_dirty()\n'
        'if render_storage("en"):\n'
        '    st.button("Complete learning event", key="test_complete", on_click=complete_event)\n',
        default_timeout=10,
    ).run()


class AdventureDeviceStorageTests(TestCase):
    def healthy(self, app):
        self.assertFalse(app.exception, [item.value for item in app.exception])

    def test_initial_empty_browser_provides_three_independent_defaults(self):
        bridge = MemoryDeviceBridge()
        with patch('medilens_storage._bridge', side_effect=bridge):
            app = storage_app()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_wallet'], empty_wallet())
        self.assertEqual(app.session_state['ml_learning'], empty_learning())
        self.assertEqual(app.session_state['ml_adventure'], empty_adventure())
        self.assertEqual(bridge.writes, [])

    def test_event_write_ack_and_new_session_restore_preserve_other_records(self):
        wallet = empty_wallet()
        wallet['profile']['foodAllergies'] = ['milk']
        learning = empty_learning()
        learning['earnedQuizIds'] = ['amount-not-zero']
        bridge = MemoryDeviceBridge({'wallet': wallet, 'learning': learning})
        with patch('medilens_storage._bridge', side_effect=bridge):
            app = storage_app()
            self.healthy(app)
            app.button(key='test_complete').click().run()
            self.healthy(app)
            self.assertEqual(bridge.saved['adventure'], completed_adventure())
            self.assertEqual(bridge.saved['wallet'], wallet)
            self.assertEqual(bridge.saved['learning'], learning)
            self.assertNotIn('ml_storage_pending', app.session_state)
            restored = storage_app()
        self.healthy(restored)
        self.assertEqual(restored.session_state['ml_adventure'], completed_adventure())
        self.assertEqual(restored.session_state['ml_wallet'], wallet)
        self.assertEqual(restored.session_state['ml_learning'], learning)

    def test_legacy_payload_without_adventure_keeps_existing_session_progress(self):
        bridge = MemoryDeviceBridge({'wallet': empty_wallet(), 'learning': empty_learning()})
        with patch('medilens_storage._bridge', side_effect=bridge):
            app = storage_app({'ml_adventure': completed_adventure()})
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure'], completed_adventure())
        self.assertEqual(bridge.writes, [])

    def test_unknown_adventure_records_do_not_change_wallet_or_passport(self):
        learning = empty_learning()
        learning['earnedQuizIds'] = ['read-the-label']
        bridge = MemoryDeviceBridge({'wallet': empty_wallet(), 'learning': learning,
            'adventure': {'version': 1, 'completedEventIds': ['not-a-real-event'],
                          'unlockedCodexIds': ['not-a-real-card']}})
        with patch('medilens_storage._bridge', side_effect=bridge):
            app = storage_app()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_adventure'], empty_adventure())
        self.assertEqual(app.session_state['ml_wallet'], empty_wallet())
        self.assertEqual(app.session_state['ml_learning'], learning)

    def test_session_only_mode_keeps_adventure_without_invoking_browser_storage(self):
        progress = completed_adventure()
        with patch('medilens_storage._bridge') as bridge:
            app = storage_app({'ml_storage_session_only': True, 'ml_adventure': progress})
        self.healthy(app)
        bridge.assert_not_called()
        self.assertEqual(app.session_state['ml_adventure'], progress)
        self.assertTrue(any('session storage only' in item.value for item in app.caption))
