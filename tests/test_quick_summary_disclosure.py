import ast
from html import escape
from pathlib import Path
import re
import unittest


def extract(path, names, scope):
    tree = ast.parse((Path(__file__).resolve().parents[1] / path).read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), path, "exec"), scope)


def build():
    scope = {"re": re, "h": escape}
    extract("label_safety.py", {"summary"}, scope)
    extract("label_safety_ui.py", {"tr", "evidence"}, scope)
    extract("medilens_quick.py", {"words", "_safety_group"}, scope)
    return scope


def entry(text):
    return {"kind": "stop_use", "text": text, "source": "https://example.org/?a=1&b=2", "code": "50566-9"}


class TestQuickSummaryDisclosure(unittest.TestCase):
    def test_recognized_and_unmatched_warn_and_preserve_full_sources(self):
        known = entry("stop use and ask a doctor if nervousness, dizziness, or sleeplessness occur")
        unknown = entry('stop if new symptom <script>alert("x")</script>')
        for lang in ("ko", "en"):
            with self.subTest(lang=lang):
                result = build()["_safety_group"]({"groups": {"stop_use": [known, unknown]}}, "stop_use", lang)
                self.assertIn("위 표시 내용에 포함되지 않은 문구가 있을 수 있습니다" if lang == "ko" else
                              "Some wording may not be included", result)
                self.assertIn("&lt;script&gt;", result)
                self.assertNotIn("<script>", result)
                self.assertEqual(result.count("https://example.org/?a=1&amp;b=2"), 2)
                self.assertIn("<details>", result)

    def test_single_recognized_has_no_omission_notice(self):
        model = {"groups": {"stop_use": [entry("nervousness, dizziness, or sleeplessness occur")]}}
        result = build()["_safety_group"](model, "stop_use", "en")
        self.assertNotIn("Some wording may not be included", result)
        self.assertIn("Stop use and ask a doctor", result)

    def test_generic_only_retains_original(self):
        model = {"groups": {"stop_use": [entry("Unmatched wording for this fictional label.")]}}
        result = build()["_safety_group"](model, "stop_use", "en")
        self.assertIn('Unmatched wording for this fictional label.', result)
        self.assertNotIn("Some wording may not be included", result)

    def test_multiple_unmatched_or_single_long_requires_review(self):
        for texts in (["first unmatched", "second unmatched"], ["long " * 60]):
            for lang in ("ko", "en"):
                with self.subTest(texts=texts, lang=lang):
                    model = {"groups": {"stop_use": [entry(text) for text in texts]}}
                    result = build()["_safety_group"](model, "stop_use", lang)
                    self.assertIn("위 표시 내용에 포함되지 않은" if lang == "ko" else
                                  "Some wording may not be included", result)
                    for text in texts:
                        self.assertIn(text, result)

    def test_future_more_than_three_distinct_summaries(self):
        scope = build()
        scope["summary"] = lambda x, lang: x["text"] or "fallback"
        entries = [entry(f"summary {i}") for i in range(4)]
        result = scope["_safety_group"]({"groups": {"stop_use": entries}}, "stop_use", "en")
        self.assertIn("Some wording may not be included", result)
        self.assertNotIn("<li>summary 3</li>", result)
        self.assertIn("summary 3", result)


if __name__ == "__main__":
    unittest.main()
