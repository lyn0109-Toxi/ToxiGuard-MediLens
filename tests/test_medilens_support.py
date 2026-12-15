"""Sidebar support controls expose only deliberate, safe public destinations."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from medilens_identity import APP_NAME, APP_FULL_NAME
from medilens_support import DEVELOPER_URL, load_support_config, safe_feedback_url


FORM_URL = 'https://docs.google.com/forms/d/e/1FAIpQLSmedilensFeedback123/viewform?usp=header'


def sidebar_app(lang, config):
    return AppTest.from_string(
        'from medilens_support import render_support_sidebar\n'
        f'render_support_sidebar({lang!r}, {config!r})\n',
        default_timeout=15).run()


class FeedbackUrlTests(TestCase):
    def test_only_explicit_google_form_responder_destinations_are_allowed(self):
        for url in (FORM_URL, 'https://forms.gle/aBCdefG12345'):
            with self.subTest(url=url):
                self.assertEqual(safe_feedback_url(url), url)
        for url in (
            'javascript:alert(1)',
            'http://docs.google.com/forms/d/e/1FAIpQLSmedilensFeedback123/viewform',
            'https://docs.google.com/forms/d/1FAIpQLSmedilensFeedback123/edit',
            'https://docs.google.com.evil.test/forms/d/e/1FAIpQLSmedilensFeedback123/viewform',
            'https://forms.gle.evil.test/aBCdefG12345',
            'https://docs.google.com@evil.test/forms/d/e/1FAIpQLSmedilensFeedback123/viewform',
            'https://user@docs.google.com/forms/d/e/1FAIpQLSmedilensFeedback123/viewform',
            'https://docs.google.com:443/forms/d/e/1FAIpQLSmedilensFeedback123/viewform',
            FORM_URL + '#editor',
            'https://forms.gle/aBC\ndefG12345',
            '', None, {'feedbackUrl': FORM_URL},
        ):
            with self.subTest(url=url):
                self.assertEqual(safe_feedback_url(url), '')

    def test_config_read_is_uncached_and_malformed_content_cannot_create_a_link(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / 'support.json'
            self.assertEqual(load_support_config(path), {'feedbackUrl': ''})
            path.write_text(json.dumps({'feedbackUrl': FORM_URL}), encoding='utf-8')
            self.assertEqual(load_support_config(path), {'feedbackUrl': FORM_URL})
            path.write_text(json.dumps({'feedbackUrl': 'https://example.com/form'}), encoding='utf-8')
            self.assertEqual(load_support_config(path), {'feedbackUrl': ''})
            for value in ('not json', '[]', 'null'):
                path.write_text(value, encoding='utf-8')
                self.assertEqual(load_support_config(path), {'feedbackUrl': ''})


class SupportSidebarTests(TestCase):
    def test_native_sidebar_keeps_feedback_in_english_for_both_app_languages(self):
        for lang, developer, feedback, send in (
            ('ko', '개발자', 'Feedback', 'Send feedback'),
            ('en', 'Developer', 'Feedback', 'Send feedback'),
        ):
            with self.subTest(lang=lang):
                app = sidebar_app(lang, {'feedbackUrl': FORM_URL})
                self.assertFalse(app.exception)
                self.assertEqual([block.label for block in app.sidebar.expander], [developer, feedback])
                self.assertTrue(all(not block.proto.expanded for block in app.sidebar.expander))
                links = list(app.sidebar.get('link_button'))
                self.assertEqual({link.proto.url for link in links}, {DEVELOPER_URL, FORM_URL})
                self.assertTrue(any(link.proto.label == send and link.proto.url == FORM_URL for link in links))
                self.assertIn('**Young Lee**', [node.value for node in app.sidebar.markdown])
                self.assertTrue(any('ToxiGuard' in caption.value for caption in app.sidebar.caption))
                captions = [node.value for node in app.sidebar.expander[1].caption]
                self.assertEqual(captions, [
                    f'{APP_NAME} · {APP_FULL_NAME}',
                    'Share your experience with medicine search, ingredient explanations and warning summaries.',
                    'Do not include personal details, medical records or prescription information.',
                ])
                self.assertFalse(list(app.get('text_input')))
                self.assertFalse(list(app.get('text_area')))

    def test_missing_or_invalid_feedback_url_keeps_developer_and_has_no_fake_feedback_action(self):
        for config in ({}, {'feedbackUrl': ''}, {'feedbackUrl': 'javascript:alert(1)'}, None):
            with self.subTest(config=config):
                # None deliberately uses a malformed injected value here; default
                # file reads are exercised separately without relying on a live URL.
                injected = {} if config is None else config
                app = sidebar_app('ko', injected)
                self.assertFalse(app.exception)
                links = list(app.sidebar.get('link_button'))
                self.assertEqual([link.proto.url for link in links], [DEVELOPER_URL])
                self.assertTrue(any('The feedback form is being prepared.' == node.value
                                    for node in app.sidebar.caption))
