"""Execute the production graphic script against a minimal, strict DOM contract."""
from copy import deepcopy
from html.parser import HTMLParser
import json
import shutil
import subprocess
from unittest import TestCase, skipUnless
from unittest.mock import patch

import medilens_label_graphics as graphics


SOURCE = 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=exact'


def entry(text, *, kind='adverse', code='34084-4', identifier='adverse-0', title='Original adverse heading'):
    return {'kind': kind, 'sectionCode': code, 'sectionId': identifier,
            'sectionTitle': title, 'text': {'en': text, 'ko': text},
            'sourceText': text, 'sourceUrl': SOURCE, 'scope': 'label-wide',
            'boxedWarning': code == '34066-1'}


def product(adverse_count=3):
    warning = entry('Complete boxed warning. Only for the specified patient group and regimen.',
                    kind='precaution', code='34066-1', identifier='boxed', title='BOXED WARNING')
    adverse = [entry(f'Original group {i}. Nausea and dizziness were discussed in this comparison group. '
                     + ('Full original context. ' * 300) + f'END OF SOURCE {i}',
                     identifier=f'adverse-{i}', title=f'Full source heading {i}')
               for i in range(adverse_count)]
    extra = [entry('Do not use under the stated conditions.', kind='precaution',
                   code='50570-1', identifier='contraindications', title='Do not use'),
             entry('Check the named other medicines and regimen.', kind='precaution',
                   code='34073-7', identifier='interactions', title='Other medicines'),
             entry('Stop only under these stated consultation conditions.', kind='precaution',
                   code='50566-9', identifier='stop', title='Stop-use conditions'),
             entry('Read this complete precaution for the named population.', kind='precaution',
                   code='34071-1', identifier='precautions', title='General precautions')]
    return {'id': 'exact', 'market': 'US', 'sourceUrl': SOURCE,
            'summaries': [warning] + adverse + extra, 'boxedWarnings': [warning]}


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=False)
        self.ids, self.scripts, self.current = {}, [], None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get('id'):
            self.ids[attrs['id']] = tag
        if tag == 'script':
            self.current = {'attrs': attrs, 'text': ''}
            self.scripts.append(self.current)

    def handle_endtag(self, tag):
        if tag == 'script':
            self.current = None

    def handle_data(self, text):
        if self.current is not None:
            self.current['text'] += text

    @property
    def data(self):
        return json.loads(next(item['text'] for item in self.scripts
                               if item['attrs'].get('id') == 'label-graphic-data'))

    @property
    def program(self):
        return next(item['text'] for item in self.scripts
                    if item['attrs'].get('type') != 'application/json')


# Source text can enter the DOM only through textContent. The production script
# executes unchanged; SVG, native disclosure and SELECT semantics are modelled.
_DOM_RUNNER = r'''
const fs=require('fs'),vm=require('vm'),input=JSON.parse(fs.readFileSync(0,'utf8'));
const registry={};let active=null;
class Element {
 constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.attrs={};this.dataset={};this.events={};this.className='';this.disabled=false;this.hidden=false;this.open=false;this.value='';this._text='';this.style={setProperty(){}};
  this.classList={toggle:(name,on)=>{const set=new Set(this.className.split(' ').filter(Boolean));if(on)set.add(name);else set.delete(name);this.className=Array.from(set).join(' ');}};}
 set id(value){this._id=value;registry[value]=this;}get id(){return this._id;}
 set textContent(value){this._text=String(value);this.children=[];}get textContent(){return this._text+this.children.map(x=>x.textContent).join('');}
 set innerHTML(value){throw new Error('Source data must not enter innerHTML');}
 appendChild(child){child.parent=this;this.children.push(child);return child;}replaceChildren(){this.children=[];this._text='';}
 get firstChild(){return this.children[0]||null;}get options(){return this.children.filter(x=>x.tagName==='OPTION');}
 setAttribute(name,value){this.attrs[name]=String(value);}getAttribute(name){return this.attrs[name];}
 addEventListener(name,callback){this.events[name]=callback;}focus(){active=this;}
 click(){if(!this.disabled && this.events.click)this.events.click({});}
 key(key){if(this.events.keydown)this.events.keydown({key,preventDefault(){}});}
 change(value){active=this;this.value=String(value);if(this.events.change)this.events.change({});}
}
Object.entries(input.ids).forEach(([id,tag])=>{const e=new Element(tag);e.id=id;});
registry['label-graphic-data'].textContent=JSON.stringify(input.data);
const media={matches:!!input.reduced,listeners:[],addEventListener(name,fn){this.listeners.push(fn);}};
const document={getElementById:id=>registry[id],createElement:tag=>new Element(tag),createElementNS:(ns,tag)=>new Element(tag)};
vm.runInNewContext(input.program,{document,window:{matchMedia:query=>query.includes('max-width')?{matches:!!input.narrow}:media},console,Math,JSON,Array,Number,String,Set});
function walk(node,fn){fn(node);node.children.forEach(child=>walk(child,fn));}
function visibleText(node){if(node.hidden||node.className.split(' ').includes('sr-only'))return '';if(node.tagName==='DETAILS'&&!node.open)return node.children.filter(x=>x.tagName==='SUMMARY').map(visibleText).join('');return node._text+node.children.map(visibleText).join('');}
function exposed(node){for(let current=node;current;current=current.parent){if(current.hidden)return false;if(current.parent?.tagName==='DETAILS'&&!current.parent.open&&current.tagName!=='SUMMARY')return false;}return true;}
function imageData(node){const images=[];walk(node,child=>{if(child.tagName==='IMG')images.push({src:child.src,alt:child.alt,hidden:child.attrs['aria-hidden'],width:child.width});});return images;}
function snapshot(){const cards=registry.cards.children,detail=registry.detail;const originals=[],links=[],disclosures=[],buttons=[],symptoms=[];let picker=null;
 walk(detail,node=>{if(node.className==='original')originals.push(node.textContent);if(node.tagName==='A')links.push({href:node.href,rel:node.rel,target:node.target});if(node.tagName==='DETAILS')disclosures.push({id:node.id,open:node.open,text:node.textContent});if(node.tagName==='BUTTON')buttons.push(node);if(node.tagName==='SELECT')picker=node;if(node.className==='symptom'){let svgs=0;walk(node,n=>{if(n.tagName==='SVG')svgs++;});symptoms.push({text:node.textContent,svgs});}});
 return {cardImages:cards.map(imageData),detailImages:imageData(detail),kinds:cards.map(node=>node.dataset.kind),selected:cards.filter(node=>node.attrs['aria-pressed']==='true').map(node=>node.dataset.kind),labels:cards.map(node=>node.textContent),accessibleLabels:cards.map(node=>node.attrs['aria-label']),detailVisible:visibleText(detail),overviewVisible:visibleText(registry.overview),originals,disclosures,links,symptoms,
 sourceValue:picker?picker.value:null,sourceOptions:picker?picker.options.map(node=>({text:node.textContent,value:node.value})):[],
 sourcePickerVisible:picker?exposed(picker):false,
 previousDisabled:buttons.find(node=>['Previous source passage','이전 원문'].includes(node.attrs['aria-label']))?.disabled??null,nextDisabled:buttons.find(node=>['Next source passage','다음 원문'].includes(node.attrs['aria-label']))?.disabled??null,
 keypoints:detail.children.filter(node=>node.className==='brief-summary').map(node=>visibleText(node)),
 playing:registry.overview.className.includes('playing'),motionDisabled:registry.motion.disabled,motionPressed:registry.motion.attrs['aria-pressed'],motionLabel:registry.motion.attrs['aria-label'],motionVisible:visibleText(registry.motion),motionNote:registry['motion-note'].textContent,announcement:registry.announcement.textContent,focus:active?.dataset.kind??null,focusId:active?.id??null};}
const snapshots=[snapshot()];
for(const action of input.actions||[]){
 if(action==='motion')registry.motion.click();
 else if(action==='details')registry['source-details'].open=true;
 else if(action==='expand')registry['source-disclosure'].open=true;
 else if(action==='next'||action==='previous'){const ko=input.data.lang==='ko',name=action==='next'?(ko?'다음 원문':'Next source passage'):(ko?'이전 원문':'Previous source passage');let button;walk(registry.evidence,node=>{if(node.attrs['aria-label']===name)button=node;});button.click();}
 else if('select' in action)registry.cards.children[action.select].click();
 else if('source' in action)registry['source-picker'].change(action.source);
 else if('pointSource' in action){let button;walk(registry.detail,node=>{if(node.tagName==='BUTTON'&&node.dataset.point===String(action.pointSource))button=node;});button.click();}
 else if('key' in action)registry.cards.children[action.index||0].key(action.key);
 else if('reduce' in action){media.matches=action.reduce;media.listeners.forEach(fn=>fn());}
 snapshots.push(snapshot());
}
process.stdout.write(JSON.stringify(snapshots));
'''


def execute(html, actions=(), reduced=False, narrow=False):
    doc = Document(html)
    completed = subprocess.run(['node', '-e', _DOM_RUNNER], input=json.dumps({
        'ids': doc.ids, 'data': doc.data, 'program': doc.program, 'actions': actions,
        'reduced': reduced, 'narrow': narrow}), text=True, capture_output=True, check=True, timeout=15)
    return json.loads(completed.stdout)


class GraphicSourceTests(TestCase):
    def test_original_text_and_hostile_data_stay_data_and_unsafe_urls_are_removed(self):
        hostile = '</script><img src=x onerror="alert(1)">\u2028&\u2029'
        raw = entry(hostile, title=hostile)
        raw['sourceUrl'] = 'javascript:alert(1)'
        source = {'summaries': [raw], 'sourceUrl': 'https://user:password@example.com/record'}
        html = graphics.build_label_graphics_html(source, 'en')
        doc = Document(html)
        self.assertEqual(len(doc.scripts), 2)
        self.assertNotIn(hostile, html)
        original = doc.data['cards'][0]['entries'][0]
        self.assertEqual(original['title'], hostile)
        self.assertEqual(original['text'], hostile)
        self.assertEqual(original['sourceText'], hostile)
        self.assertEqual(original['sourceUrl'], '')
        self.assertNotIn('innerHTML', doc.program)
        self.assertNotIn('eval(', doc.program)

    def test_topic_art_is_deduplicated_from_a_closed_local_allowlist_without_changing_evidence(self):
        source = product()
        before = deepcopy(source)
        data = Document(graphics.build_label_graphics_html(source, 'en')).data
        self.assertEqual(source, before)
        self.assertEqual(len(data['artwork']), 4)
        self.assertEqual([card['asset'] for card in data['cards']],
                         ['urgent-v1.png', 'symptom-v1.png', 'urgent-v1.png',
                          'interaction-v1.png', 'urgent-v1.png', 'evidence-v1.png'])
        self.assertTrue(all(uri.startswith('data:image/png;base64,') for uri in data['artwork'].values()))
        self.assertEqual(data['cards'][1]['entries'][0]['text'], source['summaries'][1]['text']['en'])
        for path in ('../understand/role-active-v1.png', '/tmp/external.png', 'source.png'):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    graphics._image(path)
        unknown = Document(graphics.build_label_graphics_html({}, 'en')).data
        self.assertEqual(list(unknown['artwork']), ['evidence-v1.png'])
        self.assertEqual(unknown['cards'][0]['id'], 'unverified')
        self.assertFalse(unknown['cards'][0]['entries'])

    def test_renderer_uses_modern_content_height_and_accessible_title_or_scrollable_legacy_fallback(self):
        calls = []

        def modern(src, *, width='stretch', height='content', alt=None):
            calls.append((src, {'width': width, 'height': height, 'alt': alt}))

        with patch.object(graphics.st, 'iframe', modern, create=True), patch.object(graphics.components, 'html') as legacy:
            graphics.render_label_graphics(product(), 'en', False)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1], {'width': 'stretch', 'height': 'content',
                                          'alt': 'U.S. medicine label graphic overview'})
            self.assertFalse(Document(calls[0][0]).data['motionEnabled'])
            legacy.assert_not_called()
        for frame in (None, lambda src, width=None, height=None: None):
            with self.subTest(frame=frame):
                with patch.object(graphics.st, 'iframe', frame, create=True), patch.object(graphics.components, 'html') as legacy:
                    graphics.render_label_graphics(product(), 'ko', True)
                    legacy.assert_called_once()
                    self.assertTrue(legacy.call_args.kwargs['scrolling'])
                    self.assertGreaterEqual(legacy.call_args.kwargs['height'], 800)
                    self.assertTrue(Document(legacy.call_args.args[0]).data['motionEnabled'])


@skipUnless(shutil.which('node'), 'Node is needed to execute the production vanilla-JS interactions')
class GraphicInteractionTests(TestCase):
    def test_cards_switch_compact_briefs_and_keep_full_originals_in_closed_disclosures(self):
        source = product()
        html = graphics.build_label_graphics_html(source, 'en')
        full_brief = Document(html).data['cards'][1]['body']
        snapshots = execute(html,
                            [{'select': 1}, 'details', 'expand', {'select': 3}])
        initial, adverse, opened, expanded, interactions = snapshots
        self.assertEqual(initial['kinds'], ['boxed', 'adverse', 'do_not_use', 'interactions', 'stop_use', 'precautions'])
        self.assertEqual(initial['selected'], ['boxed'])
        self.assertIn('BOXED WARNING', initial['disclosures'][0]['text'])
        self.assertEqual(initial['disclosures'][0]['open'], False)
        self.assertIn('Sources 1', initial['labels'][0])
        self.assertIn('Boxed warning · source passages 1', initial['accessibleLabels'][0])
        self.assertEqual(initial['motionNote'], '')
        self.assertEqual(initial['motionVisible'], '')
        self.assertEqual(initial['motionLabel'], 'Pause motion')
        self.assertEqual(adverse['selected'], ['adverse'])
        self.assertIn('Label summary · not personal risk', adverse['detailVisible'])
        self.assertEqual(adverse['symptoms'], [{'text': 'nausea', 'svgs': 1}, {'text': 'dizziness', 'svgs': 1}])
        self.assertNotIn('END OF SOURCE', adverse['detailVisible'])
        self.assertNotIn(full_brief, adverse['detailVisible'])
        self.assertNotIn('Choose a source passage', adverse['detailVisible'])
        self.assertNotIn('not an exhaustive list', adverse['detailVisible'])
        self.assertEqual(adverse['originals'], [source['summaries'][1]['text']['en']])
        self.assertTrue(all(not disclosure['open'] for disclosure in adverse['disclosures']))
        self.assertFalse(adverse['sourcePickerVisible'])
        self.assertTrue(opened['sourcePickerVisible'])
        self.assertIn(full_brief, opened['detailVisible'])
        self.assertIn('not an exhaustive list', opened['detailVisible'])
        self.assertNotIn('END OF SOURCE', opened['detailVisible'])
        self.assertLess(len(adverse['overviewVisible']), 1600)
        self.assertIn('END OF SOURCE 0', expanded['detailVisible'])
        self.assertEqual(interactions['selected'], ['interactions'])
        self.assertIn('Check the named other medicines', interactions['originals'][0])
        self.assertNotIn('Nausea', interactions['detailVisible'])
        self.assertTrue(all(link['target'] == '_blank' and link['rel'] == 'noopener noreferrer'
                            for link in adverse['links']))

    def test_native_topic_selection_changes_large_png_with_source_topic_caption(self):
        html = graphics.build_label_graphics_html(product(), 'en')
        data = Document(html).data
        snapshots = execute(html, [{'select': 1}, {'select': 3}, {'select': 5}])
        for snapshot, index in zip(snapshots, (0, 1, 3, 5)):
            with self.subTest(index=index):
                self.assertEqual(len(snapshot['cardImages']), 6)
                self.assertTrue(all(len(images) == 1 for images in snapshot['cardImages']))
                self.assertEqual(snapshot['detailImages'], [{
                    'src': data['artwork'][data['cards'][index]['asset']],
                    'alt': '', 'hidden': 'true', 'width': 72}])
                self.assertIn('Key points for this topic', snapshot['detailVisible'])
                self.assertEqual(snapshot['selected'], [data['cards'][index]['id']])
        korean = execute(graphics.build_label_graphics_html({}, 'ko'))[0]
        self.assertIn('원문 항목을 설명하는 그림', korean['detailVisible'])
        self.assertEqual(korean['links'], [])
        self.assertEqual(len(korean['detailImages']), 1)

    def test_large_labels_render_one_original_at_a_time_and_all_sources_are_selectable(self):
        source = product(225)
        snapshots = execute(graphics.build_label_graphics_html(source, 'en'),
                            [{'select': 1}, 'details', 'next', 'previous', {'source': 224}, 'expand'])
        first, opened, next_source, previous, last, expanded = snapshots[1:]
        self.assertEqual(len(first['sourceOptions']), 225)
        self.assertEqual(first['sourceOptions'][-1]['value'], '224')
        self.assertEqual(len(first['originals']), 1)
        self.assertTrue(first['previousDisabled'])
        self.assertFalse(first['nextDisabled'])
        self.assertEqual(first['sourceValue'], '0')
        self.assertFalse(first['sourcePickerVisible'])
        self.assertTrue(opened['sourcePickerVisible'])
        self.assertEqual(next_source['sourceValue'], '1')
        self.assertEqual(next_source['originals'], [source['summaries'][2]['text']['en']])
        self.assertIn('Source 2 / 225', next_source['announcement'])
        self.assertEqual(next_source['focusId'], 'next-source')
        self.assertEqual(previous['sourceValue'], '0')
        self.assertEqual(previous['focusId'], 'source-picker')
        self.assertEqual(last['sourceValue'], '224')
        self.assertEqual(last['focusId'], 'source-picker')
        self.assertEqual(last['announcement'], 'Source 225 / 225')
        self.assertTrue(last['nextDisabled'])
        self.assertEqual(last['originals'], [source['summaries'][225]['text']['en']])
        self.assertTrue(next(item for item in last['disclosures'] if item['id'] == 'source-details')['open'])
        self.assertFalse(next(item for item in last['disclosures'] if item['id'] == 'source-disclosure')['open'])
        self.assertEqual(len(last['originals']), 1)
        self.assertIn('END OF SOURCE 224', expanded['detailVisible'])

    def test_arrow_navigation_respects_two_column_mobile_and_three_column_desktop(self):
        html = graphics.build_label_graphics_html(product(), 'en')
        mobile = execute(html, [{'key': 'ArrowDown'}, {'index': 2, 'key': 'ArrowUp'}, {'key': 'End'}, {'index': 5, 'key': 'Home'}], narrow=True)
        desktop = execute(html, [{'key': 'ArrowDown'}, {'index': 3, 'key': 'ArrowLeft'}, {'index': 2, 'key': 'ArrowUp'}])
        self.assertEqual(mobile[1]['selected'], ['do_not_use'])
        self.assertEqual(mobile[1]['focus'], 'do_not_use')
        self.assertEqual(mobile[2]['selected'], ['boxed'])
        self.assertEqual(mobile[3]['selected'], ['precautions'])
        self.assertEqual(mobile[4]['selected'], ['boxed'])
        self.assertEqual(desktop[1]['selected'], ['interactions'])
        self.assertEqual(desktop[1]['focus'], 'interactions')
        self.assertEqual(desktop[2]['selected'], ['do_not_use'])
        self.assertEqual(desktop[3]['selected'], ['boxed'])

    def test_pause_device_reduced_motion_and_app_setting_preserve_all_information(self):
        html = graphics.build_label_graphics_html(product(), 'en', True)
        snapshots = execute(html, ['motion', 'motion', {'reduce': True}, {'select': 1}, {'reduce': False}])
        self.assertTrue(snapshots[0]['playing'])
        self.assertFalse(snapshots[1]['playing'])
        self.assertEqual(snapshots[1]['motionPressed'], 'true')
        self.assertEqual(snapshots[1]['motionLabel'], 'Resume motion')
        self.assertIn('paused', snapshots[1]['motionNote'])
        self.assertTrue(snapshots[2]['playing'])
        self.assertFalse(snapshots[3]['playing'])
        self.assertTrue(snapshots[3]['motionDisabled'])
        self.assertIn('reduced-motion', snapshots[3]['motionNote'])
        self.assertEqual(snapshots[4]['selected'], ['adverse'])
        self.assertEqual(len(snapshots[4]['originals']), 1)
        self.assertTrue(snapshots[5]['playing'])
        off = execute(graphics.build_label_graphics_html(product(), 'en', False), ['motion', {'select': 1}])
        self.assertTrue(all(not snapshot['playing'] and snapshot['motionDisabled'] for snapshot in off))
        self.assertEqual(off[-1]['selected'], ['adverse'])
        reduced = execute(html, ['motion'], reduced=True)
        self.assertTrue(all(not snapshot['playing'] and snapshot['motionDisabled'] for snapshot in reduced))
        manually_paused = execute(html, ['motion', {'reduce': True}, {'reduce': False}])
        self.assertFalse(manually_paused[-1]['playing'])
        self.assertIn('@media(prefers-reduced-motion:reduce)', html)
        self.assertIn('translateY(-8px)', html)
        self.assertIn('graphic-orbit', html)
        self.assertIn('animation-play-state:paused', html)

    def test_korean_navigation_is_brief_while_the_complete_english_original_is_preserved(self):
        source = product()
        result = execute(graphics.build_label_graphics_html(source, 'ko'),
                         [{'select': 1}, 'details', 'next', 'expand'])
        self.assertIn('레이블 요약 · 개인별 위험 예측 아님', result[1]['detailVisible'])
        self.assertIn('원문 핵심문장', result[1]['detailVisible'])
        self.assertIn('Nausea and dizziness were discussed', result[1]['detailVisible'])
        self.assertIn('메스꺼움', [item['text'] for item in result[1]['symptoms']])
        self.assertIn('원문·상세', result[1]['detailVisible'])
        self.assertIn('이상반응 원문 · 원문 3', result[1]['accessibleLabels'][1])
        self.assertNotIn('END OF SOURCE', result[1]['detailVisible'])
        self.assertEqual(result[3]['sourceValue'], '1')
        self.assertEqual(result[3]['announcement'], '원문 2 / 3')
        self.assertEqual(result[3]['originals'], [source['summaries'][2]['text']['en']])
        self.assertIn('END OF SOURCE 1', result[4]['detailVisible'])

    def test_empty_data_has_review_state_and_no_false_original_or_source_link(self):
        result = execute(graphics.build_label_graphics_html({}, 'en'))[0]
        self.assertEqual(result['kinds'], ['unverified'])
        self.assertEqual(result['selected'], ['unverified'])
        self.assertIn('No adverse-reaction or precaution text was verified', result['detailVisible'])
        self.assertIn('does not mean', result['detailVisible'])
        self.assertEqual(result['originals'], [])
        self.assertEqual(result['links'], [])
        self.assertIsNone(result['sourceValue'])

