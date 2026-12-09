"""Fast dated roster previews. Current labels and amounts still use live lookup."""

from functools import lru_cache
import json
import re

from .ingredient_index import MAX_INDEX_PAGE, PAGE_SIZE, snapshot_excipients, snapshot_records
from .mfds_public import _active_matches
from .search_queries import ACTIVE_ALIASES, BRAND_ALIASES, Strength, alias, parse_query, title_matches


def _key(value):
    import unicodedata
    return ''.join(unicodedata.normalize('NFKC', value).casefold().split())


def search_snapshot(query, name_type, page, product='', *, aliases=(), path=None):
    """Search only source text, never infer ingredient quantities from a title."""
    if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= MAX_INDEX_PAGE:
        raise ValueError('Invalid page number')
    records, metadata = snapshot_records(path=path)
    parsed = parse_query(query)
    exact_code = re.fullmatch(r'[0-9]{9}', query) is not None
    terms = tuple(dict.fromkeys((query, *aliases, alias(ACTIVE_ALIASES, query))))
    product_term = _key(alias(BRAND_ALIASES, parsed.name))
    excipients = snapshot_excipients(query, aliases=aliases, product=product, path=path) \
        if name_type in {'all', 'excipient'} and not exact_code else {}

    @lru_cache(maxsize=8192)
    def active_match(name):
        # A typed dose is not a material grade. Only the whole registered name
        # can match a strength-bearing literal without fetching its live label.
        if parsed.strength is not None:
            return 'exact' if _key(name) in {_key(term) for term in terms} else None
        related = False
        for term in terms:
            field = 'ingrName1' if re.search('[가-힣]', term) else 'ingrEngName'
            matched, kind = _active_matches(name, field, term)
            if matched and kind == 'exact':
                return kind
            related = related or bool(matched)
        return 'related' if related else None

    found = []
    for record in records:
        code = record['code']
        names = json.loads(record['active_names'])
        product_match = False
        if name_type in {'all', 'both', 'brand'}:
            if exact_code:
                product_match = code == query
            elif product_term:
                product_match = product_term in _key(record['name']) or product_term in _key(record['english_name'])
                if product_match and parsed.strength is not None:
                    product_match = title_matches({'name': {'ko': record['name'], 'en': record['english_name']}}, parsed)
        matched = [(name, active_match(name)) for name in names] \
            if name_type in {'all', 'both', 'generic'} and not exact_code else []
        active_names = [name for name, kind in matched if kind]
        excipient_names = excipients.get(code, [])
        if not (product_match or active_names or excipient_names):
            continue
        row = {
            'ITEM_SEQ': code, 'ITEM_NAME': record['name'], 'ITEM_ENG_NAME': record['english_name'],
            'ENTP_NAME': record['company'], 'ACTIVE_NAMES': tuple(names), 'INDEX_AS_OF': metadata['asOf'],
        }
        if active_names:
            row.update(MATCHED_ACTIVE=active_names,
                       ACTIVE_MATCH_KIND='exact' if any(kind == 'exact' for _, kind in matched) else 'related')
        if excipient_names:
            row['MATCHED_EXCIPIENTS'] = excipient_names
        found.append(row)
    found.sort(key=lambda row: (row.get('ACTIVE_MATCH_KIND') == 'related', row['ITEM_NAME'], row['ITEM_SEQ']))
    start = (page - 1) * PAGE_SIZE
    return found[start:start + PAGE_SIZE], len(found) > start + PAGE_SIZE and page < MAX_INDEX_PAGE, metadata
