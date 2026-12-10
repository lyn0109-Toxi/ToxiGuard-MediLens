"""Learning rewards remain deterministic, independent and recoverable."""
import copy
import json
import unittest
from urllib.parse import urlsplit

from medilens_adventure import (
    CODEX, DISTRICTS, EVENTS, adventure_summary, district_events,
    empty_adventure, resolve_event, restore_adventure,
)


class AdventureModelTests(unittest.TestCase):
    def test_every_event_is_open_and_has_one_distinct_card(self):
        self.assertEqual(len(DISTRICTS), 6)
        self.assertGreaterEqual(len(CODEX), 18)
        self.assertGreaterEqual(len(EVENTS), 18)
        cards = {card["id"] for card in CODEX}
        self.assertEqual(len(cards), len(CODEX))
        self.assertEqual(len({event["id"] for event in EVENTS}), len(EVENTS))
        self.assertEqual({card_id for event in EVENTS for card_id in event["codexIds"]}, cards)
        for district in DISTRICTS:
            self.assertEqual(len(district_events(district["id"])), 3)
        self.assertEqual(district_events("unknown"), ())
        for event in EVENTS:
            self.assertIn(event["correctId"], {choice["id"] for choice in event["choices"]})
            self.assertLessEqual(len(event["choices"]), 3)
            self.assertGreaterEqual(len(event["choices"]), 2)
            self.assertNotIn("locked", event)
            self.assertNotIn("date", event)

    def test_complete_every_event_once_gives_all_cards_without_wallet_data(self):
        progress = empty_adventure()
        for event in EVENTS:
            progress = resolve_event(progress, event["id"], event["correctId"])
        summary = adventure_summary(progress)
        self.assertEqual(summary["completedEvents"], len(EVENTS))
        self.assertEqual(summary["unlockedCards"], len(CODEX))
        self.assertEqual(summary["stars"], len(EVENTS))
        self.assertEqual(set(progress), {"version", "completedEventIds", "unlockedCodexIds"})
        self.assertTrue(all(value == {"completed": 3, "total": 3} for value in summary["districts"].values()))

    def test_repeating_event_never_multiplies_rewards(self):
        event = EVENTS[-1]
        progress = resolve_event(empty_adventure(), event["id"], event["correctId"])
        original = copy.deepcopy(progress)
        for _ in range(10):
            progress = resolve_event(progress, event["id"], event["correctId"])
        self.assertEqual(progress, original)

    def test_wrong_or_invalid_answer_keeps_existing_progress(self):
        first, second = EVENTS[:2]
        saved = resolve_event(empty_adventure(), first["id"], first["correctId"])
        original = copy.deepcopy(saved)
        wrong = next(choice["id"] for choice in second["choices"] if choice["id"] != second["correctId"])
        for event_id, answer in ((second["id"], wrong), (second["id"], "invented"), ("unknown", "any"), ([], {}), (None, None)):
            self.assertEqual(resolve_event(saved, event_id, answer), original)
        self.assertEqual(saved, original)

    def test_resolving_is_pure_and_nested_lists_do_not_alias(self):
        saved = empty_adventure()
        event = EVENTS[0]
        result = resolve_event(saved, event["id"], event["correctId"])
        result["unlockedCodexIds"].clear()
        self.assertEqual(saved, empty_adventure())
        self.assertIsNot(saved, result)

    def test_valid_roundtrip_and_partial_backup_recover_rewards(self):
        saved = empty_adventure()
        for event in (EVENTS[8], EVENTS[0], EVENTS[-1]):
            saved = resolve_event(saved, event["id"], event["correctId"])
        self.assertEqual(restore_adventure(json.dumps(saved)), saved)
        partial = {"version": 1, "completedEventIds": saved["completedEventIds"]}
        self.assertEqual(set(restore_adventure(partial)["unlockedCodexIds"]), set(saved["unlockedCodexIds"]))

    def test_untrusted_backup_drops_unknown_and_sensitive_properties(self):
        raw = {"version": 1, "completedEventIds": ["camp-name", {}, "unknown", "camp-name"],
               "unlockedCodexIds": ["product-name", False, "unknown", "product-name"],
               "patient": {"name": "should-not-retain"}, "wallet": {"medicines": ["x"]}, "stars": 999}
        self.assertEqual(restore_adventure(raw), resolve_event(empty_adventure(), "camp-name", "read-details"))
        self.assertIn("patient", raw)

    def test_malformed_backup_is_safe_and_defaults_are_independent(self):
        for raw in (None, [], "{", '"x"', {"version": True}, {"version": 2}, {"version": "1"}, "x" * 100_001, '[' * 1100):
            self.assertEqual(restore_adventure(raw), empty_adventure())
        self.assertEqual(restore_adventure({"version": 1, "completedEventIds": {}, "unlockedCodexIds": "x"}), empty_adventure())
        value = empty_adventure()
        value["completedEventIds"].append("camp-name")
        self.assertEqual(empty_adventure()["completedEventIds"], [])

    def test_bilingual_content_and_official_sources_are_complete(self):
        for item in (*CODEX, *EVENTS):
            for field in (("title", "summary", "detail") if "summary" in item else ("title", "prompt", "explanation")):
                self.assertTrue(item[field]["ko"].strip())
                self.assertTrue(item[field]["en"].strip())
            source = urlsplit(item["sourceUrl"])
            self.assertEqual(source.scheme, "https")
            self.assertIn(source.hostname, {"www.fda.gov", "dailymed.nlm.nih.gov", "medlineplus.gov", "www.niaaa.nih.gov"})
        self.assertEqual(adventure_summary(None)["completedEvents"], 0)


if __name__ == "__main__":
    unittest.main()
