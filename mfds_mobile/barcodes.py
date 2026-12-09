"""Resolve a scanned GTIN only through exact official MFDS standard codes."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
import re
from urllib.parse import urlencode
from urllib.request import Request

from .transport import build_opener
from .mfds_live import MFDSUnavailable, normalized
from .mfds_public import _search_page
from .mfds_public_detail import _DetailRedirect, _MAX_BYTES, _ProductPage, _source_url


_GTIN = re.compile(r'(?:[0-9]{8}|[0-9]{12,14})')
_ERROR = 'Official MFDS barcode identity unavailable'


def canonical_barcode(value):
    """Validate the GS1 check digit and preserve nonzero packaging indicators."""
    if not isinstance(value, str) or not _GTIN.fullmatch(value) or not any(c != '0' for c in value):
        raise ValueError('Invalid GTIN')
    total = sum(int(char) * (3 if index % 2 == 0 else 1)
                for index, char in enumerate(reversed(value[:-1])))
    if (10 - total % 10) % 10 != int(value[-1]):
        raise ValueError('Invalid GTIN check digit')
    return value.zfill(14)


def _registry_barcode(gtin):
    # Leading zeroes are GTIN representation padding, not a packaging indicator.
    if gtin.startswith('000000'):
        return gtin[-8:]
    if gtin.startswith('00'):
        return gtin[-12:]
    return gtin[-13:] if gtin.startswith('0') else gtin


def _verify_row(row, gtin):
    code = row['ITEM_SEQ']
    url = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?' + urlencode({'itemSeq': code})
    request = Request(url, headers={'Accept': 'text/html', 'User-Agent': 'MediLens/1.0'})
    try:
        with build_opener(_DetailRedirect(code)).open(request, timeout=8) as response:
            if not _source_url(response.geturl(), code):
                raise ValueError('Unexpected detail identity URL')
            raw = response.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError('Oversized detail')
        return _verify_identity(raw, row, gtin)
    except (OSError, HTTPException, ValueError, TypeError, RecursionError) as exc:
        raise MFDSUnavailable(_ERROR) from exc


def _verify_identity(raw, row, gtin):
    """Read the full standard-code field; list cells can end in an ellipsis."""
    page = _ProductPage()
    page.feed(raw.decode('utf-8-sig'))
    page.close()
    identity = page.identity
    if (identity.get('품목기준코드') != [row['ITEM_SEQ']]
            or len(identity.get('제품명', [])) != 1
            or len(identity.get('업체명', [])) != 1
            or normalized(identity['제품명'][0]) != normalized(row['ITEM_NAME'])
            or normalized(identity['업체명'][0]) != normalized(row['ENTP_NAME'])
            or identity.get('전문/일반') not in (['일반의약품'], ['전문의약품'])):
        raise ValueError('Unverified barcode product identity')
    if identity.get('취소/취하구분') or identity.get('취소/취하일자'):
        return None
    declared = identity.get('표준코드')
    if not isinstance(declared, list) or len(declared) != 1:
        raise ValueError('Missing complete barcode declaration')
    if not declared[0]:
        return None
    codes = {canonical_barcode(value) for value in re.split(r'[,;\s]+', declared[0].strip())}
    return row if gtin in codes else None


def search_barcode(value):
    """Return only current finished medicines whose full GTIN matches exactly."""
    gtin = canonical_barcode(value)
    # stdrCodeName is the public registry's explicitly labeled 표준코드 input.
    # It may return substring hits, which the detail check below must reject.
    rows, more = _search_page('stdrCodeName', _registry_barcode(gtin), 1)
    if more or len(rows) > 4:
        raise MFDSUnavailable('Barcode search could not be verified completely')
    with ThreadPoolExecutor(max_workers=4) as pool:
        verified = list(pool.map(lambda row: _verify_row(row, gtin), rows))
    return list({row['ITEM_SEQ']: row for row in verified if row}.values())
