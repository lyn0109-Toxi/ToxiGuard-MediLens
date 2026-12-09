import base64
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
from composition import parse_spl
from ingredient_evidence import inactive_evidence
from label_safety import safety_model
from medilens_motion import PNG, food_groups, food_panel, ingredient_stage

ROOT = Path(__file__).resolve().parents[1]

def fixture(name):
    return parse_spl((ROOT/'tests'/'fixtures'/(name+'.xml')).read_bytes())

class ConsumerMotionTests(unittest.TestCase):
    def test_home_uses_selected_brand_png(self):
        app = AppTest.from_file(str(ROOT/'app.py')).run()
        app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
        self.assertFalse(app.exception)
        hero = next(x.value for x in app.markdown if 'class="composition-hero ml-nora-hero"' in x.value)
        self.assertIn('ToxiGuard NORA',hero)
        self.assertIn('data:image/png;base64,'+PNG['nora'],hero)

    def test_png_budget_and_static_preference(self):
        self.assertLess(sum(map(len,PNG.values())),90000)
        for name, encoded in PNG.items():
            self.assertTrue(base64.b64decode(encoded,validate=True).startswith(b'\x89PNG\r\n\x1a\n'),name)
        css=(ROOT/'medilens_quick.css').read_text()
        self.assertIn('@keyframes ml-reveal',css)
        self.assertIn('@media (prefers-reduced-motion:reduce)',css)
        self.assertIn('animation:none!important',css.split('@media (prefers-reduced-motion:reduce)')[-1])

    def test_multicomponent_reveal_preserves_source_strength(self):
        record=fixture('excedrin')
        actives=[i for i in record['products'][0]['ingredients'] if i['active']]
        card=ingredient_stage(actives,'en')
        self.assertEqual(card.count('class="ml-ingredient-bloom"'),3)
        for n in ('250','65'):
            self.assertIn(n,card)
        self.assertIn('not a model of absorption',card)
        self.assertNotIn('data:image/svg',card)

    def test_food_examples_are_separated_and_keep_original_label(self):
        examples={'fexofenadine':'avoid','metoprolol-er':'with','acetaminophen':'check'}
        for name,wanted in examples.items():
            with self.subTest(name=name):
                record=fixture(name);model=safety_model(record,record['products'][0])
                groups=food_groups(model['groups']['food'],'en')
                self.assertEqual([k for k,v in groups.items() if v],[wanted])
                html=food_panel(model,'ko')
                self.assertIn('피해야 할 음식·음료',html)
                self.assertIn('함께 먹는 법',html)
                self.assertIn(record['setid'],html)
                self.assertIn('data:image/png',html)
                self.assertNotIn('data:image/svg',html)

    def test_conditional_words_stay_out_of_avoid_and_no_found_not_safe(self):
        for text in ('If you take another medicine, do not take with fruit juices.',
                     'There is no need to avoid grapefruit.','Take with food unless otherwise directed.',
                     'Study food interactions were not assessed.'):
            result=food_groups([{'kind':'food_avoidance','text':text}],'en')
            self.assertFalse(result['avoid'])
            self.assertFalse(result['with'])
            self.assertTrue(result['check'])
        html=food_panel({'groups':{'food':[]}},'en')
        self.assertIn('This does not mean it is safe',html)
        self.assertNotIn(PNG['juice'],html)

    def test_component_particle_arrivals_keep_amount_readable(self):
        r=fixture('excedrin')
        active=[i for i in r['products'][0]['ingredients'] if i['active']]
        html=ingredient_stage(active,'en')
        self.assertIn('3 active ingredients',html)
        self.assertEqual(html.count('class="ml-card-particle"'),3)
        self.assertEqual(html.count('class="ml-ingredient-value"'),3)
        self.assertIn(' / 1 unit</small>',html)
        self.assertIn('aria-hidden="true"',html)
        css=(ROOT/'medilens_quick.css').read_text()
        self.assertIn('@keyframes ml-collect',css)
        self.assertIn('max-width:550px',css)
        self.assertIn('.ml-card-particle{display:none}',css)

    def test_explorer_distinguishes_known_and_unknown_strength(self):
        r = fixture('excedrin')
        active = [dict(i) for i in r['products'][0]['ingredients'] if i['active']]
        active[1]['quantity'] = {
            'numerator': {'value':'','unit':''}, 'denominator': {'value':'','unit':''}}
        html = ingredient_stage(active, 'en')
        self.assertIn('Strength shown 2/3', html)
        self.assertIn('Amount not disclosed', html)
        self.assertEqual(html.count('ml-orbit-index'), 3)
        self.assertEqual(html.count('ml-orbit-track'), 1)
        self.assertNotIn('ml-orbit-track', ingredient_stage([], 'en', active))

    def test_excipient_cards_preserve_strength_and_evidence_categories(self):
        record = fixture('mucinex-solution')
        product = record['products'][0]
        inactive = inactive_evidence(product, record['inactive_narrative'])
        listed = next(item for item in inactive if item['presence'] == 'listed')
        measured = {
            **listed, 'name': 'Listed <ingredient>',
            'quantity': {
                'numerator': {'value': '2.5', 'unit': 'mg'},
                'denominator': {'value': '1', 'unit': '1'},
            },
        }
        for lang, conditional, narrative in (
            ('en', 'Conditional label wording', 'Label text · substance ID not confirmed'),
            ('ko', '라벨의 조건부 표기', '라벨 문구 · 물질 ID 미확인'),
        ):
            with self.subTest(lang=lang):
                html = ingredient_stage([], lang, [*inactive, measured])
                self.assertEqual(html.count('<details class="ml-excipients">'), 1)
                self.assertIn('ml-excipient-entry--excipient', html)
                self.assertIn('ml-excipient-entry--narrative', html)
                self.assertIn('data:image/png;base64,' + PNG['excipient'], html)
                self.assertIn('data:image/png;base64,' + PNG['narrative'], html)
                self.assertIn(conditional, html)
                self.assertIn(narrative, html)
                self.assertIn('Listed &lt;ingredient&gt;', html)
                self.assertIn('2.5 mg / 1 unit', html)
                self.assertEqual(html.count('class="ml-excipient-legend"'), 1)
                self.assertIn('class="ml-excipient-amount">—</span>', html)
