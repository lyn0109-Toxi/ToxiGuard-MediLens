export default function(component) {
 const {data:d,parentElement:root}=component, host=root.querySelector('#ingredient-map');
 const ko=d.lang==='ko', t=(k,e)=>ko?k:e, abort=new AbortController();
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x};
 host.replaceChildren();host.lang=ko?'ko':'en';
 const undisclosed=d.missingAmountLabel||t('함량 미공개','Amount not disclosed');
 const categoryLabels={
   active:t('주성분','Active ingredient'),
   excipient:t('부형제','Excipient'),
   narrative:t('라벨 원문 항목','Label narrative'),
 };
 function categoryIcon(category){
   const img=el('img','category-icon');
   img.src=d.categoryIcons[category];
   img.alt='';img.width=96;img.height=96;
   return img;
 }
 const actives=d.nodes.filter(n=>n.active);
 const inactive=d.nodes.filter(n=>!n.active);
 const excipients=inactive.filter(n=>n.category==='excipient');
 const head=el('header');head.append(el('h2','',t('제품 중심 성분 지도','Explore the ingredient map')),el('p','',t('성분 카드를 열어 함량, 분자 구조, 출처를 살펴보세요.','Open an ingredient card to explore its amount, structure and source.')));host.append(head);
 const toolbar=el('div','toolbar'), label=el('label','',t('표시 항목','Show')),filter=el('select');
 filter.setAttribute('aria-label',t('지도 성분 필터','Map ingredient filter'));
 const inactiveLabel=inactive.some(n=>n.category==='narrative')?t('부형제 · 원문 항목','Excipients & narrative entries'):t('부형제','Excipients');
 [['overview',t('한눈에 보기','Overview')],['active',t('주성분','Active ingredients')+' ('+actives.length+')'],['inactive',inactiveLabel+' ('+inactive.length+')'],['all',t('모든 항목','All entries')+' ('+d.nodes.length+')']].forEach(([v,s])=>{const o=el('option','',s);o.value=v;filter.append(o)});
 label.append(filter);
 const legend=el('ul','legend');
 legend.setAttribute('aria-label',t('성분 유형','Ingredient categories'));
 for(const [category,name] of Object.entries(categoryLabels)){
   if(d.nodes.some(node=>node.category===category)){
     const item=el('li','category-marker');
     item.dataset.category=category;
     item.append(categoryIcon(category),el('span','',name));
     legend.append(item);
   }
 }
 const undisclosedItem=el('li','legend-unknown');
 const dash=el('span','', '—');dash.setAttribute('aria-hidden','true');
 undisclosedItem.append(dash,el('span','',undisclosed));
 legend.append(undisclosedItem);
 toolbar.append(label,legend);host.append(toolbar);
 const scale=el('p','comparison-scale');
 if(d.comparison){
   const {denominator,maximum}=d.comparison;
   scale.textContent=t(
     `주성분 비교 · ${denominator} · 0–${maximum} mg`,
     `Active ingredient comparison · ${denominator} · 0–${maximum} mg`
   );
 }
 host.append(scale);
 let replay=null,revealLayer=null,revealAnimations=[],revealGeneration=0,nodeIcons=[];
 function clearReveal(){revealGeneration++;revealAnimations.forEach(a=>a.cancel());revealAnimations=[];revealLayer?.remove();revealLayer=null;}
 const media=window.matchMedia('(prefers-reduced-motion: reduce)');let userReduced=false;try{userReduced=window.sessionStorage.getItem('medilens.reduceMotion')==='true'}catch{}const motion=el('button','motion-toggle');motion.type='button';const reduced=()=>media.matches||userReduced;function updateMotion(){if(reduced())clearReveal();host.classList.toggle('reduce-motion',reduced());motion.textContent=reduced()?t('모션 줄임','Motion reduced'):t('모션 줄이기','Reduce motion');motion.setAttribute('aria-pressed',String(reduced()));motion.disabled=media.matches;if(replay)replay.disabled=reduced()||!nodeIcons.length;}motion.addEventListener('click',()=>{userReduced=!userReduced;try{window.sessionStorage.setItem('medilens.reduceMotion',String(userReduced))}catch{}updateMotion()},{signal:abort.signal});media.addEventListener('change',updateMotion,{signal:abort.signal});toolbar.insertBefore(motion,toolbar.lastChild);updateMotion();
 const artwork=d.artwork||d.fallbackArtwork;
 const map=el('div',artwork?'map map--illustrated':'map'),left=el('div','rail rail--left'),center=el('div','center'),right=el('div','rail rail--right');map.append(left,center,right);host.append(map);
 const showAll=el('button','motion-toggle more-ingredients');showAll.type='button';host.append(showAll);
 const stage=artwork?el('div','art-stage'):el('div','art-stage art-stage--symbol');
 center.append(stage);
 if(artwork){
   const illustration=el('img','dosage-illustration');
   illustration.src=artwork;illustration.alt='';illustration.width=400;illustration.height=400;
   stage.append(illustration);
 }else{
   stage.append(categoryIcon('active'));
 }
 center.append(
   el('strong','product-name',d.name || t('제품명 미공개','Product name not disclosed')),
   el('small','dosage-form',d.form || t('제형 확인 필요','Dosage form not verified')),
   el('small','record-id',d.identifierLabel+' '+d.identifier)
 );
 if(d.artwork)center.append(el('small','art-caption',t('일반 제형 예시 이미지','Generic dosage-form illustration')));
 else if(artwork)center.append(el('small','art-caption',t('일반 의약품 용기 예시','Generic medicine container')));
 // Decorative copies move; real labels, amounts and hit targets remain fixed.
 replay=el('button','motion-toggle reveal-trigger',t('성분 펼치기','Reveal ingredients'));replay.type='button';toolbar.insertBefore(replay,motion);updateMotion();
 function runReveal(){
   clearReveal();
   if(reduced()||!nodeIcons.length||typeof stage.animate!=='function')return;
   const bounds=map.getBoundingClientRect(),start=stage.getBoundingClientRect(),generation=revealGeneration;
   const originX=start.left+start.width/2-bounds.left,originY=start.top+start.height/2-bounds.top;
   revealLayer=el('div','reveal-layer');
   revealLayer.setAttribute('aria-hidden','true');
   map.append(revealLayer);
   const place=(className,x,y)=>{
     const effect=el('span',className);
     effect.style.left=x+'px';
     effect.style.top=y+'px';
     revealLayer.append(effect);
     return effect;
   };
   const animate=(target,frames,duration,delay=0,easing='ease-out')=>{
     revealAnimations.push(target.animate(frames,{duration,delay,easing,fill:'both',iterations:1}));
   };
   for(let wave=0;wave<2;wave++){
     animate(place('reveal-flare',originX,originY),[
       {transform:'translate(-50%, -50%) scale(.32)',opacity:0},
       {offset:.23,opacity:.85},
       {transform:'translate(-50%, -50%) scale(2)',opacity:0},
     ],620,wave*80);
   }
   const reach=Math.min(105,Math.max(56,start.width*.57));
   for(let j=0;j<12;j++){
     const angle=j*Math.PI/6;
     const x=Math.cos(angle)*reach*(.7+j%3*.19),y=Math.sin(angle)*reach*(.7+j%3*.19);
     const spark=place('reveal-spark',originX,originY);
     spark.dataset.tone=j%3===0?'violet':'mint';
     animate(spark,[
       {transform:'translate(0,0) scale(.5)',opacity:0},
       {offset:.25,opacity:1},
       {transform:`translate(${x}px,${y}px) scale(.18)`,opacity:0},
     ],610,30+j%4*22);
   }
   // Cap decorative copies for crowded labels. Every reading target remains in place.
   nodeIcons.slice(0,16).forEach((target,j)=>{
     const end=target.getBoundingClientRect(),copy=target.cloneNode(true);
     copy.classList.add('reveal-graphic');
     copy.style.width=end.width+'px';copy.style.height=end.height+'px';
     revealLayer.append(copy);
     const x=originX-end.width/2,y=originY-end.height/2;
     const dx=end.left-bounds.left,dy=end.top-bounds.top;
     const bend=Math.min(54,Math.hypot(dx-x,dy-y)*.23);
     const midX=(x+dx)/2+(j%2?bend:-bend),midY=(y+dy)/2-bend;
     const delay=65+Math.min(j,5)*26;
     animate(copy,[
       {transform:`translate(${x}px,${y}px) scale(.28)`,opacity:0},
       {offset:.2,opacity:1},
       {offset:.58,transform:`translate(${midX}px,${midY}px) scale(.9)`,opacity:1},
       {transform:`translate(${dx}px,${dy}px) scale(1)`,opacity:0},
     ],760,delay,'cubic-bezier(.2,.7,.2,1)');
     const trail=place('reveal-trail',originX,originY);
     trail.dataset.category=target.dataset.category;
     animate(trail,[
       {transform:'translate(0,0) scale(.5)',opacity:0},
       {offset:.48,transform:`translate(${midX-x}px,${midY-y}px) scale(1)`,opacity:.9},
       {transform:`translate(${dx-x}px,${dy-y}px) scale(.2)`,opacity:0},
     ],715,delay+46);
   });
   Promise.allSettled(revealAnimations.map(a=>a.finished)).then(()=>{if(generation===revealGeneration)clearReveal()});
 }
 replay.addEventListener('click',runReveal,{signal:abort.signal});window.addEventListener('resize',clearReveal,{signal:abort.signal});
 let observer=null;const revealKey=d.source+'|'+d.identifier;let revealed=false;try{revealed=window.sessionStorage.getItem('medilens.lastReveal')===revealKey}catch{}
 if(!revealed&&typeof IntersectionObserver!=='undefined'){
   observer=new IntersectionObserver(entries=>{
     if(entries.some(e=>e.isIntersecting&&e.intersectionRatio>=.35)){
       observer.disconnect();
       try{window.sessionStorage.setItem('medilens.lastReveal',revealKey)}catch{}
       runReveal();
     }
   },{threshold:.35});
   observer.observe(stage);
 }
 const dialog=el('dialog');dialog.id='ingredient-details';
 const detailHeader=el('header','detail-header');
 const detailHeading=el('div','detail-heading');
 const detailTitle=el('h3','detail-title');detailTitle.id='ingredient-title';
 const detailCategory=el('span','category-marker');
 detailHeading.append(detailTitle,detailCategory);
 const close=el('button','close','×');close.type='button';close.setAttribute('aria-label',t('닫기','Close'));
 detailHeader.append(detailHeading,close);
 const detailBody=el('div','detail-body');
 dialog.setAttribute('aria-labelledby',detailTitle.id);
 dialog.append(detailHeader,detailBody);
 host.append(dialog);
 let origin=null,closeTimer=null,closing=false;
 const resetClose=()=>{if(closeTimer!==null)window.clearTimeout(closeTimer);closeTimer=null;closing=false;dialog.classList.remove('is-closing')};
 const finishClose=()=>{resetClose();dialog.close();if(origin&&origin.isConnected){origin.setAttribute('aria-expanded','false');origin.focus()}};
 const closeDialog=()=>{if(!dialog.open||closing)return;if(reduced()){finishClose();return}closing=true;dialog.classList.add('is-closing');closeTimer=window.setTimeout(finishClose,150)};
 close.addEventListener('click',closeDialog,{signal:abort.signal});dialog.addEventListener('cancel',e=>{e.preventDefault();closeDialog()},{signal:abort.signal});
 const sourceHosts=new Set(['dailymed.nlm.nih.gov','nedrug.mfds.go.kr','www.pmda.go.jp','www.hpra.ie','assets.hpra.ie','pubchem.ncbi.nlm.nih.gov']);
 const addLink=(target,text,url)=>{try{const u=new URL(url);if(u.protocol!=='https:'||!sourceHosts.has(u.hostname))return;const a=el('a','',text);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';target.append(a)}catch{}};
 function declaredValues(rows, full=false){
   const values=el('span','declared-values');
   for(const row of rows){
     const entry=el('span','declared-entry');
     const basis=full?row.basis:row.display_basis||row.basis;
     entry.append(el('strong','declared-amount',`${row.amount} ${row.unit}`),el('span','declared-basis',basis));
     if(row.equivalent){
       const equivalent=full?row.equivalent:row.equivalent
         .replace('(으)로서',' 기준').replace(/(\d)\s*밀리그램/g,'$1 mg');
       entry.append(el('span','declared-equivalent',equivalent));
     }
     if(full&&row.note)entry.append(el('span','declared-note',row.note));
     values.append(entry);
   }
   if(!full&&rows.some(row=>row.note)){
     values.append(el('span','declared-note-link',t('원문 비고 보기','See label note')));
   }
   return values;
 }
 function open(n,button){resetClose();
   if(dialog.open)finishClose();
   origin=button;
   button.setAttribute('aria-expanded','true');
   detailTitle.textContent=n.name;
   detailCategory.replaceChildren(categoryIcon(n.category),el('span','',categoryLabels[n.category]));
   detailCategory.dataset.category=n.category;
   const facts=el('dl','detail-facts');
   const field=(name,value)=>{
     if(!value)return;
     const item=el('div'), description=el('dd');
     description.append(value);
     item.append(el('dt','',name),description);facts.append(item);
   };
   field(t('라벨 원문 함량','Original label strength'),n.declaredStrengths.length
     ?declaredValues(n.declaredStrengths,true):n.original||undisclosed);
   if(n.basis&&n.basis===n.moiety){
     field(t('함량 기준 · 활성 부분','Strength basis & active moiety'),n.basis);
   }else{
     field(t('함량 기준 물질','Basis of strength'),n.basis);
     field(t('활성 부분','Active moiety'),n.moiety);
   }
   field('UNII',n.unii);
   detailBody.replaceChildren(facts);
   if(n.conditional)detailBody.append(el('p','detail-note',n.status));
   if(n.narrative.length||n.category==='narrative'){
     const wording=el('div','detail-wording');
     wording.append(el('h4','',t('라벨 원문 구절','Label wording')));
     n.narrative.forEach(phrase=>wording.append(el('p','',phrase)));
     wording.append(el('p','detail-note',t(
       '라벨 전체의 구절입니다. 제품별 적용 여부와 구조화된 항목과의 중복은 원문에서 확인하세요.',
       'See the original label for product applicability and overlap with structured entries.'
     )));
     detailBody.append(wording);
   }
   if(n.image){
     const structure=el('figure','detail-structure'), img=el('img'), description=el('figcaption');
     img.src=n.image;img.alt=t('검증된 2D 분자 구조 · ','Verified 2D structure · ')+n.entity;
     description.append(el('span','detail-structure-title',t('검증된 2D 분자 구조','Verified 2D structure')));
     if(n.formula)description.append(el('strong','detail-formula',n.formula));
     if(n.entity!==n.name)description.append(el('p','',n.entity));
     addLink(description,'PubChem CID '+n.cid,n.structure_url);
     structure.append(img,description);detailBody.append(structure);
   }else{
     detailBody.append(el('p','detail-note',t('분자 구조 미확인','Structure unverified')));
   }
   const source=el('div','detail-source');
   addLink(source,d.sourceLabel,d.source);
   source.append(el('p','detail-note',d.identifierLabel+' '+d.identifier+' · '+d.sourceDetails));
   detailBody.append(source);
   dialog.showModal();detailBody.scrollTop=0;close.focus({preventScroll:true});
 }
 const preview=[...actives,...excipients.slice(0,2)];
 const entries={overview:preview,active:actives,inactive,all:d.nodes};
 function render(){
   clearReveal();
   if(dialog.open)finishClose();
   left.replaceChildren();right.replaceChildren();
   nodeIcons=[];
   const nodes=entries[filter.value];
   scale.hidden=!d.comparison || filter.value==='inactive';
   undisclosedItem.hidden=!nodes.some(n=>!n.amount&&!n.declaredStrengths.length);
   const remaining=d.nodes.length-preview.length;
   showAll.hidden=filter.value!=='overview'||remaining===0;
   showAll.textContent=t(`나머지 항목 ${remaining}개 보기`,`Show ${remaining} more ${remaining===1?'entry':'entries'}`);
   host.classList.toggle('dense',nodes.length>8);
   if(!nodes.length)left.append(el('p','empty',t('이 자료에서 확인한 항목이 없습니다.','No entries were confirmed in this source.')));
   nodes.forEach((n,j)=>{
     const wrap=el('div','nodewrap'),button=el('button','node');
     wrap.dataset.category=n.category;
     button.type='button';
     button.setAttribute('aria-haspopup','dialog');button.setAttribute('aria-controls',dialog.id);button.setAttribute('aria-expanded','false');
     const icon=el('span','node-icon');
     icon.dataset.category=n.category;
     icon.setAttribute('aria-hidden','true');
     if(n.image){
       const img=el('img','structure-thumbnail');
       icon.classList.add('node-icon--structure');
       img.src=n.image;img.alt='';icon.append(img);
     }else{
       icon.append(categoryIcon(n.category));
     }
     const body=el('span','node-body');
     body.append(el('span','name',n.name),el('span','sr-only',categoryLabels[n.category]));
     if(n.declaredStrengths.length){
       button.classList.add('node--declared');
       body.append(declaredValues(n.declaredStrengths));
     }else{
       const amount=el('span',n.amount?'amount':'amount amount--undisclosed',n.bar?n.bar.value:n.amount||'—');
       if(n.bar||!n.amount){
         amount.setAttribute('aria-hidden','true');
         body.append(el('span','sr-only',n.amount||undisclosed));
       }
       body.append(amount);
     }
     if(n.formula)body.append(el('span','structure-formula',n.formula));
     if(n.bar){
       const track=el('span','comparison-track'), fill=el('span','comparison-fill');
       fill.style.width=`${n.bar.fraction*100}%`;
       track.setAttribute('aria-hidden','true');
       track.append(fill);body.append(track);
     }
     if(n.conditional)body.append(el('span','type',t('조건부','Conditional')));
     if(n.basis&&n.active&&n.basis!==n.name)body.append(el('span','type',t('함량 기준: ','Strength basis: ')+n.basis));
     button.append(icon,body);
     nodeIcons.push(icon);
     button.addEventListener('click',()=>open(n,button),{signal:abort.signal});wrap.append(button);
     (j%2?right:left).append(wrap);
   });
   updateMotion();
 }
 showAll.addEventListener('click',()=>{filter.value='all';render();filter.focus();runReveal()},{signal:abort.signal});
 filter.addEventListener('change',()=>{render();runReveal()},{signal:abort.signal});
 host.append(el('p','foot',t('입자는 성분 표시를 위한 연출입니다. 함량은 공식 자료의 제품 기준입니다.','The particles illustrate ingredient entries. Amounts are based on the official product record.')));
 render();
 return ()=>{abort.abort();resetClose();clearReveal();observer?.disconnect();if(dialog.open)dialog.close();host.replaceChildren()};
}
