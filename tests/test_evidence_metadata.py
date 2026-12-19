import ast
import html
from pathlib import Path
import unittest


source = (Path(__file__).resolve().parents[1] / "label_safety_ui.py").read_text()
tree = ast.parse(source)
functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in {"tr", "evidence"}]
scope = {"h": html.escape}
exec(compile(ast.Module(body=functions, type_ignores=[]), "<ui functions>", "exec"), scope)
evidence = scope["evidence"]


class EvidenceMetadataTest(unittest.TestCase):
    def entry(self):
        return {"kind": "food", "title": "Food", "text": "Only <source> & original",
                "source": 'https://example.org/?a=1&b="2"'}

    def test_missing_fields_are_unknown_in_both_languages(self):
        for lang, labels in (
            ("ko", ["LOINC 코드: 미확인", "섹션 날짜: 미확인", "SPL 버전: 미확인", "레이블 날짜: 미확인", "조회일: 미확인"]),
            ("en", ["LOINC code: Not available", "Section date: Not available", "SPL version: Not available", "Label date: Not available", "Retrieved: Not available"]),
        ):
            with self.subTest(lang=lang):
                result = evidence(self.entry(), lang)
                for label in labels:
                    self.assertIn(label, result)
                self.assertIn("Only &lt;source&gt; &amp; original", result)
                self.assertIn('href="https://example.org/?a=1&amp;b=&quot;2&quot;"', result)

    def test_provided_fields_and_source_text_are_preserved(self):
        entry = self.entry()
        entry.update(code="1234-5", effective_date="2025-03-02", version="7",
                     label_date="2025-04-01", retrieved="2026-12-18")
        original = entry.copy()
        for lang in ("ko", "en"):
            result = evidence(entry, lang)
            for value in ("1234-5", "2025-03-02", "7", "2025-04-01", "2026-12-18"):
                self.assertIn(value, result)
            self.assertNotIn("Not available", result)
            self.assertNotIn("미확인", result)
        self.assertEqual(entry, original)


if __name__ == "__main__":
    unittest.main()
