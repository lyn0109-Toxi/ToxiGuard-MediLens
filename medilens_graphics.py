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


def tile_html(title, caption, image):
    return ('<div class="ml-activity-tile"><img alt="" aria-hidden="true" src="'
            + image_uri(str(ART / image)) + '"><h3>' + escape(title) + '</h3><p>'
            + escape(caption) + '</p></div>')


def stats_html(items):
    return '<div class="ml-stat-grid">' + ''.join(
        '<div><span>' + escape(str(label)) + '</span><strong>' + escape(str(value)) + '</strong></div>'
        for label, value in items) + '</div>'
