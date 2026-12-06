"""Conservative recovery from the selected DailyMed label's Drug Facts."""
import re
from decimal import Decimal

BASIS = re.compile(r'active ingredients?\s*\(in each\s+(tablet|caplet|capsule|packet|softgel|lozenge|[1-9][0-9]*(?:\.[0-9]+)?\s*mL)\)',re.I)
IDENTIFIER = r'[A-Za-z0-9][A-Za-z0-9 -]{1,100}'
AMOUNT = r'[0-9]{1,6}(?:\.[0-9]{1,6})?'

def norm(s):
    return ' '.join(s.casefold().split())

def recover(record):
    """Require one product, unique Drug Facts panel, exact ACTIB names, explicit basis.
    Structured strength is never overwritten; a conflicting row aborts fallback.
    """
    if len(record['products']) != 1:
        return
    panels = [s for s in record['sections'] if s.get('code') == '55106-9']
    if len(panels) != 1:
        return
    panel = panels[0]
    unit = BASIS.fullmatch(panel.get('title','').strip())
    if not unit:
        return
    basis=unit[1]
    p=record['products'][0]
    form=p['form'].upper()
    expected={'tablet':'TABLET','caplet':'TABLET','capsule':'CAPSULE','packet':'POWDER','softgel':'CAPSULE','lozenge':'LOZENGE'}
    if basis.lower().endswith('ml') and ('SOLUTION' not in form and 'SUSPENSION' not in form):
        return
    if basis.lower() in expected and expected[basis.lower()] not in form:
        return
    active=[i for i in p['ingredients'] if i['active']]
    if not active or any(i['class_code'] != 'ACTIB' or not re.fullmatch(IDENTIFIER,i['name']) for i in active):
        return
    if len({norm(i['name']) for i in active}) != len(active):
        return
    names='|'.join(re.escape(i['name']) for i in sorted(active,key=lambda i:-len(i['name'])))
    # Narrow text only: each active on one repeated name + amount + unit pattern.
    # Ambiguous text, annotated rows, more than one panel, and unexpected trailing values fail closed.
    row=re.compile(fr'(?P<name>{names})\s+(?P<value>{AMOUNT})\s+(?P<unit>mcg|mg|g)(?![A-Za-z])',re.I)
    remaining=' '.join(panel.get('text','').split())
    pairs={}
    while remaining:
        match=row.match(remaining)
        if not match or norm(match['name']) in pairs or not Decimal(match['value']):
            return
        pairs[norm(match['name'])]=(match['value'],match['unit'].lower())
        remaining=remaining[match.end():].lstrip(' •▪■;')
    if len(pairs) != len(active):
        return
    dv,du=(basis.split()[0],'mL') if basis.lower().endswith('ml') else ('1','1')
    new=[]
    for i in active:
        nv,nu=pairs[norm(i['name'])]
        q={'numerator':{'value':nv,'unit':nu},'denominator':{'value':dv,'unit':du}}
        has=[bool(qpart.get(field)) for qpart in i['quantity'].values() for field in ('value','unit')]
        if all(has):
            for key in ('numerator','denominator'):
                cur,want=i['quantity'][key],q[key]
                if cur['unit'] != want['unit'] or not re.fullmatch(AMOUNT,cur['value']) or Decimal(cur['value']) != Decimal(want['value']):
                    return
        elif not any(has):
            new.append((i,q))
        # Partial structured quantities are left untouched.
    for i,q in new:
        i['quantity']=q
        i['quantity_origin']={'code':'55106-9','title':panel['title'],'id':panel.get('id','')}
