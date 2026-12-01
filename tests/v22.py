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
FAIL_NEXT=[0]; REMARK_NEXT=[0]; ONLY=[None]
OVQ=[]
import re
def overpass(route, req):
    q=req.post_data or ''; from urllib.parse import unquote_plus; q=unquote_plus(q)
    m=re.search(r'\(([-\d.]+),([-\d.]+),([-\d.]+),([-\d.]+)\)', q); s,w,n,e=map(float,m.groups()) if m else (0,0,0,0)
    if FAIL_NEXT[0]>0: FAIL_NEXT[0]-=1; return route.fulfill(status=429, body='busy', headers={'access-control-allow-origin':'*'})
    if REMARK_NEXT[0]>0: REMARK_NEXT[0]-=1; return route.fulfill(status=200, body=json.dumps({'remark':'runtime error: Query timed out in "query" at line 1 after 25 seconds.','elements':[]}), headers={'content-type':'application/json','access-control-allow-origin':'*'})
    OVQ.append((s,w)); els=ways_in(s,w,n,e)
    if ONLY[0] is not None: els=[x for x in els if x['id'] in ONLY[0]]
    route.fulfill(status=200, body=json.dumps({'elements':els}), headers={'content-type':'application/json','access-control-allow-origin':'*'})
def dev(b, w=1300, h=900, cfg=None, name='d'):
    ctx=b.new_context(viewport={'width':w,'height':h}); pg=ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    ctx.route('https://api.github.com/**', H.R.handle)
    for u in ['https://overpass-api.de/**','https://overpass.kumi.systems/**','https://maps.mail.ru/**']: ctx.route(u, overpass)
    for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
    seed={'savedAt':atlas['savedAt'],'data':atlas['data'],'refs':None}
    pre=f"localStorage.setItem('teton-atlas-v1', {json.dumps(json.dumps(seed))});localStorage.setItem('teton-auth-v1', JSON.stringify({{at:Date.now(),until:Date.now()+6048e5}}));localStorage.setItem('teton-device-v1', JSON.stringify({{id:'{name}',name:'{name}'}}));"+(f"localStorage.setItem('teton-sync-v1', {json.dumps(json.dumps(cfg))});" if cfg else "")+f"localStorage.setItem('teton-theme','dark');"
    ctx.add_init_script(f"if(!localStorage.getItem('__i')){{localStorage.clear();{pre}localStorage.setItem('__i','1');}}")
    pg.goto('http://127.0.0.1:8766/index.html')
    for _ in range(100):
        if pg.evaluate("typeof mapReady!=='undefined' && mapReady"): break
        pg.wait_for_timeout(200)
    pg.wait_for_timeout(1200); pg.errs=errs; return pg
ev=H.ev; chk=H.check
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b); A.evaluate("data.settings.autoTrails=false")
    # a long trail in the Tetons to route along
    A.evaluate("""(()=>{ const c=[]; for(let i=0;i<=60;i++) c.push([+(-110.85+i*0.001).toFixed(6), +(43.70+Math.sin(i/8)*0.002+i*0.0005).toFixed(6)]);
      data.osm={fetchedAt:1,features:[{id:'way/8000',kind:'trail',name:'Long Trail',hw:'path',coords:c}]}; indexFeatures(); updateSources(); window.__c=c; })()""")
    A.evaluate("map.jumpTo({center:[-110.82,43.715],zoom:14.2})"); A.wait_for_timeout(800)
    A.evaluate("startEditor('route'); setEdSnap(true); addPoint(__c[0]); addPoint(__c[30]); addPoint(__c[60]);"); A.wait_for_timeout(600)
    L=lambda: ev(A,"Math.round(lineLen(editorLine()))")
    len0=L(); chk('route follows the trail', ev(A,"editor.legs.every(l=>l&&!l.off)") and len0>3000, len0)
    # ---- 1. point menu ----
    A.evaluate("editor.markers[1].getElement().click()"); A.wait_for_timeout(300)
    menu=ev(A,"[...document.querySelectorAll('.wpmenu [data-a]')].map(b=>b.innerText.trim())")
    chk('clicking a point: Route From Here / Make Campsite Here / Delete Point', menu==['↪ Route From Here','⛺ Make Campsite Here','🗑 Delete Point'], menu)
    A.screenshot(path='/home/claude/test/wp_menu.png', clip={'x':420,'y':150,'width':700,'height':500})
    A.evaluate("document.querySelector('.maplibregl-popup') && document.querySelector('.maplibregl-popup').remove()")
    A.evaluate("editor.markers[2].getElement().click()"); A.wait_for_timeout(200)
    chk('the last point has no Route From Here', 'Route From Here' not in ' '.join(ev(A,"[...document.querySelectorAll('.wpmenu [data-a]')].map(b=>b.innerText)")))
    A.evaluate("document.querySelectorAll('.maplibregl-popup').forEach(p=>p.remove())")
    # ---- 2. Route From Here ----
    A.evaluate("editor.markers[0].getElement().click()"); A.wait_for_timeout(200); A.evaluate("document.querySelector('.wpmenu [data-a=from]').click()"); A.wait_for_timeout(200)
    A.evaluate("addPoint(__c[10]); addPoint(__c[20])"); A.wait_for_timeout(300)
    order=ev(A,"editor.wps.map(w=>__c.findIndex(c=>Math.abs(c[0]-w.c[0])<1e-5&&Math.abs(c[1]-w.c[1])<1e-5))")
    chk('Route From Here: new points go in right after that point, in order', order==[0,10,20,30,60], order)
    chk('...with a Done bar, and Done goes back to adding at the end', ev(A,"!!document.querySelector('[data-act=fromDone]')"))
    A.evaluate("document.querySelector('[data-act=fromDone]').click()"); A.wait_for_timeout(200); chk('...(Done)', ev(A,"editor.insertAt==null"))
    len1=L()
    # ---- 3. Point | Campsite switch; campsite on the closest spot of the route ----
    tb=ev(A,"[...document.querySelectorAll('#toolbar .tbseg [data-tb], #toolbar .tbseg button')].map(b=>b.innerText.replace(/\\s+/g,' ').trim())")
    chk('bottom bar has a Point | Campsite switch', any('Point' in x for x in tb) and any('Campsite' in x for x in tb), tb)
    A.evaluate("tbAction('camp')"); A.wait_for_timeout(200)
    off=ev(A,"[__c[45][0]+0.0006, __c[45][1]-0.0004]")   # a click ~60 m off the trail
    A.evaluate(f"map.fire('click', {{lngLat: {{lng:{off[0]}, lat:{off[1]}}}, point: map.project({off}), originalEvent: {{}} }})"); A.wait_for_timeout(500)
    camp=ev(A,"(()=>{const i=editor.wps.findIndex(w=>w.brk); return [i, editor.wps[i]&&editor.wps[i].onRoute, editor.wps.length, editor.legs.length, editorDays(editor).length]})()")
    chk('Campsite mode: the click goes on the closest spot of the route (it splits the day)', camp[0]>0 and camp[1] and camp[3]==camp[2]-1 and camp[4]==2, camp)
    chk('...and the route itself does not change', abs(L()-len1)<=2, (len1, L()))
    cpos=ev(A,"editor.wps.find(w=>w.brk).c"); near=ev(A,f"(()=>{{const n=nearestOnRoute({off}); return [n.P, Math.round(n.d)]}})()")
    chk('...exactly at the nearest spot', abs(cpos[0]-near[0][0])<1e-5 and abs(cpos[1]-near[0][1])<1e-5, (cpos,near))
    A.evaluate("redrawEditor()"); A.wait_for_timeout(700)
    # ---- chart: days ----
    nbr=ev(A,"routeBreaks({wps:editor.wps, legs:editor.legs.filter(Boolean)}).length")
    A.evaluate("""(()=>{ const fake={wps:editor.wps, legs:editor.legs.filter(Boolean)}, line=editorLine(), tot=lineLen(line); const prof=[]; for(let i=0;i<=200;i++) prof.push({d:tot*i/200, e:2000+400*Math.sin(i/30)}); editor.prof=prof; const box=document.getElementById('edProfile'); if(box) box.innerHTML=editorStatsHTML(); })()"""); A.wait_for_timeout(200)
    print('chart breaks', nbr)
    days=ev(A,"[...document.querySelectorAll('#edProfile .chdays b')].map(b=>b.innerText)"); tents=ev(A,"document.querySelectorAll('#edProfile .chdays i').length"); bands=ev(A,"document.querySelectorAll('#edProfile svg rect').length")
    chk('elevation chart: Day 1 / Day 2 labels, a ⛺ where the day ends, a band per day', days==['Day 1','Day 2'] and tents==1 and bands==2, (days,tents,bands))
    A.evaluate("document.querySelector('#edProfile').scrollIntoView()"); A.wait_for_timeout(200)
    A.screenshot(path='/home/claude/test/chart_days.png', clip={'x':0,'y':0,'width':420,'height':900})
    A.screenshot(path='/home/claude/test/camp_map.png', clip={'x':420,'y':150,'width':700,'height':500})
    # ---- 2b. drag the campsite: it flows to the new closest spot ----
    A.evaluate("(editor.camps=editor.camps||[])[editor.wps.findIndex(w=>w.brk)]='Lake Camp'")
    tgt=ev(A,"[__c[52][0]-0.0005, __c[52][1]+0.0004]")
    A.evaluate(f"moveCamp(editor.wps.findIndex(w=>w.brk), {tgt})"); A.wait_for_timeout(300)
    i2=ev(A,"editor.wps.findIndex(w=>w.brk)"); c2=ev(A,f"editor.wps[{i2}].c"); n2=ev(A,f"(()=>{{const w=editor.wps.splice({i2},1)[0]; const n=null; editor.wps.splice({i2},0,w); return 0}})()")
    chk('dragging the campsite moves it along the route to the new closest spot', abs(c2[0]-tgt[0])<0.0012 and ev(A,"editor.wps.filter(w=>w.brk).length")==1 and abs(L()-len1)<=2, (c2,tgt,L(),len1))
    chk('...keeping its name, still two days', ev(A,"editor.camps[editor.wps.findIndex(w=>w.brk)]")=='Lake Camp' and ev(A,"editorDays(editor).length")==2)
    # live slide while dragging
    chk('...and slides along the route while you drag', ev(A,"(()=>{const i=editor.wps.findIndex(w=>w.brk), m=editor.markers[i]; m.setLngLat([__c[40][0]+0.003, __c[40][1]+0.003]); m.fire('drag'); const p=m.getLngLat(), n=nearestOnRoute([p.lng,p.lat]); return n.d<1})()"))
    # ---- remove the campsite from its menu: route unchanged ----
    A.evaluate("editor.markers[editor.wps.findIndex(w=>w.brk)].getElement().click()"); A.wait_for_timeout(200)
    chk('a campsite\'s menu offers Remove Campsite', 'Remove Campsite' in ' '.join(ev(A,"[...document.querySelectorAll('.wpmenu [data-a]')].map(b=>b.innerText)")))
    A.evaluate("document.querySelector('.wpmenu [data-a=brk]').click()"); A.wait_for_timeout(300)
    chk('Remove Campsite: one day again, route unchanged', ev(A,"editor.wps.filter(w=>w.brk).length")==0 and abs(L()-len1)<=2 and ev(A,"editorDays(editor).length")==1)
    # ---- campsite at the end, then just click on for the next day ----
    A.evaluate("tbAction('camp')"); endx=ev(A,"[__c[60][0]+0.0001, __c[60][1]]")
    A.evaluate(f"map.fire('click', {{lngLat: {{lng:{endx[0]}, lat:{endx[1]}}}, point: map.project({endx}), originalEvent: {{}} }})"); A.wait_for_timeout(300)
    chk('a campsite at the end of the route', ev(A,"editor.wps[editor.wps.length-1].brk && editor.awaitDay"))
    A.evaluate("tbAction('ptmode')"); n0=ev(A,"editor.wps.length")
    nx=ev(A,"[__c[60][0]+0.004, __c[60][1]+0.002]")
    A.evaluate(f"map.fire('click', {{lngLat: {{lng:{nx[0]}, lat:{nx[1]}}}, point: map.project({nx}), originalEvent: {{}} }})"); A.wait_for_timeout(300)
    chk('Point mode: click on and the next day starts (no Add Day needed)', ev(A,"editor.wps.length")==n0+1 and ev(A,"!editor.awaitDay") and ev(A,"editorDays(editor).length")==2)
    # ---- delete a point ----
    n1=ev(A,"editor.wps.length"); A.evaluate("editor.markers[1].getElement().click()"); A.wait_for_timeout(200); A.evaluate("document.querySelector('.wpmenu [data-a=del]').click()"); A.wait_for_timeout(300)
    chk('Delete Point', ev(A,"editor.wps.length")==n1-1)
    # ---- save keeps the days ----
    A.evaluate("tbAction('save')"); A.wait_for_timeout(800)
    r=ev(A,"(()=>{const r=data.routes[data.routes.length-1]; return [r.wps.filter(w=>w.brk).length, routeBreaks(r).length]})()")
    chk('saved route keeps its campsite and day break', r[0]>=1 and r[1]==1, r)
    e=[x for x in A.errs if 'WebGL' not in x]; chk('no page errors', not e, e[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
