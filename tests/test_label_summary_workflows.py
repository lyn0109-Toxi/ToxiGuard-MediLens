"""Selected summaries and their exact source navigation execute in real JS."""
from copy import deepcopy
from unittest import TestCase

from medilens_label_graphics import build_label_graphics_html
from test_medilens_label_graphics import Document, execute, product


class LabelSummaryWorkflowTests(TestCase):
    def test_clicking_each_topic_shows_its_own_highlights_without_opening_originals(self):
        source = product()
        before = deepcopy(source)
        html = build_label_graphics_html(source, 'ko')
        cards = Document(html).data['cards']
        snapshots = execute(html, [{'select': index} for index in range(1, len(cards))])
        for card, snapshot in zip(cards, snapshots):
            with self.subTest(topic=card['id']):
                self.assertTrue(card['brief']['points'])
                self.assertLessEqual(len(card['brief']['points']), 3)
                self.assertEqual(snapshot['selected'], [card['id']])
                self.assertEqual(len(snapshot['keypoints']), 1)
                for point in card['brief']['points']:
                    self.assertIn(point['title'], snapshot['detailVisible'])
                    self.assertIn(point['text'], snapshot['detailVisible'])
                    if isinstance(point.get('context'), str) and point['context']:
                        self.assertIn(point['context'], snapshot['detailVisible'])
                self.assertTrue(all(not node['open'] for node in snapshot['disclosures']))
                self.assertFalse(snapshot['sourcePickerVisible'])
        self.assertEqual(source, before)

    def test_each_highlight_button_opens_the_matching_full_source_and_retains_the_official_link(self):
        html = build_label_graphics_html(product(), 'en')
        cards = Document(html).data['cards']
        for index, card in enumerate(cards):
            for number, point in enumerate(card['brief']['points']):
                with self.subTest(topic=card['id'], point=number):
                    selected, opened = execute(html, [{'select': index}, {'pointSource': number}])[1:]
                    expected = next(i for i, entry in enumerate(card['entries']) if entry['id'] == point['sourceEntryId'])
                    self.assertEqual(opened['sourceValue'], str(expected))
                    self.assertEqual(opened['originals'], [card['entries'][expected]['text']])
                    self.assertIn(card['entries'][expected]['text'], opened['detailVisible'])
                    self.assertTrue(opened['sourcePickerVisible'])
                    states = {node['id']: node['open'] for node in opened['disclosures']}
                    self.assertTrue(states['source-details'])
                    self.assertTrue(states['source-disclosure'])
                    self.assertEqual(opened['focusId'], 'source-disclosure')
                    self.assertTrue(any(link['href'] == point['sourceUrl'] for link in opened['links']))
                    self.assertFalse(selected['sourcePickerVisible'])

    def test_motion_disabled_and_keyboard_selection_preserve_summary_content(self):
        html = build_label_graphics_html(product(), 'ko', False)
        selected, paused = execute(html, [{'select': 2}, 'motion'])[1:]
        self.assertFalse(selected['playing'])
        self.assertEqual(selected['keypoints'], paused['keypoints'])
        keyboard = execute(html, [{'key': 'ArrowDown'}], narrow=True)[1]
        self.assertEqual(keyboard['selected'], ['do_not_use'])
        self.assertEqual(keyboard['focus'], 'do_not_use')
        self.assertTrue(keyboard['keypoints'])

    def test_empty_label_does_not_create_summarized_safety_or_source_buttons(self):
        html = build_label_graphics_html({}, 'ko')
        data = Document(html).data
        result = execute(html)[0]
        self.assertFalse(data['cards'][0]['brief']['available'])
        self.assertEqual(result['keypoints'], [])
        self.assertEqual(result['links'], [])
        self.assertIn('주의할 점이 없다는 뜻은 아니며', result['detailVisible'])

    def test_older_korean_saved_note_is_distinguished_from_a_literal_original(self):
        source = product()
        source['market'] = 'KR'
        source['boxedWarnings'] = []
        source['summaries'] = [source['summaries'][-1]]
        source['summaries'][0].pop('sourceText', None)
        html = build_label_graphics_html(source, 'ko')
        data = Document(html).data
        self.assertFalse(data['cards'][0]['entries'][0]['sourceIsOriginal'])
        selected, opened = execute(html, [{'pointSource': 0}])
        self.assertIn('저장된 안내 기준', selected['detailVisible'])
        self.assertIn('정확한 허가 원문은 공식 링크', opened['detailVisible'])
        self.assertIn('저장된 안내 펼치기', opened['detailVisible'])
        self.assertEqual(opened['originals'], [source['summaries'][0]['text']['ko']])

    def test_current_korean_evidence_opens_the_literal_paragraph_not_its_short_takeaway(self):
        source = product()
        source['market'] = 'KR'
        source['boxedWarnings'] = []
        row = source['summaries'][-1]
        original = '특정 환자군에 해당하는 경우 사용 전 의료진과 상의해야 합니다. 원문에 기재된 예외와 조건을 함께 확인합니다.'
        row.update(text={'ko': '기존 짧은 안내', 'en': 'A short reviewed takeaway'}, sourceText=original)
        source['summaries'] = [row]
        html = build_label_graphics_html(source, 'ko')
        data = Document(html).data
        self.assertTrue(data['cards'][0]['entries'][0]['sourceIsOriginal'])
        opened = execute(html, [{'pointSource': 0}])[-1]
        self.assertEqual(opened['originals'], [original])
        self.assertIn(original, opened['detailVisible'])
