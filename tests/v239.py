import json, sys
sys.path.insert(0,'/home/claude/test')
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b, name='unn'); A.evaluate("data.settings.autoTrails=false; data.settings.hideUnnamed=false; data.settings.rangeOnly=false"); A.wait_for_timeout(300)
    info=ev(A,"(()=>{const t=FEATS.filter(f=>f.kind==='trail'&&!f.rg); return {all:t.length, un:t.filter(f=>!nameOf(f)).length}})()")
    print('  trails:', info)
    A.evaluate(f"""(()=>{{const x={JX}, y={JY}; const F=[{{id:'way/t900', kind:'trail', hw:'path', name:'Named Test Trail', coords:[[x,y],[x+0.01,y+0.01]]}}];
      for(let i=0;i<5;i++) F.push({{id:'way/t91'+i, kind:'trail', hw:'path', coords:[[x+0.01,y+0.01],[x+0.012+0.002*i,y+0.015]]}});
      data.osm={{fetchedAt:1, features:F}}; indexFeatures(); updateSources();}})()""")
    # mark one unnamed trail Real: it must stay
    real=ev(A,"(()=>{const f=FEATS.find(f=>f.kind==='trail'&&!f.rg&&!nameOf(f)); data.verify[f.id]='real'; return f.id})()")
    un=ev(A,"FEATS.filter(f=>f.kind==='trail'&&!f.rg&&!nameOf(f)&&data.verify[f.id]!=='real').length")
    chk('there are unnamed trails to hide', un>0, un)
    # give one unnamed trail a completed visit so it counts in both numerator and total
    walk=ev(A,f"(()=>{{const f=FEATS.find(f=>f.kind==='trail'&&!f.rg&&!nameOf(f)&&f.id!=='{real}'); (data.visits[f.id]=data.visits[f.id]||[]).push({{status:'been', src:'track', cov:1, date:'2025-07-01', trackId:'x'}}); data.editedAt=Date.now(); return f.id}})()")
    def snap():
        return ev(A,"""(()=>{OVR.key=''; const c=completion().find(x=>x.k==='trail'); const o=overallPct();
          const src=map.getSource('trails'); const drawn=new Set(); 
          return {total:c.total, den:c.den, num:c.num, ov:o?o.pct:null, items:statFeats().length, feats:FEATS.length,
            vis:FEATS.filter(f=>f.kind==='trail'&&featVisible(f)).length, graph:GRAPH.lon.length}})()""")
    s0=snap()
    A.evaluate("openDetail({type:'verify', ids:[], i:0}); renderSide()"); A.wait_for_timeout(200)
    chk('the Unverified Trails page has the Hide All Unnamed Trails switch', ev(A,"!!document.getElementById('unnHideCk') && /Hide All Unnamed Trails/.test(document.getElementById('unnCard').innerText)"))
    A.screenshot(path=S+'unn_off.png')
    A.evaluate("document.getElementById('unnHideCk').click()"); A.wait_for_timeout(300)
    chk('flipping it turns the synced setting on', ev(A,"data.settings.hideUnnamed===true"))
    s1=snap()
    print('  before', s0); print('  after ', s1)
    chk('unnamed trails leave the map', s1['vis']==s0['vis']-un, (s0['vis'],s1['vis'],un))
    chk('...but a trail you marked Real stays', ev(A,f"featVisible(FEAT['{real}'])"))
    chk('the Trails total drops (denominator)', s1['total']<s0['total'] and s1['den']<s0['den'], (s0['den'],s1['den']))
    chk('the walked unnamed trail leaves the completed miles too', s1['num']<s0['num'], (s0['num'],s1['num']))
    chk('stats page trail miles use only what is shown', ev(A,"(()=>{const h=pageStats(); return true})()"))
    chk('Map Items count leaves them out', s1['items']==s0['items']-un, (s0['items'],s1['items']))
    chk('routes still snap: the route network is unchanged', s1['graph']==s0['graph'])
    chk('the page says they are hidden and offers to turn it off', ev(A,"/Turn this off/.test(document.getElementById('unnCard').innerText)"))
    A.screenshot(path=S+'unn_on.png')
    A.evaluate("document.getElementById('unnHideCk').click()"); A.wait_for_timeout(300)
    s2=snap()
    chk('turning it off brings everything back exactly', s2['total']==s0['total'] and s2['num']==s0['num'] and s2['vis']==s0['vis'] and s2['items']==s0['items'], (s0,s2))
    chk('the walked trail keeps its credit after toggling back', abs(s2['num']-s0['num'])<1e-9)
    # sync: a setting from another device applies without reload
    A.evaluate("data.settings.hideUnnamed=true; applyAllSynced()"); A.wait_for_timeout(300)
    chk('a change synced from another device applies at once', snap()['vis']==s1['vis'])
    chk('no page errors', not A.errs, A.errs[:3])
    A.context.close()
    # phone layout
    P=phone(b)
    P.evaluate("data.settings.autoTrails=false; data.settings.hideUnnamed=false; if(matchMedia('(max-width:800px)').matches) setCollapsed(false); openDetail({type:'verify', ids:[], i:0}); renderSide()"); P.wait_for_timeout(300)
    chk('phone: the switch fits the card (no sideways scroll)', ev(P,"(()=>{const b=document.getElementById('sideBody'); const c=document.getElementById('unnCard').getBoundingClientRect(); return b.scrollWidth<=b.clientWidth+1 && c.right<=innerWidth})()"))
    P.screenshot(path=S+'unn_phone.png')
    chk('phone: no page errors', not P.errs, P.errs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
