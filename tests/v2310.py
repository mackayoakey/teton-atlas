import json, sys, re
sys.path.insert(0,'/home/claude/test')
import tlib
from tlib import *
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b, name='own'); A.evaluate("data.settings.autoTrails=false")
    # 1. round trip of the compact format
    r=A.evaluate("""(async()=>{const pts=[];let sd=7;const rn=()=>(sd=(sd*1103515245+12345)%2147483648)/2147483648;let X=-111.2,Y=43.4,E=2000;for(let i=0;i<300;i++){X+=(rn()-0.3)*0.0006;Y+=(rn()-0.4)*0.0005;E+=Math.round((rn()-0.4)*14);pts.push([Math.round(X*1e5)/1e5,Math.round(Y*1e5)/1e5,E])}
      const o={v:1,n:'RT Trail',d:'2027-01-02',ty:'planned',ni:1,s:[encPts(pts.slice(0,150)),encPts(pts.slice(150))],dc:[[-111.1,43.45]],cp:[],pl:[['Lake X','lake',-111.1,43.4,2500]]};
      const pk=await packTrail(o),back=await unpackTrail(pk),a=o.s.flatMap(decPts),c=back.s.flatMap(decPts);let mx=0,me=0;a.forEach((q,i)=>{mx=Math.max(mx,Math.hypot((q[0]-c[i][0])*81000,(q[1]-c[i][1])*111000));me=Math.max(me,Math.abs(q[2]-c[i][2]))});
      const oldraw=new TextEncoder().encode(JSON.stringify(o));const oldz=await new Response(new Blob([oldraw]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer();
      return {pre:pk[0],len:pk.length,oldLen:b64u(new Uint8Array(oldz)).length+1,n:a.length===c.length,mx,me,meta:[back.n,back.d,back.ty,back.ni,JSON.stringify(back.dc),JSON.stringify(back.pl)],segs:back.s.length}})()""")
    chk("new links start with 'b'", r['pre']=='b', r['pre'])
    chk('round trip keeps every point, within 3 m and 0 m elevation', r['n'] and r['mx']<3 and r['me']==0, r)
    chk('round trip keeps name, date, type, nights, day cuts, places', r['meta']==['RT Trail','2027-01-02','planned',1,'[[-111.1,43.45]]','[["Lake X","lake",-111.1,43.4,2500]]'], r['meta'])
    chk('the same trail is much shorter than the old JSON format', r['len']<r['oldLen']*0.7, (r['len'],r['oldLen']))
    # 2. an old 'z' link (made by the V23.9 method) still opens
    old=A.evaluate("""(async()=>{const o={v:1,n:'Old Link',d:'',ty:'completed',ni:0,s:[encPts([[-111.2,43.4,2000],[-111.19,43.41,2100],[-111.18,43.42,2200]])]};
      const raw=new TextEncoder().encode(JSON.stringify(o));const z=await new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer();return 'z'+b64u(new Uint8Array(z))})()""")
    # 3. open links as a first-time visitor: old z link, new b link, bad links
    def visit(q):
        ctx=b.new_context(viewport={'width':393,'height':852}); V=ctx.new_page(); errs=[]; V.on('pageerror', lambda e: errs.append(str(e)))
        for u,f,ct in LIBS: ctx.route(u, (lambda f,ct: (lambda r,qq: r.fulfill(status=200, body=open(f,'rb').read(), headers={'content-type':ct})))(f,ct))
        V.goto('http://127.0.0.1:8766/index.html?trail='+q); V.wait_for_timeout(4000)
        o=V.evaluate("({name:(document.querySelector('.shv h2')||{}).textContent,bad:/incomplete or damaged/.test(document.body.innerText),locked:document.documentElement.classList.contains('locked')})"); ctx.close(); return o,errs
    o,e=visit(old); chk('an old (z) link still opens, no PIN', o['name']=='Old Link' and not o['locked'] and not e, (o,e[:2]))
    pk=A.evaluate("""(async()=>{const t=data.tracks.find(t=>!t.planned&&t.segments.some(s=>s.pts.length>50));return t?t.id:null})()""")
    big=A.evaluate(f"trailShareURL('track','{pk}')") if pk else None
    if big:
        q=big.split('?trail=')[1]; o,e=visit(q); chk('a real fixture hike link opens (b format), no PIN, no errors', q[0]=='b' and o['name'] and not o['bad'] and not o['locked'] and not e, (q[:1],o,e[:2]))
        print('  fixture hike link length:', len(big))
        # compare with what V23.9 would have produced (tol 4, JSON): the new link must be well under half
        old_len=A.evaluate(f"""(async()=>{{const o=trailShareObj('track','{pk}',{{tol:4,geo:false}});const raw=new TextEncoder().encode(JSON.stringify(o));const z=await new Response(new Blob([raw]).stream().pipeThrough(new CompressionStream('deflate-raw'))).arrayBuffer();return b64u(new Uint8Array(z)).length+1+location.origin.length+location.pathname.length+7}})()""")
        chk('the real hike link is under 60% of the old one', len(big)<old_len*0.6, (len(big),old_len))
    o,e=visit('bAAAA'); chk('a damaged b link shows the friendly message, not a crash', o['bad'] and not e, (o,e[:2]))
    o,e=visit('b'); chk('an empty b link shows the friendly message', o['bad'] and not e, (o,e[:2]))
    chk('no page errors in the main page', not A.errs, A.errs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
