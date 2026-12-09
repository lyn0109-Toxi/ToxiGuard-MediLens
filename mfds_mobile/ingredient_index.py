"""Build and query a local index of named excipients in official MFDS registry exports."""

import argparse
from contextlib import closing
from datetime import date
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
import sys
from tempfile import NamedTemporaryFile, mkdtemp
import unicodedata
from xml.etree import ElementTree
from zipfile import ZipFile

SOURCE_URL = 'https://nedrug.mfds.go.kr/searchDrug'
DEFAULT_INDEX = Path(__file__).with_name('ingredient-index.sqlite3')
SNAPSHOT_BYTES = 25_714_688
SNAPSHOT_SHA256 = '95e588377644129dbc8e1db82e624491c0ae8359c6603baff7efe0d73e28b03d'
MAX_COMPRESSED_SNAPSHOT = 8 * 1024 * 1024
PAGE_SIZE = 15
MAX_INDEX_PAGE = 3_000
SCHEMA = '1'
CODE = re.compile(r'[0-9]{9}')
CELL = re.compile(r'([A-Z]{1,2})[0-9]+')
XML_NAMESPACE = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_XML = 32 * 1024 * 1024
HEADERS = {
    'A': '품목기준코드', 'B': '제품명', 'C': '제품영문명', 'D': '업체명', 'I': '취소/취하',
    'J': '취소/취하일자', 'K': '주성분', 'L': '첨가제', 'O': '완제/원료',
}


class IndexUnavailable(RuntimeError):
    """The local MFDS snapshot cannot be read or verified."""


@lru_cache(maxsize=1)
def _unpack_snapshot(archive):
    """Materialize one lossless, size-bounded, checksum-verified bundled index."""
    archive = Path(archive)
    try:
        if archive.stat().st_size > MAX_COMPRESSED_SNAPSHOT:
            raise ValueError('Oversized MFDS snapshot archive')
        with gzip.open(archive, 'rb') as source:
            raw = source.read(SNAPSHOT_BYTES + 1)
        if len(raw) != SNAPSHOT_BYTES or hashlib.sha256(raw).hexdigest() != SNAPSHOT_SHA256:
            raise ValueError('MFDS snapshot checksum or size mismatch')
        # A private temporary directory prevents other users from swapping the
        # validated file. Cache this path for the lifetime of the app process.
        directory = Path(mkdtemp(prefix='medilens-mfds-'))
        with NamedTemporaryFile(dir=directory, suffix='.sqlite3', delete=False) as temporary:
            temporary.write(raw)
            return Path(temporary.name)
    except (OSError, EOFError, ValueError) as exc:
        raise IndexUnavailable('Bundled MFDS snapshot could not be verified.') from exc


def default_index_path():
    """Keep an explicit local index usable, otherwise open the bundled gzip."""
    if DEFAULT_INDEX.is_file():
        return DEFAULT_INDEX
    return _unpack_snapshot(str(DEFAULT_INDEX.with_suffix('.sqlite3.gz')))


def _key(value):
    return ''.join(unicodedata.normalize('NFKC', value).casefold().split())


def open_index(path=None):
    """Open the validated snapshot read-only. The caller closes the connection."""
    file = Path(path) if path is not None else default_index_path()
    database = None
    try:
        if not file.is_file():
            raise IndexUnavailable('MFDS ingredient index is unavailable.')
        database = sqlite3.connect(file.resolve().as_uri() + '?mode=ro', uri=True)
        database.row_factory = sqlite3.Row
        database.execute('PRAGMA query_only = ON')
        database.execute('PRAGMA trusted_schema = OFF')
        metadata = dict(database.execute('SELECT key, value FROM metadata'))
        if metadata.get('schema') != SCHEMA or metadata.get('source') != SOURCE_URL:
            raise ValueError('Unknown snapshot schema')
        date.fromisoformat(metadata['as_of'])
        if not 0 < int(metadata['indexed_products']) <= int(metadata['current_finished']) <= int(metadata['source_rows']):
            raise ValueError('Invalid snapshot coverage')
        return database
    except (OSError, sqlite3.Error, KeyError, ValueError) as exc:
        if database is not None:
            database.close()
        raise IndexUnavailable('MFDS ingredient index could not be verified.') from exc


def search_index(query, page, product='', *, aliases=(), path=None):
    """Return exact whole-name matches in source roster text, without strengths."""
    if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= MAX_INDEX_PAGE:
        raise ValueError('Invalid page number')
    keys = tuple(dict.fromkeys(_key(name) for name in (query, *aliases) if name.strip()))
    if not keys or len(keys) > 32 or any(len(key) > 500 for key in keys):
        raise ValueError('Invalid ingredient lookup')
    placeholders = ','.join('?' for _ in keys)
    product_key = _key(product)
    try:
        with closing(open_index(path)) as database:
            rows = database.execute(f'''
                SELECT code, name, english_name, company, active_names
                FROM products
                WHERE code IN (SELECT product_code FROM excipients WHERE search_key IN ({placeholders}))
                    AND (? = '' OR code = ? OR (? = 0 AND instr(search_names, ?) > 0))
                ORDER BY name, code LIMIT ? OFFSET ?
            ''', (*keys, product_key, product_key, int(bool(CODE.fullmatch(product_key))), product_key,
                   PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
            if not rows:
                return [], False
            codes = tuple(row['code'] for row in rows[:PAGE_SIZE])
            code_placeholders = ','.join('?' for _ in codes)
            names = {code: [] for code in codes}
            for code, name in database.execute(f'''
                SELECT product_code, name FROM excipients
                WHERE search_key IN ({placeholders}) AND product_code IN ({code_placeholders})
                ORDER BY name
            ''', (*keys, *codes)):
                names[code].append(name)
            as_of, = database.execute("SELECT value FROM metadata WHERE key = 'as_of'").fetchone()
    except (sqlite3.Error, OSError) as exc:
        raise IndexUnavailable('MFDS ingredient index could not be searched.') from exc
    candidates = []
    for row in rows[:PAGE_SIZE]:
        candidate = {
            'ITEM_SEQ': row['code'], 'ITEM_NAME': row['name'], 'ENTP_NAME': row['company'],
            'ACTIVE_NAMES': tuple(json.loads(row['active_names'])),
            'MATCHED_EXCIPIENTS': names[row['code']], 'INDEX_AS_OF': as_of,
        }
        if row['english_name']:
            candidate['ITEM_ENG_NAME'] = row['english_name']
        candidates.append(candidate)
    return candidates, len(rows) > PAGE_SIZE and page < MAX_INDEX_PAGE


def snapshot_records(*, path=None):
    """Read the dated product roster for a fast, explicitly partial preview."""
    try:
        with closing(open_index(path)) as database:
            metadata = dict(database.execute('SELECT key, value FROM metadata'))
            rows = database.execute('SELECT code, name, english_name, company, active_names FROM products').fetchall()
    except (sqlite3.Error, OSError) as exc:
        raise IndexUnavailable('MFDS snapshot could not be searched.') from exc
    return rows, {
        'asOf': metadata['as_of'], 'indexedProducts': int(metadata['indexed_products']),
        'currentFinished': int(metadata['current_finished']),
    }


def snapshot_excipients(query, *, aliases=(), product='', path=None):
    """Return all matching identities so combined previews paginate after merging."""
    keys = tuple(dict.fromkeys(_key(name) for name in (query, *aliases) if name.strip()))
    if not keys or len(keys) > 32 or any(len(key) > 500 for key in keys):
        raise ValueError('Invalid ingredient lookup')
    placeholders = ','.join('?' for _ in keys)
    product_key = _key(product)
    try:
        with closing(open_index(path)) as database:
            rows = database.execute(f'''
                SELECT e.product_code, e.name FROM excipients AS e
                JOIN products AS p ON p.code = e.product_code
                WHERE e.search_key IN ({placeholders})
                    AND (? = '' OR p.code = ? OR (? = 0 AND instr(p.search_names, ?) > 0))
                ORDER BY e.name
            ''', (*keys, product_key, product_key, int(bool(CODE.fullmatch(product_key))), product_key)).fetchall()
    except (sqlite3.Error, OSError) as exc:
        raise IndexUnavailable('MFDS snapshot could not be searched.') from exc
    matches = {}
    for code, name in rows:
        matches.setdefault(code, []).append(name)
    return matches


def _xml(archive, name):
    matches = [entry for entry in archive.infolist() if entry.filename == name]
    if len(matches) != 1 or matches[0].file_size > MAX_XML:
        raise ValueError('Invalid or oversized MFDS workbook member')
    with archive.open(matches[0]) as stream:
        data = stream.read(MAX_XML + 1)
    upper = data.upper()
    if len(data) > MAX_XML or b'<!DOCTYPE' in upper or b'<!ENTITY' in upper:
        raise ValueError('Unsupported MFDS workbook XML')
    return data


def _cell_text(cell, strings):
    value = cell.findtext(XML_NAMESPACE + 'v', '')
    if cell.get('t') == 's':
        if not value.isascii() or not value.isdecimal() or int(value) >= len(strings):
            raise ValueError('Invalid MFDS workbook string reference')
        value = strings[int(value)]
    elif cell.get('t') == 'inlineStr':
        value = ''.join(node.text or '' for node in cell.findall('.//' + XML_NAMESPACE + 't'))
    return ' '.join(value.split())


def _export_rows(path):
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError('MFDS workbook exceeds the size limit')
    with ZipFile(path) as archive:
        strings_node = ElementTree.fromstring(_xml(archive, 'xl/sharedStrings.xml'))
        strings = [''.join(node.itertext()) for node in strings_node]
        worksheet = _xml(archive, 'xl/worksheets/sheet1.xml')
    rows = ElementTree.iterparse(BytesIO(worksheet), events=('end',))
    verified_header = False
    for _, row in rows:
        if row.tag != XML_NAMESPACE + 'row':
            continue
        cells = {}
        for cell in row.findall(XML_NAMESPACE + 'c'):
            position = CELL.fullmatch(cell.get('r', ''))
            if position and position[1] in HEADERS:
                if position[1] in cells or cell.find(XML_NAMESPACE + 'f') is not None:
                    raise ValueError('Unexpected MFDS workbook cell')
                cells[position[1]] = _cell_text(cell, strings)
        if not verified_header:
            if cells != HEADERS:
                raise ValueError('Unrecognized MFDS export header')
            verified_header = True
        else:
            yield cells
        row.clear()
    if not verified_header:
        raise ValueError('MFDS workbook has no validated header')


def build_index(files, output, *, as_of, expected_rows):
    """Build a complete advertised snapshot; reject overlapping or missing rows."""
    date.fromisoformat(as_of)
    if expected_rows <= 0:
        raise ValueError('The official export row count is required')

    # Use the same conservative ingredient-list parsing as live product lookup.
    from .excipients import listed_excipients
    from .mfds_public import _registered_active_names

    output = Path(output)
    if output.exists():
        raise FileExistsError(output)
    with NamedTemporaryFile(dir=output.parent, prefix='.mfds-index-', delete=False) as temporary:
        file = Path(temporary.name)
    seen = set()
    current_finished = indexed_products = excipient_rows = incomplete_rosters = 0
    try:
        with closing(sqlite3.connect(file)) as database, database:
            database.executescript('''
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
                CREATE TABLE products (
                    code TEXT PRIMARY KEY, name TEXT NOT NULL, english_name TEXT NOT NULL,
                    company TEXT NOT NULL, search_names TEXT NOT NULL, active_names TEXT NOT NULL
                ) WITHOUT ROWID;
                CREATE TABLE excipients (
                    search_key TEXT NOT NULL, product_code TEXT NOT NULL, name TEXT NOT NULL,
                    PRIMARY KEY (search_key, product_code, name)
                ) WITHOUT ROWID;
            ''')
            for source in files:
                for row in _export_rows(Path(source)):
                    code = row.get('A', '')
                    if not CODE.fullmatch(code) or code in seen:
                        raise ValueError('Invalid or duplicate MFDS item code across workbook ranges')
                    seen.add(code)
                    if len(seen) > expected_rows:
                        raise ValueError('Export exceeded the official row count')
                    if row.get('I') != '정상' or row.get('J') or row.get('O') != '완제의약품':
                        continue
                    name, company = row.get('B', ''), row.get('D', '')
                    if not name or not company:
                        raise ValueError('Current finished product is missing its official name or company')
                    current_finished += 1
                    english = row.get('C', '')
                    excipients, complete = listed_excipients(row.get('L', ''))
                    if not complete:
                        incomplete_rosters += 1
                    entries = tuple(dict.fromkeys((_key(value), code, value) for value in excipients
                                                  if any(ch.isalnum() for ch in value)))
                    if not entries:
                        continue
                    active = _registered_active_names(row.get('K', ''))
                    database.execute('INSERT INTO products VALUES (?, ?, ?, ?, ?, ?)',
                                     (code, name, english, company, _key(name) + '\n' + _key(english),
                                      json.dumps(active, ensure_ascii=False)))
                    database.executemany('INSERT INTO excipients VALUES (?, ?, ?)', entries)
                    indexed_products += 1
                    excipient_rows += len(entries)
            if len(seen) != expected_rows or not indexed_products:
                raise ValueError('MFDS workbook ranges did not establish complete export coverage')
            metadata = {
                'schema': SCHEMA, 'as_of': as_of, 'source': SOURCE_URL, 'source_rows': len(seen),
                'current_finished': current_finished, 'indexed_products': indexed_products,
                'excipient_rows': excipient_rows, 'incomplete_rosters': incomplete_rosters,
            }
            database.executemany('INSERT INTO metadata VALUES (?, ?)', metadata.items())
            if database.execute('PRAGMA quick_check').fetchone() != ('ok',):
                raise ValueError('MFDS ingredient index failed its integrity check')
        output.hardlink_to(file)
        return metadata
    finally:
        file.unlink(missing_ok=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of', required=True, help='Official snapshot capture date (YYYY-MM-DD)')
    parser.add_argument('--expected-rows', type=int, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('files', nargs='+', type=Path)
    arguments = parser.parse_args()
    print(json.dumps(build_index(arguments.files, arguments.output, as_of=arguments.as_of,
                                 expected_rows=arguments.expected_rows), ensure_ascii=False))
