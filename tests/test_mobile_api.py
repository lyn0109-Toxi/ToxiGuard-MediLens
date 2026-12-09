import io
from unittest import TestCase, mock

from mfds_mobile import api
from mfds_mobile import transport


class MobileAdapterTests(TestCase):
    def test_snapshot_search_preserves_dated_metadata_and_active_alias(self):
        result = {'products': [], 'page': 1, 'hasMore': False, 'snapshot': {'asOf': '2026-12-07'}}
        with mock.patch.object(api, 'search_page', return_value=result) as source:
            self.assertEqual(api.search(' 철 ', name_type='active'), result)
        self.assertEqual(source.call_args.args[0], {
            'query': '철', 'nameType': 'generic', 'page': 1, 'product': '', 'source': 'snapshot',
        })

    def test_invalid_searches_never_reach_source(self):
        with mock.patch.object(api, 'search_page') as source:
            for kwargs in ({'query': ''}, {'query': '!!'}, {'query': 'A', 'name_type': 'brand'},
                           {'query': '약', 'page': True}, {'query': '약', 'source': 'unknown'},
                           {'query': '약', 'product': '타이레놀'},
                           {'query': '약', 'source': 'live', 'name_type': 'active', 'page': 1000}):
                with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                    api.search(**kwargs)
        source.assert_not_called()

    def test_scan_parses_gtin_gs1_and_official_item_without_visiting_url(self):
        for value in ('8806789000208', '08806789000208', ']d2010880678900020817261231',
                      '(01)08806789000208(17)261231', 'https://id.gs1.org/01/08806789000208/21/LOT'):
            with self.subTest(value=value):
                self.assertEqual(api.parse_scan(value), {'kind': 'barcode', 'gtin': '08806789000208'})
        self.assertEqual(api.parse_scan('https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092'),
                         {'kind': 'item', 'id': '202106092'})

    def test_scan_rejects_bad_checksums_ambiguous_items_and_nonofficial_item_links(self):
        for value in ('8806789000209', '00000000000000', '202106092',
                      'https://nedrug.mfds.go.kr.evil.example/pbp/CCBBB01/getItemDetail?itemSeq=202106092',
                      'http://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092',
                      'https://user@nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092',
                      'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092&itemSeq=202007585',
                      'https://example.com/01/08806789000209', None, 'x' * 2049):
            with self.subTest(value=value):
                self.assertIsNone(api.parse_scan(value))

    def test_barcode_matches_requires_current_official_verification(self):
        row = {'ITEM_SEQ': '202106092', 'ITEM_NAME': '타이레놀정500밀리그람', 'ENTP_NAME': '회사'}
        with mock.patch.object(api, 'search_barcode', return_value=[row]) as source:
            self.assertEqual(api.barcode_matches('8806789000208')[0]['id'], row['ITEM_SEQ'])
        source.assert_called_once_with('08806789000208')

    def test_mac_transport_keeps_tls_validation_and_explicit_cert_configuration(self):
        with mock.patch.object(transport.sys, 'platform', 'darwin'), \
                mock.patch.object(transport.Path, 'is_file', return_value=True), \
                mock.patch.object(transport.ssl, 'create_default_context') as tls, \
                mock.patch.object(transport, 'HTTPSHandler') as handler, \
                mock.patch.object(transport, '_build_opener') as opener, \
                mock.patch.dict(transport.os.environ, {'SSL_CERT_FILE': '', 'SSL_CERT_DIR': ''}):
            transport.build_opener('redirect-handler')
            tls.assert_called_once_with(cafile='/etc/ssl/cert.pem')
            handler.assert_called_once_with(context=tls.return_value)
            opener.assert_called_once_with('redirect-handler', handler.return_value)
            with mock.patch.dict(transport.os.environ, {'SSL_CERT_FILE': '/chosen/cert.pem'}):
                transport.build_opener('other-handler')
            self.assertEqual(tls.call_count, 1)
            self.assertEqual(opener.call_args, mock.call('other-handler'))

    def test_photo_can_decode_an_official_mfds_qr(self):
        import zxingcpp
        from PIL import Image

        url = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092'
        barcode = zxingcpp.create_barcode(url, zxingcpp.BarcodeFormat.QRCode)
        rendered = zxingcpp.write_barcode_to_image(barcode, scale=5)
        stream = io.BytesIO()
        Image.fromarray(rendered).save(stream, format='PNG')
        self.assertEqual(api.scan_photo(stream.getvalue()), {'kind': 'item', 'id': '202106092'})
