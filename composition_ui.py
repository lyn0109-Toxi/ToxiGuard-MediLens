"""Composition workspace kept independent of existing safety heuristics."""
import json
import re
import unicodedata
import streamlit as st
from composition import SourceError, search_labels, load_label, strength
from composition_visuals import STYLE, dose_visual_html, excipient_visual_html, product_overview_html
from molecular_assets import structure_evidence
from ingredient_map import render_map
from ingredient_evidence import inactive_evidence
from label_safety_ui import STYLE as SAFETY_STYLE,safety_html
from medilens_quick import STYLE as QUICK_STYLE, quick_view, render_scan
from medilens_motion import hero_html
from medilens_regional import (
    PORTALS, format_mfds_candidate, matches, mfds_candidates, mfds_destination, mfds_public_candidates,
    related_matches, render_regional,
)

def render_conditional_narrative(record, source, lang):
    """Expose complete label-level wording without assigning ingredient scope."""
    sections = record.get('inactive_narrative', []) if isinstance(record, dict) else []
    if not isinstance(sections, (list, tuple)):
        return
    pattern = re.compile(r'\b(?:may|might)\s+(?:also\s+)?contain\b|\boptional\b|\bif\s+present\b', re.I)
    matches = [s for s in sections if isinstance(s, dict) and isinstance(s.get('text'), str)
               and pattern.search(s['text'])]
    if not matches:
        return
    ko = lang == 'ko'
    st.warning('레이블 수준 첨가제 원문에 조건 관련 문구가 있습니다. 조건의 범위와 선택한 제품·제형에 적용되는지는 원문에서 확인하세요. 구조화된 성분 항목과 레이블 서술은 별도로 검토해야 합니다.' if ko else
               'The label-level inactive-ingredient wording contains conditional language. Check the original for its scope and whether it applies to the selected product and formulation. Review structured ingredient entries separately from label narrative.')
    for section in matches:
        title = section.get('title')
        if isinstance(title, str) and title.strip():
            st.text(title)
        st.text(section['text'])
    if isinstance(source, str) and source.strip():
        st.link_button('선택한 DailyMed 원문 레이블' if ko else 'Selected original DailyMed label', source)
    else:
        st.caption('선택한 레이블의 원문 링크가 없습니다.' if ko else 'The selected label source link is unavailable.')

@st.cache_data(ttl=3600, show_spinner=False)
def search(name, org, role, page, *, name_type='both'):
    if name_type == 'both':
        return search_labels(name, org, role, page)
    return search_labels(name, org, role, page, name_type=name_type)

@st.cache_data(ttl=3600, show_spinner=False)
def label(setid):
    return load_label(setid)

US_ALIASES = {
    '알레그라': 'Allegra', '알레그라정': 'Allegra', '펙소페나딘': 'fexofenadine',
    '펙소페나딘염산염': 'fexofenadine hydrochloride', '아세트아미노펜': 'acetaminophen',
    '카페인': 'caffeine', '아스피린': 'aspirin', '아세틸살리실산': 'aspirin', 'acetylsalicylic acid': 'aspirin',
    '타이레놀': 'Tylenol', '파라세타몰': 'acetaminophen', 'paracetamol': 'acetaminophen',
    'アレグラ': 'Allegra', 'フェキソフェナジン': 'fexofenadine',
    '타크로리무스': 'tacrolimus', '타크롤리무스': 'tacrolimus', '시롤리무스': 'sirolimus',
    '에베로리무스': 'everolimus', '사이클로스포린': 'cyclosporine', '시클로스포린': 'cyclosporine',
    '아자티오프린': 'azathioprine',
}

def _us_search(params, *, name_type='both'):
    query = " ".join(unicodedata.normalize("NFKC", params[0]).split())
    folded = query.casefold()
    term = US_ALIASES.get(folded, US_ALIASES.get(folded.replace(" ", ""), query))
    if re.search(r'[ᄀ-ᇿ㄰-㆏ぁ-ヿ㐀-鿿가-힯]', term):
        return None, 'use_english'
    result = st.session_state.get('composition_results')
    if result is None:
        try:
            options = {} if name_type == 'both' else {'name_type': name_type}
            result = search(term, *params[1:], **options)
        except (SourceError, ValueError):
            return None, 'unavailable'
        st.session_state['composition_results'] = result
    return result, None

def _choose_country(country):
    st.session_state['composition_country'] = country

def _open_us_scan():
    _choose_country('US')
    st.session_state['ml_search_mode'] = 'scan'

def _country_overview(params, countries, tr, *, name_type='both'):
    query = params[0]
    with st.spinner(tr('국가별 자료 확인 중…', 'Checking country sources…')):
        us, status = _us_search(params, name_type=name_type)
        kr_live, kr_more, kr_status = mfds_public_candidates(query, name_type=name_type)
        kr_has_next_page = kr_more
        if kr_status == 'unavailable' and name_type != 'generic':
            fallback, fallback_more, fallback_status = mfds_candidates(query)
            if fallback_status == 'ok':
                kr_live, kr_more, kr_status = fallback, fallback_more, fallback_status
    cols = st.columns(2)
    for i, market in enumerate(('US','KR','JP','IE')):
        with cols[i % 2].container(border=True):
            agency = 'DailyMed' if market == 'US' else PORTALS[market][0]
            st.subheader(countries[market])
            if market == 'US':
                titles = [r['title'] for r in us['data']] if us else []
                hint = {
                    'use_english': tr('미국 자료는 영문 제품명 또는 성분명으로 검색하세요.', 'Use the English product or ingredient name for U.S. labels.'),
                    'unavailable': tr('미국 자료를 불러오지 못했습니다. 다른 국가 결과는 볼 수 있습니다.', 'U.S. lookup is unavailable. Other country results are still shown.'),
                    None: tr('미국 레이블 검색 결과가 없습니다.', 'No U.S. labels matched.')
                }[status]
                st.caption(agency)
            else:
                items = matches(market, query, name_type=name_type)
                related = tuple(r for r in related_matches(market, query, name_type=name_type) if r not in items)
                ids = {r.id for r in (*items, *related)}
                titles = [r.name for r in items]
                titles.extend(r.name + tr(' · 관련 제품', ' · Related product') for r in related)
                if market == 'KR':
                    lang = tr('ko', 'en')
                    titles.extend(format_mfds_candidate(r, lang) for r in kr_live if r['ITEM_SEQ'] not in ids)
                hint = tr('검토한 품목 중 일치하는 결과가 없습니다.', 'No match in the reviewed product list.')
                if market == 'KR':
                    hint = (tr('실시간 조회를 완료하지 못했습니다. 식약처 원문을 확인하세요.', 'Live lookup failed. Try the official MFDS search.')
                            if kr_status == 'unavailable' else tr('일치하는 품목을 찾지 못했습니다.', 'No matching products found.'))
                scope = (tr('실시간 품목 검색 및 검토 자료', 'Live product search and reviewed labels') if market == 'KR' and kr_status == 'ok'
                         else tr('검토한 일부 품목', 'Selected reviewed products'))
                st.caption(f'{agency} · {scope}')
            more_kr_pages = market == 'KR' and kr_has_next_page
            if titles or more_kr_pages:
                for title in titles[:4]:
                    st.text(title)
                if not titles:
                    st.caption(tr('이 페이지에 표시할 품목이 없습니다. 한국 결과에서 다음 페이지를 확인하세요.',
                                  'This page has no products to display. Open South Korea results to check the next page.'))
                elif len(titles) > 4 or market == 'KR' and kr_more:
                    shown = min(len(titles), 4)
                    st.caption(tr(f'미리보기 {shown}건 · 국가를 눌러 더 보기', f'{shown} shown · open the country for more'))
                st.button(tr(f'{countries[market]} 결과 보기', f'View {countries[market]} results'), key='ml_open_'+market,
                          on_click=_choose_country, args=(market,), width='stretch')
            else:
                st.caption(hint)
                if market == 'KR':
                    st.link_button(tr('의약품안전나라에서 검색', 'Search Drug Safety Korea'),
                                   mfds_destination(query, name_type=name_type))
                elif market in PORTALS:
                    st.link_button(tr(f'{agency} 공식 검색', f'Open {agency} search'), PORTALS[market][1])

def render_composition(lang):
    ko = lang == 'ko'
    def tr(k, e): return k if ko else e
    st.html(STYLE+SAFETY_STYLE+QUICK_STYLE)
    title = tr('이 약, 한눈에 알아보기', 'Know your medicine at a glance')
    intro = tr('약 이름을 검색하거나 포장 바코드를 찍어 성분·부작용·음식 주의를 확인하세요.', 'Search a name or scan the package to check ingredients, side effects and food warnings.')
    st.markdown(hero_html(lang, title, intro), unsafe_allow_html=True)
    countries = {'ALL': tr('전체 국가', 'All countries'), 'US': tr('미국', 'United States'), 'KR': tr('한국', 'South Korea'),
                 'JP': tr('일본', 'Japan'), 'IE': tr('아일랜드 (EU)', 'Ireland (EU)')}
    with st.container(key='composition-search-panel'):
        with st.form('composition-search'):
            name = st.text_input(tr('제품명 또는 성분명', 'Product or generic name'),
                                 placeholder=tr('예: 게보린, 아목시실린', 'e.g., Allegra or amoxicillin'),
                                 help=tr('한국 제품을 한글·영문 제품명과 품목기준코드로 검색할 수 있습니다. amoxicillin, paracetamol 같은 영문 성분명은 성분명 검색을 선택하세요.',
                                         'Search Korean products by name or MFDS item code. Choose Ingredient for names such as amoxicillin or paracetamol.'),
                                 max_chars=128, key='composition_name')
            name_types = {'both': tr('전체 이름', 'All names'), 'generic': tr('성분명', 'Ingredient'),
                          'brand': tr('제품명', 'Product')}
            selected_name_type = st.segmented_control(
                tr('검색 기준', 'Search by'), list(name_types), default='both', required=True,
                key='composition_name_type', format_func=name_types.get,
            )
            with st.expander(tr('미국 검색 옵션', 'U.S. search options')):
                org_col, role_col, page_col = st.columns([2, 1, 1])
                org = org_col.text_input(tr('회사명 (선택)', 'Organization (optional)'), key='composition_organization')
                role = role_col.selectbox(
                    tr('회사 역할', 'Organization role'), ['manufacturer', 'labeler'],
                    format_func=lambda x: tr('제조사', 'Manufacturer') if x == 'manufacturer' else tr('레이블러', 'Labeler'),
                    key='composition_organization_role',
                )
                page = page_col.number_input(tr('검색 결과 페이지', 'Results page'), min_value=1, max_value=999,
                                             value=1, step=1, key='composition_results_page')
            submitted = st.form_submit_button(tr('약 찾기', 'Find medicine'), type='primary', width='stretch')
    if submitted:
        st.session_state.pop('ml_search_parameters', None)
        st.session_state.pop('ml_search_name_type', None)
        st.session_state.pop('ml_mfds_page', None)
        st.session_state.pop('composition_results', None)
        if len(name.strip()) < 2:
            st.warning(tr('두 글자 이상 입력하세요.', 'Enter at least two characters.'))
        else:
            st.session_state['ml_search_parameters'] = (name.strip(), org, role, page)
            st.session_state['ml_search_name_type'] = selected_name_type
        st.session_state['ml_search_mode'] = 'name'
    params = st.session_state.get('ml_search_parameters')
    name_type = st.session_state.get('ml_search_name_type', 'both')
    query = params[0] if params else ''
    st.caption(tr('검색어는 그대로 두고 국가를 누르면 해당 국가의 공식 자료를 볼 수 있어요.',
                  'Keep the same search and select a country to see results from its sources.'))
    country = st.radio(tr('국가', 'Country'), list(countries), horizontal=True,
                       format_func=countries.get, key='composition_country')
    if query:
        st.text(tr(f'검색어: {query}  |  {name_types[name_type]}  |  {countries[country]} 결과',
                   f'Search: {query}  |  {name_types[name_type]}  |  {countries[country]} results'))
    if country == 'ALL':
        if params:
            _country_overview(params, countries, tr, name_type=name_type)
        else:
            st.caption(tr('국가를 고르지 않고 바로 검색할 수 있어요.', 'Search directly without selecting a country.'))
            st.button(tr('미국 포장 바코드 스캔', 'Scan a U.S. package barcode'),
                      on_click=_open_us_scan, key='ml_open_scan')
        return
    if country != 'US':
        render_regional(country, lang, query, name_type=name_type)
        return
    with st.container(key='ml_quick_start'):
        mode = st.radio(tr('찾는 방법', 'How to find your medicine'), ['name', 'scan'],
                        format_func=lambda v: tr('이름 검색', 'Search by name') if v == 'name' else tr('포장 스캔', 'Scan package'),
                        horizontal=True, key='ml_search_mode')
    if mode == 'scan':
        match = render_scan(lang, label)
        if match is None:
            return
        record, idx, package_ndc = match
        source = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + record['setid']
    else:
        package_ndc = None
        if not params:
            st.caption(tr('이름을 한 번 검색한 다음 나라별 결과를 눌러보세요.',
                          'Search once, then choose a country to see its results.'))
            return
        with st.spinner(tr('DailyMed 검색 중…','Searching DailyMed…')):
            result, status = _us_search(params, name_type=name_type)
        if status == 'use_english':
            st.info(tr('미국 자료는 영문 제품명 또는 성분명으로 검색하세요. 원래 검색어는 다른 국가에서 그대로 확인할 수 있어요.',
                       'Use the English name for U.S. labels, or switch countries to keep your original search.'))
            return
        if status == 'unavailable':
            st.error(tr('DailyMed에 연결할 수 없습니다. 잠시 후 다시 시도하세요.', 'DailyMed is unavailable. Please retry later.'))
            return
        rows = result['data']
        if not rows:
            st.warning(tr('일치하는 레이블이 없습니다. 이름·회사 역할을 확인하세요.', 'No matching labels. Check the name and organization role.'))
            return
        st.caption(tr('전체 결과 수: ', 'Total matching labels: ') + str(result['metadata'].get('total_elements','?')) + tr(' · 다른 결과는 페이지를 변경하여 검색하세요.', ' · Change the results page to see more.'))
        selected = st.selectbox(tr('1 · 정확한 레이블 선택', '1 · Choose the exact label'), range(len(rows)), index=None, placeholder=tr('레이블 선택','Choose a label'), format_func=lambda j: rows[j]['title'] + ' · ' + rows[j]['setid'][:8], key='composition_label_' + result['url'])
        if selected is None: return
        try:
            with st.spinner(tr('SPL 원문 읽는 중…','Reading original SPL…')):
                record = label(rows[selected]['setid'])
        except (SourceError, ValueError):
            st.error(tr('이 레이블을 불러올 수 없습니다. 다른 제품을 추정하지 않습니다.', 'This label could not be loaded. No substitute composition is shown.'))
            return
        products = record['products']
        if not products:
            st.warning(tr('구조화된 함량 정보가 없습니다. 원문 레이블을 확인하세요.', 'No structured composition available. Review the original label.'))
        def summary(j):
            p = products[j]
            amounts = '; '.join(strength(i) or tr('미공개','Not disclosed') for i in p['ingredients'] if i['active'])
            return f"{p['name']} · {p['form']} · {amounts} · NDC {p['ndc'] or '—'}"
        idx = st.selectbox(tr('2 · 제품 · 함량 · 제형 선택', '2 · Choose product · strength · dosage form'), range(len(products)), index=None, placeholder=tr('정확한 제품 선택','Choose the exact product'), format_func=summary, key='composition_product_' + record['setid']) if products else None
        source = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + record['setid']
        if idx is None:
            st.link_button(tr('DailyMed 원문 레이블', 'Original DailyMed label'), source)
            return
    products = record['products']
    p = products[idx]
    releases = {'extended':tr('서방형','Extended release'), 'delayed':tr('지연방출형','Delayed release'), 'immediate':tr('속방형','Immediate release'), 'unspecified':tr('방출 유형 미명시','Release not specified')}
    quick_view(record, p, lang, package_ndc)
    st.markdown(product_overview_html(p, record, releases[p['release']], source, lang), unsafe_allow_html=True)
    if not any(i['active'] for i in p['ingredients']):
        st.warning(tr('활성 성분 정보가 없습니다.', 'Active ingredient information unavailable.'))
    st.html('<div id="medilens-ingredients" class="composition-section-anchor" tabindex="-1"></div>')
    basis = st.radio(tr('함량 표시 기준', 'Amount display basis'), ['label','normalized'], horizontal=True, format_func=lambda v: tr('레이블 원문 기준', 'Original label denominator') if v == 'label' else tr('1정·1 mL 기준', 'Per unit / mL'), key='amount_basis_'+record['setid'])
    st.caption(tr('레이블의 분모는 함량 표시 기준이며 복용량 권장이 아닙니다. 단위가 호환되는 성분만 같은 차트에 표시합니다.', 'The label denominator is a strength basis, not a dosing recommendation. Only compatible units share a chart.'))
    render_map(p, record, lang, basis)
    render_conditional_narrative(record, source, lang)
    st.markdown(
        '<div id="medilens-label-safety" class="composition-section-anchor" tabindex="-1"></div>'
        + safety_html(record, p, lang),
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div id="medilens-amounts" class="composition-section-anchor" tabindex="-1"></div>'
        + dose_visual_html(p, lang, basis),
        unsafe_allow_html=True,
    )
    st.markdown(excipient_visual_html(p, lang, record.get('inactive_narrative',[])), unsafe_allow_html=True)
    st.caption(tr('성분 함량은 효능·안전성·치료적 동등성을 뜻하지 않습니다. DailyMed 등재가 FDA 승인을 뜻하지 않습니다.', 'Amounts do not indicate potency, safety or therapeutic equivalence. DailyMed listing does not imply FDA approval.'))
    with st.expander(tr('첨가제 및 원문 근거', 'Inactive ingredients & original evidence')):
        for i in inactive_evidence(p,record.get('inactive_narrative',[])):
            note = tr('조건부 · 원문 확인','Conditional · see narrative') if i['presence']=='conditional' else tr('원문 구절 · 별도 성분으로 확정하지 않음','Narrative phrase · not asserted as an additional chemical') if i['origin']=='narrative-only' else tr('구조화된 항목','Structured entry')
            st.write(i['name'] + ' — ' + (strength(i) or tr('함량 미공개','Amount not disclosed')))
            st.caption(note + (' · '+'; '.join(i['narrative']) if i['narrative'] else ''))
        st.caption(tr('미공개 함량은 0이 아닙니다. IID 최대 역가로 추정하지 않습니다. 레이블 전체의 원문 구절은 다른 제품에도 해당할 수 있어 적용 여부를 확인하세요. 구조화된 항목과 겹칠 수 있습니다.', 'Undisclosed amounts are not zero. IID maximum potency is not used to infer amounts. Label-level narrative may cover other products; check applicability. Phrases may overlap structured entries.'))
        for section in record.get('inactive_narrative',[]):
            st.write(section['title']); st.text(section['text'])
    with st.expander(tr('고급 근거 · 구조화된 SPL XML', 'Advanced evidence · structured SPL XML')):
        for i in p['ingredients']:
            st.write(i['name'] + ' — ' + (strength(i) or tr('함량 미공개','Amount not disclosed')))
            st.code(i['original_xml'],language='xml')
        for section in record.get('inactive_narrative',[]):
            st.code(section['original_xml'],language='xml')
    with st.expander(tr('분자 구조 · 식별자 · 출처', 'Molecular structures · identity · sources')):
        st.caption(tr('검증된 구조 데이터로 직접 렌더링한 2D PNG입니다. 이름과 UNII가 모두 일치하는 성분만 표시합니다.','2D PNGs rendered deterministically from verified structure data. Both name and UNII must match.'))
        st.json(structure_evidence(p['ingredients']))
        st.markdown('[NCBI molecular-data policy](https://www.ncbi.nlm.nih.gov/home/about/policies/#data) · [RDKit BSD license](https://github.com/rdkit/rdkit/blob/master/license.txt)')
    with st.expander(tr('제품 정보 · 출처 · 다운로드', 'Product details · provenance · download')):
        st.write(p['generic'] + ' · ' + p['form'] + ' · ' + releases[p['release']])
        st.caption(tr('제조사: ', 'Manufacturer: ') + (p['manufacturer'] or tr('이 구조화된 제품 항목에 미공개','Not disclosed in this structured product entry')))
        st.caption(tr('레이블러: ', 'Labeler: ') + (p['labeler'] or tr('미공개','Not disclosed')))
        st.caption(tr('레이블러는 제조사와 다를 수 있습니다. 방출 유형은 구조화된 제형에서만 읽습니다.', 'Labeler may differ from manufacturer. Release classification uses the structured dosage form only.'))
        st.caption(tr('성분명·제형·원문은 원어로 표시합니다.', 'Ingredient names, dosage forms and source text remain in the source language.'))
        st.link_button(tr('DailyMed 원문 레이블', 'Original DailyMed label'), source)
        st.write({'SPL set ID':record['setid'], 'SPL version':record['version'], 'Label effective date':record['effective_date'], 'Retrieved (UTC)':record['retrieved_at']})
        st.link_button(tr('SPL XML 원문', 'Original SPL XML'), record['source_url'])
        st.download_button(tr('근거 JSON 다운로드','Download evidence JSON'), json.dumps({**record,'molecular_structure_evidence':structure_evidence(p['ingredients'])},ensure_ascii=False,indent=2), file_name='medilens-composition.json', mime='application/json')
