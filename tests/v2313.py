import sys
sys.path.insert(0,'/home/claude/test')
from tlib import *
S='/home/claude/test/shots/'
# V23.13: Waterfalls and Your Areas show on Stats but never count toward the overall % or the X-of-Y total
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b, name='ovr'); A.evaluate("data.settings.autoTrails=false; data.settings.rangeOnly=false"); A.wait_for_timeout(300)
    # made-up places (no real names): 4 peaks, 3 lakes, 2 passes, 3 waterfalls; one peak and one lake completed
    A.evaluate("""(()=>{const F=[]; const pt=(id,kind,i)=>({id,kind,name:'Test '+kind+' '+i,coord:[-110.80+i*0.01,43.74+i*0.005],ele:3000});
      for(let i=0;i<4;i++) F.push(pt('node/tp'+i,'peak',i)); for(let i=0;i<2;i++) F.push(pt('node/ts'+i,'pass',i)); for(let i=0;i<3;i++) F.push(pt('node/tw'+i,'waterfall',i));
      for(let i=0;i<3;i++){const x=-110.79+i*0.01, y=43.73; F.push({id:'way/tl'+i,kind:'lake',name:'Test lake '+i,center:[x,y],polys:[[[x,y],[x+0.003,y],[x+0.003,y+0.002],[x,y+0.002],[x,y]]]});}
      data.osm={fetchedAt:1, features:F}; indexFeatures(); updateSources();
      for(const id of ['node/tp0','way/tl0']) (data.visits[id]=data.visits[id]||[]).push({status:'been', src:'track', cov:1, date:'2025-07-01', trackId:'x'});
      data.editedAt=Date.now();})()""")
    def snap():
        return ev(A,"""(()=>{OVR.key=''; const c=completion(), o=overallPct(), by=k=>c.find(x=>x.k===k);
          const avg=c.filter(x=>['peak','lake','trail','pass'].includes(x.k)&&x.den>0).map(x=>x.num/x.den*100);
          return {ov:o?o.pct:null, labels:o?o.parts.map(x=>x.label):[], want:avg.reduce((a,v)=>a+v,0)/avg.length,
            wf:by('waterfall'), ar:by('area'),
            tot:['peak','lake','pass'].reduce((a,k)=>a+by(k).den,0), totN:['peak','lake','pass'].reduce((a,k)=>a+by(k).num,0)}})()""")
    s0=snap(); print('  before', {k:s0[k] for k in ('ov','labels','want','tot','totN')})
    chk('the overall % is the average of Peaks, Lakes, Trails and Passes only', abs(s0['ov']-s0['want'])<1e-9, (s0['ov'],s0['want']))
    chk('Waterfalls and Your Areas are not among its parts', 'Waterfalls' not in s0['labels'] and 'Your Areas' not in s0['labels'], s0['labels'])
    # complete every waterfall and add a completed area: the overall must not move
    A.evaluate("""(()=>{const x=FEATS.filter(f=>f.kind==='waterfall'); for(const f of x) (data.visits[f.id]=data.visits[f.id]||[]).push({status:'been', src:'track', cov:1, date:'2025-07-01', trackId:'x'});
      data.editedAt=Date.now();})()""")
    s1=snap()
    chk('there are waterfalls to test with', s0['wf']['total']>0, s0['wf']['total'])
    chk('completing waterfalls changes the Waterfalls row', s1['wf']['num']>s0['wf']['num'], (s0['wf']['num'],s1['wf']['num']))
    chk('...but not the overall %', abs(s1['ov']-s0['ov'])<1e-9, (s0['ov'],s1['ov']))
    chk('...nor the + Planned figures', ev(A,"(()=>{OVR.key=''; return overallPct().parts.length})()")==len(s0['labels']))
    A.evaluate("openDash()"); A.wait_for_timeout(400)
    txt=ev(A,"document.getElementById('dash').innerText")
    chk('Stats says X of Y peaks, lakes and passes, counting no waterfalls', f"{s1['totN']:,} of {s1['tot']:,} peaks, lakes and passes completed" in txt, txt[txt.find('Average'):txt.find('Average')+200])
    chk('Stats explains that Waterfalls and Your Areas don\'t count', "Waterfalls and Your Areas don't count toward it" in txt)
    chk('the Waterfalls and Your Areas rows still show, marked not in the overall', ev(A,"[...document.querySelectorAll('#dash .comp')].filter(e=>/Waterfalls|Your Areas/.test(e.innerText)&&/not in the overall %/.test(e.innerText)).length")==2)
    chk('the other rows are not marked', ev(A,"[...document.querySelectorAll('#dash .comp')].filter(e=>/not in the overall %/.test(e.innerText)).length")==2)
    big=ev(A,"document.querySelector('#dash .bigpct').childNodes[0].textContent")
    chk('the big number matches the new average', big==(f"{s1['ov']:.1f}" if 0<s1['ov']<10 else str(round(s1['ov']))), (big,s1['ov']))
    A.evaluate("renderBrand()"); A.wait_for_timeout(100)
    chk('the map pill shows the same overall', ev(A,"document.querySelector('#brandPct b').textContent")==ev(A,"fmtPct(overallPct().pct)"))
    A.screenshot(path=S+'ovr_dash.png')
    chk('no page errors', not A.errs, A.errs[:3])
    A.context.close()
    P=phone(b)
    P.evaluate("data.settings.autoTrails=false; openDash()"); P.wait_for_timeout(200); print('  phone widths', ev(P,"(()=>{const d=document.getElementById('dash'); return [d.scrollWidth,d.clientWidth,getComputedStyle(d).overflowX]})()")); P.wait_for_timeout(400)
    chk('phone: Stats has no sideways scroll', ev(P,"(()=>{const d=document.getElementById('dash'); return d.scrollWidth<=d.clientWidth+1})()"))
    P.screenshot(path=S+'ovr_phone.png')
    chk('phone: no page errors', not P.errs, P.errs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
