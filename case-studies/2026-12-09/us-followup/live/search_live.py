from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import threading
from unittest.mock import patch

ROOT = Path('/Users/leeyoung-nam/Desktop/ToxiGuard/Venture/MediLens')
sys.path.insert(0, str(ROOT))
import composition
import medilens_us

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
    ('tylenol-tablet', 'Tylenol Extra Strength', 'all'),
    ('children-tylenol', "Children's Tylenol", 'all'),
    ('metoprolol-er', 'Metoprolol succinate', 'active'),
    ('tacrolimus', 'Tacrolimus', 'active'),
    ('tacrolimus-ointment', 'Tacrolimus ointment', 'all'),
    ('docetaxel', 'Docetaxel', 'active'),
    ('prednisolone-acetate', 'Prednisolone acetate', 'active'),
    ('paxlovid-kit', 'Paxlovid', 'all'),
]

def run(case):
    slug, query, scope = case
    local.slug = slug
    result = medilens_us.search_products(query, scope=scope)
    (OUT / (slug + '-candidates.json')).write_text(json.dumps(result, ensure_ascii=False, indent=2))
    return {'case': slug, 'query': query, 'scope': scope,
            'total': result['metadata'].get('total_elements'), 'hasMore': result['hasMore'],
            'candidates': [{'setid': p['setid'], 'title': p['name']['en']} for p in result['products']]}

with patch('composition.fetch', side_effect=capture), ThreadPoolExecutor(max_workers=2) as pool:
    results = list(pool.map(run, CASES))
(OUT / 'SEARCH_MANIFEST.json').write_text(json.dumps(results, ensure_ascii=False, indent=2))
print(json.dumps(results, ensure_ascii=False, indent=2), flush=True)
