"""Source safety and real vanilla-JS interactions, without network or a browser."""
from copy import deepcopy
from html.parser import HTMLParser
import json
import shutil
import subprocess
from unittest import TestCase, skipUnless
from unittest.mock import patch

import medilens_playground as playground


class Document(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=False)
        self.ids = {}
        self.scripts = []
        self.current = None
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
        return json.loads(next(s['text'] for s in self.scripts if s['attrs'].get('id') == 'playground-data'))

    @property
    def program(self):
        return next(s['text'] for s in self.scripts if s['attrs'].get('type') != 'application/json')


def product(count=7):
    return {'id': 'exact-product', 'market': 'US', 'sourceUrl': 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=exact',
            'ingredients': [{'name': {'ko': f'원문 성분 {n}', 'en': f'Original ingredient {n}'},
                'kind': 'active' if n == 0 else 'excipient',
                'amount': {'ko': '25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)',
                           'en': '25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)'} if n == 0 else None,
                'amountStatus': 'confirmed' if n == 0 else 'not-published',
                'strengthBasis': 'METOPROLOL TARTRATE' if n == 0 else '',
                'declarations': [{'amount': '25', 'unit': 'mg', 'basis': '1 unit',
                    'equivalent': 'Amount basis substance: METOPROLOL TARTRATE', 'note': 'Original declaration.',
                    'sourceText': 'The full original statement, with its conditions.',
                    'sourceUrl': 'https://dailymed.nlm.nih.gov/record'}] if n == 0 else []}
                for n in range(count)]}


# A small DOM contract executes the production script unchanged. innerHTML is
# deliberately forbidden, so a future unsafe source-rendering change fails here.
_DOM_RUNNER = r'''
const fs=require('fs'),vm=require('vm');
const input=JSON.parse(fs.readFileSync(0,'utf8'));
const registry={};let active=null;
class Element {
 constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.attrs={};this.dataset={};this.events={};this.className='';this.disabled=false;this.hidden=false;this._text='';this.style={setProperty(){}};
  this.classList={toggle:(name,on)=>{const set=new Set(this.className.split(' ').filter(Boolean));if(on)set.add(name);else set.delete(name);this.className=Array.from(set).join(' ');}};}
 set id(value){this._id=value;registry[value]=this;}get id(){return this._id;}
 set textContent(value){this._text=String(value);this.children=[];}get textContent(){return this._text+this.children.map(x=>x.textContent).join('');}
 set innerHTML(value){throw new Error('Unsafe innerHTML rendering');}
 appendChild(child){child.parent=this;this.children.push(child);return child;}replaceChildren(){this.children=[];this._text='';}
 get firstChild(){return this.children[0]||null;}
 setAttribute(name,value){this.attrs[name]=String(value);}getAttribute(name){return this.attrs[name];}
 addEventListener(name,callback){this.events[name]=callback;}focus(){active=this;}
 click(){if(this.disabled)return;if(this.tagName==='SUMMARY'&&this.parent&&this.parent.tagName==='DETAILS')this.parent.open=!this.parent.open;if(this.events.click)this.events.click({});}
 key(key){if(this.events.keydown)this.events.keydown({key,preventDefault(){}});}
}
Object.entries(input.ids).forEach(([id,tag])=>{const e=new Element(tag);e.id=id;});
registry['playground-data'].textContent=JSON.stringify(input.data);
const media={matches:!!input.reduced,listeners:[],addEventListener(name,fn){this.listeners.push(fn);}};
const document={getElementById:id=>registry[id],createElement:tag=>new Element(tag)};
vm.runInNewContext(input.program,{document,window:{matchMedia:query=>query.includes('max-width')?{matches:!!input.narrow}:media},console,Math,JSON,Array,Number,String,Set});
function snapshot(){
 const board=registry.board.children.filter(x=>x.tagName==='BUTTON');
 const detail=registry['ingredient-detail'];
 const links=[];function visit(node){if(node.tagName==='A')links.push({href:node.href,rel:node.rel,target:node.target});node.children.forEach(visit);}visit(detail);
 function visible(node){if(node.hidden||node.attrs['aria-hidden']==='true')return '';if(node.tagName==='DETAILS'&&!node.open)return node.children.filter(x=>x.tagName==='SUMMARY').map(visible).join('');return node._text+node.children.map(visible).join('');}
 return {indices:board.map(x=>Number(x.dataset.index)),selected:board.filter(x=>x.attrs['aria-pressed']==='true').map(x=>Number(x.dataset.index)),detailVisible:visible(detail),
  labels:board.map(x=>x.attrs['aria-label']),detail:detail.textContent,page:registry['page-label'].textContent,
  previousDisabled:registry.previous.disabled,nextDisabled:registry.next.disabled,motionDisabled:registry.motion.disabled,
  motionPressed:registry.motion.attrs['aria-pressed'],playing:registry.playground.className.includes('playing'),
  reason:registry['motion-reason'].textContent,announcement:registry.announcement.textContent,
  focus:active && active.dataset.index,links,shuffleDisabled:registry.shuffle.disabled,selectorOpen:registry['ingredient-selector'].open===true};
}
const snapshots=[snapshot()];
for(const action of input.actions||[]){
 if(typeof action==='string')registry[action].click();
 else if('reduce' in action){media.matches=action.reduce;media.listeners.forEach(fn=>fn());}
 else if('select' in action)registry.board.children[action.select].click();
 else if('key' in action)registry.board.children[action.index||0].key(action.key);
 else if('disclosure' in action){const all=[];function visit(n){if(n.tagName==='DETAILS')all.push(n);n.children.forEach(visit);}visit(registry['ingredient-detail']);all[action.disclosure].children[0].click();}
 else if('selector' in action)registry['ingredient-selector'].open=action.selector;
 snapshots.push(snapshot());
}
process.stdout.write(JSON.stringify(snapshots));
'''


def execute(html, actions=(), reduced=False, narrow=False):
    doc = Document(html)
    result = subprocess.run(['node', '-e', _DOM_RUNNER], input=json.dumps({
        'ids': doc.ids, 'data': doc.data, 'program': doc.program, 'actions': actions, 'reduced': reduced, 'narrow': narrow}),
        text=True, capture_output=True, timeout=10, check=True)
    return json.loads(result.stdout)


class PlaygroundSourceTests(TestCase):
    def test_untrusted_source_cannot_close_script_or_become_html_or_an_executable_link(self):
        source = product(1)
        hostile = '</script><img src=x onerror="globalThis.compromised=1">\u2028&'
        source['ingredients'][0]['name']['en'] = hostile
        source['ingredients'][0]['note'] = {'en': hostile}
        source['ingredients'][0]['declarations'][0]['sourceText'] = hostile
        source['ingredients'][0]['sourceUrl'] = 'javascript:alert(1)'
        source['sourceUrl'] = 'https://name:password@example.com/record'
        source['ingredients'][0]['declarations'][0]['sourceUrl'] = 'data:text/html,<script>alert(1)</script>'
        html = playground.build_playground_html(source, 'en')
        doc = Document(html)
        self.assertEqual(len(doc.scripts), 2)
        self.assertNotIn(hostile, html)
        self.assertEqual(doc.data['ingredients'][0]['name'], hostile)
        self.assertEqual(doc.data['ingredients'][0]['note'], hostile)
        self.assertEqual(doc.data['ingredients'][0]['declarations'][0]['sourceText'], hostile)
        self.assertEqual(doc.data['ingredients'][0]['sourceUrl'], '')
        self.assertEqual(doc.data['ingredients'][0]['declarations'][0]['sourceUrl'], '')

    def test_original_amount_basis_and_unverified_quantity_are_kept_without_promotion(self):
        source = product(2)
        source['ingredients'][0]['amountStatus'] = 'unavailable'
        source['ingredients'][0]['quantity'] = {'numerator': {'value': '25', 'unit': 'mg'},
            'denominator': {'value': '', 'unit': ''}}
        before = deepcopy(source)
        doc = Document(playground.build_playground_html(source, 'en'))
        first, second = doc.data['ingredients']
        self.assertEqual(first['status'], 'unavailable')
        self.assertEqual(first['amount'], source['ingredients'][0]['amount']['en'])
        self.assertEqual(first['quantity'], source['ingredients'][0]['quantity'])
        self.assertEqual(first['strengthBasis'], 'METOPROLOL TARTRATE')
        self.assertEqual(first['declarations'], source['ingredients'][0]['declarations'])
        self.assertEqual(second['status'], 'not-published')
        self.assertEqual(second['amount'], '')
        self.assertEqual(source, before)
        self.assertTrue(all(uri.startswith('data:image/png;base64,') for uri in doc.data['artwork'].values()))

    def test_invalid_ports_and_url_control_characters_never_become_source_links(self):
        for url in ('https://example.com:not-a-port/source', 'https://example.com:0/source',
                    'https://example.com:70000/source', 'https://example.com/\nsource',
                    'https://name:password@example.com/source'):
            with self.subTest(url=url):
                source = product(1)
                source['sourceUrl'] = url
                source['ingredients'][0]['sourceUrl'] = url
                source['ingredients'][0]['declarations'][0]['sourceUrl'] = url
                data = Document(playground.build_playground_html(source, 'en')).data
                self.assertEqual(data['ingredients'][0]['sourceUrl'], '')
                self.assertEqual(data['ingredients'][0]['declarations'][0]['sourceUrl'], '')

    def test_renderer_uses_content_height_and_accessible_iframe_name_with_scrollable_legacy_fallback(self):
        calls = []
        def modern_frame(src, *, width='stretch', height='content', alt=None):
            calls.append((src, {'width': width, 'height': height, 'alt': alt}))
        with patch.object(playground.st, 'iframe', modern_frame, create=True), patch.object(playground.components, 'html') as legacy:
            playground.render_playground(product(1), 'en', False)
            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][1]['height'], 'content')
            self.assertIn('Ingredient overview', calls[0][1]['alt'])
            self.assertFalse(Document(calls[0][0]).data['motionEnabled'])
            legacy.assert_not_called()
        with patch.object(playground.st, 'iframe', None, create=True), patch.object(playground.components, 'html') as legacy:
            playground.render_playground(product(1), 'ko', True)
            self.assertTrue(legacy.call_args.kwargs['scrolling'])
            self.assertGreaterEqual(legacy.call_args.kwargs['height'], 600)

    def test_old_iframe_alias_without_alt_uses_the_legacy_renderer(self):
        # Some supported releases expose st.iframe as an older alias. Its mere
        # presence does not establish support for alt or automatic content height.
        def old_frame(src, *, width=None, height=None):
            raise AssertionError('The old iframe signature must not be invoked')
        with patch.object(playground.st, 'iframe', old_frame, create=True), patch.object(playground.components, 'html') as legacy:
            playground.render_playground(product(1), 'ko', True)
            legacy.assert_called_once()
            self.assertTrue(legacy.call_args.kwargs['scrolling'])
            self.assertIsInstance(legacy.call_args.kwargs['height'], int)
            self.assertTrue(Document(legacy.call_args.args[0]).data['motionEnabled'])


@skipUnless(shutil.which('node'), 'Node is needed to execute the actual vanilla-JS interactions')
class PlaygroundInteractionTests(TestCase):
    def test_role_hero_is_brief_and_full_explanation_opens_without_losing_amount_basis(self):
        source = product(1)
        source['ingredients'][0]['name'] = {'ko': '메트포르민염산염', 'en': 'METFORMIN HYDROCHLORIDE'}
        html = playground.build_playground_html(source, 'en')
        row = Document(html).data['ingredients'][0]
        brief, mechanism = row['brief'], row['mechanism']
        compact, expanded = execute(html, [{'disclosure': 0}])
        self.assertIn(mechanism['title'], compact['detailVisible'])
        self.assertIn(mechanism['summary'], compact['detailVisible'])
        self.assertNotIn(brief['text'], compact['detailVisible'])
        self.assertNotIn('General ingredient education', compact['detailVisible'])
        self.assertIn('25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', compact['detailVisible'])
        self.assertIn(brief['text'], expanded['detailVisible'])
        self.assertIn('General ingredient education', expanded['detailVisible'])
        self.assertIn('The full original statement, with its conditions.', compact['detail'])
        self.assertLess(len(compact['detailVisible']), len(expanded['detailVisible']))

    def test_unpublished_amount_is_shown_once_and_icon_controls_keep_full_accessible_names(self):
        source = product(1)
        source['ingredients'][0].update(kind='excipient', amount=None, amountStatus='not-published')
        html = playground.build_playground_html(source, 'en')
        snapshot = execute(html)[0]
        self.assertEqual(snapshot['detailVisible'].count('Amount not published'), 1)
        self.assertIn('Inactive ingredient', snapshot['detailVisible'])
        self.assertIn("setAttribute('aria-label'", Document(html).program)
        self.assertIn('Concept art', Document(html).program)

    def test_first_active_picture_precedes_the_optional_full_ingredient_list(self):
        source = product(8)
        source['ingredients'][0]['kind'] = 'excipient'
        source['ingredients'][6]['kind'] = 'active'
        html = playground.build_playground_html(source, 'en')
        self.assertLess(html.index('id="ingredient-detail"'), html.index('id="ingredient-selector"'))
        initial, opened, chosen = execute(html, [{'selector': True}, {'select': 1}])
        self.assertEqual(initial['selected'], [6])
        self.assertEqual(initial['indices'], [6, 7])
        self.assertFalse(initial['selectorOpen'])
        self.assertTrue(opened['selectorOpen'])
        self.assertEqual(chosen['selected'], [7])
        self.assertFalse(chosen['selectorOpen'])

    def test_generated_pngs_explain_roles_without_claiming_a_real_product_structure(self):
        doc = Document(playground.build_playground_html(product(2), 'en'))
        self.assertEqual(doc.data['ingredients'][0]['asset'], 'role-active-v1.png')
        self.assertEqual(doc.data['ingredients'][1]['asset'], 'role-excipient-v1.png')
        self.assertTrue(all(value.startswith('data:image/png;base64,') for value in doc.data['artwork'].values()))
        self.assertIn('not the actual product or dosage form', doc.program)
        self.assertNotIn('molecular structure or ingredient ratios', execute(playground.build_playground_html(product(1), 'en'))[0]['detailVisible'])

    def test_select_keyboard_paging_and_shuffle_reveal_only_the_original_records(self):
        html = playground.build_playground_html(product(), 'en')
        snapshots = execute(html, [{'key': 'ArrowRight'}, {'key': 'End'}, 'next', 'previous', 'shuffle'])
        self.assertEqual(snapshots[0]['indices'], list(range(6)))
        self.assertEqual(snapshots[0]['selected'], [0])
        self.assertIn('25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', snapshots[0]['detail'])
        self.assertIn('The full original statement, with its conditions.', snapshots[0]['detail'])
        self.assertEqual(snapshots[1]['selected'], [1])
        self.assertEqual(snapshots[1]['focus'], '1')
        self.assertIn('Amount not published', snapshots[1]['detail'])
        self.assertNotIn('25 mg', snapshots[1]['detail'])
        self.assertEqual(snapshots[2]['selected'], [5])
        self.assertEqual(snapshots[3]['indices'], [6])
        self.assertEqual(snapshots[3]['selected'], [6])
        self.assertTrue(snapshots[3]['nextDisabled'])
        self.assertEqual(sorted(snapshots[5]['indices']), list(range(6)))
        self.assertEqual(snapshots[5]['selected'], [0])
        self.assertIn('Original ingredient records are unchanged.', snapshots[5]['announcement'])
        self.assertTrue(all(link['rel'] == 'noopener noreferrer' and link['target'] == '_blank' for link in snapshots[0]['links']))

    def test_vertical_keyboard_navigation_matches_two_column_mobile_and_three_column_desktop(self):
        html = playground.build_playground_html(product(6), 'en')
        desktop = execute(html, [{'key': 'ArrowDown'}, {'index': 3, 'key': 'ArrowUp'}])
        mobile = execute(html, [{'key': 'ArrowDown'}, {'index': 2, 'key': 'ArrowUp'}], narrow=True)
        self.assertEqual(desktop[1]['selected'], [3])
        self.assertEqual(desktop[1]['focus'], '3')
        self.assertEqual(mobile[1]['selected'], [2])
        self.assertEqual(mobile[1]['focus'], '2')
        self.assertEqual(desktop[2]['selected'], [0])
        self.assertEqual(mobile[2]['selected'], [0])

    def test_pause_resume_and_os_changes_respect_both_user_and_app_settings(self):
        html = playground.build_playground_html(product(1), 'en', True)
        snapshots = execute(html, ['motion', {'reduce': True}, {'reduce': False}, 'motion'])
        self.assertTrue(snapshots[0]['playing'])
        self.assertFalse(snapshots[1]['playing'])
        self.assertIn('paused', snapshots[1]['reason'])
        self.assertTrue(snapshots[2]['motionDisabled'])
        self.assertIn('reduced-motion', snapshots[2]['reason'])
        self.assertFalse(snapshots[3]['playing'])
        self.assertTrue(snapshots[4]['playing'])
        reduced = execute(html, reduced=True)[0]
        self.assertFalse(reduced['playing'])
        self.assertTrue(reduced['motionDisabled'])
        disabled = execute(playground.build_playground_html(product(1), 'en', False), [{'reduce': False}, 'motion'])
        self.assertTrue(all(not item['playing'] and item['motionDisabled'] for item in disabled))
        self.assertIn('turned off in the app', disabled[0]['reason'])

    def test_source_markup_is_displayed_as_text_and_empty_records_do_not_animate(self):
        source = product(1)
        hostile = '<img src=x onerror="alert(1)"></script>'
        source['ingredients'][0]['name']['en'] = hostile
        snapshot = execute(playground.build_playground_html(source, 'en'))[0]
        self.assertIn(hostile, snapshot['detail'])
        self.assertIn(hostile, snapshot['labels'][0])
        empty = execute(playground.build_playground_html(product(0), 'en'))[0]
        self.assertFalse(empty['playing'])
        self.assertTrue(empty['motionDisabled'])
        self.assertTrue(empty['shuffleDisabled'])
        self.assertIn('No verified ingredients', empty['detail'])

    def test_embedded_javascript_passes_node_syntax_check(self):
        program = Document(playground.build_playground_html(product())).program
        result = subprocess.run(['node', '--check'], input=program, text=True, capture_output=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
