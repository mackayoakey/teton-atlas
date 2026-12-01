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
    A=dev(b)
    # feature data so autoload's FEATS guard passes
    print('DBG', A.evaluate("(()=>{try{data.osm={fetchedAt:1,features:buildFeatures([{type:'node',id:1,lat:43.74,lon:-110.8,tags:{natural:'peak',name:'P'}}])}; indexFeatures(); updateSources(); applyCoverage(); return 'ok'}catch(e){return e.stack}})()"))
    if 0: print('LAYERS', ev(A,"(()=>{try{return [!!map.getLayer('o-path'), map.getStyle()&&map.getStyle().layers.length, String(map.getFilter)]}catch(e){return e.stack}})()"))
    f=ev(A,"['o-path','o-path-case','o-road-track'].map(id=>JSON.stringify(map.getFilter(id)))")
    chk('base map trail and track lines are never drawn', all(x=="[\"<\",[\"zoom\"],0]" for x in f), f)
    chk('base map trail names are never drawn', 'path' in json.dumps(ev(A,"map.getFilter('o-road-name')")) and ev(A,"JSON.stringify(map.getFilter('o-road-name'))").startswith('["!"'))
    A.evaluate("setBase('dark')"); A.wait_for_timeout(200)
    chk('...on the Dark map too', all(ev(A,f"JSON.stringify(map.getFilter('{i}'))")=='["<",["zoom"],0]' for i in ['o-path','o-road-track']))
    A.evaluate("setBase('outdoor')")
    # zoom 11.3 over the Palisades junction: trails load by themselves, nearest the centre first
    n0=len(OVQ)
    A.evaluate(f"map.jumpTo({{center:[{JX},{JY}], zoom:11.3}})"); A.wait_for_timeout(3000)
    chk('below zoom 11.5 nothing loads (the threshold is just a little further out than before)', len(OVQ)==n0)
    A.evaluate(f"map.jumpTo({{center:[{JX},{JY}], zoom:11.6}})")
    for _ in range(80):
        if ev(A,"!!FEAT['way/9001'] && !AUTO_BUSY"): break
        A.wait_for_timeout(250)
    A.wait_for_timeout(1500); n=len(OVQ)-n0
    expect=ev(A,"(()=>{const b=map.getBounds();let c=0;for(let y=Math.floor(b.getSouth()/TILE);y<=Math.floor(b.getNorth()/TILE);y++)for(let x=Math.floor(b.getWest()/TILE);x<=Math.floor(b.getEast()/TILE);x++)c++;return c})()")
    chk(f'at zoom 11.6 (was 12.5) every tile in view loads by itself ({n} of {expect})', ev(A,"!!FEAT['way/9001'] && !!FEAT['way/9002'] && !!FEAT['way/9003']") and n==expect, (n,expect))
    first=OVQ[n0]; chk('nearest the centre first', abs(first[0]+0.05-JY)<0.11 and abs(first[1]+0.05-JX)<0.11, first)
    # every trail drawn is clickable: the trails source has all three
    d=ev(A,"JSON.stringify(map.getSource('trails')._data)")
    chk('all three trails are the app\'s own lines (clickable)', all(f'way/{i}' in d for i in (9001,9002,9003)))
    # snapping in every direction from the junction
    for wid,nm in [(9001,'NW'),(9002,'NE'),(9003,'SW')]:
        end=ev(A,f"FEAT['way/{wid}'].coords.slice(-1)[0]")
        path=ev(A,f"routeBetween([{JX},{JY}], {json.dumps(end)})")
        chk(f'snapping follows the {nm} trail from the junction', bool(path) and len(path)>=3, path and len(path))
    # ---- hike page: Completed Line / Actual GPS ----
    tid=ev(A,"(data.tracks.find(t=>!t.planned&&t.approved!==false&&isMeasured(t))||{}).id")
    A.evaluate(f"openDetail({{type:'track',id:'{tid}'}})"); A.wait_for_timeout(400)
    btn=lambda: (A.evaluate("view.more=true; renderSide()"), ev(A,"(()=>{const b=document.querySelector('.morepop [data-act=lineMode]'); const t=b && b.innerText.replace(/\\s+/g,' ').trim(); view.more=false; renderSide(); return t && (t.includes('Actual') ? 'Completed' : 'Actual')})()"))[1]
    chk('line toggle is in the ⋯ menu with Trip Report and Export GPX', (A.evaluate("view.more=true; renderSide()"), ev(A,"(()=>{const a=[...document.querySelectorAll('.morepop button')].map(b=>b.dataset.act); view.more=false; renderSide(); return ['openReport','gpxTrack','lineMode'].every(k=>a.includes(k))})()"))[1])
    srcs=lambda: sorted(set(ev(A,f"map.getSource('tracks')._data.features.filter(f=>f.properties.tid==='{tid}').map(f=>f.properties.src)")))
    s1=srcs(); chk('starts on the completed trail line only', 'Completed' in btn() and 'ignored' not in s1 and 'approved' in s1, (btn(), s1))
    A.screenshot(path='/home/claude/test/hike_btns.png', clip={'x':0,'y':300,'width':420,'height':600})
    A.evaluate("onAction('lineMode')"); A.wait_for_timeout(300); s2=srcs()
    chk('tap: map shows the actual GPS line instead', 'Actual' in btn() and 'approved' not in s2 and s2==['garmin'], (btn(), s2))
    A.evaluate("onAction('lineMode')"); A.wait_for_timeout(300); chk('tap again: back to the completed line', 'approved' in srcs() and 'Completed' in btn())
    A.evaluate("goBack()"); A.wait_for_timeout(300)
    # ---- pin Info layout ----
    pid=ev(A,"data.pins[0].id"); A.evaluate(f"openDetail({{type:'pin',id:'{pid}'}})"); A.wait_for_timeout(400)
    A.evaluate("document.querySelector('.kv').scrollIntoView()"); A.wait_for_timeout(200)
    rows=ev(A,"[...document.querySelectorAll('.kv .kvr')].map(r=>{const k=r.querySelector('.k').getBoundingClientRect(), v=r.querySelector('.v').getBoundingClientRect(), rr=r.getBoundingClientRect(); return [Math.round(k.left),Math.round(v.left),Math.round(rr.width)]})")
    chk('Info rows line up: same label and value columns, full-width dividers', len(rows)>=2 and len({r[0] for r in rows})==1 and len({r[1] for r in rows})==1 and len({r[2] for r in rows})==1, rows)
    chk('no stray cells: every row is one grid with one divider', ev(A,"[...document.querySelector('.kv').children].every(c=>c.classList.contains('kvr'))"))
    chk('Notes is a full-width box below the table', ev(A,"!!document.querySelector('.kv-note #pNote') && !document.querySelector('.kv #pNote') && document.querySelector('#pNote').getBoundingClientRect().width > 300"))
    chk('no second empty Description box when Notes is there', ev(A,"!document.querySelector('#infoDesc') || !!infoOf(view.detail.id).desc"))
    A.screenshot(path='/home/claude/test/pin_info.png', clip={'x':0,'y':0,'width':420,'height':900})
    A.evaluate("document.querySelector('#pNote').value='hello'; document.querySelector('#pNote').dispatchEvent(new Event('input',{bubbles:true})); document.querySelector('#pNote').dispatchEvent(new Event('change',{bubbles:true}))"); A.wait_for_timeout(300)
    chk('Notes still saves to the pin', ev(A,f"findPin('{pid}').note")=='hello')
    e=[x for x in A.errs if 'WebGL' not in x]; chk('no page errors', not e, e[:3])

    A.evaluate("goBack(); view.detail=null; renderSide(); data.settings.autoTrails=false; map.jumpTo({center:[-110.8,43.74],zoom:10})"); A.wait_for_timeout(300)
    # ---- two loads at once no longer overwrite each other ----
    r=A.evaluate("Promise.all([loadTiles([tKey([-113.05,45.05])],{quiet:true}), loadTiles([tKey([-114.95,44.05])],{quiet:true})]).then(()=>[!!FEAT['way/9201'], ROADS.some(r=>r.id==='way/9101'), data.osm.features.some(f=>f.id==='way/9201'), data.osm.features.some(f=>f.id==='way/9101')])")
    chk('two loads at the same time: both keep their trails and roads (was: one overwrote the other)', r==[True,True,True,True], r)
    # ---- a busy trail server: retried, not given up on ----
    FAIL_NEXT[0]=4
    r=A.evaluate("loadTiles([tKey([-114.65,43.65])],{quiet:true}).then(x=>[x.tiles, x.failed||0, !(TILE_FAIL[tKey([-114.65,43.65])]>Date.now())])")
    chk('busy server (4 refusals) is retried and the tile still loads', r==[1,0,True], r)
    FAIL_NEXT[0]=99
    r=A.evaluate("loadTiles([tKey([-114.55,43.55])],{quiet:true}).then(x=>[x.tiles, x.failed, Math.round((TILE_FAIL[tKey([-114.55,43.55])]-Date.now())/60000)])")
    FAIL_NEXT[0]=0
    chk('when it really fails: a clear message and a retry in 2 minutes (was a silent 10)', r[0]==0 and r[1]==1 and r[2]==2 and 'Trying again in 2 minutes' in A.inner_text('body'), r)
    # ---- Sawtooths: two roads that only connect through the next tile north ----
    A.evaluate("data.osm.features=data.osm.features.filter(f=>!['way/9101','way/9102','way/9103'].includes(f.id)); SNAPBOX=SNAPBOX.filter(b=>!b.k.startsWith('440,')&&!b.k.startsWith('441,')&&!b.k.startsWith('439,')); indexFeatures();")
    A.evaluate("map.jumpTo({center:[-114.9,44.06],zoom:13}); data.settings.snapRoads=true; buildGraph(); startEditor('track'); setEdSnap(true)"); A.wait_for_timeout(300)
    A.evaluate("addPoint([-114.95,44.05]); addPoint([-114.85,44.05])")
    for _ in range(60):
        if ev(A,"editor && editor.legs[0] && !editor.legs[0].off"): break
        A.wait_for_timeout(250)
    print('DBG snap', ev(A,"[editor.wps.map(w=>w.snap), !!nearestOnTrail(-114.95,44.05,250), !!nearestOnTrail(-114.85,44.05,250), (SNAPBOX||[]).map(b=>b.k).filter(k=>k.startsWith('44')), ROADS.map(r=>r.id), data.settings.snapRoads, editor.kind]"))
    leg=ev(A,"editor && editor.legs[0] && [editor.legs[0].off, editor.legs[0].pts.length, Math.max(...editor.legs[0].pts.map(p=>p[1]))]")
    chk('Sawtooths case: the leg follows the roads round through the next tile (was a straight line)', leg and leg[0]==False and leg[2]>44.14, leg)
    A.screenshot(path='/home/claude/test/sawtooth_snap.png')
    A.evaluate("stopEditor && stopEditor()")
    # ---- repair: tiles marked loaded by an older version are fetched again ----
    A.evaluate("idbPut('snapBoxes', SNAPBOX.concat([{k:'1,1',s:0.1,w:0.1,n:0.2,e:0.2,at:1}]))"); A.wait_for_timeout(300)
    A.reload(); A.wait_for_timeout(5000)
    chk('tiles marked loaded before V21 are dropped once (they load again when you look there)', ev(A,"(SNAPBOX||[]).every(b=>b.v===212) && !(SNAPBOX||[]).some(b=>b.k==='1,1')"))
    # ---- attach a GPX recording to a completed hike drawn by hand ----
    A.evaluate("""(()=>{ data.tracks.push({id:'drawn1',name:'Drawn Hike',date:'2026-07-01',approved:true,trip:'',notes:'',camps:[],nights:0,kind:'Backpacking',segments:[{src:'manual',pts:[[-110.8,43.70,2000],[-110.79,43.71,2100],[-110.78,43.72,2200]]}]}); data=normalize(data); indexFeatures(); openDetail({type:'track',id:'drawn1'}); })()"""); A.wait_for_timeout(400)
    chk('a hand-drawn completed hike offers "Attach a GPX Recording"', 'Attach a GPX Recording' in (ev(A,"(document.querySelector('[data-act=attachGpx]')||{}).innerText||''")))
    gpx='<?xml version="1.0"?><gpx version="1.1"><trk><name>rec</name><trkseg>'+''.join(f'<trkpt lat="{43.70+i*0.001}" lon="{-110.8+i*0.001}"><ele>{2000+i*5}</ele><time>2026-07-01T{8+i//60:02d}:{i%60:02d}:00Z</time></trkpt>' for i in range(25))+'</trkseg></trk></gpx>'
    A.evaluate("g => attachFromFile(findTrack('drawn1'), new File([g],'rec.gpx')).then(()=>renderSide())", gpx); A.wait_for_timeout(400)
    st=ev(A,"(()=>{const t=findTrack('drawn1');return [isMeasured(t), t.segments.map(s=>s.src+(s.meas?'+meas':'')).join(), !!t.orig, Math.round(trackStats(t).len)]})()")
    chk('attached: your line stays the completed trail, the GPX becomes the actual line that measures it', st[0] and st[1]=='approved,ignored+meas' and st[2] and st[3]>3000, st)
    chk('...the Completed Line / Actual GPS toggle and "Replace the GPS Recording" now show', (A.evaluate("view.more=true; renderSide()"), ev(A,"!!document.querySelector('.morepop [data-act=lineMode]')"))[1] and 'Replace' in ev(A,"document.querySelector('[data-act=attachGpx]').innerText"))
    A.evaluate("""(()=>{ data.tracks.push({id:'up1',name:'Watch upload',date:'2026-07-01',approved:false,trip:'',notes:'',camps:[],nights:0,segments:[{src:'garmin',pts:[[-110.8,43.70,2000,1],[-110.785,43.712,2100,2],[-110.77,43.725,2200,3]]}]}); data=normalize(data); renderSide(); })()"""); A.wait_for_timeout(300)
    A.select_option('#attachPick','up1'); A.wait_for_timeout(400)
    st=ev(A,"[!!findTrack('up1'), data.trash.some(x=>x.item&&x.item.id==='up1'), findTrack('drawn1').segments.filter(s=>s.meas)[0].pts.length]")
    chk('or use an uploaded GPX: it becomes the actual line, and the upload goes to Deleted Items', st==[False,True,3], st)
    e=[x for x in A.errs if 'WebGL' not in x]; chk('no page errors (after snapping and attach)', not e, e[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
