"""Language changes localize boxed-warning highlights, never their evidence."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from composition import parse_spl
from medilens_us import products_from_record


FIXTURES = Path(__file__).with_name('fixtures')
TACROLIMUS_SOURCE = ('https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?'
                     'setid=34ec4989-6933-4237-ae1e-50a0cb90a2fe')
METFORMIN_SOURCE = ('https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?'
                    'setid=59743092-bae1-4725-ac4b-c8a8b0a81c1e')

# Exact English passage observed in the selected public Metformin Hydrochloride
# label. The Korean source slot deliberately contains the same English wording,
# as in the adapter: it must not be mistaken for a completed translation.
METFORMIN_WARNING = (
    'Postmarketing cases of metformin-associated lactic acidosis have resulted in death, '
    'hypothermia, hypotension, and resistant bradyarrhythmias. The onset of metformin-\u00adassociated '
    'lactic acidosis is often subtle, accompanied only by nonspecific symptoms such as malaise, '
    'myalgias, respiratory distress, somnolence, and abdominal pain. Metformin-associated lactic '
    'acidosis was characterized by elevated blood lactate levels (>5 mmol/Liter), anion gap '
    'acidosis (without evidence of ketonuria or ketonemia), an increased lactate/pyruvate ratio; '
    'and metformin plasma levels generally >5 mcg/mL [see Warnings and Precautions (5.1) ]. '
    'Risk factors for metformin-associated lactic acidosis include renal impairment, concomitant '
    'use of certain drugs (e.g. carbonic anhydrase inhibitors such as topiramate), age 65 years '
    'old or greater, having a radiological study with contrast, surgery and other procedures, '
    'hypoxic states (e.g., acute congestive heart failure), excessive alcohol intake, and hepatic '
    'impairment, and mitochondrial diseases [see Warnings and Precautions (5.1) ]. Steps to '
    'reduce the risk of and manage metformin-associated lactic acidosis in these high risk '
    'groups are provided [see Dosage and Administration (2.3) , (2.7), Contraindications (4) , '
    'Warnings and Precautions (5.1) ]. If metformin-associated lactic acidosis is suspected, '
    'immediately discontinue metformin hydrochloride tablets and institute general supportive '
    'measures in a hospital setting. Prompt hemodialysis is recommended [see Warnings and '
    'Precautions (5.1) ].'
)


def warning(text, *, title='WARNING: LACTIC ACIDOSIS', source=METFORMIN_SOURCE,
            identifier='boxed-source'):
    contextual = title + '\n' + text
    return {'kind': 'precaution', 'text': {'ko': contextual, 'en': contextual},
            'sourceText': text, 'sourceUrl': source, 'sectionTitle': title,
            'sectionId': identifier, 'sectionCode': '34066-1',
            'scope': 'label-wide', 'boxedWarning': True}


def source_product(warnings):
    return {'id': 'boxed-language-case', 'market': 'US', 'sourceUrl': METFORMIN_SOURCE,
            'summaries': deepcopy(warnings), 'boxedWarnings': deepcopy(warnings)}


def panel_app(product, lang='en'):
    return AppTest.from_string(
        'import streamlit as st\n'
        'from medilens_mobile_ui import _boxed_warning_panel\n'
        f'st.session_state.setdefault("boxed_case_product", {product!r})\n'
        f'lang = st.segmented_control("Language", ["en", "ko"], default={lang!r}, '
        'required=True, key="boxed_case_language")\n'
        '_boxed_warning_panel(st.session_state["boxed_case_product"], lang)\n',
        default_timeout=20).run()


def panel(app, lang):
    label = '박스 경고 한국어 요약' if lang == 'ko' else 'Read the boxed warning'
    return next(expander for expander in app.expander if expander.label == label)


def originals(app, lang):
    label = '공식 영어 원문' if lang == 'ko' else 'Official English original'
    return [expander for expander in app.expander if expander.label.startswith(label)]


def summary_copy(block):
    """Read summary copy without counting text in nested original disclosures."""
    if getattr(block, 'type', '') == 'expander' and block.label.startswith(
            ('공식 영어 원문', 'Official English original')):
        return []
    result = []
    if getattr(block, 'type', '') in ('markdown', 'caption', 'warning', 'info', 'subheader'):
        result.append(block.value)
    for child in getattr(block, 'children', {}).values():
        result.extend(summary_copy(child))
    return result


class BoxedWarningLanguageTests(TestCase):
    def test_same_tacrolimus_record_switches_english_korean_english_without_mutating_evidence(self):
        value = products_from_record(parse_spl(
            (FIXTURES / 'medilens_us/tacrolimus.xml').read_bytes()))[0]
        before = deepcopy(value)
        app = panel_app(value)
        self.assertFalse(app.exception)
        english = '\n'.join(summary_copy(panel(app, 'en')))
        self.assertRegex(english.lower(), r'serious.*infection|infection.*malign')

        app.segmented_control(key='boxed_case_language').set_value('ko').run()
        self.assertFalse(app.exception)
        korean = '\n'.join(summary_copy(panel(app, 'ko')))
        self.assertIn('감염', korean)
        self.assertRegex(korean, r'종양|악성')
        self.assertNotIn('Increased risk for developing serious infections', korean)
        self.assertEqual(app.session_state['boxed_case_product'], before)
        self.assertTrue(originals(app, 'ko'))

        app.segmented_control(key='boxed_case_language').set_value('en').run()
        self.assertFalse(app.exception)
        self.assertEqual('\n'.join(summary_copy(panel(app, 'en'))), english)
        self.assertEqual(app.session_state['boxed_case_product'], before)

    def test_metformin_korean_panel_has_lactic_acidosis_highlight_and_a_separate_complete_english_original(self):
        value = source_product([warning(METFORMIN_WARNING)])
        app = panel_app(value, 'ko')
        self.assertFalse(app.exception)
        copy = '\n'.join(summary_copy(panel(app, 'ko')))
        self.assertIn('젖산산증', copy)
        self.assertNotIn(METFORMIN_WARNING, copy)
        evidence = originals(app, 'ko')
        self.assertTrue(evidence)
        self.assertTrue(all(not expander.proto.expanded for expander in evidence))
        self.assertIn(METFORMIN_WARNING, [node.value for expander in evidence
                                        for node in expander.markdown])
        self.assertIn(METFORMIN_SOURCE, [link.proto.url for expander in evidence
                                       for link in expander.get('link_button')])
        self.assertEqual(app.session_state['boxed_case_product'], value)

    def test_unreviewed_warning_reports_missing_korean_summary_instead_of_reusing_english_as_translation(self):
        text = ('This medicine requires individualized risk assessment in the condition '
                'specified by its full label before treatment is considered.')
        title = 'UNREVIEWED BOXED WARNING'
        value = source_product([warning(text, title=title)])
        app = panel_app(value, 'ko')
        self.assertFalse(app.exception)
        copy = '\n'.join(summary_copy(panel(app, 'ko')))
        self.assertRegex(copy, r'한국어[^\n]*(?:미제공|제공되지|지원하지|확인.*필요|확인하지|없)')
        self.assertNotIn(text, copy)
        self.assertNotIn(title, copy)
        self.assertIn(text, [node.value for expander in originals(app, 'ko')
                             for node in expander.markdown])

    def test_every_boxed_source_stays_complete_with_its_own_official_link_in_both_languages(self):
        second = (('Full original patient groups, regimen details, exceptions and numeric '
                   'conditions remain available for review. ' * 60)
                  + 'END OF THE SECOND COMPLETE WARNING')
        entries = [warning(METFORMIN_WARNING, identifier='metformin-boxed'),
                   warning(second, title='SECOND BOXED WARNING', source=TACROLIMUS_SOURCE,
                           identifier='second-boxed')]
        value = source_product(entries)
        for lang in ('ko', 'en'):
            with self.subTest(lang=lang):
                app = panel_app(value, lang)
                self.assertFalse(app.exception)
                evidence = originals(app, lang)
                raw = [node.value for expander in evidence for node in expander.markdown]
                links = [link.proto.url for expander in evidence
                         for link in expander.get('link_button')]
                for entry in entries:
                    self.assertIn(entry['sourceText'], raw)
                    self.assertIn(entry['sourceUrl'], links)
                self.assertEqual(app.session_state['boxed_case_product'], value)
