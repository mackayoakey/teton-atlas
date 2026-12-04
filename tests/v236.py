import re
import json, sys
sys.path.insert(0,'/home/claude/test')
import tlib
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b, name='own'); A.evaluate("data.settings.autoTrails=false")
    # the longest real hike in the fixture: its link must fit in the address (iMessage link cards drop #…)
    tid=ev(A,"data.tracks.filter(t=>!t.planned&&t.approved!==false).map(t=>[t.id, statSegs(t).reduce((a,s)=>a+s.pts.length,0)]).sort((a,b)=>b[1]-a[1])[0][0]")
    url=A.evaluate(f"trailShareURL('track','{tid}')")
    print('  longest hike link:', len(url))
    chk('a long multi-day hike still gets an address link (?trail=, under 7,100 chars)', re.search(r'\?trail=[zb]', url) and len(url)<7100, len(url))
    pid=ev(A,"(data.tracks.filter(t=>t.planned).map(t=>[t.id, t.segments.reduce((a,s)=>a+s.pts.length,0)]).sort((a,b)=>b[1]-a[1])[0]||[null])[0]")
    if pid:
        u2=A.evaluate(f"trailShareURL('track','{pid}')"); chk('the biggest planned trip too', re.search(r'\?trail=[zb]', u2) and len(u2)<7100, len(u2))
    # open it like iMessage would after its link card: the address as fetched (a fragment would be lost; a query is kept)
    ctx=b.new_context(viewport={'width':393,'height':852}); V=ctx.new_page(); errs=[]; V.on('pageerror', lambda e: errs.append(str(e)))
    for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,q: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
    V.goto(url.split('#')[0]); V.wait_for_timeout(4500)
    chk('opened from a link card (no #): the trail, never the PIN', V.evaluate("!document.documentElement.classList.contains('locked') && !!document.querySelector('.shv h2')"))
    # phone layout of the map controls
    lb=V.evaluate("document.getElementById('layersBtn').getBoundingClientRect().bottom")
    top=V.evaluate("Math.min(...[...document.querySelectorAll('.maplibregl-ctrl-bottom-right .maplibregl-ctrl')].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect().top))")
    mapb=V.evaluate("document.getElementById('map').getBoundingClientRect().bottom")
    sheet=V.evaluate("document.getElementById('side').getBoundingClientRect().top")
    chk('phone: the map buttons don\'t run into the Layers button', top>lb+6, (lb,top))
    bot=V.evaluate("Math.max(...[...document.querySelectorAll('.maplibregl-ctrl-bottom-right .maplibregl-ctrl')].filter(e=>e.offsetParent).map(e=>e.getBoundingClientRect().bottom))")
    chk('phone: ...and stay above the sheet', bot<=sheet+1, (bot,sheet))
    chk('no compass in a shared trail', V.evaluate("!document.querySelector('.maplibregl-ctrl-compass') || getComputedStyle(document.querySelector('.maplibregl-ctrl-compass')).display==='none'"))
    V.screenshot(path=S+'tv_phone_ctrls.png')
    chk('no page errors', not errs, errs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
