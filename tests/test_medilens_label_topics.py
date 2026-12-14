"""Compact source navigation must not become a clinical risk assessment."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from medilens_label_topics import build_label_topics


SOURCE = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=exact-product'


def entry(text, *, kind='adverse', code='34084-4', identifier='source-1', **extra):
    return {'kind': kind, 'sectionCode': code, 'sectionId': identifier,
            'sectionTitle': 'Original heading', 'text': {'en': text, 'ko': text},
            'sourceText': text, 'sourceUrl': SOURCE, 'scope': 'label-wide', **extra}


class LabelTopicTests(TestCase):
    def test_source_words_are_nonexhaustive_navigation_not_rates_or_risk(self):
        raw = 'Adults with condition X: nausea 28%, diarrhea 19%, dizziness 12%; comparator: 5%, 4%, 3%.'
        result = build_label_topics({'summaries': [entry(raw)]}, 'en')
        card = result['cards'][0]
        self.assertEqual(card['id'], 'adverse')
        self.assertEqual(card['topics'], ['diarrhea', 'nausea', 'dizziness'])
        self.assertIn('topics and sources', card['body'])
        self.assertNotIn('%', card['body'])
        self.assertNotIn('common', card['body'].lower())
        self.assertNotIn('safe', card['body'].lower())
        self.assertEqual(card['entries'][0]['text'], raw)
        self.assertEqual(card['entries'][0]['sourceText'], raw)
        self.assertIn('not an exhaustive list', result['scopeNote'])
        self.assertEqual(result['counts']['adverse'], 1)

    def test_plainly_negated_or_reference_only_mentions_are_not_index_words(self):
        texts = [
            'No nausea was reported. Without headache or rash.',
            'See nausea and vomiting in the prescribing information.',
            'Dizziness was not reported.',
            'Patients did not experience diarrhea.',
        ]
        for text in texts:
            with self.subTest(text=text):
                result = build_label_topics({'summaries': [entry(text)]}, 'en')
                self.assertEqual(result['cards'][0]['topics'], [])
                self.assertEqual(result['cards'][0]['entries'][0]['sourceText'], text)
        mixed = 'No nausea was reported. Dizziness and rash were reported in a separate study group.'
        card = build_label_topics({'summaries': [entry(mixed)]}, 'en')['cards'][0]
        self.assertEqual(card['topics'], ['dizziness', 'rash'])

    def test_categories_keep_boxed_interactions_stop_use_and_adverse_separate(self):
        warning = entry('Full boxed warning with regimen conditions.', kind='precaution',
                        code='34066-1', boxedWarning=True)
        items = [warning,
                 entry('rash', identifier='adverse'),
                 entry('Do not use in condition Y.', kind='precaution', code='50570-1'),
                 entry('Ask before combining treatment Z.', kind='precaution', code='34073-7'),
                 entry('Stop use and ask if condition Q occurs.', kind='precaution', code='50566-9'),
                 entry('A warning about specific patient groups.', kind='precaution', code='34071-1'),
                 entry('Original food conditions.', kind='food', code='34068-7')]
        result = build_label_topics({'summaries': items, 'boxedWarnings': [warning]}, 'ko')
        self.assertEqual([card['id'] for card in result['cards']],
                         ['boxed', 'adverse', 'do_not_use', 'interactions', 'stop_use', 'precautions'])
        self.assertEqual(result['sourceCount'], 6)
        self.assertEqual(result['counts'], {'boxed': 1, 'adverse': 1, 'do_not_use': 1,
                                           'interactions': 1, 'stop_use': 1, 'precautions': 1})
        self.assertTrue(result['cards'][0]['entries'][0]['boxedWarning'])
        self.assertEqual(result['cards'][2]['topics'], [])
        self.assertEqual(result['cards'][2]['entries'][0]['sourceText'], items[2]['sourceText'])

    def test_all_original_records_are_retained_without_clipping_or_mutation(self):
        items = [entry(('Complete condition and patient group. ' * 400) + str(n),
                       identifier=f'source-{n}') for n in range(225)]
        product = {'summaries': items, 'sourceUrl': SOURCE}
        before = deepcopy(product)
        result = build_label_topics(product, 'en')
        entries = result['cards'][0]['entries']
        self.assertEqual(len(entries), 225)
        self.assertEqual(result['sourceCount'], 225)
        self.assertEqual([row['sourceText'] for row in entries], [row['sourceText'] for row in items])
        self.assertEqual([row['text'] for row in entries], [row['text']['en'] for row in items])
        self.assertEqual(len({row['id'] for row in entries}), 225)
        self.assertEqual(product, before)
        self.assertLessEqual(len(result['cards'][0]['body']), 220)

    def test_missing_empty_and_hostile_values_do_not_create_evidence_or_executable_urls(self):
        for product in (None, {}, {'summaries': [None, entry(' ')]}, {'summaries': 'not a record list'}):
            with self.subTest(product=product):
                result = build_label_topics(product)
                self.assertFalse(result['available'])
                self.assertEqual(result['sourceCount'], 0)
                self.assertEqual(result['cards'][0]['id'], 'unverified')
                self.assertEqual(result['cards'][0]['entries'], [])
        hostile = entry('</script><img src=x onerror=alert(1)> nausea')
        hostile['sourceUrl'] = 'javascript:alert(1)'
        result = build_label_topics({'summaries': [hostile], 'sourceUrl': 'https://user:pass@example.com/'})
        self.assertEqual(result['cards'][0]['entries'][0]['sourceUrl'], '')
        self.assertEqual(result['cards'][0]['entries'][0]['sourceText'], hostile['sourceText'])
        # This is a data model; its consumer must render source strings as text.
        self.assertNotIn('</script>', result['cards'][0]['body'])

    def test_bodies_are_brief_and_unknown_terms_do_not_become_diagnoses(self):
        words = ('Kidney transplantation and heart disease were inclusion criteria. '
                 'Nausea, diarrhea, vomiting, headache, dizziness, fatigue, rash, itching, '
                 'constipation, insomnia, drowsiness, tremor and muscle pain are discussed.')
        for lang, limit in (('ko', 160), ('en', 220)):
            with self.subTest(lang=lang):
                result = build_label_topics({'summaries': [entry(words)]}, lang)
                card = result['cards'][0]
                self.assertEqual(len(card['topics']), 6)
                self.assertNotIn('kidney', ' '.join(card['topics']).lower())
                self.assertNotIn('heart', ' '.join(card['topics']).lower())
                self.assertLessEqual(len(card['body']), limit)
                self.assertEqual(card['entries'][0]['sourceText'], words)

    def test_numbered_us_unclassified_interaction_children_use_their_source_heading_only(self):
        raw = entry('Complete original interaction conditions.', kind='precaution',
                    code='42229-5', sectionTitle='7.2 CYP2D6 Inhibitors')
        before = deepcopy(raw)
        result = build_label_topics({'market': 'US', 'summaries': [raw]}, 'en')
        self.assertEqual(result['counts']['interactions'], 1)
        self.assertEqual(result['counts']['precautions'], 0)
        self.assertEqual(result['cards'][0]['entries'][0]['sourceText'], raw['sourceText'])
        self.assertEqual(raw, before)
        for market in ('KR', None, ''):
            with self.subTest(market=market):
                other = build_label_topics({'market': market, 'summaries': [raw]}, 'en')
                self.assertEqual(other['counts']['interactions'], 0)
                self.assertEqual(other['counts']['precautions'], 1)
        for title in ('Dose 7.2 mg', '17.2 Interactions', '7 days of treatment',
                      '7.2', '7.2 병용 시 주의', 'See section 7.2 Drug Interactions'):
            with self.subTest(title=title):
                candidate = dict(raw, sectionTitle=title)
                result = build_label_topics({'market': 'US', 'summaries': [candidate]}, 'en')
                self.assertEqual(result['counts']['interactions'], 0)

    def test_numbered_heading_never_overrides_explicit_source_safety_codes_or_roles(self):
        cases = [('precaution', '34066-1', 'boxed'), ('adverse', '42229-5', 'adverse'),
                 ('precaution', '34070-3', 'do_not_use'), ('precaution', '50570-1', 'do_not_use'),
                 ('precaution', '50566-9', 'stop_use'), ('precaution', '34071-1', 'precautions')]
        for kind, code, expected in cases:
            with self.subTest(kind=kind, code=code):
                raw = entry('Original conditions.', kind=kind, code=code,
                            sectionTitle='7.1 Source heading')
                result = build_label_topics({'market': 'US', 'summaries': [raw]}, 'en')
                self.assertEqual(result['cards'][0]['id'], expected)
        # Drug words and section numbers in body text alone do not classify it.
        raw = entry('See 7.2 CYP2D6 inhibitors.', kind='precaution', code='42229-5')
        self.assertEqual(build_label_topics({'market': 'US', 'summaries': [raw]})['counts']['interactions'], 0)

    def test_korean_legacy_summary_provenance_is_distinct_from_an_explicit_original_without_changing_text(self):
        raw = entry('저장된 주의사항 요약입니다.', kind='precaution', code='34071-1')
        del raw['sourceText']
        before = deepcopy(raw)
        result = build_label_topics({'market': 'KR', 'summaries': [raw]}, 'ko')
        saved = result['cards'][0]['entries'][0]
        self.assertFalse(saved['sourceIsOriginal'])
        self.assertEqual(saved['sourceText'], raw['text']['ko'])
        self.assertEqual(saved['text'], raw['text']['ko'])
        self.assertEqual(result['sourceCount'], 1)
        self.assertEqual(raw, before)
        current = dict(raw, sourceText='현재 허가 원문과 전체 조건입니다.')
        fresh = build_label_topics({'market': 'KR', 'summaries': [current]}, 'ko')
        self.assertTrue(fresh['cards'][0]['entries'][0]['sourceIsOriginal'])
        self.assertEqual(fresh['cards'][0]['entries'][0]['sourceText'], current['sourceText'])
        self.assertEqual(fresh['sourceCount'], 1)
        for market in ('US', None):
            other = build_label_topics({'market': market, 'summaries': [raw]}, 'en')
            self.assertTrue(other['cards'][0]['entries'][0]['sourceIsOriginal'])


class ActualLabelTopicTests(TestCase):
    def test_nested_metoprolol_and_tacrolimus_interaction_sections_keep_every_original_record(self):
        from composition import parse_spl
        from medilens_us import products_from_record
        fixtures = Path(__file__).with_name('fixtures')
        for name in ('metoprolol-er.xml', 'medilens_us/tacrolimus.xml'):
            with self.subTest(name=name):
                product = products_from_record(parse_spl((fixtures / name).read_bytes()))[0]
                before = deepcopy(product)
                result = build_label_topics(product, 'en')
                interactions = next(card for card in result['cards'] if card['id'] == 'interactions')
                expected = [row for row in product['summaries']
                            if row.get('kind') == 'precaution' and row.get('sectionCode') == '42229-5'
                            and row.get('sectionTitle', '').startswith(('7.1 ', '7.2 ', '7.3 '))]
                self.assertEqual(len(expected), 3)
                self.assertEqual([row['sourceText'] for row in interactions['entries']],
                                 [row['sourceText'] for row in expected])
                originals = [row for row in product['summaries'] if row.get('kind') in ('adverse', 'precaution')]
                saved = [row for card in result['cards'] for row in card['entries']]
                self.assertEqual(len(saved), len(originals))
                self.assertEqual(result['sourceCount'], len(originals))
                self.assertEqual(product, before)

    def test_actual_tacrolimus_metoprolol_otc_and_ophthalmic_labels_keep_every_safety_record(self):
        from composition import parse_spl
        from medilens_us import products_from_record
        fixtures = Path(__file__).with_name('fixtures')
        names = ('medilens_us/tacrolimus.xml', 'metoprolol-er.xml',
                 'medilens_us/tylenol.xml', 'artificial-tears.xml')
        for name in names:
            with self.subTest(name=name):
                product = products_from_record(parse_spl((fixtures / name).read_bytes()))[0]
                before = deepcopy(product)
                result = build_label_topics(product, 'en')
                originals = [item for item in product['summaries'] if item['kind'] in ('adverse', 'precaution')]
                saved = [row for card in result['cards'] for row in card['entries']]
                self.assertTrue(result['available'])
                for item in originals:
                    self.assertTrue(any(row['sourceText'] == item['sourceText'] and
                                        row['text'] == item['text']['en'] and
                                        row['sectionId'] == item['sectionId']
                                        for row in saved))
                self.assertTrue(all(len(card['body']) <= 220 for card in result['cards']))
                self.assertEqual(result['counts']['boxed'], len(product['boxedWarnings']))
                self.assertEqual(product, before)
                if 'tacrolimus' in name:
                    adverse = next(card for card in result['cards'] if card['id'] == 'adverse')
                    longest = max((row['sourceText'] for row in adverse['entries']), key=len)
                    self.assertGreater(len(longest), 6000)
                    self.assertIn('Kidney Transplantation', longest)
