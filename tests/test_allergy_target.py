"""Allergy summaries must preserve the target of the source instruction."""
import copy
import unittest

from medilens_label_briefs import summarize_label_card

SOURCE='https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=exact'


def card(text, category='precautions'):
    return {'id':category,'entries':[{'id':'entry-one','title':'Warnings',
                                    'sourceText':text,'text':text,'sourceUrl':SOURCE}]}


class AllergyTargetTests(unittest.TestCase):
    def test_exact_product_and_ingredients_remains_reviewed(self):
        for text in ('Do not use if you have ever had an allergic reaction to this product or any of its ingredients.',
                     'do not use if you have ever had an allergic reaction to this product or its ingredients.'):
            for language in ('en','ko'):
                with self.subTest(text=text,language=language):
                    data=card(text); before=copy.deepcopy(data)
                    points=summarize_label_card(data,language)['points']
                    self.assertEqual(points[0]['kind'],'reviewed-summary')
                    self.assertEqual(points[0]['sourceText'],text)
                    self.assertEqual(points[0]['sourceUrl'],SOURCE)
                    self.assertEqual(data,before)

    def test_other_unspecified_and_complex_targets_fall_back_to_source(self):
        texts=(
            'Do not use if you have ever had an allergic reaction to penicillin.',
            'Do not use if you have ever had an allergic reaction.',
            'Do not use if you have ever had an allergic reaction to this product.',
            'Do not use if you have ever had an allergic reaction to penicillin. This product is a tablet.',
            'Do not use if you have ever had an allergic reaction to this product or any of its ingredients unless your doctor permits it.',
            'Do not use if you have ever had an allergic reaction to penicillin or its ingredients.',
        )
        for category in ('precautions','interactions'):
            for language in ('en','ko'):
                for text in texts:
                    with self.subTest(category=category,language=language,text=text):
                        result=summarize_label_card(card(text,category),language)
                        self.assertTrue(result['points'])
                        self.assertFalse(any(point['kind']=='reviewed-summary' for point in result['points']))
                        self.assertTrue(all(point['sourceText']==text for point in result['points']))
                        self.assertTrue(all(point['sourceUrl']==SOURCE for point in result['points']))
                        self.assertTrue(all(point['sourceEntryId']=='entry-one' for point in result['points']))


if __name__=='__main__':
    unittest.main()
