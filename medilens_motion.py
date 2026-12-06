"""Consumer-view PNGs and narrow, source-linked food instructions."""
import json
import re
from html import escape as h
from pathlib import Path

from composition import strength
from label_safety import summary
from label_safety_ui import evidence
from molecular_assets import lookup_structure

PNG = json.loads(Path(__file__).with_name('assets').joinpath('quick-motion-png.json').read_text())


def art(name, cls='', alt=''):
    return f'<img class="{h(cls,quote=True)}" src="data:image/png;base64,{PNG[name]}" alt="{h(alt,quote=True)}" decoding="async">'


def hero_html(lang, title, copy):
    greeting = '안녕하세요, 노라예요!' if lang == 'ko' else 'Hi, I’m NORA!'
    return (
        '<section class="composition-hero ml-nora-hero"><div>'
        f'<div class="ml-nora-greeting">{greeting}</div><h1>{h(title)}</h1><p>{h(copy)}</p></div>'
        '<div class="ml-nora-art">' + art('rings','ml-nora-rings')
        + art('nora','ml-nora-float','톡시가드 노라' if lang == 'ko' else 'ToxiGuard NORA') + '</div></section>'
    )


def ingredient_stage(active, lang):
    ko = lang == 'ko'
    if not active:
        return '<p>' + ('확인된 활성 성분 정보가 없습니다.' if ko else 'No structured active ingredients were found.') + '</p>'
    tiles = []
    for i, ingredient in enumerate(active):
        structure = lookup_structure(ingredient)
        picture = (f'<img class="ml-ingredient-picture" src="{h(structure["data_uri"], quote=True)}" '
                   f'alt="{h(structure["entity"],quote=True)}" decoding="async">' if structure
                   else art('ingredient','ml-ingredient-picture'))
        amount = strength(ingredient) or ('함량 미공개' if ko else 'Amount not disclosed')
        tiles.append(f'<li class="ml-ingredient-bloom" style="--i:{min(i,5)}">'
                     + picture + f'<strong>{h(ingredient["name"] or "—")}</strong><span>{h(amount)}</span></li>')
    note = ('성분을 펼쳐 보여주는 그림입니다. 체내 흡수·방출이나 실제 약의 외형은 아닙니다.'
            if ko else 'An ingredient illustration, not a model of absorption, release or the product’s appearance.')
    return ('<div class="ml-bloom-path"><div class="ml-bloom-seed">' + art('concept','ml-ingredient-seed')
            + '</div><ul class="ml-bloom-grid">' + ''.join(tiles) + '</ul></div><p class="ml-concept-note">' + note + '</p>')


def food_groups(entries, lang):
    """No benefit inference. Uncertain, negated and conditional wording stays in context."""
    ko = lang == 'ko'
    groups = {'avoid': [], 'with': [], 'check': []}
    seen = set()
    edges = (r'(?:^|[.!?;•■]\s*)', r'(?=$|[.!?;•■])')
    juice = re.compile(edges[0] + r'do not take with fruit juices(?:\s*\(see directions\))?' + edges[1], re.I)
    grape = re.compile(edges[0] + r'(?:avoid grapefruit and grapefruit juice|do not eat grapefruit or drink grapefruit juice)' + edges[1], re.I)
    meal = re.compile(r'advise patients to take [^.]{1,160} regularly and continuously, as directed, preferably with or immediately following meals\.', re.I)
    for entry in entries:
        text = entry['text']
        category, image = 'check', 'meal'
        line = ('음식·음료 관련 문구가 있습니다. 원문에서 제한과 적용 조건을 확인하세요.'
                if ko else 'The label mentions food or drink. Check the exact instructions and conditions.')
        guarded = bool(re.search(r'\b(?:no need|not necessary|not required|not recommended to avoid|do not avoid|unless)\b', text, re.I))
        if entry['kind'] == 'food_avoidance' and not guarded and not re.search(r'\bif\b',text,re.I):
            if juice.search(text):
                category, image, line = 'avoid', 'juice', summary(entry, lang)
            elif grape.search(text):
                category, image = 'avoid', 'grapefruit'
                line = '자몽과 자몽주스를 피하라는 레이블 지침입니다.' if ko else 'The label says to avoid grapefruit and grapefruit juice.'
        elif entry['kind'] == 'food_administration' and not guarded and meal.search(text):
            category, image, line = 'with', 'meal', summary(entry, lang)
        elif entry['kind'] == 'alcohol_caution':
            image, line = 'alcohol', summary(entry, lang)
        key = (category, line, text)
        if key not in seen:
            groups[category].append((image,line,entry))
            seen.add(key)
    return groups


def food_panel(model, lang):
    ko = lang == 'ko'
    groups = food_groups(model['groups']['food'], lang)
    options = {
        'avoid': ('피해야 할 음식·음료' if ko else 'Food & drink to avoid', 'meal'),
        'with': ('함께 먹는 법' if ko else 'When to take with food', 'meal'),
        'check': ('조건을 확인하세요' if ko else 'Check the conditions', 'meal'),
    }
    empty = {
        'avoid': ('명확한 금지 지침을 확인하지 못했습니다. 안전하다는 뜻은 아닙니다.' if ko else 'No explicit avoidance instruction was confirmed here. This does not mean it is safe.'),
        'with': ('함께 먹으라고 명시된 음식이나 식사 지침을 확인하지 못했습니다.' if ko else 'No specific food or meal instruction to take it with was confirmed here.'),
    }
    source = '원문과 적용 조건 보기' if ko else 'See source and conditions'

    def tray(key):
        title, icon = options[key]
        entries = groups[key]
        rows = ''
        for image, line, entry in entries[:2]:
            rows += ('<div class="ml-food-item">' + art(image,'ml-food-item-art')
                     + f'<div><strong>{h(line)}</strong><details><summary>{source}</summary>'
                     + evidence(entry, lang) + '</details></div></div>')
        if len(entries) > 2:
            rows += f'<details><summary>{"기타 원문" if ko else "More label wording"}</summary>' + ''.join(evidence(e,lang) for _,_,e in entries[2:]) + '</details>'
        if not rows:
            rows = '<p>' + h(empty[key]) + '</p>'
        return (f'<article class="ml-food-tray ml-food-{key}"><header>'
                + art(icon,'ml-food-header-art') + f'<h4>{title}</h4></header>{rows}</article>')

    heading = '노라의 식탁 · 이 약 레이블 기준' if ko else 'NORA’s food guide · from this label'
    desc = ('식사 지침을 따로 표시합니다. 특정 음식이 약효를 높이거나 누구에게나 안전하다는 뜻은 아닙니다.'
            if ko else 'Meal instructions are separate. They do not mean a food improves the medicine or is safe for everyone.')
    return (f'<section class="ml-food-panel"><h3>{heading}</h3><p>{desc}</p>'
            '<div class="ml-food-columns">' + tray('avoid') + tray('with') + '</div>'
            + (tray('check') if groups['check'] else '') + '</section>')
