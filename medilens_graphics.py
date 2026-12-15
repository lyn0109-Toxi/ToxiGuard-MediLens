"""Small, accessible graphic surfaces shared by the mobile web workspace."""
from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

from medilens_identity import APP_NAME

ART = Path(__file__).parent / 'assets' / 'mobile'


@lru_cache(maxsize=32)
def image_uri(path):
    return 'data:image/png;base64,' + b64encode(Path(path).read_bytes()).decode('ascii')


def heading_html(title, caption, image='play/medicine-guide-v4.png', eyebrow=APP_NAME):
    src = image_uri(str(ART / image))
    variant = ' ml-heading-product' if eyebrow == 'PRODUCT RECORD' else ' ml-heading-service'
    return ('<section class="ml-illustrated-heading' + variant + '"><div><span class="ml-eyebrow">'
            + escape(eyebrow) + '</span><h2>' + escape(title) + '</h2><p>'
            + escape(caption) + '</p></div><img alt="" aria-hidden="true" decoding="async" src="' + src + '"></section>')


def search_heading_html(lang='ko'):
    """A rich medicine-information introduction with stationary, accessible copy."""
    ko = lang == 'ko'
    steps = ('검색', '성분 작용', '주의 요약') if ko else ('Search', 'Actions', 'Warnings')
    path = ''.join('<li><span class="ml-start-step-number" aria-hidden="true">'
                   + str(index) + '</span><span>' + label + '</span></li>'
                   for index, label in enumerate(steps, 1))
    artwork = ART / 'start/medilens-hero-v2.png'
    if not artwork.is_file():
        artwork = ART / 'play/medicine-guide-v4.png'
    return ('<section class="ml-illustrated-heading ml-heading-service ml-search-intro ml-start-intro">'
            '<div class="ml-start-main"><div class="ml-start-copy">'
            '<span class="ml-eyebrow">' + escape(APP_NAME) + '</span><h2>'
            + ('약 정보를, <span>더 쉽게.</span>' if ko else 'Know your <span>medicine.</span>') + '</h2><p>'
            + ('성분부터 주의사항까지 한눈에.' if ko else 'Ingredients. Actions. Precautions.')
            + '</p></div><div class="ml-start-scene" aria-hidden="true">'
            '<span class="ml-start-aura ml-start-aura-mint"></span>'
            '<span class="ml-start-aura ml-start-aura-blue"></span>'
            '<span class="ml-start-grid"></span>'
            '<span class="ml-start-halo"></span>'
            '<span class="ml-start-orbit ml-start-orbit-wide"><i class="ml-start-orbit-turn"><b></b></i></span>'
            '<span class="ml-start-orbit ml-start-orbit-tall"><i class="ml-start-orbit-turn"><b></b></i></span>'
            '<span class="ml-start-disc"></span>'
            '<img class="ml-start-picture" alt="" aria-hidden="true" decoding="async" '
            'width="384" height="256" src="' + image_uri(str(artwork)) + '">'
            '<span class="ml-start-scan"></span>'
            '<span class="ml-start-spark ml-start-spark-one"></span>'
            '<span class="ml-start-spark ml-start-spark-two"></span>'
            '<span class="ml-start-molecule"><i></i><i></i><i></i></span>'
            '<span class="ml-start-glint"></span></div></div>'
            '<ol class="ml-start-steps" aria-label="'
            + ('약 정보를 살펴보는 순서' if ko else 'From search to medicine information')
            + '">' + path + '</ol></section>')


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
