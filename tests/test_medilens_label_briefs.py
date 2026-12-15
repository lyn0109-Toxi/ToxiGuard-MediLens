"""Safety highlights must preserve conditions, uncertainty and complete proof."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from medilens_label_briefs import summarize_label_card
from medilens_label_topics import build_label_topics


SOURCE = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=exact'


def card(text, category='precautions', title='Original heading'):
    return {'id': category, 'title': category, 'entries': [
        {'id': 'entry-one', 'title': title, 'text': text, 'sourceText': text, 'sourceUrl': SOURCE}]}


class LabelBriefTests(TestCase):
    def test_metformin_style_spacing_artifacts_match_without_changing_the_original_proof(self):
        for phrase in ('lactic\u00a0acidosis', 'lactic\u00ad acidosis'):
            with self.subTest(phrase=phrase):
                sentence = ('Postmarketing cases of metformin-\u00adassociated ' + phrase
                            + ' have resulted in death, hypothermia, hypotension, and resistant bradyarrhythmias.')
                text = sentence + ' The onset may be subtle.'
                value = card(text, 'boxed', 'WARNING: LACTIC ACIDOSIS')
                before = deepcopy(value)
                point = summarize_label_card(value, 'ko')['points'][0]
                self.assertEqual(point['kind'], 'reviewed-summary')
                self.assertIn('젖산산증', point['text'])
                self.assertEqual(point['sourceText'], text)
                self.assertEqual(point['sourceSentence'], sentence)
                self.assertEqual(point['sourceEntryId'], 'entry-one')
                self.assertEqual(point['sourceUrl'], SOURCE)
                self.assertEqual(value, before)

    def test_spacing_normalization_keeps_negation_and_conditional_exceptions_effective(self):
        texts = (
            'The increased risk of serious\u00a0infections and malignancies is n\u00adot established.',
            'Increased risk of serious\u00a0infections and malignancies applies except\u00a0under the stated conditions.',
        )
        for text in texts:
            with self.subTest(text=text):
                result = summarize_label_card(card(text, 'boxed'), 'ko')
                self.assertFalse(any(p['kind'] == 'reviewed-summary' for p in result['points']))
                self.assertTrue(all(p['sourceText'] == text for p in result['points']))

    def test_unknown_boxed_warning_is_explicitly_untranslated_in_korean_and_keeps_english_source_separate(self):
        heading = 'WARNING: SERIOUS BREATHING PROBLEMS'
        sentence = 'Serious breathing problems may occur with the specified treatment.'
        text = heading + '. ' + sentence
        value = card(text, 'boxed', heading)
        before = deepcopy(value)
        ko = summarize_label_card(value, 'ko')
        point = ko['points'][0]
        self.assertEqual(point['kind'], 'source-needed')
        self.assertEqual(point['title'], '한국어 요약 확인 필요')
        self.assertIn('한국어 요약이 준비되지', point['text'])
        self.assertIn('공식 영어 원문', point['text'])
        self.assertNotIn('Serious breathing', point['text'])
        self.assertEqual(ko['coveredEntryCount'], 0)
        self.assertEqual(ko['remainingEntryCount'], 1)
        en = summarize_label_card(value, 'en')['points'][0]
        self.assertEqual(en['kind'], 'source-extract')
        self.assertEqual(en['text'], sentence)
        for proof in (point, en):
            self.assertEqual(proof['sourceText'], text)
            self.assertEqual(proof['sourceEntryId'], 'entry-one')
            self.assertEqual(proof['sourceUrl'], SOURCE)
        self.assertEqual(value, before)

    def test_korean_reviewed_warning_context_does_not_fall_back_to_an_english_heading(self):
        text = 'Lactic acidosis may be fatal.'
        value = card(text, 'boxed', 'WARNING: LACTIC ACIDOSIS')
        ko = summarize_label_card(value, 'ko')['points'][0]
        self.assertEqual(ko['kind'], 'reviewed-summary')
        self.assertIn('조건', ko['context'])
        self.assertNotIn('WARNING', ko['context'])
        en = summarize_label_card(value, 'en')['points'][0]
        self.assertEqual(en['context'], 'WARNING: LACTIC ACIDOSIS')
        self.assertEqual(value['entries'][0]['title'], 'WARNING: LACTIC ACIDOSIS')

    def test_explicit_capsule_warning_gets_actual_short_bilingual_message_with_full_proof(self):
        text = ('Increased risk for developing serious infections and malignancies with tacrolimus '
                'capsules or other immunosuppressants that may lead to hospitalization or death.')
        original = card(text, 'boxed')
        before = deepcopy(original)
        for lang in ('ko', 'en'):
            result = summarize_label_card(original, lang)
            self.assertTrue(result['available'])
            self.assertEqual(result['sourceCount'], 1)
            self.assertEqual(result['coveredEntryCount'], 1)
            self.assertEqual(result['remainingEntryCount'], 0)
            point = result['points'][0]
            self.assertEqual(point['kind'], 'reviewed-summary')
            self.assertEqual(point['sourceText'], text)
            self.assertEqual(point['sourceEntryId'], 'entry-one')
            self.assertEqual(point['sourceUrl'], SOURCE)
            self.assertTrue(point['context'])
            self.assertLess(len(point['text']), 200)
        self.assertEqual(original, before)

    def test_plain_negation_and_cross_reference_never_become_positive_reaction_reports(self):
        texts = ['No nausea was reported.', 'Neither nausea nor dizziness were reported.',
                 'Absence of nausea was observed.', 'Dizziness was not reported.',
                 'Patients did not experience diarrhea.', 'Without headache or rash.',
                 'See nausea and vomiting in the prescribing information.',
                 'Refer to rash and dizziness in section 6.',
                 'Nausea rates did not differ from placebo.']
        for text in texts:
            with self.subTest(text=text):
                result = summarize_label_card(card(text, 'adverse'))
                self.assertFalse(any(p['kind'] == 'reviewed-summary' for p in result['points']))

    def test_positive_reports_do_not_invent_frequency_causation_or_personal_risk(self):
        text = 'In adult kidney transplant recipients, nausea and diarrhea were reported in the treatment study.'
        result = summarize_label_card(card(text, 'adverse'))
        point = result['points'][0]
        self.assertEqual(point['kind'], 'reviewed-summary')
        self.assertIn('신장이식', point['context'])
        self.assertIn('보고', point['text'])
        self.assertNotIn('%', point['text'])
        self.assertNotIn('흔한', point['text'])
        self.assertNotIn('반드시', point['text'])
        self.assertNotIn('당신', point['text'])
        self.assertEqual(point['sourceText'], text)

    def test_contraindication_exceptions_and_washout_period_are_visible(self):
        sinus = 'Sick sinus syndrome is contraindicated unless a permanent pacemaker is in place.'
        point = summarize_label_card(card(sinus, 'do_not_use'))['points'][0]
        self.assertIn('심박동기', point['text'])
        self.assertIn('예외', point['text'])
        maoi = ('if you are now taking a prescription monoamine oxidase inhibitor (MAOI), '
                'or for 2 weeks after stopping the MAOI drug.')
        point = summarize_label_card(card(maoi, 'do_not_use', 'Do not use'))['points'][0]
        self.assertIn('중단 후 2주', point['text'])
        self.assertEqual(point['sourceText'], maoi)

    def test_ointment_uncertainty_cannot_inherit_capsule_increased_risk(self):
        text = ('Long-term safety has not been established. Although a causal relationship has not been established, '
                'rare cases of malignancy have been reported in patients using topical calcineurin inhibitors.')
        result = summarize_label_card(card(text, 'boxed'))
        visible = ' '.join(p['title'] + ' ' + p['text'] for p in result['points'])
        self.assertIn('인과관계', visible)
        self.assertIn('확립되지', visible)
        self.assertNotIn('위험 증가', visible)

    def test_title_bound_conditional_directive_is_preserved_in_the_short_message(self):
        result = summarize_label_card(card('ask a health professional before use.',
                                          title='If pregnant or breast-feeding,'))
        point = result['points'][0]
        self.assertEqual(point['kind'], 'reviewed-summary')
        self.assertIn('임신·수유', point['text'])
        self.assertEqual(point['sourceText'], 'ask a health professional before use.')

    def test_long_unknown_records_are_marked_for_original_review_not_cut_at_a_condition(self):
        text = ('For the specified patient population and treatment conditions ' * 80).strip()
        result = summarize_label_card(card(text))
        point = result['points'][0]
        self.assertEqual(point['kind'], 'source-needed')
        self.assertEqual(point['sourceText'], text)
        self.assertEqual(result['coveredEntryCount'], 0)
        self.assertEqual(result['remainingEntryCount'], 1)
        self.assertNotIn('...', point['text'])

    def test_full_sentence_fallback_preserves_negation_and_never_promotes_missing_source(self):
        text = 'Do not stop beta-blockers abruptly. Sudden cessation may worsen angina.'
        point = summarize_label_card(card(text))['points'][0]
        self.assertEqual(point['kind'], 'source-extract')
        self.assertEqual(point['text'], 'Do not stop beta-blockers abruptly.')
        self.assertEqual(point['sourceText'], text)
        missing = summarize_label_card({'id': 'unverified', 'entries': []})
        self.assertFalse(missing['available'])
        self.assertEqual(missing['points'], [])

    def test_common_korean_precaution_and_interaction_messages_keep_local_conditions(self):
        probes = [
            ('Following abrupt cessation of therapy with certain beta-blocking agents, exacerbations of angina pectoris and, in some cases, myocardial infarction have occurred.', 'precautions', '갑작스러운 중단'),
            ('Drugs that are strong inhibitors of CYP2D6 such as quinidine were shown to double metoprolol concentrations.', 'interactions', 'CYP2D6'),
            ('Concomitant use with beta-blockers can increase the risk of bradycardia.', 'interactions', '서맥'),
            ('The blood levels of tacrolimus may increase upon concomitant use with cannabidiol.', 'interactions', '칸나비디올'),
            ('Concomitant use of Docetaxel Injection and drugs that inhibit CYP3A4 may increase exposure to docetaxel and should be avoided.', 'interactions', 'CYP3A4'),
        ]
        for text, category, expected in probes:
            with self.subTest(expected=expected):
                point = summarize_label_card(card(text, category))['points'][0]
                self.assertEqual(point['kind'], 'reviewed-summary')
                self.assertIn(expected, point['title'] + ' ' + point['text'])
                self.assertEqual(point['sourceText'], text)

    def test_ketoacidosis_volume_and_insulin_conditions_are_not_removed(self):
        text = ('Assess for ketoacidosis regardless of presenting blood glucose in patients with signs and symptoms consistent with severe metabolic acidosis. '
                'Patients with impaired renal function, elderly patients, and patients on loop diuretics may have increased risk of volume depletion. '
                'In adult patients, the risk of hypoglycemia is increased in combination with insulin secretagogues or insulin.')
        points = summarize_label_card(card(text))['points']
        self.assertEqual(len(points), 3)
        self.assertTrue(all(p['kind'] == 'reviewed-summary' for p in points))
        self.assertIn('증상', points[0]['text'])
        self.assertIn('혈당', points[0]['text'])
        self.assertIn('신장기능', points[1]['text'])
        self.assertIn('인슐린', points[2]['text'])
        self.assertIn('성인', points[2]['context'])

    def test_otc_stop_duration_thresholds_stay_visible(self):
        text = ('pain, nasal congestion or cough gets worse or lasts more than 7 days '
                'fever gets worse or lasts more than 3 days')
        result = summarize_label_card(card(text, 'stop_use'))
        self.assertTrue(any('7일' in p['text'] for p in result['points']))
        self.assertTrue(any('3일' in p['text'] for p in result['points']))
        eye = summarize_label_card(card('if the condition worsens or persists for more than 72 hours', 'stop_use'))
        self.assertTrue(any('72시간' in p['text'] for p in eye['points']))

    def test_unreviewed_exceptions_are_not_discarded_and_unrelated_group_words_do_not_scope_a_point(self):
        text = 'Avoid grapefruit or grapefruit juice except when a specified clinician-directed exception applies.'
        point = summarize_label_card(card(text, 'interactions'))['points'][0]
        self.assertNotEqual(point['kind'], 'reviewed-summary')
        self.assertIn('except', point['text'])
        mixed = ('Ask a doctor before use if you have kidney disease. '
                 'Keep out of reach of children.')
        renal = next(p for p in summarize_label_card(card(mixed))['points'] if '신장' in p['title'])
        self.assertNotIn('소아', renal['context'])

    def test_max_three_points_source_identity_safety_and_independent_returns(self):
        entry = card('Full condition applies only to the specified population.')['entries'][0]
        value = {'id': 'precautions', 'entries': [dict(entry, id=f'case-{i}', title=f'Heading {i}') for i in range(10)]}
        before = deepcopy(value)
        result = summarize_label_card(value)
        self.assertLessEqual(len(result['points']), 3)
        self.assertEqual(result['sourceCount'], 10)
        self.assertEqual(value, before)
        result['points'][0]['text'] = 'Changed locally'
        self.assertNotEqual(result, summarize_label_card(value))
        unsafe = card('A whole source sentence remains available unchanged.')
        unsafe['entries'][0]['sourceUrl'] = 'javascript:alert(1)'
        self.assertEqual(summarize_label_card(unsafe)['points'][0]['sourceUrl'], '')
        for invalid in (None, [], {}, {'entries': 'wrong'}, {'entries': [None, {'text': 12}]}):
            self.assertFalse(summarize_label_card(invalid)['available'])

    def test_actual_fixture_categories_keep_every_support_record_complete(self):
        from composition import parse_spl
        from medilens_us import products_from_record
        fixtures = Path(__file__).with_name('fixtures')
        for name in ('medilens_us/tacrolimus.xml', 'metoprolol-er.xml', 'excedrin.xml',
                     'medilens_us_followup/docetaxel.xml', 'artificial-tears.xml'):
            product = products_from_record(parse_spl((fixtures / name).read_bytes()))[0]
            for value in build_label_topics(product)['cards']:
                result = summarize_label_card(value)
                originals = {row['id']: row for row in value['entries']}
                self.assertLessEqual(len(result['points']), 3)
                for point in result['points']:
                    self.assertEqual(point['sourceText'], originals[point['sourceEntryId']]['sourceText'])
                    self.assertEqual(point['sourceUrl'], originals[point['sourceEntryId']]['sourceUrl'])

    def test_full_reviewed_cardiac_contraindication_list_keeps_major_conditions_and_the_local_exception(self):
        text = ('Metoprolol succinate extended-release tablets are contraindicated in severe bradycardia, '
                'second or third degree heart block, cardiogenic shock, decompensated heart failure, '
                'sick sinus syndrome (unless a permanent pacemaker is in place), '
                'and in patients who are hypersensitive to any component of this product.')
        result = summarize_label_card(card(text, 'do_not_use'))
        self.assertEqual(len(result['points']), 3)
        self.assertTrue(all(p['kind'] == 'reviewed-summary' for p in result['points']))
        visible = ' '.join(p['title'] + p['text'] + p['context'] for p in result['points'])
        for condition in ('심한 서맥', '2·3도', '심인성 쇼크', '비보상성 심부전', '동기능부전', '심박동기', '예외'):
            self.assertIn(condition, visible)
        self.assertIn('예외', result['points'][2]['text'])
        self.assertNotIn('예외', result['points'][1]['text'])
        self.assertTrue(all(p['sourceText'] == text for p in result['points']))
