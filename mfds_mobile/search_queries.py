"""Interpret common search spellings and quantities without inventing label data."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
import re
import unicodedata


BRAND_ALIASES = {
    'neuromis': 'Newromis',      # MFDS 202007584, 202007585
    '타이레놀콜드에스': '타이레놀콜드-에스',  # MFDS 202106954
    '웨고비': '위고비',           # MFDS 202301384 through 202301388
    '아드빌': '애드빌',           # MFDS 200109769, 200610785
    'lipitor': '리피토',         # MFDS 200711422's English title uses LIPITO; keep source wording.
    '코자': 'Cozaar',            # Search the registered brand, excluding unrelated 코자미/코자르탄 names.
}
ACTIVE_ALIASES = {
    '파라세타몰': '아세트아미노펜',    # Acetaminophen / paracetamol
    '세마글루타이드': '세마글루티드',  # MFDS 202201737, 202301388
}
DASHES = str.maketrans('‐‑‒–—−', '------')
NUMBER = r'(?:[0-9]{1,3}(?:,[0-9]{3}){1,2}(?:\.[0-9]{1,9})?|[0-9]{1,9}(?:\.[0-9]{1,9})?|\.[0-9]{1,9})'
UNITS = {
    'mg': ('mg', Decimal(1)), 'g': ('mg', Decimal(1000)),
    'µg': ('mg', Decimal('0.001')), 'μg': ('mg', Decimal('0.001')), 'mcg': ('mg', Decimal('0.001')),
    '밀리그램': ('mg', Decimal(1)), '밀리그람': ('mg', Decimal(1)),
    '그램': ('mg', Decimal(1000)), '그람': ('mg', Decimal(1000)),
    '마이크로그램': ('mg', Decimal('0.001')), '마이크로그람': ('mg', Decimal('0.001')),
    'iu': ('IU', Decimal(1)), '아이유': ('IU', Decimal(1)), '아이.유': ('IU', Decimal(1)),
    'unit': ('U', Decimal(1)), 'units': ('U', Decimal(1)), 'u': ('U', Decimal(1)),
    '단위': ('U', Decimal(1)), '유니트': ('U', Decimal(1)),
    'ml': ('mL', Decimal(1)), '밀리리터': ('mL', Decimal(1)),
    '%': ('%', Decimal(1)),
}
MEASURE_UNITS = {'ml': 'mL', '밀리리터': 'mL', 'g': 'g', '그램': 'g', '그람': 'g'}
KOREAN_UNITS = re.compile('|'.join(
    r'\s*'.join(unit) for unit in sorted(UNITS, key=len, reverse=True) if re.fullmatch('[가-힣]+', unit)
))
SPLIT_KOREAN_NAME = re.compile('[가-힣]+(?: [가-힣]+){1,5}')
UNIT = '|'.join(re.escape(unit) for unit in sorted(UNITS, key=len, reverse=True))
MEASURE = '|'.join(re.escape(unit) for unit in sorted(MEASURE_UNITS, key=len, reverse=True))
EXPLICIT_TERM = re.compile(rf'(?P<amount>{NUMBER})\s*(?P<unit>{UNIT})', re.I)
STRENGTH = re.compile(
    rf'(?<![0-9.,+/-])(?P<prefix>(?:{NUMBER}\s*(?:{UNIT})(?![a-z0-9])\s*'
    rf'(?:\+|/(?!\s*(?:{NUMBER})?\s*(?:{MEASURE})(?![a-z0-9])))\s*){{0,3}})'
    rf'(?P<amounts>{NUMBER}(?:\s*[/+]\s*{NUMBER}){{0,3}})\s*(?P<unit>{UNIT})(?![a-z0-9])'
    rf'(?:\s*(?:/|per\s+)\s*(?P<measure_count>{NUMBER})?\s*(?P<measure>{MEASURE})(?![a-z0-9]))?(?!\s*[/+])',
    re.I,
)
BARE_NUMBER = re.compile(rf'(?<![0-9.,+/-]){NUMBER}(?![0-9+/-]|[.,][0-9])')
TRAILING_NUMBER = re.compile(rf'\s+({NUMBER})$')
FORM_WORDS = {
    'tablet': ('tablet', 'tablets', 'tab', 'tab.', '정', '정제'),
    'capsule': ('capsule', 'capsules', 'cap', 'cap.', '캡슐', '캡슐제'),
    'injection': ('injection', 'inj', 'inj.', '주사', '주사제'),
}
FORM_NAMES = {word: form for form, words in FORM_WORDS.items() for word in words}
FORM_TITLE = {
    'tablet': re.compile(r'\b(?:tablets?|tab)\b|(?:정제|정)(?=\s|[0-9(,]|$)', re.I),
    'capsule': re.compile(r'\b(?:capsules?|cap)\b|캡슐', re.I),
    'injection': re.compile(r'\b(?:injection|inj)\b|주사|주(?=\s|[0-9(,]|$)', re.I),
}


def normalize_search(text):
    text = ' '.join(unicodedata.normalize('NFKC', text).translate(DASHES).split())
    return KOREAN_UNITS.sub(lambda match: match[0].replace(' ', ''), text)


def compact_korean_name(text):
    return text.replace(' ', '') if SPLIT_KOREAN_NAME.fullmatch(text) else text


def alias(aliases, text):
    return aliases.get(text.casefold().replace(' ', ''), text)


def numeric(text):
    return Decimal(text.replace(',', ''))


def magnitude(value, unit):
    canonical, multiplier = UNITS[unit.casefold()]
    return numeric(value) * multiplier, canonical


@dataclass(frozen=True)
class Strength:
    amounts: tuple
    basis: tuple | None = None


@dataclass(frozen=True)
class SearchQuery:
    name: str
    strength: Strength | Decimal | None = None
    form: str | None = None


def parsed_strength(match):
    amounts = [magnitude(part['amount'], part['unit']) for part in EXPLICIT_TERM.finditer(match['prefix'])]
    amounts.extend(magnitude(value.strip(), match['unit']) for value in re.split('[/+]', match['amounts']))
    basis = None
    if match['measure']:
        basis = numeric(match['measure_count'] or '1'), MEASURE_UNITS[match['measure'].casefold()]
    if len(amounts) > 4 or any(value <= 0 for value, _ in amounts) or basis and basis[0] <= 0:
        return None
    return Strength(tuple(amounts), basis)


def without_final_form(text):
    name, separator, last = text.rpartition(' ')
    form = FORM_NAMES.get(last.casefold())
    return (name, form) if separator and form else (text, None)


def parse_query(query):
    query = normalize_search(query)
    for match in STRENGTH.finditer(query):
        suffix = query[match.end():].strip()
        if suffix and suffix.casefold() not in FORM_NAMES:
            continue
        name, form = without_final_form(query[:match.start()].strip())
        suffix_form = FORM_NAMES.get(suffix.casefold())
        if not name or not any(char.isalpha() for char in name) or name.endswith(('/', '+', '-')):
            continue
        if form and suffix_form and form != suffix_form:
            continue
        if strength := parsed_strength(match):
            return SearchQuery(name, strength, form or suffix_form)
    query_without_form, final_form = without_final_form(query)
    if terminal := TRAILING_NUMBER.search(query_without_form):
        name, leading_form = without_final_form(query_without_form[:terminal.start()])
        if (name and any(char.isalpha() for char in name) and numeric(terminal[1]) > 0
                and (not leading_form or not final_form or leading_form == final_form)):
            return SearchQuery(name, numeric(terminal[1]), leading_form or final_form)
    return SearchQuery(query)


def clean_title(text):
    # Keep a parenthesized strength only when that entire annotation is a quantity.
    for _ in range(3):
        text = re.sub(r'\([^()]*\)|\[[^\[\]]*\]',
                      lambda match: ' ' + match[0][1:-1] + ' ' if STRENGTH.fullmatch(match[0][1:-1].strip())
                      else ' ', text)
    return normalize_search(text)


def title_matches(product, query):
    titles = [clean_title(title) for title in set(product['name'].values())]
    if query.form and not any(FORM_TITLE[query.form].search(title) for title in titles):
        return False
    if isinstance(query.strength, Decimal):
        return any(numeric(match[0]) == query.strength for title in titles for match in BARE_NUMBER.finditer(title))
    return any(parsed_strength(match) == query.strength for title in titles for match in STRENGTH.finditer(title))


def brand_name_matches(product, name):
    term = ''.join(char for char in name.casefold() if char.isalnum())
    return any(term in ''.join(char for char in clean_title(title).casefold() if char.isalnum())
               for title in product['name'].values())
