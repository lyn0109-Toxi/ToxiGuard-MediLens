import io
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
import zxingcpp as z
from PIL import Image
from streamlit.testing.v1 import AppTest

from composition import SourceError, parse_spl
from package_scan import barcode_ndcs, manual_ndc, package_matches, scan_photo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = '82725-1202-1'
DIGITS = '382725120219'
GS1 = '(01)00'+DIGITS


def generated(format, value, image_format='PNG', **kwargs):
    barcode = z.create_barcode(value, format, **kwargs)
    image = Image.fromarray(z.write_barcode_to_image(barcode, scale=4))
    out = io.BytesIO()
    image.save(out, format=image_format)
    return out.getvalue()


def registry_url_response(record, value):
    def reply(url):
        requested = parse_qs(urlsplit(url).query)['ndc'][0]
        return json.dumps({'data': [{'setid': record['setid']}] if requested == value else [],
                           'metadata': {'total_elements': '1' if requested == value else '0'}}).encode()
    return reply


class PackageTests(TestCase):
    def setUp(self):
        self.record = parse_spl((ROOT/'tests/fixtures/fexofenadine.xml').read_bytes())

    def test_manual_and_gtin_checks(self):
        self.assertEqual(manual_ndc(PACKAGE), (PACKAGE,))
        self.assertIn(PACKAGE, manual_ndc('82725-1202-01'))
        with self.assertRaises(ValueError):
            manual_ndc('8272512021')
        self.assertIn(PACKAGE, barcode_ndcs(DIGITS, 'UPCA'))
        self.assertIn(PACKAGE, barcode_ndcs(GS1, 'DataMatrix', ']d2'))
        for invalid in [(DIGITS[:-1]+'8', 'UPCA', ''), (GS1, 'QRCode', ']Q3'),
                        (GS1, 'DataMatrix', ']d1'), ('9780201379624','EAN13','')]:
            self.assertFalse(barcode_ndcs(*invalid))

    def test_real_decoder_fixtures(self):
        self.assertIn(PACKAGE, scan_photo(generated(z.UPCA, DIGITS)))
        self.assertIn(PACKAGE, scan_photo(generated(z.DataMatrix, GS1, gs1=True)))
        for bad in [generated(z.QRCode, 'https://example.com/'), b'x', b'x' * (8 * 1024**2 + 1)]:
            with self.assertRaises(ValueError):
                scan_photo(bad)

    def test_daily_med_package_exact_not_product_or_similar(self):
        for code, expected in [(PACKAGE, 1), ('82725-1202-8', 0)]:
            with patch('package_scan.fetch', side_effect=registry_url_response(self.record, code)):
                self.assertEqual(len(package_matches((code,), lambda _: self.record)), expected)
        with patch('package_scan.fetch', return_value=b'{"data":[],"metadata":{"total_elements":2}}'):
            with self.assertRaises(SourceError):
                package_matches((PACKAGE,), lambda _: self.record)

    def test_camera_end_to_end_requires_confirmation_and_clears_stale_result(self):
        app = AppTest.from_file(str(ROOT/'app.py')).run()
        app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
        app.radio(key='composition_country').set_value('US').run()
        app.radio(key='ml_search_mode').set_value('scan').run()
        app.camera_input(key='ml_package_camera').set_value(('pack.jpg', generated(z.UPCA, DIGITS, 'JPEG'), 'image/jpeg')).run()
        with patch('composition_ui.label',return_value=self.record), patch('package_scan.fetch',side_effect=registry_url_response(self.record,PACKAGE)):
            app.button(key='ml_scan_submit').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(any('<div class="ml-quick-grid">' in m.value for m in app.markdown))
        app.selectbox(key='ml_scan_pick_1').select(0).run()
        self.assertFalse(app.exception)
        card = next(m.value for m in app.markdown if '<div class="ml-quick-grid">' in m.value)
        self.assertIn('Ingredients &amp; strength',card)
        self.assertIn('not to take it with fruit juices',card)
        self.assertIn('does not mean there are no side effects',card)
        app.camera_input(key='ml_package_camera').set_value(('other.jpg', b'bad', 'image/jpeg')).run()
        self.assertFalse(any('<div class="ml-quick-grid">' in m.value for m in app.markdown))

    def test_language_preserves_search_mode_and_no_foreign_sample(self):
        app = AppTest.from_file(str(ROOT/'app.py')).run()
        app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
        app.radio(key='composition_country').set_value('US').run()
        app.radio(key='ml_search_mode').set_value('scan').run()
        app.segmented_control(key='medilens_language').set_value('ko').run()
        self.assertFalse(app.exception)
        self.assertEqual('scan',app.radio(key='ml_search_mode').value)
        app.radio(key='composition_country').set_value('KR').run()
        self.assertFalse(app.camera_input)
        self.assertTrue(any('MFDS' in x.value for x in app.info))
