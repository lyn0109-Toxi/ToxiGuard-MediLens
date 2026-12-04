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


@cache
def _png_uri(collection, name):
    png = Path(__file__).parent / 'assets' / collection / f'{name}.png'
    return 'data:image/png;base64,' + b64encode(png.read_bytes()).decode('ascii')


def _dosage_illustration(product):
    form = ' '.join(product['form'].upper().split()).replace('/ ', '/')
    base_form = form.partition(',')[0]
    if base_form in ('TABLET', 'CAPSULE'):
        return _png_uri('dosage-forms', base_form.lower())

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
    amounts = {}
    bars = {}
    comparison = None
    groups = chart_groups(product['ingredients'], basis)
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
        amount = amounts.get(key) if i['active'] else None
        bar = bars.get(key) if i['active'] else None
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
            'basis': i.get('basis'),
            'moiety': '; '.join(i.get('active_moieties', [])) or None,
            'unii': i.get('unii'),
            'status': status,
            'narrative': i.get('narrative', []),
            'image': entry['data_uri'] if entry else None,
            'entity': entry['entity'] if entry else None,
            'cid': entry['CID'] if entry else None,
            'structure_url': entry['source_url'] if entry else None,
        })
    return {
        'lang': lang,
        'name': product['name'],
        'form': product['form'],
        'artwork': _dosage_illustration(product),
        'categoryIcons': {
            category: _png_uri('ingredient-icons', category)
            for category in ('active', 'excipient', 'narrative')
        },
        'nodes': nodes,
        'comparison': comparison,
        'source': 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=' + record['setid'],
        'retrieved': record['retrieved_at'],
        'version': record['version'],
        'ndc': product.get('ndc') or '—',
    }

def render_map(product,record,lang='en',basis='label'):
    component()(data=map_data(product,record,lang,basis),key='ingredient-map-'+record['setid']+'-'+str(product.get('ndc')),height='content')
