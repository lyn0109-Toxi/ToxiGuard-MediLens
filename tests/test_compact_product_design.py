"""Compact presentation retains product identity and clinically relevant states."""
from copy import deepcopy
from html.parser import HTMLParser
import shutil
from unittest import TestCase, skipUnless

from streamlit.testing.v1 import AppTest

from medilens_graphics import amount_glance_html
from medilens_playground import build_playground_html
from test_medilens_playground import execute
from test_us_graphic_workflows import SOURCE, WARNING, item, product


class AmountBadges(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.text = []
        self.states = []
        self.accessible_labels = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        if 'data-state' in attrs:
            self.states.append(attrs['data-state'])
        if 'aria-label' in attrs:
            self.accessible_labels.append(attrs['aria-label'])

    def handle_data(self, data):
        self.text.append(data)


def compact_app(value, saved=False):
    return AppTest.from_string(
        'import streamlit as st\n'
        'from medilens_storage import empty_wallet\n'
        'from medilens_mobile_ui import _product\n'
        'st.session_state["ml_wallet"] = empty_wallet()\n'
        f'st.session_state["ml_mobile_saved"] = {saved!r}\n'
        f'_product({value!r}, "en")', default_timeout=15).run()


class CompactProductDesignTests(TestCase):
    def test_collapsed_metadata_retains_exact_identity_scope_and_official_source(self):
        value = product()
        value.update(maker='Example label holder', ndc='12345-678', labelProductCount=3,
                     labelScope={'en': 'Original scope: this label includes multiple products and patient groups.'})
        before = deepcopy(value)
        app = compact_app(value)
        self.assertFalse(app.exception)
        metadata = next(expander for expander in app.expander if expander.label == 'Product & source details')
        self.assertFalse(metadata.proto.expanded)
        self.assertIn('Example label holder · 12345-678', [caption.value for caption in metadata.caption])
        self.assertIn(value['labelScope']['en'], [caption.value for caption in metadata.caption])
        self.assertIn(SOURCE, [link.proto.url for link in metadata.get('link_button')])
        visible_identity = 'Label-wide evidence · NDC 12345-678'
        self.assertIn(visible_identity, [caption.value for caption in app.caption])
        self.assertNotIn(visible_identity, [caption.value for caption in metadata.caption])
        self.assertTrue(any('500 mg / 1 unit' in element.value and 'Graphic workflow case' in element.value
                            for element in app.markdown))
        self.assertEqual(value, before)

    def test_boxed_partial_saved_and_example_states_are_not_hidden_in_metadata(self):
        value = product()
        value.update(labelStatus='partial', example=True)
        app = compact_app(value, saved=True)
        self.assertFalse(app.exception)
        self.assertTrue(any('Only part of the label was retrieved' in warning.value for warning in app.warning))
        self.assertTrue(any('boxed warning' in warning.value for warning in app.warning))
        self.assertTrue(any('saved wallet record' in info.value for info in app.info))
        self.assertTrue(any('Saved mobile sample' in info.value for info in app.info))
        for expander in app.expander:
            self.assertFalse(list(expander.get('warning')), expander.label)
            self.assertFalse(list(expander.get('info')), expander.label)
        boxed = next(expander for expander in app.expander if expander.label == 'Read the boxed warning')
        self.assertIn(WARNING, [element.value for element in boxed.markdown])

    def test_count_badges_have_plain_labels_and_no_percentage_or_proportional_graph(self):
        for lang, labels in (('en', ('Declared', 'Unpublished', 'Unverified')),
                             ('ko', ('수치 확인', '미공개', '조회 필요'))):
            with self.subTest(lang=lang):
                parsed = AmountBadges(amount_glance_html({'confirmed': 1, 'not-published': 97, 'unavailable': 2}, lang))
                self.assertEqual(set(parsed.states), {'confirmed', 'not-published', 'unavailable'})
                self.assertEqual(len(parsed.states), 3)
                self.assertTrue(parsed.accessible_labels)
                for text in (*labels, '1', '97', '2'):
                    self.assertIn(text, parsed.text)
                self.assertTrue(any('≠ 0' in text for text in parsed.text))
                self.assertFalse(any(tag in ('svg', 'canvas', 'progress', 'meter') for tag, _ in parsed.tags))
                self.assertFalse(any('style' in attrs or 'width' in attrs or 'height' in attrs for _, attrs in parsed.tags))
                self.assertNotIn('%', ''.join(parsed.text))


@skipUnless(shutil.which('node'), 'Node executes the actual ingredient detail script')
class CompactIngredientEvidenceTests(TestCase):
    def test_amount_basis_remains_visible_when_educational_prose_is_collapsed(self):
        value = product()
        stated_amount = '25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)'
        value['ingredients'] = [item('METOPROLOL SUCCINATE', amount=stated_amount)]
        value['ingredients'][0]['strengthBasis'] = 'METOPROLOL TARTRATE'
        snapshots = execute(build_playground_html(value, 'en'), [{'disclosure': 0}])
        self.assertIn(stated_amount, snapshots[0]['detailVisible'])
        self.assertIn('METOPROLOL SUCCINATE', snapshots[0]['detailVisible'])
        self.assertIn('Heart rate and blood pressure', snapshots[0]['detailVisible'])
        self.assertNotIn('Metoprolol is a beta blocker', snapshots[0]['detailVisible'])
        self.assertIn('Metoprolol is a beta blocker', snapshots[1]['detailVisible'])
        self.assertIn('Amount basis substance', snapshots[1]['detailVisible'])
        self.assertIn(stated_amount, snapshots[1]['detailVisible'])

    def test_unpublished_state_is_visible_once_without_a_fabricated_zero(self):
        value = product()
        value['ingredients'] = [item('MAGNESIUM STEARATE', 'excipient')]
        visible = execute(build_playground_html(value, 'en'))[0]['detailVisible']
        self.assertEqual(visible.count('Amount not published'), 1)
        self.assertIn('Specific function unverified', visible)
        self.assertNotIn('0 mg', visible)
        self.assertNotIn('Metformin', visible)
