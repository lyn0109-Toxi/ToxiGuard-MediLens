from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from composition import SourceError, parse_spl
from medilens_storage import empty_wallet, valid_wallet
from medilens_us import (
    USUnavailable, UnsupportedProductStructure, UnsupportedScopeError, load_products, product_from_record,
    products_from_record, search_products,
)

FIXTURES = Path(__file__).with_name('fixtures')


def record(name):
    path = FIXTURES / (name + '.xml')
    if not path.exists():
        path = FIXTURES / 'medilens_us' / (name + '.xml')
    if not path.exists():
        path = FIXTURES / 'medilens_us_followup' / (name + '.xml')
    return parse_spl(path.read_bytes(), retrieved_at='2026-12-09T12:00:00+00:00')


class USSearchTests(TestCase):
    def test_actual_daily_med_metadata_drives_pagination_and_candidates_remain_labels(self):
        fixture = json.loads((FIXTURES / 'medilens_us' / 'tylenol-search.json').read_text())
        with patch('medilens_us.search_labels', return_value=fixture) as upstream:
            result = search_products('Tylenol', scope='all')
        upstream.assert_called_once_with('Tylenol', page=1, name_type='both')
        self.assertTrue(result['hasMore'])
        self.assertEqual(result['page'], 1)
        self.assertEqual(result['metadata']['current_page'], 1)
        self.assertIn('not a complete', result['metadata']['scopeNote']['en'])
        candidate = result['products'][0]
        self.assertEqual(candidate['market'], 'US')
        self.assertEqual(candidate['id'], candidate['setid'])
        self.assertEqual(candidate['maker'], 'R J GENERAL CORPORATION')
        self.assertEqual(candidate['makerRole'], 'labeler')
        self.assertTrue(candidate['isLabel'])

    def test_active_scope_maps_to_generic_and_dose_wording_is_not_interpreted(self):
        fixture = json.loads((FIXTURES / 'medilens_us' / 'allegra-search.json').read_text())
        with patch('medilens_us.search_labels', return_value=fixture) as upstream:
            result = search_products('Fexofenadine 180mg', scope='active')
        upstream.assert_called_once_with('Fexofenadine 180mg', page=1, name_type='generic')
        self.assertFalse(result['hasMore'])

    def test_excipient_scope_and_invalid_requests_do_not_reach_daily_med(self):
        with patch('medilens_us.search_labels') as upstream:
            with self.assertRaises(UnsupportedScopeError):
                search_products('lactose', scope='excipient')
            for query, page in [('', 1), ('a', 1), ('()', 1), ('Tylenol', True), ('Tylenol', 0)]:
                with self.subTest(query=query, page=page), self.assertRaises(ValueError):
                    search_products(query, page=page)
        upstream.assert_not_called()

    def test_conflicting_page_or_label_identity_fails_closed(self):
        fixture = json.loads((FIXTURES / 'medilens_us' / 'allegra-search.json').read_text())
        fixture['metadata']['current_page'] = 2
        with patch('medilens_us.search_labels', return_value=fixture), self.assertRaises(USUnavailable):
            search_products('Allegra')
        fixture['metadata']['current_page'] = 1
        fixture['data'][0]['setid'] = 'not-a-label-id'
        with patch('medilens_us.search_labels', return_value=fixture), self.assertRaises(USUnavailable):
            search_products('Allegra')
        with patch('medilens_us.search_labels', side_effect=SourceError('offline')), self.assertRaises(USUnavailable):
            search_products('Allegra')


class USProductTests(TestCase):
    def test_exact_set_id_is_verified_before_any_products_are_returned(self):
        original = record('acetaminophen')
        with patch('medilens_us.load_label', return_value=original):
            self.assertEqual(len(load_products(original['setid'])), 1)
            with self.assertRaises(USUnavailable):
                load_products('11111111-1111-1111-1111-111111111111')
        with patch('medilens_us.load_label') as upstream, self.assertRaises(ValueError):
            load_products('../other-label')
        upstream.assert_not_called()

    def test_multi_product_label_is_kept_as_four_separate_ndc_strengths(self):
        original = record('metoprolol-er')
        before = deepcopy(original)
        result = products_from_record(original)
        self.assertEqual(len(result), 4)
        self.assertEqual(len({p['id'] for p in result}), 4)
        self.assertEqual({p['ndc'] for p in result}, {'62207-140', '62207-141', '62207-142', '62207-143'})
        self.assertTrue(all(p['id'] == original['setid'] + ':' + p['ndc'] and len(p['id']) <= 100 for p in result))
        self.assertTrue(all(p['labelProductCount'] == 4 for p in result))
        self.assertTrue(all('multiple products' in p['labelScope']['en'] for p in result))
        self.assertEqual(original, before)
        ingredient = next(i for i in result[0]['ingredients'] if i['kind'] == 'active')
        self.assertEqual(ingredient['name']['en'], 'METOPROLOL SUCCINATE')
        self.assertEqual(ingredient['strengthBasis'], 'METOPROLOL TARTRATE')
        self.assertEqual(ingredient['amount']['en'], '25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)')
        self.assertEqual(ingredient['amount']['ko'], ingredient['amount']['en'])
        self.assertIn('(amount basis: METOPROLOL TARTRATE)', result[0]['strength']['en'])
        self.assertIn('(amount basis: METOPROLOL TARTRATE)', result[0]['strength']['ko'])
        self.assertEqual(ingredient['quantity']['numerator'], {'value': '25', 'unit': 'mg'})
        self.assertEqual(ingredient['quantity']['denominator'], {'value': '1', 'unit': '1'})
        self.assertEqual(ingredient['declarations'][0]['amount'], '25')
        self.assertEqual(ingredient['declarations'][0]['basis'], '1 unit')
        self.assertIn('METOPROLOL TARTRATE', ingredient['declarations'][0]['equivalent'])
        self.assertIn('METOPROLOL TARTRATE', ingredient['note']['en'])
        self.assertEqual(ingredient['sourceUrl'], result[0]['sourceUrl'])
        reordered = {**original, 'products': list(reversed(original['products']))}
        self.assertEqual({p['ndc']: p['id'] for p in products_from_record(reordered)}, {p['ndc']: p['id'] for p in result})

    def test_narrative_inactive_names_are_not_promoted_into_confirmed_ingredients(self):
        result = products_from_record(record('excedrin'))[0]
        self.assertEqual(sum(i['kind'] == 'active' for i in result['ingredients']), 3)
        self.assertTrue(result['inactiveNarrative'])
        self.assertFalse(any(i['name']['en'] == 'SIMETHICONE' for i in result['ingredients']))
        unknown = [i for i in result['ingredients'] if i['kind'] == 'excipient']
        self.assertTrue(all(i['amount'] is None and i['amountStatus'] == 'not-published' for i in unknown))

    def test_published_zero_missing_quantity_and_incomplete_basis_remain_distinct(self):
        original = record('acetaminophen')
        raw = original['products'][0]['ingredients'][0]
        raw['quantity'] = {'numerator': {'value': '0', 'unit': 'mg'}, 'denominator': {'value': '1', 'unit': '1'}}
        ingredient = product_from_record(original, 0)['ingredients'][0]
        self.assertEqual(ingredient['amountStatus'], 'confirmed')
        self.assertEqual(ingredient['declarations'][0]['amount'], '0')
        raw['quantity']['denominator'] = {'value': '', 'unit': ''}
        ingredient = product_from_record(original, 0)['ingredients'][0]
        self.assertEqual(ingredient['amountStatus'], 'unavailable')
        self.assertIsNone(ingredient['amount'])
        self.assertNotIn('declarations', ingredient)
        self.assertIn('numerator: 0 mg', ingredient['note']['en'])
        raw['quantity']['numerator'] = {'value': '', 'unit': ''}
        ingredient = product_from_record(original, 0)['ingredients'][0]
        self.assertEqual(ingredient['amountStatus'], 'not-published')

    def test_drug_facts_recovery_keeps_its_actual_original_statement(self):
        from medilens_strength import recover
        original = record('acetaminophen')
        # Simulate absent structured amounts while retaining the fixture's exact
        # unambiguous Drug Facts panel; do not claim the fixture itself lacked them.
        for item in original['products'][0]['ingredients']:
            if item['active']:
                item['quantity'] = {'numerator': {'value': '', 'unit': ''}, 'denominator': {'value': '', 'unit': ''}}
        recover(original)
        result = products_from_record(original)[0]
        recovered = [i for i in result['ingredients'] if i.get('quantityOrigin')]
        self.assertEqual(len(recovered), 1)
        for item in recovered:
            self.assertEqual(item['quantityOrigin']['code'], '55106-9')
            self.assertIn(item['name']['en'].lower(), item['declarations'][0]['sourceText'].lower())

    def test_unresolved_active_strength_basis_is_not_presented_as_a_measured_salt_amount(self):
        original = record('metoprolol-er')
        original['products'][0]['ingredients'][0]['basis'] = None
        ingredient = product_from_record(original, 0)['ingredients'][0]
        self.assertEqual(ingredient['amountStatus'], 'unavailable')
        self.assertIsNone(ingredient['amount'])
        self.assertNotIn('declarations', ingredient)
        self.assertIn('strength-basis', ingredient['note']['en'])
        self.assertEqual(ingredient['quantity']['numerator']['value'], '25')

    def test_actual_ophthalmic_route_stays_explicit_without_inferred_oral_instructions(self):
        result = products_from_record(record('artificial-tears'))[0]
        self.assertIn('OPHTHALMIC', result['form']['en'])
        self.assertEqual(result['routes'], ['OPHTHALMIC'])
        self.assertFalse(any(s['kind'] == 'food' for s in result['summaries']))
        self.assertTrue(any('external use only' in s['text']['en'].lower() for s in result['summaries']))

    def test_current_tacrolimus_fixture_retains_boxed_warning_and_adverse_conditions(self):
        original = record('tacrolimus')
        result = products_from_record(original)
        self.assertEqual(len(result), 3)
        self.assertEqual({p['ndc'] for p in result}, {'60429-377', '60429-378', '60429-379'})
        product = result[0]
        self.assertTrue(product['boxedWarnings'])
        self.assertEqual(product['summaries'][0]['sectionCode'], '34066-1')
        for summary in product['summaries']:
            self.assertEqual(summary['text']['ko'], summary['text']['en'])
            self.assertIn(summary['sourceText'], summary['text']['en'])
            self.assertTrue(any(section['text'].strip() == summary['sourceText'] for section in original['sections']))

    def test_rx_indication_subsections_keep_full_patient_and_combination_conditions(self):
        cases = [
            ('metoprolol-er', ['1.1 Hypertension', '1.2 Angina Pectoris', '1.3 Heart Failure']),
            ('tacrolimus', ['1.1 Prophylaxis of Organ Rejection in Kidney, Liver, or Heart Transplant']),
            ('docetaxel', ['1.1 Breast Cancer', '1.2 Non-small Cell Lung Cancer', '1.3 Prostate Cancer',
                           '1.4 Gastric Adenocarcinoma', '1.5 Head and Neck Cancer']),
        ]
        for fixture, headings in cases:
            with self.subTest(fixture=fixture):
                original = record(fixture)
                before = deepcopy(original)
                sections = [s for s in original['sections']
                            if s['text'] and (s['code'] == '34067-9' or '34067-9' in s['parent_codes'])]
                self.assertTrue(sections)
                products = products_from_record(original)
                self.assertEqual(original, before)
                for product in products:
                    indication = product['indication']['en']
                    self.assertEqual(product['indication']['ko'], indication)
                    for heading in headings:
                        self.assertIn(heading, indication)
                    for section in sections:
                        self.assertIn(section['text'], indication)
                    self.assertEqual(product['indicationSourceUrl'], product['sourceUrl'])
                if fixture == 'docetaxel':
                    self.assertIn('in combination with prednisone', products[0]['indication']['en'])
                    self.assertIn('who have not received prior chemotherapy', products[0]['indication']['en'])

    def test_live_nonoral_and_liquid_labels_keep_exact_concentration_and_inactive_disclosure(self):
        cases = [
            ('children-tylenol', '50580-139', 'ORAL', '160', 'mg', '5', 'mL'),
            ('tacrolimus-ointment', '21922-011', 'TOPICAL', '1', 'mg', '1', 'g'),
            ('prednisolone-acetate', '11980-180', 'OPHTHALMIC', '10', 'mg', '1', 'mL'),
            ('docetaxel', '0409-4235', 'INTRAVENOUS', '20', 'mg', '1', 'mL'),
        ]
        for fixture, ndc, route, amount, unit, denominator, denominator_unit in cases:
            with self.subTest(fixture=fixture):
                original = record(fixture)
                product = next(p for p in products_from_record(original) if p['ndc'] == ndc)
                self.assertEqual(product['routes'], [route])
                self.assertIn(route, product['form']['en'])
                active = next(i for i in product['ingredients'] if i['kind'] == 'active')
                self.assertEqual(active['quantity'], {'numerator': {'value': amount, 'unit': unit},
                    'denominator': {'value': denominator, 'unit': denominator_unit}})
                self.assertEqual(active['declarations'][0]['basis'], denominator + ' ' + denominator_unit)
                excipients = [i for i in product['ingredients'] if i['kind'] == 'excipient']
                self.assertTrue(excipients)
                if fixture == 'docetaxel':
                    self.assertEqual({i['name']['en']: i['amount']['en'] for i in excipients}, {
                        'POLYSORBATE 80': '520 mg / 1 mL', 'CITRIC ACID MONOHYDRATE': '7 mg / 1 mL',
                        'ALCOHOL': '395 mg / 1 mL'})
                else:
                    self.assertTrue(all(i['amountStatus'] == 'not-published' and i['amount'] is None for i in excipients))
                state = {'version': 1, 'entries': [{'key': 'US:' + product['id'], 'product': product,
                    'active': True, 'savedAt': '2026-12-09T00:00:00+00:00'}], 'profile': empty_wallet()['profile']}
                self.assertEqual(valid_wallet(json.loads(json.dumps(state))), state)

    def test_same_ndc_with_conflicting_strengths_is_not_silently_merged(self):
        original = record('metoprolol-er')
        original['products'][1]['ndc'] = original['products'][0]['ndc']
        with self.assertRaises(USUnavailable):
            products_from_record(original)

    def test_no_ndc_uses_order_independent_fingerprint_and_does_not_invent_a_code(self):
        original = record('metoprolol-er')
        for product in original['products']:
            product['ndc'] = ''
        first = products_from_record(original)
        second = products_from_record({**original, 'products': list(reversed(original['products']))})
        self.assertEqual({p['id'] for p in first}, {p['id'] for p in second})
        self.assertEqual(len({p['id'] for p in first}), 4)
        self.assertTrue(all(p['ndc'] == '' and 'fingerprint' in p['identityBasis'] for p in first))
        for product in original['products']:
            product['ingredients'].reverse()
            for item in product['ingredients']:
                item['original_xml'] = 'Different XML formatting is not product identity'
        self.assertEqual({p['id'] for p in products_from_record(original)}, {p['id'] for p in first})

    def test_unsupported_kit_is_not_fabricated_and_missing_notes_stay_partial(self):
        kit = record('combination')
        with self.assertRaises(UnsupportedProductStructure):
            products_from_record(kit)
        with patch('medilens_us.load_label', return_value=kit), self.assertRaises(UnsupportedProductStructure):
            load_products(kit['setid'])
        for malformed in (None, {}, {'products': None}):
            with self.subTest(malformed=malformed), self.assertRaises(USUnavailable) as error:
                products_from_record(malformed)
            self.assertNotIsInstance(error.exception, UnsupportedProductStructure)
        original = record('acetaminophen')
        original['sections'] = []
        result = product_from_record(original, 0)
        self.assertEqual(result['labelStatus'], 'partial')
        self.assertEqual(result['summaries'], [])
        self.assertEqual(len(result['ingredients']), len(original['products'][0]['ingredients']))

    def test_products_fit_wallet_contract_and_round_trip_each_original_amount_and_ndc(self):
        for name in ('tylenol', 'allegra', 'tacrolimus', 'metoprolol-er', 'excedrin', 'artificial-tears'):
            with self.subTest(fixture=name):
                for product in products_from_record(record(name)):
                    state = empty_wallet()
                    state['entries'] = [{'key': 'US:' + product['id'], 'product': product, 'active': True,
                                         'savedAt': '2026-12-09T19:00:00-06:00'}]
                    self.assertEqual(valid_wallet(json.loads(json.dumps(state))), state)
