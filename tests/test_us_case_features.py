"""Cross-feature cases using actual captured SPLs; no browser or network access."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import json
from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from composition import parse_spl
from medilens_storage import empty_wallet, valid_wallet
from medilens_us import products_from_record
from medilens_wallet import daily_care, save_product
from pharmacy import (
    QUIZZES, add_learning, amount_text, compare_ingredients, earn_quiz,
    empty_learning, food_guidance, has_explicit_non_oral_form,
    learning_key, match_ingredient_identity, medicine_tour_steps,
    question_card, restore_learning,
)

FIXTURES = Path(__file__).with_name('fixtures')
FIXTURE_NAMES = ('tylenol', 'allegra', 'tacrolimus', 'metoprolol-er', 'excedrin', 'artificial-tears')
FOLLOWUP_NAMES = ('children-tylenol', 'tacrolimus-ointment', 'docetaxel', 'prednisolone-acetate')
CASE_OBSERVATIONS = {}


def fixture_path(name):
    path = FIXTURES / (name + '.xml')
    if path.exists():
        return path
    path = FIXTURES / 'medilens_us' / (name + '.xml')
    return path if path.exists() else FIXTURES / 'medilens_us_followup' / (name + '.xml')


@lru_cache(maxsize=20)
def source_record(name):
    return parse_spl(fixture_path(name).read_bytes(), retrieved_at='2026-12-09T19:00:00+00:00')


@lru_cache(maxsize=20)
def source_products(name):
    return products_from_record(source_record(name))


def saved_state(*products):
    state = empty_wallet()
    for product in products:
        state = save_product(state, product)
    return valid_wallet(json.loads(json.dumps(state, ensure_ascii=False)))


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


class USCaseFeatureTests(TestCase):
    def test_u01_tacrolimus_care_keeps_complete_patient_group_statements_and_sources(self):
        product = source_products('tacrolimus')[0]
        plan = daily_care(saved_state(product), 'en', '2026-12-09')
        for summary in product['summaries']:
            notes = [note for note in plan['notes'] if note['kind'] == summary['kind'] and note['text'] == summary['text']['en']]
            self.assertTrue(notes, summary.get('sectionTitle'))
            self.assertIn(summary.get('sourceUrl') or product['sourceUrl'], notes[0]['sources'])
            self.assertIn(summary['sourceText'], notes[0]['text'])
        largest = max((s for s in product['summaries'] if s['kind'] == 'adverse'), key=lambda s: len(s['text']['en']))
        self.assertGreater(len(largest['text']['en']), 6000)
        self.assertIn('Kidney Transplantation', largest['text']['en'])
        self.assertTrue(product['labelProductCount'] > 1)
        CASE_OBSERVATIONS['U01'] = {'productId': product['id'], 'summariesPreserved': len(product['summaries']),
                                   'largestAdverseChars': len(largest['text']['en']),
                                   'largestAdverseSha256': sha(largest['text']['en']), 'labelScope': product['labelScope']}

    def test_u02_metoprolol_four_strengths_keep_succinate_identity_and_tartrate_amount_basis(self):
        products = source_products('metoprolol-er')
        state = saved_state(*products)
        plan = daily_care(state, 'en', '2026-12-09')
        self.assertEqual(plan['activeCount'], 4)
        self.assertEqual(plan['duplicateCount'], 1)
        records = plan['duplicates'][0]['records']
        self.assertEqual(len(records), 4)
        self.assertEqual({record['ingredient']['quantity']['numerator']['value'] for record in records}, {'25', '50', '100', '200'})
        for record in records:
            item = record['ingredient']
            self.assertEqual(item['name']['en'], 'METOPROLOL SUCCINATE')
            self.assertEqual(item['strengthBasis'], 'METOPROLOL TARTRATE')
            self.assertIn('amount basis: METOPROLOL TARTRATE', item['amount']['en'])
            self.assertIn('METOPROLOL TARTRATE', item['declarations'][0]['equivalent'])
        pair = compare_ingredients(products[0], products[-1])['shared'][0]
        self.assertEqual(pair['left']['quantity']['numerator']['value'], '25')
        self.assertEqual(pair['right']['quantity']['numerator']['value'], '200')
        CASE_OBSERVATIONS['U02'] = {'ids': [p['id'] for p in products], 'amounts': [r['amount'] for r in records],
                                   'name': records[0]['ingredient']['name'], 'basis': records[0]['ingredient']['strengthBasis']}

    def test_u03_tylenol_and_excedrin_keep_combination_ingredients_and_two_original_amounts(self):
        tylenol, excedrin = source_products('tylenol')[0], source_products('excedrin')[0]
        comparison = compare_ingredients(tylenol, excedrin)
        self.assertEqual(comparison['activeCount'], 1)
        pair = next(pair for pair in comparison['shared'] if pair['left']['kind'] == 'active')
        self.assertEqual(pair['left']['name']['en'], 'ACETAMINOPHEN')
        self.assertEqual(pair['left']['quantity']['numerator']['value'], '325')
        self.assertEqual(pair['right']['quantity']['numerator']['value'], '250')
        plan = daily_care(saved_state(tylenol, excedrin), 'en', '2026-12-09')
        self.assertEqual(plan['duplicateCount'], 1)
        original_amounts = [record['amount']['en'] for record in plan['duplicates'][0]['records']]
        self.assertEqual(set(original_amounts), {'325 mg / 1 unit', '250 mg / 1 unit'})
        self.assertEqual(len([i for i in tylenol['ingredients'] if i['kind'] == 'active']), 3)
        self.assertEqual(len([i for i in excedrin['ingredients'] if i['kind'] == 'active']), 3)
        CASE_OBSERVATIONS['U03'] = {'ids': [tylenol['id'], excedrin['id']], 'sharedActives': comparison['activeCount'],
                                   'sourceAmounts': original_amounts, 'amountsAdded': False}

    def test_u04_only_nonoral_suppresses_menus_mixed_wallet_does_not_hide_review_need(self):
        tears, allegra = source_products('artificial-tears')[0], source_products('allegra')[0]
        self.assertTrue(has_explicit_non_oral_form(tears))
        only = daily_care(saved_state(tears), 'en', '2026-12-09')
        self.assertTrue(only['onlyNonOral'])
        self.assertEqual(only['menus'], [])
        self.assertIn('non-oral', only['menuReason'])
        state = saved_state(tears, allegra)
        mixed = daily_care(state, 'en', '2026-12-09')
        self.assertFalse(mixed['onlyNonOral'])
        self.assertTrue(mixed['menus'])
        for need in ('kidney', 'pregnancy', 'blood-sugar', 'prescribed-diet'):
            state['profile']['careNeeds'] = [need]
            plan = daily_care(state, 'en', '2026-12-09')
            self.assertEqual(plan['menuStatus'], 'needs-review')
            self.assertEqual(plan['menus'], [])
        CASE_OBSERVATIONS['U04'] = {'ophthalmicForm': tears['form'], 'onlyNonoralStatus': only['menuStatus'],
                                   'mixedStatus': mixed['menuStatus'], 'mixedGeneralIdeas': [m['id'] for m in mixed['menus']],
                                   'allFourClinicalDietSettingsPauseMenus': True}

    def test_u05_food_cards_are_bound_to_actual_label_phrases_and_keep_complete_statements(self):
        allegra, tacrolimus = source_products('allegra')[0], source_products('tacrolimus')[0]
        for category in ('milk', 'coffee', 'grapefruit', 'alcohol', 'meal'):
            self.assertEqual(food_guidance(allegra, category, 'en')['status'], 'unverified')
        # The actual Allegra label says fruit juices; it does not explicitly name grapefruit.
        self.assertTrue(any('fruit juices' in summary['text']['en'].lower() for summary in allegra['summaries']))
        grapefruit = food_guidance(tacrolimus, 'grapefruit', 'en')
        self.assertEqual(grapefruit['status'], 'label')
        for statement in grapefruit['statements']:
            original = next(s for s in tacrolimus['summaries'] if s['kind'] == 'food' and s['text']['en'].strip() == statement['text'])
            self.assertEqual(statement['sourceUrl'], original['sourceUrl'])
        self.assertGreater(max(len(s['text']) for s in grapefruit['statements']), 4000)
        CASE_OBSERVATIONS['U05'] = {'allegraExplicitCategories': 'unverified', 'noIngredientClassInference': True,
                                   'tacrolimusGrapefruitStatements': len(grapefruit['statements']),
                                   'fullStatementLengths': [len(s['text']) for s in grapefruit['statements']]}

    def test_u06_polyvinyl_alcohol_in_eye_drops_does_not_generate_drinking_guidance(self):
        tears = source_products('artificial-tears')[0]
        self.assertTrue(any('ALCOHOL' in item['name']['en'] for item in tears['ingredients']))
        self.assertEqual(food_guidance(tears, 'alcohol', 'en'), {'status': 'unverified', 'statements': []})
        self.assertFalse(any(summary['kind'] == 'food' for summary in tears['summaries']))
        CASE_OBSERVATIONS['U06'] = {'productId': tears['id'], 'foodAlcoholStatus': 'unverified', 'activeNames': [i['name'] for i in tears['ingredients'] if i['kind'] == 'active']}

    def test_u07_salt_basis_names_hydrates_and_unreviewed_parentheses_do_not_become_synonyms(self):
        metoprolol = next(i for i in source_products('metoprolol-er')[0]['ingredients'] if i['kind'] == 'active')
        basis_name = {**deepcopy(metoprolol), 'name': {'ko': metoprolol['strengthBasis'], 'en': metoprolol['strengthBasis']}}
        self.assertIsNone(match_ingredient_identity(metoprolol, basis_name))
        tacrolimus = next(i for i in source_products('tacrolimus')[0]['ingredients'] if i['kind'] == 'active')
        hydrate = {**deepcopy(tacrolimus), 'name': {'ko': '타크로리무스수화물', 'en': 'TACROLIMUS HYDRATE'}}
        self.assertIsNone(match_ingredient_identity(tacrolimus, hydrate))
        acetaminophen = next(i for i in source_products('tylenol')[0]['ingredients'] if i['name']['en'] == 'ACETAMINOPHEN')
        for name in ('PARACETAMOL', 'ACETAMINOPHEN (HYDRATE)', '아세트아미노펜(다른입도)'):
            other = {**deepcopy(acetaminophen), 'name': {'ko': name, 'en': name}}
            self.assertIsNone(match_ingredient_identity(acetaminophen, other))
        known = {**deepcopy(acetaminophen), 'name': {'ko': '아세트아미노펜(미분화)', 'en': '아세트아미노펜(미분화)'}}
        self.assertEqual(match_ingredient_identity(acetaminophen, known)['kind'], 'reviewed')
        CASE_OBSERVATIONS['U07'] = {'inputKind': 'Actual ingredient identities plus explicitly synthetic name-boundary controls',
                                   'basisNotAnIngredientAlias': True, 'hydrateAndOtherQualifiersPreserved': True,
                                   'onlyClosedAcetaminophenRelationshipConnects': True}

    def test_u08_all_fixture_ingredients_enter_passport_with_names_roles_and_no_product_quantities(self):
        products = [product for name in FIXTURE_NAMES for product in source_products(name)]
        progress = empty_learning()
        expected = set()
        rows = 0
        for product in products:
            for item in product['ingredients']:
                progress = add_learning(progress, item)
                expected.add(learning_key(item))
                rows += 1
        self.assertLess(len(expected), 300)
        restored = restore_learning(json.dumps(progress, ensure_ascii=False))
        self.assertEqual({learning_key(item) for item in restored['entries']}, expected)
        self.assertTrue(all(set(item) == {'kind', 'name', 'amount'} and item['amount'] is None for item in restored['entries']))
        CASE_OBSERVATIONS['U08'] = {'products': len(products), 'sourceIngredientRows': rows, 'distinctPassportEntries': len(expected),
                                   'allNamesAndRolesPresent': True, 'productQuantitiesExcluded': True}

    def test_u09_known_quizzes_and_complete_wallet_passport_backup_roundtrip(self):
        products = [product for name in FIXTURE_NAMES for product in source_products(name)]
        state = saved_state(*products)
        progress = empty_learning()
        for item in products[0]['ingredients']:
            progress = add_learning(progress, item)
        for quiz in QUIZZES:
            wrong = next(choice[0] for choice in quiz['choices'] if choice[0] != quiz['correctId'])
            self.assertEqual(earn_quiz(progress, quiz['id'], wrong), progress)
            progress = earn_quiz(progress, quiz['id'], quiz['correctId'])
            self.assertEqual(earn_quiz(progress, quiz['id'], quiz['correctId']), progress)
        data = json.loads(json.dumps({'wallet': state, 'learning': progress}, ensure_ascii=False))
        self.assertEqual(valid_wallet(data['wallet']), state)
        self.assertEqual(restore_learning(json.dumps(data['learning'])), progress)
        self.assertEqual(len(progress['earnedQuizIds']), 3)
        self.assertEqual(earn_quiz(progress, 'unknown-quiz', 'correct'), progress)
        CASE_OBSERVATIONS['U09'] = {'walletProducts': len(state['entries']), 'walletUtf8Bytes': len(json.dumps(state, ensure_ascii=False).encode()),
                                   'stickers': progress['earnedQuizIds'], 'fullEvidenceRoundtrip': True}

    def test_u10_unpublished_excipient_quantities_stay_missing_while_two_eye_drop_actives_remain_confirmed(self):
        counts = {'notPublished': 0, 'confirmedActives': 0}
        for name in FIXTURE_NAMES:
            for product in source_products(name):
                for item in product['ingredients']:
                    if item['kind'] == 'excipient' and item['amountStatus'] == 'not-published':
                        counts['notPublished'] += 1
                        self.assertIsNone(item['amount'])
                        self.assertEqual(amount_text(item, 'en'), 'Amount not published')
        tears = source_products('artificial-tears')[0]
        for item in (item for item in tears['ingredients'] if item['kind'] == 'active'):
            self.assertEqual(item['amountStatus'], 'confirmed')
            self.assertIn('/ 100 mL', amount_text(item, 'en'))
            counts['confirmedActives'] += 1
        self.assertEqual(counts['confirmedActives'], 2)
        self.assertGreater(counts['notPublished'], 20)
        CASE_OBSERVATIONS['U10'] = counts

    def test_u11_tour_covers_every_source_caution_and_uses_label_heading_without_approval_claim(self):
        product = source_products('metoprolol-er')[0]
        tears = source_products('artificial-tears')[0]
        missing_uses = deepcopy(product)
        for key in ('indication', 'indicationSourceUrl', 'indicationExcerpt'):
            missing_uses.pop(key, None)
        for lang in ('en', 'ko'):
            steps = medicine_tour_steps(product, lang)
            # Explicit missing-data control: no replacement uses may be invented.
            self.assertTrue(medicine_tour_steps(missing_uses, lang)[0]['needsVerification'])
            uses = medicine_tour_steps(tears, lang)[0]
            self.assertTrue(uses['body'][0].startswith('Uses stated in this product label' if lang == 'en' else '레이블에 기재된 용도'))
            self.assertIn(tears['indication'][lang], uses['body'][0])
            for summary in (s for s in product['summaries'] if s['kind'] in ('adverse', 'precaution')):
                self.assertIn(summary['text'][lang].strip(), steps[1]['body'])
                self.assertIn(summary['sourceUrl'], steps[1]['sources'])
        CASE_OBSERVATIONS['U11'] = {'productId': product['id'], 'cautionStatements': len(steps[1]['body']),
                                   'fullUsesChars': len(tears['indication']['en']), 'approvalClaimAdded': False,
                                   'missingUseControl': 'Actual product with only optional indication fields deliberately removed',
                                   'missingProductSpecificUseNotInvented': True}

    def test_u12_archiving_one_strength_changes_care_without_discarding_other_ndcs(self):
        products = source_products('metoprolol-er')
        state = saved_state(*products)
        archived = state['entries'][0]
        archived['active'] = False
        saved_at = archived['savedAt']
        plan = daily_care(state, 'en', '2026-12-09')
        self.assertEqual(plan['activeCount'], 3)
        self.assertEqual(len(plan['duplicates'][0]['records']), 3)
        self.assertNotIn(archived['key'], {r['entry']['key'] for r in plan['duplicates'][0]['records']})
        refreshed = save_product(state, products[0])
        self.assertEqual(len(refreshed['entries']), 4)
        self.assertEqual(refreshed['entries'][0]['savedAt'], saved_at)
        self.assertTrue(refreshed['entries'][0]['active'])
        CASE_OBSERVATIONS['U12'] = {'archivedNdc': products[0]['ndc'], 'activeAfterArchive': 3, 'reactivationIsExplicitSave': True,
                                   'originalSaveDateRetained': True}

    def test_u15_child_liquid_keeps_160mg_per5ml_without_borrowing_adult_food_advice(self):
        child, adult = source_products('children-tylenol')[0], source_products('tylenol')[0]
        child_active = next(i for i in child['ingredients'] if i['kind'] == 'active')
        self.assertEqual(child['ndc'], '50580-139')
        self.assertEqual(child_active['amount']['en'], '160 mg / 5 mL')
        self.assertFalse(has_explicit_non_oral_form(child))
        self.assertEqual(food_guidance(child, 'alcohol', 'en')['status'], 'unverified')
        self.assertEqual(food_guidance(adult, 'alcohol', 'en')['status'], 'label')
        pair = next(pair for pair in compare_ingredients(adult, child)['shared'] if pair['left']['kind'] == 'active')
        self.assertEqual(pair['right']['quantity']['denominator'], {'value': '5', 'unit': 'mL'})
        self.assertEqual(pair['left']['quantity']['numerator']['value'], '325')
        plan = daily_care(saved_state(adult, child), 'en', '2026-12-09')
        self.assertEqual(plan['duplicateCount'], 1)
        self.assertEqual({r['amount']['en'] for r in plan['duplicates'][0]['records']}, {'325 mg / 1 unit', '160 mg / 5 mL'})
        CASE_OBSERVATIONS['U15'] = {'childId': child['id'], 'adultId': adult['id'], 'childAmount': child_active['amount'],
                                   'adultAlcoholGuidanceNotTransferredToChild': True, 'liquidVolumeNotMisreadAsNonoral': True}

    def test_u16_same_tacrolimus_name_keeps_capsule_and_topical_bases_and_food_notes_separate(self):
        oral, topical = source_products('tacrolimus')[0], source_products('tacrolimus-ointment')[0]
        pair = next(pair for pair in compare_ingredients(oral, topical)['shared'] if pair['left']['kind'] == 'active')
        self.assertEqual(pair['match']['kind'], 'exact')
        self.assertEqual(pair['left']['quantity']['denominator'], {'value': '1', 'unit': '1'})
        self.assertEqual(pair['right']['quantity']['denominator'], {'value': '1', 'unit': 'g'})
        self.assertIn('TACROLIMUS ANHYDROUS', pair['right']['amount']['en'])
        self.assertEqual(food_guidance(topical, 'grapefruit', 'en')['status'], 'unverified')
        self.assertEqual(food_guidance(oral, 'grapefruit', 'en')['status'], 'label')
        plan = daily_care(saved_state(oral, topical), 'en', '2026-12-09')
        self.assertEqual(plan['duplicateCount'], 1)
        self.assertEqual({r['form']['en'] for r in plan['duplicates'][0]['records']}, {oral['form']['en'], topical['form']['en']})
        CASE_OBSERVATIONS['U16'] = {'oralId': oral['id'], 'topicalId': topical['id'],
                                   'separateAmounts': [pair['left']['amount'], pair['right']['amount']],
                                   'topicalDoesNotBorrowOralGrapefruitWarning': True, 'routeExposureOrCombinationSafetyAssessed': False}

    def test_u17_three_docetaxel_vials_keep_confirmed_excipient_quantities_and_nonoral_scope(self):
        products = source_products('docetaxel')
        self.assertEqual(len(products), 3)
        state = saved_state(*products)
        for product in (entry['product'] for entry in state['entries']):
            alcohol = next(i for i in product['ingredients'] if i['name']['en'] == 'ALCOHOL')
            self.assertEqual(alcohol['amountStatus'], 'confirmed')
            self.assertEqual(alcohol['quantity']['numerator'], {'value': '395', 'unit': 'mg'})
            self.assertEqual(alcohol['quantity']['denominator'], {'value': '1', 'unit': 'mL'})
            self.assertEqual(alcohol['declarations'][0]['amount'], '395')
            self.assertIn('DOCETAXEL ANHYDROUS', next(i for i in product['ingredients'] if i['kind'] == 'active')['amount']['en'])
            self.assertTrue(has_explicit_non_oral_form(product))
        plan = daily_care(state, 'en', '2026-12-09')
        self.assertTrue(plan['onlyNonOral'])
        self.assertEqual(plan['menus'], [])
        CASE_OBSERVATIONS['U17'] = {'ids': [p['id'] for p in products], 'sourceAlcoholAmount': '395 mg / 1 mL',
                                   'ingredientAmountBasis': 'DOCETAXEL ANHYDROUS', 'excipientDeclarationsPreserved': True,
                                   'unitConversionOrFoodInstructionsInvented': False, 'generalMealIdeas': 0}

    def test_u18_prednisolone_eye_drop_and_child_liquid_have_different_route_treatment_despite_ml_units(self):
        eye, child = source_products('prednisolone-acetate')[0], source_products('children-tylenol')[0]
        self.assertIn('OPHTHALMIC', eye['routes'])
        self.assertTrue(has_explicit_non_oral_form(eye))
        self.assertFalse(has_explicit_non_oral_form(child))
        only = daily_care(saved_state(eye), 'en', '2026-12-09')
        self.assertEqual(only['menus'], [])
        mixed_state = saved_state(eye, child)
        mixed = daily_care(mixed_state, 'en', '2026-12-09')
        self.assertFalse(mixed['onlyNonOral'])
        self.assertTrue(mixed['menus'])
        mixed_state['profile']['careNeeds'] = ['pregnancy']
        self.assertEqual(daily_care(mixed_state, 'en', '2026-12-09')['menuStatus'], 'needs-review')
        CASE_OBSERVATIONS['U18'] = {'eyeId': eye['id'], 'eyeForm': eye['form'], 'childForm': child['form'],
                                   'bothMlBasesDoNotImplySameRoute': True, 'clinicalDietReviewHasPriority': True}

    def test_u19_source_heavy_combined_wallet_refuses_overflow_without_shortening_evidence(self):
        products = [p for name in (*FIXTURE_NAMES, *FOLLOWUP_NAMES) for p in source_products(name)]
        state = empty_wallet()
        refusal = None
        for product in products:
            before = deepcopy(state)
            try:
                state = save_product(state, product)
            except ValueError as error:
                refusal = {'productId': product['id'], 'error': str(error), 'retainedProducts': len(state['entries'])}
                self.assertEqual(state, before)
                break
        self.assertIsNotNone(refusal)
        self.assertIn('full', refusal['error'])
        self.assertEqual(valid_wallet(json.loads(json.dumps(state))), state)
        CASE_OBSERVATIONS['U19'] = {'attemptedSourceProducts': len(products), 'sizeRefusal': refusal,
                                   'existingEvidenceUnchanged': True, 'sourceTextTruncatedToFit': False,
                                   'interpretation': 'Intentional 1.5 MB storage limit, not a silent deletion or clinical calculation failure.'}


class USCaseUIBoundaries(TestCase):
    def test_u13_repeated_context_question_and_base_choices_stay_unique_and_within_three(self):
        product = source_products('allegra')[0]
        app = AppTest.from_string(
            'import streamlit as st\nfrom pharmacy_ui import _ask, _questions, _key\n'
            f'product = {product!r}\n'
            "st.session_state['ml_question_saved_' + _key(product)] = ['together', 'effects', 'excipients']\n"
            "_ask(product, 'Question from the exact food label')\n"
            "_ask(product, 'Question from the exact food label')\n"
            '_questions(product, "en")'
        ).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.multiselect[0].value), 3)
        self.assertEqual(len(set(app.multiselect[0].value)), 3)
        card = question_card(product, ['A', 'B', 'A', 'C', 'D'], 'en')
        self.assertEqual(card['questions'], ['A', 'B', 'C'])
        self.assertEqual(card['id'], product['id'])
        self.assertEqual(card['sourceUrl'], product['sourceUrl'])
        CASE_OBSERVATIONS['U13'] = {'selectedQuestions': 3, 'duplicateContextQuestionAddedTwice': 'one entry', 'cardPreservesExactProductId': True}

    def test_u14_bad_source_inputs_neither_crash_nor_become_clickable_evidence(self):
        product = source_products('allegra')[0]
        invalid = ['https://[bad', 'https://dailymed.nlm.nih.gov:invalid/label', 'javascript:alert(1)',
                   'http://dailymed.nlm.nih.gov/label', 'https://user:pass@dailymed.nlm.nih.gov/label',
                   'https://dailymed.nlm.nih.gov/\nlabel', None]
        app = AppTest.from_string(
            'from pharmacy_ui import _source\n'
            f'urls = {invalid + [product["sourceUrl"]]!r}\n'
            'for index, url in enumerate(urls): _source(url, "en", str(index))'
        ).run()
        self.assertFalse(app.exception)
        self.assertEqual([link.proto.url for link in app.get('link_button')], [product['sourceUrl']])
        for url in invalid:
            bad = deepcopy(product)
            bad['sourceUrl'] = url
            bad['summaries'] = [{'kind': 'food', 'text': {'en': 'Avoid alcohol.', 'ko': ''}, 'sourceUrl': url}]
            self.assertEqual(food_guidance(bad, 'alcohol', 'en')['status'], 'unverified')
        CASE_OBSERVATIONS['U14'] = {'inputKind': 'Synthetic malformed/unsafe source boundary plus actual DailyMed source',
                                   'badSourcesRejected': len(invalid), 'legitimateLinksRetained': 1, 'uiException': False}
