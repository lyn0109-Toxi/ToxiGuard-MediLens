"""Independent clinical-condition guards for selected label summaries."""
from copy import deepcopy
from pathlib import Path
import re
from unittest import TestCase

from composition import parse_spl
from medilens_us import products_from_record
from medilens_label_topics import build_label_topics
from medilens_label_briefs import summarize_label_card


FIXTURES = Path(__file__).with_name('fixtures')
SOURCE = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=guard-case'


def card(text, category='precautions', identifier='guard-1'):
    return {'id': category, 'title': category, 'body': 'General navigation text.',
            'entries': [{'id': identifier, 'title': 'Original source heading',
                         'text': text, 'sourceText': text, 'sourceUrl': SOURCE,
                         'scope': 'label-wide', 'boxedWarning': category == 'boxed'}]}


def visible(point):
    return ' '.join(str(point.get(key) or '') for key in ('title', 'text', 'context'))


class LabelSummaryClinicalCases(TestCase):
    def test_actual_fixture_summaries_remain_bound_to_their_own_complete_sources(self):
        names = ('metoprolol-er.xml', 'excedrin.xml', 'medilens_us/allegra.xml',
                 'medilens_us/tacrolimus.xml', 'medilens_us_followup/docetaxel.xml')
        for name in names:
            product = products_from_record(parse_spl((FIXTURES / name).read_bytes()))[0]
            cards = build_label_topics(product, 'en')['cards']
            for value in cards:
                for lang in ('ko', 'en'):
                    with self.subTest(name=name, category=value['id'], lang=lang):
                        before = deepcopy(value)
                        result = summarize_label_card(value, lang)
                        self.assertLessEqual(len(result['points']), 3)
                        self.assertEqual(result['sourceCount'], len(value['entries']))
                        originals = {entry['id']: entry for entry in value['entries']}
                        for point in result['points']:
                            original = originals[point['sourceEntryId']]
                            self.assertTrue(point['sourceText'])
                            self.assertIn(point['sourceText'], original['sourceText'])
                            self.assertEqual(point['sourceUrl'], original['sourceUrl'])
                        self.assertEqual(value, before)

    def test_simple_tacrolimus_capsule_boxed_warning_has_actual_short_korean_content(self):
        product = products_from_record(parse_spl((FIXTURES / 'medilens_us/tacrolimus.xml').read_bytes()))[0]
        value = next(item for item in build_label_topics(product, 'ko')['cards'] if item['id'] == 'boxed')
        result = summarize_label_card(value, 'ko')
        reviewed = [point for point in result['points'] if point['kind'] == 'reviewed-summary']
        self.assertTrue(reviewed)
        self.assertTrue(any(re.search('감염|종양|악성', visible(point)) for point in reviewed))

    def test_actual_mixed_otc_warning_keeps_renal_consultation_separate_from_use_prohibition(self):
        product = products_from_record(parse_spl((FIXTURES / 'medilens_us/allegra.xml').read_bytes()))[0]
        value = next(item for item in build_label_topics(product, 'ko')['cards'] if item['id'] == 'precautions')
        result = summarize_label_card(value, 'ko')
        renal = [point for point in result['points'] if re.search(r'신장|kidney', visible(point), re.I)]
        self.assertTrue(renal)
        for point in renal:
            self.assertRegex(visible(point).lower(), r'확인|상담|ask')
            self.assertNotRegex(visible(point), r'사용 금기|사용하지 마')
            self.assertNotRegex(str(point['context']), r'소아|children|pediatric')

    def test_actual_docetaxel_interaction_summary_prefers_action_to_bare_enzyme_classification(self):
        product = products_from_record(parse_spl((FIXTURES / 'medilens_us_followup/docetaxel.xml').read_bytes()))[0]
        value = next(item for item in build_label_topics(product, 'en')['cards'] if item['id'] == 'interactions')
        result = summarize_label_card(value, 'ko')
        self.assertTrue(any(re.search(r'avoid|피하|모니터|monitor', visible(point), re.I) for point in result['points']))

    def test_ointment_causality_uncertainty_is_not_replaced_by_capsule_increased_risk_claim(self):
        product = products_from_record(parse_spl((FIXTURES / 'medilens_us_followup/tacrolimus-ointment.xml').read_bytes()))[0]
        value = next(item for item in build_label_topics(product, 'en')['cards'] if item['id'] == 'boxed')
        result = summarize_label_card(value, 'ko')
        for point in result['points']:
            if (re.search(r'malign|cancer|종양|림프종', visible(point), re.I)
                    and 'causal relationship has not been established' in point['sourceText'].lower()):
                self.assertRegex(visible(point).lower(), r'not been established|미확립|확립되지|확인되지|입증되지')
            if point['kind'] == 'reviewed-summary':
                self.assertNotIn('종양 위험이 증가', visible(point))

    def test_negated_or_cross_reference_only_risk_mentions_never_generate_positive_paraphrases(self):
        examples = ('No increased malignancy risk was established in this comparison.',
                    'See Warnings and Precautions for serious infections and malignancies.',
                    'Serious infections were not observed in this study group.')
        for text in examples:
            for category in ('boxed', 'adverse', 'precautions'):
                with self.subTest(text=text, category=category):
                    result = summarize_label_card(card(text, category), 'ko')
                    self.assertFalse(any(point['kind'] == 'reviewed-summary' for point in result['points']))

    def test_plain_negation_and_comparator_only_reports_do_not_become_drug_reaction_summaries(self):
        examples = ('No nausea was reported.', 'No diarrhea was observed in treated patients.',
                    'Nausea was observed only in the placebo group; no nausea occurred with this medicine.',
                    'The increased risk of serious infections and malignancies is not established.')
        for text in examples:
            category = 'boxed' if 'malignancies' in text else 'adverse'
            with self.subTest(text=text):
                result = summarize_label_card(card(text, category), 'ko')
                self.assertFalse(any(point['kind'] == 'reviewed-summary' for point in result['points']))

    def test_negated_directives_or_different_conditions_do_not_acquire_the_opposite_action(self):
        examples = ('Do not avoid grapefruit.',
                    'If you are not pregnant or breast-feeding, ask a health professional before use.')
        for text in examples:
            with self.subTest(text=text):
                result = summarize_label_card(card(text, 'precautions'), 'ko')
                self.assertFalse(any(point['kind'] == 'reviewed-summary' for point in result['points']))
        text = ('Stop use if an allergic reaction occurs. '
                'In case of overdose, seek medical help right away.')
        result = summarize_label_card(card(text, 'stop_use'), 'ko')
        for point in result['points']:
            if point['kind'] == 'reviewed-summary' and re.search('알레르기|allerg', visible(point), re.I):
                self.assertNotRegex(visible(point).lower(), r'즉시|immediat|right away')

    def test_pacemaker_exception_and_maoi_washout_are_not_clipped_from_source_points(self):
        examples = [
            'Sick sinus syndrome is contraindicated unless a permanent pacemaker is in place.',
            'Do not use if you are now taking a prescription monoamine oxidase inhibitor (MAOI), or for 2 weeks after stopping the MAOI drug.',
        ]
        for text in examples:
            with self.subTest(text=text):
                result = summarize_label_card(card(text, 'do_not_use'), 'ko')
                self.assertTrue(result['points'])
                for point in result['points']:
                    self.assertEqual(point['sourceText'], text)
                    if point['kind'] != 'source-needed':
                        if 'pacemaker' in text:
                            self.assertRegex(visible(point).lower(), r'pacemaker|심박동기')
                            self.assertRegex(visible(point).lower(), r'unless|제외|예외|없는|없을')
                        else:
                            self.assertRegex(visible(point).lower(), r'2\s*(?:weeks|주)|two weeks')
                            self.assertRegex(visible(point).lower(), r'after stopping|중단.*후|중단한')

    def test_trial_rates_and_postmarketing_uncertainty_do_not_become_personal_incidence(self):
        text = ('In adults with hypertension, nausea occurred in 12% versus 4% with placebo. '
                'In a separate heart failure trial the rates differed. '
                'Postmarketing reports are voluntary and frequency and causal relationship cannot be reliably estimated.')
        result = summarize_label_card(card(text, 'adverse'), 'ko')
        for point in result['points']:
            if point['kind'] == 'reviewed-summary' and '%' in visible(point):
                self.assertRegex(visible(point).lower(), r'고혈압|hypertension')
                self.assertRegex(visible(point).lower(), r'위약|placebo')
            self.assertNotRegex(visible(point), r'개인.*12%|당신.*12%')

    def test_do_not_stop_negation_cannot_turn_into_a_stop_treatment_instruction(self):
        text = 'Do not stop beta-blockers abruptly. Sudden cessation may worsen angina.'
        result = summarize_label_card(card(text), 'ko')
        for point in result['points']:
            support = point.get('sourceSentence') or point['sourceText']
            if 'Do not stop' in support and point['kind'] != 'source-needed':
                self.assertRegex(visible(point).lower(), r'do not stop|중단하지|중단하면 안|중단.*피|갑작스러운 중단')

    def test_docetaxel_mortality_point_retains_a_patient_or_regimen_condition_or_source_needed_state(self):
        product = products_from_record(parse_spl((FIXTURES / 'medilens_us_followup/docetaxel.xml').read_bytes()))[0]
        value = next(item for item in build_label_topics(product, 'en')['cards'] if item['id'] == 'boxed')
        result = summarize_label_card(value, 'ko')
        for point in result['points']:
            if re.search(r'mortality|deaths?|사망', visible(point), re.I) and point['kind'] != 'source-needed':
                self.assertRegex(visible(point).lower(), r'liver|higher dose|platinum|간기능|고용량|백금|특정.*환자|특정.*조건')
            self.assertIn(point['sourceText'], value['entries'][0]['sourceText'])

    def test_no_known_contraindications_is_distinct_from_missing_evidence_and_safe_for_all_claim(self):
        result = summarize_label_card(card('None known.', 'do_not_use'), 'ko')
        for point in result['points']:
            self.assertNotRegex(visible(point).lower(), r'안전(?:합니다|해요)|safe for (?:all|everyone)')
        missing = summarize_label_card({'id': 'unverified', 'entries': []}, 'ko')
        self.assertFalse(missing['available'])
