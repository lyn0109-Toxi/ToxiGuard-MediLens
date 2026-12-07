import unittest
from html import escape
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from composition import parse_spl,SourceError
from label_safety import safety_model
from medilens_quick import _safety_group
ROOT=Path(__file__).resolve().parents[1]
class SafetyUITests(unittest.TestCase):
    def fixture(self,n):return parse_spl((ROOT/'tests/fixtures'/(n+'.xml')).read_bytes(),retrieved_at='fixture date 2026-10-16')

    def test_quick_summary_keeps_reviewed_context_and_full_original_sections(self):
        examples = [
            ('metoprolol-er', 'adverse', '고혈압·협심증', 'For hypertension/angina'),
            ('mucinex-solution', 'stop_use', '신경과민·어지러움·불면이 생기면',
             'This does not establish commonness or frequency.'),
        ]
        for fixture, group, korean, english in examples:
            record = self.fixture(fixture)
            model = safety_model(record, record['products'][0])
            for language, expected in [('ko', korean), ('en', english)]:
                with self.subTest(label=fixture, language=language):
                    visible, disclosure = _safety_group(model, group, language).split('<details>', 1)
                    self.assertIn(expected, visible)
                    for entry in model['groups'][group]:
                        self.assertIn(escape(entry['text']), disclosure)
                        self.assertIn(record['setid'], disclosure)

    def test_quick_unknown_adverse_wording_stays_in_complete_original_disclosure(self):
        record = self.fixture('metoprolol-er')
        model = safety_model(record, record['products'][0])
        postmarketing = model['groups']['adverse'][-1]
        model['groups']['adverse'] = [postmarketing]

        visible, disclosure = _safety_group(model, 'adverse', 'en').split('<details>', 1)

        self.assertEqual(visible, '<p>Reported adverse reactions. Review frequency, comparison group and population in the original.</p>')
        self.assertIn(escape(postmarketing['text']), disclosure)
        self.assertIn(record['setid'], disclosure)

        short = 'In the clinical study, 4% of adults reported headache.'
        model['groups']['adverse'] = [{**postmarketing, 'text': short}]
        visible = _safety_group(model, 'adverse', 'ko').split('<details>', 1)[0]
        self.assertEqual(visible, f'<p lang="en">{short}</p>')

    def test_selected_label_switch_does_not_leak_food_or_warnings(self):
        a=AppTest.from_string("from composition_ui import render_composition\nrender_composition('en')").run()
        a.radio(key='composition_country').set_value('US').run()
        for n,must,absent in [('mucinex-solution','3 or more alcoholic drinks','fruit juices'),('fexofenadine','not to take it with fruit juices','3 or more alcoholic drinks'),('artificial-tears','Do not take by mouth','fruit juices')]:
            r=self.fixture(n);url='test:'+n
            a.session_state['ml_search_parameters']=('Example', '', 'manufacturer', 1)
            a.session_state['composition_results']={'data':[{'setid':r['setid'],'title':r['title']}],'metadata':{},'url':url};a.session_state['composition_label_'+url]=0;a.session_state['composition_product_'+r['setid']]=0
            with patch('composition_ui.label',return_value=r):a.run()
            self.assertFalse(a.exception)
            html=' '.join(x.value for x in a.markdown if 'class="label-safety"' in x.value)
            self.assertIn(must,html);self.assertNotIn(absent,html)
    def test_missing_label_clears_existing_safety(self):
        a=AppTest.from_string("from composition_ui import render_composition\nrender_composition('ko')").run();r=self.fixture('mucinex-solution')
        a.radio(key='composition_country').set_value('US').run()
        a.session_state['ml_search_parameters']=('Example', '', 'manufacturer', 1)
        a.session_state['composition_results']={'data':[{'setid':r['setid'],'title':r['title']}],'metadata':{},'url':'test'};a.session_state['composition_label_test']=0;a.session_state['composition_product_'+r['setid']]=0
        with patch('composition_ui.label',return_value=r):a.run()
        self.assertTrue(any('class="label-safety"' in x.value for x in a.markdown))
        with patch('composition_ui.label',side_effect=SourceError('synthetic offline')):a.run()
        self.assertTrue(a.error);self.assertFalse(any('class="label-safety"' in x.value for x in a.markdown))
if __name__=='__main__':unittest.main()
