"""A mobile-first, source-bound quick view; the full label review stays intact."""
from hashlib import sha256
from html import escape as h
from pathlib import Path
import re

import streamlit as st

from composition import SourceError, strength
from label_safety import safety_model, summary
from label_safety_ui import evidence, urgent_html
from package_scan import manual_ndc, package_matches, scan_photo

ICONS = {
    'medication': '<path d="M8 4h8m-7 0v4l-3 3v7a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2v-7l-3-3V4m-6 10h6m-3-3v6"/>',
    'restaurant': '<path d="M5 3v6a3 3 0 0 0 6 0V3M8 3v18m11-18c-3 3-4 6-4 10h4m0-10v18"/>',
    'healing': '<path d="M3 12h4l2.5-6 4.5 12 2.5-6H21"/><path d="M20 4h-3m1.5-1.5v3"/>',
}
STYLE = '<style>' + Path(__file__).with_name('medilens_quick.css').read_text() + '</style>'


def words(lang, ko, en):
    return ko if lang == 'ko' else en


def render_scan(lang, label):
    t = lambda k, e: words(lang, k, e)
    st.caption(t(
        '미국 의약품 포장의 바코드만 지원합니다. 처방전, 이름, 생년월일이 없는 포장만 촬영하세요. 사진은 앱 서버에서 바코드 판독에만 사용됩니다.',
        'Supports U.S. medication-package barcodes. Photograph only the package, without names, prescriptions or birth dates. The app server processes the image to read the barcode.',
    ))
    method = st.radio(t('입력 방식', 'Input method'), ['camera', 'photo', 'manual'],
                      format_func=lambda v: {'camera': t('카메라', 'Camera'), 'photo': t('사진 올리기', 'Upload photo'),
                                             'manual': t('포장 코드 입력', 'Enter package code')}[v],
                      horizontal=True, key='ml_scan_method')
    picture = None
    number = ''
    if method == 'camera':
        picture = st.camera_input(t('포장 바코드 찍기', 'Photograph package barcode'), key='ml_package_camera')
    elif method == 'photo':
        picture = st.file_uploader(t('포장 바코드 사진 선택', 'Choose barcode photo'),
                                   type=['png', 'jpg', 'jpeg', 'webp'], max_upload_size=8, key='ml_package_photo')
    else:
        number = st.text_input(t('포장에 적힌 NDC', 'NDC printed on package'),
                               placeholder='12345-6789-0', max_chars=20, key='ml_package_number').strip()
    raw = picture.getvalue() if picture else b''
    signature = (method, sha256(raw).hexdigest() if raw else number)
    if st.button(t('이 포장 찾기', 'Find this package'), type='primary', icon=':material/search:',
                 disabled=not (picture or number), width='stretch', key='ml_scan_submit'):
        st.session_state.pop('ml_scan_result', None)
        try:
            candidates = manual_ndc(number) if method == 'manual' else scan_photo(raw)
            with st.spinner(t('DailyMed 포장 정보 확인 중…', 'Checking DailyMed package records…')):
                matches = package_matches(candidates, label)
            revision = st.session_state.get('ml_scan_revision', 0) + 1
            st.session_state.ml_scan_revision = revision
            st.session_state.ml_scan_result = (signature, revision, matches)
        except (ValueError, ImportError):
            st.warning(t('지원하는 포장 코드를 읽지 못했습니다. 한 개의 바코드만 다시 찍거나 약 이름으로 검색하세요.',
                         'No supported package code could be read. Retake a photo of one barcode or search by name.'))
        except SourceError:
            st.error(t('DailyMed 포장 정보를 확인하지 못했습니다. 이름 검색을 시도하거나 나중에 다시 확인하세요.',
                       'DailyMed package lookup could not be completed. Search by name or try again later.'))
    current = st.session_state.get('ml_scan_result')
    if not current or current[0] != signature:
        return None
    _, revision, matches = current
    if not matches:
        st.warning(t('일치하는 포장 정보를 확인하지 못했습니다. 비슷한 약으로 대체하지 않습니다.',
                     'No exact package match could be verified. No substitute medication is shown.'))
        return None

    def display(index):
        record, i, ndc = matches[index]
        p = record['products'][i]
        amounts = ', '.join(filter(None, (strength(x) for x in p['ingredients'] if x['active'])))
        return f"{p['name']} · {amounts or '—'} · {p['form']} · NDC {ndc} · {p.get('labeler') or '—'}"

    st.caption(t('실물 포장의 제품명·함량·제형을 대조한 뒤 선택하세요.',
                 'Check the product name, strength and form against your package before selecting.'))
    idx = st.selectbox(t('내 포장과 일치하는 제품', 'Confirm the exact package'),
                       range(len(matches)), index=None, format_func=display, key=f'ml_scan_pick_{revision}')
    return matches[idx] if idx is not None else None


def quick_view(record, product, lang, package_ndc=None):
    t = lambda k, e: words(lang, k, e)
    model = safety_model(record, product)
    source = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + record['setid']
    with st.container(key='ml_quick_result'):
        st.caption(t('한눈에 보기 · 미국 DailyMed 레이블', 'At a glance · U.S. DailyMed label'))
        st.subheader(product['name'] or record['title'])
        st.caption(' · '.join(filter(None, [product['form'], 'NDC ' + (package_ndc or product['ndc']) if package_ndc or product['ndc'] else ''])))
        if any(section.get('code') == '34066-1' for section in record.get('sections', [])):
            st.warning(t('레이블에 박스 경고가 있습니다. 아래 DailyMed 원문에서 확인하세요.',
                         'This label has a boxed warning. Read it in the original DailyMed label below.'))
        if model.get('multiple_products'):
            st.caption(t('이 레이블에는 여러 함량·제품이 포함됩니다. 안전성 항목은 레이블 전체에 관한 것으로, 현재 제품에 적용되는 조건은 원문에서 확인하세요.',
                         'This label covers several products or strengths. The safety sections are label-wide; check whether they apply to yours.'))
        urgent = urgent_html(record, product, lang)
        if urgent:
            st.markdown(urgent, unsafe_allow_html=True)
        active = [(item['name'], strength(item)) for item in product['ingredients'] if item['active']]
        active_html = ''.join(f'<li><strong>{h(name)}</strong><span>{h(amount or t("함량 미공개", "Amount not disclosed"))}</span></li>'
                              for name, amount in active)
        if active_html:
            active_html = '<ul class="ml-actives">' + active_html + '</ul>'
        else:
            active_html = '<p>' + t('확인된 활성 성분 정보가 없습니다.', 'No structured active ingredients were found.') + '</p>'
        content = [
            ('ingredients', 'medication', t('성분 · 함량', 'Ingredients & strength'), active_html),
            ('food', 'restaurant', t('음식 · 음료', 'Food & drink'),
             _safety_group(model, 'food', lang)),
            ('adverse', 'healing', t('보고된 부작용', 'Reported side effects'),
             _safety_group(model, 'adverse', lang)),
        ]
        cards = ''.join(f'<article class="ml-quick-card {key}"><span aria-hidden="true" class="ml-quick-icon"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICONS[icon]}</svg></span>'
                        f'<h3>{h(title)}</h3>{body}</article>' for key, icon, title, body in content)
        st.markdown(f'<div class="ml-quick-grid">{cards}</div>', unsafe_allow_html=True)
        st.link_button(t('DailyMed 원문 보기', 'Read the original label'), source, icon=':material/open_in_new:')
        st.caption(t('모든 부작용·상호작용을 확인하는 기능이 아닙니다. 복용 여부는 약사나 의료진과 상의하세요.',
                     'Not a complete interaction or side-effect check. Ask a pharmacist or clinician about personal use.'))


def _safety_group(model, key, lang):
    t = lambda k, e: words(lang, k, e)
    entries = model['groups'][key]
    if not entries:
        text = (t('검토한 레이블에서 관련 문구를 찾지 못했습니다. 안전하다는 뜻은 아닙니다.',
                  'No relevant wording found in the reviewed label. This does not mean it is safe.')
                if key == 'food' else
                t('별도 이상반응 항목이 확인되지 않았습니다. 부작용이 없다는 뜻은 아닙니다.',
                  'No dedicated adverse-reactions section found. This does not mean there are no side effects.'))
        return '<p>' + h(text) + '</p>'
    # Keep known action-specific copy ahead of generic wording, without inventing advice.
    def reviewed(entry):
        return bool(re.search(
            r'do not take with fruit juices|3 or more alcoholic drinks (?:daily|every day)|'
            r'the most common \(>2%\) adverse reactions|preferably with or immediately following meals',
            entry['text'], re.I))
    ordered = sorted(entries, key=lambda entry: not reviewed(entry))
    summaries = {}
    for entry in ordered:
        summaries.setdefault(summary(entry, lang), entry)
    shown = list(summaries.items())[:2]
    points = ''.join('<li>' + h(point) + '</li>' for point, _ in shown)
    return ('<ul>' + points + '</ul><details><summary>' + t('원문과 적용 조건 보기', 'See source and conditions')
            + '</summary>' + ''.join(evidence(entry, lang) for _, entry in shown) + '</details>')
