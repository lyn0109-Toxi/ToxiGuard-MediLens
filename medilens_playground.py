"""An evidence-preserving ingredient playground, isolated in its own iframe.

The artwork is decorative. Motion, position and icon size carry no chemical or
clinical meaning. All product strings enter the DOM through textContent only.
"""
from __future__ import annotations

import base64
from functools import lru_cache
import hashlib
import inspect
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components
from pharmacy import is_safe_source_url
from ingredient_briefs import ingredient_brief
from ingredient_mechanisms import SITES, MOTIONS, ingredient_mechanism


_ART = Path(__file__).with_name('assets') / 'mobile' / 'ingredients'
_ROLE_ART = Path(__file__).with_name('assets') / 'mobile' / 'understand'
_MECHANISM_ART = Path(__file__).with_name('assets') / 'mobile' / 'mechanisms'
_BODY_SITES = SITES
_MOTIONS = MOTIONS


def _local(value, lang):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return next((value.get(key) for key in (lang, 'en', 'ko')
                     if isinstance(value.get(key), str) and value[key].strip()), '')
    return ''


def _source(value):
    return value if is_safe_source_url(value) else ''


@lru_cache(maxsize=28)
def _image(name):
    # Names are selected from this fixed local asset set, never from source text.
    allowed = {f'compound-active-{n:02d}.png' for n in (1, 2)} | {
        f'compound-excipient-{n:02d}.png' for n in (1, 2, 3, 4)}
    if name in {site + '-v1.png' for site in _BODY_SITES}:
        path = _MECHANISM_ART / name
    elif name in {'role-active-v1.png', 'role-excipient-v1.png'}:
        path = _ROLE_ART / name
    elif name in allowed:
        path = _ART / name
    else:
        raise ValueError('Unknown playground artwork')
    return 'data:image/png;base64,' + base64.b64encode(path.read_bytes()).decode('ascii')


def _payload(product, lang, motion_enabled):
    rows, artwork = [], {}
    for ingredient in product.get('ingredients', []):
        if not isinstance(ingredient, dict):
            continue
        name = _local(ingredient.get('name'), lang)
        amount = _local(ingredient.get('amount'), lang)
        original_status = ingredient.get('amountStatus')
        # A visible source string does not override an explicit unverified status.
        status = ('confirmed' if amount.strip() and original_status != 'unavailable'
                  else 'not-published' if not amount.strip() and original_status == 'not-published'
                  else 'unavailable')
        kind = ingredient.get('kind')
        kind = kind if kind in ('active', 'excipient') else 'unverified'
        mechanism = ingredient_mechanism(ingredient, product, lang)
        mechanism['sourceUrl'] = _source(mechanism.get('sourceUrl'))
        reviewed = (kind == 'active' and mechanism.get('scope') == 'general-ingredient'
                    and mechanism.get('site') in _BODY_SITES and mechanism.get('motion') in _MOTIONS)
        asset = ('role-active-v1.png' if kind == 'active' else 'role-excipient-v1.png'
                 if kind == 'excipient' else 'compound-excipient-01.png')
        if reviewed:
            asset = mechanism['site'] + '-v1.png'
        artwork.setdefault(asset, _image(asset))
        declarations = []
        for declaration in ingredient.get('declarations', []):
            if not isinstance(declaration, dict):
                continue
            declarations.append({field: declaration.get(field, '') if isinstance(declaration.get(field, ''), str) else ''
                                 for field in ('amount', 'unit', 'basis', 'equivalent', 'note', 'sourceText')}
                                | {'sourceUrl': _source(declaration.get('sourceUrl'))})
        raw_quantity = ingredient.get('quantity')
        quantity = {}
        if isinstance(raw_quantity, dict):
            for side in ('numerator', 'denominator'):
                raw = raw_quantity.get(side)
                if isinstance(raw, dict):
                    quantity[side] = {key: raw.get(key, '') if isinstance(raw.get(key, ''), str) else ''
                                      for key in ('value', 'unit')}
        brief = ingredient_brief(ingredient, product, lang)
        if kind == 'active' and not reviewed and brief.get('scope') == 'general-ingredient':
            # Conflicting reviewed KO/EN names cannot fall back to whichever
            # general role happened to be encountered first.
            brief = {key: mechanism[key] for key in ('title', 'scope', 'sourceUrl')} | {'text': mechanism['summary']}
        brief['sourceUrl'] = _source(brief.get('sourceUrl'))
        rows.append({'name': name, 'kind': kind, 'amount': amount, 'status': status, 'brief': brief,
                     'mechanism': mechanism if reviewed else None,
                     'note': _local(ingredient.get('note'), lang), 'quantity': quantity,
                     'strengthBasis': _local(ingredient.get('strengthBasis'), lang),
                     'declarations': declarations, 'asset': asset,
                     'sourceUrl': _source(ingredient.get('sourceUrl')) or _source(product.get('sourceUrl'))})
    return {'lang': lang, 'motionEnabled': motion_enabled is True,
            'ingredients': rows, 'artwork': artwork}


def build_playground_html(product, lang='ko', motion_enabled=True):
    """Build a self-contained document, preserving source amounts and conditions."""
    lang = 'ko' if lang == 'ko' else 'en'
    data = json.dumps(_payload(product, lang, motion_enabled), ensure_ascii=False, allow_nan=False)
    # JSON is data, not HTML. In particular, a source string cannot close script.
    data = (data.replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e')
            .replace('\u2028', '\\u2028').replace('\u2029', '\\u2029'))
    css = Path(__file__).with_name('medilens_mechanism.css').read_text()
    return _DOCUMENT.replace('__MECHANISM_CSS__', css, 1).replace('__LANG__', lang, 1).replace('__PAYLOAD__', data, 1)


def render_playground(product, lang='ko', motion_enabled=True):
    """Render with automatic content height when supported by Streamlit."""
    html = build_playground_html(product, lang, motion_enabled)
    title = '성분 한눈에와 원문 근거' if lang == 'ko' else 'Ingredient overview and source evidence'
    frame = getattr(st, 'iframe', None)
    try:
        modern_frame = callable(frame) and 'alt' in inspect.signature(frame).parameters
    except (TypeError, ValueError):
        modern_frame = False
    if modern_frame:
        frame(html, width='stretch', height='content', alt=title)
    else:
        # Streamlit 1.57 supports the same interactions; long evidence can scroll.
        components.html(html, height=680, scrolling=True)


_DOCUMENT = r'''<!doctype html>
<html lang="__LANG__"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{font-family:ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#243f3b;background:transparent;font-synthesis:none}
*{box-sizing:border-box}body{margin:0;padding:3px}button,a{-webkit-tap-highlight-color:transparent}button{font:inherit;color:inherit;cursor:pointer;touch-action:manipulation}button:disabled{cursor:default;opacity:.56}
button:focus-visible,a:focus-visible,summary:focus-visible{outline:3px solid #207363;outline-offset:3px}
.playground{max-width:760px;margin:0 auto;padding:22px 20px 18px;border:1px solid #d6e5df;border-radius:22px;background:linear-gradient(155deg,#f5faf7,#fff 72%);overflow:hidden}
.eyebrow{margin:0 0 7px;color:#587267;font-size:12px;font-weight:750;letter-spacing:.1em}.title{font-size:clamp(23px,5.7vw,29px);line-height:1.3;letter-spacing:-.035em;margin:0}.intro{font-size:15px;line-height:1.65;margin:9px 0 15px;color:#516961}
.controls{display:flex;gap:8px;flex-wrap:wrap}.control{min-height:44px;padding:10px 15px;border:1px solid #c9dbd2;border-radius:12px;background:#fff;font-size:14px;font-weight:650}.control.primary{background:#335f52;color:#fff;border-color:#335f52}.motion-note{font-size:12px;color:#5d7169;min-height:19px;line-height:1.55;margin:9px 0 0}
.board{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;padding:20px 0 15px;min-height:12px}
.ingredient{min-height:178px;min-width:0;padding:15px 10px 12px;border:1px solid #d9e5df;background:#fff;border-radius:16px;display:flex;align-items:center;flex-direction:column;gap:8px;box-shadow:0 2px 8px #254c3e05;position:relative;text-align:center;transition:border-color .16s ease,background-color .16s ease,box-shadow .16s ease}
.ingredient[aria-pressed="true"]{border:2px solid #377361;padding:14px 9px 11px;background:#f2f9f5;box-shadow:0 0 0 2px #37736112}.ingredient[aria-pressed="true"]::after{content:"✓";position:absolute;top:9px;right:9px;display:grid;place-items:center;width:21px;height:21px;border-radius:50%;color:#fff;background:#377361;font-size:13px;font-weight:800}
.ingredient.excipient[aria-pressed="true"]{border-color:#74618f;background:#f7f5fa}.ingredient.excipient[aria-pressed="true"]::after{background:#74618f}.art{display:block;width:94px;height:94px;object-fit:contain;pointer-events:none;animation:float var(--duration,4.8s) ease-in-out infinite;animation-delay:var(--delay,0s);animation-play-state:paused;transform-origin:50% 60%;filter:drop-shadow(0 7px 5px #49625412)}
.playing .art{animation-play-state:running}@keyframes float{0%,100%{transform:translateY(2px) rotate(-3deg)}50%{transform:translateY(-6px) rotate(3deg)}}
.kind{font-size:12px;font-weight:700;color:#346650;background:#edf5ef;padding:3px 9px;border-radius:20px}.excipient .kind{color:#6a587e;background:#f1edf6}.unverified .kind{color:#62636c;background:#eeeef3}
.ingredient-name{font-weight:700;font-size:14px;line-height:1.45;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;max-width:100%}.ingredient-state{font-size:12px;line-height:1.45;color:#5c7065}.ingredient-state.unavailable{color:#8b591e}
.pages{display:flex;align-items:center;justify-content:center;gap:12px;margin:0 0 16px}.page-button{min-width:44px;min-height:44px;border:1px solid #d0dfd7;background:#fff;border-radius:12px;font-size:22px}.page-label{font-size:13px;color:#52695f;line-height:1.5;text-align:center;min-width:106px}
.detail{background:#fff;border:1px solid #d9e5de;border-radius:16px;padding:20px;overflow-wrap:anywhere}.detail-eyebrow{font-size:12px;font-weight:700;letter-spacing:.04em;color:#5f7468;margin:0 0 8px}.detail h3{font-size:21px;line-height:1.4;letter-spacing:-.025em;margin:0 0 11px}.detail-kind{font-size:14px;color:#52695f}.amount{font-size:18px;font-weight:700;line-height:1.65;white-space:pre-wrap;margin:12px 0}.status{display:inline-block;padding:6px 10px;border-radius:8px;background:#f0f4f2;font-size:13px;color:#53685e}.status.unavailable{background:#fff3e6;color:#88551f}.status.confirmed{background:#edf6ef;color:#356b4b}.note,.record-line{white-space:pre-wrap;font-size:16px;line-height:1.7;margin:12px 0 0;color:#4e655b}.record-label{font-weight:700}.source{display:inline-flex;align-items:center;min-height:44px;padding:10px 0;color:#2f6e61;font-size:15px;font-weight:700;text-underline-offset:3px}.missing-source{font-size:14px;color:#63736a;margin:12px 0 0}
.brief{margin:14px 0;padding:15px;border-radius:13px;background:#edf6f1;border:1px solid #dceae2}.brief h4{font-size:16px;margin:0 0 7px;line-height:1.5}.brief p{font-size:15px;line-height:1.7;margin:0}.brief .brief-scope{font-size:12px;color:#5d7066;line-height:1.65;margin-top:8px}.brief .source{font-size:13px;padding-bottom:0}.brief.unverified,.brief.listed-excipient{background:#f3f2f7;border-color:#e5e2ec}.playing .brief{animation:reveal .2s ease-out}@keyframes reveal{from{opacity:.6;transform:translateY(3px)}to{opacity:1;transform:translateY(0)}}
.playground{background:radial-gradient(ellipse at 8% 0,#e6f4eb,transparent 55%),linear-gradient(145deg,#fafdfb,#f8f6fc);padding:20px;border-radius:24px}.eyebrow{display:none}.intro{font-size:13px;margin:6px 0 0}.heading-row{display:flex;align-items:center;justify-content:space-between;gap:10px}.controls{flex-wrap:nowrap;gap:6px}.control{width:44px;min-width:44px;padding:0;font-size:20px;display:grid;place-items:center;border-radius:50%;background:#ffffffd9}.control.primary{background:#315d50}.motion-note{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);margin:-1px}
.simple-selector{border:1px solid #d9e5de;background:#ffffffb8;border-radius:17px;padding:0 13px;margin-top:12px}.simple-selector>summary{font-size:14px;font-weight:700;min-height:48px;line-height:1.5}.simple-selector .board{padding-top:12px}.detail{margin-top:13px}.brief{display:flex;flex-direction:column;gap:2px;padding:10px 13px 15px;text-align:center;background:linear-gradient(150deg,#edf7f1,#fafdfb)}.brief .selected-art{width:162px;height:162px;flex:0 0 162px}.brief-copy{width:100%}.brief h4{font-size:24px;line-height:1.4;margin:5px 0 8px}.brief .brief-scope{font-size:11px}.plain-explanation{font-size:15px;line-height:1.75;margin:10px 0 0;color:#38594b;overflow-wrap:anywhere}.kind-explainer{font-size:12px;line-height:1.5;color:#577362;margin:0 0 4px}.illustration-note{font-size:11px;color:#637a6a;line-height:1.5;margin:8px 0 0}.simple-selector .art{width:76px;height:76px}.simple-selector .ingredient{min-height:160px}.simple-selector .ingredient::before{display:none}
.board{gap:12px;padding:20px 0 14px}.ingredient{min-height:182px;padding:29px 10px 12px;gap:7px;background:#ffffffd4;border-radius:22px;overflow:hidden}.ingredient[aria-pressed="true"]{padding:28px 9px 11px;background:#edf8f1;box-shadow:0 5px 18px #46765b14}.ingredient::before{content:"";position:absolute;top:34px;left:50%;width:92px;height:92px;margin-left:-46px;border-radius:50%;background:radial-gradient(circle,#deeee9cc,transparent 72%);pointer-events:none}.ingredient.excipient::before{background:radial-gradient(circle,#ebe4f7cc,transparent 72%)}.ingredient[aria-pressed="true"]::after{top:auto;bottom:8px;right:8px;width:18px;height:18px;font-size:11px}.kind{position:absolute;top:10px;left:10px;padding:2px 7px;font-size:10px}.ingredient-state{position:absolute;top:9px;right:10px;min-width:20px;min-height:20px;display:grid;place-items:center;border-radius:6px;font-size:11px;font-weight:750;color:#68766f;background:#eff3f0}.ingredient-state.unavailable{background:#fff2e3;color:#8b591e}.ingredient-name{-webkit-line-clamp:2;font-size:13px;line-height:1.4;min-height:36px;position:relative}.pages{margin-bottom:12px}.page-label{font-size:12px}.page-button{border-radius:50%}
.detail{border-radius:22px;padding:17px;background:#fff}.detail-eyebrow,.detail-kind{display:none}.detail h3{font-size:16px;margin:0;letter-spacing:-.01em}.brief{display:flex;align-items:center;gap:14px;padding:14px 10px;border:0;border-radius:18px;margin:12px 0;background:linear-gradient(105deg,#eef7f1,#f7faf7)}.brief.listed-excipient,.brief.unverified{background:linear-gradient(105deg,#f1edf8,#faf9fc)}.brief .selected-art{width:100px;height:100px;flex:0 0 100px;object-fit:contain}.brief-copy{min-width:0}.brief h4{font-size:21px;letter-spacing:-.025em;margin:0 0 7px;line-height:1.35}.brief .brief-scope{display:inline-block;font-size:11px;line-height:1.5;padding:3px 7px;background:#ffffffb8;border-radius:20px;margin:0}.amount{font-size:17px;margin:10px 0;line-height:1.65}.status{font-size:12px;padding:4px 8px}.role-more{margin-top:12px}.role-more summary{display:flex;align-items:center;justify-content:space-between}.role-more summary::after{content:"+";font-size:19px;color:#5a7668}.role-more[open] summary::after{content:"−"}.role-copy{font-size:14px;line-height:1.8;margin:10px 0}.display-guide{border:0;margin:10px 2px 0;padding:0}.display-guide summary{font-size:11px;font-weight:500;color:#6b7b72;min-height:36px;padding:9px 0}.display-guide .legend{margin:2px 0 8px}.playing .brief .selected-art{animation:float 4.8s ease-in-out infinite}.playing .ingredient[aria-pressed="true"]::before{animation:glow 3.4s ease-in-out infinite}@keyframes glow{50%{transform:scale(1.17);opacity:.55}}
details{margin-top:12px;border-top:1px solid #e5ece7;padding-top:7px}summary{min-height:44px;display:list-item;padding:12px 0;font-size:15px;font-weight:700;cursor:pointer}.declaration{padding:12px 0 15px;border-top:1px dashed #dae5de}.declaration:first-child{border-top:0}.source-text{font-size:16px;line-height:1.7;white-space:pre-wrap;color:#52675d}
.legend{font-size:12px;line-height:1.75;color:#5f7167;margin:14px 3px 0}.empty{font-size:15px;line-height:1.7;color:#53685e;margin:20px 0}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(hover:hover){.ingredient:hover{border-color:#8dae9d;box-shadow:0 4px 12px #335f5212}.ingredient[aria-pressed="true"]:hover{border-color:#377361}.ingredient.excipient[aria-pressed="true"]:hover{border-color:#74618f}.control:hover,.page-button:not(:disabled):hover{box-shadow:0 2px 8px #335f5214}}
@media(max-width:650px){.playground{padding:17px 12px 14px;border-radius:22px}.title{font-size:22px}.board{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding-top:16px}.ingredient{min-height:176px;padding-left:8px;padding-right:8px}.ingredient[aria-pressed="true"]{padding-left:7px;padding-right:7px}.art{width:88px;height:88px}.detail{padding:15px}.detail h3{font-size:16px}.intro{font-size:12px}.control{font-size:19px;padding:0}.brief .selected-art{width:82px;height:90px;flex-basis:82px}.brief{gap:9px;padding:12px 8px}.brief h4{font-size:20px}.brief .brief-scope{font-size:10px}.record-line{font-size:13px}}
@media(max-width:340px){.playground{padding:15px 10px}.board{gap:8px}.control{padding:10px 11px}.ingredient-name{font-size:13px}.art{width:68px;height:68px}.detail{padding:14px}}
@media(max-width:650px){.brief{display:flex;flex-direction:column;gap:2px;padding:8px 12px 14px}.brief .selected-art{width:150px;height:150px;flex-basis:150px}.brief h4{font-size:23px}.brief .brief-scope{font-size:11px}.plain-explanation{font-size:14px}.detail h3{font-size:14px}.simple-selector .art{width:74px;height:74px}.simple-selector .ingredient{min-height:158px}.simple-selector .board{gap:8px}.heading-row .title{font-size:21px}.controls .control{width:40px;min-width:40px;min-height:44px}}
@media(prefers-reduced-motion:reduce){.art{animation:none!important;transform:none!important}*{scroll-behavior:auto!important;transition:none!important}}
__MECHANISM_CSS__
</style></head><body>
<main class="playground" id="playground" aria-labelledby="playground-title">
<p class="eyebrow">INGREDIENT OVERVIEW</p><div class="heading-row"><h2 class="title" id="playground-title"></h2><div class="controls"><button type="button" class="control primary" id="motion"></button></div></div><p class="intro" id="intro"></p>
<p class="motion-note" id="motion-reason" role="status"></p>
<section class="detail" id="ingredient-detail" aria-labelledby="detail-name"></section>
<details class="simple-selector" id="ingredient-selector"><summary id="selector-label"></summary>
<div class="controls"><button type="button" class="control" id="shuffle"></button></div>
<div class="board" id="board" role="group"></div>
<nav class="pages" id="pages"><button type="button" class="page-button" id="previous"></button><span class="page-label" id="page-label"></span><button type="button" class="page-button" id="next"></button></nav>
</details>
<details class="display-guide"><summary id="display-guide-label"></summary><p class="legend" id="legend"></p></details><p class="sr-only" id="announcement" aria-live="polite" aria-atomic="true"></p>
</main>
<script type="application/json" id="playground-data">__PAYLOAD__</script>
<script>
(() => {
  'use strict';
  const data = JSON.parse(document.getElementById('playground-data').textContent);
  const ko = data.lang === 'ko';
  const tr = (k,e) => ko ? k : e;
  const el = id => document.getElementById(id);
  const make = (tag, value, className) => {const node=document.createElement(tag); if(value !== undefined)node.textContent=value; if(className)node.className=className; return node;};
  const words = {
    active:tr('주성분','Active ingredient'), excipient:tr('첨가제','Excipient'), unverified:tr('역할 미확인','Role unverified'),
    confirmed:tr('원문 수치 확인','Declared amount'), 'not-published':tr('수치 미공개','Amount not published'), unavailable:tr('조회 필요','Amount unverified')
  };
  const media = window.matchMedia('(prefers-reduced-motion: reduce)');
  const pageSize=6, pageCount=Math.max(1,Math.ceil(data.ingredients.length/pageSize));
  const firstReviewed=data.ingredients.findIndex(item=>item.kind==='active'&&item.mechanism);
  const firstActive=data.ingredients.findIndex(item=>item.kind==='active');
  const initial=firstReviewed>=0?firstReviewed:firstActive>=0?firstActive:data.ingredients.length?0:null;
  const state = {page:initial===null?0:Math.floor(initial/pageSize), selected:initial, userPaused:false, order:[]};
  el('playground-title').textContent=tr('성분이 하는 일','What ingredients do');
  el('intro').textContent=tr('성분을 고르면, 몸에서 하는 일을 볼 수 있어요','Choose an ingredient to see how it acts');
  el('selector-label').textContent=tr('다른 성분 보기','Choose another ingredient')+' · '+data.ingredients.length;
  el('shuffle').textContent='↻';el('shuffle').setAttribute('aria-label',tr('↻ 보기 순서 바꾸기','↻ Reorder cards'));el('shuffle').setAttribute('title',tr('보기 순서 바꾸기','Reorder cards'));
  el('display-guide-label').textContent=tr('개념 그림 · 미공개 ≠ 0','Concept art · Unpublished ≠ 0');
  el('previous').textContent='‹'; el('next').textContent='›';
  el('previous').setAttribute('aria-label',tr('이전 성분 페이지','Previous ingredient page'));
  el('next').setAttribute('aria-label',tr('다음 성분 페이지','Next ingredient page'));
  el('pages').setAttribute('aria-label',tr('성분 페이지 이동','Ingredient pages'));
  el('board').setAttribute('aria-label',tr('성분 선택','Choose an ingredient'));
  el('legend').textContent=tr('작용을 이해하기 위한 개념 그림이에요. 움직임은 실제 작용 속도·이동 경로·효과 크기를 뜻하지 않아요. 실제 제품의 모습·단면·분자 구조·성분 비율을 나타내지 않아요. 수치 미공개는 0이나 성분이 없다는 뜻이 아니에요.','Concept illustrations explain general action. Motion does not show actual speed, a measured drug route or effect size. These are not the actual product appearance, cross-section, molecular structure or ingredient ratios. An unpublished amount does not mean zero or absent.');
  function motion() {
    const paused=!data.motionEnabled || media.matches || state.userPaused || !data.ingredients.length;
    el('playground').classList.toggle('playing',!paused);
    el('motion').disabled=!data.motionEnabled || media.matches || !data.ingredients.length;
    el('motion').setAttribute('aria-pressed',String(paused));
    el('motion').textContent=paused ? '▶' : 'Ⅱ';
    el('motion').setAttribute('aria-label',paused ? tr('▶ 다시 움직이기','▶ Resume motion') : tr('Ⅱ 잠깐 멈추기','Ⅱ Pause motion'));
    el('motion').setAttribute('title',paused ? tr('움직임 재개','Resume motion') : tr('움직임 멈춤','Pause motion'));
    el('motion-reason').textContent=!data.motionEnabled ? tr('앱에서 동작을 꺼두었어요.','Motion is turned off in the app.')
      : media.matches ? tr('기기의 동작 줄이기 설정을 따르고 있어요.','Paused to respect your device’s reduced-motion setting.')
      : !data.ingredients.length ? tr('표시할 성분이 없어 움직임을 쉬고 있어요.','Motion is paused because no ingredients are available.')
      : state.userPaused ? tr('잠깐 멈춰 있어요. 원문은 계속 볼 수 있어요.','Motion is paused. You can still explore every source record.')
      : tr('작용을 설명하는 개념 애니메이션이에요.','Concept animation explaining the action.');
  }
  function source(parent, url) {
    if(!url)return;
    const link=make('a',tr('원문 근거 열기 ↗','Open original source ↗'),'source');
    link.href=url;link.target='_blank';link.rel='noopener noreferrer';parent.appendChild(link);
  }
  function line(parent,label,value) {
    if(!value)return;
    const p=make('p',undefined,'record-line');p.appendChild(make('span',label+' · ','record-label'));p.appendChild(make('span',value));parent.appendChild(p);
  }
  function mechanismPanel(item) {
    const info=item.mechanism;
    const panel=make('section',undefined,'mechanism m-'+info.motion);
    panel.setAttribute('data-mechanism',info.key);
    panel.setAttribute('data-site',info.site);
    panel.setAttribute('aria-label',tr('몸에서 하는 일','How it acts in the body'));
    panel.appendChild(make('p',info.organ,'body-site'));
    const scene=make('div',undefined,'body-scene');scene.setAttribute('aria-hidden','true');
    const image=make('img',undefined,'body-png');image.src=data.artwork[item.asset];image.alt='';image.draggable=false;scene.appendChild(image);
    const effect=make('div',undefined,'action-effect');
    ['signal','signal two','gate','response'].forEach(className=>effect.appendChild(make('span',undefined,className)));
    scene.appendChild(effect);panel.appendChild(scene);
    panel.appendChild(make('h4',info.title,'mechanism-title'));
    panel.appendChild(make('p',info.summary,'mechanism-summary'));
    const steps=make('ol',undefined,'action-steps');steps.setAttribute('aria-label',tr('작용 이해 3단계','Three parts of the action'));
    info.steps.forEach((text,index)=>{
      const step=make('li',undefined,'action-step');step.style.setProperty('--step-delay',(index*2)+'s');
      const number=make('span',String(index+1),'step-number');number.setAttribute('aria-hidden','true');step.appendChild(number);
      step.appendChild(make('span',text,'step-label'));steps.appendChild(step);
    });panel.appendChild(steps);
    panel.appendChild(make('p',info.site==='microbe'?tr('미생물 개념 그림 · 실제 형태 아님','Microbe concept art · not actual morphology'):tr('일반 성분 작용 · 개념 애니메이션','General ingredient action · concept animation'),'mechanism-caption'));
    return panel;
  }
  function detail() {
    const box=el('ingredient-detail');box.replaceChildren();
    if(state.selected===null){box.appendChild(make('h3',tr('확인된 성분이 없어요','No verified ingredients'),'empty'));box.firstChild.id='detail-name';return;}
    const item=data.ingredients[state.selected];
    box.appendChild(make('p',tr('선택한 성분 · 원문 기록','SELECTED INGREDIENT · SOURCE RECORD'),'detail-eyebrow'));
    const heading=make('h3',item.name || tr('이름 미확인','Name unverified'));heading.id='detail-name';box.appendChild(heading);
    box.appendChild(make('span',words[item.kind],'detail-kind'));
    const brief=item.brief;
    if(item.mechanism){
      box.appendChild(mechanismPanel(item));
    }else if(brief){
      const panel=make('div',undefined,'brief '+brief.scope),copy=make('div',undefined,'brief-copy');
      const image=make('img',undefined,'selected-art');image.src=data.artwork[item.asset];image.alt='';image.setAttribute('aria-hidden','true');panel.appendChild(image);
      copy.appendChild(make('p',item.kind==='active'?tr('주성분 · 약의 작용을 담당해요','Active · provides the medicine’s action'):item.kind==='excipient'?tr('첨가제 · 약을 만드는 데 함께 쓰여요','Inactive · helps form the medicine'):tr('역할 확인이 필요해요','Role needs review'),'kind-explainer'));
      copy.appendChild(make('h4',brief.title));
      copy.appendChild(make('p',brief.scope==='general-ingredient'?tr('일반 성분 설명','General ingredient role'):brief.scope==='listed-excipient'?tr('세부 기능 미확인','Specific function unverified'):tr('설명 확인 필요','Role needs review'),'brief-scope'));panel.appendChild(copy);box.appendChild(panel);
      copy.appendChild(make('p',item.kind==='excipient'?tr('이 제품에서 이 성분이 하는 구체적인 일은 원문을 확인해요.','Check the label for this ingredient’s specific function in the product.'):brief.text,'plain-explanation'));
      box.appendChild(make('p',tr('역할 설명용 그림 · 실제 모양·제형 아님','Role illustration · not the actual product or dosage form'),'illustration-note'));
    }
    if(item.amount)box.appendChild(make('p',item.amount,'amount'));
    box.appendChild(make('span',words[item.status],'status '+item.status));
    const explanation=make('details',undefined,'role-more');explanation.appendChild(make('summary',tr('설명·근거','Explanation & evidence')));
    if(brief){explanation.appendChild(make('p',brief.text,'role-copy'));explanation.appendChild(make('p',brief.scope==='general-ingredient'?tr('일반 성분 설명이에요. 이 제품의 용도·대상군은 레이블에서 확인해요.','General ingredient education. Check the product label for uses and patient groups.'):tr('이 제품에 기재된 역할 범위에서 안내해요.','Based on the role recorded for this product.'),'role-copy'));
      if(brief.sourceUrl){const a=make('a',tr('설명 근거 ↗','Explanation source ↗'),'source');a.href=brief.sourceUrl;a.target='_blank';a.rel='noopener noreferrer';explanation.appendChild(a);}}
    if(item.mechanism){
      explanation.appendChild(make('p',item.mechanism.summary,'role-copy'));
      explanation.appendChild(make('p',tr('그림과 움직임은 실제 작용 속도·성분의 이동 경로·효과 크기를 뜻하지 않아요. 제품의 적응증·제형·대상군은 별도로 확인해요.','The drawing and motion do not show actual speed, a measured drug route or effect size. Check product indications, dosage form and patient groups separately.'),'role-copy'));
      if(item.mechanism.sourceUrl){const a=make('a',tr('작용 설명 근거 ↗','Mechanism source ↗'),'source');a.href=item.mechanism.sourceUrl;a.target='_blank';a.rel='noopener noreferrer';explanation.appendChild(a);}
    }
    line(explanation,tr('함량 기준 물질','Amount basis substance'),item.strengthBasis);
    const recorded=make('details');recorded.appendChild(make('summary',tr('함량·원문 기록 자세히','Amount & original record details')));
    if(item.note)recorded.appendChild(make('p',item.note,'note'));
    const quantity=item.quantity || {};
    ['numerator','denominator'].forEach(side=>{
      const q=quantity[side];
      if(q && (q.value || q.unit))line(recorded,side==='numerator'?tr('원문 분자','Original numerator'):tr('원문 분모','Original denominator'),[q.value,q.unit].filter(Boolean).join(' '));
    });
    explanation.appendChild(recorded);
    source(explanation,item.sourceUrl);
    if(!item.sourceUrl)explanation.appendChild(make('p',tr('이 항목의 원문 링크를 확인하지 못했어요.','An original source link was not verified.'),'missing-source'));
    if(item.declarations.length){
      const more=make('details');more.appendChild(make('summary',tr('기재 근거 더 보기','Explore recorded evidence')));
      item.declarations.forEach(d=>{
        const record=make('div',undefined,'declaration');
        line(record,tr('원문 함량','Original amount'),[d.amount,d.unit].filter(Boolean).join(' '));
        line(record,tr('분량 기준','Stated basis'),d.basis);
        line(record,tr('동등량·기준 문구','Equivalence / basis wording'),d.equivalent);
        if(d.note)record.appendChild(make('p',d.note,'note'));
        if(d.sourceText)record.appendChild(make('p',d.sourceText,'source-text'));
        source(record,d.sourceUrl);more.appendChild(record);
      });explanation.appendChild(more);
    }
    box.appendChild(explanation);
  }
  function choose(index, announce=true, reveal=false) {
    state.selected=index;
    Array.from(el('board').children).forEach(button=>button.setAttribute('aria-pressed',String(Number(button.dataset.index)===index)));
    detail();
    if(announce)el('announcement').textContent=data.ingredients[index].name+' · '+tr('선택했어요','selected');
    const panel=el('ingredient-detail');
    if(reveal){el('ingredient-selector').open=false;if(typeof panel.scrollIntoView==='function')panel.scrollIntoView({block:'nearest',behavior:(!data.motionEnabled || media.matches || state.userPaused)?'auto':'smooth'});}
  }
  function render(shuffle=false) {
    const start=state.page*pageSize, end=Math.min(start+pageSize,data.ingredients.length);
    state.order=Array.from({length:end-start},(_,i)=>start+i);
    if(shuffle)for(let i=state.order.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[state.order[i],state.order[j]]=[state.order[j],state.order[i]];}
    const board=el('board');board.replaceChildren();
    state.order.forEach((index,position)=>{
      const item=data.ingredients[index],button=make('button',undefined,'ingredient '+item.kind);
      button.type='button';button.dataset.index=String(index);button.setAttribute('aria-controls','ingredient-detail');
      button.setAttribute('aria-label',(item.name || tr('이름 미확인','Name unverified'))+' · '+words[item.kind]+' · '+words[item.status]);
      button.setAttribute('aria-pressed',String(state.selected===index));
      const image=make('img',undefined,'art');image.src=data.artwork[item.asset];image.alt='';image.setAttribute('aria-hidden','true');image.draggable=false;
      image.style.setProperty('--duration',(4.5+(position%3)*.5)+'s');image.style.setProperty('--delay',(-position*1.1)+'s');
      button.appendChild(image);button.appendChild(make('span',words[item.kind],'kind'));
      button.appendChild(make('span',item.name || tr('이름 미확인','Name unverified'),'ingredient-name'));
      const status=make('span',item.status==='confirmed'?'123':item.status==='not-published'?'—':'?','ingredient-state '+item.status);status.setAttribute('title',words[item.status]);status.setAttribute('aria-hidden','true');button.appendChild(status);
      button.addEventListener('click',()=>choose(index,true,true));
      button.addEventListener('keydown',event=>{
        const columns=window.matchMedia('(max-width:650px)').matches?2:3;
        const shift={ArrowRight:1,ArrowLeft:-1,ArrowDown:columns,ArrowUp:-columns};
        if(!(event.key in shift) && event.key!=='Home' && event.key!=='End')return;
        event.preventDefault();
        const next=event.key==='Home'?0:event.key==='End'?state.order.length-1:Math.max(0,Math.min(state.order.length-1,position+shift[event.key]));
        board.children[next].focus();choose(state.order[next]);
      });board.appendChild(button);
    });
    el('previous').disabled=state.page===0;el('next').disabled=state.page>=pageCount-1;
    el('page-label').textContent=(state.page+1)+' / '+pageCount+' · '+data.ingredients.length+tr('개 성분',' ingredients');
    el('pages').hidden=data.ingredients.length===0;el('shuffle').disabled=data.ingredients.length===0;
    if(!data.ingredients.length)board.appendChild(make('p',tr('원문에서 성분을 확인한 뒤 다시 만나요.','Return after ingredient evidence is available.'),'empty'));
    detail();motion();
  }
  function page(delta) {
    state.page=Math.max(0,Math.min(pageCount-1,state.page+delta));state.selected=state.page*pageSize;
    render();el('board').firstChild.focus();
    el('announcement').textContent=tr('성분 페이지 ','Ingredient page ')+(state.page+1)+' / '+pageCount;
  }
  el('previous').addEventListener('click',()=>page(-1));el('next').addEventListener('click',()=>page(1));
  el('motion').addEventListener('click',()=>{state.userPaused=!state.userPaused;motion();});
  el('shuffle').addEventListener('click',()=>{render(true);el('announcement').textContent=tr('성분의 자리만 바꿨어요. 원문 기록은 그대로예요.','Positions changed. Original ingredient records are unchanged.');});
  if(media.addEventListener)media.addEventListener('change',motion);else if(media.addListener)media.addListener(motion);
  render();
})();
</script></body></html>'''
