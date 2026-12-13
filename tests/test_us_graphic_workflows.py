"""Product and tour integration for the compact U.S. graphic information views."""
from copy import deepcopy
import shutil
from unittest import TestCase, skipUnless

from streamlit.testing.v1 import AppTest

from medilens_playground import build_playground_html
from test_medilens_playground import Document, execute


SOURCE = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=583dac53-65e7-4710-912a-ecd89d07ad03'
USES = ('Product-wide use restricted to a particular adult patient group. ' * 80).strip()
ADVERSE = ('In the specified treatment group, nausea and diarrhea were reported. ' * 80).strip()
WARNING = 'Important boxed warning: preserve the original conditions and patient group.'


def item(name, kind='active', amount=None):
    return {'name': {'ko': name, 'en': name}, 'kind': kind,
            'amount': {'ko': amount, 'en': amount} if amount else None,
            'amountStatus': 'confirmed' if amount else 'not-published',
            'sourceUrl': SOURCE}


def product():
    warning = {'kind': 'precaution', 'text': {'ko': WARNING, 'en': WARNING},
               'sourceText': WARNING, 'sourceUrl': SOURCE, 'sectionCode': '34066-1',
               'sectionTitle': 'BOXED WARNING', 'boxedWarning': True}
    return {'id': 'graphic-workflow-product', 'market': 'US',
            'name': {'ko': 'Graphic workflow case', 'en': 'Graphic workflow case'},
            'form': {'ko': 'TABLET', 'en': 'TABLET'},
            'strength': {'ko': '500 mg / 1 unit', 'en': '500 mg / 1 unit'},
            'sourceUrl': SOURCE, 'labelStatus': 'verified',
            'indication': {'ko': USES, 'en': USES}, 'indicationSourceUrl': SOURCE,
            'ingredients': [item('METFORMIN HYDROCHLORIDE', amount='500 mg / 1 unit'),
                            item('MAGNESIUM STEARATE', 'excipient')],
            'summaries': [warning, {'kind': 'adverse', 'text': {'ko': ADVERSE, 'en': ADVERSE},
                                   'sourceText': ADVERSE, 'sourceUrl': SOURCE,
                                   'sectionCode': '34084-4', 'sectionTitle': 'ADVERSE REACTIONS'}],
            'boxedWarnings': [warning]}


def product_app(value, lang='en'):
    return AppTest.from_string(
        'import streamlit as st\n'
        'from medilens_storage import empty_wallet\n'
        'from medilens_mobile_ui import _product\n'
        'st.session_state["ml_wallet"] = empty_wallet()\n'
        f'_product({value!r}, {lang!r})', default_timeout=15).run()


def tour_app(value):
    return AppTest.from_string(
        'from pharmacy_ui import _tour\n'
        f'_tour({value!r}, "en")', default_timeout=15).run()


class USGraphicWorkflowTests(TestCase):
    def test_product_has_three_clear_views_and_boxed_warning_remains_outside_them(self):
        value = product()
        before = deepcopy(value)
        app = product_app(value)
        self.assertFalse(app.exception)
        tabs = list(app.get('tab'))
        information_tabs = [tab for tab in tabs if tab.label in ('Ingredients', 'Precautions', 'More')]
        self.assertEqual([tab.label for tab in information_tabs], ['Ingredients', 'Precautions', 'More'])
        self.assertEqual([tab.label for tab in tabs][:3], ['Ingredients', 'Precautions', 'More'])
        self.assertFalse(any(tab.label in ('Ingredients & roles', 'Side effects & precautions') for tab in tabs))
        self.assertTrue(any('boxed warning' in warning.value for warning in app.warning))
        self.assertTrue(all(not list(tab.get('warning')) for tab in information_tabs))
        boxed = next(expander for expander in app.expander if expander.label == 'Read the boxed warning')
        self.assertIn(WARNING, [element.value for element in boxed.markdown])
        original = next(expander for expander in app.expander if expander.label == 'Label notes · precautions & sources')
        self.assertIn(ADVERSE, [element.value for element in original.markdown])
        self.assertEqual(value, before)

    def test_both_countries_and_languages_use_the_same_three_simple_destinations(self):
        for market in ('KR', 'US'):
            for lang, labels in [('en', ['Ingredients', 'Precautions', 'More']),
                                 ('ko', ['성분이 하는 일', '주의할 점', '비교·질문'])]:
                with self.subTest(market=market, lang=lang):
                    value = product()
                    value['market'] = market
                    if market == 'KR':
                        value.update(id='202106092', sourceUrl='https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092')
                        value['boxedWarnings'] = []
                        value['summaries'] = []
                    app = product_app(value, lang)
                    self.assertFalse(app.exception)
                    self.assertEqual([tab.label for tab in app.get('tab')][:3], labels)

    def test_default_tools_have_three_actions_without_duplicate_tour_or_many_discovery_buttons(self):
        value = product()
        value['ingredients'] += [item(f'EXCIPIENT {n}', 'excipient') for n in range(12)]
        app = product_app(value)
        self.assertFalse(app.exception)
        tools = next(tab for tab in app.get('tab') if tab.label == 'More')
        launchers = [button for button in tools.button if button.key.startswith('ml_pharmacy_open_')]
        self.assertEqual([button.label for button in launchers], ['Compare', 'Food notes', 'Questions'])
        self.assertFalse(any('ml_pharmacy_open_tour_' in button.key or 'ml_pharmacy_tour_step_' in button.key
                             or 'ml_discover_' in button.key or button.key.endswith('_add_current')
                             for button in app.button))
        passport = next(expander for expander in tools.expander if expander.label == 'Ingredient passport')
        self.assertFalse(passport.proto.expanded)
        self.assertFalse(any(item.value == 'Medicine guide' for item in app.subheader))
        # Detailed original bodies remain in the evidence expander, not in a
        # second default activity that repeats the main ingredient/caution view.
        evidence = next(expander for expander in app.expander if expander.label == 'Label notes · precautions & sources')
        self.assertFalse(evidence.proto.expanded)
        self.assertIn(ADVERSE, [node.value for node in evidence.markdown])

    def test_missing_korean_precaution_evidence_does_not_become_a_safety_claim(self):
        from medilens_label_graphics import build_label_graphics_html
        from test_medilens_label_graphics import Document as LabelDocument, execute as execute_label
        value = product()
        value.update(market='KR', id='202106092', summaries=[], boxedWarnings=[])
        html = build_label_graphics_html(value, 'ko')
        data = LabelDocument(html).data
        self.assertFalse(data['available'])
        self.assertEqual(data['cards'][0]['id'], 'unverified')
        visible = execute_label(html)[0]['detailVisible']
        self.assertIn('주의할 점이 없다는 뜻은 아니며', visible)
        self.assertNotIn('안전합니다', visible)
        self.assertNotIn('부작용이 없습니다', visible)

    def test_two_unreviewed_actives_with_same_source_have_independent_links_and_collapsed_product_uses(self):
        value = product()
        value['ingredients'] = [item('UNKNOWN ACTIVE ONE'), item('UNKNOWN ACTIVE TWO')]
        app = tour_app(value)
        self.assertFalse(app.exception)
        roles = [element.value for element in app.markdown if 'Role needs review' in element.value]
        self.assertEqual(len(roles), 2)
        source_links = [element.proto.url for element in app.get('link_button')]
        self.assertGreaterEqual(source_links.count(SOURCE), 2)
        uses = next(expander for expander in app.expander if expander.label == 'Uses stated in this product label')
        self.assertFalse(uses.proto.expanded)
        self.assertIn(USES, [element.value for element in uses.markdown])
        # A rerun and switching the activity step must not create duplicate keys
        # or lose the original source when multiple roles share one URL.
        next(button for button in app.button if button.label == '2 · Precautions').click().run()
        self.assertFalse(app.exception)
        next(button for button in app.button if button.label == '1 · Ingredients').click().run()
        self.assertFalse(app.exception)


@skipUnless(shutil.which('node'), 'Node executes the production ingredient selection script')
class IngredientBriefSelectionWorkflows(TestCase):
    def test_clicking_active_excipient_and_unknown_keeps_roles_and_amounts_separate(self):
        value = product()
        value['ingredients'].append(item('UNKNOWN ACTIVE'))
        html = build_playground_html(value, 'en')
        payload = Document(html).data
        self.assertEqual([entry['brief']['scope'] for entry in payload['ingredients']],
                         ['general-ingredient', 'listed-excipient', 'unverified'])
        self.assertNotIn(USES, html)
        snapshots = execute(html, [{'select': 1}, {'select': 2}, {'select': 0}])
        self.assertIn('type 2 diabetes', snapshots[0]['detail'])
        self.assertIn('500 mg / 1 unit', snapshots[0]['detail'])
        self.assertIn('specific function', snapshots[1]['detail'])
        self.assertNotIn('type 2 diabetes', snapshots[1]['detail'])
        self.assertNotIn('500 mg', snapshots[1]['detail'])
        self.assertIn('has not been verified', snapshots[2]['detail'])
        self.assertNotIn('type 2 diabetes', snapshots[2]['detail'])
        self.assertIn('type 2 diabetes', snapshots[3]['detail'])
        self.assertTrue(any(link['href'].startswith('https://medlineplus.gov/') for link in snapshots[0]['links']))
        self.assertFalse(any(link['href'].startswith('https://medlineplus.gov/') for link in snapshots[1]['links']))

    def test_unreviewed_combination_ingredients_never_inherit_product_uses(self):
        value = product()
        value['ingredients'] = [item('UNKNOWN ACTIVE ONE'), item('UNKNOWN ACTIVE TWO')]
        html = build_playground_html(value, 'en')
        snapshots = execute(html, [{'select': 1}])
        for snapshot in snapshots:
            self.assertIn('Role needs review', snapshot['detail'])
            self.assertNotIn('Product-wide use', snapshot['detail'])
            self.assertNotIn('type 2 diabetes', snapshot['detail'])
