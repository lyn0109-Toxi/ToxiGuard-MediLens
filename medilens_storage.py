"""Browser-local persistence for the wallet and learning passport.

Only this browser's state is restored. Streamlit receives it for rendering; no
database, shared server file or third-party storage is used.
"""
import copy
from datetime import datetime
import json
from pathlib import Path
from urllib.parse import urlsplit
import uuid

import streamlit as st
import streamlit.components.v1 as components

MAX_BYTES = 1_500_000
_bridge = components.declare_component(
    'medilens_device_storage', path=str(Path(__file__).with_name('device_storage')))


def empty_wallet():
    return {'version': 1, 'entries': [], 'profile': {
        'vegetarian': False, 'foodAllergies': [], 'careNeeds': []}}


def _text(value, maximum=500, required=False):
    return isinstance(value, str) and len(value) <= maximum and (not required or bool(value.strip()))


def _localized(value, maximum=500, required=False):
    return (isinstance(value, dict)
            and all(_text(value.get(lang, ''), maximum) for lang in ('ko', 'en'))
            and (not required or any(value.get(lang, '').strip() for lang in ('ko', 'en'))))


def _source(value):
    if not _text(value, 2500, required=True):
        return False
    try:
        url = urlsplit(value)
        return url.scheme == 'https' and bool(url.hostname) and not url.username and not url.password
    except ValueError:
        return False


def valid_wallet(value):
    if not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] != 1:
        raise ValueError('Unsupported wallet format')
    entries = value.get('entries')
    if not isinstance(entries, list) or len(entries) > 100:
        raise ValueError('Wallet limit exceeded')
    keys = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError('Invalid wallet entry')
        product = entry.get('product')
        if not isinstance(product, dict) or not _text(product.get('id'), 100, required=True):
            raise ValueError('Invalid product')
        expected = f"{product.get('market')}:{product['id']}"
        if product.get('market') not in ('KR', 'US', 'JP', 'IE') or entry.get('key') != expected or expected in keys:
            raise ValueError('Invalid product identity')
        keys.add(expected)
        for field in ('name', 'form', 'strength'):
            if not _localized(product.get(field), 5000 if field == 'strength' else 500, required=field == 'name'):
                raise ValueError('Invalid localized field')
        if not _source(product.get('sourceUrl')) or not _text(product.get('sourceName'), 300, required=True):
            raise ValueError('Invalid product source')
        if product.get('labelStatus') not in (None, 'verified', 'partial'):
            raise ValueError('Invalid label status')
        if 'maker' in product and not _text(product['maker'], 1000):
            raise ValueError('Invalid manufacturer')
        if 'indication' in product and not _localized(product['indication'], 100_000, required=True):
            raise ValueError('Invalid approved-use evidence')
        if 'indicationSourceUrl' in product and not _source(product['indicationSourceUrl']):
            raise ValueError('Invalid approved-use source')
        if 'indicationExcerpt' in product and not isinstance(product['indicationExcerpt'], bool):
            raise ValueError('Invalid approved-use excerpt flag')
        if product.get('indicationExcerpt') and not product.get('indication'):
            raise ValueError('Excerpt requires approved-use evidence')
        if 'routes' in product and (not isinstance(product['routes'], list) or len(product['routes']) > 100
                                    or not all(_text(route, 500, required=True) for route in product['routes'])):
            raise ValueError('Invalid source route')
        if (not isinstance(product.get('ingredients'), list) or len(product['ingredients']) > 1000
                or not isinstance(product.get('summaries', []), list) or len(product.get('summaries', [])) > 200):
            raise ValueError('Invalid evidence')
        for ingredient in product['ingredients']:
            if not isinstance(ingredient, dict) or not _localized(ingredient.get('name'), required=True) or ingredient.get('kind') not in ('active', 'excipient'):
                raise ValueError('Invalid ingredient')
            if ingredient.get('amount') is not None and not _localized(ingredient['amount'], 5000):
                raise ValueError('Invalid amount')
            if ingredient.get('amountStatus') not in (None, 'confirmed', 'not-published', 'unavailable'):
                raise ValueError('Invalid amount status')
            if 'note' in ingredient and not _localized(ingredient['note'], 20_000):
                raise ValueError('Invalid ingredient note')
            if 'sourceUrl' in ingredient and not _source(ingredient['sourceUrl']):
                raise ValueError('Invalid ingredient source')
            declarations = ingredient.get('declarations', [])
            if not isinstance(declarations, list) or len(declarations) > 1000:
                raise ValueError('Invalid declarations')
            for declaration in declarations:
                if (not isinstance(declaration, dict)
                        or not all(_text(declaration.get(field), 20_000, required=True) for field in ('amount', 'unit', 'basis'))
                        or not all(_text(declaration.get(field, ''), 20_000) for field in ('equivalent', 'note', 'sourceText'))
                        or not _source(declaration.get('sourceUrl'))):
                    raise ValueError('Invalid declaration evidence')
        for summary in product.get('summaries', []):
            if not isinstance(summary, dict) or summary.get('kind') not in ('food', 'adverse', 'precaution') or not _localized(summary.get('text'), 100_000, required=True):
                raise ValueError('Invalid summary')
            if 'sourceUrl' in summary and not _source(summary['sourceUrl']):
                raise ValueError('Invalid summary source')
        if not isinstance(entry.get('active'), bool) or not _text(entry.get('savedAt'), 100):
            raise ValueError('Invalid wallet state')
        try:
            datetime.fromisoformat(entry['savedAt'].replace('Z', '+00:00'))
        except ValueError:
            raise ValueError('Invalid saved date') from None
    profile = value.get('profile')
    if not isinstance(profile, dict) or not isinstance(profile.get('vegetarian'), bool):
        raise ValueError('Invalid profile')
    for key, allowed in [('foodAllergies', {'soy', 'milk', 'egg', 'wheat', 'fish', 'nuts'}),
                         ('careNeeds', {'blood-sugar', 'kidney', 'pregnancy', 'prescribed-diet'})]:
        if not isinstance(profile.get(key), list) or any(not isinstance(x, str) or x not in allowed for x in profile[key]):
            raise ValueError('Invalid profile setting')
    if len(json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')) > MAX_BYTES:
        raise ValueError('Wallet storage is full')
    return copy.deepcopy(value)


def mark_dirty():
    st.session_state['ml_storage_pending'] = uuid.uuid4().hex


def render_storage(lang):
    st.session_state.setdefault('ml_wallet', empty_wallet())
    st.session_state.setdefault('ml_learning', {'version': 1, 'entries': [], 'earnedQuizIds': []})
    if st.session_state.get('ml_storage_session_only'):
        st.caption('현재 세션에서만 사용 중입니다. 백업을 내려받아 보관하세요.' if lang == 'ko'
                   else 'Using session storage only. Download a backup to keep your data.')
        return True
    pending = st.session_state.get('ml_storage_pending')
    payload = {'wallet': st.session_state.ml_wallet, 'learning': st.session_state.ml_learning}
    result = _bridge(command=pending, payload=payload if pending else None,
                     key='ml_device_storage_' + str(st.session_state.get('ml_storage_revision', 0)), default=None)
    if not isinstance(result, dict):
        return bool(st.session_state.get('ml_storage_restored'))
    st.session_state['ml_local_date'] = result.get('today', '')
    if result.get('error'):
        st.warning('이 브라우저에 저장하지 못했습니다. 아래에서 자료를 내려받아 보관하세요.' if lang == 'ko'
                   else 'Browser storage failed. Download a backup below to keep your data.')
        if st.button('브라우저 저장 다시 시도' if lang == 'ko' else 'Retry browser storage', key='ml_storage_retry'):
            if st.session_state.get('ml_storage_restored'):
                mark_dirty()
            else:
                st.session_state['ml_storage_revision'] = st.session_state.get('ml_storage_revision', 0) + 1
            st.rerun()
        if not st.session_state.get('ml_storage_restored') and st.button('저장 없이 현재 세션에서 시작' if lang == 'ko' else 'Continue in this session without saving', key='ml_storage_session'):
            st.session_state['ml_storage_session_only'] = True
            st.rerun()
        return bool(st.session_state.get('ml_storage_restored'))
    if pending:
        if result.get('ack') == pending:
            st.session_state.pop('ml_storage_pending', None)
        return bool(st.session_state.get('ml_storage_restored'))
    if not st.session_state.get('ml_storage_restored'):
        st.session_state['ml_storage_restored'] = True
        saved = result.get('data')
        if isinstance(saved, dict):
            try:
                st.session_state['ml_wallet'] = valid_wallet(saved.get('wallet', empty_wallet()))
                learning = saved.get('learning')
                if learning is not None:
                    from pharmacy import restore_learning
                    st.session_state['ml_learning'] = restore_learning(json.dumps(learning, ensure_ascii=False))
            except (ValueError, TypeError, KeyError):
                st.session_state['ml_storage_invalid'] = True
            st.rerun()
    if st.session_state.get('ml_storage_invalid'):
        st.warning('저장 형식을 확인하지 못했습니다. 백업 파일로 복원할 수 있습니다.' if lang == 'ko'
                   else 'The saved format could not be verified. You can restore a backup.')
    return True
