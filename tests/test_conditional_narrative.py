"""Focused checks for conditional narrative near the composition map."""
import ast
from pathlib import Path
import re
import unittest
from unittest.mock import MagicMock


PATH = Path(__file__).resolve().parents[1] / 'composition_ui.py'


def load_helper(fake):
    tree = ast.parse(PATH.read_text(encoding='utf-8'))
    node = next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='render_conditional_narrative')
    scope = {'st':fake, 're':re}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(PATH),'exec'),scope)
    return scope[node.name]


class ConditionalNarrativeTests(unittest.TestCase):
    def test_sections_preserved_in_both_languages_and_source_linked(self):
        source='https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=selected'
        sections=[{'title':'Inactive ingredients','text':'May contain titanium dioxide, iron oxides. Next sentence.'},
                  {'title':'Other label wording','text':'Color (optional; if present): red <script>alert(1)</script>.'},
                  {'title':'Not conditional','text':'Water, sugar.'},
                  {'title':'Third','text':'It might also contain (milk; soya).'}]
        for lang in ('ko','en'):
            with self.subTest(lang=lang):
                fake=MagicMock()
                load_helper(fake)({'inactive_narrative':sections},source,lang)
                texts=[c.args[0] for c in fake.text.call_args_list]
                self.assertEqual(texts,[sections[0]['title'],sections[0]['text'],sections[1]['title'],sections[1]['text'],sections[3]['title'],sections[3]['text']])
                warning=fake.warning.call_args.args[0]
                for term in (('조건의 범위','제품·제형','구조화된','별도') if lang=='ko' else ('scope','product and formulation','structured','separately')):
                    self.assertIn(term, warning)
                self.assertEqual(fake.link_button.call_args.args[1],source)
                fake.markdown.assert_not_called()
                fake.html.assert_not_called()

    def test_absent_conditional_and_malformed_inputs_do_not_render(self):
        for record in (None,{}, {'inactive_narrative':None}, {'inactive_narrative':'optional'},
                       {'inactive_narrative':[None,{}, {'text':None}, {'text':'Water and sugar.'}]}):
            with self.subTest(record=record):
                fake=MagicMock(); load_helper(fake)(record,'https://example.test','en')
                fake.warning.assert_not_called(); fake.text.assert_not_called(); fake.link_button.assert_not_called()

    def test_missing_source_never_invents_a_link(self):
        fake=MagicMock(); load_helper(fake)({'inactive_narrative':[{'text':'May contain milk.'}]},None,'en')
        fake.warning.assert_called_once(); fake.link_button.assert_not_called()
        self.assertIn('unavailable',fake.caption.call_args.args[0])

    def test_conditional_cues_after_sentence_and_in_parentheses(self):
        for text in ('Water. MAY CONTAIN iron oxides, titanium dioxide.',
                     'This formulation does not contain milk; other products may contain milk.',
                     'Water. It might also contain (milk; soya).',
                     'Water; pigment (if present).', 'Water; optional coloring.'):
            with self.subTest(text=text):
                fake=MagicMock(); load_helper(fake)({'inactive_narrative':[{'text':text}]},'https://example.test','en')
                fake.warning.assert_called_once()
                self.assertEqual(fake.text.call_args.args[0],text)

    def test_helper_called_immediately_after_map(self):
        tree=ast.parse(PATH.read_text(encoding='utf-8'))
        found=[]
        for node in ast.walk(tree):
            body=getattr(node,'body',None)
            if not isinstance(body,list): continue
            for first,second in zip(body,body[1:]):
                if not (isinstance(first,ast.Expr) and isinstance(first.value,ast.Call) and isinstance(first.value.func,ast.Name)): continue
                if first.value.func.id=='render_map' and isinstance(second,ast.Expr) and isinstance(second.value,ast.Call) and isinstance(second.value.func,ast.Name):
                    found.append((second.value.func.id,[a.id for a in second.value.args]))
        self.assertEqual(found,[('render_conditional_narrative',['record','source','lang'])])


if __name__=='__main__':
    unittest.main()
