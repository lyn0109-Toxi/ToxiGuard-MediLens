from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
import threading
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path('/Users/leeyoung-nam/Desktop/ToxiGuard/Venture/MediLens')
sys.path.insert(0, str(ROOT))
import composition
from composition import NS
import medilens_us
from medilens_storage import empty_wallet, valid_wallet
from medilens_wallet import save_product

OUT = Path('/tmp/us-followup-data')
local = threading.local()
original = composition.fetch

def capture(url):
    raw = original(url)
    slug = local.slug
    observed = datetime.now(timezone.utc).isoformat()
    name = slug + ('-search.json' if '/spls.json?' in url else '.xml')
    (OUT / name).write_bytes(raw)
    (OUT / (name + '.source.json')).write_text(json.dumps({
        'url': url, 'observedAt': observed, 'bytes': len(raw),
        'sha256': hashlib.sha256(raw).hexdigest()}, indent=2))
    return raw

CASES = [
    ('tylenol-tablet', 'Tylenol Extra Strength', '103d109d-f520-409c-8da2-eb6b0fbec891'),
    ('children-tylenol', 'Childrens Tylenol', None),
    ('metoprolol-er', 'Metoprolol succinate', 'aec38606-2009-4933-b9d7-5031be85e898'),
    ('tacrolimus', 'Tacrolimus', '34ec4989-6933-4237-ae1e-50a0cb90a2fe'),
    ('tacrolimus-ointment', 'Tacrolimus ointment', '43b38551-6c5e-48a4-a453-9286f1c16b34'),
    ('docetaxel', 'Docetaxel', '6b9999bb-869e-4d25-838c-23c3ab280044'),
    ('prednisolone-acetate', 'Prednisolone acetate', '00a5aa88-e361-4ea7-8922-530c738b726e'),
    ('paxlovid-kit', 'Paxlovid', '8a99d6d6-fd9e-45bb-b1bf-48c7f761232a'),
]

def run(case):
    slug, query, setid = case
    local.slug = slug
    search = json.loads((OUT / (slug + '-candidates.json')).read_text())
    if setid is None:
        search = medilens_us.search_products(query)
        (OUT / (slug + '-candidates-requery.json')).write_text(json.dumps(search, ensure_ascii=False, indent=2))
        choices = [x for x in search['products'] if x['name']['en'].startswith('CHILDRENS TYLENOL (ACETAMINOPHEN) SUSPENSION') and 'KENVUE' in x['name']['en']]
        if not choices:
            return {'case': slug, 'query': query, 'outcome': 'no-match', 'candidates': search}
        setid = choices[0]['setid']
    assert any(x['setid'] == setid for x in search['products']), (slug, 'exact label absent from selected search page')
    candidate = next(x for x in search['products'] if x['setid'] == setid)
    report = {'case': slug, 'query': query, 'setid': setid, 'labelTitle': candidate['name']['en'],
              'candidateFound': True, 'page': search['page'], 'hasMore': search['hasMore'],
              'sourceUrl': candidate['sourceUrl'], 'products': [], 'checks': [], 'issues': []}
    try:
        products = medilens_us.load_products(setid)
    except medilens_us.USUnavailable as exc:
        raw = (OUT / (slug + '.xml')).read_bytes()
        record = composition.parse_spl(raw)
        root = ET.fromstring(raw)
        report.update(outcome='unsupported', reason=str(exc), parsedProducts=len(record['products']),
                      topForms=[x.get('displayName') for x in root.findall('.//h:manufacturedProduct/h:manufacturedProduct/h:formCode', NS)],
                      partProducts=len(root.findall('.//h:part/h:partProduct', NS)))
        report['sourceObserved'] = json.loads((OUT / (slug + '.xml.source.json')).read_text())
        (OUT / (slug + '-audit.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2))
        return report
    raw = (OUT / (slug + '.xml')).read_bytes()
    metadata = json.loads((OUT / (slug + '.xml.source.json')).read_text())
    record = composition.parse_spl(raw, metadata['url'], metadata['observedAt'])
    root = ET.fromstring(raw)
    report.update(outcome='loaded', sourceObserved=metadata, parsedProducts=len(record['products']),
                  exactProducts=len(products), labelVersion=record['version'], effectiveDate=record['effective_date'],
                  sourceSectionCount=len(record['sections']), partProducts=len(root.findall('.//h:part/h:partProduct', NS)),
                  activeClassCounts=dict(Counter(x.get('classCode', '') for x in root.findall('.//h:ingredient', NS))))
    (OUT / (slug + '-products.json')).write_text(json.dumps(products, ensure_ascii=False, indent=2))
    for product in products:
        originals = [p for p in record['products'] if p['ndc'] == product['sourceProductCode']]
        assert originals, (slug, 'structured product source mismatch')
        original_product = originals[0]
        assert len(original_product['ingredients']) == len(product['ingredients'])
        rows = []
        for original_item, item in zip(original_product['ingredients'], product['ingredients']):
            assert item['name']['en'] == original_item['name']
            assert item['quantity'] == original_item['quantity']
            assert item['strengthBasis'] == original_item['basis']
            q = item['quantity']; n, d = q['numerator'], q['denominator']
            if item['amountStatus'] == 'confirmed':
                assert Decimal(n['value']).is_finite() and Decimal(n['value']) >= 0 and n['unit']
                assert Decimal(d['value']).is_finite() and Decimal(d['value']) > 0 and d['unit']
                assert not original_item['active'] or original_item['basis']
                decl = item['declarations'][0]
                assert decl['amount'] == n['value'] and decl['unit'] == n['unit']
                assert decl['basis'] == d['value'] + ' ' + ('unit' if d['unit'] == '1' else d['unit'])
                if original_item['active'] and original_item['basis'].casefold() != original_item['name'].casefold():
                    assert '(amount basis: ' + original_item['basis'] + ')' in item['amount']['en']
                    assert '(amount basis: ' + original_item['basis'] + ')' in product['strength']['en']
            else:
                assert item['amount'] is None and not item.get('declarations')
            rows.append({'name': item['name']['en'], 'kind': item['kind'], 'status': item['amountStatus'],
                         'amount': item['amount'], 'quantity': item['quantity'], 'strengthBasis': item['strengthBasis'],
                         'declarations': item.get('declarations', []), 'quantityOrigin': item.get('quantityOrigin')})
        for summary in product['summaries']:
            matching = [s for s in record['sections'] if s['code'] == summary['sectionCode'] and s['id'] == summary['sectionId'] and s['text'] == summary['sourceText']]
            assert matching, (slug, 'source summary truncated or changed')
            assert summary['sourceText'] in summary['text']['en']
            assert summary['scope'] == 'label-wide'
        boxed_source = [s for s in record['sections'] if s['code'] == '34066-1' and s['text'].strip()]
        assert len(boxed_source) == len(product['boxedWarnings'])
        indications = [s for s in record['sections'] if (s['code'] == '34067-9' or '34067-9' in s['parent_codes']) and s['text']]
        for section in indications:
            assert section['text'] in product['indication']['en'], (slug, 'indication truncation')
        saved = save_product(empty_wallet(), product)
        exported = json.dumps(saved, ensure_ascii=False, allow_nan=False)
        restored = valid_wallet(json.loads(exported))
        assert restored == saved
        assert restored['entries'][0]['product'] == product
        wallet_path = slug + '-wallet-' + (product['ndc'] or str(len(report['products']))) + '.json'
        (OUT / wallet_path).write_text(exported)
        report['products'].append({'id': product['id'], 'ndc': product['ndc'], 'packageNdcs': product['packageNdcs'],
             'name': product['name']['en'], 'form': product['form']['en'], 'routes': product['routes'],
             'release': product['release'], 'strength': product['strength']['en'],
             'ingredients': rows, 'excipientStatus': dict(Counter(i['amountStatus'] for i in product['ingredients'] if i['kind'] == 'excipient')),
             'boxedCount': len(product['boxedWarnings']), 'indicationChars': len(product.get('indication', {}).get('en', '')),
             'summaryCount': len(product['summaries']), 'summaryChars': sum(len(x['sourceText']) for x in product['summaries']),
             'inactiveNarrativeCount': len(product['inactiveNarrative']), 'walletBytes': len(exported.encode()), 'walletFile': wallet_path,
             'summariesFullSourcePreserved': True, 'quantitiesExactSourcePreserved': True, 'walletRoundTrip': True})
    report['checks'] = ['exact search label selection', 'separate structured product identities', 'complete numerator/denominator before confirmed',
        'basis inline when substance differs', 'raw quantities and declarations unchanged', 'full selected source section text retained',
        'all boxed sections retained', 'full indication text retained', 'valid_wallet → save_product → JSON → valid_wallet exact round trip']
    (OUT / (slug + '-audit.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2))
    return report

if '--child-only' in sys.argv:
    archive = OUT / 'exploratory-children-cold-combo'
    archive.mkdir(exist_ok=True)
    for p in list(OUT.glob('children-tylenol*')):
        if not any(x in p.name for x in ('candidates', '-search')):
            p.rename(archive / p.name)
    with patch('composition.fetch', side_effect=capture):
        results = [run(CASES[1])]
else:
    with patch('composition.fetch', side_effect=capture), ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, CASES))
    (OUT / 'AUDIT_MANIFEST.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
for item in results:
    print(json.dumps({k: item.get(k) for k in ('case', 'query', 'setid', 'outcome', 'parsedProducts', 'exactProducts', 'partProducts', 'reason')}, ensure_ascii=False), flush=True)
    for p in item['products']:
        print(json.dumps({k: p[k] for k in ('ndc','form','strength','excipientStatus','boxedCount','summaryCount','walletBytes')}, ensure_ascii=False), flush=True)
