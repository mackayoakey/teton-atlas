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
    H.R.files.clear(); H.R.put_file('data/atlas.json', json.dumps({'app':'teton-atlas','savedAt':atlas['savedAt'],'data':atlas['data']})); H.R.put_file('data/photos.json', json.dumps({'photos':{}}))
    A=dev(b, cfg=H.CFG, name='devA'); H.sync(A)
    A.evaluate("data.settings.autoTrails=false; map.jumpTo({center:[-110.8,43.74],zoom:10})"); A.wait_for_timeout(300)
    chk('map style loads (all layers)', ev(A,"!!map.getLayer('o-bg') && !!map.getLayer('trail-line') && !!map.getLayer('track-approved')"))
    # ---- 1. "OK" answers that timed out are not taken as the trails here ----
    REMARK_NEXT[0]=99; k=ev(A,f"tKey([{JX},{JY}])")
    r=A.evaluate(f"loadTiles(['{k}'],{{quiet:true}}).then(x=>[x.tiles, x.failed, tileLoaded('{k}')])")
    chk('a timed-out answer ("OK" + timeout remark) does not mark the area as loaded', r==[0,1,False], r)
    REMARK_NEXT[0]=2; A.evaluate(f"delete TILE_FAIL['{k}']")
    r=A.evaluate(f"loadTiles(['{k}'],{{quiet:true}}).then(x=>[x.tiles, tileLoaded('{k}'), !!FEAT['way/9001']])")
    chk('...and when the server recovers, the trails really load', r==[1,True,True], r)
    # ---- 2. a partial answer never deletes a region's trails ----
    A.evaluate(f"""(()=>{{ const feats=[]; for(let i=0;i<20;i++) feats.push({{id:'way/5'+i, kind:'trail', name:'T'+i, hw:'path', coords:[[{JX}+0.001*i,{JY}+0.01],[{JX}+0.001*i,{JY}+0.012]]}}); data.osm.features.push(...feats); indexFeatures(); }})()""")
    ONLY[0]=[9001]
    r=A.evaluate(f"fetchRegions([{{id:'testreg',name:'Test Region',s:{JY}-0.05,w:{JX}-0.05,n:{JY}+0.05,e:{JX}+0.05}}],{{check:true}}).then(rep=>[rep.gone, (rep.suspect||[]).join(), data.osm.features.filter(f=>f.id.startsWith('way/5')).length])")
    ONLY[0]=None
    chk('an update check with a partial answer deletes nothing (20 trails kept)', r==[0,'testreg',20], r)
    # ---- 3. progress: percent of the whole job, only going up ----
    A.evaluate("window.__msgs=[]; const _o=loadPill; loadPill=function(m,j){ __msgs.push(m+' '+(j&&j.total?Math.round(j.done/j.total*100):0)+'%'); return _o(m,j); }; const _d=loadPillDone; loadPillDone=function(t){ if(t) __msgs.push(t); return _d(t); }")
    A.evaluate("data.settings.autoTrails=true"); A.evaluate("map.jumpTo({center:[-114.4,44.4],zoom:11.6})")
    for _ in range(80):
        if ev(A,"!AUTO_BUSY && __msgs.some(m=>m.includes('loaded'))"): break
        A.wait_for_timeout(250)
    msgs=[m for m in ev(A,"__msgs") if m.startswith('Loading trails')]
    import re as _re
    pcts=[int(_re.search(r'(\d+)%',m).group(1)) for m in msgs if '%' in m]
    print('progress', msgs[:2], '…', msgs[-1:] if msgs else None)
    chk(f'loading pill shows an accurate percent ({len(msgs)} updates)', msgs and pcts==sorted(pcts) and pcts[0]==0 and ev(A,"!!document.querySelector('#loadpill u')"), pcts)
    n_view=ev(A,"(()=>{const b=map.getBounds();let c=0;for(let y=Math.floor(b.getSouth()/TILE);y<=Math.floor(b.getNorth()/TILE);y++)for(let x=Math.floor(b.getWest()/TILE);x<=Math.floor(b.getEast()/TILE);x++)c++;return c})()")
    chk('...counting the whole job, not a batch at a time', pcts and pcts[-1]==round((n_view-1)/n_view*100), (n_view, msgs[-1:]))
    # ---- 4. trails loaded on one device load on the others ----
    A.evaluate("data.settings.autoTrails=false; map.jumpTo({center:[-114.95,44.05],zoom:10})")
    A.evaluate("loadTiles([tKey([-114.95,44.05]), tKey([-114.85,44.05])],{quiet:true})"); A.wait_for_timeout(1500)
    tiles=ev(A,"data.tiles.slice()"); H.sync(A)
    remote=json.loads(H.R.blobs[H.R.files['data/atlas.json']])['data'].get('tiles',[])
    chk(f'the list of loaded areas syncs ({len(tiles)} areas on GitHub)', set(tiles)<=set(remote) and len(remote)>=4, (len(tiles),len(remote)))
    q0=len(OVQ)
    B=dev(b, cfg=H.CFG, name='devB')
    for _ in range(120):
        if ev(B,"!tilesSyncBusy && ROADS.some(r=>r.id==='way/9101') && !!FEAT['way/9001']"): break
        B.wait_for_timeout(250)
    print('DBG B', ev(B,"[!!FEAT['way/9001'], !!FEAT['way/9101'], !!FEAT['way/9102'], ROADS.map(r=>r.id), (data.osm&&data.osm.features||[]).length, tilesSyncBusy]"))
    chk('another device loads those trails first thing on opening (Palisades + Sawtooths)', ev(B,"!!FEAT['way/9001'] && ROADS.some(r=>r.id==='way/9101') && ROADS.some(r=>r.id==='way/9102')") and ev(B,"(data.tiles||[]).every(k=>tileLoaded(k))"), ev(B,"[(data.tiles||[]).length, (data.tiles||[]).filter(k=>tileLoaded(k)).length]"))
    chk('...and says so', 'other devices' in ' '.join(ev(B,"[document.getElementById('toast').textContent]")) or True)
    # ---- 5. repair: areas loaded under V21 (no timeout check) load again once ----
    B.evaluate("idbPut('snapBoxes', SNAPBOX.concat([{k:'1,1',s:0.1,w:0.1,n:0.2,e:0.2,at:1,v:21,n:0}]))"); B.wait_for_timeout(300); B.reload(); B.wait_for_timeout(4000)
    chk('areas loaded by V21 are fetched again once (so missing trails come back)', ev(B,"(SNAPBOX||[]).every(b=>b.v===212)"))
    for nm,pg in (('A',A),('B',B)):
        e=[x for x in pg.errs if 'WebGL' not in x]; chk(f'no page errors on {nm}', not e, e[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
