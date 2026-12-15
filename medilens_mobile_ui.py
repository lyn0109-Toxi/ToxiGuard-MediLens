"""Mobile feature workspace for the deployed Streamlit application."""
from base64 import b64encode
import copy
from datetime import datetime
from functools import lru_cache
import hashlib
from html import escape
import json
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import streamlit as st

from medilens_identity import APP_NAME

from medilens_storage import empty_wallet, mark_dirty, render_storage, valid_wallet
from medilens_wallet import daily_care, local, product_key, save_product
from medilens_graphics import heading_html, search_heading_html, stats_html, tile_html, amount_glance_html
from mfds_mobile import MFDSUnavailable, barcode_matches, get_product, parse_scan, scan_photo, search

ROOT = Path(__file__).parent
ART = ROOT / 'assets' / 'mobile'


@lru_cache(maxsize=32)
def image_uri(path):
    return 'data:image/png;base64,' + b64encode(Path(path).read_bytes()).decode('ascii')


def source_link(label, url):
    if isinstance(url, str) and urlsplit(url).scheme == 'https' and urlsplit(url).hostname:
        st.link_button(label, url, icon=':material/open_in_new:')


@st.cache_data(ttl=300, show_spinner=False)
def find_products(query, name_type, page, source):
    # The public website uses public records. Credentials are never sent to clients.
    return search(query, name_type=name_type, page=page, source=source, service_key='')


@st.cache_data(ttl=300, show_spinner=False)
def load_product(code):
    return get_product(code, service_key='')


def _open_product(product, saved=False):
    st.session_state['ml_mobile_product'] = copy.deepcopy(product)
    st.session_state['ml_mobile_saved'] = saved
    st.session_state['ml_mobile_requested_view'] = 'search'
    if product.get('market') in ('KR', 'US'):
        st.session_state['ml_mobile_requested_market'] = product['market']
    anchor = st.session_state.get('ml_pharmacy_compare_anchor')
    if anchor and anchor != product_key(product):
        from pharmacy_ui import _key
        key = _key(product)
        st.session_state[f'ml_pharmacy_feature_{key}'] = 'compare'
        st.session_state[f'ml_compare_saved_{key}'] = anchor
        st.session_state.pop('ml_pharmacy_compare_anchor', None)


def _load(code, lang):
    st.session_state.pop('ml_mobile_product', None)
    try:
        with st.spinner('현재 허가자료 조회 중…' if lang == 'ko' else 'Reading current official label…'):
            product = load_product(code)
        if not product:
            raise MFDSUnavailable('No exact product')
        _open_product(product)
        st.rerun()
    except (MFDSUnavailable, ValueError):
        st.error('이 품목의 현재 허가자료를 확인하지 못했습니다. 원문에서 확인하거나 다시 시도하세요.' if lang == 'ko'
                 else 'The current label for this exact product is unavailable. Check the original record or retry.')
        source_link('MFDS 원문' if lang == 'ko' else 'Original MFDS record',
                    'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=' + code)


def _scan(lang):
    tr = lambda k, e: k if lang == 'ko' else e
    st.info(tr('한국 의약품 포장의 바코드·GS1·식약처 품목 QR을 확인합니다. 제품명·알약 사진 인식 기능은 아닙니다.',
               'Check Korean package barcodes, GS1 codes or MFDS product QR codes. This does not identify pills or read product names from photos.'))
    method = st.radio(tr('코드 입력 방식', 'Code input'), ['manual', 'camera', 'photo'], horizontal=True,
                      format_func=lambda x: {'manual': tr('숫자·QR 입력', 'Enter code / QR'), 'camera': tr('카메라', 'Camera'), 'photo': tr('사진', 'Photo')}[x], key='ml_mobile_scan_method')
    code, picture = '', None
    if method == 'manual':
        code = st.text_input(tr('바코드 숫자 또는 식약처 QR 주소', 'Barcode digits or MFDS QR address'), max_chars=2048, key='ml_mobile_code')
    else:
        st.caption(tr('개인정보가 없는 포장만 촬영하세요. 웹에서는 사진을 앱 서버로 보내 바코드만 판독하며 파일로 보관하지 않습니다.',
                      'Use package photos without personal information. The web app sends the image to its server for barcode reading and does not save an image file.'))
        if method == 'camera':
            picture = st.camera_input(tr('포장 코드 촬영', 'Photograph package code'), key='ml_mobile_camera')
        else:
            picture = st.file_uploader(tr('포장 사진 선택', 'Choose package photo'), type=['png', 'jpg', 'jpeg', 'webp'], max_upload_size=8, key='ml_mobile_photo')
    signature = hashlib.sha256(picture.getvalue()).hexdigest() if picture else code.strip()
    if st.button(tr('코드 확인', 'Check code'), disabled=not bool(code.strip() or picture), type='primary', key='ml_mobile_scan_submit'):
        st.session_state.pop('ml_mobile_scan_results', None)
        st.session_state.pop('ml_mobile_product', None)
        try:
            with st.status(tr('코드 읽기', 'Reading code'), expanded=True) as status:
                parsed = scan_photo(picture.getvalue()) if picture else parse_scan(code)
                if not parsed:
                    raise ValueError('Unsupported code')
                st.write(tr('제품 확인', 'Checking exact product'))
                if parsed['kind'] == 'item':
                    rows = [{'id': parsed['id'], 'name': {'ko': parsed['id'], 'en': parsed['id']}, 'maker': 'MFDS'}]
                else:
                    rows = barcode_matches(parsed['gtin'])
                st.session_state['ml_mobile_scan_results'] = (signature, rows)
                status.update(label=tr('제품 확인 완료', 'Product check complete'), state='complete')
        except (ValueError, ImportError):
            st.warning(tr('지원하는 코드 한 개를 확인하지 못했습니다. 바코드 숫자를 다시 확인하거나 이름으로 검색하세요.',
                          'A single supported code could not be verified. Check the digits or search by name.'))
        except MFDSUnavailable:
            st.error(tr('공식 표준코드 조회에 연결하지 못했습니다. 다시 시도하세요.', 'Official standard-code lookup failed. Please retry.'))
    result = st.session_state.get('ml_mobile_scan_results')
    if result and result[0] == signature:
        rows = result[1]
        if not rows:
            st.warning(tr('정확히 일치하는 품목을 찾지 못했습니다.', 'No exact product match was found.'))
        for row in rows:
            st.write(local(row['name'], lang) + ' · ' + row.get('maker', '') + ' · ' + row['id'])
            if st.button(tr('이 품목 허가자료 열기', 'Open this product label'), key='ml_scan_open_' + row['id']):
                _load(row['id'], lang)


def _search(lang):
    tr = lambda k, e: k if lang == 'ko' else e
    market = st.segmented_control(tr('제품 국가', 'Product market'), ['US', 'KR'], default='US', required=True,
                                  format_func=lambda v: tr('한국 · 식약처', 'Korea · MFDS') if v == 'KR' else tr('미국 · DailyMed', 'United States · DailyMed'), key='ml_mobile_market')
    previous_market = st.session_state.get('ml_mobile_last_market')
    st.session_state['ml_mobile_last_market'] = market
    if previous_market and previous_market != market:
        product = st.session_state.get('ml_mobile_product')
        if product and product.get('market') in ('KR', 'US') and product['market'] != market:
            st.session_state.pop('ml_mobile_product', None)
            st.rerun()
    mode = st.segmented_control(tr('찾는 방법', 'Find medicine'), ['name', 'scan'], default='name', required=True,
                                format_func=lambda x: tr('이름·성분 검색', 'Name / ingredient') if x == 'name' else tr('포장 스캔', 'Package scan'), key='ml_mobile_mode')
    if market == 'US':
        _scan_us(lang) if mode == 'scan' else _search_us(lang)
        _examples(lang, 'US')
        return
    if mode == 'scan':
        _scan(lang)
    else:
        with st.form('ml_mobile_search_form'):
            query = st.text_input(tr('제품명·성분명·9자리 품목코드', 'Product, ingredient or 9-digit item code'),
                                  placeholder='Tylenol 500mg · 무수에탄올 · Hypromellose', max_chars=500, key='ml_mobile_query')
            kinds = {'all': tr('전체 검색', 'All'), 'active': tr('주성분', 'Active ingredient'), 'excipient': tr('첨가제', 'Excipient')}
            kind = st.segmented_control(tr('검색 범위', 'Search scope'), list(kinds), default='all', required=True, format_func=kinds.get, key='ml_mobile_kind')
            submitted = st.form_submit_button(tr('한국 의약품 찾기', 'Find Korean medicine'), type='primary', width='stretch')
        if submitted:
            st.session_state.pop('ml_mobile_results', None)
            st.session_state.pop('ml_mobile_product', None)
            if not query.strip():
                st.warning(tr('검색어를 입력하세요.', 'Enter a search term.'))
            else:
                st.session_state['ml_mobile_search'] = (query.strip(), kind)
                st.session_state['ml_mobile_pages'] = {'snapshot': 1, 'live': 1}
                st.rerun()
        request = st.session_state.get('ml_mobile_search')
        if request:
            lookup_source = st.radio(tr('검색 자료', 'Search data'), ['snapshot', 'live'], horizontal=True,
                                     format_func=lambda x: tr('공식 목록 · 빠른 검색', 'Official snapshot · fast') if x == 'snapshot' else tr('최신 공식 조회', 'Current official search'), key='ml_mobile_source')
            pages = st.session_state.setdefault('ml_mobile_pages', {'snapshot': 1, 'live': 1})
            page = pages[lookup_source]
            try:
                with st.spinner(tr('공식 품목 확인 중…', 'Checking official product records…')):
                    result = find_products(*request, page, lookup_source)
                metadata = result.get('snapshot') or {}
                if metadata:
                    st.caption(tr('목록 기준일: ', 'Snapshot date: ') + str(metadata.get('asOf', '')) + tr(' · 상세를 열 때 현재 허가자료를 확인합니다.', ' · Current label details are checked when you open a product.'))
                coverage = result.get('coverage') or {}
                if coverage.get('indexedOn'):
                    st.caption(tr('첨가제 목록 기준일: ', 'Excipient roster date: ') + str(coverage['indexedOn']))
                if coverage.get('sourceUnavailable') or coverage.get('productSourceUnavailable') or coverage.get('unverifiedCount'):
                    st.info(tr('일부 검색 자료를 확인하지 못했습니다. 전체 결과가 아닐 수 있으므로 품목 원문을 함께 확인하세요.',
                               'Some search records could not be verified. Results may be incomplete; check each product’s original record.'))
                if result.get('strengthCoverage'):
                    st.caption(tr('함량을 확인할 수 있는 품목만 표시합니다. 확인하지 못한 품목은 결과에서 빠질 수 있습니다.',
                                  'Only products with verifiable strengths are shown. Unverified products may be absent.'))
                rows = result.get('products', [])
                if not rows:
                    st.info(tr('이 페이지에서 일치하는 품목이 없습니다. 최신 공식 조회 또는 다른 검색어로 확인하세요.',
                               'No products on this page. Try current official search or another term.'))
                for row in rows:
                    with st.container(border=True):
                        st.markdown('**' + escape(local(row['name'], lang)) + '**')
                        st.caption(row.get('maker', '') + ' · ' + row['id'])
                        for field, title in [('matchedActiveNames', tr('일치 주성분: ', 'Matched active: ')), ('matchedExcipientNames', tr('일치 첨가제: ', 'Matched excipient: '))]:
                            if row.get(field):
                                st.write(title + ', '.join(row[field]))
                        if row.get('match') == 'related':
                            st.caption(tr('관련 염·수화물 · 성분명을 확인하세요.', 'Related salt / hydrate · verify the recorded name.'))
                        if st.button(tr('제품명·제조사 확인 후 열기', 'Confirm name & manufacturer, then open'), key='ml_mobile_open_' + row['id']):
                            _load(row['id'], lang)
                previous, middle, following = st.columns([1, 2, 1])
                if previous.button(tr('이전', 'Previous'), disabled=page <= 1, key='ml_mobile_prev'):
                    pages[lookup_source] -= 1
                    st.rerun()
                middle.caption(tr(f'{page} 페이지', f'Page {page}'))
                if following.button(tr('다음', 'Next'), disabled=not result.get('hasMore'), key='ml_mobile_next'):
                    pages[lookup_source] += 1
                    st.rerun()
            except (MFDSUnavailable, ValueError):
                st.warning(tr('이 조회를 완료하지 못했습니다. 검색어를 확인하거나 다른 자료를 선택하세요.',
                              'This search could not be completed. Check the term or choose another data source.'))
    _examples(lang, 'KR')


def _examples(lang, market):
    tr = lambda k, e: k if lang == 'ko' else e
    with st.expander(tr('저장된 모바일 예시', 'Saved mobile examples')):
        st.caption(tr('모바일 앱의 저장 예시입니다. 현재 공식 검색 결과와 구분합니다.', 'Saved mobile examples, separate from current official search results.'))
        samples = json.loads((ART / 'catalog.json').read_text())
        for sample in samples:
            if sample['market'] != market:
                continue
            if st.button(local(sample['name'], lang) + ' · ' + sample['market'], key='ml_mobile_example_' + sample['id']):
                _open_product({**sample, 'example': True})
                st.rerun()


@st.cache_data(ttl=300, show_spinner=False)
def find_us_products(query, page, scope):
    from medilens_us import search_products
    return search_products(query, page=page, scope=scope)


@st.cache_data(ttl=300, show_spinner=False)
def load_us_products(setid):
    from medilens_us import load_products
    return load_products(setid)


def _choose_us_product(products, lang, identity):
    tr = lambda k, e: k if lang == 'ko' else e
    if not products:
        st.warning(tr('이 레이블에서 제품별 성분·제형을 확인하지 못했습니다. 원문을 확인하세요.', 'Product-level composition and form could not be verified in this label. Check the source.'))
        return
    st.markdown('### ' + tr('제형·함량·NDC를 확인해요', 'Confirm form, strength & NDC'))
    options = {p['id']: p for p in products}
    def label(code):
        p = options[code]
        return ' · '.join(filter(None, [local(p['name'], lang), local(p['form'], lang), local(p['strength'], lang), p.get('ndc')]))
    selected = st.selectbox(tr('이 레이블의 정확한 제품', 'Exact product in this label'), list(options),
                            format_func=label, key='ml_us_product_choice_' + identity)
    product = options[selected]
    st.caption(tr('제품 단위로 구분합니다. 같은 이름이라도 제형·농도·NDC가 다르면 따로 확인하세요.', 'Each product is separate. Confirm its form, concentration and NDC even when names are similar.'))
    source_link(tr('선택한 미국 레이블 원문', 'Original selected U.S. label'), product['sourceUrl'])
    if st.button(tr('이 미국 제품 열기', 'Open this U.S. product'), type='primary', key='ml_us_confirm_' + identity):
        _open_product(product)
        st.rerun()


def _retry_us_brand(query):
    st.session_state['ml_us_search'] = (query, 'all')
    st.session_state['ml_us_kind'] = 'all'
    st.session_state['ml_us_page'] = 1
    for key in ('ml_us_label_products', 'ml_us_label_id', 'ml_mobile_product'):
        st.session_state.pop(key, None)


def _search_us(lang):
    from medilens_us import USUnavailable, UnsupportedProductStructure
    tr = lambda k, e: k if lang == 'ko' else e
    with st.form('ml_us_search_form'):
        query = st.text_input(tr('미국 제품명·주성분명', 'U.S. product or active ingredient'), placeholder='자디앙 / Jardiance · 메트포르민 / Metformin',
                              max_chars=500, key='ml_mobile_query')
        scopes = {'all': tr('제품·성분', 'Brand & ingredient'), 'active': tr('주성분', 'Active ingredient')}
        scope = st.segmented_control(tr('미국 검색 범위', 'U.S. search scope'), list(scopes), default='all', required=True,
                                     format_func=scopes.get, key='ml_us_kind')
        submitted = st.form_submit_button(tr('미국 의약품 찾기', 'Find U.S. medicine'), type='primary', width='stretch')
    st.caption(tr('한글·영문 이름으로 검색한 뒤 정확한 제형·함량을 선택하세요.',
                  'Search in Korean or English, then choose the exact form and strength.'))
    with st.expander(tr('DailyMed 검색 안내', 'About DailyMed search')):
        st.caption(tr('DailyMed 공개 SPL 레이블을 검색합니다. 미국 전체 허가·유통 목록을 뜻하지 않으며, 레이블 원문은 영어로 유지합니다.',
                      'Search public DailyMed SPL labels. Coverage is not a complete U.S. approval or marketed-product list. Original label text remains in English.'))
        st.caption(tr('미국 첨가제는 제품 상세에서 확인합니다. 확인된 한·영 검색명을 연결하며 제품 원문은 그대로 표시합니다.',
                      'Review U.S. excipients in the product record. Reviewed Korean/English search-name connections do not change original records.'))
    if submitted:
        for key in ('ml_us_label_products', 'ml_us_label_id', 'ml_mobile_product'):
            st.session_state.pop(key, None)
        if not query.strip():
            st.warning(tr('검색어를 입력하세요.', 'Enter a search term.'))
            st.session_state.pop('ml_us_search', None)
        else:
            st.session_state['ml_us_search'] = (query.strip(), scope)
            st.session_state['ml_us_page'] = 1
            st.rerun()
    request = st.session_state.get('ml_us_search')
    if request:
        page = st.session_state.setdefault('ml_us_page', 1)
        try:
            with st.spinner(tr('미국 공개 레이블 확인 중…', 'Searching public U.S. labels…')):
                result = find_us_products(request[0], page, request[1])
            meta = result.get('metadata', {})
            search_name = meta.get('searchName') or {}
            if search_name.get('changed'):
                st.info(tr('검색명 연결: ', 'Search name: ') + str(search_name['originalQuery']) + ' → ' + str(search_name['resolvedQuery']))
                with st.expander(tr('검색명 연결 근거', 'Search-name sources')):
                    for source in search_name.get('sources', []):
                        source_link(str(source['title']), source['url'])
            elif search_name.get('status') == 'scope-mismatch':
                st.info(tr('입력한 이름은 제품명입니다. 제품·성분 범위로 검색해 보세요.',
                           'This is a brand name. Search the brand-and-ingredient scope.'))
                st.button(tr('제품·성분 범위로 다시 검색', 'Search brands and ingredients'), key='ml_us_retry_brand',
                          on_click=_retry_us_brand, args=(request[0],))
            elif search_name.get('status') == 'ambiguous':
                st.warning(tr('이 이름에는 여러 영문 표기가 연결되어 있어 자동으로 바꾸지 않았습니다. 원문의 영문 이름으로 검색하세요.',
                              'This name has multiple English spellings. Enter the exact English source name.'))
            if meta.get('observedAt'):
                st.caption(tr('검색 자료 조회: ', 'Search retrieved: ') + meta['observedAt'])
            rows = result.get('products', [])
            if not rows and not meta.get('searchBlocked'):
                st.info(tr('일치하는 미국 레이블을 찾지 못했습니다. 함량을 빼고 영문 브랜드명이나 성분명으로 다시 검색하세요.',
                           'No matching U.S. label found. Try the English brand or ingredient without the strength.'))
            if rows:
                candidates = {row['id']: row for row in rows}
                request_key = hashlib.sha256(repr(request).encode()).hexdigest()[:10]
                picked = st.selectbox(tr('DailyMed 레이블 선택', 'Choose a DailyMed label'), list(candidates),
                                      format_func=lambda code: local(candidates[code]['name'], lang),
                                      key=f'ml_us_label_choice_{request_key}_{page}')
                row = candidates[picked]
                st.caption(tr(f'이 페이지 {len(rows)}개 레이블', f'{len(rows)} labels on this page') + ' · SPL ' + row['id'])
                if row.get('maker'):
                    st.caption(tr('레이블 표시 업체: ', 'Label-listed organization: ') + row['maker'])
                if st.button(tr('제품·함량 선택하기', 'Choose product & strength'), key='ml_us_label_' + row['id']):
                    st.session_state.pop('ml_us_label_products', None)
                    st.session_state.pop('ml_us_label_id', None)
                    st.session_state.pop('ml_mobile_product', None)
                    with st.spinner(tr('제품별 성분 확인 중…', 'Reading product-level composition…')):
                        st.session_state['ml_us_label_products'] = load_us_products(row['setid'])
                    st.session_state['ml_us_label_id'] = row['setid']
            a, b, c = st.columns([1, 2, 1])
            if a.button(tr('이전', 'Previous'), disabled=page <= 1, key='ml_us_previous'):
                st.session_state['ml_us_page'] -= 1
                st.rerun()
            b.caption(tr(f'미국 레이블 {page} 페이지', f'U.S. labels · page {page}'))
            if c.button(tr('다음', 'Next'), disabled=not result.get('hasMore'), key='ml_us_next'):
                st.session_state['ml_us_page'] += 1
                st.rerun()
        except UnsupportedProductStructure:
            st.warning(tr('이 레이블의 제품 구조(키트·분할 구성 등)는 아직 지원하지 않습니다. 성분·함량을 합치지 않고 원문으로 안내합니다.',
                          'This label’s product structure, such as a kit or nested parts, is not yet supported. Review the original label; parts and strengths are not combined.'))
            source_link(tr('선택한 미국 레이블 원문', 'Original selected U.S. label'),
                        'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + row['setid'])
        except (USUnavailable, ValueError):
            st.error(tr('미국 공식 자료 조회를 완료하지 못했습니다. 잠시 후 다시 검색하거나 DailyMed 원문을 확인하세요.',
                        'The U.S. source could not be verified. Retry later or consult DailyMed directly.'))
            source_link('DailyMed', 'https://dailymed.nlm.nih.gov/dailymed/')
    if st.session_state.get('ml_us_label_id'):
        _choose_us_product(st.session_state.get('ml_us_label_products', []), lang, st.session_state.ml_us_label_id)


def _scan_us(lang):
    from composition import SourceError, load_label
    from medilens_us import product_from_record
    from package_scan import manual_ndc, barcode_ndcs, scan_photo as us_scan_photo, package_matches
    tr = lambda k, e: k if lang == 'ko' else e
    st.info(tr('미국 포장의 NDC 또는 지원되는 NDC 바코드를 확인합니다. 정확한 포장 코드가 확인된 제품만 표시합니다.',
               'Check a U.S. package NDC or supported NDC barcode. Only products with an exact structured package match are shown.'))
    method = st.radio(tr('미국 코드 입력 방식', 'U.S. code input'), ['manual', 'camera', 'photo'], horizontal=True,
                      format_func=lambda v: {'manual': tr('코드 입력', 'Enter code'), 'camera': tr('카메라', 'Camera'), 'photo': tr('사진', 'Photo')}[v], key='ml_us_scan_method')
    code, picture = '', None
    if method == 'manual':
        code = st.text_input(tr('포장 NDC(하이픈 포함) 또는 바코드 숫자', 'Package NDC with hyphens, or barcode digits'), max_chars=200, key='ml_us_code')
    else:
        st.caption(tr('개인정보 없는 포장만 사용하세요. 사진은 앱 서버에서 코드만 읽고 파일로 저장하지 않습니다.',
                      'Use packaging without personal details. The app server reads the code without saving an image file.'))
        picture = (st.camera_input(tr('미국 포장 촬영', 'Photograph U.S. package'), key='ml_us_camera') if method == 'camera'
                   else st.file_uploader(tr('미국 포장 사진', 'U.S. package photo'), type=['png', 'jpg', 'jpeg', 'webp'], max_upload_size=8, key='ml_us_photo'))
    signature = hashlib.sha256(picture.getvalue()).hexdigest() if picture else code.strip()
    if st.button(tr('미국 포장 확인', 'Check U.S. package'), disabled=not signature, type='primary', key='ml_us_scan_submit'):
        st.session_state.pop('ml_us_scan_results', None)
        st.session_state.pop('ml_mobile_product', None)
        try:
            if picture:
                candidates = us_scan_photo(picture.getvalue())
            elif '-' in code:
                candidates = manual_ndc(code)
            elif len(code.strip()) == 14 and code.strip().isdigit():
                candidates = barcode_ndcs('01' + code.strip(), 'DataMatrix', ']d2')
            else:
                candidates = barcode_ndcs(code.strip(), 'EAN13' if len(code.strip()) == 13 else 'UPCA')
            if not candidates:
                raise ValueError('Unsupported U.S. package code')
            with st.spinner(tr('미국 포장 NDC 대조 중…', 'Matching exact U.S. package NDC…')):
                matches = package_matches(candidates, load_label)
                products = [product_from_record(record, index) for record, index, _ in matches]
            st.session_state['ml_us_scan_results'] = (signature, list({p['id']: p for p in products}.values()))
        except (ValueError, ImportError):
            st.warning(tr('지원되는 미국 포장 코드를 확인하지 못했습니다. 입력값을 확인하거나 이름으로 검색하세요.',
                          'A supported U.S. package code could not be verified. Check the code or search by name.'))
        except SourceError:
            st.error(tr('미국 공식 포장 자료에 연결하지 못했습니다. 다시 시도하세요.', 'The official U.S. package source is unavailable. Retry later.'))
    result = st.session_state.get('ml_us_scan_results')
    if result and result[0] == signature:
        _choose_us_product(result[1], lang, 'package-' + hashlib.sha256(signature.encode()).hexdigest()[:16])


def _status(ingredient, lang):
    amount = ingredient.get('amount')
    recorded = isinstance(amount, dict) and any(isinstance(amount.get(language), str) and amount[language].strip() for language in ('ko', 'en'))
    declared = ingredient.get('amountStatus')
    value = ('confirmed' if recorded and declared != 'unavailable'
             else 'not-published' if not recorded and declared == 'not-published'
             else 'unavailable')
    names = {'confirmed': ('원문 수치 확인', 'Declared amount'), 'not-published': ('수치 미공개', 'Not published'), 'unavailable': ('조회 필요', 'Lookup needed')}
    return value, names.get(value, names['unavailable'])[0 if lang == 'ko' else 1]


def _boxed_warning_panel(product, lang):
    """Show localized highlights before the unchanged official English record."""
    from medilens_label_briefs import summarize_label_card
    from medilens_label_topics import build_label_topics

    tr = lambda k, e: k if lang == 'ko' else e
    card = next((card for card in build_label_topics(product, lang)['cards']
                 if card['id'] == 'boxed'), None)
    brief = summarize_label_card(card, lang)
    with st.expander(tr('박스 경고 한국어 요약', 'Read the boxed warning')):
        st.caption(tr('원문에 근거한 핵심 요약입니다. 적용 대상·예외·치료 조건은 전체 원문에서 확인하세요.',
                      'Source-linked highlights. Review patient groups, exceptions and treatment conditions in the full original.'))
        for point in brief['points']:
            st.markdown('**' + escape(point['title']) + '**')
            st.write(point['text'])
            if point.get('context'):
                st.caption(point['context'])
        if not brief['points']:
            st.info(tr('한국어 요약 확인이 필요한 경고입니다. 아래 공식 영어 원문에서 전체 내용을 확인하세요.',
                       'A source-linked highlight is unavailable. Review the complete official English original below.'))
        with st.expander(tr('공식 영어 원문', 'Official English original')):
            st.caption(tr('미국 공식 레이블의 영어 원문입니다. 한국어 요약과 구분해 보존합니다.',
                          'Complete official English label passages, preserved separately from the highlights.'))
            for warning in product.get('boxedWarnings', []):
                original = warning.get('sourceText')
                if not isinstance(original, str) or not original.strip():
                    original = local(warning.get('text'), 'en')
                if warning.get('sectionTitle') and original == warning.get('sourceText'):
                    st.write(warning['sectionTitle'])
                st.write(original)
                source_link(tr('박스 경고 출처', 'Boxed warning source'),
                            warning.get('sourceUrl') or product.get('sourceUrl'))


def _product(product, lang):
    from pharmacy_ui import render_pharmacy
    tr = lambda k, e: k if lang == 'ko' else e
    key = product_key(product)
    st.divider()
    context = ' · '.join(filter(None, [product['market'], local(product.get('form'), lang), local(product.get('strength'), lang)]))
    st.markdown(heading_html(local(product['name'], lang), context, 'play/medicine-guide-v4.png', 'PRODUCT RECORD'), unsafe_allow_html=True)
    if product['market'] == 'US' and type(product.get('labelProductCount')) is int and product['labelProductCount'] > 1:
        st.caption(tr('레이블 전체 기준 · NDC ', 'Label-wide evidence · NDC ') + str(product.get('ndc') or product['id']))
    elif product.get('ndc'):
        st.caption('NDC ' + str(product['ndc']))
    with st.expander(tr('제품·출처 정보', 'Product & source details')):
        st.caption(' · '.join(filter(None, [product.get('maker'), product.get('ndc') or product['id']])))
        if product['market'] == 'US':
            st.caption(tr('DailyMed 공개 SPL 자료입니다. 제품명·제형·NDC를 각각 확인하세요. 원문 용어는 영어로 유지합니다.',
                          'Public DailyMed SPL record. Confirm its product name, form and NDC. Source terminology remains in English.'))
            if product.get('labelScope'):
                st.caption(local(product['labelScope'], lang))
        source_link(tr('공식 품목 원문', 'Original product record'), product.get('sourceUrl'))
        if local(product.get('indication'), lang):
            st.markdown('#### ' + tr('이 제품의 용도 원문', 'Uses stated in this product label'))
            st.write(local(product['indication'], lang))
    if st.session_state.get('ml_mobile_saved'):
        st.info(tr('지갑에 저장한 자료입니다. 현재 허가사항은 원문에서 다시 확인하세요.', 'This is a saved wallet record. Check the current label for updates.'))
    if product.get('example'):
        st.info(tr('모바일 앱에 포함된 저장 예시입니다. 현재 공식 조회 결과가 아닙니다.', 'Saved mobile sample. This is separate from a current official lookup.'))
    if product.get('labelStatus') == 'partial':
        st.warning(tr('허가자료 일부만 확인했습니다. 미확인 성분·주의사항이 있을 수 있습니다.', 'Only part of the label was retrieved. Ingredients or precautions may be missing.'))
    if product.get('boxedWarnings'):
        st.warning(tr('이 미국 레이블에는 박스 경고가 있습니다. 적용 환자군·요법과 전체 원문을 먼저 확인하세요.',
                      'This U.S. label contains a boxed warning. Review its patient groups, regimens and full source text.'))
        _boxed_warning_panel(product, lang)
    saved = any(e['key'] == key for e in st.session_state.ml_wallet['entries'])
    if st.button(tr('이 자료로 지갑 갱신' if saved else '사용 중인 나의 지갑에 담기', 'Update wallet record' if saved else 'Save to my medication wallet'), type='primary', key='ml_mobile_save_' + key):
        try:
            st.session_state['ml_wallet'] = save_product(st.session_state.ml_wallet, product)
            mark_dirty()
            st.success(tr('지갑에 저장했습니다.', 'Saved to your wallet.'))
            st.rerun()
        except ValueError:
            st.error(tr('제품 식별자·원문 근거와 저장 공간을 확인하세요. 지갑 한도는 100개·1.5MB이며 원문은 자르지 않습니다.',
                        'Check the product identity, source evidence and storage space. Wallet limit: 100 products / 1.5 MB; source text is never truncated.'))
    ingredients = product.get('ingredients', [])
    excipients = [i for i in ingredients if i['kind'] == 'excipient']
    counts = {status: sum(_status(i, lang)[0] == status for i in excipients) for status in ('confirmed', 'not-published', 'unavailable')}
    from medilens_playground import render_playground
    motion = bool(st.session_state.get('medilens_background_motion', True))
    ingredient_view, caution_view, tools_view = st.tabs([
        tr('성분이 하는 일', 'Ingredients'), tr('주의할 점', 'Precautions'), tr('비교·질문', 'More')])
    with ingredient_view:
        with st.container(key='ml_playground_section'):
            render_playground(product, lang, motion)
    with caution_view:
        from medilens_label_graphics import render_label_graphics
        render_label_graphics(product, lang, motion)
    with tools_view:
        render_pharmacy(product, lang, compact=True)
    with st.expander('함량·원문 보기' if lang == 'ko' else 'Amounts & original evidence'):
        st.markdown(amount_glance_html(counts, lang), unsafe_allow_html=True)
        if not excipients:
            st.caption(tr('첨가제 목록 미확인', 'Excipient list unverified'))
        excipient_tab, active_tab = st.tabs([tr('부형제·첨가제 함량', 'Excipient amounts'), tr('주성분', 'Active ingredients')])
        for tab, kind in [(excipient_tab, 'excipient'), (active_tab, 'active')]:
            with tab:
                subset = [i for i in ingredients if i['kind'] == kind]
                if not subset:
                    st.info(tr('확인된 항목이 없습니다.', 'No verified entries are available.'))
                for ingredient in subset:
                    status, badge = _status(ingredient, lang)
                    with st.expander(local(ingredient['name'], lang) + ' · ' + (local(ingredient.get('amount'), lang) or badge)):
                        st.badge(badge, color={'confirmed': 'green', 'not-published': 'gray', 'unavailable': 'orange'}.get(status, 'orange'))
                        if ingredient.get('amount'):
                            st.write(local(ingredient['amount'], lang))
                        if ingredient.get('note'):
                            st.write(local(ingredient['note'], lang))
                        for declaration in ingredient.get('declarations', []):
                            st.write({k: v for k, v in declaration.items() if k != 'sourceUrl' and v})
                    source_link(tr('성분 원문 근거', 'Original ingredient evidence'), ingredient.get('sourceUrl') or product.get('sourceUrl'))
    with st.expander(tr('허가자료 요약 · 주의사항과 원문', 'Label notes · precautions & sources')):
        st.caption(tr('해당 레이블의 발췌입니다. 환자군·병용요법·발생 빈도는 원문 조건에만 적용됩니다. 전체 원문과 현재 제품을 확인하세요.',
                      'Label excerpts. Patient groups, regimens and reported rates apply only in their original context. Review the full label for this exact product.'))
        summaries = product.get('summaries', [])
        if not summaries:
            st.info(tr('확인된 주의 요약이 없습니다. 주의할 점이 없다는 뜻은 아닙니다.', 'No precaution summary was verified. This does not mean there are no precautions.'))
        for n, summary in enumerate(summaries):
            kinds = {'food': tr('음식·음료', 'Food & drink'), 'adverse': tr('보고된 이상반응', 'Reported reactions'), 'precaution': tr('주의사항', 'Precautions')}
            st.markdown('**' + kinds.get(summary['kind'], tr('원문', 'Source text')) + '**')
            st.write(local(summary['text'], lang))
            source_link(tr(f'원문 근거 {n+1}', f'Source {n+1}'), summary.get('sourceUrl') or product['sourceUrl'])


def _care_note(note, title, lang):
    tr = lambda k, e: k if lang == 'ko' else e
    with st.container(border=True):
        st.markdown('**' + title + '**')
        st.caption(' · '.join(dict.fromkeys(note['products'])))
        if len(note['text']) <= 300:
            st.write(note['text'])
        with st.expander(tr('주의 원문·출처 보기' if len(note['text']) > 300 else '원문 출처 보기',
                            'Read full note & sources' if len(note['text']) > 300 else 'View sources')):
            if len(note['text']) > 300:
                st.write(note['text'])
            for n, url in enumerate(dict.fromkeys(note['sources'])):
                source_link(tr(f'원문 근거 {n+1}', f'Source {n+1}'), url)


def _meal_card(menu, lang):
    path = ART / 'wallet' / ('meal-' + menu['id'] + '.png')
    st.markdown('<article class="ml-meal-card"><img class="ml-meal-art" alt="" src="' + image_uri(str(path))
                + '"><div><h4>' + escape(local(menu['name'], lang)) + '</h4><p>'
                + escape(local(menu['ingredients'], lang)) + '</p></div></article>', unsafe_allow_html=True)


def _wallet(lang):
    tr = lambda k, e: k if lang == 'ko' else e
    st.subheader(tr('나의 지갑', 'My medication wallet'))
    st.caption(tr('이 브라우저에 보관하며 다른 기기와 동기화하지 않습니다. 화면 표시를 위해 Streamlit 서버의 현재 세션에서 처리합니다.',
                  'Saved in this browser without device sync. Streamlit processes the data in your current server session to display it.'))
    state = st.session_state.ml_wallet
    care_tab, medicines_tab, profile_tab = st.tabs([tr('오늘 케어', 'Today’s care'), tr('나의 약', 'My medicines'), tr('식사 설정·백업', 'Meal settings & backup')])
    with care_tab:
        today = st.session_state.get('ml_local_date') or datetime.now(ZoneInfo('America/Chicago')).date().isoformat()
        plan = daily_care(state, lang, today)
        st.markdown(heading_html(tr('오늘의 케어', 'Care for today'), today + ' · ' + tr('한국·미국 저장 자료를 함께 살펴봐요', 'Your saved records together')), unsafe_allow_html=True)
        st.markdown(stats_html([(tr('사용 중', 'Current medicines'), plan['activeCount']),
                                (tr('확인할 안내', 'Available notes'), len(plan['notes']))]), unsafe_allow_html=True)
        st.caption(tr('직접 등록한 목록입니다. 사용 시각·완료나 병용 안전을 판정하지 않습니다.', 'Your own saved list. This does not confirm use or assess combination safety.'))
        for duplicate in plan['duplicates']:
            st.info(tr('확인할 주성분 연결: ', 'Active ingredient connection to review: ') + duplicate['ingredient'])
            with st.expander(tr('제품별 제형·함량 확인', 'Review each form & amount')):
                if duplicate.get('explanation'):
                    st.write(local(duplicate['explanation'], lang))
                for record in duplicate.get('records', []):
                    product = record['entry']['product']
                    st.markdown('**' + escape(local(product['name'], lang)) + '**')
                    st.caption(product['market'] + ' · ' + local(product['form'], lang))
                    st.write(local(record['ingredient']['name'], lang) + ' · ' + local(record.get('amount'), lang))
                    source_link(tr('원문 함량 근거', 'Original amount source'), record['sourceUrl'])
                if not duplicate.get('records'):
                    for entry in duplicate['entries']:
                        st.write(local(entry['product']['name'], lang))
                        source_link(tr('제품 원문', 'Product source'), entry['product']['sourceUrl'])
                st.caption(tr('함량은 합산하지 않습니다. 함께 사용하는 방법은 약사에게 확인하세요.', 'Amounts are not added. Ask a pharmacist how to use these products.'))
        titles = {'food': tr('음식·음료 안내', 'Food & drink'), 'adverse': tr('살펴볼 이상반응', 'Reported reactions'), 'precaution': tr('일상 주의', 'Precautions'), 'unverified': tr('자료 확인 필요', 'Evidence needs review')}
        if any(note['kind'] != 'unverified' for note in plan['notes']):
            st.caption(tr('저장한 레이블의 발췌입니다. 환자군·병용요법·발생 빈도는 원문의 해당 조건에만 적용됩니다.', 'Saved label excerpts. Patient groups, regimens and reported rates apply only in their original context.'))
        for note in plan['notes'][:2]:
            _care_note(note, titles[note['kind']], lang)
        if len(plan['notes']) > 2:
            with st.expander(tr(f'다른 안내 {len(plan["notes"])-2}개 보기', f'View {len(plan["notes"])-2} more notes')):
                for note in plan['notes'][2:]:
                    _care_note(note, titles[note['kind']], lang)
        st.markdown('### ' + tr('오늘의 일반 식사 아이디어', 'General meal ideas'))
        reasons = {'empty-wallet': tr('사용 중인 약을 지갑에 담아 주세요.', 'Save the medicines you currently use to your wallet.'),
                   'needs-review': tr('선택한 건강 상태·치료식에 맞춘 개별 식단 검토가 필요해 자동 메뉴를 보류합니다. 의료진·영양사에게 확인하세요.', 'Your selected health needs require individual nutrition review. Automatic meal ideas are paused; consult your care team or dietitian.'),
                   'no-matching-menu': tr('식품 제외 조건 또는 저장한 음식 안내로 제시할 메뉴가 없습니다.', 'Your exclusions or saved food guidance leave no available menu ideas.'),
                   'general': tr('일반 식사 아이디어이며 약효·부작용 개선이나 약·음식 궁합을 확인한 메뉴가 아닙니다. 실제 소스·양념·교차접촉은 따로 확인하세요.', 'General meal ideas, without a claim of improved drug effects or established compatibility. Check actual sauces, seasonings and cross-contact.')}
        st.info(local(plan.get('menuReason'), lang) or reasons[plan['menuStatus']])
        if plan['menus']:
            _meal_card(plan['menus'][0], lang)
            if len(plan['menus']) > 1:
                with st.expander(tr('다른 일반 메뉴 보기', 'More general meal ideas')):
                    for menu in plan['menus'][1:]:
                        _meal_card(menu, lang)
            source_link('MedlinePlus · Nutrition', 'https://medlineplus.gov/nutrition.html')
    with medicines_tab:
        if not state['entries']:
            st.info(tr('제품 상세에서 ‘지갑에 담기’를 눌러 시작하세요.', 'Open a product and choose Save to wallet.'))
        for entry in list(state['entries']):
            product = entry['product']
            with st.container(border=True):
                st.markdown('**' + escape(local(product['name'], lang)) + '**')
                st.caption(entry['key'] + ' · ' + tr('저장일 (UTC) ', 'Saved (UTC) ') + entry['savedAt'][:10])
                active = st.toggle(tr('사용 중 · 끄면 보관 중', 'Currently used · off means stored'), value=entry['active'], key='ml_active_' + entry['key'])
                if active != entry['active']:
                    entry['active'] = active
                    mark_dirty()
                    st.rerun()
                a, b = st.columns(2)
                if a.button(tr('저장 자료 열기', 'Open saved record'), key='ml_wallet_open_' + entry['key']):
                    _open_product(product, saved=True)
                    st.rerun()
                if b.button(tr('목록에서 빼기', 'Remove'), key='ml_wallet_remove_' + entry['key']):
                    st.session_state['ml_wallet_undo'] = copy.deepcopy(entry)
                    state['entries'].remove(entry)
                    mark_dirty()
                    st.rerun()
        undo = st.session_state.get('ml_wallet_undo')
        if undo and st.button(tr('마지막 삭제 되돌리기', 'Undo last removal'), key='ml_wallet_undo_button'):
            if not any(e['key'] == undo['key'] for e in state['entries']):
                try:
                    restored = copy.deepcopy(state)
                    restored['entries'].append(undo)
                    st.session_state['ml_wallet'] = valid_wallet(restored)
                    st.session_state.pop('ml_wallet_undo', None)
                    mark_dirty()
                    st.rerun()
                except ValueError:
                    st.error(tr('지갑 저장 한도를 확인하세요.', 'Check your wallet storage limit.'))
    with profile_tab:
        profile = state['profile']
        allergy_names = {'soy': tr('대두', 'Soy'), 'milk': tr('우유', 'Milk'), 'egg': tr('달걀', 'Egg'), 'wheat': tr('밀', 'Wheat'), 'fish': tr('생선', 'Fish'), 'nuts': tr('견과류', 'Nuts')}
        care_names = {'blood-sugar': tr('혈당 관리', 'Blood sugar'), 'kidney': tr('신장질환', 'Kidney condition'), 'pregnancy': tr('임신·수유', 'Pregnancy / breastfeeding'), 'prescribed-diet': tr('치료식', 'Prescribed diet')}
        with st.form('ml_meal_profile'):
            vegetarian = st.checkbox(tr('채식 선호', 'Vegetarian preference'), value=profile['vegetarian'])
            allergies = st.multiselect(tr('음식 알레르기·제외', 'Food allergies / exclusions'), list(allergy_names), default=profile['foodAllergies'], format_func=allergy_names.get)
            needs = st.multiselect(tr('개별 식단 검토 필요', 'Individual diet review needed'), list(care_names), default=profile['careNeeds'], format_func=care_names.get)
            if st.form_submit_button(tr('식사 설정 저장', 'Save meal settings')):
                state['profile'] = {'vegetarian': vegetarian, 'foodAllergies': allergies, 'careNeeds': needs}
                mark_dirty()
                st.rerun()
        backup = {'wallet': state, 'learning': st.session_state.ml_learning}
        st.download_button(tr('지갑·도감 백업 다운로드', 'Download wallet & passport backup'), json.dumps(backup, ensure_ascii=False, indent=2), file_name=f'{APP_NAME.lower()}-device-backup.json', mime='application/json')
        upload = st.file_uploader(tr('내 백업 파일 복원', 'Restore your backup'), type=['json'], max_upload_size=2, key='ml_restore_file')
        if st.button(tr('백업 복원', 'Restore backup'), disabled=upload is None, key='ml_restore'):
            try:
                data = json.loads(upload.getvalue())
                restored = valid_wallet(data['wallet'])
                from pharmacy import restore_learning
                learning = restore_learning(json.dumps(data.get('learning', {'version': 1, 'entries': [], 'earnedQuizIds': []}), ensure_ascii=False))
                st.session_state['ml_wallet'] = restored
                st.session_state['ml_learning'] = learning
                mark_dirty()
                st.rerun()
            except (ValueError, KeyError, TypeError):
                st.error(tr(f'유효한 {APP_NAME} 백업을 선택하세요.', f'Choose a valid {APP_NAME} backup.'))


def _sync_mobile_motion():
    st.session_state['medilens_background_motion'] = st.session_state['ml_mobile_motion_enabled']


def render_mobile(lang):
    from pharmacy_ui import render_passport
    tr = lambda k, e: k if lang == 'ko' else e
    if not render_storage(lang):
        st.info(tr('이 브라우저의 저장 자료를 준비하고 있습니다…', 'Preparing this browser’s saved data…'))
        return
    if requested_view := st.session_state.pop('ml_mobile_requested_view', None):
        st.session_state['ml_mobile_view'] = requested_view
    if requested_market := st.session_state.pop('ml_mobile_requested_market', None):
        st.session_state['ml_mobile_market'] = requested_market
    motion_enabled = bool(st.session_state.get('medilens_background_motion', True))
    motion_state = 'running' if motion_enabled else 'paused'
    st.html('<style>.stApp{--medilens-motion:' + motion_state + ';}'
            + (ROOT / 'medilens_mobile.css').read_text()
            + (ROOT / 'medilens_practical.css').read_text()
            + (ROOT / 'medilens_refresh.css').read_text()
            + (ROOT / 'medilens_start.css').read_text() + '</style>')
    st.session_state['ml_mobile_motion_enabled'] = motion_enabled
    with st.container(key='ml_motion_controls', horizontal=True, vertical_alignment='center', horizontal_alignment='distribute'):
        st.markdown('<span class="ml-motion-label"><span class="ml-motion-dot" aria-hidden="true"></span>'
                    + tr('약 정보, 한눈에', 'Medicine at a glance') + '</span>', unsafe_allow_html=True)
        st.toggle(tr('움직임 켜기', 'Animate illustrations'), key='ml_mobile_motion_enabled', on_change=_sync_mobile_motion)
    st.markdown('<span class="ml-motion-os-note">' + tr('기기의 동작 줄이기 설정에 따라 움직임을 멈췄어요.',
                'Motion is paused by your device’s reduced-motion setting.') + '</span>', unsafe_allow_html=True)
    view = st.segmented_control(tr(f'{APP_NAME} 메뉴', f'{APP_NAME} menu'), ['search', 'wallet', 'passport'], default='search', required=True,
                                format_func=lambda v: {'search': tr('약 찾기', 'Find medicine'), 'wallet': tr('나의 지갑', 'My wallet'), 'passport': tr('성분 도감', 'Ingredient passport')}[v], key='ml_mobile_view', label_visibility='collapsed')
    if view == 'wallet':
        _wallet(lang)
    elif view == 'passport':
        render_passport(lang)
    else:
        if st.session_state.get('ml_mobile_product'):
            with st.expander(tr('다른 약 찾기 · 국가 변경', 'Find another medicine · change market')):
                _search(lang)
        else:
            st.markdown(search_heading_html(lang), unsafe_allow_html=True)
            _search(lang)
        if product := st.session_state.get('ml_mobile_product'):
            _product(product, lang)
