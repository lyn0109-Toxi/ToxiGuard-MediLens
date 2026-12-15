"""Original vector branding with stationary, live bilingual title text."""
from base64 import b64encode
from functools import lru_cache
from html import escape
from pathlib import Path

from medilens_identity import APP_NAME, APP_FULL_NAME, APP_KOREAN_NAME


EMBLEM_PATH = Path(__file__).parent / 'assets' / 'mobile' / 'brand' / 'medilens-emblem.svg'


@lru_cache(maxsize=1)
def emblem_svg():
    """Decorative, project-authored lens/capsule emblem; no external resources."""
    return EMBLEM_PATH.read_text(encoding='utf-8')


@lru_cache(maxsize=1)
def emblem_data_uri():
    """Reuse the emblem as a static CSS image inside the native toolbar."""
    return 'data:image/svg+xml;base64,' + b64encode(emblem_svg().encode('utf-8')).decode('ascii')


def emblem_uri():
    """Short alias used by the application brand stylesheet injection."""
    return emblem_data_uri()


def masthead_html(lang='ko', name=APP_NAME, full_name=APP_FULL_NAME):
    """The emblem moves independently of the accessible brand title and copy."""
    wordmark = ('GY<span>MY</span>' if name == 'GYMY' else escape(str(name)))
    kicker = APP_KOREAN_NAME if lang == 'ko' else 'TOXIGUARD'
    return (
        '<div class="ml-brand-lockup" data-brand="medilens">'
        '<div class="ml-brand-emblem" aria-hidden="true">'
        '<span class="ml-brand-halo"></span>'
        '<span class="ml-brand-orbit"><i></i></span>'
        '<span class="ml-brand-orbit ml-brand-orbit-blue"><i></i></span>'
        '<span class="ml-brand-emblem-art"><img class="ml-brand-svg" '
        'alt="" aria-hidden="true" decoding="async" width="112" height="112" '
        'src="' + emblem_data_uri() + '"></span>'
        '<span class="ml-brand-scan-window"><span class="ml-brand-svg-scan"></span></span>'
        '<span class="ml-brand-glimmer"></span></div>'
        '<div class="ml-brand-copy"><span class="ml-brand-kicker">' + kicker + '</span>'
        '<h1 class="medilens-wordmark">' + wordmark + '</h1>'
        '<p class="ml-brand-tagline">' + escape(str(full_name)) + '</p></div></div>'
    )
