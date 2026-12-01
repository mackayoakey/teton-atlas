import json, sys
sys.path.insert(0,'/home/claude/test')
import tlib
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    for name,(w,h) in [('desk',(1300,900)),('phone',(393,852))]:
        A=dev(b,w,h,None,name); A.evaluate("data.settings.autoTrails=true; if(matchMedia('(max-width:800px)').matches) setCollapsed(true)")
        A.evaluate("const _o=overpass; overpass=async q=>{ await new Promise(r=>setTimeout(r,1200)); return _o(q); }")
        A.evaluate("map.jumpTo({center:[-111.05,43.42],zoom: innerWidth<500 ? 11.6 : 12})"); A.wait_for_timeout(200)
        A.evaluate("SNAPBOX=SNAPBOX.filter(x=>!(x.s>43.2&&x.s<43.7&&x.w>-111.4&&x.w<-110.8)); autoLoadView()")
        for _ in range(40):
            if ev(A,"(()=>{const e=document.getElementById('loadpill'); return !!e && !e.hidden && !e.classList.contains('ok')})()"): break
            A.wait_for_timeout(100)
        A.wait_for_timeout(700)
        chk(f'{name}: loading pill has an × to the right', ev(A,"(()=>{const x=document.querySelector('#loadpill .lp-x'), t=document.querySelector('#loadpill .lp-p'); return !!x && getComputedStyle(x).display!=='none' && x.getBoundingClientRect().left>t.getBoundingClientRect().right-1})()"))
        A.screenshot(path=S+f'pill_x_{name}.png')
        # Keep Loading
        A.evaluate("document.querySelector('#loadpill .lp-x').click()"); A.wait_for_timeout(200)
        chk(f'{name}: × asks "are you sure"', 'stop loading trails?' in ev(A,"document.getElementById('dlg').innerText").lower())
        A.screenshot(path=S+f'pill_confirm_{name}.png')
        A.evaluate("document.querySelector('#dlg [data-dlg=\"0\"]').click()"); A.wait_for_timeout(200)
        chk(f'{name}: Keep Loading keeps going', ev(A,"AUTO_BUSY && !AUTO_PAUSED"))
        A.evaluate("document.querySelector('#loadpill .lp-x').click()"); A.wait_for_timeout(150)
        A.evaluate("document.querySelector('#dlg [data-dlg=\"1\"]').click()"); n0=len(tlib.OVQ); A.wait_for_timeout(100)
        chk(f'{name}: Stop hides the pill at once', ev(A,"document.getElementById('loadpill').hidden"))
        A.wait_for_timeout(2500)
        n1=len(tlib.OVQ)
        chk(f'{name}: loading stops (at most the one request in flight finishes)', n1-n0<=1 and not ev(A,"AUTO_BUSY"), n1-n0)
        chk(f'{name}: trails that already arrived stay', ev(A,"SNAPBOX.some(x=>x.s>43.2&&x.s<43.7&&x.w>-111.4&&x.w<-110.8)"))
        A.evaluate("map.jumpTo({center:[-111.06,43.43],zoom:12}); autoLoadView()"); A.wait_for_timeout(1800)
        chk(f'{name}: stays stopped while the app moves the map', len(tlib.OVQ)==n1, len(tlib.OVQ)-n1)
        A.mouse.move(w*0.7,h*0.4); A.mouse.down(); A.mouse.move(w*0.7-80,h*0.4+20, steps=6); A.mouse.up(); A.wait_for_timeout(2500)
        chk(f"{name}: moving the map yourself starts it again", not ev(A,"AUTO_PAUSED"), len(tlib.OVQ)-n1)
        A.evaluate("LOAD_STOP++; AUTO_PAUSED=true"); A.wait_for_timeout(1500)
        chk(f'{name}: no page errors', not A.errs, A.errs[:3])
        A.context.close()
    # region download stopped: nothing changes
    A=dev(b, name='reg'); A.evaluate("const _o=overpass; overpass=async q=>{ await new Promise(r=>setTimeout(r,1200)); return _o(q); }")
    before=ev(A,"(data.osm&&data.osm.features.length)||0")
    A.evaluate("window.__r=null; fetchRegions([regions().find(r=>r.id!=='teton')||regions()[0]],{}).then(()=>__r='done').catch(e=>__r=e.message); 0"); A.wait_for_timeout(1500)
    A.evaluate("document.querySelector('#loadpill .lp-x').click()"); A.wait_for_timeout(150); A.evaluate("document.querySelector('#dlg [data-dlg=\"1\"]').click()")
    for _ in range(40):
        if ev(A,"__r"): break
        A.wait_for_timeout(200)
    chk('a stopped region download changes nothing', ev(A,"__r").startswith('Stopped') and ev(A,"(data.osm&&data.osm.features.length)||0")==before, (ev(A,"__r"), before, ev(A,"(data.osm&&data.osm.features.length)||0")))

    # ---------- area: load all trails inside ----------
    tlib.OVQ.clear()
    A=dev(b, name='area'); A.evaluate("data.settings.autoTrails=false")
    aid=A.evaluate(f"(()=>{{ const a={{id:'artest', name:'Test Basin', type:'other', ring:[[{JX-0.15},{JY-0.08}],[{JX+0.12},{JY-0.08}],[{JX+0.12},{JY+0.09}],[{JX-0.15},{JY+0.09}]]}}; data.areas.push(a); SNAPBOX=SNAPBOX.filter(x=>!(x.s>{JY-0.3}&&x.s<{JY+0.3})); openDetail({{type:'area',id:'artest'}}); return a.id }})()")
    A.wait_for_timeout(400)
    keys=ev(A,"areaTileKeys(findArea('artest').ring)")
    chk('area page has Load All Trails in This Area', ev(A,"!!document.querySelector('[data-act=areaTrails]')"))
    A.screenshot(path=S+'area_load.png')
    A.evaluate("document.querySelector('[data-act=areaTrails]').click()")
    for _ in range(60):
        if ev(A,"areaTileKeys(findArea('artest').ring).every(k=>tileLoaded(k))"): break
        A.wait_for_timeout(250)
    chk(f'every trail piece touching the area loads ({len(keys)} pieces)', len(keys)>=6 and ev(A,"areaTileKeys(findArea('artest').ring).every(k=>tileLoaded(k))") and len(set(tlib.OVQ))>=len(keys), (len(keys), len(tlib.OVQ)))
    chk('...and the trails are on the map', ev(A,"FEATS.some(f=>nameOf(f)==='NE Trail')"))
    A.wait_for_timeout(300)
    chk('the button then shows ✓', '✓' in ev(A,"document.querySelector('[data-act=areaTrails]').textContent"))
    # ---------- a trip from an AllTrails link ----------
    A.context.route('https://photon.komoot.io/**', lambda r,q: r.fulfill(status=200, body=json.dumps({'features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[JX+0.012,JY+0.01]},'properties':{'name':'NE Trail','state':'Idaho','osm_key':'highway'}}]}), headers={'content-type':'application/json','access-control-allow-origin':'*'}))
    chk('the link is read: name and state', ev(A,"JSON.stringify(parseAllTrails('https://www.alltrails.com/trail/us/wyoming/cascade-canyon-to-lake-solitude?sh=abc12'))")=='{"country":"us","region":"wyoming","state":"Wyoming","name":"Cascade Canyon to Lake Solitude","url":"https://www.alltrails.com/trail/us/wyoming/cascade-canyon-to-lake-solitude?sh=abc12"}', ev(A,"JSON.stringify(parseAllTrails('https://www.alltrails.com/trail/us/wyoming/cascade-canyon-to-lake-solitude?sh=abc12'))"))
    chk('explore/ and language links work too', ev(A,"parseAllTrails('https://www.alltrails.com/en-gb/explore/trail/us/idaho/ne-trail').name")=='Ne Trail' or ev(A,"parseAllTrails('https://www.alltrails.com/en-gb/explore/trail/us/idaho/ne-trail').name")=='NE Trail')
    chk('a link without a trail is refused', ev(A,"parseAllTrails('https://www.alltrails.com/lists/abc')===null"))
    A.evaluate("view.detail=null; setTab('routes'); renderSide(); newTrip(); 0"); A.wait_for_timeout(200)
    chk('New Trip offers From an AllTrails Link', ev(A,"!!document.querySelector('#dlg [data-ch=at]')"))
    A.evaluate("document.querySelector('#dlg [data-ch=at]').click()"); A.wait_for_timeout(200)
    A.fill('#atUrl','https://www.alltrails.com/trail/us/idaho/ne-trail?sh=x1'); A.wait_for_timeout(100)
    chk('the dialog shows what it read', 'Ne Trail' in ev(A,"document.getElementById('atMsg').textContent") or 'NE Trail' in ev(A,"document.getElementById('atMsg').textContent"), ev(A,"document.getElementById('atMsg').textContent"))
    A.evaluate("document.querySelector('#dlg [data-st=planned]').click()"); A.fill('#atDate','2027-07-04')
    A.screenshot(path=S+'alltrails_dlg.png')
    A.evaluate("document.querySelector('#dlg [data-x=\"1\"]').click()")
    for _ in range(40):
        if ev(A,"!!editor && editor.wps.length>=2"): break
        A.wait_for_timeout(250)
    A.wait_for_timeout(1500)
    chk('it opens the trip editor with the route drawn along the trail', ev(A,"!!editor && editor.plan && editor.wps.length>=2 && editor.legs.every(l=>l && !l.off)"), ev(A,"editor && [editor.wps.length, editor.legs.map(l=>l&&l.off)]"))
    A.screenshot(path=S+'alltrails_editor.png')
    A.evaluate("document.querySelectorAll('#dlg [data-dlg]').length && document.querySelector('#dlg [data-dlg=\"1\"]').click()")
    A.evaluate("saveEditor()"); A.wait_for_timeout(800)
    t=ev(A,"(()=>{const t=data.tracks[data.tracks.length-1]; return [t.name, t.date, t.planned, t.notes]})()")
    chk('saved as a Planned trip with the date, name and the AllTrails link', t[1]=='2027-07-04' and t[2] and 'alltrails.com' in t[3] and 'Trail' in t[0], t)
    A.evaluate("view.detail=null; renderSide(); document.getElementById('q').value='https://www.alltrails.com/trail/us/idaho/ne-trail'; document.getElementById('q').dispatchEvent(new Event('input',{bubbles:true}))"); A.wait_for_timeout(200)
    chk('pasting an AllTrails link in the search box opens the import', ev(A,"!!document.getElementById('atUrl') && document.getElementById('atUrl').value.includes('ne-trail')"))
    chk('no page errors', not A.errs, A.errs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
