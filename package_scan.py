"""US package lookup. A barcode suggests an NDC, never a medication identity."""
import io
import json
import re
from urllib.parse import urlencode

from composition import BASE, SourceError, fetch

NDC_LAYOUTS = {(4, 4, 2), (5, 3, 2), (5, 4, 1)}
MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 16_000_000


def manual_ndc(value):
    value = value.strip()
    if not re.fullmatch(r'[0-9]{4,5}-[0-9]{3,4}-[0-9]{1,2}', value):
        raise ValueError('Enter the package code with hyphens.')
    fields = value.split('-')
    sizes = tuple(map(len, fields))
    if sizes in NDC_LAYOUTS:
        return (value,)
    if sizes == (5, 4, 2):
        # An 11-digit billing NDC can have more than one reverse mapping.
        candidates = []
        for index in range(3):
            if fields[index].startswith('0'):
                parts = fields.copy()
                parts[index] = parts[index][1:]
                candidates.append('-'.join(parts))
        if candidates:
            return tuple(candidates)
    raise ValueError('Unsupported package code layout.')


def barcode_ndcs(value, format_name, symbology=''):
    if format_name in {'UPCA', 'EAN13'}:
        digits = value if re.fullmatch(r'[0-9]{12,13}', value) else ''
    elif format_name in {'DataMatrix', 'Code128'} and symbology in {']d2', ']C1'}:
        match = re.match(r'(?:\(01\)|01)([0-9]{14})', value)
        digits = match[1] if match else ''
    else:
        return ()
    if len(digits) not in (12, 13, 14):
        return ()
    if sum(int(c) * (3 if i % 2 else 1) for i, c in enumerate(reversed(digits))) % 10:
        return ()
    gtin = digits.zfill(14)
    if not gtin.startswith('003'):
        return ()
    raw = gtin[3:-1]
    return tuple(f'{raw[:x]}-{raw[x:x+y]}-{raw[x+y:]}' for x, y, _ in sorted(NDC_LAYOUTS))


def scan_photo(raw):
    from PIL import Image, ImageOps
    import zxingcpp

    if not raw or len(raw) > MAX_BYTES:
        raise ValueError('Unsupported photo size.')
    try:
        with Image.open(io.BytesIO(raw), formats=['JPEG', 'PNG', 'WEBP']) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError('Unsupported photo size.')
            image = ImageOps.exif_transpose(image)
            image.thumbnail((2300, 2300))
            codes = zxingcpp.read_barcodes(
                image.convert('L'),
                formats=(zxingcpp.BarcodeFormat.UPCA, zxingcpp.BarcodeFormat.EAN13,
                         zxingcpp.BarcodeFormat.DataMatrix, zxingcpp.BarcodeFormat.Code128),
            )
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError('Unreadable image.') from exc
    matches = {
        result for code in codes if code.valid
        if (result := barcode_ndcs(code.text, code.format.name, code.symbology_identifier))
    }
    if len(matches) != 1:
        raise ValueError('Expected one supported US pharmaceutical barcode.')
    return next(iter(matches))


def package_matches(candidates, load_label):
    """Show only exact package codes explicitly present on returned structured SPL products."""
    found = []
    for ndc in candidates:
        url = BASE + '/spls.json?' + urlencode({'ndc': ndc, 'pagesize': 20})
        try:
            response = json.loads(fetch(url))
            rows = response['data']
            total = int(response['metadata']['total_elements'])
            if not isinstance(rows, list) or len(rows) != total or len(rows) > 20:
                raise ValueError('Incomplete package matches')
            ids = list(dict.fromkeys(row['setid'] for row in rows))
            if any(not isinstance(value, str) for value in ids):
                raise ValueError('Invalid label ID')
        except (ValueError, KeyError, TypeError) as exc:
            raise SourceError('Unreadable DailyMed package response.') from exc
        for setid in ids:
            try:
                record = load_label(setid)
            except ValueError as exc:
                raise SourceError('Invalid label ID.') from exc
            for i, product in enumerate(record['products']):
                if ndc in product.get('package_ndcs', ()):
                    found.append((record, i, ndc))
    return found
