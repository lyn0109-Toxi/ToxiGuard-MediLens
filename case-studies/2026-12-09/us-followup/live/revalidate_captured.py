"""Revalidate the captured live bytes after the indication-subsection repair.

No network: load_products uses the exact saved SPL, retaining the original
observation time. All quantities and indication bodies are compared directly
against the captured XML, independently of the adapter's section selection.
"""
from collections import Counter
from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import sys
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
slugs = ['tylenol-tablet', 'children-tylenol', 'metoprolol-er', 'tacrolimus',
         'tacrolimus-ointment', 'docetaxel', 'prednisolone-acetate', 'paxlovid-kit']
reports = []
representative_wallet = empty_wallet()
all_wallet = empty_wallet()
capacity = None

def text(node):
    return ' '.join(' '.join(node.itertext()).split()) if node is not None else ''

for slug in slugs:
    report = json.loads((OUT / (slug + '-audit.json')).read_text())
    raw = (OUT / (slug + '.xml')).read_bytes()
    source = json.loads((OUT / (slug + '.xml.source.json')).read_text())
    assert source['sha256'] == hashlib.sha256(raw).hexdigest()
    record = composition.parse_spl(raw, source['url'], source['observedAt'])
    root = ET.fromstring(raw)
    parents = {child: parent for parent in root.iter() for child in parent}
    original_indications = []
    for section in root.findall('.//h:section', NS):
        parent = section
        while parent is not None:
            code = parent.find('h:code', NS) if parent.tag == '{urn:hl7-org:v3}section' else None
            if code is not None and code.get('code') == '34067-9':
                body = text(section.find('h:text', NS))
                if body:
                    original_indications.append((text(section.find('h:title', NS)), body))
                break
            parent = parents.get(parent)
    with patch('medilens_us.load_label', return_value=deepcopy(record)):
        try:
            products = medilens_us.load_products(report['setid'])
        except medilens_us.USUnavailable as exc:
            assert slug == 'paxlovid-kit' and not record['products']
            assert isinstance(exc, medilens_us.UnsupportedProductStructure)
            report['postFixRevalidation'] = {'passed': True, 'network': False, 'outcome': 'unsupported-kit-fail-closed',
                'errorType': type(exc).__name__, 'sourceHashVerified': True,
                'partProducts': len(root.findall('.//h:part/h:partProduct', NS))}
            reports.append(report)
            (OUT / (slug + '-audit.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2))
            continue
    assert len({p['id'] for p in products}) == len(products)
    original_products = root.findall('.//h:manufacturedProduct/h:manufacturedProduct', NS)
    for product, item_report in zip(products, report['products']):
        original = next(p for p in original_products if p.find('h:code', NS).get('code') == product['sourceProductCode'])
        original_items = [i for i in original.findall('h:ingredient', NS) if i.get('classCode') in ('ACTIB','ACTIM','ACTIR','IACT')]
        assert len(original_items) == len(product['ingredients'])
        for xml_item, item in zip(original_items, product['ingredients']):
            assert text(xml_item.find('h:ingredientSubstance/h:name', NS)) == item['name']['en']
            assert xml_item.get('classCode') == item['splClass']
            for side in ('numerator', 'denominator'):
                node = xml_item.find('h:quantity/h:' + side, NS)
                expected = {key: node.get(key, '') if node is not None else '' for key in ('value','unit')}
                assert expected == item['quantity'][side], (slug, item['name'], expected)
            n, d = item['quantity']['numerator'], item['quantity']['denominator']
            if item['amountStatus'] == 'confirmed':
                assert Decimal(n['value']).is_finite() and Decimal(n['value']) >= 0 and n['unit']
                assert Decimal(d['value']).is_finite() and Decimal(d['value']) > 0 and d['unit']
                assert item['declarations'][0]['amount'] == n['value']
                assert item['declarations'][0]['unit'] == n['unit']
                if item['kind'] == 'active' and item['strengthBasis'].casefold() != item['name']['en'].casefold():
                    assert '(amount basis: '+item['strengthBasis']+')' in item['amount']['en']
                    assert '(amount basis: '+item['strengthBasis']+')' in product['strength']['en']
            else:
                assert item['amount'] is None and not item.get('declarations')
        for heading, body in original_indications:
            assert heading in product['indication']['en']
            assert body in product['indication']['en']
        for summary in product['summaries']:
            original_sections = [s for s in root.findall('.//h:section', NS)
                if s.get('ID','') == summary['sectionId'] and s.find('h:code',NS).get('code') == summary['sectionCode']]
            assert any(text(s.find('h:text',NS)) == summary['sourceText'] for s in original_sections), (slug, summary['sectionId'], summary['sectionTitle'])
            assert summary['sourceText'] in summary['text']['en']
        saved = save_product(empty_wallet(), product)
        encoded = json.dumps(saved, ensure_ascii=False, allow_nan=False)
        assert valid_wallet(json.loads(encoded)) == saved
        assert saved['entries'][0]['product'] == product
        wallet_path = slug + '-wallet-' + (product['ndc'] or str(len(report['products']))) + '.json'
        (OUT / wallet_path).write_text(encoded)
        item_report.update(indicationChars=len(product.get('indication',{}).get('en','')),
            indicationSections=[{'title':h,'chars':len(b)} for h,b in original_indications],
            walletBytes=len(encoded.encode()), walletFile=wallet_path,
            fullIndicationConditionsPreserved=True, sourceXmlQuantitiesVerified=True)
        if capacity is None:
            try:
                all_wallet = save_product(all_wallet, product)
            except ValueError as exc:
                capacity = {'entriesBeforeLimit': len(all_wallet['entries']), 'nextNdc': product['ndc'], 'message': str(exc)}
    representative_wallet = save_product(representative_wallet, products[0])
    (OUT / (slug + '-products.json')).write_text(json.dumps(products, ensure_ascii=False, indent=2))
    report['postFixRevalidation'] = {'passed': True, 'network': False, 'sourceHashVerified': True,
        'sourceXmlQuantityRows': sum(len(p['ingredients']) for p in products),
        'fullIndicationBodies': len(original_indications), 'allProductsSavedAndRestoredIndividually': True}
    (OUT / (slug + '-audit.json')).write_text(json.dumps(report, ensure_ascii=False, indent=2))
    reports.append(report)

representative_encoded = json.dumps(representative_wallet,ensure_ascii=False,allow_nan=False)
assert valid_wallet(json.loads(representative_encoded)) == representative_wallet
(OUT / 'representative-seven-wallet.json').write_text(representative_encoded)
result = {'supportedLabels': sum(x['outcome']=='loaded' for x in reports),
          'supportedProducts': sum(len(x['products']) for x in reports), 'unsupportedKits': 1,
          'allQuantityRows': sum(sum(len(p['ingredients']) for p in x['products']) for x in reports),
          'representativeWalletEntries': len(representative_wallet['entries']),
          'representativeWalletBytes': len(representative_encoded.encode()),
          'allVariantWalletCapacity': capacity,
          'dailyMedMaxConcurrency': 2, 'postFixValidationUsesCapturedExactBytes': True,
          'checks': ['raw XML numerator/denominator exact', 'no guessed missing quantity',
                     'ACTIR/ACTIM basis visible in amount and strength', 'all child indication conditions retained',
                     'summary full original text retained', 'all supported products individually valid/save/export/restore',
                     'seven-route/form representatives saved/restored together', 'KIT PARTS never merged into medicine']}
(OUT / 'AUDIT_MANIFEST.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2))
(OUT / 'FINAL_VALIDATION.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))
