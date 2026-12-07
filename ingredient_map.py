"""Accessible ingredient explorer. Source strings are rendered as text, never HTML."""
from base64 import b64encode
from functools import cache
from pathlib import Path

import streamlit as st
from composition import chart_groups, strength
from composition_visuals import fmt, per_unit
from ingredient_evidence import inactive_evidence
from molecular_assets import lookup_structure
ROOT=Path(__file__).parent/'ingredient_map_assets'
_ASSETS = Path(__file__).with_name('assets')

_REGIONAL_SOURCES = {
    'MFDS': (
        ('품목기준코드', 'MFDS item code'),
        ('식약처 품목 허가 원문', 'Official MFDS product record'),
        ('식약처 · 원료약품 및 분량', 'MFDS · Ingredients and amounts'),
    ),
    'PMDA': (
        ('PMDA 품목 코드', 'PMDA product code'),
        ('PMDA 첨부문서 원문', 'Original PMDA label'),
        ('PMDA · 첨부문서 조성', 'PMDA · Package insert composition'),
    ),
    'HPRA': (
        ('HPRA 허가번호', 'HPRA authorization number'),
        ('HPRA 허가 의약품 원문', 'Official HPRA product record'),
        ('HPRA · 허가 의약품 정보', 'HPRA · Authorised product information'),
    ),
}

_FORM_ARTWORK = {
    'TABLET': 'tablet',
    'CAPSULE': 'capsule',
    'ORAL LIQUID': 'oral-liquid',
    'OPHTHALMIC DROPS': 'eye-drops',
    'INJECTION PEN': 'injection-pen',
    'TOPICAL CREAM': 'topical',
    'TOPICAL OINTMENT': 'topical',
}


@cache
def _png_uri(collection, name):
    png = _ASSETS / collection / f'{name}.png'
    return 'data:image/png;base64,' + b64encode(png.read_bytes()).decode('ascii')


def _base_form(form):
    normalized = ' '.join(form.upper().split()).replace('/ ', '/')
    return normalized.partition(',')[0].strip()


def _dosage_illustration(product):
    base_form = _base_form(product['form'])
    if base_form in _FORM_ARTWORK:
        return _png_uri('dosage-forms', _FORM_ARTWORK[base_form])

    routes = {route.strip().upper() for route in product.get('routes', ())}
    if routes == {'OPHTHALMIC'} and base_form == 'SOLUTION/DROPS':
        return _png_uri('dosage-forms', 'eye-drops')
    if routes == {'ORAL'} and base_form in ('SOLUTION', 'SUSPENSION', 'LIQUID', 'SYRUP', 'ELIXIR'):
        return _png_uri('dosage-forms', 'oral-liquid')
    return None


def component():
    # Registration is idempotent and must occur in each isolated Streamlit runtime.
    return st.components.v2.component('medilens_ingredient_map',html='<section id="ingredient-map"></section>',css=(ROOT/'map.css').read_text(),js=(ROOT/'map.js').read_text())

def map_data(product,record,lang='en',basis='label'):
    ko=lang=='ko'
    def tr(k,e):return k if ko else e
    agency = record.get('agency')
    regional = _REGIONAL_SOURCES.get(agency)
    evidence_kind = record.get('evidence_kind')
    per_dosage_unit = regional and _base_form(product['form']) in ('TABLET', 'CAPSULE')
    amounts = {}
    bars = {}
    comparison = None
    comparable = [i for i in product['ingredients'] if not i.get('declared_strengths')]
    groups = chart_groups(comparable, basis)
    for group, rows in groups.items():
        denominator = per_unit(product, group, ko)
        maximum = max(row['amount'] for row in rows)
        # A single scale keeps bars comparable across the entire map.
        if len(groups) == 1 and sum(row['amount'] / maximum > 0 for row in rows) >= 2:
            comparison = {'denominator': denominator, 'maximum': fmt(maximum)}
        for row in rows:
            key = (row['ingredient'], row['unii'], row['basis'], row['original_strength'])
            value = fmt(row['amount']) + ' mg'
            amounts[key] = value + ' · ' + denominator
            fraction = row['amount'] / maximum
            if comparison and fraction > 0:
                bars[key] = {'value': value, 'fraction': fraction}
    ingredients=[{**i,'origin':'structured','presence':'listed','narrative':[]} for i in product['ingredients'] if i['active']]+inactive_evidence(product,record.get('inactive_narrative',[]))
    nodes=[]
    for i in ingredients:
        entry=lookup_structure(i)
        original = strength(i)
        key = (i['name'], i.get('unii'), i.get('basis'), original)
        declared = i.get('declared_strengths') or []
        amount = amounts.get(key) if i['active'] and not declared else None
        bar = bars.get(key) if i['active'] and not declared else None
        if per_dosage_unit and original and original.endswith(' / 1 unit'):
            dose = original.split(' / ', 1)[0]
            unit = per_unit(product, 'mg / 1 unit', ko)
            original = f'{unit} {dose}' if ko else f'{dose} {unit}'
        narrative_only = i['origin'] == 'narrative-only'
        category = 'active' if i['active'] else 'narrative' if narrative_only else 'excipient'
        conditional = i['presence'] == 'conditional'
        status=tr('조건부 · 원문 확인','Conditional · see narrative') if conditional else tr('원문 구절 · 별도 성분 수 아님','Narrative phrase · may overlap structured items') if narrative_only else tr('구조화된 레이블 항목','Structured label entry')
        nodes.append({
            'name': i['name'],
            'active': i['active'],
            'category': category,
            'conditional': conditional,
            'amount': amount or original,
            'bar': bar,
            'original': original,
            'declaredStrengths': declared,
            'basis': i.get('basis'),
            'moiety': '; '.join(i.get('active_moieties', [])) or None,
            'unii': i.get('unii'),
            'status': status,
            'narrative': i.get('narrative', []),
            'image': entry['data_uri'] if entry else None,
            'entity': entry['entity'] if entry else None,
            'formula': entry.get('MolecularFormula') if entry else None,
            'cid': entry['CID'] if entry else None,
            'structure_url': entry['source_url'] if entry else None,
        })
    if regional:
        identifier = record['item_code']
        source = record['source_url']
        identifier_label, source_label, source_details = (tr(*text) for text in regional)
        if agency == 'MFDS' and evidence_kind == 'registry':
            source_details = tr('식약처 검색 목록 · 주성분명', 'MFDS search listing · active names')
    else:
        identifier = product.get('ndc') or '—'
        identifier_label = 'NDC'
        source = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + record['setid']
        source_label = tr('DailyMed 원문 라벨', 'Original DailyMed label')
        source_details = f'SPL v{record["version"]} · {tr("조회", "Retrieved")} {record["retrieved_at"]}'
    artwork = _dosage_illustration(product)
    fallback_artwork = None
    if artwork is None and (_ASSETS / 'dosage-forms' / 'generic-form.png').is_file():
        fallback_artwork = _png_uri('dosage-forms', 'generic-form')
    return {
        'lang': lang,
        'name': product['name'],
        'form': product.get('display_form', product['form']),
        'artwork': artwork,
        'fallbackArtwork': fallback_artwork,
        'categoryIcons': {
            category: _png_uri('ingredient-icons', category)
            for category in ('active', 'excipient', 'narrative')
        },
        'nodes': nodes,
        'missingAmountLabel': tr('함량 확인 필요', 'Amount not verified')
        if regional and evidence_kind in ('public', 'registry') else None,
        'comparison': comparison,
        'source': source,
        'sourceLabel': source_label,
        'sourceDetails': source_details,
        'identifier': identifier,
        'identifierLabel': identifier_label,
    }

def render_map(product,record,lang='en',basis='label'):
    data = map_data(product, record, lang, basis)
    agency = record.get('agency')
    label_key = f'{agency.lower()}-{record["evidence_kind"]}' if agency in _REGIONAL_SOURCES else record['setid']
    component()(data=data, key=f'ingredient-map-{label_key}-{data["identifier"]}', height='content')
