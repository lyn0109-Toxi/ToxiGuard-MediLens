"""Search the public MFDS finished-medicine registry without an API key."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode
from urllib.request import Request

from .transport import build_opener
from .mfds_live import CODE, MFDSUnavailable, NoRedirect, normalized

BASE = 'https://nedrug.mfds.go.kr/searchDrug'
PAGE_SIZE = 15
MAX_BYTES = 1_000_000
RESULT_FIELDS = {
    '제품명', '제품영문명', '업체명', '품목기준코드', '취소/취하구분',
    '취소/취하일자', '주성분', '주성분영문명', '완제/원료구분',
}
RESULT_LINK = re.compile(r'/pbp/CCBBB01/getItemDetail\?itemSeq=([0-9]{9})')
PRODUCT_FIELD = {'itemName': '제품명', 'itemEngName': '제품영문명'}
ACTIVE_FIELD = {'ingrName1': '주성분', 'ingrEngName': '주성분영문명'}
EN_INGREDIENT_ALIASES = {
    'paracetamol': 'acetaminophen',
    'acetylsalicylic acid': 'aspirin',
    'caffeine anhydrous': 'anhydrous caffeine',
    'caffeine, anhydrous': 'anhydrous caffeine',
    'fexofenadine hcl': 'fexofenadine hydrochloride',
    'ciclosporin': 'cyclosporine',
    'cyclosporin': 'cyclosporine',
}
KO_INGREDIENT_ALIASES = {
    '타크롤리무스': '타크로리무스',
    '타크롤리무스수화물': '타크로리무스수화물',
}
RELATED_ENGLISH_REGISTRY_NAMES = {
    'dapagliflozin': frozenset({
        'dapagliflozin propanediol hydrate',
        'dapagliflozin anhydrous lactose mixture',
        'dapagliflozin bis l-proline',
        'dapagliflozin citric acid',
    }),
    'empagliflozin': frozenset({'empagliflozin amorphous'}),
    'sirolimus': frozenset({'sirolimus dispersion solution'}),
    'mycophenolate': frozenset({
        'mycophenolate mofetil', 'mycophenolate sodium micronized',
    }),
    'prednisolone': frozenset({'prednisolone valeroacetate'}),
}
RELATED_KOREAN_REGISTRY_NAMES = {
    '다파글리플로진': frozenset({
        '다파글리플로진프로판디올수화물',
        '다파글리플로진무수유당혼합물',
        '다파글리플로진비스l프롤린',
        '다파글리플로진시트르산',
        '다파글리플로진시트르산미분화',
    }),
    '엠파글리플로진': frozenset({'엠파글리플로진무정형'}),
    '시롤리무스': frozenset({'시롤리무스분산용액'}),
    '미코페놀레이트': frozenset({'미코페놀레이트모페틸', '미코페놀레이트나트륨미분화'}),
    '프레드니솔론': frozenset({'프레드니솔론발레로아세테이트'}),
}
WATER_FORM = r'(?:anhydrous|hydrate|hemihydrate|monohydrate|dihydrate|trihydrate)'
SALT_FORM = (
    r'(?:hydrochloride|dihydrochloride|hydrobromide|sodium|potassium|calcium|magnesium|'
    r'citrate|maleate|mesylate|besylate|succinate|tartrate|phosphate|sulfate|sulphate|acetate)'
)
# Related English search candidates are accepted only as a complete form qualifier.
# The original registered name is kept and the selected product has its own evidence.
FORM_SUFFIX = re.compile(rf'(?:{WATER_FORM}|{SALT_FORM}(?: {WATER_FORM})?)')
END_FORM = re.compile(rf'(?:^| ){FORM_SUFFIX.pattern}$')
KO_WATER_FORM = r'(?:무수물|수화물|반수화물|일수화물|이수화물|삼수화물)'
KO_SALT_FORM = (
    r'(?:염산염|이염산염|브롬화수소산염|나트륨|칼륨|칼슘|마그네슘|'
    r'시트르산염|말레산염|메실산염|베실산염|숙신산염|타르타르산염|인산염|황산염|아세테이트)'
)
KO_FORM_SUFFIX = re.compile(rf'(?:{KO_WATER_FORM}|{KO_SALT_FORM}(?:{KO_WATER_FORM})?)')
KO_END_FORM = re.compile(rf'{KO_FORM_SUFFIX.pattern}$')


def _reviewed_name_key(value):
    # Keep chemical punctuation, concentration marks and numeric grades intact.
    return ''.join(unicodedata.normalize('NFKC', value).casefold().split())


def _numeric_name_signature(value):
    return tuple(re.findall(r'\d+(?:[.,]\d+)*|[.,]\d+|%', _reviewed_name_key(value)))


def _reviewed_alias_index():
    path = Path(__file__).with_name('ingredientAliases.json')
    try:
        groups = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    if not isinstance(groups, list):
        return {}
    by_key, ambiguous = {}, set()
    for group in groups:
        if not isinstance(group, list) or not group or not all(isinstance(name, str) and name.strip() for name in group):
            continue
        names = frozenset(_reviewed_name_key(name) for name in group)
        for name in names:
            if name in by_key and by_key[name] != names:
                ambiguous.add(name)
            by_key[name] = names
    return {name: names for name, names in by_key.items() if name not in ambiguous}


REVIEWED_ALIASES = _reviewed_alias_index()


def _search_text(value):
    return ' '.join(unicodedata.normalize('NFKC', value).split())


def _english_ingredient_query(value):
    text = _search_text(value)
    return EN_INGREDIENT_ALIASES.get(text.casefold(), text)


def _english_ingredient_key(value):
    return _english_ingredient_query(value).casefold()


def _korean_ingredient_query(value):
    text = _search_text(value)
    return KO_INGREDIENT_ALIASES.get(normalized(text), text)


def _korean_ingredient_key(value):
    return normalized(_korean_ingredient_query(value))


def _search_url(field, query, page=None):
    params = {field: query, 'searchYn': 'true', 'makeMaterialGb': '01'}
    if page is not None:
        params['page'] = page
    return BASE + '?' + urlencode(params)


def public_search_url(query, name_type='generic'):
    """Open the official search with the same explicit field used by the app."""
    query = _search_text(query)
    if not query:
        return BASE
    korean = re.search(r'[가-힣]', query) is not None
    if name_type == 'generic':
        if korean:
            return _search_url('ingrName1', _korean_ingredient_query(query))
        return _search_url('ingrEngName', _english_ingredient_query(query))
    return _search_url('itemName' if korean else 'itemEngName', query)


def _active_matches(declared, field, query):
    names = _registered_active_names(declared)
    if not names:
        return (), None
    english = field == 'ingrEngName'
    key = _english_ingredient_key if english else _korean_ingredient_key
    term = key(query)
    aliases = REVIEWED_ALIASES.get(_reviewed_name_key(query), ())
    numeric_signature = _numeric_name_signature(query)
    exact = tuple(name for name in names if (
        key(name) == term and _numeric_name_signature(name) == numeric_signature
    ) or _reviewed_name_key(name) in aliases)
    if exact or (key(declared) == term and _numeric_name_signature(declared) == numeric_signature):
        return exact or (declared,), 'exact'
    end_form = END_FORM if english else KO_END_FORM
    if end_form.search(term) or english and term.startswith('anhydrous '):
        return (), None
    suffix_rule = FORM_SUFFIX if english else KO_FORM_SUFFIX
    kin = RELATED_ENGLISH_REGISTRY_NAMES if english else RELATED_KOREAN_REGISTRY_NAMES
    alternate_forms = kin.get(term, ())
    prefix = term + ' ' if english else term
    related = []
    for name in names:
        if _numeric_name_signature(name) != numeric_signature:
            continue
        candidate = key(name)
        suffix = candidate.removeprefix(prefix)
        if (candidate in alternate_forms or (english and candidate == 'anhydrous ' + term)
                or (candidate != suffix and suffix_rule.fullmatch(suffix))):
            related.append(name)
    return tuple(related), 'related' if related else None


def _registered_active_names(declared):
    """Retain complete registry names without adding amounts or query aliases."""
    if not declared or '...' in declared or '…' in declared:
        return ()
    brackets = {'(': ')', '[': ']', '{': '}'}
    ends = []
    names = []
    start = 0
    for index, char in enumerate(declared):
        if char in brackets:
            ends.append(brackets[char])
        elif char in brackets.values():
            if not ends or char != ends.pop():
                return ()
        elif char in '/／' and not ends:
            names.append(declared[start:index].strip())
            start = index + 1
    names.append(declared[start:].strip())
    if ends or any(not any(char.isalnum() for char in name) for name in names):
        return ()
    return tuple(dict.fromkeys(names))


class _SearchPage(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.total = None
        self.tables = 0
        self.in_table = False
        self.in_body = False
        self.row = None
        self.cell = None
        self.in_label = False
        self.empty = False
        self.results = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = set((attrs.get('class') or '').split())
        if tag == 'p' and 'sch_info' in classes:
            count = re.fullmatch(r'총 ([\d,]+)건', attrs.get('title') or '')
            if count:
                self.total = int(count[1].replace(',', ''))
        if tag == 'table' and {'dr_table2', 'dr_table_type2'} <= classes:
            self.tables += 1
            self.in_table = True
        if not self.in_table:
            return
        if tag == 'tbody':
            self.in_body = True
        if not self.in_body:
            return
        if tag == 'tr':
            self.row = {}
        elif tag == 'td' and self.row is not None:
            self.cell = {'label': [], 'value': [], 'code': ''}
        elif tag == 'span' and self.cell is not None and 's-th' in classes:
            self.in_label = True
        elif tag == 'a' and self.cell is not None:
            match = RESULT_LINK.fullmatch(attrs.get('href') or '')
            if match:
                self.cell['code'] = match[1]

    def handle_data(self, data):
        if self.cell is not None:
            self.cell['label' if self.in_label else 'value'].append(data)

    def handle_endtag(self, tag):
        if tag == 'span':
            self.in_label = False
        elif tag == 'td' and self.cell is not None:
            label = ''.join(self.cell['label']).strip()
            value = ' '.join(''.join(self.cell['value']).split())
            if label:
                self.row[label] = value
                if label == '제품명':
                    self.row['link_code'] = self.cell['code']
            elif value == '조회 결과가 없습니다.':
                self.empty = True
            self.cell = None
            self.in_label = False
        elif tag == 'tr' and self.row is not None:
            if self.row:
                self.results.append(self.row)
            self.row = None
        elif tag == 'tbody':
            self.in_body = False
        elif tag == 'table':
            self.in_table = False


def _parse_page(html, field, query, page):
    result = _SearchPage()
    result.feed(html)
    result.close()
    has_rows = bool(result.results)
    if (result.total is None or result.tables != 1 or result.in_table
            or has_rows == result.empty
            or has_rows != (result.total > (page - 1) * PAGE_SIZE)
            or len(result.results) > PAGE_SIZE):
        raise ValueError('Unrecognized MFDS result page')
    matches = []
    term = normalized(query)
    for row in result.results:
        if RESULT_FIELDS - row.keys():
            raise ValueError('Incomplete MFDS product row')
        code, name, company = (row[key] for key in ('품목기준코드', '제품명', '업체명'))
        if not CODE.fullmatch(code) or code != row.get('link_code') or not name or not company:
            raise ValueError('Unconfirmed MFDS item identity')
        if (row['취소/취하구분'] != '정상' or row['취소/취하일자']
                or row['완제/원료구분'] != '완제의약품'):
            continue
        if field == 'itemSeq' and code != query:
            continue
        if field in PRODUCT_FIELD and term not in normalized(row[PRODUCT_FIELD[field]]):
            continue
        candidate = {'ITEM_SEQ': code, 'ITEM_NAME': name, 'ENTP_NAME': company}
        if row['제품영문명']:
            candidate['ITEM_ENG_NAME'] = row['제품영문명']
        names = _registered_active_names(row['주성분'])
        if names:
            candidate['ACTIVE_NAMES'] = names
        if field in ACTIVE_FIELD:
            active, kind = _active_matches(row[ACTIVE_FIELD[field]], field, query)
            if not active:
                continue
            candidate.update(MATCHED_ACTIVE=active, ACTIVE_MATCH_KIND=kind)
        matches.append(candidate)
    return matches, result.total > page * PAGE_SIZE


def _search_page(field, query, page):
    request = Request(_search_url(field, query, page), headers={'Accept': 'text/html'})
    try:
        with build_opener(NoRedirect()).open(request, timeout=8) as response:
            body = response.read(MAX_BYTES + 1)
        if len(body) > MAX_BYTES:
            raise ValueError('MFDS response exceeds size limit')
        return _parse_page(body.decode('utf-8'), field, query, page)
    except (OSError, ValueError):
        raise MFDSUnavailable('Public MFDS lookup unavailable') from None


def search(query, name_type='both', page=1):
    """Return verified candidates on the requested registry page and a next-page flag."""
    if name_type not in ('brand', 'generic', 'both'):
        raise ValueError('Unknown name type')
    if not isinstance(page, int) or not 1 <= page <= 999:
        raise ValueError('Invalid page number')
    query = _search_text(query)
    searchable = normalized(query)
    maximum_length = 100 if name_type == 'brand' else 500
    if not query or len(query) > maximum_length or not searchable:
        return [], False
    if name_type == 'brand' and len(searchable) < 2:
        return [], False
    korean = re.search(r'[가-힣]', query) is not None
    brand = 'itemName' if korean else 'itemEngName'
    generic = 'ingrName1' if korean else 'ingrEngName'
    ingredient_query = _korean_ingredient_query(query) if korean else _english_ingredient_query(query)
    if CODE.fullmatch(query):
        rows, more = _search_page('itemSeq', query, page)
    elif name_type == 'brand':
        rows, more = _search_page(brand, query, page)
    elif name_type == 'generic' or len(searchable) == 1:
        # A complete ingredient name can be one character (for example, 철).
        # Combined search still checks that ingredient without a broad brand query.
        rows, more = _search_page(generic, ingredient_query, page)
    else:
        with ThreadPoolExecutor(max_workers=2) as pool:
            product_page = pool.submit(_search_page, brand, query, page)
            ingredients, ingredients_more = _search_page(generic, ingredient_query, page)
            products, products_more = product_page.result()
        rows, more = products + ingredients, products_more or ingredients_more

    by_code = {}
    conflicts = set()
    conflicting_names = set()
    for row in rows:
        code = row['ITEM_SEQ']
        previous = by_code.get(code, {})
        shared = previous.keys() & row.keys()
        if any(previous[key] != row[key] for key in shared - {'ACTIVE_NAMES'}):
            conflicts.add(code)
        if 'ACTIVE_NAMES' in shared and previous['ACTIVE_NAMES'] != row['ACTIVE_NAMES']:
            conflicting_names.add(code)
        by_code[code] = previous | row
    candidates = [row for code, row in by_code.items() if code not in conflicts]
    for row in candidates:
        if row['ITEM_SEQ'] in conflicting_names:
            row.pop('ACTIVE_NAMES', None)
    return sorted(candidates, key=lambda row: row.get('ACTIVE_MATCH_KIND') == 'related'), more
