"""Product identity and responsive, label-backed dose bars."""
from base64 import b64encode
from html import escape
from pathlib import Path

from composition import chart_groups, strength
from molecular_assets import structure_tile, accent
from ingredient_evidence import inactive_evidence

STYLE = '''<style>
.composition-hero{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,34%);align-items:center;gap:24px;padding:clamp(16px,4vw,36px);margin-bottom:18px;background:linear-gradient(120deg,#e2f2ee,#f3f8f7);border:1px solid #cbe2df;border-radius:20px;color:#153e44}
.composition-hero h1{font-size:clamp(1.5rem,3vw,2.5rem);line-height:1.2;margin:0 0 10px;padding:0;color:inherit;overflow-wrap:anywhere}
.composition-hero p{color:#3b5e61;margin:0;font-size:.95rem}
.composition-hero img{display:block;width:100%;height:auto;aspect-ratio:16/10;object-fit:cover;border-radius:12px}
.product-overview {
    padding: clamp(14px, 3vw, 28px);
    margin: 8px 0 14px;
    color: #17384a;
    background: linear-gradient(135deg, #fff 50%, #eef6f5);
    border: 1px solid #cbdedb;
    border-radius: 20px;
    container-type: inline-size;
}
.product-overview__head {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 8px 18px;
    margin-bottom: 16px;
}
.product-overview .product-overview__title {
    flex: 1 1 15rem;
    min-width: 0;
    margin: 0;
    padding: 0;
    color: inherit;
    font-size: clamp(1.25rem, 3vw, 1.8rem);
    overflow-wrap: anywhere;
}
.product-overview .product-overview__source {
    display: inline-flex;
    align-items: center;
    min-height: 44px;
    padding: 4px 12px;
    border: 1px solid #a5cbc1;
    border-radius: 10px;
    background: #fff;
    color: #145a50;
    font-size: .875rem;
    font-weight: 650;
    text-decoration: underline;
    text-underline-offset: 3px;
}
.product-overview .product-overview__source:hover { background: #e6f4ef; }
.product-overview .product-overview__source:focus-visible {
    outline: 2px solid #145a50;
    outline-offset: 3px;
}
.product-overview .product-overview__fields {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 8px;
    margin: 0;
    padding: 0;
}
.product-overview__field {
    position: relative;
    min-height: 60px;
    box-sizing: border-box;
    padding: 10px;
    padding-inline-start: 58px;
    background: #fff;
    border: 1px solid #d5e5e2;
    border-radius: 12px;
    overflow-wrap: anywhere;
}
.product-overview .product-overview__icon {
    position: absolute;
    top: 10px;
    inset-inline-start: 10px;
    width: 38px;
    height: 38px;
    padding: 5px;
    box-sizing: border-box;
    border-radius: 9px;
    background: #e4f4eb;
}
.product-overview__field--identifier .product-overview__icon { background: #e8f1fa; }
.product-overview__field--label .product-overview__icon { background: #f1ecfa; }
.product-overview .product-overview__field dt {
    color: #4f686d;
    font-size: .77rem;
    font-weight: 600;
}
.product-overview .product-overview__field dd {
    margin: 2px 0 0;
    color: #17384a;
    font-size: .94rem;
    font-weight: 650;
    font-variant-numeric: tabular-nums;
}
.product-overview__detail {
    display: block;
    margin-top: 2px;
    color: #4f686d;
    font-size: .76rem;
    font-weight: 400;
}
@container (max-width: 540px) {
    .product-overview .product-overview__fields { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .product-overview__field--form { grid-column: 1 / -1; }
    .product-overview__field {
        min-height: 52px;
        padding: 8px;
        padding-inline-start: 44px;
    }
    .product-overview .product-overview__icon {
        inset: 8px auto auto 8px;
        width: 28px;
        height: 28px;
        padding: 4px;
    }
}
.composition-section-nav { display: none; }
.composition-section-anchor { scroll-margin-top: 4.5rem; }
.dose-figure{background:#fbfcfe;border:1px solid #c9e2de;border-radius:20px;padding:28px 30px;margin:14px 0 18px;color:#133e43;box-sizing:border-box}.dose-figure *{box-sizing:border-box}.dose-kicker{font-size:.74rem;letter-spacing:.12em;color:#4c7476;text-transform:uppercase}.dose-title{font-size:1.35rem;font-weight:700;margin:5px 0 12px}.dose-axis{display:flex;justify-content:space-between;border-bottom:1px solid #a6c6c3;font-size:.8rem;color:#4c696e;padding-bottom:8px;margin-bottom:24px}.dose-row{margin:0 0 26px}.dose-row-head{display:flex;justify-content:space-between;gap:12px;align-items:flex-end;margin-bottom:10px}.dose-name{font-size:1.05rem;font-weight:650;overflow-wrap:anywhere}.dose-value{font-weight:750;font-size:1.25rem;white-space:nowrap;color:#075d59}.dose-bar{height:40px;border-radius:0 8px 8px 0;background:var(--ingredient-accent,#147d85)}.dose-basis{font-size:.8rem;color:#46666b;margin-top:8px;overflow-wrap:anywhere}.dose-foot{font-size:.8rem;color:#48686d;margin-top:16px}.unknown-panel{border:1px dashed #9caeb3;background:repeating-linear-gradient(135deg,#f4f6f7,#f4f6f7 8px,#eef1f2 8px,#eef1f2 16px);border-radius:14px;padding:18px 20px;color:#41565d;margin:16px 0}.unknown-heading{font-weight:650;margin-bottom:10px}.unknown-chips{display:flex;flex-wrap:wrap;gap:8px;list-style:none;padding:0;margin:0}.unknown-chip{display:block;background:#fff;border:1px solid #c8d2d5;border-radius:6px;padding:5px 9px;margin:3px;font-size:.78rem;overflow-wrap:anywhere;max-width:100%}.unknown-note{font-size:.8rem;margin-top:10px}.unscaled-amount{border-left:3px solid #7c96a4;padding:8px 16px;margin:12px 0;color:#304e5a;overflow-wrap:anywhere}
.dose-axis{margin-left:164px;margin-bottom:10px}.dose-row{display:grid;grid-template-columns:144px minmax(0,1fr);gap:20px;align-items:center;padding:6px 0 10px;border-bottom:1px solid #e3e8ee;margin-bottom:4px}.dose-row:last-of-type{border-bottom:0}.dose-row-head{align-items:center}.dose-value{color:var(--ingredient-accent,#147d85);font-size:1.35rem}.dose-name{font-size:.98rem;letter-spacing:.02em}.dose-bar{height:26px;border-radius:0 6px 6px 0}.dose-basis{line-height:1.6;color:#647182}.molecule-tile{width:144px;text-align:center}.molecule-image,.molecule-placeholder{display:block!important;width:144px!important;height:101px!important;object-fit:contain!important;border:0!important;background:transparent!important;padding:0!important;box-shadow:none!important;border-radius:0!important}.molecule-placeholder{display:flex!important;align-items:center;justify-content:center;background:#f0f3f6!important;border:1px dashed #a6b0bd!important;border-radius:12px!important;color:#8a96a4;font-size:40px}.molecule-caption{font-size:.65rem;line-height:1.5;color:#697689;margin-top:6px;overflow-wrap:anywhere}.molecule-caption a{color:#526277;text-decoration:underline;text-underline-offset:2px}.molecule-caption span{font-size:.6rem}.dose-content{min-width:0}.dose-figure .dose-foot{color:#6b7583}.unknown-chip::before{content:"▧ ";color:#8995a4}
@media(max-width:600px){.dose-figure{padding:20px 14px}.dose-title{font-size:1.15rem;margin-bottom:16px}.dose-axis{font-size:.7rem;margin-left:112px;margin-bottom:12px}.dose-row{grid-template-columns:96px minmax(0,1fr);gap:16px;padding:12px 0 18px}.molecule-tile{width:96px}.molecule-image,.molecule-placeholder{width:96px!important;height:74px!important}.molecule-caption{font-size:.58rem}.dose-row-head{display:block}.dose-value{display:block;font-size:1.05rem;margin-top:6px;white-space:normal}.dose-name{font-size:.85rem}.dose-bar{height:24px}.dose-basis{font-size:.69rem;line-height:1.5}.unknown-panel{padding:14px}}
</style>'''

PRODUCT_ICON_DIR = Path(__file__).with_name('assets') / 'product-icons'


def product_overview_html(product, record, release, source, lang):
    def tr(ko, en):
        return ko if lang == 'ko' else en

    undisclosed = tr('미공개', 'Not disclosed')
    effective_date = record.get('effective_date') or ''
    if len(effective_date) == 8 and effective_date.isascii() and effective_date.isdigit():
        effective_date = f'{effective_date[:4]}-{effective_date[4:6]}-{effective_date[6:]}'
    date_detail = tr('시행일 ', 'Effective ') + effective_date if effective_date else ''
    fields = (
        ('form', tr('제형', 'Dosage form'), product.get('form') or undisclosed, release),
        ('identifier', tr('제품 코드 (NDC)', 'Product code (NDC)'), product.get('ndc') or undisclosed, ''),
        ('label', tr('SPL 라벨 버전', 'SPL label version'), record.get('version') or undisclosed, date_detail),
    )
    entries = []
    for icon, title, value, detail in fields:
        png = b64encode((PRODUCT_ICON_DIR / f'{icon}.png').read_bytes()).decode('ascii')
        detail_html = f'<span class="product-overview__detail">{escape(detail)}</span>' if detail else ''
        entries.append(
            f'<div class="product-overview__field product-overview__field--{icon}">'
            f'<dt><img class="product-overview__icon" src="data:image/png;base64,{png}" '
            f'alt="" width="38" height="38">{title}</dt><dd>{escape(value)}{detail_html}</dd></div>'
        )

    title = escape(product.get('name') or tr('제품명 미공개', 'Product name not disclosed'))
    link_label = tr('DailyMed 원문 라벨', 'Original DailyMed label')
    navigation_label = tr('제품 결과 바로가기', 'Jump to product results')
    return (
        '<section class="product-overview" aria-labelledby="product-overview-title">'
        '<div class="product-overview__head">'
        f'<h2 class="product-overview__title" id="product-overview-title">{title}</h2>'
        f'<a class="product-overview__source" href="{escape(source, quote=True)}" '
        f'target="_blank" rel="noopener noreferrer">{link_label}</a></div>'
        f'<dl class="product-overview__fields">{"".join(entries)}</dl>'
        f'<nav class="composition-section-nav" aria-label="{navigation_label}">'
        f'<a href="#medilens-ingredients">{tr("성분 지도", "Ingredients")}</a>'
        f'<a href="#medilens-label-safety">{tr("사용 전 확인", "Label safety")}</a>'
        f'<a href="#medilens-amounts">{tr("함량·첨가제", "Amounts")}</a>'
        '</nav></section>'
    )


def per_unit(product, group, ko=False):
    if group == 'mg / mL':
        return '1 mL당' if ko else 'per mL'
    denominator = group.split(' / ',1)[-1]
    if denominator != 'unit' and not denominator.endswith(' unit'):
        return denominator+'당' if ko else 'per '+denominator
    count = denominator[:-5] if denominator.endswith(' unit') else '1'
    if count != '1':
        return count+'투여 단위당' if ko else 'per '+count+' dosage units'
    form = product['form'].upper()
    if 'TABLET' in form:
        return '1정당' if ko else 'per tablet'
    if 'CAPSULE' in form:
        return '1캡슐당' if ko else 'per capsule'
    return '1투여 단위당' if ko else 'per dosage unit'

def fmt(value):
    if value != 0 and abs(value) < 0.000001:
        return f'{value:.6g}'  # Preserve small nonzero strengths instead of rounding to zero.
    return f'{value:,.6f}'.rstrip('0').rstrip('.')

def dose_visual_html(product, lang='en', basis='normalized'):
    ko = lang == 'ko'
    def tr(k,e): return k if ko else e
    active=[i for i in product['ingredients'] if i['active']]
    groups=chart_groups(active, basis)
    output=[]
    plotted=[]
    for unit, values in groups.items():
        denominator=per_unit(product,unit,ko)
        maximum=max(x['amount'] for x in values)
        title=tr('활성 성분 함량 · ','Active ingredient amounts · ')+denominator
        html='<figure class="dose-figure" aria-label="'+escape(title,quote=True)+'"><div class="dose-kicker">'+tr('레이블 기반 정량 시각화','LABEL-BACKED DOSE VISUALIZATION')+'</div><div class="dose-title">'+escape(title)+'</div>'
        html+='<div class="dose-axis" aria-hidden="true"><span>0 mg</span><span>'+fmt(maximum/2)+' mg</span><span>'+fmt(maximum)+' mg</span></div>'
        for row in values:
            plotted.append((row['ingredient'],row['basis']))
            amount=(denominator+' '+fmt(row['amount'])+' mg') if ko else (fmt(row['amount'])+' mg '+denominator)
            width=row['amount']/maximum*100
            html+='<div class="dose-row" style="--ingredient-accent:'+accent(row)+'">'+structure_tile(row,lang)+'<div class="dose-content"><div class="dose-row-head"><span class="dose-name">'+escape(row['ingredient'])+'</span><span class="dose-value">'+escape(amount)+'</span></div><div class="dose-bar" style="width:'+f'{width:.6f}'+'%" aria-hidden="true"></div><div class="dose-basis">'+tr('강도 기준: ','Strength basis: ')+escape(row['basis'])+' · '+tr('원문: ','Label: ')+escape(row['original_strength'] or '')+'</div></div></div>'
        if len(values)==1:
            note=tr('축의 끝은 이 레이블 함량입니다. 최대 복용량이나 제품 총질량을 뜻하지 않습니다.','Axis ends at this declared amount. It is not a maximum dose or total product mass.')
        else:
            note=tr('막대 길이는 표시된 질량에 비례합니다. 축은 가장 큰 표시 함량에서 끝납니다.','Bar lengths are proportional to declared mass. Axis ends at the largest displayed amount.')
        html+='<figcaption class="dose-foot">'+note+'<br>'+tr('구조 이미지는 같은 크기로 표시합니다. 색은 성분 구분용이며 효능·위험도를 뜻하지 않습니다.','Structure images use equal display boxes. Accent colors identify ingredients, not potency or risk.')+'</figcaption></figure>'
        output.append(html)
    for i in active:
        if (i['name'],i['basis']) not in plotted:
            output.append('<div class="unscaled-amount">'+structure_tile(i,lang)+'<b>'+escape(i['name'])+'</b> · '+escape(strength(i) or tr('함량 미공개','Amount not disclosed'))+'<br><small>'+tr('호환되는 단위 또는 강도 기준이 없어 비례 그래프를 표시하지 않습니다.','No proportional bar: compatible units or strength basis unavailable.')+'</small></div>')
    return ''.join(output)

def excipient_visual_html(product,lang='en',narrative=None):
    ko=lang=='ko'
    def tr(k,e):return k if ko else e
    inactive=inactive_evidence(product,narrative or [])
    unknown=[i for i in inactive if strength(i) is None]
    disclosed=[i for i in inactive if strength(i) is not None]
    html=''
    if unknown:
        html='<aside class="unknown-panel"><div class="unknown-heading">'+tr('첨가제 · 함량 미공개','Excipients · quantities not disclosed')+'</div>'
        html+='<ul class="unknown-chips">'+''.join('<li class="unknown-chip">'+escape(i['name']+(' · '+tr('조건부','conditional') if i.get('presence')=='conditional' else '')+(' · '+tr('원문 구절','narrative phrase') if i.get('origin')=='narrative-only' else ''))+'</li>' for i in unknown)+'</ul>'
        html+='<div class="unknown-note">'+tr('빗금은 미공개 데이터입니다. 0 또는 함량 비율을 뜻하지 않습니다. 원문 구절은 구조화된 항목과 겹칠 수 있습니다.','Hatching indicates missing quantity data, not zero or a composition share. Narrative phrases may overlap structured entries.')+'</div></aside>'
    if disclosed:
        html+='<div class="unscaled-amount">'+tr('공개된 첨가제 함량: ','Disclosed excipient amounts: ')+escape('; '.join(i['name']+' '+strength(i) for i in disclosed))+'</div>'
    if not inactive:
        html='<div class="unknown-panel">'+tr('이 구조화된 항목에는 첨가제 목록이 없습니다.','No inactive ingredient list in this structured entry.')+'</div>'
    return html

# Only composition-specific classes are styled; the legacy safety workspace is untouched.
STYLE += """<style>
.composition-hero{color:#152f40}.composition-hero h1{letter-spacing:-.045em}.composition-hero p{font-size:.88rem;color:#526574}.dose-figure{background:#fff;border-color:#d4e0e7;border-radius:24px;box-shadow:0 9px 28px #153e4406}.dose-title{color:#17384a;letter-spacing:-.03em}.dose-bar{border-radius:0 8px 8px 0}.dose-value{font-variant-numeric:tabular-nums}.unknown-panel{border-color:#b6c9d2;border-radius:18px}.unknown-chip{border-color:#cfdae1;border-radius:8px}.unknown-heading{letter-spacing:-.02em}
@media (max-width: 680px) {
    .composition-hero {
        grid-template-columns: minmax(0, 1fr) clamp(60px, 20vw, 86px);
        gap: 12px;
        border-radius: 14px;
        padding: 12px;
        margin-bottom: 0;
    }
    .composition-hero h1 { font-size: 1.35rem; line-height: 1.2; margin: 0 0 5px; }
    .composition-hero p { font-size: .84rem; line-height: 1.5; word-break: keep-all; }
    .composition-hero img { aspect-ratio: 1; border-radius: 9px; height: auto; }
    .st-key-composition-search-panel input { font-size: 16px; min-height: 44px; }
    .st-key-composition-search-panel summary,
    .st-key-composition-search-panel [data-testid="stFormSubmitButton"] button { min-height: 44px; }
    .product-overview { padding: 12px; border-radius: 16px; margin-bottom: 4px; }
    .product-overview__head { margin-bottom: 10px; }
    .composition-section-nav {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 5px;
        margin-top: 10px;
    }
    .composition-section-nav a {
        display: grid;
        place-items: center;
        min-height: 44px;
        padding: 4px;
        text-align: center;
        color: #145a50;
        background: #edf7f4;
        border: 1px solid #c5e1da;
        border-radius: 8px;
        font-size: .78rem;
        font-weight: 650;
        line-height: 1.25;
        text-decoration: none;
    }
    .composition-section-nav a:focus-visible { outline: 2px solid #145a50; outline-offset: 2px; }
}
@media (max-width: 400px) {
    .dose-axis { margin-left: 76px; }
    .dose-row { grid-template-columns: 64px minmax(0, 1fr); gap: 12px; }
    .molecule-tile { width: 64px; }
    .molecule-image, .molecule-placeholder { width: 64px!important; height: 54px!important; }
}
</style>"""
