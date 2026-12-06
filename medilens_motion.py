"""Consumer-view PNGs and narrow, source-linked food instructions."""
import json
import re
from base64 import b64encode
from html import escape as h
from pathlib import Path

from composition import strength
from label_safety import summary
from label_safety_ui import evidence
from molecular_assets import lookup_structure

_ASSETS = Path(__file__).with_name('assets')
PNG = json.loads((_ASSETS / 'quick-motion-png.json').read_text())
PNG.update({
    category: b64encode((_ASSETS / 'ingredient-icons' / f'{category}.png').read_bytes()).decode('ascii')
    for category in ('excipient', 'narrative')
})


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


def _inactive_cards(inactive, ko):
    entries = {}
    for ingredient in inactive:
        name = ingredient['name']
        if not name:
            continue
        presence = ingredient.get('presence', 'listed')
        narrative = ingredient.get('origin') == 'narrative-only' or presence == 'unmatched-narrative'
        entries.setdefault((name, strength(ingredient), narrative, presence == 'conditional'), None)
    if not entries:
        return ''

    if any(narrative for _, _, narrative, _ in entries):
        heading = '첨가제 · 라벨 원문 항목' if ko else 'Inactive ingredients & label entries'
    else:
        heading = '라벨의 첨가제 목록' if ko else 'Listed inactive ingredients'
    legend = ''
    if any(amount is None for _, amount, _, _ in entries):
        undisclosed = '함량 미공개' if ko else 'Amount not disclosed'
        legend = f'<p class="ml-excipient-legend">— {h(undisclosed)}</p>'
    cards = []
    for index, (name, amount, narrative, conditional) in enumerate(entries):
        category = 'narrative' if narrative else 'excipient'
        status = []
        if narrative:
            status.append('라벨 문구 · 물질 ID 미확인' if ko else 'Label text · substance ID not confirmed')
        if conditional:
            status.append('라벨의 조건부 표기' if ko else 'Conditional label wording')
        detail = '<small class="ml-excipient-status">' + h(' · '.join(status)) + '</small>' if status else ''
        cards.append(
            f'<li class="ml-excipient-entry ml-excipient-entry--{category}" style="--i:{min(index, 7)}">'
            + art(category, 'ml-excipient-picture')
            + f'<div><strong>{h(name)}</strong>'
            + f'<span class="ml-excipient-amount">{h(amount or "—")}</span>'
            + detail + '</div></li>'
        )
    return (
        '<details class="ml-excipients"><summary>'
        + art('excipient', 'ml-excipient-summary-icon')
        + f'<span>{h(heading)} ({len(entries)})</span></summary>' + legend
        + '<ul class="ml-excipient-grid" role="list">' + ''.join(cards) + '</ul></details>'
    )


def ingredient_stage(active, lang, inactive=()):
    ko = lang == 'ko'
    if not active and not inactive:
        return '<p>' + ('확인된 활성 성분 정보가 없습니다.' if ko else 'No structured active ingredients were found.') + '</p>'
    tiles = []
    known_amounts = 0
    for i, ingredient in enumerate(active):
        structure = lookup_structure(ingredient)
        picture = (f'<img class="ml-ingredient-picture" src="{h(structure["data_uri"], quote=True)}" '
                   f'alt="{h(structure["entity"],quote=True)}" decoding="async">' if structure
                   else art('ingredient','ml-ingredient-picture'))
        measured = strength(ingredient)
        known_amounts += bool(measured)
        amount = measured or ('함량 미공개' if ko else 'Amount not disclosed')
        dose, sep, basis = amount.partition(' / ')
        meaning = ('<span class="ml-ingredient-value">' + h(dose) + '</span>'
                   + ('<small class="ml-ingredient-basis"> / ' + h(basis.replace('unit','단위') if ko and basis.endswith(' unit') else basis) + '</small>' if sep else ''))
        recovered = ('<small class="ml-label-trace">' + h(('함량 출처: ' if ko else 'Strength source: ') + ingredient['quantity_origin']['title']) + '</small>') if ingredient.get('quantity_origin') else ''
        traveler = ('<span class="ml-card-particle" aria-hidden="true">' + art('ingredient','ml-card-particle-png') + '</span>') if i < 8 else ''
        tiles.append(f'<li class="ml-ingredient-bloom" style="--i:{min(i,7)}">'
                     + f'<div class="ml-ingredient-medallion">{picture}{traveler}<span class="ml-orbit-index" aria-hidden="true">{i+1:02d}</span></div>'
                     + f'<div class="ml-ingredient-copy"><strong>{h(ingredient["name"] or "—")}</strong>'
                     + f'<span class="ml-ingredient-amount{"" if measured else " ml-amount-unknown"}">{meaning}</span>'
                     + recovered + '</div></li>')
    note = ('성분을 펼쳐 보여주는 연출입니다. 실제 원자 수, 약의 외형, 체내 흡수·방출을 뜻하지 않습니다.'
            if ko else 'An ingredient illustration, not a model of absorption, release, atomic count or the product’s appearance.')
    burst = '<span class="ml-atom-burst" aria-hidden="true">' + ''.join(
        f'<span class="ml-atom" style="--angle:{angle}deg;--delay:{j*28}ms;--reach:{36+j%3*12}px">'
        +art('ingredient','ml-atom-png')+'</span>' for j,angle in enumerate((-150,-120,-90,-60,-30,0,30,60,90,120,150,180))) + '</span>'
    no_active = ('<p>'+('확인된 활성 성분 정보가 없습니다.' if ko else 'No structured active ingredients were found.')+'</p>') if not active else ''
    count = (f'주성분 {len(active)}개' if ko else f'{len(active)} active ingredient'+('' if len(active)==1 else 's')) if active else ''
    chip = '<span class="ml-ingredient-count">'+h(count)+'</span>' if count else ''
    measure_text = (f'함량 표시 {known_amounts}/{len(active)}' if ko
                    else f'Strength shown {known_amounts}/{len(active)}')
    measure_chip = ('<span class="ml-measure-chip">' + h(measure_text) + '</span>') if active else ''
    overview = '<header class="ml-stage-header"><div>' + chip + measure_chip + '</div></header>'
    track = ('<div class="ml-orbit-track" aria-hidden="true"><span></span></div>') if active else ''
    stage = ('<div class="ml-bloom-path"><div class="ml-bloom-seed">'
             + art('concept','ml-ingredient-seed') + burst + '</div>' + track
             + '<ul class="ml-bloom-grid">' + ''.join(tiles) + '</ul></div>') if active else ''
    primary = '<div class="ml-bloom-orchestra">' + overview + stage + '</div>' if active else no_active
    return primary + _inactive_cards(inactive, ko) + '<p class="ml-concept-note">' + note + '</p>'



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
    for entry in (model['groups'].get('directions', []) if not model.get('multiple_products') else []):
        text = entry['text']
        if re.search(r'\badults and children 12 years of age and over take one 180 mg tablet with water once a day;', text, re.I):
            groups['with'].append(('meal',
                '라벨은 해당 복용 대상에게 물과 함께 복용하도록 안내합니다. 연령·신장질환 관련 조건은 원문을 확인하세요.' if ko
                else 'Use water as directed on this label. Check age and kidney-disease conditions in the original instructions.', entry))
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
