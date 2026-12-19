"""Static, immediately visible safety context with expandable exact SPL evidence."""
import base64
import re
from html import escape as h
from pathlib import Path
from label_precautions import precaution_points
from label_safety import safety_model,summary
from mfds_label_summary import label_points
ASSETS=Path(__file__).parent/'assets'/'safety'
LABELS = {
    'precautions': ('중요 주의사항', 'Important precautions'),
    'adverse': ('이상반응', 'Reported adverse reactions'),
    'food': ('음식 · 음료', 'Food & drink'),
    'stop_use': ('중단 · 상담 조건', 'Stop-use conditions'),
    'do_not_use': ('사용 금기 · 중복 성분', 'Contraindications · duplicate actives'),
    'interactions': ('약물 상호작용 · 사전 상담', 'Drug interactions · consultation'),
    'directions': ('연령 · 제형 · 사용법', 'Age · formulation · directions'),
}
STYLE='<style>'+ (Path(__file__).parent/'safety_graphics.css').read_text() +'</style>'
def tr(lang,k,e):return k if lang=='ko' else e

def _card_heading(key, label):
    src = 'data:image/svg+xml;base64,' + base64.b64encode((ASSETS / f'{key}.svg').read_bytes()).decode()
    return (
        f'<div class="safety-card-heading">'
        f'<span class="safety-icon-frame" aria-hidden="true"><img class="safety-icon" src="{src}" alt=""></span>'
        f'<h3>{h(label)}</h3></div>'
    )


def mfds_safety_html(sections, source, lang):
    """Display only takeaways from this verified Korean product page."""
    heading = tr(lang, '레이블 요약', 'Label summary')
    if not sections:
        missing = tr(lang, '선택한 품목의 요약을 확인하지 못했습니다.',
                     'A summary could not be verified for the selected product.')
        return f'<section class="label-safety safety-unavailable"><h2>{heading}</h2><p>{missing}</p></section>'

    def source_link(anchor, label):
        url = h(f'{source}#{anchor}', quote=True)
        return f'<a target="_blank" rel="noopener noreferrer" href="{url}">{h(label)}</a>'

    points = label_points(sections, lang)
    out = [
        '<section class="label-safety mfds-label-safety" id="medilens-mfds-summary" tabindex="-1">',
        f'<div class="safety-head"><h2>{heading}</h2><div class="safety-sub">{tr(lang, "식약처 · 선택한 품목", "MFDS · selected product")}</div></div>',
        '<div class="safety-grid">',
    ]
    for key in sorted(points, key=lambda category: not points[category]):
        entries = points[key]
        label = tr(lang, '부작용 · 이상반응', 'Reported side effects') if key == 'adverse' else tr(lang, *LABELS[key])
        out.extend((f'<article class="safety-card safety-kind-{key}">', _card_heading(key, label)))
        if entries:
            out.append('<ul class="safety-summary">')
            for entry in entries:
                if entry['summary']:
                    out.append(f'<li>{h(entry["summary"])}</li>')
                else:
                    scoped = key == 'stop_use' or (key == 'precautions' and entry['heading'][:1].isdigit())
                    context = (f'<span class="safety-meta" lang="ko">{h(entry["heading"])}</span><br>'
                               if scoped and entry['heading'] else '')
                    out.append(f'<li>{context}<span lang="ko">{h(entry["text"])}</span></li>')
            out.append('</ul>')
            out.append(f'<details><summary>{tr(lang, "식약처 원문과 적용 조건", "MFDS source and conditions")}</summary>')
            for entry in entries:
                context = ' · '.join(filter(None, (entry['title'], entry['heading'])))
                label = tr(lang, '해당 섹션 열기', 'Open official section')
                out.append(f'<div class="safety-evidence"><p class="safety-meta" lang="ko">{h(context)}</p>'
                           f'<p lang="ko">{h(entry["text"])}</p>{source_link(entry["anchor"], label)}</div>')
            out.append('</details>')
        else:
            missing = tr(lang, '확인된 요약 항목이 없습니다.', 'No verified takeaway is available.')
            out.append(f'<p class="safety-summary">{missing}</p>')
        out.append('</article>')
    out.append('</div>')
    links = ' · '.join(source_link(section['anchor'], section['title']) for section in sections)
    out.append(f'<p class="safety-meta" lang="ko">{links}</p></section>')
    return ''.join(out)


def evidence(entry,lang):
    title=entry.get('title') or entry.get('display_name') or entry['kind']
    missing=tr(lang,'미확인','Not available')
    meta=' · '.join([
        title,
        tr(lang,'LOINC 코드: ','LOINC code: ')+(entry.get('code') or missing),
        tr(lang,'섹션 날짜: ','Section date: ')+(entry.get('effective_date') or missing),
        tr(lang,'SPL 버전: ','SPL version: ')+(entry.get('version') or missing),
        tr(lang,'레이블 날짜: ','Label date: ')+(entry.get('label_date') or missing),
        tr(lang,'조회일: ','Retrieved: ')+(entry.get('retrieved') or missing),
    ])
    return '<div class="safety-evidence"><p class="safety-meta">'+h(meta)+'</p><p lang="en">'+h(entry['text'])+'</p><a target="_blank" rel="noopener noreferrer" href="'+h(entry['source'],quote=True)+'">'+tr(lang,'DailyMed 원문 · 해당 섹션 확인','DailyMed original · review this section')+'</a></div>'

def urgent_html(record,product,lang='en'):
    model=safety_model(record,product)
    if not model['available'] or model.get('multiple_products'):return ''
    result=''
    for u in model['urgent']:
        result+='<aside class="safety-urgent" aria-label="'+tr(lang,'레이블의 즉시 행동 문구','Immediate action wording in label')+'"><span class="safety-tag">'+tr(lang,'⚠ 조건에 해당할 때 · 원문 경고','⚠ If the condition applies · label warning')+'</span><br><strong>'+h(u['summary'][lang])+'</strong><details open><summary>'+tr(lang,'조건·증상·원문 근거','Condition · symptoms · original evidence')+'</summary>'+evidence(u,lang)+'</details></aside>'
    return result

def safety_html(record,product,lang='en'):
    model = safety_model(record, product)
    if not model['available']:
        message = tr(
            lang,
            '선택 제품의 레이블 안전성 근거를 불러올 수 없습니다. 안전 여부를 판단할 수 없습니다.',
            'Safety source unavailable for the selected product. Safety cannot be assessed.',
        )
        return f'<section class="label-safety safety-unavailable">{message}</section>'

    heading = tr(lang, '사용 전, 레이블에서 확인할 것', 'Before use, check the label')
    introduction = tr(
        lang,
        '미국 제품 레이블의 일부 내용을 요약했습니다. 적용 조건은 원문에서 확인하고, 개인별 사용 여부는 의사·약사와 상의하세요.',
        'Selected points from the US product label. Check the original for exact conditions and ask a clinician or pharmacist about personal use.',
    )
    out = (
        f'<section class="label-safety"><div class="safety-head"><h2>{heading}</h2>'
        f'<div class="safety-sub">{h(product["name"])} · NDC {h(product.get("ndc") or "—")}</div>'
        f'</div><p class="safety-boundary">{introduction}</p>'
    )
    if model['multiple_products']:
        scope = tr(
            lang,
            '여러 제품·함량이 포함된 레이블입니다. 선택한 함량과 제형에 적용되는 조건은 원문에서 확인하세요.',
            'This label covers multiple products/strengths. Check the original for conditions that apply to the selected strength and formulation.',
        )
        out += f'<p class="safety-boundary">{scope}</p>'

    out += '<div class="safety-grid">'
    groups = model['groups']
    for key in sorted(LABELS, key=lambda category: not groups[category]):
        ko, en = LABELS[key]
        entries = groups[key]
        out += (
            f'<article class="safety-card safety-kind-{key}">' + _card_heading(key, tr(lang, ko, en))
        )
        if not entries:
            missing = tr(
                lang,
                '검토한 섹션에서 관련 정보를 찾지 못했습니다. 안전 여부는 확인할 수 없습니다.',
                'Information not found in the reviewed sections. This does not mean safe or free of interactions.',
            )
            if key == 'adverse':
                missing = tr(
                    lang,
                    '전용 이상반응 항목을 찾지 못했습니다. 중단 경고는 별도 항목입니다.',
                    'No dedicated adverse-reactions section found. Stop-use warnings appear separately.',
                )
            out += f'<p class="safety-summary">{missing}</p>'
        elif key == 'precautions':
            points = precaution_points(entries, lang)
            if points:
                out += '<ul class="safety-precaution-points">' + ''.join(
                    f'<li><strong>{h(condition)}</strong><span>{h(action)}</span></li>'
                    for condition, action in points
                ) + '</ul>'
            else:
                missing_summary = tr(
                    lang,
                    '이 레이블에서 확인된 요약 항목이 없습니다.',
                    'A verified summary is unavailable for this label.',
                )
                out += f'<p class="safety-summary">{missing_summary}</p>'
        else:
            primary = next(
                (x for x in entries if key == 'adverse' and 'the most common (>2%)' in x['text'].lower()),
                entries[0],
            )
            takeaways = list(dict.fromkeys(summary(item, lang) for item in [primary, *entries]))
            if key == 'food' and all(x['kind'] == 'alcohol_caution' for x in entries) and not any(
                re.search(r'\b(?:foods?|meals?|fruit juices?|grapefruit|dairy|milk|caffeine)\b', x['text'], re.I)
                for x in entries
            ):
                takeaways.append(tr(
                    lang,
                    '검토한 섹션에서 특정 음식에 관한 지침은 찾지 못했습니다.',
                    'The reviewed sections did not give directions about specific foods.',
                ))
            if len(takeaways) == 1:
                out += f'<p class="safety-summary">{h(takeaways[0])}</p>'
            else:
                out += '<ul class="safety-summary">' + ''.join(f'<li>{h(point)}</li>' for point in takeaways) + '</ul>'
        if entries:
            count = len(entries)
            disclosure = tr(lang, f'원문·적용 조건 보기 ({count})', f'Original label and conditions ({count})')
            out += f'<details><summary>{disclosure}</summary>' + ''.join(evidence(x, lang) for x in entries) + '</details>'
        out += '</article>'
    out += (
        f'</div><p class="safety-meta">SPL {h(record["setid"])} · v{h(record.get("version", ""))}'
        f' · Label {h(record.get("effective_date", ""))} · Retrieved {h(record.get("retrieved_at", ""))}</p></section>'
    )
    return out

