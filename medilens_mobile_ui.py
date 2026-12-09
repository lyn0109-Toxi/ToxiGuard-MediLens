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

from medilens_storage import empty_wallet, mark_dirty, render_storage, valid_wallet
from medilens_wallet import daily_care, local, product_key, save_product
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


def _load(code, lang):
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
    mode = st.segmented_control(tr('찾는 방법', 'Find medicine'), ['name', 'scan'], default='name', required=True,
                                format_func=lambda x: tr('이름·성분 검색', 'Name / ingredient') if x == 'name' else tr('포장 스캔', 'Package scan'), key='ml_mobile_mode')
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
    with st.expander(tr('미국·다른 국가 검색 / 저장된 예시', 'U.S. / other countries / saved examples')):
        st.caption(tr('사이드바의 ‘성분 분석’에서 DailyMed 실시간 검색과 기존 국가 자료를 볼 수 있습니다. 아래는 모바일 앱에 포함된 예시이며 현재 조회 자료와 구분됩니다.',
                      'Choose Composition in the sidebar for live DailyMed search and existing country sources. The following mobile samples are saved examples, separate from current records.'))
        samples = json.loads((ART / 'catalog.json').read_text())
        for sample in samples:
            if st.button(local(sample['name'], lang) + ' · ' + sample['market'], key='ml_mobile_example_' + sample['id']):
                _open_product({**sample, 'example': True})
                st.rerun()


def _status(ingredient, lang):
    amount = ingredient.get('amount')
    recorded = isinstance(amount, dict) and any(isinstance(amount.get(language), str) and amount[language].strip() for language in ('ko', 'en'))
    value = 'confirmed' if recorded else 'not-published' if ingredient.get('amountStatus') == 'not-published' else 'unavailable'
    names = {'confirmed': ('원문 수치 확인', 'Declared amount'), 'not-published': ('수치 미공개', 'Not published'), 'unavailable': ('조회 필요', 'Lookup needed')}
    return value, names.get(value, names['unavailable'])[0 if lang == 'ko' else 1]


def _product(product, lang):
    from pharmacy_ui import render_pharmacy
    tr = lambda k, e: k if lang == 'ko' else e
    key = product_key(product)
    st.divider()
    st.subheader(local(product['name'], lang))
    st.caption(' · '.join(filter(None, [product['market'], product['id'], product.get('maker'), local(product.get('form'), lang), local(product.get('strength'), lang)])))
    if st.session_state.get('ml_mobile_saved'):
        st.info(tr('지갑에 저장한 자료입니다. 현재 허가사항은 원문에서 다시 확인하세요.', 'This is a saved wallet record. Check the current label for updates.'))
    if product.get('example'):
        st.info(tr('모바일 앱에 포함된 저장 예시입니다. 현재 공식 조회 결과가 아닙니다.', 'Saved mobile sample. This is separate from a current official lookup.'))
    if product.get('labelStatus') == 'partial':
        st.warning(tr('허가자료 일부만 확인했습니다. 미확인 성분·주의사항이 있을 수 있습니다.', 'Only part of the label was retrieved. Ingredients or precautions may be missing.'))
    source_link(tr('공식 품목 원문', 'Original product record'), product.get('sourceUrl'))
    saved = any(e['key'] == key for e in st.session_state.ml_wallet['entries'])
    if st.button(tr('이 자료로 지갑 갱신' if saved else '복용 중인 나의 지갑에 담기', 'Update wallet record' if saved else 'Save to my medication wallet'), type='primary', key='ml_mobile_save_' + key):
        try:
            st.session_state['ml_wallet'] = save_product(st.session_state.ml_wallet, product)
            mark_dirty()
            st.success(tr('지갑에 저장했습니다.', 'Saved to your wallet.'))
            st.rerun()
        except ValueError:
            st.error(tr('지갑은 최대 100개·1.5MB입니다. 저장 공간을 확인하세요. 원문은 자르지 않습니다.', 'Wallet limit: 100 products / 1.5 MB. Free some space; source text is never truncated.'))
    ingredients = product.get('ingredients', [])
    excipients = [i for i in ingredients if i['kind'] == 'excipient']
    counts = {status: sum(_status(i, lang)[0] == status for i in excipients) for status in ('confirmed', 'not-published', 'unavailable')}
    with st.container(border=True):
        st.markdown('### ' + tr('첨가제 함량 한눈에', 'Excipient amounts at a glance'))
        cols = st.columns(3)
        for col, status, title in zip(cols, counts, [tr('원문 수치 확인', 'Declared amount'), tr('수치 미공개', 'Not published'), tr('조회 필요', 'Lookup needed')]):
            col.metric(title, counts[status])
        if not excipients:
            st.caption(tr('첨가제 목록을 확인하지 못했습니다.', 'An excipient list was not verified.'))
        st.caption(tr('미공개는 0이 아닙니다. 표시 기준과 원문 함량을 그대로 보존합니다.', 'Undisclosed does not mean zero. Original amounts and their stated bases are preserved.'))
    with st.expander(tr('성분 연결 구조 · 펼치기', 'Ingredient composition · expand')):
        st.caption(tr('성분 구성 안내 그림입니다. 실제 분자 결합이나 함량 비율을 나타내지 않습니다.', 'A composition guide, not an actual molecular structure or amount ratio.'))
        pages = max(1, (len(ingredients) + 5) // 6)
        page = st.number_input(tr('성분 페이지', 'Ingredient page'), min_value=1, max_value=pages, value=1, key='ml_orbit_' + key) if pages > 1 else 1
        cards = []
        for ingredient in ingredients[(page-1)*6:page*6]:
            active = ingredient['kind'] == 'active'
            number = int(hashlib.sha256(local(ingredient['name'], 'ko').encode()).hexdigest(), 16) % (2 if active else 4) + 1
            path = ART / 'ingredients' / f'compound-{"active" if active else "excipient"}-{number:02d}.png'
            status, badge = _status(ingredient, lang)
            amount = local(ingredient.get('amount'), lang) or badge
            cards.append(f'<article class="ml-ingredient-node {status}"><img alt="" src="{image_uri(str(path))}"><strong>{escape(local(ingredient["name"], lang))}</strong><span>{escape(amount)}</span></article>')
        st.markdown('<div class="ml-ingredient-orbit">' + ''.join(cards) + '</div>', unsafe_allow_html=True)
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
    render_pharmacy(product, lang)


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
        st.caption(today + ' · ' + tr(f'복용 중 표시 {plan["activeCount"]}개', f'{plan["activeCount"]} marked as currently used'))
        st.caption(tr('복용 시각·완료를 확인하거나 병용 안전을 판정하지 않습니다.', 'This does not confirm doses taken or establish combination safety.'))
        for duplicate in plan['duplicates']:
            st.warning(tr('주성분 이름이 겹쳐요: ', 'Active ingredient name overlaps: ') + duplicate['ingredient'])
            for entry in duplicate['entries']:
                st.write(local(entry['product']['name'], lang))
                source_link(tr('제품 원문', 'Product source'), entry['product']['sourceUrl'])
            st.caption(tr('함량은 합산하지 않습니다. 함께 사용하는 방법은 약사에게 확인하세요.', 'Amounts are not added. Ask a pharmacist how to use these products.'))
        titles = {'food': tr('음식·음료 안내', 'Food & drink'), 'adverse': tr('살펴볼 이상반응', 'Reported reactions'), 'precaution': tr('일상 주의', 'Precautions'), 'unverified': tr('자료 확인 필요', 'Evidence needs review')}
        for note in plan['notes']:
            with st.container(border=True):
                st.markdown('**' + titles[note['kind']] + '**')
                st.write(note['text'])
                st.caption(' · '.join(dict.fromkeys(note['products'])))
                for n, url in enumerate(dict.fromkeys(note['sources'])):
                    source_link(tr(f'원문 근거 {n+1}', f'Source {n+1}'), url)
        st.markdown('### ' + tr('오늘의 일반 식사 아이디어', 'General meal ideas'))
        reasons = {'empty-wallet': tr('복용 중인 약을 지갑에 담아 주세요.', 'Save the medicines you currently use to your wallet.'),
                   'needs-review': tr('선택한 건강 상태·치료식에 맞춘 개별 식단 검토가 필요해 자동 메뉴를 보류합니다. 의료진·영양사에게 확인하세요.', 'Your selected health needs require individual nutrition review. Automatic meal ideas are paused; consult your care team or dietitian.'),
                   'no-matching-menu': tr('식품 제외 조건 또는 저장한 음식 안내로 제시할 메뉴가 없습니다.', 'Your exclusions or saved food guidance leave no available menu ideas.'),
                   'general': tr('일반 식사 아이디어이며 약효·부작용 개선이나 약·음식 궁합을 확인한 메뉴가 아닙니다. 실제 소스·양념·교차접촉은 따로 확인하세요.', 'General meal ideas, without a claim of improved drug effects or established compatibility. Check actual sauces, seasonings and cross-contact.')}
        st.info(reasons[plan['menuStatus']])
        if plan['menus']:
            for col, menu in zip(st.columns(len(plan['menus'])), plan['menus']):
                with col:
                    st.markdown(f'<img class="ml-meal-art" alt="" src="{image_uri(str(ART / "wallet" / ("meal-" + menu["id"] + ".png")))}">', unsafe_allow_html=True)
                    st.markdown('**' + local(menu['name'], lang) + '**')
                    st.write(local(menu['ingredients'], lang))
            source_link('MedlinePlus · Nutrition', 'https://medlineplus.gov/nutrition.html')
    with medicines_tab:
        if not state['entries']:
            st.info(tr('제품 상세에서 ‘지갑에 담기’를 눌러 시작하세요.', 'Open a product and choose Save to wallet.'))
        for entry in list(state['entries']):
            product = entry['product']
            with st.container(border=True):
                st.markdown('**' + escape(local(product['name'], lang)) + '**')
                st.caption(entry['key'] + ' · ' + tr('저장일 (UTC) ', 'Saved (UTC) ') + entry['savedAt'][:10])
                active = st.toggle(tr('복용 중 · 끄면 보관 중', 'Currently used · off means stored'), value=entry['active'], key='ml_active_' + entry['key'])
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
        st.download_button(tr('지갑·도감 백업 다운로드', 'Download wallet & passport backup'), json.dumps(backup, ensure_ascii=False, indent=2), file_name='medilens-device-backup.json', mime='application/json')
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
                st.error(tr('유효한 MediLENS 백업을 선택하세요.', 'Choose a valid MediLENS backup.'))


def render_mobile(lang):
    from pharmacy_ui import render_passport
    tr = lambda k, e: k if lang == 'ko' else e
    if not render_storage(lang):
        st.info(tr('이 브라우저의 저장 자료를 준비하고 있습니다…', 'Preparing this browser’s saved data…'))
        return
    if requested_view := st.session_state.pop('ml_mobile_requested_view', None):
        st.session_state['ml_mobile_view'] = requested_view
    st.html('<style>' + (ROOT / 'medilens_mobile.css').read_text() + '</style>')
    st.caption(tr('모바일의 새로운 기능 · 식약처 공개 허가자료', 'Mobile features · official MFDS public records'))
    view = st.segmented_control(tr('MediLENS 메뉴', 'MediLENS menu'), ['search', 'wallet', 'passport'], default='search', required=True,
                                format_func=lambda v: {'search': tr('약 찾기', 'Find medicine'), 'wallet': tr('나의 지갑', 'My wallet'), 'passport': tr('성분 도감', 'Ingredient passport')}[v], key='ml_mobile_view')
    if view == 'wallet':
        _wallet(lang)
    elif view == 'passport':
        render_passport(lang)
    else:
        st.markdown('## ' + tr('이 약, 무엇으로 이루어졌을까?', 'What is in this medicine?'))
        _search(lang)
        if product := st.session_state.get('ml_mobile_product'):
            _product(product, lang)
