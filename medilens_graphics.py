"""Small, accessible graphic surfaces shared by the mobile web workspace."""
from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

ART = Path(__file__).parent / 'assets' / 'mobile'


@lru_cache(maxsize=32)
def image_uri(path):
    return 'data:image/png;base64,' + b64encode(Path(path).read_bytes()).decode('ascii')


def heading_html(title, caption, image='play/medicine-guide-v4.png', eyebrow='MEDILENS'):
    src = image_uri(str(ART / image))
    variant = ' ml-heading-product' if eyebrow == 'PRODUCT RECORD' else ' ml-heading-service'
    return ('<section class="ml-illustrated-heading' + variant + '"><div><span class="ml-eyebrow">'
            + escape(eyebrow) + '</span><h2>' + escape(title) + '</h2><p>'
            + escape(caption) + '</p></div><img alt="" aria-hidden="true" decoding="async" src="' + src + '"></section>')


def search_heading_html(lang='ko'):
    """A compact decorative PNG beside the search task, with readable live text."""
    ko = lang == 'ko'
    return ('<section class="ml-illustrated-heading ml-heading-service ml-search-intro">'
            '<div><span class="ml-eyebrow">FIND MEDICINE</span><h2>'
            + ('어떤 약을 찾으세요?' if ko else 'Find your medicine') + '</h2><p>'
            + ('제품명·성분명으로 검색하세요.' if ko else 'Search a product or ingredient name.')
            + '</p></div><img alt="" aria-hidden="true" decoding="async" width="96" height="96" src="'
            + image_uri(str(ART / 'play/medicine-guide-v4.png')) + '"></section>')


def tile_html(title, caption, image):
    return ('<div class="ml-activity-tile"><img alt="" aria-hidden="true" src="'
            + image_uri(str(ART / image)) + '"><h3>' + escape(title) + '</h3><p>'
            + escape(caption) + '</p></div>')


def stats_html(items):
    return '<div class="ml-stat-grid">' + ''.join(
        '<div><span>' + escape(str(label)) + '</span><strong>' + escape(str(value)) + '</strong></div>'
        for label, value in items) + '</div>'


def amount_glance_html(counts, lang='ko'):
    """Equal-sized evidence badges; counts are ingredient records, not risk."""
    ko = lang == 'ko'
    items = [('confirmed', '123', '수치 확인', 'Declared'),
             ('not-published', '—', '미공개', 'Unpublished'),
             ('unavailable', '?', '조회 필요', 'Unverified')]
    cards = ''.join('<div class="ml-amount-item" data-state="' + state + '">'
                    + '<span class="ml-amount-symbol" aria-hidden="true">' + symbol + '</span>'
                    + '<span class="ml-amount-number">' + escape(str(counts.get(state, 0))) + '</span>'
                    + '<span class="ml-amount-label">' + (k if ko else e) + '</span></div>'
                    for state, symbol, k, e in items)
    return ('<section class="ml-amount-glance" aria-label="'
            + ('첨가제 함량 상태' if ko else 'Excipient amount evidence') + '">' + cards
            + '<p>' + ('첨가제 · 미공개 ≠ 0' if ko else 'Excipients · Unpublished ≠ 0') + '</p></section>')
