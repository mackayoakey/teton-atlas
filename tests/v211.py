import json, sys, time
sys.path.insert(0,'/home/claude/test')
import mock; mock.serve()
import two_helpers as H
from playwright.sync_api import sync_playwright
atlas=H.atlas
L='/home/claude/libs/node_modules/'
LIBS=[('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js',L+'maplibre-gl/dist/maplibre-gl.js','application/javascript'),('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css',L+'maplibre-gl/dist/maplibre-gl.css','text/css'),('https://unpkg.com/maplibre-contour@0.1.1/dist/index.min.js',L+'maplibre-contour/dist/index.min.js','application/javascript'),('https://unpkg.com/pmtiles@3.2.1/dist/pmtiles.js',L+'pmtiles/dist/pmtiles.js','application/javascript')]
# Mock Overpass: for any query, two trails meeting at a junction near the Palisades, inside the requested box if it overlaps
JX,JY=-111.205,43.395
def ways_in(s,w,n,e):
    out=[]
    trails=[(9001,[(JX,JY),(JX-0.01,JY+0.008),(JX-0.02,JY+0.016)],'NW Trail'),(9002,[(JX,JY),(JX+0.012,JY+0.01),(JX+0.024,JY+0.02)],'NE Trail'),(9003,[(JX,JY),(JX-0.008,JY-0.012)],'SW Trail')]
    for i,pts,nm in trails:
        if any(s<=y<=n and w<=x<=e for x,y in pts): out.append({'type':'way','id':i,'tags':{'highway':'path','name':nm},'geometry':[{'lat':y,'lon':x} for x,y in pts]})
    SX,SY=-114.95,44.05
    roads=[(9101,[(SX,SY),(SX,SY+0.06),(SX,SY+0.1)],'Hell Roaring Creek Road'),(9102,[(SX+0.1,SY),(SX+0.1,SY+0.06),(SX+0.1,SY+0.1)],'Lower Road'),
           (9103,[(SX,SY+0.1),(SX+0.03,SY+0.11),(SX+0.07,SY+0.11),(SX+0.1,SY+0.1)],'Connector Road')]
    for i,pts,nm in roads:
        if any(s<=y<=n and w<=x<=e for x,y in pts): out.append({'type':'way','id':i,'tags':{'highway':'unclassified','name':nm},'geometry':[{'lat':y,'lon':x} for x,y in pts]})
    # a far-away trail used for the "two loads at once" check
    if s<=45.05<=n and w<=-113.05<=e: out.append({'type':'way','id':9201,'tags':{'highway':'path','name':'Far Trail'},'geometry':[{'lat':45.05,'lon':-113.05},{'lat':45.06,'lon':-113.04}]})
    return out
FAIL_NEXT=[0]
OVQ=[]
import re
def overpass(route, req):
    q=req.post_data or ''; from urllib.parse import unquote_plus; q=unquote_plus(q)
    m=re.search(r'\(([-\d.]+),([-\d.]+),([-\d.]+),([-\d.]+)\)', q); s,w,n,e=map(float,m.groups()) if m else (0,0,0,0)
    if FAIL_NEXT[0]>0: FAIL_NEXT[0]-=1; return route.fulfill(status=429, body='busy', headers={'access-control-allow-origin':'*'})
    OVQ.append((s,w)); route.fulfill(status=200, body=json.dumps({'elements':ways_in(s,w,n,e)}), headers={'content-type':'application/json','access-control-allow-origin':'*'})
def dev(b, w=1300, h=900):
    ctx=b.new_context(viewport={'width':w,'height':h}); pg=ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    ctx.route('https://api.github.com/**', H.R.handle)
    for u in ['https://overpass-api.de/**','https://overpass.kumi.systems/**','https://maps.mail.ru/**']: ctx.route(u, overpass)
    for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
    seed={'savedAt':atlas['savedAt'],'data':atlas['data'],'refs':None}
    pre=f"localStorage.setItem('teton-atlas-v1', {json.dumps(json.dumps(seed))});localStorage.setItem('teton-auth-v1', JSON.stringify({{at:Date.now(),until:Date.now()+6048e5}}));localStorage.setItem('teton-device-v1', JSON.stringify({{id:'d',name:'d'}}));localStorage.setItem('teton-theme','dark');"
    ctx.add_init_script(f"if(!localStorage.getItem('__i')){{localStorage.clear();{pre}localStorage.setItem('__i','1');}}")
    pg.goto('http://127.0.0.1:8766/index.html')
    for _ in range(100):
        if pg.evaluate("typeof mapReady!=='undefined' && mapReady"): break
        pg.wait_for_timeout(200)
    pg.wait_for_timeout(1200); pg.errs=errs; return pg
ev=H.ev; chk=H.check
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b); logs=[]; A.on('console', lambda m: logs.append((m.text[:120], [str(a.json_value())[:200] if True else '' for a in m.args][:2])) if m.type=='error' and 'Failed to' not in m.text and 'CORS' not in m.text and 'fetch' not in m.text else None)
    t=ev(A,"(()=>{const t=data.tracks.find(t=>!t.planned&&t.approved!==false&&t.segments.some(s=>s.src==='approved')); return {id:t.id, pts:t.segments.find(s=>s.src==='approved').pts.slice(0,40).map(p=>[p[0],p[1]])}})()")
    # a trail lying along that hike, marked completed, so the map shows a blue completed trail with the hike on top
    A.evaluate("p => { data.osm={fetchedAt:1,features:[{id:'way/7777',kind:'trail',name:'Test Trail',hw:'path',coords:p}]}; data.visits['way/7777']=[{vid:'v1',status:'been',src:'log',date:'2026-06-12',note:''}]; indexFeatures(); updateSources(); }", t['pts'])
    mid=t['pts'][len(t['pts'])//2]; A.evaluate(f"map.jumpTo({{center:{mid}, zoom:15.5}})"); A.wait_for_timeout(1500)
    op=lambda id: ev(A,f"JSON.stringify(map.getPaintProperty('{id}','line-opacity'))")
    f0=ev(A,"JSON.stringify(map.getFilter('trail-line'))"); before={i:op(i) for i in ['trail-done','track-approved','track-garmin','track-approved-case']}
    A.screenshot(path='/home/claude/test/fade_before.png', clip={'x':420,'y':150,'width':700,'height':500})
    A.evaluate("startEditor('route')"); A.wait_for_timeout(800)
    chk('building: every trail shows in its own trail look underneath', ev(A,"JSON.stringify(map.getFilter('trail-line'))")=='true' and ev(A,"map.querySourceFeatures('trails').length")>=0)
    chk('building: completed trails only a faint blue tint (18%)', op('trail-done')=='0.18' and op('trail-done-case')=='0', (op('trail-done'),))
    chk('building: hike lines faint (20%)', op('track-approved')=='0.2' and op('track-garmin')=='0.2', (op('track-approved'),op('track-garmin')))
    print('DBG', ev(A,"[map.getLayoutProperty('trail-line','visibility'), JSON.stringify(map.getPaintProperty('trail-line','line-color')), JSON.stringify(map.getPaintProperty('trail-line','line-opacity')), map.queryRenderedFeatures({layers:['trail-line']}).length, map.queryRenderedFeatures({layers:['trail-done']}).length, JSON.stringify(map.getSource('trails')._data.features.map(f=>f.properties))]"))
    A.screenshot(path='/home/claude/test/fade_during.png', clip={'x':420,'y':150,'width':700,'height':500})
    A.evaluate("stopEditor(true); renderSide()"); A.wait_for_timeout(600)
    after={i:op(i) for i in before}
    chk('finish or cancel: everything exactly as before', ev(A,"JSON.stringify(map.getFilter('trail-line'))")==f0 and all((after[k] or '1')==(before[k] or '1') for k in before), (before,after))
    # editing a hike: that hike stays solid, others fade
    print('HED', A.evaluate(f"(()=>{{try{{startHed(findTrack('{t['id']}')); return [!!hed, hed&&hed.tid, isBuilding()]}}catch(e){{return e.stack.slice(0,400)}}}})()")); A.wait_for_timeout(600)
    e=json.loads(op('track-approved'))
    chk('editing a hike: that hike stays solid, the others fade', isinstance(e,list) and e[0]=='case' and e[1][2]==t['id'] and e[2]==1 and e[3]==0.2, e)
    A.evaluate("hed && (typeof stopHed==='function' ? stopHed() : (hed=null)); renderSide()"); A.wait_for_timeout(500)
    chk('...and restored after', (op('track-approved') or '1')==(before['track-approved'] or '1'))
    logs=[l for l in logs if 'Failed to fetch' not in str(l)]; chk('no map errors (filters accepted)', not logs, logs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
