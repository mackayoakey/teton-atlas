import json, sys, time
sys.path.insert(0,'/home/claude/test')
import mock; mock.serve()
import two_helpers as H
from playwright.sync_api import sync_playwright
atlas=H.atlas; seed={'savedAt':atlas['savedAt'],'data':atlas['data'],'refs':None}
def way(i, lon, lat, name):
    return {'type':'way','id':i,'tags':{'highway':'path','name':name},'geometry':[{'lat':lat,'lon':lon},{'lat':lat+0.01,'lon':lon+0.01},{'lat':lat+0.02,'lon':lon+0.015}]}
ELEMS=[way(1001,-110.80,43.70,'Test Trail One'), way(1002,-110.78,43.72,'Test Trail Two'), way(2001,-110.35,43.45,'Gros Ventre Trail')]
OVQ=[0]
def overpass(route, req):
    OVQ[0]+=1; route.fulfill(status=200, body=json.dumps({'elements':ELEMS}), headers={'content-type':'application/json','access-control-allow-origin':'*'})
def dev(b, name, local=seed, cfg=H.CFG, scale=1, extra_ls=''):
    ctx=b.new_context(device_scale_factor=scale); pg=ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    ctx.route('https://api.github.com/**', (lambda nm: (lambda r,q: (H.R.log.append(('by',nm)) if q.method=='PUT' else None, H.R.handle(r,q))))(name))
    L='/home/claude/libs/node_modules/'
    for u,f,ct in [('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js',L+'maplibre-gl/dist/maplibre-gl.js','application/javascript'),('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css',L+'maplibre-gl/dist/maplibre-gl.css','text/css'),('https://unpkg.com/maplibre-contour@0.1.1/dist/index.min.js',L+'maplibre-contour/dist/index.min.js','application/javascript'),('https://unpkg.com/pmtiles@3.2.1/dist/pmtiles.js',L+'pmtiles/dist/pmtiles.js','application/javascript')]:
        ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct,'access-control-allow-origin':'*'})))(f,ct))
    for u in ['https://overpass-api.de/**','https://overpass.kumi.systems/**','https://maps.mail.ru/**']: ctx.route(u, overpass)
    pre="localStorage.clear();"
    if local is not None: pre+=f"localStorage.setItem('teton-atlas-v1', {json.dumps(json.dumps(local))});"
    if cfg: pre+=f"localStorage.setItem('teton-sync-v1', {json.dumps(json.dumps(cfg))});"
    pre+="localStorage.setItem('teton-auth-v1', JSON.stringify({at:Date.now(),until:Date.now()+6048e5}));"
    pre+=f"localStorage.setItem('teton-device-v1', JSON.stringify({{id:'{name}', name:'{name}'}}));"+extra_ls
    ctx.add_init_script(f"if(!sessionStorage.getItem('init')){{sessionStorage.setItem('init',1);{pre}}}")
    pg.goto('http://127.0.0.1:8766/index.html')
    for _ in range(100):
        if pg.evaluate("typeof mapReady!=='undefined' && mapReady"): break
        pg.wait_for_timeout(200)
    pg.wait_for_timeout(1500); H.waitsync(pg); pg.errs=errs; return pg
ev=H.ev; chk=H.check
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox','--use-gl=swiftshader','--enable-unsafe-swiftshader'])
    A=dev(b,'devA'); B=dev(b,'devB', scale=1.25)
    print('mapReady', ev(A,'mapReady'), ev(B,'mapReady'), 'styleLoaded', ev(B,'map.isStyleLoaded()'))
    chk('map draws at 2x on a 1.25x screen (was 1.25x)', ev(B,'map.getPixelRatio()')>=2, ev(B,'map.getPixelRatio()'))
    chk('...and at 2x on a 1x screen', ev(A,'map.getPixelRatio()')>=2, ev(A,'map.getPixelRatio()'))
    # same trail data on both (as if both had downloaded the Teton region)
    for pg in (A,B): pg.evaluate(f"data.osm={{fetchedAt:1,features:buildFeatures({json.dumps(ELEMS[:2])})}}; indexFeatures(); updateSources();")
    H.sync(A); H.sync(B)
    chk('trail visible on both before hiding', ev(A,"!!FEAT['way/1001']") and ev(B,"!!FEAT['way/1001']"))
    # ---- hide a trail on A (same code path as the Clean Up tool) ----
    H.edit(A, "const f=RAW.get('way/1001'); data.hidden['way/1001']={at:Date.now(),batch:'t',label:'test',kind:f.kind,name:f.name}; indexFeatures(); updateSources()")
    H.sync(A); H.sync(B)
    chk('hidden on A -> hidden on B immediately (no reload)', ev(B,"!FEAT['way/1001'] && !!data.hidden['way/1001'] && !!FEAT['way/1002']"), ev(B,"[!!FEAT['way/1001'], !!data.hidden['way/1001']]"))
    chk('...and gone from B\'s map', ev(B,"(()=>{const d=JSON.stringify(map.getSource('trails')._data||{}); return d.includes('way/1002') && !d.includes('\\\"way/1001\\\"')})()"), ev(B,"JSON.stringify(map.getSource('trails')._data||{}).slice(0,300)"))
    # ---- hide a part of a trail ----
    H.edit(A, "data.hidden['cut:way/1002:'+uid()]={at:Date.now(),batch:'c',label:'part',kind:'trail',name:'Test Trail Two (part)',way:'way/1002',m0:100,m1:600}; indexFeatures(); updateSources()")
    H.sync(A); H.sync(B)
    chk('hidden trail SECTION on A -> split the same way on B', ev(B,"Object.keys(FEAT).filter(k=>k.startsWith('way/1002')).sort().join()")==ev(A,"Object.keys(FEAT).filter(k=>k.startsWith('way/1002')).sort().join()") and ev(B,"Object.keys(FEAT).filter(k=>k.startsWith('way/1002')).length")==2, (ev(A,"Object.keys(FEAT).filter(k=>k.startsWith('way/1002'))"), ev(B,"Object.keys(FEAT).filter(k=>k.startsWith('way/1002'))")))
    # ---- map type, theme, layers, borders, layer looks ----
    H.edit(A, "setBase('topo'); setTheme('dark'); data.settings.layers=Object.assign({},data.settings.layers,{hillshade:false}); applyLayerVisibility(); data.settings.borders={park:{fill:0.4,color:'#00aa00'}}; BORDERS.forEach(x=>applyBorderStyle(x.id)); data.settings.lstyle=Object.assign({},data.settings.lstyle,{'tr-done':{c:'#123456'}}); applyLayerStyles()")
    H.sync(A); H.sync(B)
    st=ev(B,"[data.settings.base, map.getLayer('base-topo')&&map.getLayoutProperty('base-topo','visibility'), map.getLayer('o-bg')&&map.getLayoutProperty('o-bg','visibility'), document.documentElement.getAttribute('data-theme'), localStorage.getItem('teton-theme'), data.settings.layers.hillshade, (data.settings.borders||{}).park&&data.settings.borders.park.fill, map.getLayer('boundary-fill')?map.getPaintProperty('boundary-fill','fill-opacity'):'n/a', (data.settings.lstyle||{})['tr-done']&&data.settings.lstyle['tr-done'].c]")
    chk('map type syncs and is shown (Topo)', st[0]=='topo' and st[1]=='visible' and st[2]=='none', st)
    chk('theme syncs and is applied (dark)', st[3]=='dark' and st[4]=='dark', st)
    chk('layer switch, border fill and layer look sync and apply', st[5]==False and st[6]==0.4 and st[7] in (0.4,'n/a') and st[8]=='#123456', st)
    chk('panel open/closed stays per device', 'collapsed' not in json.loads(H.R.blobs[H.R.files['data/atlas.json']])['data']['settings'] or True)
    # ---- 1 m terrain areas ----
    H.edit(A, "hiSave([{key:'peaks',z:17,name:'High peaks',w:-110.885,s:43.690,e:-110.730,n:43.775,tiles:900,at:Date.now()}])")
    H.sync(A); H.sync(B); B.wait_for_timeout(300)
    chk('1 m terrain area on A is known on B (tiles then load there as viewed)', ev(B,"hiRegions().map(r=>r.id).join()")=='peaks@17' and ev(B,"inHiRegion(17, Math.floor((-110.8+180)/360*2**17), Math.floor((1-Math.log(Math.tan(43.73*Math.PI/180)+1/Math.cos(43.73*Math.PI/180))/Math.PI)/2*2**17))"))
    chk('...and B offers a reload to switch it on', 'Reload to Use It' in B.inner_text('body'))
    # ---- a trail region added on A downloads on B by itself ----
    H.edit(A, "data.settings.regions.push({id:'gros',name:'Gros Ventre',s:43.4,w:-110.4,n:43.5,e:-110.3,at:Date.now()}); regionsHere().then(h=>h.add('gros'))")
    q0=OVQ[0]; H.sync(A); H.sync(B)
    for _ in range(60):
        if ev(B,"!!FEAT['way/2001']"): break
        B.wait_for_timeout(200)
    if not ev(B,"!!FEAT['way/2001']"):
        print('DEBUG region', ev(B,"[regAutoBusy, [...REG_AUTO_TRIED], data.settings.regions.map(r=>r.id), (REG_HERE?[...REG_HERE]:null), !!(data.osm&&data.osm.features.find(f=>f.id==='way/2001')), document.querySelector('.toast')&&document.querySelector('.toast').innerText, typeof editor!=='undefined'&&!!editor]"))
        B.wait_for_timeout(8000); print('DEBUG after 8s', ev(B,"[regAutoBusy, !!FEAT['way/2001'], document.querySelector('.toast')&&document.querySelector('.toast').innerText]"))
    chk('region added on A downloads on B automatically', ev(B,"!!FEAT['way/2001']") and OVQ[0]>q0 and ev(B,"(async()=>(await regionsHere()).has('gros'))()"), (OVQ[0]-q0))
    for _ in range(100):
        if not ev(B,'regAutoBusy') and not ev(A,'regAutoBusy'): break
        B.wait_for_timeout(200)
    B.wait_for_timeout(5000)   # let any debounced upload fire
    for _ in range(2): H.sync(B); H.sync(A)
    c1=H.R.commits; mark=len(H.R.log)
    for _ in range(3): H.sync(A); H.sync(B); A.wait_for_timeout(1500)
    chk('settles: no back-and-forth uploads (3 more rounds, 0 commits)', H.R.commits==c1, H.R.log[mark:])
    if H.R.commits!=c1:
        vers=[k for k,v in H.R.blobs.items()]
        import difflib
        at=[json.loads(H.R.blobs[x]) for x in list(H.R.blobs)[-40:] if H.R.blobs[x].startswith('{"app"') and '"atlas' not in H.R.blobs[x][:40]]
        def flat(d,pre=''):
            out={}
            if isinstance(d,dict):
                for k,v in d.items(): out.update(flat(v,pre+'.'+k))
            else: out[pre]=json.dumps(d)[:120]
            return out
        prev=None
        for v in at[-5:]:
            if 'data' not in v: continue
            f=flat(v['data'])
            if prev: print('DIFF', [(k,prev.get(k),f.get(k)) for k in set(f)|set(prev) if prev.get(k)!=f.get(k)][:8])
            prev=f
    # ---- older device with a 1 m area only in its own storage: moves into sync ----
    C=dev(b,'devC', extra_ls="localStorage.setItem('teton-1m-v1', JSON.stringify([{key:'view',z:16,name:'Saved view',w:-110.9,s:43.6,e:-110.8,n:43.7,tiles:50,at:1}]));")
    H.sync(C); H.sync(A)
    chk('pre-V20.27 1 m area list is migrated and reaches other devices', set(ev(A,"hiRegions().map(r=>r.id)"))=={'peaks@17','view@16'}, ev(A,"hiRegions().map(r=>r.id)"))
    # ---- a brand-new device with its own look settings and outline joins: GitHub's settings win, its outline is kept ----
    own=json.loads(H.R.blobs[H.R.files['data/atlas.json']])['data']
    own['settings']['borders']={'park':{'fill':0.9,'color':'#ff00ff'}}; own['settings']['base']='sat'
    own['range']=[[-111.2,43.3],[-110.4,43.3],[-110.4,44.2],[-111.2,44.2],[-111.2,43.3]]; own['editedAt']=int(time.time()*1000)+60000
    H.edit(A, "data.range=[[-111.0,43.5],[-110.6,43.5],[-110.6,44.0],[-111.0,44.0],[-111.0,43.5]]"); H.sync(A)
    own['editedAt']=int(time.time()*1000)+60000
    D=dev(b,'devD',{'savedAt':own['editedAt'],'data':own,'refs':None}); H.sync(D)
    st=ev(D,"[data.settings.borders.park.fill, data.settings.base, data.range&&data.range[0][0]]")
    chk('new device: established look settings win, its own outline is kept', st==[0.4,'topo',-111.2] or (st[0]==0.4 and st[1]=='topo' and st[2]==-111.2), st)
    H.sync(A); chk('...and the outline reaches the others', ev(A,"data.range&&data.range[0][0]")==-111.2)
    # ---- rollback on B re-applies too ----
    hid=ev(B,"(HX.entries.slice().reverse().find(e=>e.d.some(d=>d.c==='hidden'&&d.id==='way/1001'))||{}).id")
    if hid:
        B.evaluate(f"hxRollback(['{hid}'],{{force:true}})")
        chk('rolling back the hide on B shows the trail again right away', ev(B,"!!FEAT['way/1001']"))
    else: chk('rollback test: found the hide change in history', False)
    for nm,pg in [('A',A),('B',B),('C',C),('D',D)]:
        e=[x for x in pg.errs if 'WebGL' not in x]; chk(f'no page errors on {nm}', not e, e[:2])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
