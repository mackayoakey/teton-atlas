import json, sys
sys.path.insert(0,'/home/claude/test')
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b, name='devA'); A.evaluate("data.settings.autoTrails=false")
    tid=ev(A,"data.tracks.filter(t=>!t.planned&&t.approved!==false&&t.dayCuts&&t.dayCuts.length).sort((a,b)=>b.dayCuts.length-a.dayCuts.length)[0].id")
    url=A.evaluate(f"trailShareURL('track','{tid}')")
    for theme in ['light','dark']:
        ctx=b.new_context(viewport={'width':393,'height':852}, color_scheme=theme); V=ctx.new_page()
        for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
        V.goto(url); V.wait_for_timeout(4000); V.screenshot(path=S+f'tv_{theme}.png')
        V.evaluate("document.getElementById('side').scrollTop=500"); V.wait_for_timeout(300); V.screenshot(path=S+f'tv_{theme}2.png'); ctx.close()
    # phone owner: loading pill + hike page acts
    P_=dev(b,393,852,None,'ph'); P_.evaluate("setCollapsed(true); loadPill('Loading trails',{done:5,total:12})"); P_.wait_for_timeout(300); P_.screenshot(path=S+'pill_phone.png')
    P_.evaluate("loadPillDone('✓ 24 trails loaded')"); P_.wait_for_timeout(200); P_.screenshot(path=S+'pill_phone_done.png', clip={'x':0,'y':0,'width':393,'height':200})
    P_.evaluate(f"setCollapsed(false); openDetail({{type:'track',id:'{tid}'}})"); P_.wait_for_timeout(500)
    P_.evaluate("document.querySelector('.acts').scrollIntoView({block:'center'})"); P_.wait_for_timeout(200); P_.screenshot(path=S+'acts_phone.png')
    A.evaluate("loadPill('Loading trails',{done:5,total:12})"); A.wait_for_timeout(200); A.screenshot(path=S+'pill_desk.png', clip={'x':300,'y':0,'width':1000,'height':160})
    b.close()
