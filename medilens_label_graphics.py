"""Compact, interactive navigation through a selected U.S. label's evidence.

The animations are decorative. Cards count source passages, never patients,
event rates or severity. Every original passage stays available on demand.
"""
from __future__ import annotations

import base64
from functools import lru_cache
import inspect
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from medilens_label_topics import build_label_topics
from medilens_label_briefs import summarize_label_card


_ART = Path(__file__).with_name('assets') / 'mobile' / 'precautions'
_TOPIC_ART = {
    'boxed': 'urgent-v1.png', 'do_not_use': 'urgent-v1.png',
    'stop_use': 'urgent-v1.png', 'adverse': 'symptom-v1.png',
    'interactions': 'interaction-v1.png', 'precautions': 'evidence-v1.png',
    'unverified': 'evidence-v1.png',
}


@lru_cache(maxsize=4)
def _image(name):
    """Load only the closed local PNG set, never a label-supplied path."""
    if name not in frozenset(_TOPIC_ART.values()):
        raise ValueError('Unknown precaution artwork')
    return 'data:image/png;base64,' + base64.b64encode((_ART / name).read_bytes()).decode('ascii')


def build_label_graphics_html(product, lang='ko', motion_enabled=True):
    lang = 'ko' if lang == 'ko' else 'en'
    payload = dict(build_label_topics(product, lang), lang=lang,
                   market='US' if product.get('market') == 'US' else 'KR',
                   motionEnabled=motion_enabled is True)
    # The topic model and source passages remain unchanged. Category art does
    # not encode an individual's symptoms, incidence, severity or safety.
    payload['cards'] = [dict(card, asset=_TOPIC_ART.get(card['id'], 'evidence-v1.png'),
                             brief=summarize_label_card(card, lang))
                        for card in payload['cards']]
    payload['artwork'] = {card['asset']: _image(card['asset']) for card in payload['cards']}
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    for char, replacement in (('&', '\\u0026'), ('<', '\\u003c'), ('>', '\\u003e'),
                              ('\u2028', '\\u2028'), ('\u2029', '\\u2029')):
        data = data.replace(char, replacement)
    css = Path(__file__).with_name('medilens_label_briefs.css').read_text()
    return _DOCUMENT.replace('__BRIEF_CSS__', css, 1).replace('__LANG__', lang, 1).replace('__PAYLOAD__', data, 1)


def render_label_graphics(product, lang='ko', motion_enabled=True):
    html = build_label_graphics_html(product, lang, motion_enabled)
    frame = getattr(st, 'iframe', None)
    try:
        modern = callable(frame) and 'alt' in inspect.signature(frame).parameters
    except (TypeError, ValueError):
        modern = False
    if modern:
        frame(html, width='stretch', height='content',
              alt=('미국 약정보 그래픽 요약' if lang == 'ko' else 'U.S. medicine label graphic overview')
              if product.get('market') == 'US' else ('주의사항 그림 안내' if lang == 'ko' else 'Medicine precaution pictures'))
    else:
        components.html(html, height=850, scrolling=True)


_DOCUMENT = r'''<!doctype html>
<html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{font-family:ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;color:#273f3b;font-synthesis:none}*{box-sizing:border-box}body{margin:0;padding:3px}button,select{font:inherit;color:inherit}button{cursor:pointer;touch-action:manipulation}button:disabled{opacity:.5;cursor:default}button:focus-visible,a:focus-visible,select:focus-visible,summary:focus-visible{outline:3px solid #286f63;outline-offset:3px}
.overview{max-width:760px;margin:auto;border:1px solid #d9e7df;border-radius:26px;padding:22px;background:radial-gradient(ellipse at 12% 0%,#e8f6ef 0,transparent 52%),linear-gradient(155deg,#f8fbf6,#fff 78%)}.eyebrow{font-size:10px;letter-spacing:.13em;font-weight:750;color:#668078;margin:0 0 6px}.header{display:flex;gap:14px;align-items:center;justify-content:space-between}.header h2{font-size:25px;letter-spacing:-.04em;line-height:1.4;margin:0}.motion{display:grid;place-items:center;flex:0 0 44px;width:44px;min-height:44px;padding:0;border:1px solid #cddfd5;border-radius:50%;background:#ffffffd9;color:#426f60}.motion svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}.motion-note{font-size:12px;line-height:1.5;margin:8px 0 0;color:#61786d}.grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:18px 0 16px}.card{--ink:#397566;--tint:#ecf6ef;--ring:#c1dfcf;position:relative;isolation:isolate;border:1px solid #d8e5dd;border-radius:20px;background:#ffffffde;min-height:164px;padding:14px 8px 12px;display:flex;align-items:center;flex-direction:column;gap:7px;text-align:center;box-shadow:0 3px 12px #395f4c04;transition:border-color .2s,box-shadow .2s,background-color .2s}.card[data-kind="adverse"]{--ink:#7d6899;--tint:#f1ebfa;--ring:#d7c7e9}.card[data-kind="boxed"]{--ink:#936b2c;--tint:#fff3d9;--ring:#e7d1a3}.card[data-kind="do_not_use"]{--ink:#966c68;--tint:#faeeeb;--ring:#e7cbc5}.card[data-kind="interactions"]{--ink:#4a7995;--tint:#ebf3fa;--ring:#c3d8e7}.card[data-kind="stop_use"]{--ink:#8d7591;--tint:#f4edf5;--ring:#ddcadf}.card[aria-pressed="true"]{border:2px solid var(--ink);background:var(--tint);padding:13px 7px 11px;box-shadow:0 4px 16px #395f4c09}.card:active{transform:scale(.975)}.scene{position:relative;display:grid;place-items:center;width:84px;height:84px;margin:1px 0 2px}.scene::before{content:"";position:absolute;inset:8px;border-radius:50%;background:var(--tint);border:1px solid var(--ring)}.scene::after{content:"";position:absolute;inset:0;border:1px dashed var(--ring);border-radius:50%;opacity:.8}.icon{display:grid;place-items:center;position:relative;z-index:1;width:59px;height:59px;color:var(--ink)}.icon svg{width:49px;height:49px;stroke:currentColor;stroke-width:1.45;stroke-linecap:round;stroke-linejoin:round;fill:none;overflow:visible}.motion-art{animation:graphic-float 7.2s ease-in-out infinite;animation-play-state:paused;transform-origin:center}.orbit-dot{position:absolute;z-index:2;left:50%;top:50%;width:7px;height:7px;margin:-3.5px;border-radius:50%;background:var(--ink);opacity:.4;animation:graphic-orbit 15s linear infinite;animation-play-state:paused}.card:nth-child(2n) .motion-art{animation-delay:-3.6s}.card:nth-child(3n) .orbit-dot{animation-delay:-5s}.playing .motion-art,.playing .orbit-dot{animation-play-state:running}@keyframes graphic-float{0%,100%{transform:translateY(0) rotate(-2deg)}50%{transform:translateY(-8px) rotate(2deg)}}@keyframes graphic-orbit{from{transform:rotate(0deg) translateX(41px)}to{transform:rotate(360deg) translateX(41px)}}.selection-mark{position:absolute;right:9px;top:9px;display:grid;place-items:center;width:20px;height:20px;border-radius:50%;color:#fff;background:var(--ink);opacity:0}.selection-mark svg{width:13px;height:13px;fill:none;stroke:currentColor;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}.card[aria-pressed="true"] .selection-mark{opacity:1}.playing .card[aria-pressed="true"] .selection-mark{animation:selected-pop .28s ease-out}@keyframes selected-pop{from{transform:scale(.5);opacity:.3}to{transform:scale(1);opacity:1}}.card-name{font-size:14px;font-weight:750;line-height:1.35}.count{font-size:11px;line-height:1.4;color:#677a70;background:#ffffffa6;border-radius:20px;padding:3px 8px}
.png-art{position:relative;z-index:1;display:block;width:88px;height:88px;object-fit:contain;filter:drop-shadow(0 5px 5px #405d4920)}.scene.png-scene{width:94px;height:94px}.png-scene::before{inset:9px 3px 0;border:0;background:radial-gradient(ellipse at 50% 75%,var(--tint),transparent 72%)}.png-scene::after{display:none}.png-scene .orbit-dot{display:none}.detail-hero{display:flex;align-items:center;gap:18px;margin:-3px 0 12px;padding:10px 13px;border-radius:17px;background:linear-gradient(135deg,#f3f8f3,#f5f1fa)}.hero-art{display:grid;place-items:center;flex:0 0 138px;width:138px;height:138px}.hero-art .png-art{width:138px;height:138px}.hero-copy{min-width:0}.hero-copy .detail-head{margin:0}.hero-note{font-size:11px;line-height:1.6;color:#62776e;margin:7px 0 0}.detail{border-radius:20px;border:1px solid #dbe6df;background:#fff;padding:18px;overflow-wrap:anywhere}.detail-head{display:flex;align-items:center;gap:9px;margin-bottom:12px}.detail-dot{width:9px;height:9px;flex:0 0 9px;border-radius:50%;background:#8b78a6;box-shadow:0 0 0 5px #f3eef8}.detail h3{font-size:19px;margin:0;line-height:1.4;letter-spacing:-.025em}.body{font-size:14px;line-height:1.7;margin:0 0 12px}.topic-gallery{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:9px;margin:4px 0 12px}.symptom{display:flex;align-items:center;flex-direction:column;justify-content:center;gap:7px;min-height:99px;padding:12px 5px;border-radius:17px;background:linear-gradient(145deg,#f8f4fc,#f2eff8);color:#725c8e;text-align:center}.symptom:nth-child(2n){background:linear-gradient(145deg,#f1f8f4,#eaf3ee);color:#4c7b67}.symptom:nth-child(3n){background:linear-gradient(145deg,#fffaee,#faf2e0);color:#92713c}.symptom .icon{width:43px;height:43px}.symptom .icon svg{width:38px;height:38px;stroke-width:1.45}.symptom-name{font-size:12px;font-weight:700;line-height:1.4;overflow-wrap:anywhere}.topic-note{font-size:11px;color:#738176;line-height:1.6;margin:0}.compact-note{font-size:13px;line-height:1.6;color:#5b7468;margin:2px 0 8px}.source-details{margin-top:13px;border-top:1px solid #e3ebe6}.source-details>summary{display:flex;align-items:center;justify-content:space-between;gap:10px;list-style:none}.source-details>summary::-webkit-details-marker{display:none}.source-details>summary::after{content:"＋";font-size:19px;font-weight:400;color:#567b68}.source-details[open]>summary::after{content:"−"}.scope{font-size:12px;color:#61776a;line-height:1.75;margin:0 0 13px}.source-heading{font-size:13px;line-height:1.6;margin:12px 0 7px}.source-picker{width:100%;min-height:44px;border-radius:10px;border:1px solid #ceddd6;background:#fff;padding:9px;font-size:13px}.source-controls{display:flex;align-items:center;justify-content:space-between;gap:10px;margin:10px 0}.source-controls button{min-height:44px;padding:9px 14px;background:#fff;border:1px solid #d0ded6;border-radius:10px;font-size:13px}.position{font-size:12px;color:#607167;text-align:center}summary{min-height:44px;padding:12px 0;font-size:13px;font-weight:700;cursor:pointer}.original{font-size:15px;line-height:1.8;white-space:pre-wrap;margin:12px 0;overflow-wrap:anywhere}.source{display:inline-flex;align-items:center;min-height:44px;color:#2d7063;font-weight:700;font-size:13px;text-underline-offset:3px}.empty{font-size:13px;line-height:1.7;color:#65776c;margin:0}.playing .detail-head{animation:detail-arrive .24s ease-out}@keyframes detail-arrive{from{opacity:.5;transform:translateY(5px)}to{opacity:1;transform:translateY(0)}}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(hover:hover){.card:hover{border-color:var(--ink);box-shadow:0 5px 18px #395f4c0d}.motion:hover{background:#ecf5ef}.source-details>summary:hover{color:#397566}}@media(max-width:650px){.overview{padding:18px 13px;border-radius:22px}.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;margin-top:16px}.header h2{font-size:22px}.card{min-height:156px;border-radius:18px;padding:12px 7px 11px}.card[aria-pressed="true"]{padding:11px 6px 10px}.card-name{font-size:13px}.scene{width:78px;height:78px}.scene::before{inset:6px}.scene::after{inset:0}.icon{width:57px;height:57px}.icon svg{width:47px;height:47px}.detail{padding:15px}.detail h3{font-size:18px}.topic-gallery{gap:7px}.symptom{min-height:94px;border-radius:14px}.symptom-name{font-size:11px}.body{font-size:13px}.scene.png-scene{width:88px;height:88px}.scene .png-art{width:86px;height:86px}.detail-hero{flex-direction:column;text-align:center;padding:12px 9px;gap:7px}.hero-art,.hero-art .png-art{width:134px;height:134px}.hero-art{flex-basis:134px}.hero-copy .detail-head{justify-content:center}.hero-copy .detail-dot{display:none}.hero-note{margin:6px 0 0}}@media(max-width:340px){.overview{padding:15px 10px}.grid{gap:8px}.scene{width:72px;height:72px}.card{min-height:150px}.symptom{padding:10px 3px}.symptom-name{font-size:10px}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important;scroll-behavior:auto!important}}
__BRIEF_CSS__
</style></head><body>
<main class="overview" id="overview" aria-labelledby="overview-title"><p class="eyebrow">LABEL AT A GLANCE</p>
<div class="header"><h2 id="overview-title"></h2><button type="button" class="motion" id="motion"></button></div><p class="sr-only" id="motion-note" role="status"></p>
<div class="grid" id="cards" role="group"></div><section class="detail" id="detail" aria-labelledby="detail-title"></section>
<p class="sr-only" id="announcement" aria-live="polite" aria-atomic="true"></p></main>
<script type="application/json" id="label-graphic-data">__PAYLOAD__</script>
<script>
(()=>{'use strict';
const data=JSON.parse(document.getElementById('label-graphic-data').textContent),ko=data.lang==='ko',tr=(k,e)=>ko?k:e,el=id=>document.getElementById(id);
const make=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const media=window.matchMedia('(prefers-reduced-motion: reduce)'),state={selected:0,source:0,paused:false};
const labels={boxed:tr('중요 경고','Boxed warning'),adverse:tr('이상반응','Reactions'),do_not_use:tr('사용 금기','Do not use'),interactions:tr('병용 확인','Other medicines'),stop_use:tr('중단·상담','Stop & consult'),precautions:tr('주의사항','Precautions'),unverified:tr('자료 확인','Check source')};
el('overview-title').textContent=tr('부작용·주의 한눈에','Side effects at a glance');
el('cards').setAttribute('aria-label',tr('레이블 주제 선택','Choose a label topic'));
const shapes={boxed:['M12 3 2 21h20L12 3Z','M12 9v5','M12 17h.01'],adverse:['M4 12h3l3-7 4 14 3-7h3','M4 4h16v16H4z'],interactions:['M4 8h16','m16 4 4 4-4 4','M20 16H4','m8 12-4 4 4 4'],do_not_use:['M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0','m6.5 6.5 11 11'],stop_use:['M9 5h6l5 5v5l-5 5H9l-5-5v-5z','M10 9v7','M14 9v7'],precautions:['M12 3 4 6v6c0 5 8 9 8 9s8-4 8-9V6l-8-3Z','M12 8v5','M12 16h.01'],unverified:['M12 9v4','M12 17h.01','M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0'],pause:['M8 6v12','M16 6v12'],play:['m9 5 10 7-10 7V5Z'],check:['m5 12 4 4 10-10'],stomach:['M13 3v6c4-1 7 1 7 5 0 4-3 7-7 7-4 0-7-2-8-5','M9 3v7c-4 1-6 5-4 8','M8 14c1-2 4-3 6-2'],head:['M5 18v-5a7 7 0 1 1 13-3l2 4h-3v5h-5v3','m9 5 2 3-2 2 3 2'],dizzy:['M8 16a6 6 0 1 1 8 0','M8 20h8','M8 4c7-3 13 1 11 5-1 3-6 3-7 0-1-2 3-3 5-1'],fatigue:['M8 3h8v3h3v15H5V6h3V3Z','M8 16h8','M8 12h8'],skin:['M3 7c5-5 13-5 18 0v13H3V7Z','M8 10h.01','M15 8h.01','M17 14h.01','M10 16h.01','m6 14 2-2'],sleep:['M18 15a7 7 0 0 1-9-9 8 8 0 1 0 9 9Z','M15 3h5l-5 5h5'],tremor:['M7 20V9a2 2 0 0 1 4 0V6a2 2 0 0 1 4 0v6l2-2 3 2-3 8H7Z','M3 8v5','M20 4v3'],muscle:['M3 15c4-1 5-5 6-9l4 1 1 6c5-1 8 3 6 6-2 3-12 2-17-1v-3Z','m8 6 2-3 4 1'],breath:['M12 3v9','M9 8C4 9 2 14 4 19c3 2 6-1 6-5V9','M15 8c5 1 7 6 5 11-3 2-6-1-6-5V9']};
const topicIcons={'설사':'stomach','diarrhea':'stomach','메스꺼움':'stomach','nausea':'stomach','구토':'stomach','vomiting':'stomach','두통':'head','headache':'head','어지러움':'dizzy','dizziness':'dizzy','피로':'fatigue','fatigue':'fatigue','발진':'skin','rash':'skin','가려움':'skin','itching':'skin','변비':'stomach','constipation':'stomach','불면':'sleep','insomnia':'sleep','졸림':'sleep','drowsiness':'sleep','떨림':'tremor','tremor':'tremor','근육통':'muscle','muscle pain':'muscle','호흡곤란':'breath','shortness of breath':'breath'};
function svgFor(kind){const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('aria-hidden','true');(shapes[kind]||shapes.unverified).forEach(d=>{const path=document.createElementNS('http://www.w3.org/2000/svg','path');path.setAttribute('d',d);svg.appendChild(path);});return svg;}
function icon(kind,animated=false){const wrap=make('span',undefined,'icon'+(animated?' motion-art':''));wrap.setAttribute('aria-hidden','true');wrap.appendChild(svgFor(kind));return wrap;}
function artwork(card,hero=false){const src=data.artwork&&data.artwork[card.asset];if(!src)return icon(card.id,true);const img=make('img',undefined,'png-art motion-art');img.src=src;img.alt='';img.setAttribute('aria-hidden','true');img.width=img.height=hero?72:88;return img;}
function motion(){const paused=!data.motionEnabled||media.matches||state.paused,button=el('motion');el('overview').classList.toggle('playing',!paused);button.disabled=!data.motionEnabled||media.matches;button.setAttribute('aria-pressed',String(paused));const label=!data.motionEnabled?tr('앱 설정에서 움직임이 꺼져 있어요','Motion is off in app settings'):media.matches?tr('기기의 동작 줄이기 설정을 따릅니다','Respecting your device reduced-motion setting'):paused?tr('움직임 재개','Resume motion'):tr('움직임 멈춤','Pause motion');button.setAttribute('aria-label',label);button.setAttribute('title',label);button.replaceChildren();button.appendChild(svgFor(paused?'play':'pause'));const note=el('motion-note');note.className=paused?'motion-note':'sr-only';note.textContent=!data.motionEnabled?tr('앱에서 움직임을 꺼두었어요.','Motion is off in the app.'):media.matches?tr('기기의 동작 줄이기 설정을 따릅니다.','Respecting your device’s reduced-motion setting.'):state.paused?tr('움직임을 멈췄어요.','Artwork paused.') : '';}
function sourceLink(parent,url){if(!url)return;const a=make('a',tr('공식 레이블 열기 ↗','Open official label ↗'),'source');a.href=url;a.target='_blank';a.rel='noopener noreferrer';parent.appendChild(a);}
function showPointSource(point){
  const card=data.cards[state.selected],index=card.entries.findIndex(entry=>entry.id===point.sourceEntryId);
  if(index<0)return;
  state.source=index;el('source-picker').value=String(index);sourceBody();
  el('source-details').open=true;el('source-disclosure').open=true;
  const target=el('source-disclosure');
  target.setAttribute('tabindex','-1');target.focus({preventScroll:true});
  if(typeof target.scrollIntoView==='function')target.scrollIntoView({block:'start',behavior:!data.motionEnabled||media.matches||state.paused?'auto':'smooth'});
  el('announcement').textContent=tr('선택한 요약의 원문 ','Source for the selected key point ')+(index+1)+' / '+card.entries.length;
}
function summaryPoints(card,box){
  const brief=card.brief;
  if(!brief||!brief.points||!brief.points.length)return false;
  const section=make('section',undefined,'brief-summary');section.setAttribute('aria-label',tr('주요 내용 요약','Key points'));
  section.appendChild(make('h4',tr('핵심만 보기','At a glance'),'brief-title'));
  const list=make('ol',undefined,'keypoints');
  brief.points.forEach((point,index)=>{
    const row=make('li',undefined,'keypoint');
    row.dataset.kind=point.kind;
    const number=make('span',String(index+1),'keypoint-number');number.setAttribute('aria-hidden','true');row.appendChild(number);
    const content=make('div',undefined,'keypoint-copy');
    const entry=card.entries.find(entry=>entry.id===point.sourceEntryId),recorded=entry&&entry.sourceIsOriginal===false;
    content.appendChild(make('h5',recorded&&point.kind==='source-extract'?tr('저장된 안내의 핵심','Recorded-note highlight'):point.title,'keypoint-title'));
    content.appendChild(make('p',point.text,'keypoint-text'));
    const context=typeof point.context==='string'?point.context:Array.isArray(point.context)?point.context.join(' · '):'';
    if(context)content.appendChild(make('p',context,'keypoint-context'));
    if(recorded)content.appendChild(make('p',tr('저장된 안내 기준 · 정확한 원문은 공식 링크에서 확인','Based on a recorded note · check the official original'),'recorded-note'));
    if(card.entries.some(entry=>entry.id===point.sourceEntryId)){
      const proof=make('button',tr('근거 보기','View source'),'point-source');proof.type='button';
      proof.setAttribute('aria-label',tr('요약 ','Key point ')+(index+1)+tr(' 근거 보기',' source'));
      proof.dataset.point=String(index);proof.addEventListener('click',()=>showPointSource(point));content.appendChild(proof);
    }
    row.appendChild(content);list.appendChild(row);
  });section.appendChild(list);
  section.appendChild(make('p',tr('주요 항목만 요약했어요. 대상·예외·기간은 각 근거에서 확인해요.','Selected highlights. Check groups, exceptions and time conditions in each source.'),'brief-scope'));
  if(brief.remainingEntryCount>0)section.appendChild(make('p',tr('요약 외 원문 ','Other source records: ')+brief.remainingEntryCount+tr('개 · 전체 원문에서 확인해요.',' · available below.'),'brief-coverage'));
  box.appendChild(section);return true;
}
function detail(){const card=data.cards[state.selected],box=el('detail');box.replaceChildren();const hero=make('div',undefined,'detail-hero'),art=make('div',undefined,'hero-art');art.setAttribute('aria-hidden','true');art.appendChild(artwork(card,true));hero.appendChild(art);const copy=make('div',undefined,'hero-copy'),head=make('div',undefined,'detail-head'),dot=make('span',undefined,'detail-dot');dot.setAttribute('aria-hidden','true');head.appendChild(dot);const heading=make('h3',labels[card.id]||card.title);heading.id='detail-title';heading.setAttribute('aria-label',card.title);head.appendChild(heading);copy.appendChild(head);copy.appendChild(make('p',card.entries.length?tr('선택한 항목의 주요 내용','Key points for this topic'):tr('원문 항목을 설명하는 그림','Illustration of a label topic'),'hero-note'));hero.appendChild(copy);box.appendChild(hero);
if(!card.entries.length){box.appendChild(make('p',card.body,'empty'));return;}
const hasBrief=summaryPoints(card,box);
if(card.topics.length){const gallery=make('div',undefined,'topic-gallery');gallery.setAttribute('aria-label',tr('원문에 언급된 주제','Topics mentioned in source'));card.topics.forEach(topic=>{const token=make('div',undefined,'symptom');token.appendChild(icon(topicIcons[topic]||'unverified',true));token.appendChild(make('span',topic,'symptom-name'));gallery.appendChild(token);});if(hasBrief){const more=make('details',undefined,'topic-more');more.id='topic-words';more.appendChild(make('summary',tr('원문에 나온 증상 단어','Symptom words in source')));more.appendChild(gallery);box.appendChild(more);}else box.appendChild(gallery);}
else if(!hasBrief&&card.id==='boxed'){box.appendChild(make('p',card.body,'body'));}
else if(!hasBrief){box.appendChild(make('p',tr('적용 조건은 원문에서 확인하세요.','Check conditions in the source.'),'compact-note'));}
box.appendChild(make('p',hasBrief?tr('레이블 요약 · 개인별 위험 예측 아님','Label summary · not personal risk'):tr('원문 주제 · 빈도·개인 위험 예측 아님','Source topics · not frequency or personal risk'),'topic-note'));
const details=make('details',undefined,'source-details');details.id='source-details';const summary=make('summary');summary.appendChild(make('span',tr('원문·상세','Sources & details')));summary.appendChild(make('span',tr('원문 ','Sources ')+card.entries.length,'count'));details.appendChild(summary);if(card.id!=='boxed')details.appendChild(make('p',card.body,'body'));const scope=make('p',data.scopeNote,'scope');scope.id='scope';details.appendChild(scope);
const label=make('label',tr('확인할 원문 고르기','Choose a source passage'),'source-heading');label.setAttribute('for','source-picker');details.appendChild(label);const picker=make('select',undefined,'source-picker');picker.id='source-picker';card.entries.forEach((entry,i)=>{const option=make('option',(i+1)+'. '+(entry.title||card.title));option.value=String(i);picker.appendChild(option);});picker.value=String(state.source);picker.addEventListener('change',()=>{state.source=Number(picker.value);sourceBody();el('announcement').textContent=tr('원문 ','Source ')+(state.source+1)+' / '+card.entries.length;});details.appendChild(picker);const evidence=make('div');evidence.id='evidence';details.appendChild(evidence);box.appendChild(details);sourceBody();}
function sourceBody(){const card=data.cards[state.selected],entry=card.entries[state.source],box=el('evidence');box.replaceChildren();if(data.market==='US'&&ko)box.appendChild(make('p','공식 영어 원문 · 한국어 요약과 구분해 보존합니다.','scope'));if(entry.sourceIsOriginal===false)box.appendChild(make('p',tr('이 자료에는 이전에 저장된 안내만 있어요. 정확한 허가 원문은 공식 링크에서 확인해 주세요.','This record contains a previously saved note. Use the official link for the exact original label.'),'recorded-note'));const controls=make('div',undefined,'source-controls');const previous=make('button',tr('‹ 이전','‹ Previous')),next=make('button',tr('다음 ›','Next ›'));previous.type=next.type='button';previous.id='previous-source';next.id='next-source';previous.disabled=state.source===0;next.disabled=state.source===card.entries.length-1;previous.setAttribute('aria-label',tr('이전 원문','Previous source passage'));next.setAttribute('aria-label',tr('다음 원문','Next source passage'));const move=(delta,focusId)=>{state.source+=delta;el('source-picker').value=String(state.source);sourceBody();const target=el(focusId);(target&&!target.disabled?target:el('source-picker')).focus();el('announcement').textContent=tr('원문 ','Source ')+(state.source+1)+' / '+card.entries.length;};previous.addEventListener('click',()=>move(-1,'previous-source'));next.addEventListener('click',()=>move(1,'next-source'));controls.appendChild(previous);controls.appendChild(make('span',(state.source+1)+' / '+card.entries.length,'position'));controls.appendChild(next);box.appendChild(controls);const more=make('details');more.id='source-disclosure';more.appendChild(make('summary',entry.sourceIsOriginal===false?tr('저장된 안내 펼치기','Expand the recorded note'):tr('이 항목 원문 펼치기','Expand this source passage')));more.appendChild(make('h4',entry.title,'source-heading'));more.appendChild(make('p',entry.sourceIsOriginal===false?entry.text:(entry.sourceText||entry.text),'original'));sourceLink(more,entry.sourceUrl);box.appendChild(more);sourceLink(box,entry.sourceUrl);}
function choose(index,announce=true,reveal=false){state.selected=index;state.source=0;Array.from(el('cards').children).forEach((card,i)=>card.setAttribute('aria-pressed',String(i===index)));detail();if(announce)el('announcement').textContent=data.cards[index].title+tr(' 선택',' selected');if(reveal&&typeof el('detail').scrollIntoView==='function')el('detail').scrollIntoView({block:'start',behavior:!data.motionEnabled||media.matches||state.paused?'auto':'smooth'});}
data.cards.forEach((card,i)=>{const button=make('button',undefined,'card');button.type='button';button.dataset.kind=card.id;button.setAttribute('aria-label',card.title+' · '+tr('원문 ','source passages ')+card.entries.length);button.setAttribute('title',card.title);button.setAttribute('aria-pressed',String(i===0));button.setAttribute('aria-controls','detail');const scene=make('span',undefined,'scene'+(data.artwork&&data.artwork[card.asset]?' png-scene':''));scene.setAttribute('aria-hidden','true');scene.appendChild(artwork(card));scene.appendChild(make('span',undefined,'orbit-dot'));button.appendChild(scene);const mark=make('span',undefined,'selection-mark');mark.setAttribute('aria-hidden','true');mark.appendChild(svgFor('check'));button.appendChild(mark);button.appendChild(make('span',labels[card.id]||card.title,'card-name'));button.appendChild(make('span',tr('원문 ','Sources ')+card.entries.length,'count'));button.addEventListener('click',()=>choose(i,true,true));button.addEventListener('keydown',event=>{const columns=window.matchMedia('(max-width:650px)').matches?2:3,shifts={ArrowRight:1,ArrowLeft:-1,ArrowDown:columns,ArrowUp:-columns};if(!(event.key in shifts)&&event.key!=='Home'&&event.key!=='End')return;event.preventDefault();const n=event.key==='Home'?0:event.key==='End'?data.cards.length-1:Math.max(0,Math.min(data.cards.length-1,i+shifts[event.key]));el('cards').children[n].focus();choose(n);});el('cards').appendChild(button);});
el('motion').addEventListener('click',()=>{state.paused=!state.paused;motion();});if(media.addEventListener)media.addEventListener('change',motion);else if(media.addListener)media.addListener(motion);detail();motion();
})();
</script></body></html>'''
