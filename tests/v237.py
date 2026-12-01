import json, sys
sys.path.insert(0,'/home/claude/test')
from tlib import *
S='/home/claude/test/shots/'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    for name,(w,h) in [('desk',(1300,900)),('phone',(393,852))]:
        A=dev(b,w,h,None,name); A.evaluate("data.settings.autoTrails=false")
        A.evaluate("""(()=>{ data.osm={fetchedAt:1,features:[
          {id:'node/gt',kind:'peak',name:'Grand Teton',coord:[-110.8017,43.7411],ele:4199},
          {id:'node/sj',kind:'peak',name:'Mount St. John',coord:[-110.77,43.78],ele:3480},
          {id:'node/zz',kind:'peak',name:'Peak Nobody Climbs',coord:[-110.85,43.70],ele:3000},
          {id:'node/tm',kind:'peak',name:'Table Mountain',coord:[-114.2,43.9],ele:3000}]}; indexFeatures(); })()""")
        chk(f'{name}: matches a peak by name', ev(A,"peakRoutesFor(FEAT['node/gt']).r[0].n")=='Owen-Spalding')
        chk(f'{name}: other spellings match (Mount St. John → Mount Saint John)', ev(A,"!!peakRoutesFor(FEAT['node/sj'])"))
        chk(f'{name}: a same-named peak outside the Tetons does not match', ev(A,"peakRoutesFor(FEAT['node/tm'])===null"))
        n=ev(A,"Object.keys(PEAK_ROUTES).length"); chk(f'{name}: the built-in list has 60+ peaks', n>=60, n)
        bad=ev(A,"Object.entries(PEAK_ROUTES).filter(([k,v])=>!v.r.length||v.r.some(r=>!r.n||!r.y||!PR_CONF[r.c])).map(x=>x[0])")
        chk(f'{name}: every route has a name, a grade and a confidence', not bad, bad)
        A.evaluate("openDetail({type:'feature',id:'node/gt'}); if(matchMedia('(max-width:800px)').matches) setCollapsed(false)"); A.wait_for_timeout(400)
        txt=ev(A,"document.getElementById('side').innerText")
        chk(f'{name}: tapping the Grand Teton shows its standard routes, grades and confidence', all(k in txt for k in ['Standard Routes','Owen-Spalding','5.4','Upper Exum Ridge','Very high confidence','Lupine Meadows']), txt[:300])
        chk(f'{name}: the section is open by default', ev(A,"document.querySelector('details[data-k=fstd]').open"))
        chk(f'{name}: each route links its source', ev(A,"document.querySelectorAll('.srt-f a').length")>=2)
        A.evaluate("document.querySelector('details[data-k=fstd]').scrollIntoView()"); A.wait_for_timeout(150)
        A.screenshot(path=S+f'peak_routes_{name}.png')
        A.evaluate("document.querySelector('[data-act=srCopy]').click()"); A.wait_for_timeout(300)
        chk(f'{name}: Add to My Routes copies it into your own list', ev(A,"(data.yds['node/gt']||[]).some(r=>r.name==='Owen-Spalding'&&r.yds==='5.4')"))
        chk(f'{name}: ...and then shows it as added', 'In your routes' in ev(A,"document.getElementById('side').innerText"))
        A.evaluate("openDetail({type:'feature',id:'node/zz'})"); A.wait_for_timeout(300)
        chk(f'{name}: a peak with nothing on file says so', 'No standard route on file' in ev(A,"document.getElementById('side').innerText"))
        chk(f'{name}: no page errors', not A.errs, A.errs[:3])
        A.context.close()
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
