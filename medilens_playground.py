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


_ART = Path(__file__).with_name('assets') / 'mobile' / 'ingredients'


def _local(value, lang):
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return next((value.get(key) for key in (lang, 'en', 'ko')
                     if isinstance(value.get(key), str) and value[key].strip()), '')
    return ''


def _source(value):
    return value if is_safe_source_url(value) else ''


@lru_cache(maxsize=6)
def _image(name):
    # Names are selected from this fixed local asset set, never from source text.
    allowed = {f'compound-active-{n:02d}.png' for n in (1, 2)} | {
        f'compound-excipient-{n:02d}.png' for n in (1, 2, 3, 4)}
    if name not in allowed:
        raise ValueError('Unknown playground artwork')
    return 'data:image/png;base64,' + base64.b64encode((_ART / name).read_bytes()).decode('ascii')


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
        family, count = ('active', 2) if kind == 'active' else ('excipient', 4)
        variant = int(hashlib.sha256(name.encode()).hexdigest(), 16) % count + 1
        asset = f'compound-{family}-{variant:02d}.png'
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
        brief['sourceUrl'] = _source(brief.get('sourceUrl'))
        rows.append({'name': name, 'kind': kind, 'amount': amount, 'status': status, 'brief': brief,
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
    return _DOCUMENT.replace('__LANG__', lang, 1).replace('__PAYLOAD__', data, 1)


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
        components.html(html, height=880, scrolling=True)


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
.ingredient.excipient[aria-pressed="true"]{border-color:#74618f;background:#f7f5fa}.ingredient.excipient[aria-pressed="true"]::after{background:#74618f}.art{display:block;width:80px;height:80px;object-fit:contain;pointer-events:none;animation:float var(--duration,9s) ease-in-out infinite;animation-delay:var(--delay,0s);animation-play-state:paused;transform-origin:50% 60%}
.playing .art{animation-play-state:running}@keyframes float{0%,100%{transform:translateY(1px) rotate(-1deg)}50%{transform:translateY(-3px) rotate(1deg)}}
.kind{font-size:12px;font-weight:700;color:#346650;background:#edf5ef;padding:3px 9px;border-radius:20px}.excipient .kind{color:#6a587e;background:#f1edf6}.unverified .kind{color:#62636c;background:#eeeef3}
.ingredient-name{font-weight:700;font-size:14px;line-height:1.45;overflow-wrap:anywhere;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;max-width:100%}.ingredient-state{font-size:12px;line-height:1.45;color:#5c7065}.ingredient-state.unavailable{color:#8b591e}
.pages{display:flex;align-items:center;justify-content:center;gap:12px;margin:0 0 16px}.page-button{min-width:44px;min-height:44px;border:1px solid #d0dfd7;background:#fff;border-radius:12px;font-size:22px}.page-label{font-size:13px;color:#52695f;line-height:1.5;text-align:center;min-width:106px}
.detail{background:#fff;border:1px solid #d9e5de;border-radius:16px;padding:20px;overflow-wrap:anywhere}.detail-eyebrow{font-size:12px;font-weight:700;letter-spacing:.04em;color:#5f7468;margin:0 0 8px}.detail h3{font-size:21px;line-height:1.4;letter-spacing:-.025em;margin:0 0 11px}.detail-kind{font-size:14px;color:#52695f}.amount{font-size:18px;font-weight:700;line-height:1.65;white-space:pre-wrap;margin:12px 0}.status{display:inline-block;padding:6px 10px;border-radius:8px;background:#f0f4f2;font-size:13px;color:#53685e}.status.unavailable{background:#fff3e6;color:#88551f}.status.confirmed{background:#edf6ef;color:#356b4b}.note,.record-line{white-space:pre-wrap;font-size:16px;line-height:1.7;margin:12px 0 0;color:#4e655b}.record-label{font-weight:700}.source{display:inline-flex;align-items:center;min-height:44px;padding:10px 0;color:#2f6e61;font-size:15px;font-weight:700;text-underline-offset:3px}.missing-source{font-size:14px;color:#63736a;margin:12px 0 0}
.brief{margin:14px 0;padding:15px;border-radius:13px;background:#edf6f1;border:1px solid #dceae2}.brief h4{font-size:16px;margin:0 0 7px;line-height:1.5}.brief p{font-size:15px;line-height:1.7;margin:0}.brief .brief-scope{font-size:12px;color:#5d7066;line-height:1.65;margin-top:8px}.brief .source{font-size:13px;padding-bottom:0}.brief.unverified,.brief.listed-excipient{background:#f3f2f7;border-color:#e5e2ec}.playing .brief{animation:reveal .2s ease-out}@keyframes reveal{from{opacity:.6;transform:translateY(3px)}to{opacity:1;transform:translateY(0)}}
details{margin-top:12px;border-top:1px solid #e5ece7;padding-top:7px}summary{min-height:44px;display:list-item;padding:12px 0;font-size:15px;font-weight:700;cursor:pointer}.declaration{padding:12px 0 15px;border-top:1px dashed #dae5de}.declaration:first-child{border-top:0}.source-text{font-size:16px;line-height:1.7;white-space:pre-wrap;color:#52675d}
.legend{font-size:12px;line-height:1.75;color:#5f7167;margin:14px 3px 0}.empty{font-size:15px;line-height:1.7;color:#53685e;margin:20px 0}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(hover:hover){.ingredient:hover{border-color:#8dae9d;box-shadow:0 4px 12px #335f5212}.ingredient[aria-pressed="true"]:hover{border-color:#377361}.ingredient.excipient[aria-pressed="true"]:hover{border-color:#74618f}.control:hover,.page-button:not(:disabled):hover{box-shadow:0 2px 8px #335f5214}}
@media(max-width:650px){.playground{padding:18px 14px 16px;border-radius:18px}.board{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;padding-top:17px}.ingredient{min-height:176px;padding-left:8px;padding-right:8px}.ingredient[aria-pressed="true"]{padding-left:7px;padding-right:7px}.art{width:76px;height:76px}.detail{padding:16px}.detail h3{font-size:20px}.intro{font-size:14px}.control{font-size:13px;padding:10px 12px}}
@media(max-width:340px){.playground{padding:15px 10px}.board{gap:8px}.control{padding:10px 11px}.ingredient-name{font-size:13px}.art{width:68px;height:68px}.detail{padding:14px}}
@media(prefers-reduced-motion:reduce){.art{animation:none!important;transform:none!important}*{scroll-behavior:auto!important;transition:none!important}}
</style></head><body>
<main class="playground" id="playground" aria-labelledby="playground-title">
<p class="eyebrow">INGREDIENT OVERVIEW</p><h2 class="title" id="playground-title"></h2><p class="intro" id="intro"></p>
<div class="controls"><button type="button" class="control primary" id="motion"></button><button type="button" class="control" id="shuffle"></button></div>
<p class="motion-note" id="motion-reason" role="status"></p>
<div class="board" id="board" role="group"></div>
<nav class="pages" id="pages"><button type="button" class="page-button" id="previous"></button><span class="page-label" id="page-label"></span><button type="button" class="page-button" id="next"></button></nav>
<section class="detail" id="ingredient-detail" aria-labelledby="detail-name"></section>
<p class="legend" id="legend"></p><p class="sr-only" id="announcement" aria-live="polite" aria-atomic="true"></p>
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
  const state = {page:0, selected:data.ingredients.length ? 0 : null, userPaused:false, order:[]};
  const pageSize=6, pageCount=Math.max(1,Math.ceil(data.ingredients.length/pageSize));
  el('playground-title').textContent=tr('성분 한눈에','Ingredient overview');
  el('intro').textContent=tr('성분을 눌러 효능·역할을 짧게 보고, 원문 함량도 확인해요.','Tap an ingredient for a brief role explanation and its original amount.');
  el('shuffle').textContent=tr('↻ 보기 순서 바꾸기','↻ Reorder cards');
  el('previous').textContent='‹'; el('next').textContent='›';
  el('previous').setAttribute('aria-label',tr('이전 성분 페이지','Previous ingredient page'));
  el('next').setAttribute('aria-label',tr('다음 성분 페이지','Next ingredient page'));
  el('pages').setAttribute('aria-label',tr('성분 페이지 이동','Ingredient pages'));
  el('board').setAttribute('aria-label',tr('성분 선택','Choose an ingredient'));
  el('legend').textContent=tr('상상으로 그린 성분 그림이에요. 실제 분자 구조·결합·함량 비율을 나타내지 않아요. 수치 미공개는 0이나 성분이 없다는 뜻이 아니에요.','Conceptual artwork: not actual molecular structures, bonds or amount ratios. An unpublished amount does not mean zero or absent.');
  function motion() {
    const paused=!data.motionEnabled || media.matches || state.userPaused || !data.ingredients.length;
    el('playground').classList.toggle('playing',!paused);
    el('motion').disabled=!data.motionEnabled || media.matches || !data.ingredients.length;
    el('motion').setAttribute('aria-pressed',String(paused));
    el('motion').textContent=paused ? tr('▶ 다시 움직이기','▶ Resume motion') : tr('Ⅱ 잠깐 멈추기','Ⅱ Pause motion');
    el('motion-reason').textContent=!data.motionEnabled ? tr('앱에서 동작을 꺼두었어요.','Motion is turned off in the app.')
      : media.matches ? tr('기기의 동작 줄이기 설정을 따르고 있어요.','Paused to respect your device’s reduced-motion setting.')
      : !data.ingredients.length ? tr('표시할 성분이 없어 움직임을 쉬고 있어요.','Motion is paused because no ingredients are available.')
      : state.userPaused ? tr('잠깐 멈춰 있어요. 원문은 계속 볼 수 있어요.','Motion is paused. You can still explore every source record.')
      : tr('그림만 천천히 움직여요.','Only the decorative artwork moves.');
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
  function detail() {
    const box=el('ingredient-detail');box.replaceChildren();
    if(state.selected===null){box.appendChild(make('h3',tr('확인된 성분이 없어요','No verified ingredients'),'empty'));box.firstChild.id='detail-name';return;}
    const item=data.ingredients[state.selected];
    box.appendChild(make('p',tr('선택한 성분 · 원문 기록','SELECTED INGREDIENT · SOURCE RECORD'),'detail-eyebrow'));
    const heading=make('h3',item.name || tr('이름 미확인','Name unverified'));heading.id='detail-name';box.appendChild(heading);
    box.appendChild(make('span',words[item.kind],'detail-kind'));
    const brief=item.brief;
    if(brief){
      const panel=make('div',undefined,'brief '+brief.scope);
      panel.appendChild(make('h4',brief.title));panel.appendChild(make('p',brief.text));
      panel.appendChild(make('p',brief.scope==='general-ingredient'?tr('일반 성분 설명이에요. 이 제품의 용도·대상군은 레이블에서 확인해요.','General ingredient education. Check the product label for uses and patient groups.'):tr('이 제품에 기재된 역할 범위에서 안내해요.','Based on the role recorded for this product.'),'brief-scope'));
      if(brief.sourceUrl){const a=make('a',tr('설명 근거 ↗','Explanation source ↗'),'source');a.href=brief.sourceUrl;a.target='_blank';a.rel='noopener noreferrer';panel.appendChild(a);}
      box.appendChild(panel);
    }
    box.appendChild(make('p',item.amount || words[item.status],'amount'));
    box.appendChild(make('span',words[item.status],'status '+item.status));
    line(box,tr('함량 기준 물질','Amount basis substance'),item.strengthBasis);
    const recorded=make('details');recorded.appendChild(make('summary',tr('함량·원문 기록 자세히','Amount & original record details')));
    if(item.note)recorded.appendChild(make('p',item.note,'note'));
    const quantity=item.quantity || {};
    ['numerator','denominator'].forEach(side=>{
      const q=quantity[side];
      if(q && (q.value || q.unit))line(recorded,side==='numerator'?tr('원문 분자','Original numerator'):tr('원문 분모','Original denominator'),[q.value,q.unit].filter(Boolean).join(' '));
    });
    box.appendChild(recorded);
    source(box,item.sourceUrl);
    if(!item.sourceUrl)box.appendChild(make('p',tr('이 항목의 원문 링크를 확인하지 못했어요.','An original source link was not verified.'),'missing-source'));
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
      });box.appendChild(more);
    }
  }
  function choose(index, announce=true, reveal=false) {
    state.selected=index;
    Array.from(el('board').children).forEach(button=>button.setAttribute('aria-pressed',String(Number(button.dataset.index)===index)));
    detail();
    if(announce)el('announcement').textContent=data.ingredients[index].name+' · '+tr('선택했어요','selected');
    const panel=el('ingredient-detail');
    if(reveal && typeof panel.scrollIntoView==='function')panel.scrollIntoView({block:'nearest',behavior:(!data.motionEnabled || media.matches || state.userPaused)?'auto':'smooth'});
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
      image.style.setProperty('--duration',(8.5+(position%3)*.9)+'s');image.style.setProperty('--delay',(-position*1.1)+'s');
      button.appendChild(image);button.appendChild(make('span',words[item.kind],'kind'));
      button.appendChild(make('span',item.name || tr('이름 미확인','Name unverified'),'ingredient-name'));
      button.appendChild(make('span',words[item.status],'ingredient-state '+item.status));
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
