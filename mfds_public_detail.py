"""Read the public MFDS composition of one exact, current medicine item."""
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import unicodedata
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from mfds_live import BASIS, CODE, MFDSUnavailable, UNITS


_HOST = 'nedrug.mfds.go.kr'
_DETAIL = '/pbp/CCBBB01/getItemDetail'
_CACHE = '/pbp/CCBBB01/getItemDetailCache'
_MAX_BYTES = 8_000_000
_ERROR = 'MFDS public product composition unavailable'
_ROW_JSON = re.compile(r'^\s*var aasda\s*=\s*({[^\r\n]+});\s*$', re.M)
_DECIMAL = re.compile(r'[0-9]{1,9}(?:\.[0-9]{1,9})?')
_PHYSICAL_WEIGHT = r'[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?\s*(?:밀리그램|그램|mg|g)'
_PER_UNIT = re.compile(
    rf'(?:이\s*약\s*)?1\s*(정|캡슐)'
    rf'(?:\s*\(\s*{_PHYSICAL_WEIGHT}\s*\)|\s*당(?:\s*{_PHYSICAL_WEIGHT})?)?'
    r'\s*(?:중\s*[-–]?)?',
    re.I,
)
_PER_MEASURE = re.compile(r'(?:이\s*약\s*)?(1|10|100)\s*(밀리리터|ml|그램|g)\s*(?:당|중\s*[-–]?)?', re.I)
_LABELED_FORMS = (
    ('INJECTION PEN', re.compile(r'프리필드\s*펜')),
    ('ORAL LIQUID', re.compile(
        r'경구\s*(?:용|투여용)?\s*(?:액제?|용액제?|현탁액제?|시럽제?|솔루션)|(?:내복|오랄)\s*액(?:제)?'
    )),
    ('OPHTHALMIC DROPS', re.compile(r'점안\s*(?:용\s*)?(?:액제?|현탁액제?)')),
    ('TOPICAL CREAM', re.compile(r'(?:외용|피부용)\s*크림(?:제)?')),
)
_TABLET_APPEARANCE = re.compile(r'(?:정제|코팅정|장용정|서방정|붕해정)\s*\.?$')
_CAPSULE_APPEARANCE = re.compile(r'캡슐(?:제)?\s*\.?$')
_OINTMENT_APPEARANCE = re.compile(r'연고(?:제)?\s*\.?$')
_OCULAR_OINTMENT = re.compile(r'(?:점안|안과용|안)\s*연고')
_DRY_SYRUP = re.compile(r'건조\s*시럽')
_POWDER_APPEARANCE = re.compile(r'분말|과립')
_VIAL_APPEARANCE = re.compile(r'바이알|(?<![A-Za-z])vial(?![A-Za-z])', re.I)


def _clean(value):
    return ' '.join(value.split()) if isinstance(value, str) else ''


def _source_url(url, item_code):
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != _HOST or parsed.fragment:
        return False
    query = parse_qs(parsed.query, keep_blank_values=True)
    if parsed.path == _DETAIL:
        return query == {'itemSeq': [item_code]}
    if parsed.path == _CACHE and tuple(query) == ('cacheSeq',) and len(query['cacheSeq']) == 1:
        return re.fullmatch(rf'{item_code}aupdateTs[0-9 :.+-]+b', query['cacheSeq'][0]) is not None
    return False


class _DetailRedirect(HTTPRedirectHandler):
    def __init__(self, item_code):
        self.item_code = item_code

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not _source_url(newurl, self.item_code):
            return None
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _ProductPage(HTMLParser):
    """Collect the visible identity table and data scripts in the composition section."""

    def __init__(self):
        super().__init__()
        self.identity = {}
        self.rows = []
        self.sections = 0
        self.heading = ''
        self._basic = False
        self._row = None
        self._cell = None
        self._section_depth = 0
        self._heading = None
        self._script = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        if tag == 'div':
            if attrs.get('id') == 'scroll_02':
                self.sections += 1
            if self._section_depth or attrs.get('id') == 'scroll_02':
                self._section_depth += 1
        if tag == 'table' and 'dr_table_type1' in classes:
            self._basic = True
        elif self._basic and tag == 'tr':
            self._row = []
        elif self._row is not None and tag in ('th', 'td'):
            self._cell = []
        if self._section_depth and tag == 'h3' and 'cont_title2' in classes:
            self._heading = []
        if self._section_depth and tag == 'script':
            self._script = []

    def handle_data(self, data):
        if self._script is not None:
            self._script.append(data)
        elif self._heading is not None:
            self._heading.append(data)
        elif self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag == 'div' and self._section_depth:
            self._section_depth -= 1
        elif tag == 'h3' and self._heading is not None:
            self.heading = _clean(''.join(self._heading))
            self._heading = None
        elif tag == 'script' and self._script is not None:
            data = ''.join(self._script)
            self.rows.extend(json.loads(source) for source in _ROW_JSON.findall(data))
            self._script = None
        elif tag in ('th', 'td') and self._cell is not None:
            self._row.append(_clean(''.join(self._cell)))
            self._cell = None
        elif tag == 'tr' and self._row is not None:
            if len(self._row) == 2:
                label, value = self._row
                self.identity.setdefault(label, []).append(value)
            self._row = None
        elif tag == 'table' and self._basic:
            self._basic = False


def _listed_names(line, heading):
    fields = re.fullmatch(rf'{heading}\s*[:：]\s*(.+)', _clean(line))
    if not fields:
        return ()
    open_brackets = {'(': ')', '[': ']', '{': '}'}
    end = []
    start = 0
    names = []
    value = fields[1]
    for index, char in enumerate(value):
        if char in open_brackets:
            end.append(open_brackets[char])
        elif char in open_brackets.values():
            if not end or end.pop() != char:
                return ()
        elif char in ',，' and not end:
            names.append(value[start:index].strip())
            start = index + 1
    names.append(value[start:].strip())
    if end or any(not name or len(name) > 250 for name in names):
        return ()
    return tuple(dict.fromkeys(names))


def _basis(value, lang):
    text = unicodedata.normalize('NFKC', _clean(value))
    single = _PER_UNIT.fullmatch(text)
    if single:
        form = 'TABLET' if single[1] == '정' else 'CAPSULE'
        return '1', BASIS[single[1]][0 if lang == 'ko' else 1], form
    measure = _PER_MEASURE.fullmatch(text)
    if measure:
        unit = 'g' if measure[2].lower() in ('그램', 'g') else 'mL'
        return measure[1], unit, ''
    return '', '', ''


def _display_form(product_name, appearances, basis_form):
    """Classify explicitly stated forms without using a liquid strength as route evidence."""
    name = unicodedata.normalize('NFKC', product_name)
    appearance = unicodedata.normalize('NFKC', appearances[0]) if len(appearances) == 1 else ''
    forms = {form for form, evidence in _LABELED_FORMS
             if evidence.search(name) or evidence.search(appearance)}
    powder = _POWDER_APPEARANCE.search(appearance)
    if powder or _DRY_SYRUP.search(name):
        forms.discard('ORAL LIQUID')
    if powder and _DRY_SYRUP.search(name):
        forms.add('DRY SYRUP')
    if '주사' in name and _VIAL_APPEARANCE.search(appearance):
        forms.add('INJECTION VIAL')
    if _OINTMENT_APPEARANCE.search(appearance) and not (_OCULAR_OINTMENT.search(name) or _OCULAR_OINTMENT.search(appearance)):
        forms.add('TOPICAL OINTMENT')
    if _TABLET_APPEARANCE.search(appearance):
        forms.add('TABLET')
    if _CAPSULE_APPEARANCE.search(appearance):
        forms.add('CAPSULE')
    if basis_form:
        forms.add(basis_form)
    return next(iter(forms)) if len(forms) == 1 else ''


def _ingredient(name, value='', unit='', count='', basis=''):
    return {'name': name, 'quantity': {'numerator': {'value': value, 'unit': unit},
                                      'denominator': {'value': count, 'unit': basis}}}


def _ingredients(rows, lang):
    excipients = {}
    by_name = {}
    roster = {}
    for row in rows:
        excipients.update(dict.fromkeys(_listed_names(row.get('ingrSubName'), '첨가제')))
        roster.update(dict.fromkeys(_listed_names(row.get('ingrMainName'), '유효성분')))
        by_name.setdefault(_clean(row.get('ingrName')), []).append(row)
    declarations = {_clean(row.get('totqyCont')) for row in rows}
    repeated_rosters = {frozenset(_listed_names(row.get('ingrMainName'), '유효성분')) for row in rows}
    common = _basis(next(iter(declarations)), lang) if len(declarations) == 1 else ('', '', '')
    count, denominator_unit, form = common
    # Do not collapse repeat ingredients or combine distinct formulation components.
    comparable = (bool(count) and len(repeated_rosters) == 1 and set(roster) == set(by_name)
                  and all(len(entries) == 1 for entries in by_name.values()))
    actives = []
    for name in roster:
        row = by_name[name][0] if comparable else {}
        amount = _clean(row.get('ingrTotqy'))
        unit = UNITS.get(unicodedata.normalize('NFKC', _clean(row.get('ingrUnitName'))))
        if unit and _DECIMAL.fullmatch(amount) and any(c in '123456789' for c in amount) and not (
            _clean(row.get('ingrInfo')) or _clean(row.get('remark'))
        ):
            actives.append(_ingredient(name, amount, unit, count, denominator_unit))
        else:
            actives.append(_ingredient(name))
    return actives, [_ingredient(name) for name in excipients if name not in roster], form


def parse_detail(raw, item_code, lang):
    """Parse an exact item using its official public detail response bytes."""
    if (not isinstance(item_code, str) or not CODE.fullmatch(item_code)
            or not isinstance(raw, bytes) or len(raw) > _MAX_BYTES):
        raise MFDSUnavailable(_ERROR)
    page = _ProductPage()
    try:
        page.feed(raw.decode('utf-8-sig'))
        page.close()
    except (ValueError, TypeError, RecursionError) as exc:
        raise MFDSUnavailable(_ERROR) from exc
    identity = page.identity
    name, maker = identity.get('제품명', []), identity.get('업체명', [])
    if (
        page.sections != 1 or page.heading != '원료약품 및 분량'
        or identity.get('품목기준코드') != [item_code]
        or identity.get('전문/일반') not in (['일반의약품'], ['전문의약품'])
        or identity.get('취소/취하구분') or identity.get('취소/취하일자')
        or len(name) != 1 or not name[0] or len(maker) != 1 or not maker[0]
        or not page.rows or any(not isinstance(row, dict) or row.get('itemSeq') != item_code for row in page.rows)
    ):
        raise MFDSUnavailable(_ERROR)
    actives, excipients, basis_form = _ingredients(page.rows, lang)
    if not actives:
        raise MFDSUnavailable(_ERROR)
    form = _display_form(name[0], identity.get('성상', ()), basis_form)
    return {'item_code': item_code, 'name': name[0], 'maker': maker[0],
            'actives': actives, 'excipients': excipients, 'form': form}


def load_detail(item_code, lang):
    """Fetch the public item detail by exact nine-digit code, without credentials."""
    if not isinstance(item_code, str) or not CODE.fullmatch(item_code):
        raise MFDSUnavailable(_ERROR)
    url = f'https://{_HOST}{_DETAIL}?' + urlencode({'itemSeq': item_code})
    request = Request(url, headers={'Accept': 'text/html', 'User-Agent': 'MediLens/1.0'})
    try:
        with build_opener(_DetailRedirect(item_code)).open(request, timeout=8) as response:
            if not _source_url(response.geturl(), item_code):
                raise MFDSUnavailable(_ERROR)
            raw = response.read(_MAX_BYTES + 1)
    except (OSError, HTTPException, ValueError) as exc:
        raise MFDSUnavailable(_ERROR) from exc
    return parse_detail(raw, item_code, lang)
