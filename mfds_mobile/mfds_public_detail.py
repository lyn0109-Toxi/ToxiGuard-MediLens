"""Read the public MFDS composition of one exact, current medicine item."""
from html.parser import HTMLParser
from http.client import HTTPException
import json
import re
import unicodedata
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request

from .transport import build_opener

from .mfds_live import BASIS, CODE, MFDSUnavailable, UNITS


_HOST = 'nedrug.mfds.go.kr'
_DETAIL = '/pbp/CCBBB01/getItemDetail'
_CACHE = '/pbp/CCBBB01/getItemDetailCache'
_MAX_BYTES = 8_000_000
_ERROR = 'MFDS public product composition unavailable'
_ROW_JSON = re.compile(r'^\s*var aasda\s*=\s*({[^\r\n]+});\s*$', re.M)
_DECIMAL = re.compile(r'[0-9]{1,9}(?:\.[0-9]{1,9})?')
_DECLARED_NUMBER = (
    r'(?:[0-9]{1,9}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2})(?:\.[0-9]{1,9})?'
)
_DECLARED_AMOUNT = re.compile(rf'(?P<amount>{_DECLARED_NUMBER})(?:\s*(?P<unit>[A-Za-zμµ가-힣.%/·]+))?')
_DECLARED_UNITS = {
    **UNITS, 'mcg': 'μg', '킬로그램': 'kg', 'kg': 'kg',
    '밀리리터': 'mL', 'ml': 'mL', '리터': 'L', 'l': 'L',
    '밀리그람': 'mg', '마이크로그람': 'μg', '그람': 'g',
    '아이.유': 'IU', '아이유': 'IU', 'iu': 'IU', '국제단위': 'IU',
    '유니트': '유니트', '단위': '단위', 'u': 'U', 'unit': 'U', 'units': 'U',
    '%': '%', '퍼센트': '%', 'vol%': 'vol%', 'cfu': 'CFU', 'pfu': 'PFU',
}
_MANUFACTURING_PREFIX = re.compile(
    r'숙주\s*:?\s*[^,;]+[,;]\s*벡터\s*:?\s*[\w.+()/+-]+(?=\s*(?:[,;]|$))'
)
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
_SUSPENSION = re.compile(r'현탁액(?:제)?')
_INJECTION_TITLE = re.compile(r'주사|바이알주|[가-힣A-Za-z0-9]주(?=\s|\(|$)')
_EXPLICIT_IV = re.compile(r'^(?:이\s*약(?:은|을)\s*)?정맥\s*주사한다\.?$')
_EXPLICIT_ORAL = re.compile(
    r'^(?:이\s*약(?:은|을)?|다음\s*1회\s*권장용량을)\s+[^.]{0,240}'
    r'(?:복용한다|경구\s*투여한다)\.?$'
)
_LABEL_LAYOUT = {
    'scroll_03': ('indications', '효능효과', '_ee_doc'),
    'scroll_04': ('directions', '용법용량', '_ud_doc'),
    'scroll_05': ('precautions', '사용상의주의사항', '_nb_doc'),
    'scroll_99': ('patient', 'e약은요 정보', '_ee_doc_99'),
}
_HIDDEN_STYLE = re.compile(r'(?:^|;)\s*(?:display\s*:\s*none|visibility\s*:\s*hidden)\b', re.I)
_VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
_GENERAL_PRECAUTIONS = re.compile(r'(?:[0-9]+\.\s*)?일반적\s*주의(?:사항)?\.?')
# The MFDS formulations reviewed here use these explicit names for the same
# anhydrous ethanol excipient. Grade strings alone do not declare finished-product amounts.
_ANHYDROUS_ETHANOL_NAMES = {'무수에탄올', '에탄올(무수)', '탈수알코올', '무수알코올', 'anhydrousethanol', 'absoluteethanol'}
_ETHANOL_VOL_GRADE = '에탄올(99.5)'
_ETHANOL_CONCENTRATION = r'(?P<amount>[0-9]{1,9}(?:\.[0-9]{1,9})?)\s*(?P<unit>mg|g)\s*/\s*ml'
_ETHANOL_WHOLE_STATEMENT = re.compile(
    rf'(?:[0-9]+\)\s*)?첨가제\s*:\s*이 약은 {_ETHANOL_CONCENTRATION}'
    r'의 에탄올\(무수\)을 포함하고 있다\.(?:\s*\([^()]*바이알[^()]*\))?',
    re.I,
)
_ETHANOL_DIRECT_SENTENCE = re.compile(
    rf'(?:^|(?<=\. ))이 약은 탈수\s*알코올\s*{_ETHANOL_CONCENTRATION}\s*(?:를|을) 함유한다\.',
    re.I,
)
_ETHANOL_VOLUME_CLAUSE = re.compile(
    r'(?:^|(?<=\. ))(?:[0-9]+\)\s*)?이 약은 (?P<amount>[0-9]{1,3}(?:\.[0-9]{1,9})?)\s*(?P<unit>vol%)'
    r'의 에탄올\(알코올\)을 함유하고 있다(?=\s*(?:[.(]|$))'
)
_ETHANOL_UNSCOPED = re.compile(
    r'(?:일부|해당|에탄올\s*함유)\s*제제\s*(?:에\s*)?한함|다른\s*(?:제품|제제)|희석\s*후'
)
_ETHANOL_SAMPLE = re.compile(r'예를\s*(?:들면|들어)|예시')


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


class _LabelProse(HTMLParser):
    """Read source paragraphs with their visible, product-specific section headings."""

    def __init__(self):
        super().__init__()
        self._outer_count = {}
        self._body_count = {}
        self._sections = {}
        self._anchor = ''
        self._depth = 0
        self._body = 0
        self._answer = 0
        self._heading = ''
        self._question = ''
        self._blocks = []
        self._block = None
        self._skipped = None

    @property
    def sections(self):
        return [section for anchor, section in self._sections.items()
                if self._outer_count[anchor] == self._body_count[anchor] == 1]

    def _flush_standalone_label(self):
        # Some labels place the whole instruction in a p.title without a following body.
        if (self._anchor in ('scroll_03', 'scroll_04') and self._heading
                and (not self._blocks or self._blocks[-1]['heading'] != self._heading)):
            self._blocks.append({'heading': '', 'text': self._heading})

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = (attrs.get('class') or '').split()
        element_id = attrs.get('id')
        hidden = ('hidden' in attrs or 'hidden' in classes or attrs.get('aria-hidden') == 'true'
                  or _HIDDEN_STYLE.search(attrs.get('style') or ''))
        if tag == 'div' and 'info_sec' in classes and element_id in _LABEL_LAYOUT and not hidden:
            self._outer_count[element_id] = self._outer_count.get(element_id, 0) + 1
            if not self._anchor:
                self._anchor = element_id
        if not self._anchor:
            return
        if tag == 'div':
            self._depth += 1
        if self._skipped:
            skipped_tag, count = self._skipped
            if tag == skipped_tag:
                self._skipped = (tag, count + 1)
            return
        kind, _, body_id = _LABEL_LAYOUT[self._anchor]
        if tag == 'div' and 'info_box' in classes and element_id == body_id:
            self._body_count[self._anchor] = self._body_count.get(self._anchor, 0) + 1
            if not self._body:
                self._body = self._depth
                self._blocks = []
                self._heading = ''
        if not self._body:
            return
        if kind == 'patient' and self._depth == self._body and not self._block and tag != 'br':
            self._question = ''
        if tag in ('table', 'script', 'style', 'template', 'button') or hidden:
            if tag not in _VOID:
                self._skipped = (tag, 1)
            return
        if kind == 'patient' and tag == 'div' and self._depth == self._body + 1:
            if self._question and 'info_box' in classes:
                self._answer = self._depth
                self._heading = self._question
            self._question = ''
        if self._block:
            if tag in ('br', 'p', 'li', 'div'):
                self._block[2].append(' ')
            return
        if kind == 'patient':
            is_heading = tag == 'h3' and 'cont_title4' in classes and self._depth == self._body
            is_text = tag in ('p', 'li') and self._answer
        else:
            is_heading = tag == 'p' and 'title' in classes and self._depth == self._body
            is_text = tag in ('p', 'li')
        if is_heading or is_text:
            self._block = (tag, is_heading, [])

    def handle_data(self, data):
        if self._block and not self._skipped:
            self._block[2].append(data)
        elif self._question and self._depth == self._body and _clean(data):
            self._question = ''

    def handle_endtag(self, tag):
        if not self._anchor:
            return
        if self._skipped:
            skipped_tag, count = self._skipped
            if tag == skipped_tag:
                self._skipped = (tag, count - 1) if count > 1 else None
        elif self._block and tag == self._block[0]:
            _, is_heading, fragments = self._block
            text = _clean(''.join(fragments))
            self._block = None
            if not text:
                return
            if is_heading and self._anchor == 'scroll_99':
                self._question = text
            elif is_heading:
                self._flush_standalone_label()
                self._heading = text
            else:
                self._blocks.append({'heading': self._heading, 'text': text})
        if tag != 'div':
            return
        if self._depth == self._answer:
            self._answer = 0
            self._heading = ''
        if self._depth == self._body:
            self._flush_standalone_label()
            if self._blocks:
                kind, title, _ = _LABEL_LAYOUT[self._anchor]
                self._sections[self._anchor] = {
                    'kind': kind, 'title': title, 'anchor': self._anchor, 'blocks': self._blocks,
                }
            self._body = 0
            self._block = None
            self._question = ''
        self._depth -= 1
        if not self._depth:
            self._anchor = ''


def _listed_names(line, heading, *, exact_material=''):
    fields = re.fullmatch(rf'{heading}\s*[:：]\s*(.+)', _clean(line))
    if not fields:
        return ()
    open_brackets = {'(': ')', '[': ']', '{': '}'}
    end = []
    start = 0
    names = []
    value = fields[1]
    # The full, verbatim structured material can itself contain a top-level comma.
    whole_material = bool(exact_material) and value == exact_material
    length_limit = 512 if whole_material else 250
    for index, char in enumerate(value):
        if char in open_brackets:
            end.append(open_brackets[char])
        elif char in open_brackets.values():
            if not end or end.pop() != char:
                return ()
        elif char in ',，' and not end and not whole_material:
            names.append(value[start:index].strip())
            start = index + 1
    names.append(value[start:].strip())
    if end or any(not name or len(name) > length_limit for name in names):
        return ()
    return tuple(dict.fromkeys(names))


def _active_names(row):
    return _listed_names(row.get('ingrMainName'), '유효성분', exact_material=_clean(row.get('ingrName')))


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


def _display_form(product_name, appearances, basis_form, *, directions=()):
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
    if (_VIAL_APPEARANCE.search(appearance)
            and ('주사액' in appearance or '바이알주' in name
                 or '주사' in name)):
        forms.add('INJECTION VIAL')
    if (_SUSPENSION.search(name) and _SUSPENSION.search(appearance)
            and not re.search(r'점안|주사', name + appearance)
            and any(_EXPLICIT_ORAL.search(text) for text in directions)):
        forms.discard('ORAL LIQUID')
        forms.add('ORAL SUSPENSION')
    if (_INJECTION_TITLE.search(name) and '액' in appearance and not powder
            and any(_EXPLICIT_IV.fullmatch(text) for text in directions)):
        if 'INJECTION VIAL' not in forms:
            forms.add('INTRAVENOUS SOLUTION')
    if _OINTMENT_APPEARANCE.search(appearance) and not (_OCULAR_OINTMENT.search(name) or _OCULAR_OINTMENT.search(appearance)):
        forms.add('TOPICAL OINTMENT')
    if _TABLET_APPEARANCE.search(appearance):
        forms.add('TABLET')
    if _CAPSULE_APPEARANCE.search(appearance):
        forms.add('CAPSULE')
    if basis_form:
        forms.add(basis_form)
    return next(iter(forms)) if len(forms) == 1 else ''


def _positive_amount(value):
    return _DECIMAL.fullmatch(value) and any(char in '123456789' for char in value)


def _declared_unit(value):
    unit = unicodedata.normalize('NFKC', _clean(value))
    canonical = _DECLARED_UNITS.get(unit.casefold())
    if canonical:
        return canonical
    # Other officially named units (for example enzyme or biological units)
    # remain verbatim. Reporting the source unit does not convert its quantity.
    if (0 < len(unit) <= 64 and re.fullmatch(r'[\wμµ%./()·×+^ -]+', unit)
            and (any(char.isalpha() for char in unit) or '%' in unit)):
        return unit
    return None


def _declared_amount(value, unit):
    """Use the source numeral as written when any repeated unit agrees with its own field."""
    match = _DECLARED_AMOUNT.fullmatch(unicodedata.normalize('NFKC', _clean(value)))
    if not match:
        return ''
    if match['unit'] and _declared_unit(match['unit']) != unit:
        return ''
    return match['amount']


def _compact_basis(basis, lang):
    count, unit, _ = _basis(basis, lang)
    if not count:
        return ''
    if lang == 'ko':
        joiner = '' if unit in ('정', '캡슐') else ' '
        return f'{count}{joiner}{unit}당'
    return f'per {unit}' if count == '1' else f'per {count} {unit}'


def _strength_note(value):
    text = _clean(value)
    manufacturing = _MANUFACTURING_PREFIX.match(text)
    return text[manufacturing.end():].lstrip(' ,;') if manufacturing else text


def _declared_strengths(rows, name, lang, *, active, concise):
    evidence = []
    seen = set()
    for row in rows:
        listed = _active_names(row) if active else _listed_names(row.get('ingrSubName'), '첨가제')
        if name not in listed:
            continue
        unit = _declared_unit(row.get('ingrUnitName'))
        amount = _declared_amount(row.get('ingrTotqy'), unit) if unit else ''
        basis = _clean(re.sub(r'\(\s*\)', '', _clean(row.get('totqyCont'))))
        basis = re.sub(r'\s*[-–—]+$', '', basis).rstrip()
        if not amount or not any(char.isalnum() for char in basis):
            continue
        equivalent, note = (_strength_note(row.get(key)) for key in ('ingrInfo', 'remark'))
        declaration = (amount, unit, basis, equivalent, note)
        if declaration in seen:
            continue
        seen.add(declaration)
        entry = dict(zip(('amount', 'unit', 'basis', 'equivalent', 'note'), declaration))
        if concise and len(rows) == 1 and (display_basis := _compact_basis(basis, lang)):
            entry['display_basis'] = display_basis
        evidence.append(entry)
    return evidence


def _add_ethanol_declaration(excipients, sections, lang):
    candidates = []
    for item in excipients:
        key = ''.join(unicodedata.normalize('NFKC', item['name']).split()).casefold()
        if key in _ANHYDROUS_ETHANOL_NAMES or key == _ETHANOL_VOL_GRADE:
            candidates.append((item, key == _ETHANOL_VOL_GRADE))
    if len(candidates) != 1:
        return
    item, volume_percent = candidates[0]
    if item.get('declared_strengths'):
        return

    evidence = None
    for section in sections:
        if section['kind'] != 'precautions' or section['anchor'] != 'scroll_05':
            continue
        for block in section['blocks']:
            text = block['text']
            if not _GENERAL_PRECAUTIONS.fullmatch(block['heading']) or _ETHANOL_UNSCOPED.search(text):
                continue
            if volume_percent:
                matches = tuple(_ETHANOL_VOLUME_CLAUSE.finditer(text))
                if not matches or matches[0].start():
                    continue
            elif _ETHANOL_SAMPLE.search(text):
                continue
            else:
                whole = _ETHANOL_WHOLE_STATEMENT.fullmatch(text)
                matches = (whole,) if whole else tuple(_ETHANOL_DIRECT_SENTENCE.finditer(text))
            if len({(match['amount'], match['unit'].lower()) for match in matches}) > 1:
                return
            if not matches or not _positive_amount(matches[0]['amount']):
                continue
            match = matches[0]
            if volume_percent and float(match['amount']) > 100:
                continue
            declaration = {
                'amount': match['amount'],
                'unit': match['unit'].lower(),
                'basis': ('부피 기준' if lang == 'ko' else 'by volume') if volume_percent else '1 mL',
                'equivalent': '',
                'note': '',
                'source_anchor': section['anchor'],
                'source_text': match[0],
            }
            if not volume_percent:
                declaration['display_basis'] = '1 mL당' if lang == 'ko' else 'per mL'
            if evidence and evidence != declaration:
                # Competing statements cannot establish one selected-product concentration.
                return
            evidence = declaration
    if evidence:
        item['declared_strengths'] = [evidence]
        item['amount_status'] = 'confirmed'


def _ingredient(name, value='', unit='', count='', basis='', *, declared_strengths=None, amount_status='unavailable'):
    item = {'name': name, 'quantity': {'numerator': {'value': value, 'unit': unit},
                                      'denominator': {'value': count, 'unit': basis}},
            'amount_status': 'confirmed' if declared_strengths or value and unit else amount_status}
    if declared_strengths:
        item['declared_strengths'] = declared_strengths
    return item


def _unscoped_amount(rows):
    """Keep a published scalar even if the source omits its denominator."""
    if len(rows) != 1 or _clean(rows[0].get('totqyCont')):
        return '', ''
    unit = _declared_unit(rows[0].get('ingrUnitName'))
    amount = _declared_amount(rows[0].get('ingrTotqy'), unit) if unit else ''
    return (amount, unit) if amount else ('', '')


def _missing_amount_status(rows):
    # A name-only composition list has no disclosed amount. A populated field
    # that the parser could not verify is a lookup gap instead of an omission.
    return 'unavailable' if any(_clean(row.get('ingrTotqy')) not in ('', '-', '—') for row in rows) else 'not-published'


def _ingredients(rows, lang):
    excipients = {}
    by_name = {}
    roster = {}
    for row in rows:
        excipients.update(dict.fromkeys(_listed_names(row.get('ingrSubName'), '첨가제')))
        roster.update(dict.fromkeys(_active_names(row)))
        by_name.setdefault(_clean(row.get('ingrName')), []).append(row)
    declarations = {_clean(row.get('totqyCont')) for row in rows}
    repeated_rosters = {frozenset(_active_names(row)) for row in rows}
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
        if unit and _positive_amount(amount) and not (
            _clean(row.get('ingrInfo')) or _clean(row.get('remark'))
        ):
            actives.append(_ingredient(name, amount, unit, count, denominator_unit))
        else:
            own_rows = by_name.get(name, ())
            evidence = _declared_strengths(own_rows, name, lang,
                                           active=True, concise=len(declarations) == 1)
            value, unit = _unscoped_amount(own_rows) if not evidence else ('', '')
            actives.append(_ingredient(name, value, unit, declared_strengths=evidence,
                                      amount_status=_missing_amount_status(own_rows)))
    inactives = []
    for name in excipients:
        if name in roster:
            continue
        own_rows = by_name.get(name, ())
        evidence = _declared_strengths(own_rows, name, lang, active=False, concise=len(declarations) == 1)
        value, unit = _unscoped_amount(own_rows) if not evidence else ('', '')
        inactives.append(_ingredient(name, value, unit, declared_strengths=evidence,
                                    amount_status=_missing_amount_status(own_rows)))
    return actives, inactives, form


def parse_detail(raw, item_code, lang):
    """Parse an exact item using its official public detail response bytes."""
    if (not isinstance(item_code, str) or not CODE.fullmatch(item_code)
            or not isinstance(raw, bytes) or len(raw) > _MAX_BYTES):
        raise MFDSUnavailable(_ERROR)
    page = _ProductPage()
    try:
        html = raw.decode('utf-8-sig')
        page.feed(html)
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
    detail = {'item_code': item_code, 'name': name[0], 'maker': maker[0],
              'actives': actives, 'excipients': excipients, 'form': form}
    source = _LabelProse()
    source.feed(html)
    source.close()
    sections = source.sections
    if sections:
        detail['label_sections'] = sections
        directions = [block['text'] for section in sections if section['kind'] == 'directions'
                      for block in section.get('blocks', ())]
        detail['form'] = _display_form(name[0], identity.get('성상', ()), basis_form, directions=directions)
        _add_ethanol_declaration(excipients, sections, lang)
    return detail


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
