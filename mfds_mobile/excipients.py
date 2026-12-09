"""Find exact excipient names in the public MFDS product registry and labels."""

from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from http.client import HTTPException
from pathlib import Path
import json
import os
import re
from tempfile import NamedTemporaryFile
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from .transport import build_opener
from .mfds_live import CODE, MFDSUnavailable, NoRedirect, normalized
from .mfds_public import BASE, MAX_BYTES, PAGE_SIZE, _SearchPage, _parse_page
from .mfds_public_detail import _listed_names, load_detail


LEXICON_URL = 'https://nedrug.mfds.go.kr/pbp/CCBBI01/getList'
ALIASES_PATH = Path(__file__).with_name('ingredientAliases.json')
STANDARD_NAMES_PATH = Path(__file__).with_name('mfds-standard-names.json')
DEFAULT_INDEX = Path(__file__).with_name('ingredient-index.sqlite3')
HANGUL = re.compile('[가-힣]')
ELLIPSIS = re.compile(r'\.{3,}|…')
MATERIAL_CODE = re.compile(r'\s*\[[A-Z0-9]+\]\s*$')
LOCANT = r"(?:[0-9]{1,3}|[NOSP]['′]?)"
LOCANT_COMMAS = re.compile(rf'(^|[,，])(\s*{LOCANT}(?:[,，]\s*{LOCANT})+)(?=\s*-)')
LOCANT_COMMA = '\ue000'
MAX_DETAIL_CHECKS = PAGE_SIZE
MAX_LIVE_PAGE = 999
MAX_FILTERED_EXPORT_ROWS = 100
MAX_FILTERED_EXPORT_BYTES = 1_000_000
REGISTRY_TERMS = {'폴리소르베이트80': '폴리소르베이트 80', '폴리소르베이트20': '폴리소르베이트 20'}


def material_key(value):
    return ''.join(unicodedata.normalize('NFKC', value).casefold().split())


def alias_index(path=ALIASES_PATH):
    try:
        groups = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(groups, list):
        return {}
    by_key = {}
    for group in groups:
        if not group or not isinstance(group, list) or not all(isinstance(name, str) and name for name in group):
            continue
        names = tuple(group)
        for name in names:
            by_key[material_key(name)] = names
    return by_key


ALIASES = alias_index()


def standard_name_index(path=STANDARD_NAMES_PATH):
    try:
        groups = json.loads(path.read_text(encoding='utf-8'))['entries']
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    if not isinstance(groups, list):
        return {}
    by_key = {}
    for pair in groups:
        if (not isinstance(pair, list) or len(pair) != 2
                or not all(isinstance(name, str) and name.strip() for name in pair)
                or not HANGUL.search(pair[0]) or HANGUL.search(pair[1])):
            continue
        names = tuple(pair)
        for name in names:
            by_key.setdefault(material_key(name), set()).add(names)
    return {key: next(iter(names)) for key, names in by_key.items() if len(names) == 1}


STANDARD_NAMES = standard_name_index()


def known_material(query):
    key = material_key(query)
    return ALIASES.get(key) or STANDARD_NAMES.get(key)


def fetch_html(url, timeout):
    try:
        request = Request(url, headers={'Accept': 'text/html'})
        with build_opener(NoRedirect()).open(request, timeout=timeout) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError()
        return raw.decode('utf-8')
    except (OSError, HTTPException, ValueError):
        raise MFDSUnavailable('Public MFDS material lookup unavailable') from None


class LexiconPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.table = self.body = False
        self.row = self.cell = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == 'table' and 'tb_list' in dict(attrs).get('class', '').split():
            self.table = True
        if self.table and tag == 'tbody':
            self.body = True
        if self.body and tag == 'tr':
            self.row = []
        if self.row is not None and tag == 'td':
            self.cell = []

    def handle_data(self, text):
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if tag == 'td' and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        if tag == 'tr' and self.row is not None:
            if len(self.row) == 9:
                self.rows.append(self.row)
            self.row = None
        if tag == 'tbody':
            self.body = False
        if tag == 'table':
            self.table = False


def lexical_names(query):
    """Use Korean source terms only if an exact bilingual dictionary entry supports them."""
    if names := known_material(query):
        term = names[0]
        return REGISTRY_TERMS.get(material_key(term), term), names
    if HANGUL.search(query):
        return query, (query,)
    url = LEXICON_URL + '?' + urlencode({'searchGbn': 'ingrEngName', 'search': query,
                                        'page': 1, 'limit': 10, 'searchYn': 'true'})
    try:
        parser = LexiconPage()
        parser.feed(fetch_html(url, 3))
        parser.close()
    except (MFDSUnavailable, ValueError):
        return query, (query,)
    match_key = material_key(query)
    korean = {}
    for row in parser.rows:
        if not HANGUL.search(row[1]) or match_key not in {material_key(row[2]), material_key(row[8])}:
            continue
        label_name = MATERIAL_CODE.sub('', row[1]).strip()
        standard_name = row[7] if HANGUL.search(row[7]) else label_name
        korean.setdefault(standard_name, set()).add(label_name)
    if len(korean) == 1:
        standard_name, labels = next(iter(korean.items()))
        return standard_name, (query, standard_name, *sorted(labels))
    return query, (query,)


def listed_excipients(text):
    """Retain uncut, complete comma-delimited names from the official excipient column."""
    if not text:
        return (), text == ''
    if LOCANT_COMMA in text:
        return (), False
    text = LOCANT_COMMAS.sub(lambda match: match[1] + match[2].replace(',', LOCANT_COMMA).replace('，', LOCANT_COMMA), text)

    def names_from(value):
        return tuple(name.replace(LOCANT_COMMA, ',') for name in _listed_names(f'첨가제:{value}', '첨가제'))

    marker = ELLIPSIS.search(text)
    if not marker:
        names = names_from(text)
        return names, bool(names)
    visible = text[:marker.start()]
    for end in reversed([index for index, char in enumerate(visible) if char in ',，']):
        if names := names_from(visible[:end]):
            return names, False
    return (), False


def registry_parameters(term, product, page):
    parameters = {'searchYn': 'true', 'makeMaterialGb': '01', 'page': page}
    if product:
        product_field = 'itemSeq' if CODE.fullmatch(product) else 'itemName' if HANGUL.search(product) else 'itemEngName'
        parameters[product_field] = product
    else:
        parameters['ingrName1' if HANGUL.search(term) else 'ingrEngName'] = term
    return parameters


def registry_material_page(term, product, page):
    # The ingredient filter can exclude a correctly labeled product. When a product
    # is specified, start with that official identity and inspect its composition.
    parameters = registry_parameters(term, product, page)
    html = fetch_html(BASE + '?' + urlencode(parameters), 8)
    try:
        # The public parser verifies product identity and authorization. The raw
        # excipient column is read separately from the same, bounded response.
        rows, more = _parse_page(html, 'material', term, page)
        raw_page = _SearchPage()
        raw_page.feed(html)
        raw_page.close()
    except (ValueError, TypeError):
        raise MFDSUnavailable('Public MFDS material results could not be verified') from None
    if product:
        if CODE.fullmatch(product):
            rows = [row for row in rows if row['ITEM_SEQ'] == product]
        else:
            key = normalized(product)
            field = 'ITEM_ENG_NAME' if 'itemEngName' in parameters else 'ITEM_NAME'
            rows = [row for row in rows if key in normalized(row.get(field, ''))]
    by_code = {}
    conflicts = set()
    for raw in raw_page.results:
        code = raw['품목기준코드']
        cell = raw.get('첨가제')
        if code in by_code and by_code[code] != cell:
            conflicts.add(code)
        by_code[code] = cell
    return [(row, None if row['ITEM_SEQ'] in conflicts else by_code.get(row['ITEM_SEQ']))
            for row in rows], more, raw_page.total


def filtered_export(term, product, total):
    """Get complete rosters from the UI's filtered export for a small result set."""
    if not 0 < total <= MAX_FILTERED_EXPORT_ROWS:
        return {}
    parameters = {**registry_parameters(term, product, 1), 'ExcelRowdata': 0,
                  'ExcelRowdata2': 0, 'excelSearchCnt': total}
    request = Request(BASE + '/getExcel', data=urlencode(parameters).encode('ascii'),
                      headers={'Accept': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, application/vnd.ms-excel, */*',
                               'Referer': BASE})
    try:
        from .ingredient_index import _export_rows
        with build_opener(NoRedirect()).open(request, timeout=4) as response:
            if not response.getheader('Content-Type', '').lower().startswith('application/'):
                return {}
            raw = response.read(MAX_FILTERED_EXPORT_BYTES + 1)
        if len(raw) > MAX_FILTERED_EXPORT_BYTES:
            return {}
        with NamedTemporaryFile() as file:
            file.write(raw)
            file.flush()
            rows = {}
            for row in _export_rows(Path(file.name)):
                code = row.get('A', '')
                if not CODE.fullmatch(code) or code in rows or len(rows) >= total:
                    return {}
                rows[code] = row
    except (OSError, HTTPException, ImportError, ValueError, BadZipFile, ParseError):
        return {}
    return rows if len(rows) == total else {}


def exported_excipients(rows, pending, targets):
    matches = {}
    for code, item in pending.items():
        row = rows.get(code)
        if (not row or row.get('I') != '정상' or row.get('J') or row.get('O') != '완제의약품'
                or normalized(row.get('B', '')) != normalized(item['ITEM_NAME'])
                or normalized(row.get('D', '')) != normalized(item['ENTP_NAME'])):
            continue
        names, complete = listed_excipients(row.get('L', ''))
        exact = [name for name in names if material_key(name) in targets]
        if exact or complete:
            matches[code] = exact
    return matches


def verify_exact_label(row, targets):
    try:
        detail = load_detail(row['ITEM_SEQ'], 'ko')
    except MFDSUnavailable:
        return None
    if (normalized(detail['name']) != normalized(row['ITEM_NAME'])
            or normalized(detail['maker']) != normalized(row['ENTP_NAME'])):
        return None
    return [item['name'] for item in detail['excipients'] if material_key(item['name']) in targets]


def indexed_excipients(query, page, product, names):
    configured_path = os.environ.get('MFDS_INGREDIENT_INDEX', '').strip()
    try:
        from .ingredient_index import IndexUnavailable, search_index
        if configured_path:
            path = Path(configured_path)
        else:
            from .ingredient_index import default_index_path
            path = default_index_path()
        if not path.is_file():
            return None
    except IndexUnavailable:
        return None
    except ImportError:
        return None

    try:
        rows, more = search_index(query, page, product, aliases=names, path=path)
        if rows or more:
            return rows, more, 0
        if page > 1:
            first_page, _ = search_index(query, 1, product, aliases=names, path=path)
            if first_page:
                return [], False, 0
    except IndexUnavailable:
        return None
    return None


def search_excipients(query, page, product=''):
    reviewed = known_material(query) or (query,)
    initial = indexed_excipients(query, page, product, reviewed)
    if initial is not None:
        return initial
    if page > MAX_LIVE_PAGE:
        return [], False, 0
    term, names = lexical_names(query)
    if names != reviewed:
        resolved = indexed_excipients(query, page, product, names)
        if resolved is not None:
            return resolved
    targets = {material_key(name) for name in names}
    candidates, more, total = registry_material_page(term, product, page)
    matches, pending = {}, {}
    exact_product = CODE.fullmatch(product) is not None
    for row, text in candidates:
        code = row['ITEM_SEQ']
        listed, complete = listed_excipients(text)
        proven = [name for name in listed if material_key(name) in targets]
        if proven:
            matches[code] = proven
        elif not complete or exact_product:
            pending[code] = row

    if 1 < len(pending) and total <= MAX_FILTERED_EXPORT_ROWS:
        from_export = exported_excipients(filtered_export(term, product, total), pending, targets)
        pending = {code: row for code, row in pending.items() if code not in from_export}
        matches.update((code, names) for code, names in from_export.items() if names)

    checks = list(pending.values())[:MAX_DETAIL_CHECKS]
    unverified = len(pending) - len(checks)
    if checks:
        with ThreadPoolExecutor(max_workers=len(checks)) as executor:
            checked = executor.map(verify_exact_label, checks, [targets] * len(checks))
            for row, names in zip(checks, checked):
                if names is None:
                    unverified += 1
                elif names:
                    matches[row['ITEM_SEQ']] = names

    result = {}
    for row, _ in candidates:
        code = row['ITEM_SEQ']
        if code in matches:
            result[code] = {**row, 'MATCHED_EXCIPIENTS': matches[code]}
    return list(result.values()), more and page < MAX_LIVE_PAGE, unverified
