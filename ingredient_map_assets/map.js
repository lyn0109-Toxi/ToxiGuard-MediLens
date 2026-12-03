export default function(component) {
 const {data:d,parentElement:root}=component, host=root.querySelector('#ingredient-map');
 const ko=d.lang==='ko', t=(k,e)=>ko?k:e, abort=new AbortController();
 const el=(tag,cls,text)=>{const x=document.createElement(tag);if(cls)x.className=cls;if(text!==undefined)x.textContent=text;return x};
 host.replaceChildren();host.lang=ko?'ko':'en';
 const categoryLabels={
   active:t('주성분','Active ingredient'),
   excipient:t('부형제','Excipient'),
   narrative:t('라벨 원문 항목','Label narrative'),
 };
 const head=el('header');head.append(el('h2','',t('제품 중심 성분 지도','Explore the ingredient map')),el('p','',t('성분에 포인터를 올리거나 키보드로 이동하세요. 클릭·Enter로 근거를 엽니다.','Hover or focus for a summary. Click or press Enter for source details.')));host.append(head);
 const toolbar=el('div','toolbar'), label=el('label','',t('표시 항목','Show')),filter=el('select');
 filter.setAttribute('aria-label',t('지도 성분 필터','Map ingredient filter'));
 [['overview',t('주성분 + 부형제 일부','Actives + a few excipients')],['active',t('주성분','Active ingredients')],['inactive',t('부형제 · 원문 항목','Excipients & narrative entries')],['all',t('모든 항목','All entries')]].forEach(([v,s])=>{const o=el('option','',s);o.value=v;filter.append(o)});
 label.append(filter);
 const legend=el('ul','legend');
 legend.setAttribute('aria-label',t('성분 유형','Ingredient categories'));
 for(const [category,name] of Object.entries(categoryLabels)){
   if(d.nodes.some(node=>node.category===category)){
     const item=el('li','category-marker',name);
     item.dataset.category=category;
     legend.append(item);
   }
 }
 toolbar.append(label,legend);host.append(toolbar);
 let replay=null,revealLayer=null,revealAnimations=[],revealGeneration=0;
 function clearReveal(){revealGeneration++;revealAnimations.forEach(a=>a.cancel());revealAnimations=[];revealLayer?.remove();revealLayer=null;}
 const media=window.matchMedia('(prefers-reduced-motion: reduce)');let userReduced=false;try{userReduced=window.sessionStorage.getItem('medilens.reduceMotion')==='true'}catch{}const motion=el('button','motion-toggle');motion.type='button';const reduced=()=>media.matches||userReduced;function updateMotion(){if(reduced())clearReveal();host.classList.toggle('reduce-motion',reduced());motion.textContent=reduced()?t('모션 줄임','Motion reduced'):t('모션 줄이기','Reduce motion');motion.setAttribute('aria-pressed',String(reduced()));motion.disabled=media.matches;if(replay)replay.disabled=reduced()||host.classList.contains('dense');}motion.addEventListener('click',()=>{userReduced=!userReduced;try{window.sessionStorage.setItem('medilens.reduceMotion',String(userReduced))}catch{}updateMotion()},{signal:abort.signal});media.addEventListener('change',updateMotion,{signal:abort.signal});toolbar.insertBefore(motion,toolbar.lastChild);updateMotion();
 const map=el('div',d.artwork?'map map--illustrated':'map'),left=el('div','rail rail--left'),center=el('div','center'),right=el('div','rail rail--right');map.append(left,center,right);host.append(map);
 const showAll=el('button','motion-toggle more-ingredients');showAll.type='button';host.append(showAll);
 const stage=d.artwork?el('div','art-stage'):center;
 if(d.artwork){
   const illustration=el('img','dosage-illustration');
   illustration.src=d.artwork;illustration.alt='';illustration.width=400;illustration.height=400;
   stage.append(illustration);center.append(stage);
 }
 center.append(
   el('strong','product-name',d.name || t('제품명 미공개','Product name not disclosed')),
   el('small','dosage-form',d.form || t('제형 미공개','Dosage form not disclosed')),
   el('small','ndc','NDC '+d.ndc)
 );
 if(d.artwork)center.append(el('small','art-caption',t('일반 제형 예시 이미지','Generic dosage-form illustration')));
 center.append(el('small','',t('배치는 성분을 탐색하기 위한 개념도입니다. 함량 비교는 아래 차트에서 확인하세요.','This layout is an illustration for exploring ingredients. See the chart below to compare amounts.')));
 // Decorative copies move; real labels, amounts and hit targets remain fixed.
 replay=el('button','motion-toggle',t('성분 펼치기','Reveal ingredients'));replay.type='button';toolbar.insertBefore(replay,motion);updateMotion();
 function runReveal(){clearReveal();const targets=[...map.querySelectorAll('.node-icon')];if(reduced()||!targets.length||targets.length>8||typeof stage.animate!=='function')return;const bounds=map.getBoundingClientRect(),start=stage.getBoundingClientRect(),generation=revealGeneration;revealLayer=el('div','reveal-layer');revealLayer.setAttribute('aria-hidden','true');map.append(revealLayer);targets.forEach((target,j)=>{const end=target.getBoundingClientRect(),copy=target.cloneNode(true);copy.classList.add('reveal-graphic');copy.style.width=end.width+'px';copy.style.height=end.height+'px';revealLayer.append(copy);const x=start.left+start.width/2-bounds.left-end.width/2,y=start.top+start.height/2-bounds.top-end.height/2,dx=end.left-bounds.left,dy=end.top-bounds.top;const a=copy.animate([{transform:`translate(${x}px,${y}px) scale(.6)`,opacity:0},{offset:.15,opacity:.9},{offset:.85,opacity:.9},{transform:`translate(${dx}px,${dy}px) scale(1)`,opacity:0}],{duration:620,delay:Math.min(j,5)*26,easing:'cubic-bezier(.2,.7,.2,1)',fill:'both',iterations:1});revealAnimations.push(a)});Promise.allSettled(revealAnimations.map(a=>a.finished)).then(()=>{if(generation===revealGeneration)clearReveal()});}
 replay.addEventListener('click',runReveal,{signal:abort.signal});window.addEventListener('resize',clearReveal,{signal:abort.signal});
 let observer=null;const revealKey=d.source+'|'+d.ndc;let revealed=false;try{revealed=window.sessionStorage.getItem('medilens.lastReveal')===revealKey}catch{}
 if(!revealed&&typeof IntersectionObserver!=='undefined'){observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){observer.disconnect();try{window.sessionStorage.setItem('medilens.lastReveal',revealKey)}catch{}runReveal()}},{threshold:.3});observer.observe(map);}
 const dialog=el('dialog');dialog.id='ingredient-details';const close=el('button','close',t('닫기','Close'));close.type='button';dialog.append(close);host.append(dialog);let origin=null,closeTimer=null,closing=false;
 const resetClose=()=>{if(closeTimer!==null)window.clearTimeout(closeTimer);closeTimer=null;closing=false;dialog.classList.remove('is-closing')};
 const finishClose=()=>{resetClose();dialog.close();if(origin&&origin.isConnected){origin.setAttribute('aria-expanded','false');origin.focus()}};
 const closeDialog=()=>{if(!dialog.open||closing)return;if(reduced()){finishClose();return}closing=true;dialog.classList.add('is-closing');closeTimer=window.setTimeout(finishClose,150)};
 close.addEventListener('click',closeDialog,{signal:abort.signal});dialog.addEventListener('cancel',e=>{e.preventDefault();closeDialog()},{signal:abort.signal});
 const addLink=(target,text,url)=>{try{const u=new URL(url);if(u.protocol!=='https:'||!['dailymed.nlm.nih.gov','pubchem.ncbi.nlm.nih.gov'].includes(u.hostname))return;const a=el('a','',text);a.href=u.href;a.target='_blank';a.rel='noopener noreferrer';target.append(a)}catch{}};
 function open(n,button){resetClose();if(dialog.open)finishClose();origin=button;button.setAttribute('aria-expanded','true');while(dialog.children.length>1)dialog.lastChild.remove();const title=el('h3','',n.name);title.id='ingredient-title';dialog.setAttribute('aria-labelledby',title.id);dialog.append(title,el('p','lead',n.amount));const dl=el('dl');
 const field=(name,value)=>dl.append(el('dt','',name),el('dd','',value));
 field(t('레이블 원문 함량','Original label strength'),n.original);field(t('성분 유형 · 출처 상태','Entry type · evidence status'),categoryLabels[n.category]+' · '+n.status);field(t('함량 기준 물질','Basis of strength'),n.basis);field(t('활성 부분','Active moiety'),n.moiety);field('UNII',n.unii);n.narrative.forEach(s=>field(t('원문 구절 (조건·각주 포함)','Narrative wording (including qualifiers)'),s));dialog.append(dl);
 if(n.image){const img=el('img');img.src=n.image;img.alt=t('검증된 2D 분자 구조: ','Verified 2D structure: ')+n.entity;dialog.append(img,el('p','',t('표현 물질: ','Depicted entity: ')+n.entity));addLink(dialog,'PubChem CID '+n.cid,n.structure_url)}else dialog.append(el('p','note',t('검증된 분자 구조가 없습니다. 함량 정보가 없다는 뜻은 아닙니다.','No verified structure in this registry. This does not mean strength information is missing.')));
 dialog.append(el('p','note',t('미공개 함량은 0이 아닙니다. 레이블 전체의 원문 구절은 다른 제품에도 해당할 수 있습니다. 구조화된 항목과 겹칠 수 있으며 별도 성분으로 확정하지 않습니다.','Undisclosed amounts are not zero. Label-level narrative may cover other products; check applicability in the original label. Phrases may overlap structured entries and are not asserted as additional chemical identities.')));const source=el('p');addLink(source,t('DailyMed 원문 레이블','Original DailyMed label'),d.source);dialog.append(source,el('p','foot','NDC '+d.ndc+' · SPL v'+d.version+' · '+t('조회: ','Retrieved: ')+d.retrieved));dialog.showModal();close.focus();}
 const actives=d.nodes.filter(n=>n.active);
 const inactive=d.nodes.filter(n=>!n.active);
 const preview=[...actives,...inactive.filter(n=>n.category==='excipient').slice(0,2)];
 const entries={overview:preview,active:actives,inactive,all:d.nodes};
 function render(){
   clearReveal();
   if(dialog.open)finishClose();
   left.replaceChildren();right.replaceChildren();
   const nodes=entries[filter.value];
   const remaining=d.nodes.length-preview.length;
   showAll.hidden=filter.value!=='overview'||remaining===0;
   showAll.textContent=t(`나머지 항목 ${remaining}개 보기`,`Show ${remaining} more ${remaining===1?'entry':'entries'}`);
   host.classList.toggle('dense',nodes.length>8);
   updateMotion();
   if(!nodes.length){left.append(el('p','empty',t('해당 항목 정보가 없습니다.','No entries available.')));return}
   nodes.forEach((n,j)=>{
     const wrap=el('div','nodewrap'),button=el('button','node');
     wrap.dataset.category=n.category;
     button.type='button';
     button.setAttribute('aria-haspopup','dialog');button.setAttribute('aria-controls',dialog.id);button.setAttribute('aria-expanded','false');
     const icon=el('span','node-icon');
     icon.dataset.category=n.category;
     icon.setAttribute('aria-hidden','true');
     if(n.image){
       const img=el('img');
       img.src=n.image;img.alt='';icon.append(img);
     }else{
       icon.append(el('span','placeholder'));
     }
     const body=el('span','node-body'),category=el('span','category-marker',categoryLabels[n.category]);
     body.append(category,el('span','name',n.name),el('span','amount',n.amount));
     if(!n.image)body.append(el('span','type',t('구조 미확인','Structure unverified')));
     if(!n.active)body.append(el('span','type',n.status));
     if(n.active&&n.basis!==n.name)body.append(el('span','type',t('함량 기준: ','Strength basis: ')+n.basis));
     button.append(icon,body);
     const tip=el('span','tooltip',n.status+' · '+t('원문: ','Label: ')+n.original);
     tip.id='summary-'+n.id;tip.setAttribute('role','tooltip');button.setAttribute('aria-describedby',tip.id);
     button.addEventListener('click',()=>open(n,button),{signal:abort.signal});wrap.append(button,tip);
     (j%2?right:left).append(wrap);
   });
 }
 showAll.addEventListener('click',()=>{filter.value='all';render();filter.focus()},{signal:abort.signal});
 filter.addEventListener('change',render,{signal:abort.signal});host.append(el('p','foot',t('함량은 복용량 권장·효능·안전성·동등성을 뜻하지 않습니다. 수치 비교는 아래 차트를 확인하세요.','Amounts are not dosing advice, potency, safety or equivalence. Use the chart below for numerical comparisons.')));render();
 return ()=>{abort.abort();resetClose();clearReveal();observer?.disconnect();if(dialog.open)dialog.close();host.replaceChildren()};
}
