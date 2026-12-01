import json, sys
sys.path.insert(0,'/home/claude/test')
import tlib
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    for name,(w,h) in [('desk',(1300,900)),('phone',(393,852))]:
        A=dev(b,w,h,None,name); A.evaluate("data.settings.autoTrails=false")
        # a planned trip made from a route, along the mock trails
        tid=A.evaluate(f"""(()=>{{ const r={{id:'rt1',created:today(),name:'Test Trip',color:ROUTE_DEF,notes:'',wps:[{{c:[{JX-0.02},{JY+0.016}],brk:false,snap:false}},{{c:[{JX+0.024},{JY+0.02}],brk:false,snap:false}}],
           legs:[{{off:false,pts:[[{JX-0.02},{JY+0.016},2000],[{JX-0.01},{JY+0.008},2050],[{JX},{JY},2100],[{JX+0.012},{JY+0.01},2150],[{JX+0.024},{JY+0.02},2200]]}}],dayNames:[]}};
           data.routes.push(r); const t={{id:'pt1',name:'Test Trip',date:'2027-06-04',planned:true,approved:true,camps:[],nights:0,routeId:'rt1',segments:[{{src:'manual',pts:r.legs[0].pts.map(p=>p.slice())}}]}};
           data.tracks.push(t); openDetail({{type:'track',id:'pt1'}}); if(matchMedia('(max-width:800px)').matches) setCollapsed(false); return t.id }})()""")
        A.wait_for_timeout(400)
        chk(f'{name}: trip page has an Edit (pencil) button at the top', ev(A,"!!document.querySelector('.d-topbar [data-act=editLine]')"))
        A.evaluate("view.more=true; renderSide()"); chk(f'{name}: ⋯ menu has Edit the Line', ev(A,"!!document.querySelector('.morepop [data-act=editLine]')")); A.evaluate("view.more=false; renderSide()")
        A.evaluate("document.querySelector('.d-topbar [data-act=editLine]').click()"); A.wait_for_timeout(500)
        chk(f'{name}: it opens the route editor on that trip', ev(A,"!!editor && editor.routeId==='rt1' && editor.wps.length===2"))
        if ev(A,"matchMedia('(max-width:800px)').matches"): A.evaluate("setCollapsed(true)")
        A.evaluate(f"map.jumpTo({{center:[{JX},{JY+0.008}],zoom:14}})"); A.wait_for_timeout(600)
        # press on the middle of the line (not on a point) and drag it
        pt=ev(A,f"(()=>{{const q=map.project([{JX+0.006},{JY+0.005}]); const r=map.getCanvas().getBoundingClientRect(); return [q.x+r.left,q.y+r.top]}})()")
        before=ev(A,"map.getCenter().toArray()")
        A.mouse.move(pt[0],pt[1]); A.mouse.down(); A.mouse.move(pt[0]+30,pt[1]-60,steps=8); A.mouse.up(); A.wait_for_timeout(900)
        n=ev(A,"editor.wps.length")
        chk(f'{name}: dragging the middle of the line adds a point there and reshapes it', n==3, n)
        chk(f'{name}: ...the map did not pan while dragging', ev(A,"map.getCenter().toArray()")==before)
        c=ev(A,"editor.wps[1].c"); tgt=ev(A,f"(()=>{{const r=map.getCanvas().getBoundingClientRect(); const ll=map.unproject([{pt[0]+30}-r.left,{pt[1]-60}-r.top]); return [ll.lng,ll.lat]}})()")
        chk(f'{name}: ...the new point is where you let go', abs(c[0]-tgt[0])<0.002 and abs(c[1]-tgt[1])<0.002, (c,tgt))
        chk(f'{name}: ...and the drag did not also add a point at the end', ev(A,"editor.wps[editor.wps.length-1].c[0]")==JX+0.024)
        A.screenshot(path=S+f'edit_mid_{name}.png')
        # a plain tap still adds to the end
        free=ev(A,f"(()=>{{const q=map.project([{JX+0.002},{JY+0.015}]); const r=map.getCanvas().getBoundingClientRect(); return [q.x+r.left,q.y+r.top]}})()")
        A.evaluate("document.getElementById('toast').hidden=true"); A.mouse.click(free[0],free[1]); A.wait_for_timeout(500)
        chk(f'{name}: tapping the map away from the line still adds to the end', ev(A,"editor.wps.length")==4)
        A.evaluate("removePoint(editor.wps.length-1)"); A.wait_for_timeout(300)
        A.evaluate("saveEditor()"); A.wait_for_timeout(1200)
        chk(f'{name}: Save goes back to the trip page', ev(A,"view.detail && view.detail.type==='track' && view.detail.id==='pt1'"))
        segpts=ev(A,"findTrack('pt1').segments.flatMap(s=>s.pts)")
        chk(f'{name}: the trip follows the new line', any(abs(q[0]-c[0])<1e-4 and abs(q[1]-c[1])<1e-4 for q in segpts), len(segpts))
        # a planned trip with no route still edits
        A.evaluate(f"data.tracks.push({{id:'pt2',name:'Loose Trip',date:'',planned:true,approved:true,camps:[],nights:1,segments:[{{src:'manual',pts:[[{JX},{JY},2000],[{JX+0.01},{JY+0.01},2100]]}},{{src:'manual',pts:[[{JX+0.01},{JY+0.01},2100],[{JX+0.02},{JY+0.012},2150]]}}]}}); openDetail({{type:'track',id:'pt2'}})")
        if ev(A,"matchMedia('(max-width:800px)').matches"): A.evaluate("setCollapsed(false)")
        A.wait_for_timeout(300); A.evaluate("document.querySelector('.d-topbar [data-act=editLine]').click()"); A.wait_for_timeout(400)
        chk(f'{name}: a trip with no route gets one and opens with its days', ev(A,"!!editor && editor.wps.length===3 && editor.wps[1].brk && !!findTrack('pt2').routeId"))
        A.evaluate("stopEditor()")
        # completed hike: pencil opens Trim or Add
        cid=ev(A,"data.tracks.find(t=>!t.planned&&t.approved!==false).id")
        A.evaluate(f"openDetail({{type:'track',id:'{cid}'}})"); A.wait_for_timeout(300); A.evaluate("document.querySelector('.d-topbar [data-act=editLine]').click()"); A.wait_for_timeout(300)
        chk(f'{name}: on a completed hike the pencil opens its line editor', ev(A,"view.detail && view.detail.type==='hikeEdit'"))
        chk(f'{name}: no page errors', not A.errs, A.errs[:3])
        A.context.close()
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
