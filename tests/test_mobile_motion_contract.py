"""One motion preference across native controls and decorative mobile PNGs."""
from pathlib import Path
import re
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]


def css_rules(source, context=()):
    """Read declaration blocks while retaining their enclosing media query."""
    source = re.sub(r'/\*.*?\*/', '', source, flags=re.S)
    cursor = 0
    while (opening := source.find('{', cursor)) >= 0:
        selector = source[cursor:opening].strip()
        depth, closing = 1, opening + 1
        while depth and closing < len(source):
            depth += (source[closing] == '{') - (source[closing] == '}')
            closing += 1
        if depth:
            raise AssertionError('Unbalanced CSS block')
        body = source[opening + 1:closing - 1]
        if selector.startswith('@'):
            yield from css_rules(body, context + (selector,))
        else:
            yield selector, body, context
        cursor = closing


class MobileMotionContractTests(TestCase):
    def app(self):
        with patch('medilens_storage._bridge', return_value={'data': None, 'today': '2026-12-08'}):
            return AppTest.from_file(str(ROOT / 'app.py')).run(timeout=20)

    def assert_motion_style(self, app, state):
        self.assertFalse(app.exception)
        assignments = []
        for node in app.get('html'):
            assignments.extend(re.findall(r'--medilens-motion\s*:\s*(running|paused)\s*[;}]', node.proto.body))
        self.assertTrue(assignments, 'The rendered page must define its effective motion preference.')
        self.assertEqual(set(assignments), {state})

    def test_visible_motion_control_and_sidebar_share_one_effective_preference(self):
        app = self.app()
        self.assertTrue(app.toggle(key='medilens_background_motion').value)
        self.assertTrue(app.toggle(key='ml_mobile_motion_enabled').value)
        app.toggle(key='ml_mobile_motion_enabled').set_value(False).run(timeout=20)
        self.assertFalse(app.toggle(key='medilens_background_motion').value)
        self.assert_motion_style(app, 'paused')
        app.toggle(key='medilens_background_motion').set_value(True).run(timeout=20)
        self.assertTrue(app.toggle(key='ml_mobile_motion_enabled').value)
        self.assert_motion_style(app, 'running')

    def test_language_change_keeps_both_motion_controls_and_injected_state_in_sync(self):
        app = self.app()
        app.toggle(key='ml_mobile_motion_enabled').set_value(False).run(timeout=20)
        app.segmented_control(key='medilens_language').set_value('ko').run(timeout=20)
        self.assertFalse(app.toggle(key='medilens_background_motion').value)
        self.assertFalse(app.toggle(key='ml_mobile_motion_enabled').value)
        self.assert_motion_style(app, 'paused')
        app.toggle(key='ml_mobile_motion_enabled').set_value(True).run(timeout=20)
        app.segmented_control(key='medilens_language').set_value('en').run(timeout=20)
        self.assertTrue(app.toggle(key='medilens_background_motion').value)
        self.assertTrue(app.toggle(key='ml_mobile_motion_enabled').value)
        self.assert_motion_style(app, 'running')

    def test_standalone_mobile_render_does_not_depend_on_brand_css_for_motion_state(self):
        app = AppTest.from_string(
            "import streamlit as st\n"
            "st.session_state.setdefault('medilens_background_motion', False)\n"
            "st.session_state['ml_storage_restored'] = True\n"
            "from medilens_mobile_ui import render_mobile\n"
            "render_mobile('en')\n").run(timeout=20)
        self.assertFalse(app.toggle(key='ml_mobile_motion_enabled').value)
        self.assert_motion_style(app, 'paused')
        app.toggle(key='ml_mobile_motion_enabled').set_value(True).run(timeout=20)
        self.assertTrue(app.session_state['medilens_background_motion'])
        self.assert_motion_style(app, 'running')

    def test_visible_decorative_images_share_pause_control_and_system_reduce_motion(self):
        rules = list(css_rules((ROOT / 'medilens_mobile.css').read_text()))
        images = ('.ml-illustrated-heading img', '.ml-pharmacy-art',
                  '.ml-activity-tile img', '.ml-meal-art')
        for image in images:
            with self.subTest(image=image):
                matching = [(body, context) for selector, body, context in rules
                            if image in selector]
                self.assertTrue(any(not context and re.search(r'animation\s*:', body)
                                    and 'var(--medilens-motion' in body.replace(' ', '')
                                    for body, context in matching),
                                'Visible illustration animation must follow the same pause preference.')
                self.assertTrue(any(any('prefers-reduced-motion' in item and 'reduce' in item
                                        for item in context) and re.search(r'animation\s*:\s*none\b', body)
                                    for body, context in matching),
                                'System reduce motion must override decorative animation.')
        text_containers = {'.ml-illustrated-heading', '.ml-pharmacy-card', '.ml-meal-card',
                           '.ml-stat-grid', '.ml-pharmacist-card'}
        for selector, body, context in rules:
            if not context and text_containers.intersection(part.strip() for part in selector.split(',')):
                self.assertIsNone(re.search(r'animation\s*:', body),
                                  'Product names, quantities and precautions must remain stationary.')
