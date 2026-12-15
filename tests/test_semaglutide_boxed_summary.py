"""The quoted semaglutide warning keeps species, uncertainty and exact proof."""
from copy import deepcopy
from pathlib import Path
import re
import shutil
from unittest import TestCase, skipUnless

from medilens_label_briefs import summarize_label_card
from medilens_label_graphics import build_label_graphics_html
from medilens_label_topics import build_label_topics
from test_boxed_warning_language import panel_app, panel, originals, summary_copy
from test_medilens_label_graphics import Document, execute


SOURCE = ('https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?'
          'setid=27f15fac-7d98-4114-a2ec-92494a91da98')
TITLE = 'WARNING: RISK OF THYROID C-CELL TUMORS'
RAW = (Path(__file__).with_name('fixtures') / 'medilens_us' /
       'semaglutide-boxed.txt').read_text().removesuffix('\n')
HUMAN_UNCERTAINTY = (
    'It is unknown whether RYBELSUS and OZEMPIC tablets cause thyroid C-cell tumors, '
    'including medullary thyroid carcinoma (MTC), in humans as human relevance of '
    'semaglutide-induced rodent thyroid C-cell tumors has not been determined '
    '[see Warnings and Precautions ( 5.1 ), Nonclinical Toxicology ( 13.1 )] . '
)
MONITORING = (
    'Routine monitoring of serum calcitonin or using thyroid ultrasound is of uncertain '
    'value for early detection of MTC in patients treated with RYBELSUS or OZEMPIC '
    'tablets [see Contraindications ( 4 ), Warnings and Precautions ( 5.1 )].'
)


def card(text=RAW):
    return {'id': 'boxed', 'entries': [
        {'id': 'quoted-semaglutide-boxed', 'title': TITLE,
         'text': TITLE + '\n' + text, 'sourceText': text, 'sourceUrl': SOURCE}]}


def product(text=RAW):
    entry = {'kind': 'precaution', 'text': {'ko': TITLE + '\n' + text,
                                          'en': TITLE + '\n' + text},
             'sourceText': text, 'sourceUrl': SOURCE, 'sectionTitle': TITLE,
             'sectionId': 'quoted-semaglutide-boxed', 'sectionCode': '34066-1',
             'scope': 'label-wide', 'boxedWarning': True}
    return {'id': 'quoted-boxed-source', 'market': 'US', 'sourceUrl': SOURCE,
            'name': {'ko': 'RYBELSUS', 'en': 'RYBELSUS'},
            'boxedWarnings': [deepcopy(entry)], 'summaries': [deepcopy(entry)]}


def copy(point):
    return '\n'.join(str(point.get(key, '')) for key in ('title', 'text', 'context'))


def reviewed(text):
    return [point for point in summarize_label_card(card(text), 'ko')['points']
            if point['kind'] == 'reviewed-summary']


class SemaglutideBoxedSummaryTests(TestCase):
    def test_quoted_warning_has_three_localized_highlights_with_complete_exact_proof(self):
        value = card()
        before = deepcopy(value)
        for lang in ('ko', 'en'):
            with self.subTest(lang=lang):
                brief = summarize_label_card(value, lang)
                self.assertEqual(len(brief['points']), 3)
                self.assertEqual(brief['coveredEntryCount'], 1)
                self.assertEqual(brief['remainingEntryCount'], 0)
                for point in brief['points']:
                    self.assertEqual(point['kind'], 'reviewed-summary')
                    self.assertEqual(point['sourceText'], RAW)
                    self.assertEqual(point['sourceEntryId'], 'quoted-semaglutide-boxed')
                    self.assertEqual(point['sourceUrl'], SOURCE)
                    self.assertTrue(point['sourceSentence'])
                    self.assertIn(point['sourceSentence'], RAW)
                animal, contraindication, counseling = map(copy, brief['points'])
                if lang == 'ko':
                    self.assertIn('설치류', animal)
                    self.assertIn('사람', animal)
                    self.assertRegex(animal, r'미확인|확인되지|알려져 있지|불확실|알 수 없|밝혀지지')
                    self.assertNotIn('사람에서 갑상선암을 유발', animal)
                    self.assertIn('갑상선 수질암', contraindication)
                    self.assertRegex(contraindication, r'본인|개인')
                    self.assertIn('가족', contraindication)
                    self.assertRegex(contraindication, r'MEN\s*2')
                    self.assertIn('금기', contraindication)
                    for token in ('목', '삼킴', '호흡', '칼시토닌', '초음파'):
                        self.assertIn(token, counseling)
                    self.assertRegex(counseling, r'쉰\s*목소리')
                    self.assertIn('불확실', counseling)
                else:
                    self.assertIn('rodent', animal.lower())
                    self.assertIn('human', animal.lower())
                    self.assertRegex(animal.lower(), r'unknown|not (?:been )?(?:determined|established)|uncertain')
                    self.assertIn('personal', contraindication.lower())
                    self.assertIn('family', contraindication.lower())
                    self.assertRegex(contraindication, r'MEN\s*2')
                    self.assertIn('contraindicat', contraindication.lower())
                    self.assertIn('neck', counseling.lower())
                    self.assertRegex(counseling.lower(), r'swallow|dysphagia')
                    self.assertRegex(counseling.lower(), r'breath|dyspnea')
                    self.assertIn('hoarse', counseling.lower())
                    for token in ('calcitonin', 'ultrasound', 'uncertain'):
                        self.assertIn(token, counseling.lower())
        self.assertEqual(value, before)

    def test_unicode_matching_keeps_the_quoted_original_characters_and_input_immutable(self):
        text = RAW.replace('thyroid C-cell', 'thyroid\u00a0C-cell').replace(
            'semaglutide', 'sema\u00adglutide')
        value = card(text)
        before = deepcopy(value)
        points = summarize_label_card(value, 'ko')['points']
        self.assertEqual(len(points), 3)
        for point in points:
            self.assertEqual(point['kind'], 'reviewed-summary')
            self.assertEqual(point['sourceText'], text)
            self.assertIn(point['sourceSentence'], text)
        self.assertEqual(value, before)

    def test_rodent_finding_and_unknown_human_relevance_are_not_invented_from_a_partial_or_negated_source(self):
        self.assertIn(HUMAN_UNCERTAINTY, RAW)
        cases = (
            RAW.replace(HUMAN_UNCERTAINTY, ''),
            RAW.replace('In rodents, semaglutide causes',
                        'In rodents, semaglutide does not cause'),
            RAW.replace('It is unknown whether', 'It is established that'),
        )
        for text in cases:
            with self.subTest(text=text[:150]):
                points = reviewed(text)
                self.assertFalse(any('설치류' in copy(point) and '사람' in copy(point)
                                     for point in points))
                self.assertTrue(all(point['sourceText'] == text for point in points))

    def test_contraindication_does_not_expand_a_changed_history_or_men_scope(self):
        cases = (
            (RAW.replace('a personal or family history of MTC', 'a personal history of MTC'),
             r'가족'),
            (RAW.replace('Multiple Endocrine Neoplasia syndrome type 2 (MEN 2)',
                         'Multiple Endocrine Neoplasia syndrome type 1 (MEN 1)'),
             r'MEN\s*2'),
            (RAW.replace('are contraindicated in patients', 'are not contraindicated in patients'),
             r'금기'),
        )
        for text, unsupported in cases:
            with self.subTest(unsupported=unsupported):
                self.assertFalse(any(re.search(unsupported, copy(point))
                                     for point in reviewed(text)))

    def test_negated_or_conditional_prefix_is_not_swallowed_into_the_contraindicated_product_name(self):
        statement = 'RYBELSUS and OZEMPIC tablets are contraindicated'
        self.assertIn(statement, RAW)
        for prefix in ('There is no evidence that ', 'It is not true that ',
                       'If a special condition applies, '):
            with self.subTest(prefix=prefix):
                text = RAW.replace(statement, prefix + statement)
                points = reviewed(text)
                self.assertFalse(any('금기' in copy(point) for point in points))
                self.assertTrue(all(point['sourceText'] == text for point in points))

    def test_attached_exceptions_and_conditions_are_not_omitted_from_the_reviewed_claims(self):
        cases = (
            (RAW.replace('at clinically relevant exposures.',
                         'at clinically relevant exposures unless the stated exception applies.'),
             r'설치류.*사람|사람.*설치류'),
            (RAW.replace('(MEN 2) [see Contraindications',
                         '(MEN 2) provided another condition is present [see Contraindications'),
             r'금기'),
            (RAW.replace('persistent hoarseness).',
                         'persistent hoarseness) when a specified clinical condition applies.'),
             r'삼킴|쉰\s*목소리'),
            (RAW.replace('is of uncertain value for early detection of MTC',
                         'is of uncertain value only if a specified condition applies for early detection of MTC'),
             r'칼시토닌.*불확실|불확실.*칼시토닌'),
        )
        for text, unsupported in cases:
            with self.subTest(unsupported=unsupported):
                points = reviewed(text)
                self.assertFalse(any(re.search(unsupported, copy(point), re.S)
                                     for point in points))
                self.assertTrue(all(point['sourceText'] == text for point in points))

    def test_negated_counseling_and_missing_uncertainty_do_not_become_the_original_advice(self):
        text = RAW.replace('Counsel patients regarding', 'Do not counsel patients regarding')
        self.assertFalse(any(re.search(r'목멍울|목의 혹|삼킴|쉰\s*목소리', copy(point))
                             for point in reviewed(text)))
        for text in (RAW.replace('is of uncertain value', 'is of established value'),
                     RAW.replace(MONITORING, '')):
            with self.subTest(text=text[-180:]):
                self.assertFalse(any('칼시토닌' in copy(point) and '불확실' in copy(point)
                                     for point in reviewed(text)))

    def test_product_brand_and_warning_heading_do_not_supply_missing_medical_assertions(self):
        text = 'See the complete source for thyroid-related precautions and individual patient conditions.'
        value = product(text)
        boxed = next(row for row in build_label_topics(value, 'ko')['cards'] if row['id'] == 'boxed')
        points = summarize_label_card(boxed, 'ko')['points']
        self.assertFalse(any(point['kind'] == 'reviewed-summary' for point in points))
        self.assertTrue(all(point['sourceText'] == text for point in points))

    def test_top_warning_panel_switches_language_and_keeps_the_whole_original_separate(self):
        value = product()
        before = deepcopy(value)
        app = panel_app(value, 'en')
        self.assertFalse(app.exception)
        english = '\n'.join(summary_copy(panel(app, 'en')))
        self.assertIn('rodent', english.lower())
        app.segmented_control(key='boxed_case_language').set_value('ko').run()
        self.assertFalse(app.exception)
        korean = '\n'.join(summary_copy(panel(app, 'ko')))
        self.assertNotIn('한국어 요약 확인 필요', korean)
        for point in summarize_label_card(card(), 'ko')['points']:
            self.assertIn(point['title'], korean)
            self.assertIn(point['text'], korean)
        self.assertNotIn(RAW, korean)
        evidence = originals(app, 'ko')
        self.assertIn(RAW, [node.value for expander in evidence for node in expander.markdown])
        self.assertIn(SOURCE, [link.proto.url for expander in evidence
                              for link in expander.get('link_button')])
        app.segmented_control(key='boxed_case_language').set_value('en').run()
        self.assertEqual('\n'.join(summary_copy(panel(app, 'en'))), english)
        self.assertEqual(app.session_state['boxed_case_product'], before)


@skipUnless(shutil.which('node'), 'Node executes the production source buttons')
class SemaglutideBoxedGraphicTests(TestCase):
    def test_all_three_highlight_buttons_open_the_exact_quoted_original_and_official_link(self):
        value = product()
        before = deepcopy(value)
        html = build_label_graphics_html(value, 'ko')
        boxed = Document(html).data['cards'][0]
        self.assertEqual(boxed['id'], 'boxed')
        self.assertEqual(len(boxed['brief']['points']), 3)
        initial, *opened = execute(html, [{'pointSource': number} for number in range(3)])
        self.assertNotIn('한국어 요약 확인 필요', initial['detailVisible'])
        self.assertTrue(all(not item['open'] for item in initial['disclosures']))
        for point, snapshot in zip(boxed['brief']['points'], opened):
            with self.subTest(title=point['title']):
                self.assertEqual(snapshot['originals'], [RAW])
                self.assertEqual(snapshot['sourceValue'], '0')
                self.assertEqual(snapshot['focusId'], 'source-disclosure')
                self.assertIn(RAW, snapshot['detailVisible'])
                self.assertTrue(any(link['href'] == SOURCE for link in snapshot['links']))
                states = {item['id']: item['open'] for item in snapshot['disclosures']}
                self.assertTrue(states['source-details'])
                self.assertTrue(states['source-disclosure'])
        self.assertEqual(value, before)
