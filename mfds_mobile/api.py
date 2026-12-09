"""Small Python adapter for the mobile app's source-bound MFDS data contracts.

Snapshot results are dated product identities, never current label amounts.
Product details and barcode identity always require the exact official record.
"""

from __future__ import annotations

import io
import os
import re
import unicodedata
from urllib.parse import parse_qs, urlsplit

from .barcodes import canonical_barcode, search_barcode
from .mfds_live import CODE
from .worker import candidate, get_product as _get_product, search_page

MAX_IMAGE_BYTES = 8 * 1024 * 1024
MAX_IMAGE_PIXELS = 16_000_000


def search(query, name_type='all', page=1, source='snapshot', product='', *, service_key=None):
    """Return mobile candidate rows plus source coverage and pagination metadata.

``name_type`` accepts all, both, brand, active/generic, or excipient. The
snapshot covers only its stated dated roster; it does not verify current use.
"""
    if not isinstance(query, str):
        raise ValueError('Invalid search query')
    query = ' '.join(unicodedata.normalize('NFKC', query).split())
    name_type = 'generic' if name_type == 'active' else name_type
    ingredient_search = name_type in {'all', 'generic', 'excipient'}
    minimum, maximum = (1, 500) if ingredient_search else (2, 100)
    if (not minimum <= len(query) <= maximum
            or sum(char.isalnum() for char in query) < minimum
            or name_type not in {'all', 'both', 'brand', 'generic', 'excipient'}):
        raise ValueError('Invalid search query')
    page_limit = 3000 if source == 'snapshot' or name_type in {'all', 'excipient'} else 999
    if (source not in {'snapshot', 'live'} or isinstance(page, bool)
            or not isinstance(page, int) or not 1 <= page <= page_limit):
        raise ValueError('Invalid search source or page')
    if (not isinstance(product, str) or len(product) > 100
            or product and (name_type != 'excipient' or sum(char.isalnum() for char in product) < 2)):
        raise ValueError('Invalid product filter')
    request = {'query': query, 'nameType': name_type, 'page': page, 'product': product,
               'source': source}
    key = os.environ.get('MFDS_SERVICE_KEY', '').strip() if service_key is None else service_key
    return search_page(request, key)


def get_product(code, *, service_key=None):
    """Return one exact normalized mobile product, a partial record, or None."""
    if not isinstance(code, str) or not CODE.fullmatch(code):
        raise ValueError('A nine-digit MFDS item identifier is required')
    key = os.environ.get('MFDS_SERVICE_KEY', '').strip() if service_key is None else service_key
    return _get_product(code, key)


def parse_scan(raw):
    """Extract a validated GTIN or an exact official MFDS QR item identifier.

Never visit a QR address. Preserve nonzero packaging indicators and never
convert a GTIN into an assumed product identifier. Return None when unsupported.
"""
    if not isinstance(raw, str) or len(raw) > 2048:
        return None
    value = unicodedata.normalize('NFKC', raw).strip()
    try:
        return {'kind': 'barcode', 'gtin': canonical_barcode(re.sub(r'[ -]', '', value))}
    except ValueError:
        pass
    gs1 = re.sub(r'^\](?:d2|C1|Q3)', '', value).removeprefix('\x1d')
    match = re.match(r'^(?:\(01\)|01)([0-9]{14})(?=$|\(|\x1d|[0-9A-Za-z])', gs1)
    if match:
        try:
            return {'kind': 'barcode', 'gtin': canonical_barcode(match[1])}
        except ValueError:
            return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.port:
            return None
        query = parse_qs(parsed.query, keep_blank_values=True)
        if parsed.hostname == 'nedrug.mfds.go.kr' and parsed.path == '/pbp/CCBBB01/getItemDetail':
            codes = query.get('itemSeq', [])
            if len(codes) == 1 and CODE.fullmatch(codes[0]):
                return {'kind': 'item', 'id': codes[0]}
        match = re.match(r'^/01/([0-9]{14})(?:/|$)', parsed.path)
        if match:
            return {'kind': 'barcode', 'gtin': canonical_barcode(match[1])}
    except (ValueError, TypeError):
        pass
    return None


def scan_photo(raw):
    """Read one supported code from an image, with the web scan's size limits."""
    from PIL import Image, ImageOps
    import zxingcpp

    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError('Unsupported photo size')
    try:
        with Image.open(io.BytesIO(raw), formats=['JPEG', 'PNG', 'WEBP']) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ValueError('Unsupported photo size')
            image = ImageOps.exif_transpose(image)
            image.thumbnail((2300, 2300))
            codes = zxingcpp.read_barcodes(image.convert('L'))
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('Unreadable image') from exc
    matches = {(item['kind'], item.get('gtin') or item.get('id'))
               for code in codes if code.valid and (item := parse_scan(code.text))}
    if len(matches) != 1:
        raise ValueError('Photograph one supported medicine package barcode or MFDS QR code')
    kind, identifier = next(iter(matches))
    return {'kind': kind, 'gtin' if kind == 'barcode' else 'id': identifier}


def barcode_matches(gtin):
    """Return candidates only after exact current official standard-code checks."""
    return [candidate(row) for row in search_barcode(canonical_barcode(gtin))]
