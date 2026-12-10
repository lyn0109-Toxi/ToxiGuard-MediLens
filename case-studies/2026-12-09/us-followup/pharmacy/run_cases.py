"""Run the US cross-feature cases headlessly and retain observations as JSON."""
from datetime import datetime, timezone
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest
from zoneinfo import ZoneInfo
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
TEST_FILE = ROOT / 'tests' / 'test_us_case_features.py'
spec = importlib.util.spec_from_file_location('us_feature_cases', TEST_FILE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
suite = unittest.defaultTestLoader.loadTestsFromModule(module)
log = io.StringIO()
result = unittest.TextTestRunner(stream=log, verbosity=2).run(suite)
output = Path(__file__).parent
(output / 'tests.log').write_text(log.getvalue(), encoding='utf-8')
sources = {}
fixture_products = []
for name in (*module.FIXTURE_NAMES, *module.FOLLOWUP_NAMES):
    path = module.fixture_path(name)
    sources[str(path.relative_to(ROOT))] = hashlib.sha256(path.read_bytes()).hexdigest()
    products = module.source_products(name)
    fixture_products.append({'fixture': str(path.relative_to(ROOT)), 'labelSetId': products[0]['setid'],
                             'productCount': len(products), 'productIds': [product['id'] for product in products],
                             'sourceUrls': list(dict.fromkeys(product['sourceUrl'] for product in products))})
    provenance = Path(str(path) + '.source.json')
    if provenance.exists():
        fixture_products[-1]['captureProvenance'] = json.loads(provenance.read_text())

# Retain the exact regenerated live adapter products used in these checks so the
# matrix remains reproducible without the originating /tmp work directory.
from medilens_storage import valid_wallet
from medilens_wallet import daily_care
from pharmacy import add_learning, compare_ingredients, empty_learning, food_guidance, has_explicit_non_oral_form, medicine_tour_steps, question_card

live_matrix, live_products, representatives = [], [], []
live_names = ('tylenol-tablet', 'children-tylenol', 'metoprolol-er', 'tacrolimus', 'tacrolimus-ointment', 'docetaxel', 'prednisolone-acetate')
inputs = output / 'inputs'
inputs.mkdir(exist_ok=True)
for name in live_names:
    incoming = Path('/tmp/us-followup-data') / (name + '-products.json')
    saved = inputs / (name + '-products.json')
    incoming_provenance = Path('/tmp/us-followup-data') / (name + '.xml.source.json')
    saved_provenance = inputs / (name + '.xml.source.json')
    row = {'caseId': name, 'status': 'pass'}
    try:
        if incoming.exists():
            saved.write_bytes(incoming.read_bytes())
        if incoming_provenance.exists():
            saved_provenance.write_bytes(incoming_provenance.read_bytes())
        products = json.loads(saved.read_text())
        source = json.loads(saved_provenance.read_text())
        state = module.saved_state(*products)
        plan = daily_care(state, 'en', '2026-12-09')
        progress = empty_learning()
        summary_count = 0
        for product in products:
            for summary in product.get('summaries', []):
                assert any(note['kind'] == summary['kind'] and note['text'] == summary['text']['en']
                           and (summary.get('sourceUrl') or product['sourceUrl']) in note['sources'] for note in plan['notes'])
                summary_count += 1
            for item in product['ingredients']:
                progress = add_learning(progress, item)
            for category in ('milk', 'coffee', 'grapefruit', 'alcohol', 'meal'):
                guide = food_guidance(product, category, 'en')
                for statement in guide['statements']:
                    assert any(summary['kind'] == 'food' and summary['text']['en'].strip() == statement['text']
                               and (summary.get('sourceUrl') or product['sourceUrl']) == statement['sourceUrl'] for summary in product['summaries'])
            tour = medicine_tour_steps(product, 'en')
            assert all(summary['text']['en'].strip() in tour[1]['body'] for summary in product['summaries'] if summary['kind'] in ('adverse', 'precaution'))
            card = question_card(product, ['Question A', 'Question A', 'Question B', 'Question C', 'Question D'], 'en')
            assert card['questions'] == ['Question A', 'Question B', 'Question C'] and card['id'] == product['id']
        if all(has_explicit_non_oral_form(product) for product in products):
            assert plan['onlyNonOral'] and plan['menus'] == []
        for need in ('blood-sugar', 'kidney', 'pregnancy', 'prescribed-diet'):
            changed = deepcopy(state)
            changed['profile']['careNeeds'] = [need]
            restricted = daily_care(changed, 'en', '2026-12-09')
            assert restricted['menuStatus'] == 'needs-review' and restricted['menus'] == []
        assert all(item['amount'] is None for item in progress['entries'])
        if len(products) > 1:
            for pair in compare_ingredients(products[0], products[-1])['shared']:
                assert pair['left'] in products[0]['ingredients'] and pair['right'] in products[-1]['ingredients']
        row.update(productCount=len(products), productIds=[product['id'] for product in products],
                   routes=[product.get('routes') for product in products], fullSummaryStatementsPreserved=summary_count,
                   namedIngredientRows=sum(len(product['ingredients']) for product in products),
                   passportNamesAndRoles=len(progress['entries']), menuStatus=plan['menuStatus'], onlyNonOral=plan['onlyNonOral'],
                   duplicateGroups=plan['duplicateCount'], allFourCareNeedSettingsPauseMenus=True,
                   inputFile=str(saved.relative_to(ROOT)), inputSha256=hashlib.sha256(saved.read_bytes()).hexdigest(),
                   sourceProvenance=source)
        live_products.extend(products)
        representatives.append(products[0])
    except (AssertionError, OSError, ValueError, KeyError) as error:
        row.update(status='fail', error=str(error) or 'A semantic assertion failed')
    live_matrix.append(row)
live_aggregate = {}
if live_products:
    try:
        retained = module.empty_wallet()
        capacity = {'status': 'all-fit'}
        for product in live_products:
            before = deepcopy(retained)
            try:
                retained = module.save_product(retained, product)
            except ValueError as error:
                assert 'full' in str(error) and retained == before
                capacity = {'status': 'refused-by-existing-size-limit', 'productId': product['id'],
                            'retainedProducts': len(retained['entries']), 'priorEvidenceUnchanged': True,
                            'textTruncated': False, 'error': str(error)}
                break
        valid_wallet(json.loads(json.dumps(retained)))
        mixed = daily_care(module.saved_state(*representatives), 'en', '2026-12-09')
        combined_passport = empty_learning()
        for product in live_products:
            for ingredient in product['ingredients']:
                combined_passport = add_learning(combined_passport, ingredient)
        assert {module.learning_key(item) for item in combined_passport['entries']} == {
            module.learning_key(item) for product in live_products for item in product['ingredients']}
        live_aggregate = {'status': 'pass', 'totalLiveProducts': len(live_products), 'combinedAllVariantsCapacity': capacity,
                          'passportSourceIngredientRows': sum(len(product['ingredients']) for product in live_products),
                          'distinctPassportNamesAndRoles': len(combined_passport['entries']),
                          'representativeWalletUtf8Bytes': len(json.dumps(module.saved_state(*representatives), ensure_ascii=False).encode('utf-8')),
                          'representativeProducts': len(representatives), 'mixedOnlyNonOral': mixed['onlyNonOral'], 'mixedMenuStatus': mixed['menuStatus']}
    except (AssertionError, ValueError) as error:
        live_aggregate = {'status': 'fail', 'error': str(error)}
for name in ('pharmacy.py', 'pharmacy_ui.py', 'medilens_wallet.py', 'medilens_storage.py', 'medilens_us.py', 'tests/test_us_case_features.py'):
    path = ROOT / name
    sources[name] = hashlib.sha256(path.read_bytes()).hexdigest()
now = datetime.now(timezone.utc)
report = {
    'studyDate': '2026-12-09',
    'observedAt': {'utc': now.isoformat(), 'local': now.astimezone(ZoneInfo('America/Chicago')).isoformat(), 'timezone': 'America/Chicago'},
    'method': 'Original captured SPL XML → current US adapter → wallet JSON roundtrip → care/activities; CLI and Streamlit AppTest only',
    'guiUsed': False, 'nativeMobileModified': False,
    'reportedPriorBaseline': {'streamlitChecks': 339, 'mobileServerChecks': 230, 'status': 'prior reported counts; not rerun or overwritten by this focused runner'},
    'results': {'tests': result.testsRun, 'passed': result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
                'failures': len(result.failures), 'errors': len(result.errors), 'skipped': len(result.skipped)},
    'fixtures': fixture_products,
    'freshLiveFeatureMatrix': live_matrix,
    'freshLiveAggregate': live_aggregate,
    'observations': module.CASE_OBSERVATIONS,
    'findings': [{
        'id': 'PH-US-01', 'type': 'synthetic input boundary defect, not a live SPL failure', 'status': 'fixed',
        'before': "pharmacy_ui._source('https://[bad', 'en') raised ValueError: Invalid IPv6 URL in urlparse, interrupting the activity screen.",
        'cause': 'Source URL parsing happened before validation and its ValueError was not caught.',
        'fix': 'Shared is_safe_source_url guards malformed URLs, executable/insecure schemes, credentials, invalid ports and control characters before the UI parses or renders a link. Food guidance also requires a valid source.',
        'regressionCase': 'U14',
    }],
    'formatRetention': 'Food statements now retain their complete source line breaks; only the deduplication key normalizes whitespace.',
    'sourceSha256': sources,
    'limits': [
        'Fixture execution does not make a new network request or reverify every source as currently in force.',
        'Fixture source provenance remains in tests/fixtures/medilens_us/LIVE_SOURCES.json and existing fixture documentation; the parser timestamp used for deterministic tests is not a fresh retrieval claim.',
        'Metoprolol amount basis is retained as METOPROLOL TARTRATE while ingredient identity stays METOPROLOL SUCCINATE. No salt-mass conversion or equivalence is inferred.',
        'Unknown food categories remain unknown. An Allegra fruit-juice warning is not automatically rewritten as a specific grapefruit statement.',
        'Meal ideas are generic and limited to declared ingredients. They do not establish drug compatibility, individual diet suitability or absence of cross-contact.',
        'Synthetic name/source/missing-data controls are explicitly identified in their case observations.',
    ],
    'failures': [{'test': str(test), 'traceback': traceback} for test, traceback in result.failures + result.errors],
}
destination = output / 'results.json'
destination.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'results': report['results'], 'liveMatrixPassed': sum(row['status'] == 'pass' for row in live_matrix),
                  'liveAggregate': live_aggregate, 'evidence': str(destination)}, ensure_ascii=False, indent=2))
raise SystemExit(0 if result.wasSuccessful() and all(row['status'] == 'pass' for row in live_matrix) and live_aggregate.get('status') == 'pass' else 1)
