import os
OWNER_PIN=os.environ.get('TETON_OWNER_PIN',''); GUEST_PIN=os.environ.get('TETON_GUEST_PIN','')
import json, sys, time
sys.path.insert(0,'/home/claude/test')
import mock; mock.serve()
import two_helpers as H
from playwright.sync_api import sync_playwright
atlas=H.atlas
seedd=json.loads(json.dumps(atlas['data']))
# one place gets a photo, to check guests never see it
pid=seedd['pins'][0]['id']; seedd.setdefault('photos',{})[pid]=['data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==']
seed={'savedAt':atlas['savedAt'],'data':seedd,'refs':seedd['photos']}
L='/home/claude/libs/node_modules/'
LIBS=[('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.js',L+'maplibre-gl/dist/maplibre-gl.js','application/javascript'),('https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl.css',L+'maplibre-gl/dist/maplibre-gl.css','text/css'),('https://unpkg.com/maplibre-contour@0.1.1/dist/index.min.js',L+'maplibre-contour/dist/index.min.js','application/javascript'),('https://unpkg.com/pmtiles@3.2.1/dist/pmtiles.js',L+'pmtiles/dist/pmtiles.js','application/javascript')]
GH=[0]
def dev(b, auth=True, theme='light', w=1300, h=900, cfg=H.CFG):
    ctx=b.new_context(viewport={'width':w,'height':h}); pg=ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    def gh(r,q): GH[0]+=1; H.R.handle(r,q)
    ctx.route('https://api.github.com/**', gh)
    for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
    pre="localStorage.clear();sessionStorage.clear();"+f"localStorage.setItem('teton-atlas-v1', {json.dumps(json.dumps(seed))});localStorage.setItem('teton-theme','{theme}');"
    if cfg: pre+=f"localStorage.setItem('teton-sync-v1', {json.dumps(json.dumps(cfg))});"
    pre+="localStorage.setItem('teton-device-v1', JSON.stringify({id:'devX', name:'devX'}));"
    if auth: pre+="localStorage.setItem('teton-auth-v1', JSON.stringify({at:Date.now(),until:Date.now()+6048e5}));"
    ctx.add_init_script(f"if(!localStorage.getItem('__init')){{{pre}localStorage.setItem('__init','1');}}")
    pg.goto('http://127.0.0.1:8766/index.html')
    for _ in range(100):
        if pg.evaluate("typeof mapReady!=='undefined' && mapReady"): break
        pg.wait_for_timeout(200)
    pg.wait_for_timeout(1500); pg.errs=errs; return pg
ev=H.ev; chk=H.check
def pin(pg, digits):
    for d in digits: pg.click(f'#lkPad [data-k="{d}"]'); pg.wait_for_timeout(60)
    pg.wait_for_timeout(500)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    H.R.files.clear(); H.R.put_file('data/atlas.json', json.dumps({'app':'teton-atlas','savedAt':seed['savedAt'],'data':seedd}))
    # =================== ROUTES ===================
    A=dev(b)
    A.evaluate("document.querySelector('[data-tab=routes]').click()"); A.wait_for_timeout(400)
    n_items=ev(A,"rtItems().length"); n_rows=ev(A,"document.querySelectorAll('.rt-row').length")
    exp=ev(A,"data.routes.filter(r=>!routeHike(r)).length + TRACKS().length")
    chk(f'Routes lists every route and hike ({n_rows} rows)', n_rows==n_items==exp and n_rows>0, (n_rows,n_items,exp))
    n_act=ev(A,"document.querySelectorAll('.rt-act').length")
    chk('no separate Actual rows in the list (V21: toggle is on the hike page)', n_act==0)
    chk('one compact row: search, Sort and Filter buttons (no selects or chips on the page)', ev(A,"!!document.querySelector('.rt-bar [data-act=rtSearch]') && !!document.querySelector('.rt-bar [data-k=sort]') && !!document.querySelector('.rt-bar [data-k=filter]') && !document.querySelector('#side select') && !document.querySelector('.rt-chips') && !document.querySelector('#rtQ')"))
    chk('column heading says DISTANCE', 'DISTANCE' in ev(A,"document.querySelector('.rt-head').innerText").upper())
    fut=ev(A,"[...document.querySelectorAll('.rt-yr')].map(x=>x.innerText.replace(/\\s+/g,' '))"); print('groups', fut)
    chk('undated group is called Future (not No date)', any(x.startswith('Future') for x in fut) and not any('No date' in x for x in fut))
    ok=ev(A,"""(()=>{ const {list}=rtFiltered(); const g={}; for(const i of list){const y=i.date?i.date.slice(0,4):'Future'; g[y]=g[y]||{len:0,gain:0}; g[y].len+=i.len; g[y].gain+=i.gain;}
      return [...document.querySelectorAll('.rt-yr')].every(h=>{const y=h.children[1].innerText.split(' ')[0]; const n=h.querySelectorAll('.rt-num'); return n[0].innerText.replace(/[^0-9.]/g,'')===fmtMi(g[y].len).replace(/[^0-9.]/g,'') && n[1].innerText.replace(/[^0-9]/g,'')===fmtFt(g[y].gain).replace(/[^0-9]/g,'');}); })()""")
    chk('each year / Future heading shows its distance and gain totals', ok)
    A.screenshot(path='/home/claude/test/routes_light.png', clip={'x':0,'y':0,'width':420,'height':900})
    # filter: Completed only
    A.click('.rt-bar [data-k=filter]'); A.wait_for_timeout(150); A.screenshot(path='/home/claude/test/routes_filter.png', clip={'x':0,'y':0,'width':420,'height':900})
    A.click('.rt-pop [data-act=rtSt][data-k=completed]'); A.wait_for_timeout(150)
    chk('Filter badge counts active filters', ev(A,"document.querySelector('.rt-bar [data-k=filter] .bd').innerText")=='1')
    A.click('.rt-pop [data-act=rtDone]'); A.wait_for_timeout(200)
    st=ev(A,"[...document.querySelectorAll('.rt-row')].map(r=>r.querySelector('.rt-sub').innerText)")
    chk('status filter: Completed only', st and all('Completed' in x for x in st), st[:3])
    A.click('.rt-bar [data-k=filter]'); A.wait_for_timeout(150); A.click('.rt-pop [data-act=rtSt][data-k=completed]'); A.wait_for_timeout(150)
    A.mouse.click(900,450); A.wait_for_timeout(200); chk('clicking outside closes the menu', ev(A,"!document.querySelector('.rt-pop')"))
    # sort by distance (header click), highest first then lowest first
    A.click('.rt-head [data-k=len]'); A.wait_for_timeout(200)
    lens=ev(A,"rtFiltered().list.map(i=>i.len)"); shown=ev(A,"[...document.querySelectorAll('.rt-row .rt-num:nth-of-type(1)')].length")
    chk('sort by distance, longest first', lens==sorted(lens,reverse=True))
    A.click('.rt-head [data-k=len]'); A.wait_for_timeout(200)
    lens=ev(A,"rtFiltered().list.map(i=>i.len)"); chk('click again: shortest first', lens==sorted(lens))
    A.click('.rt-bar [data-k=sort]'); A.wait_for_timeout(150); A.screenshot(path='/home/claude/test/routes_sort.png', clip={'x':0,'y':0,'width':420,'height':900}); A.click('.rt-pop [data-act=rtSortPick][data-k=name]'); A.wait_for_timeout(200)
    chk('picking a sort closes the menu', ev(A,"!document.querySelector('.rt-pop')"))
    names=ev(A,"rtFiltered().list.map(i=>i.name.toLowerCase())"); chk('sort by name A→Z', names==sorted(names, key=lambda x: x) or ev(A,"(()=>{const l=rtFiltered().list.map(i=>i.name);return l.every((x,i)=>!i||l[i-1].localeCompare(x,undefined,{sensitivity:'base',numeric:true})<=0)})()"))
    A.click('.rt-bar [data-k=sort]'); A.wait_for_timeout(150); A.click('.rt-pop [data-act=rtSortPick][data-k=date]'); A.wait_for_timeout(200)
    yrs=ev(A,"[...document.querySelectorAll('.rt-yr')].map(x=>x.innerText)"); chk('date sort groups by year', len(yrs)>=1, yrs)
    yr=[y.split()[0] for y in yrs if y.split()[0].isdigit()][0]
    A.click('.rt-bar [data-k=filter]'); A.wait_for_timeout(150); A.click(f'.rt-pop [data-act=rtYearPick][data-k="{yr}"]'); A.wait_for_timeout(200)
    chk(f'year filter ({yr})', all(i.startswith(yr) for i in ev(A,"rtFiltered().list.map(i=>i.date)")))
    A.click('.rt-pop [data-act=rtYearPick][data-k=all]'); A.wait_for_timeout(150); A.click('.rt-pop [data-act=rtDistPick][data-k="5-10"]'); A.wait_for_timeout(200)
    chk('distance filter 5–10 mi', all(5<=l/1609.34<10 for l in ev(A,"rtFiltered().list.map(i=>i.len)")))
    A.click('.rt-pop [data-act=rtClear]'); A.wait_for_timeout(200); A.click('.rt-pop [data-act=rtDone]'); A.wait_for_timeout(200)
    chk('Clear resets the filters', ev(A,"rtFilterCount(rtState())")==0 and not ev(A,"!!document.querySelector('.rt-bar .bd')"))
    first=ev(A,"rtItems()[rtItems().length-1].name")
    A.click('.rt-bar [data-act=rtSearch]'); A.wait_for_timeout(200); A.keyboard.type(first[:6], delay=30); A.wait_for_timeout(200)
    chk('search filters as you type and keeps the cursor in the box', ev(A,"document.activeElement.id")=='rtQ' and all(first[:6].lower() in (n.lower()) for n in ev(A,"rtFiltered().list.map(i=>i.name+' '+i.sub+' '+(i.trip||''))")) and ev(A,"document.querySelectorAll('.rt-row').length")>=1)
    A.click('.rt-bar [data-act=rtSearch]'); A.wait_for_timeout(200); chk('search button again closes and clears the search', ev(A,"!document.querySelector('#rtQ') && rtState().q===''"))
    # hover -> highlight on the map
    hl=lambda: ev(A,"(map.getSource('hl')._data.features||[]).map(f=>f.geometry.type+':'+f.geometry.coordinates.length)")
    A.hover('.rt-row'); A.wait_for_timeout(200); h1=hl()
    chk('hover a row highlights it on the map', len(h1)>=1 and all(x.startswith('LineString') for x in h1), h1)
    if False:
        A.hover('.rt-act'); A.wait_for_timeout(200); h2=hl()
        tid=ev(A,"document.querySelector('.rt-act').dataset.hl.slice(4)")
        chk('hover "Actual" highlights the recorded GPS line', h2 and h2==ev(A,f"statSegs(findTrack('{tid}')).map(s=>'LineString:'+s.pts.length)") and h2!=h1, (h1,h2))
    rid=ev(A,"(data.routes.find(r=>!routeHike(r))||{}).id")
    if rid:
        A.hover(f'.rt-row[data-hl="{rid}"]'); A.wait_for_timeout(200); chk('hover a route highlights the route', len(hl())==1)
    else:
        # all routes have hikes in this data: build a route-only one to check
        A.evaluate("data.routes.push({id:'rtest',name:'Test Route',created:'2026-11-30',wps:[{c:[-110.8,43.7],brk:false,snap:false},{c:[-110.79,43.71],brk:false,snap:false}],legs:[{off:true,pts:[[-110.8,43.7,2000],[-110.79,43.71,2050]]}],dayNames:[],stats:{len:1400,gain:50,days:1}}); renderSide()")
        A.wait_for_timeout(200)
        if ev(A,"!!document.querySelector('.rt-row[data-hl=rtest]')"):
            A.hover('.rt-row[data-hl=rtest]'); A.wait_for_timeout(200); chk('route without a hike shows as Potential and highlights', len(hl())==1 and 'Potential' in ev(A,"document.querySelector('.rt-row[data-hl=rtest] .rt-sub').innerText"), hl())
        A.evaluate("data.routes=data.routes.filter(r=>r.id!=='rtest'); renderSide()")
    A.mouse.move(900,500); A.wait_for_timeout(200); chk('moving away clears the highlight', hl()==[])
    A.click('.rt-row'); A.wait_for_timeout(400); chk('click a row opens it', ev(A,"!!view.detail && ['track','route','review'].includes(view.detail.type)"))
    A.evaluate("view.detail=null; renderSide()")
    ptid=ev(A,"(TRACKS().find(t=>t.planned&&t.date)||TRACKS()[0]).id")
    A.evaluate(f"openDetail({{type:'track',id:'{ptid}'}})"); A.wait_for_timeout(400)
    chk('hike page: Save at the top right', ev(A,"(()=>{const b=document.querySelector('.d-topbar [data-act=saveTrack]'); const r=b&&b.getBoundingClientRect(); return !!b && b.innerText.trim()==='Save' && r.left>250})()"))
    A.evaluate("document.querySelector('#side .body, #side #body, #body') ? 0 : 0"); 
    A.evaluate("(()=>{const sc=[...document.querySelectorAll('#side *')].find(e=>e.scrollHeight>e.clientHeight+200 && getComputedStyle(e).overflowY!='visible'); if(sc) sc.scrollTop=sc.scrollHeight;})()"); A.wait_for_timeout(200)
    chk('...and it stays in view after scrolling down', ev(A,"(()=>{const r=document.querySelector('.d-topbar [data-act=saveTrack]').getBoundingClientRect(); return r.top>=0 && r.bottom<=innerHeight})()"))
    A.screenshot(path='/home/claude/test/save_top.png', clip={'x':0,'y':0,'width':420,'height':600})
    A.evaluate("const te=document.getElementById('titleEdit'); te.value='Renamed via top Save'; te.dispatchEvent(new Event('input',{bubbles:true}))")
    A.click('.d-topbar [data-act=saveTrack]'); A.wait_for_timeout(400)
    chk('top Save saves (same as Save Details) and closes the page', ev(A,f"findTrack('{ptid}').name")=='Renamed via top Save' and ev(A,"!view.detail"))
    rid2=ev(A,"data.routes[0].id"); A.evaluate(f"openDetail({{type:'route',id:'{rid2}'}})"); A.wait_for_timeout(300)
    A.evaluate("const n=document.getElementById('rNotes'); if(n) n.value='Notes via top Save'")
    A.click('.d-topbar [data-act=saveRouteTop]'); A.wait_for_timeout(300)
    chk('route page: top Save saves the notes', ev(A,f"findRoute('{rid2}').notes")=='Notes via top Save')
    A.evaluate("view.detail=null; renderSide()")
    A.evaluate("setTheme('dark')"); A.wait_for_timeout(300)
    A.screenshot(path='/home/claude/test/routes_dark.png', clip={'x':0,'y':0,'width':420,'height':900})
    A.context.close()
    # =================== LOG IN ===================
    G0=GH[0]
    D=dev(b, auth=False)
    chk('no login yet: PIN screen shows, app hidden', ev(D,"document.documentElement.classList.contains('locked')") and D.is_visible('#lock') and not D.is_visible('#side'))
    D.screenshot(path='/home/claude/test/lock.png')
    pin(D,'0000'); chk('wrong PIN is refused', ev(D,"document.documentElement.classList.contains('locked')") and 'Wrong PIN' in D.inner_text('#lkMsg'))
    D.keyboard.type(OWNER_PIN); D.wait_for_timeout(600)
    a=ev(D,"JSON.parse(localStorage.getItem('teton-auth-v1'))")
    chk('owner PIN (typed on a keyboard) logs in', ev(D,"document.documentElement.classList.contains('authed')") and D.is_visible('#side'))
    chk('...for 7 days', a and abs((a['until']-a['at'])/864e5-7)<0.01, a)
    D.reload(); D.wait_for_timeout(1500); chk('stays logged in after reopening', ev(D,"document.documentElement.classList.contains('authed')"))
    D.evaluate("localStorage.setItem('teton-auth-v1', JSON.stringify({at:Date.now()-8*864e5,until:Date.now()-864e5}))"); D.reload(); D.wait_for_timeout(1500)
    chk('after the week is up it asks again', ev(D,"document.documentElement.classList.contains('locked')"))
    # guest
    pin(D,GUEST_PIN); D.wait_for_timeout(2500)
    for _ in range(50):
        if D.evaluate("typeof mapReady!=='undefined' && mapReady"): break
        D.wait_for_timeout(200)
    chk('guest PIN opens guest view', ev(D,"GUEST && document.documentElement.classList.contains('guest')") and D.is_visible('#guestBar'))
    before=ev(D,"localStorage.getItem('teton-atlas-v1')"); gh0=GH[0]
    chk('guest sees everything: hikes and routes listed', ev(D,"rtItems().length")>0 and ev(D,"FEATS.length")>=0)
    D.evaluate(f"openDetail({{type:'pin',id:'{pid}'}})"); D.wait_for_timeout(400)
    PH='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
    D.evaluate(f"data.photos['{pid}']=['{PH}']; renderSide()"); D.wait_for_timeout(300)
    print('PHOTO DEBUG', ev(D,f"[(data.photos['{pid}']||[]).length, document.querySelectorAll('#side img').length, [...document.querySelectorAll('#side img')].map(i=>i.src.slice(0,30)), view.detail&&view.detail.type]"))
    chk('guest: no photos on a place that has one', ev(D,f"(data.photos['{pid}']||[]).length")==1 and ev(D,f"[...document.querySelectorAll('#side img')].filter(i=>i.src===data.photos['{pid}'][0]).length")==0 and ev(D,"!document.querySelector('#side .photos')") and ev(D,f"photoImg(data.photos['{pid}'][0])")=='')
    tid=ev(D,"data.tracks[0].id"); nm=ev(D,"data.tracks[0].name")
    D.evaluate(f"openDetail({{type:'track',id:'{tid}'}})"); D.wait_for_timeout(300)
    D.evaluate("onAction('delTrack', document.body)"); D.wait_for_timeout(300)
    chk('guest: delete is blocked', ev(D,f"!!findTrack('{tid}')") and 'read only' in D.inner_text('body'))
    D.evaluate(f"findTrack('{tid}').name='Changed by guest'; touch()"); D.wait_for_timeout(300)
    chk('guest: any change that slips through is put back at once', ev(D,f"findTrack('{tid}').name")==nm)
    D.evaluate("startEditor('route')"); D.wait_for_timeout(200); chk('guest: editors do not open', ev(D,"!editor"))
    D.evaluate("startPinDraft([-110.8,43.7])"); chk('guest: no new pins', ev(D,"!pinDraft"))
    D.evaluate("setBase('topo'); touch({noRender:true})"); D.wait_for_timeout(300); chk('guest: settings changes are put back too', ev(D,"data.settings.base")!='topo')
    D.evaluate("document.getElementById('menuBtn')&&document.getElementById('menuBtn').click(); renderMenu()"); 
    vis=ev(D,"[...document.querySelectorAll('#menu .menu-i')].filter(x=>getComputedStyle(x).display!=='none').map(x=>x.dataset.menu)")
    chk('guest menu has only viewing items + Exit', set(vis)<= {'stats','help','history','changes','logout'} and 'logout' in vis, vis)
    D.wait_for_timeout(5000)
    chk('guest: nothing saved on the device and nothing sent to GitHub', ev(D,"localStorage.getItem('teton-atlas-v1')")==before and GH[0]==gh0, (GH[0]-gh0))
    D.evaluate("document.getElementById('menu').hidden=true"); D.evaluate(f"openDetail({{type:'track',id:'{tid}'}})"); D.wait_for_timeout(400)
    vis_acts=ev(D,"[...document.querySelectorAll('#side button[data-act]')].filter(b=>b.offsetParent).map(b=>b.dataset.act)")
    chk('guest: no editing buttons left on a hike page', all(a in ev(D,'[...GUEST_ACTS]') for a in vis_acts), vis_acts)
    chk('guest: drawing and import tools hidden; 3D stays', ev(D,"[...document.querySelectorAll('#toolbar [data-mode]')].every(b=>!b.offsetParent) && !!document.getElementById('btn3d').offsetParent"))
    D.screenshot(path='/home/claude/test/guest.png')
    D.click('#guestExit'); D.wait_for_timeout(1500); chk('Exit guest view returns to the PIN screen', ev(D,"document.documentElement.classList.contains('locked') && !GUEST"))
    pin(D,OWNER_PIN); chk('owner can log back in', ev(D,"document.documentElement.classList.contains('authed')"))
    D.evaluate("renderMenu()"); D.evaluate("document.querySelector('#menu [data-menu=logout]').click()"); D.wait_for_timeout(1500)
    chk('Log Out from the menu locks it', ev(D,"document.documentElement.classList.contains('locked')"))
    for pg,nm in [(D,'login')]:
        e=[x for x in pg.errs if 'WebGL' not in x]; chk(f'no page errors ({nm})', not e, e[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
