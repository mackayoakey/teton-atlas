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
    # inside the range (Tetons) and outside (Palisades): a peak, a lake, a waterfall each, a trail each; plus a completed trail inside
    A.evaluate("""(()=>{ const P=(id,kind,lon,lat,extra)=>Object.assign({id,kind,name:id,coord:[lon,lat]},extra||{});
      const lake=(id,lon,lat)=>({id,kind:'lake',name:id,center:[lon,lat],polys:[[[lon,lat],[lon+0.003,lat],[lon+0.003,lat+0.002],[lon,lat+0.002],[lon,lat]]]});
      data.osm={fetchedAt:1,features:[P('node/in-peak','peak',-110.80,43.74,{ele:4000}), lake('way/in-lake',-110.78,43.75), P('node/in-fall','waterfall',-110.79,43.73),
        P('node/out-peak','peak',-111.20,43.40,{ele:3000,rg:'auto'}), Object.assign(lake('way/out-lake',-111.21,43.41),{rg:'auto'}), P('node/out-fall','waterfall',-111.19,43.39,{rg:'auto'}),
        {id:'way/in-trail',kind:'trail',name:'In Trail',hw:'path',coords:[[-110.80,43.73],[-110.79,43.74]]},
        {id:'way/out-trail',kind:'trail',name:'Out Trail',hw:'path',coords:[[-111.21,43.40],[-111.20,43.41]],rg:'auto'},
        {id:'way/done-trail',kind:'trail',name:'Done Trail',hw:'path',coords:[[-110.81,43.745],[-110.80,43.75]]}]};
      data.visits['way/done-trail']=[{vid:'d1',status:'been',src:'log',date:'2026-06-01',note:''}];
      indexFeatures(); updateSources(); })()""")
    ids=lambda src: ev(A,f"(map.getSource('{src}')._data.features||[]).map(f=>f.properties.id)")
    pois, lakes, trails = ids('pois'), ids('lakes'), ids('trails')
    chk('Tetons: peaks, lakes and waterfalls show as before', all(x in pois for x in ['node/in-peak','node/in-fall']) and 'way/in-lake' in lakes, (pois,lakes))
    chk('outside the Tetons: trails only (no peak, lake or waterfall)', not any(x in pois+lakes for x in ['node/out-peak','node/out-fall','way/out-lake']) and 'way/out-trail' in trails, (pois,lakes,trails))
    A.evaluate("openDetail({type:'settings'}); view.setOpen=Object.assign(view.setOpen||{},{region:true}); renderSide()"); A.wait_for_timeout(300)
    A.select_option('#sOutside','all'); A.wait_for_timeout(300)
    pois, lakes = ids('pois'), ids('lakes')
    chk('Settings → Places Outside the Tetons → Everything brings them back', all(x in pois for x in ['node/out-peak','node/out-fall']) and 'way/out-lake' in lakes and ev(A,"data.settings.outsidePlaces===true"))
    A.select_option('#sOutside','trails'); A.wait_for_timeout(300)
    chk('...and Trails only hides them again (the default)', 'node/out-peak' not in ids('pois') and ev(A,"!data.settings.outsidePlaces"))
    # trails by zoom
    zr=ev(A,"['trail-line','trail-line-case','trail-seen','trail-wish','trail-planned','trail-hit','trail-done','trail-done-case','track-approved','track-garmin'].map(id=>{const l=map.getLayer(id); return [id, l&&l.minzoom||0]})")
    zr=dict(zr); print('zoom ranges', zr)
    chk('ordinary trails show from zoom 11.5 (where they load)', all(zr[k]==11.5 for k in ['trail-line','trail-line-case','trail-seen','trail-wish','trail-planned','trail-hit']))
    chk('completed trails and hike lines show at every zoom', zr['trail-done']==0 and zr['trail-done-case']==0 and zr['track-approved']==0 and zr['track-garmin']==0)
    A.evaluate("map.jumpTo({center:[-110.80,43.74],zoom:10})"); A.wait_for_timeout(1500)
    r10=ev(A,"[map.queryRenderedFeatures({layers:['trail-line']}).length, map.queryRenderedFeatures({layers:['trail-done']}).length, map.queryRenderedFeatures({layers:['track-approved','track-garmin','track-manual']}).length]")
    A.evaluate("map.jumpTo({center:[-110.80,43.74],zoom:12.5})"); A.wait_for_timeout(1500)
    r12=ev(A,"[map.queryRenderedFeatures({layers:['trail-line']}).length, map.queryRenderedFeatures({layers:['trail-done']}).length]")
    chk('zoomed out (10): trails gone, completed (blue) trails and hike lines still there', r10[0]==0 and r10[1]>0 and r10[2]>0, r10)
    chk('zoomed in (12.5): trails there', r12[0]>0 and r12[1]>0, r12)
    # speed with many places outside
    ms=A.evaluate("""(()=>{ for(let i=0;i<5000;i++) data.osm.features.push({id:'node/x'+i,kind:'peak',name:'X'+i,coord:[-112+i*0.0001,44+i*0.00005],ele:2000,rg:'auto'}); indexFeatures(); const t0=performance.now(); updateSources(); updateSources(); return Math.round((performance.now()-t0)/2); })()""")
    chk(f'stays quick with 5,000 places ({ms} ms per redraw)', ms<400, ms)
    e=[x for x in A.errs if 'WebGL' not in x]; chk('no page errors', not e, e[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
