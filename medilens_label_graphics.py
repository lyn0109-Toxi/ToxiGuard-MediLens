"""Compact, interactive navigation through a selected U.S. label's evidence.

The animations are decorative. Cards count source passages, never patients,
event rates or severity. Every original passage stays available on demand.
"""
from __future__ import annotations

import inspect
import json

import streamlit as st
import streamlit.components.v1 as components

from medilens_label_topics import build_label_topics


def build_label_graphics_html(product, lang='ko', motion_enabled=True):
    lang = 'ko' if lang == 'ko' else 'en'
    payload = dict(build_label_topics(product, lang), lang=lang,
                   motionEnabled=motion_enabled is True)
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    for char, replacement in (('&', '\\u0026'), ('<', '\\u003c'), ('>', '\\u003e'),
                              ('\u2028', '\\u2028'), ('\u2029', '\\u2029')):
        data = data.replace(char, replacement)
    return _DOCUMENT.replace('__LANG__', lang, 1).replace('__PAYLOAD__', data, 1)


def render_label_graphics(product, lang='ko', motion_enabled=True):
    html = build_label_graphics_html(product, lang, motion_enabled)
    frame = getattr(st, 'iframe', None)
    try:
        modern = callable(frame) and 'alt' in inspect.signature(frame).parameters
    except (TypeError, ValueError):
        modern = False
    if modern:
        frame(html, width='stretch', height='content',
              alt='미국 약정보 그래픽 요약' if lang == 'ko' else 'U.S. medicine label graphic overview')
    else:
        components.html(html, height=850, scrolling=True)


_DOCUMENT = r'''<!doctype html>
<html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{font-family:ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#253d3b;font-synthesis:none}*{box-sizing:border-box}body{margin:0;padding:3px}button,select{font:inherit;color:inherit}button{cursor:pointer;touch-action:manipulation}button:disabled{opacity:.5;cursor:default}button:focus-visible,a:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #286f63;outline-offset:3px}
.overview{max-width:760px;margin:auto;border:1px solid #d9e4e1;border-radius:22px;padding:22px;background:linear-gradient(150deg,#f4f9f7,#fff 75%)}.eyebrow{font-size:11px;letter-spacing:.12em;font-weight:750;color:#55766d;margin:0 0 7px}.header{display:flex;gap:12px;align-items:flex-start;justify-content:space-between}.header h2{font-size:25px;letter-spacing:-.035em;line-height:1.4;margin:0}.intro{font-size:14px;color:#536a63;line-height:1.65;margin:8px 0 12px}.motion{border:1px solid #d1dfd9;background:#fff;border-radius:10px;padding:9px 12px;min-height:44px;font-size:12px;white-space:nowrap}.motion-note{font-size:12px;line-height:1.5;margin:0;color:#60736c}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:18px 0}.card{border:1px solid #d5e2dc;border-radius:16px;background:#fff;min-height:140px;padding:16px 10px;display:flex;align-items:center;flex-direction:column;gap:9px;text-align:center}.card[aria-pressed="true"]{border:2px solid #397568;background:#edf6f1;padding:15px 9px}.card[data-kind="boxed"]{background:#fff7ed;border-color:#d8b987}.card[data-kind="boxed"][aria-pressed="true"]{border-color:#9d6c27}.icon{display:grid;place-items:center;width:48px;height:48px;border-radius:16px;background:#eaf2ed;color:#387261;position:relative}.icon svg{width:29px;height:29px;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round;fill:none}.card[data-kind="adverse"] .icon{color:#77628e;background:#f0ecf6}.card[data-kind="boxed"] .icon{color:#9c6a24;background:#f9ecd7}.card-name{font-size:14px;font-weight:750;line-height:1.45}.count{font-size:12px;color:#62736e}.playing .icon{animation:breathe 5.6s ease-in-out infinite}.card:nth-child(2n) .icon{animation-delay:-2.8s}@keyframes breathe{0%,100%{transform:translateY(0)}50%{transform:translateY(-3px)}}
.detail{border-radius:17px;border:1px solid #dae4df;background:#fff;padding:18px;overflow-wrap:anywhere}.detail h3{font-size:20px;margin:0 0 8px;line-height:1.4}.body{font-size:15px;line-height:1.7;margin:0 0 12px}.chips{display:flex;gap:7px;flex-wrap:wrap}.chip{font-size:13px;line-height:1.5;padding:6px 10px;border-radius:20px;background:#f0edf7;color:#66517f}.topic-note{font-size:12px;color:#64716d;line-height:1.7;margin:10px 0}.scope{font-size:12px;color:#5b6f66;line-height:1.75;margin:14px 2px 0}.source-heading{font-size:14px;line-height:1.6;margin:13px 0 8px}.source-picker{width:100%;min-height:44px;border-radius:10px;border:1px solid #ceddd6;background:#fff;padding:9px;font-size:13px}.source-controls{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:10px 0}.source-controls button{min-height:44px;padding:9px 14px;background:#fff;border:1px solid #d0ded6;border-radius:10px;font-size:13px}.position{font-size:12px;color:#607167;text-align:center}details{margin-top:10px;border-top:1px solid #e0e9e3}summary{min-height:44px;padding:12px 0;font-size:14px;font-weight:700;cursor:pointer}.original{font-size:15px;line-height:1.8;white-space:pre-wrap;margin:12px 0;overflow-wrap:anywhere}.source{display:inline-flex;align-items:center;min-height:44px;color:#2d7063;font-weight:700;font-size:14px;text-underline-offset:3px}.empty{font-size:14px;line-height:1.7;color:#65776c}.playing .detail{animation:appear .22s ease-out}@keyframes appear{from{opacity:.6;transform:translateY(3px)}to{opacity:1;transform:translateY(0)}}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:650px){.overview{padding:18px 14px;border-radius:18px}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}.header{flex-wrap:wrap}.header h2{font-size:23px}.card{min-height:128px;padding:13px 8px}.card[aria-pressed="true"]{padding:12px 7px}.detail{padding:16px}.motion{font-size:12px}.card-name{font-size:13px}.icon{width:44px;height:44px}.body{font-size:14px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
</style></head><body>
<main class="overview" id="overview" aria-labelledby="overview-title"><p class="eyebrow">LABEL AT A GLANCE</p>
<div class="header"><h2 id="overview-title"></h2><button type="button" class="motion" id="motion"></button></div><p class="intro" id="intro"></p><p class="motion-note" id="motion-note" role="status"></p>
<div class="grid" id="cards" role="group"></div><section class="detail" id="detail" aria-labelledby="detail-title"></section>
<p class="scope" id="scope"></p><p class="sr-only" id="announcement" aria-live="polite" aria-atomic="true"></p></main>
<script type="application/json" id="label-graphic-data">__PAYLOAD__</script>
<script>
(()=>{'use strict';
const data=JSON.parse(document.getElementById('label-graphic-data').textContent),ko=data.lang==='ko',tr=(k,e)=>ko?k:e,el=id=>document.getElementById(id);
const make=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const media=window.matchMedia('(prefers-reduced-motion: reduce)'),state={selected:0,source:0,paused:false};
el('overview-title').textContent=tr('부작용·주의 한눈에','Side effects & precautions');
el('intro').textContent=tr('카드를 눌러 핵심 주제를 보고, 필요한 원문만 펼쳐 보세요.','Choose a card for key topics, then expand the source you need.');
el('cards').setAttribute('aria-label',tr('레이블 주제 선택','Choose a label topic'));
el('scope').textContent=data.scopeNote;
function motion(){const paused=!data.motionEnabled||media.matches||state.paused;el('overview').classList.toggle('playing',!paused);el('motion').disabled=!data.motionEnabled||media.matches;el('motion').setAttribute('aria-pressed',String(paused));el('motion').textContent=paused?tr('▶ 움직임 재개','▶ Resume motion'):tr('Ⅱ 움직임 멈춤','Ⅱ Pause motion');el('motion-note').textContent=!data.motionEnabled?tr('앱에서 움직임을 꺼두었어요.','Motion is off in the app.'):media.matches?tr('기기의 동작 줄이기 설정을 따릅니다.','Respecting your device’s reduced-motion setting.'):state.paused?tr('그림을 멈췄어요. 모든 정보는 계속 볼 수 있어요.','Artwork paused. All information remains available.'):tr('아이콘만 천천히 움직여요. 숫자는 원문 항목 수예요.','Only icons move. Counts refer to source passages.');}
const shapes={boxed:['M12 3 2 21h20L12 3Z','M12 9v5','M12 17h.01'],adverse:['M4 12h3l3-7 4 14 3-7h3','M4 4h16v16H4z'],interactions:['M4 8h16','m16 4 4 4-4 4','M20 16H4','m8 12-4 4 4 4'],do_not_use:['M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0','m6.5 6.5 11 11'],stop_use:['M9 5h6l5 5v5l-5 5H9l-5-5v-5z','M10 9v7','M14 9v7'],precautions:['M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6l-8-3Z','M12 8v5','M12 16h.01'],unverified:['M12 9v4','M12 17h.01','M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0']};
function icon(kind){const wrap=make('span',undefined,'icon');wrap.setAttribute('aria-hidden','true');const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');(shapes[kind]||shapes.unverified).forEach(d=>{const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',d);svg.appendChild(path);});wrap.appendChild(svg);return wrap;}
function sourceLink(parent,url){if(!url)return;const a=make('a',tr('공식 레이블 열기 ↗','Open official label ↗'),'source');a.href=url;a.target='_blank';a.rel='noopener noreferrer';parent.appendChild(a);}
function detail(){const card=data.cards[state.selected],box=el('detail');box.replaceChildren();const heading=make('h3',card.title);heading.id='detail-title';box.appendChild(heading);box.appendChild(make('p',card.body,'body'));
if(card.topics.length){const chips=make('div',undefined,'chips');card.topics.forEach(topic=>chips.appendChild(make('span',topic,'chip')));box.appendChild(chips);box.appendChild(make('p',tr('원문에서 언급한 주제입니다. 발생 가능성·빈도·위험 순위를 뜻하지 않아요.','Topics mentioned in the source; not your likelihood, frequency or risk ranking.'),'topic-note'));}
if(!card.entries.length){box.appendChild(make('p',tr('자료가 없다는 것이 부작용이 없다는 뜻은 아니에요.','Missing evidence does not mean there are no adverse effects.'),'empty'));return;}
const label=make('label',tr('확인할 원문 고르기','Choose a source passage'),'source-heading');label.setAttribute('for','source-picker');box.appendChild(label);const picker=make('select',undefined,'source-picker');picker.id='source-picker';card.entries.forEach((entry,i)=>{const option=make('option',(i+1)+'. '+(entry.title||card.title));option.value=String(i);picker.appendChild(option);});picker.value=String(state.source);picker.addEventListener('change',()=>{state.source=Number(picker.value);sourceBody();el('announcement').textContent=tr('원문 ','Source ')+(state.source+1)+' / '+card.entries.length;});box.appendChild(picker);const evidence=make('div');evidence.id='evidence';box.appendChild(evidence);sourceBody();}
function sourceBody(){const card=data.cards[state.selected],entry=card.entries[state.source],box=el('evidence');box.replaceChildren();const controls=make('div',undefined,'source-controls');const previous=make('button',tr('‹ 이전','‹ Previous')),next=make('button',tr('다음 ›','Next ›'));previous.type=next.type='button';previous.id='previous-source';next.id='next-source';previous.disabled=state.source===0;next.disabled=state.source===card.entries.length-1;previous.setAttribute('aria-label',tr('이전 원문','Previous source passage'));next.setAttribute('aria-label',tr('다음 원문','Next source passage'));const move=(delta,focusId)=>{state.source+=delta;el('source-picker').value=String(state.source);sourceBody();const target=el(focusId);(target&&!target.disabled?target:el('source-picker')).focus();el('announcement').textContent=tr('원문 ','Source ')+(state.source+1)+' / '+card.entries.length;};previous.addEventListener('click',()=>move(-1,'previous-source'));next.addEventListener('click',()=>move(1,'next-source'));controls.appendChild(previous);controls.appendChild(make('span',(state.source+1)+' / '+card.entries.length,'position'));controls.appendChild(next);box.appendChild(controls);const more=make('details');more.id='source-disclosure';more.appendChild(make('summary',tr('이 항목 원문 펼치기','Expand this source passage')));more.appendChild(make('h4',entry.title,'source-heading'));more.appendChild(make('p',entry.text,'original'));sourceLink(more,entry.sourceUrl);box.appendChild(more);sourceLink(box,entry.sourceUrl);}
function choose(index,announce=true){state.selected=index;state.source=0;Array.from(el('cards').children).forEach((card,i)=>card.setAttribute('aria-pressed',String(i===index)));detail();if(announce)el('announcement').textContent=data.cards[index].title+tr(' 선택',' selected');}
data.cards.forEach((card,i)=>{const button=make('button',undefined,'card');button.type='button';button.dataset.kind=card.id;button.setAttribute('aria-pressed',String(i===0));button.setAttribute('aria-controls','detail');button.appendChild(icon(card.id));button.appendChild(make('span',card.title,'card-name'));button.appendChild(make('span',tr('원문 ','Source passages: ')+card.entries.length+tr('개',''),'count'));button.addEventListener('click',()=>choose(i));button.addEventListener('keydown',event=>{const columns=window.matchMedia('(max-width:650px)').matches?2:3,shifts={ArrowRight:1,ArrowLeft:-1,ArrowDown:columns,ArrowUp:-columns};if(!(event.key in shifts)&&event.key!=='Home'&&event.key!=='End')return;event.preventDefault();const n=event.key==='Home'?0:event.key==='End'?data.cards.length-1:Math.max(0,Math.min(data.cards.length-1,i+shifts[event.key]));el('cards').children[n].focus();choose(n);});el('cards').appendChild(button);});
el('motion').addEventListener('click',()=>{state.paused=!state.paused;motion();});if(media.addEventListener)media.addEventListener('change',motion);else if(media.addListener)media.addListener(motion);detail();motion();
})();
</script></body></html>'''
