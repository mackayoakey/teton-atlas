import json, sys
sys.path.insert(0,'/home/claude/test')
import tlib
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    # ---------- trails from other devices: a flag, then nothing ----------
    tlib.OVQ.clear(); tlib.KEEP_TILES[0]=True
    A=dev(b, name='devA'); A.evaluate("data.settings.autoTrails=false")
    if not ev(A,"(data.tiles||[]).length"): A.evaluate("data.tiles=['433,-1113','433,-1112']; localStorage.removeItem('teton-tiles-ok'); syncLoadedTiles()")
    ntiles=ev(A,"(data.tiles||[]).length")
    pills=[]
    for _ in range(40):
        pills.append(ev(A,"(()=>{const e=document.getElementById('loadpill'); return !!e && !e.hidden})()"))
        if ev(A,"!tilesSyncBusy && !!localStorage.getItem('teton-tiles-ok')"): break
        A.wait_for_timeout(250)
    n1=len(tlib.OVQ)
    chk('first open: areas loaded by other devices load in the background', ntiles>0 and n1>=ntiles and ev(A,"data.tiles.every(k=>tileLoaded(k))"), (ntiles,n1))
    chk('...with no progress pill', not any(pills), pills.count(True))
    chk('...and this device sets its "all loaded" flag', ev(A,"!!localStorage.getItem('teton-tiles-ok')"))
    A.evaluate("data.settings.autoTrails=false; touch({noRender:true}); saveLocal && saveLocal()"); A.wait_for_timeout(800); n1=len(tlib.OVQ)
    A.reload()
    for _ in range(60):
        if A.evaluate("typeof mapReady!=='undefined' && mapReady"): break
        A.wait_for_timeout(200)
    A.wait_for_timeout(4000)
    print('  extra:', tlib.OVQ[n1:], ev(A,"[localStorage.getItem('teton-tiles-ok'), tilesSig(data.tiles)+'#'+(SNAPBOX||[]).length, data.settings.autoTrails, map.getZoom()]"))
    chk('opening again a minute later: no trail-area requests at all', len([q for q in tlib.OVQ[n1:] if q!=(0,0)])==0, tlib.OVQ[n1:])
    # failure backoff
    A.evaluate("data.tiles.push('440,-1120'); localStorage.removeItem('teton-tiles-fail')")
    tlib.FAIL_NEXT[0]=50
    A.evaluate("syncLoadedTiles()"); A.wait_for_timeout(3000)
    f=ev(A,"JSON.parse(localStorage.getItem('teton-tiles-fail')||'{}')")
    chk('an area that fails waits before trying again (no retry on every open)', '440,-1120' in f and f['440,-1120']['until']>ev(A,"Date.now()")+5*60e3, f)
    tlib.FAIL_NEXT[0]=0; n2=len(tlib.OVQ)
    A.evaluate("TILE_FAIL={}; syncLoadedTiles()"); A.wait_for_timeout(1500)
    chk('...even within the same session', len(tlib.OVQ)==n2, len(tlib.OVQ)-n2)
    # box repair
    A.evaluate("SNAPBOX.push({k:'435,-1110', s:43.5, w:-111.0, n:9999, e:-110.9, v:212})")
    fixed=ev(A,"(()=>{ for (const b of SNAPBOX) if (b.k && b.cnt == null) { const t = tBox(b.k); b.cnt=b.n; Object.assign(b,{s:t.s,w:t.w,n:t.n,e:t.e}); } const b=SNAPBOX.find(x=>x.k==='435,-1110'); return [b.n, b.cnt]})()")
    chk('loaded-area boxes keep their real north edge (count stored apart)', abs(fixed[0]-43.6)<1e-6 and fixed[1]==9999, fixed)
    newbox=ev(A,"SNAPBOX.filter(b=>b.at && b.cnt!=null).slice(-1)[0]")
    chk('new boxes: north edge is a latitude', newbox and 40<newbox['n']<50, newbox)
    # ---------- chart readout only while pressing ----------
    tid=ev(A,"data.tracks.filter(t=>!t.planned&&t.approved!==false&&t.dayCuts&&t.dayCuts.length)[0].id")
    A.evaluate(f"openDetail({{type:'track',id:'{tid}'}})"); A.wait_for_timeout(500)
    lt=ev(A,"[parseFloat([...document.querySelectorAll('.chart > .small span')].pop().textContent), parseFloat(document.querySelector('.stats .stat b').textContent)]")
    chk('chart distance axis ends at the hike length', abs(lt[0]-lt[1])<0.15, lt)
    A.evaluate("document.querySelector('.chart').scrollIntoView({block:'center'})"); A.wait_for_timeout(200)
    r=ev(A,"(()=>{const r=document.querySelector('.chart svg').getBoundingClientRect(); return [r.left,r.top,r.width,r.height]})()")
    tipv=lambda: ev(A,"!document.querySelector('.chart .tip').hidden")
    A.mouse.move(r[0]+r[2]*0.4, r[1]+r[3]/2); A.wait_for_timeout(100); A.mouse.move(r[0]+r[2]*0.5, r[1]+r[3]/2); A.wait_for_timeout(100)
    chk('hovering the chart shows the readout (computer, V23.5)', tipv())
    A.mouse.down(); A.wait_for_timeout(80)
    chk('pressing shows the readout', tipv())
    A.mouse.move(r[0]+r[2]*0.7, r[1]+r[3]/2); A.wait_for_timeout(80)
    t1=ev(A,"document.querySelector('.chart .tip').textContent")
    A.mouse.up(); A.wait_for_timeout(80)
    chk('it stays where you let go', tipv(), t1)
    A.mouse.move(r[0]+r[2]*0.2, r[1]+r[3]/2); A.wait_for_timeout(80)
    chk('...and does not follow the mouse afterwards', ev(A,"document.querySelector('.chart .tip').textContent")==t1)
    A.mouse.click(r[0]+r[2]*0.5, r[1]-120); A.wait_for_timeout(120)
    chk('pressing anywhere else hides it', not tipv())
    A.mouse.move(r[0]+r[2]*0.5, r[1]+r[3]/2); A.mouse.down(); A.wait_for_timeout(60)
    A.mouse.move(r[0]+r[2]*0.5, r[1]+r[3]+80, steps=4); A.wait_for_timeout(80)
    chk('a mouse press keeps it even when dragging off (computer, V23.5)', tipv()); A.mouse.up()
    chk('no page errors', not A.errs, A.errs[:3])
    # ---------- share: short link, copy = link only ----------
    GI={}; cnt={'post':0}
    def gists(route, req):
        H_={'content-type':'application/json','access-control-allow-origin':'*'}
        m=req.method; path=req.url.split('api.github.com/')[1]
        if m=='POST': cnt['post']+=1; gid='gt%d'%cnt['post']; GI[gid]=json.loads(req.post_data)['files']; return route.fulfill(status=201, body=json.dumps({'id':gid}), headers=H_)
        gid=path.split('/')[1].split('?')[0]
        if m=='PATCH': GI[gid]=json.loads(req.post_data)['files']; return route.fulfill(status=200, body='{}', headers=H_)
        if m=='GET' and gid in GI: return route.fulfill(status=200, body=json.dumps({'files':{'trail.txt':{'content':GI[gid]['trail.txt']['content'],'truncated':False}}}), headers=H_)
        route.fulfill(status=404, body='{}', headers=H_)
    H.R.files.clear(); H.R.put_file('data/atlas.json', json.dumps({'app':'teton-atlas','savedAt':atlas['savedAt'],'data':atlas['data']})); H.R.put_file('data/photos.json', json.dumps({'photos':{}}))
    O=dev(b, cfg=H.CFG, name='owner'); O.context.grant_permissions(['clipboard-read','clipboard-write']); O.context.route('https://api.github.com/gists**', gists); H.sync(O)
    O.evaluate(f"openDetail({{type:'track',id:'{tid}'}})"); O.wait_for_timeout(400)
    O.evaluate("document.querySelector('.d-topbar [data-act=shareTrail]').click()"); O.wait_for_timeout(1500)
    url=ev(O,"(document.getElementById('shareUrl')||{}).value")
    chk('Share makes a short link (?t=…)', url and '?t=gt1' in url and len(url)<90, url)
    txt=ev(O,"document.querySelector('#dlg .dlg-card').innerText")
    chk('no long explanation in the share sheet', len(txt)<160 and 'They see' not in txt, txt)
    O.evaluate("document.getElementById('shareCopy').click()"); O.wait_for_timeout(300)
    clip=O.evaluate("navigator.clipboard.readText()")
    chk('Copy Link copies only the link', clip==url, clip)
    O.screenshot(path=S+'share_sheet.png')
    O.evaluate("document.getElementById('dlg').hidden=true")
    O.evaluate(f"shareTrail('track','{tid}')"); O.wait_for_timeout(1200)
    chk('sharing the same trail again reuses the link (no new gist)', cnt['post']==1 and ev(O,"document.getElementById('shareUrl').value")==url)
    msg=O.evaluate(f"(()=>{{const t=findTrack('{tid}'); const st=trackStatsSafe(t); return t.name+' · '+fmtMi(st.len)+' mi'}})()")
    print('  message text would be like:', msg)
    ctx=b.new_context(viewport={'width':393,'height':852}); V=ctx.new_page(); verr=[]; V.on('pageerror', lambda e: verr.append(str(e)))
    for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
    ctx.route('https://api.github.com/gists**', gists)
    V.goto(url); V.wait_for_timeout(4000)
    chk('the short link opens the trail (no PIN)', V.evaluate("document.documentElement.classList.contains('trailview') && !!document.getElementById('daysCard')"), V.evaluate("document.getElementById('side').innerText.slice(0,120)"))
    chk('no page errors in the short-link view', not verr, verr[:3])
    # without the gist permission: long link still works
    O.context.route('https://api.github.com/gists**', lambda r,q: r.fulfill(status=403, body='{}', headers={'access-control-allow-origin':'*'}))
    O.evaluate("data.settings.trailGists={}"); O.evaluate("document.getElementById('dlg').hidden=true")
    O.evaluate(f"shareTrail('track','{tid}')"); O.wait_for_timeout(1200)
    chk('without the gist permission it falls back to the long link', any(x in ev(O,"document.getElementById('shareUrl').value") for x in ('?trail=b','#trail=b','?trail=z','#trail=z')))
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
