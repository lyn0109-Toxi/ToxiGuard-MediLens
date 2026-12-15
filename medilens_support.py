"""Public developer details and an explicit, external feedback entry point."""
from __future__ import annotations

import json
from pathlib import Path
import re
from urllib.parse import urlsplit

import streamlit as st


CONFIG_PATH = Path(__file__).with_name('medilens_support.json')
DEVELOPER_NAME = 'Young Lee'
DEVELOPER_TEAM = 'ToxiGuard · MediLENS'
DEVELOPER_URL = 'https://github.com/lyn0109-Toxi'


def safe_feedback_url(value):
    """Accept only Google Forms responder links, never editor or arbitrary URLs."""
    if not isinstance(value, str):
        return ''
    value = value.strip()
    if not value or any(character.isspace() or ord(character) < 32 for character in value):
        return ''
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != 'https' or parsed.username is not None
                or parsed.password is not None or parsed.port is not None or parsed.fragment):
            return ''
    except ValueError:
        return ''
    if parsed.hostname == 'docs.google.com':
        valid_path = re.fullmatch(r'/forms/d/e/[A-Za-z0-9_-]{10,}/viewform/?', parsed.path)
    elif parsed.hostname == 'forms.gle':
        valid_path = re.fullmatch(r'/[A-Za-z0-9_-]{6,}/?', parsed.path)
    else:
        return ''
    return value if valid_path else ''


def load_support_config(path=None):
    """Read the current public link on each render; broken configuration is inert."""
    try:
        raw = json.loads(Path(path or CONFIG_PATH).read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    return {'feedbackUrl': safe_feedback_url(raw.get('feedbackUrl'))}


def render_support_sidebar(lang='ko', config=None):
    """Render native sidebar controls without sending app or health data anywhere."""
    ko = lang == 'ko'
    tr = lambda korean, english: korean if ko else english
    settings = load_support_config() if config is None else config
    feedback_url = safe_feedback_url(settings.get('feedbackUrl')) if isinstance(settings, dict) else ''

    with st.sidebar.expander(tr('개발자', 'Developer')):
        st.markdown('**' + DEVELOPER_NAME + '**')
        st.caption(DEVELOPER_TEAM)
        st.link_button(tr('개발자 GitHub', 'Developer on GitHub'), DEVELOPER_URL,
                       icon=':material/open_in_new:', width='stretch')

    with st.sidebar.expander(tr('피드백', 'Feedback')):
        st.caption(tr('약 검색·성분 설명·경고 요약의 사용 의견을 보내주세요.',
                      'Share your experience with medicine search, ingredient explanations and warning summaries.'))
        st.caption(tr('개인정보나 진료·처방 정보는 입력하지 마세요.',
                      'Do not include personal details, medical records or prescription information.'))
        if feedback_url:
            st.link_button(tr('피드백 보내기', 'Send feedback'), feedback_url,
                           icon=':material/open_in_new:', width='stretch')
        else:
            st.caption(tr('피드백 폼을 준비하고 있어요.', 'The feedback form is being prepared.'))
