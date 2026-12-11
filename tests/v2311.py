import json, sys, re
sys.path.insert(0,'/home/claude/test')
import tlib
from tlib import *
# V23.11: right-click menu (Create Marker / Google Earth), click elsewhere to remove, drag still works
def state(pg):
    return pg.evaluate("""({spot:!!spot, pin:!!document.querySelector('.spotpin'), pop:!!document.querySelector('.spotpop'),
      items:[...document.querySelectorAll('.spotmenu button,.spotmenu a')].map(x=>x.textContent.trim()),
      href:(document.querySelector('.spotmenu a')||{}).href||'', draft:pinDraft?{lon:pinDraft.lon,lat:pinDraft.lat,name:pinDraft.name}:null,
      page:view.detail?view.detail.type:null, pins:data.pins.length, drag:!!(pinDragM&&pinDragM._map),
      ll:spot?spot.ll:null, popll:spot?spot.pop.getLngLat().toArray():null, anchor:(document.querySelector('.spotpop')||{className:''}).className})""")
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=dev(b, name='own'); A.evaluate("data.settings.autoTrails=false; map.jumpTo({center:[-110.80,43.74],zoom:13})"); A.wait_for_timeout(800)
    A.context.route('https://earth.google.com/**', lambda r,q: r.fulfill(status=200, body='<html>earth</html>', headers={'content-type':'text/html'}))
    box=A.evaluate("(()=>{const r=map.getCanvas().getBoundingClientRect();return {x:r.left,y:r.top,w:r.width,h:r.height}})()")
    cx,cy=box['x']+box['w']*0.5, box['y']+box['h']*0.5
    n0=A.evaluate("data.pins.length")
    # 1. right-click shows the pin and the menu, no draft yet
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(500); s=state(A)
    chk('right-click shows a pin and a small menu', s['spot'] and s['pin'] and s['pop'], s)
    chk('menu has Create Marker, Google Earth and Copy Coordinates', s['items']==['📍Create Marker','Google Earth','Copy Coordinates'], s['items'])
    chk('no pin page or draft opens until Create Marker', s['draft'] is None and s['page']!='pin', s)
    ll=A.evaluate(f"(()=>{{const r=map.getCanvas().getBoundingClientRect();const q=map.unproject([{cx}-r.left,{cy}-r.top]);return [q.lng,q.lat]}})()")
    m=re.match(r'https://earth\.google\.com/web/search/([-\d.]+),([-\d.]+)/@([-\d.]+),([-\d.]+),(\d+)a,', s['href'])
    chk('Google Earth link points at the exact clicked spot', bool(m) and abs(float(m.group(1))-ll[1])<1e-5 and abs(float(m.group(2))-ll[0])<1e-5, (s['href'],ll))
    chk('popup sits beside the pin (left anchor in the middle of the map)', 'anchor-left' in s['anchor'], s['anchor'])
    A.screenshot(path='/tmp/v2311_menu.png')
    # 2. left click elsewhere removes it
    A.mouse.click(cx+150,cy+90); A.wait_for_timeout(400); s=state(A)
    chk('left click elsewhere removes the pin and menu', not s['spot'] and not s['pin'] and not s['pop'] and s['draft'] is None, s)
    # 3. Escape removes it too
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(300); A.keyboard.press('Escape'); A.wait_for_timeout(200); s=state(A)
    chk('Escape removes the pin and menu', not s['spot'] and not s['pin'], s)
    # 4. drag the pin before choosing: menu follows, link updates
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(400)
    pb=A.evaluate("(()=>{const r=document.querySelector('.spotpin img').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height*0.35}})()")
    A.mouse.move(pb['x'],pb['y']); A.mouse.down(); A.mouse.move(pb['x']+40,pb['y']+30,steps=8); A.mouse.move(pb['x']+80,pb['y']+60,steps=8); A.mouse.up(); A.wait_for_timeout(500); s=state(A)
    moved=s['ll'] and (abs(s['ll'][0]-ll[0])>1e-4 or abs(s['ll'][1]-ll[1])>1e-4)
    chk('the pin can be dragged and the menu stays open', moved and s['spot'] and s['pop'], s)
    chk('the menu follows the dragged pin', s['popll'] and abs(s['popll'][0]-s['ll'][0])<1e-9 and abs(s['popll'][1]-s['ll'][1])<1e-9, s)
    chk('the Google Earth link follows the dragged pin', f"{s['ll'][1]:.6f},{s['ll'][0]:.6f}" in s['href'], s['href'])
    dragged=s['ll']
    # 5. Google Earth opens a new tab at that spot and closes the menu
    with A.context.expect_page() as np: A.click('.spotmenu a')
    E=np.value; E.wait_for_load_state(); eu=E.url
    chk('Google Earth opens in a new tab at that spot', eu.startswith('https://earth.google.com/web/search/') and f"{dragged[1]:.6f},{dragged[0]:.6f}" in eu, eu)
    E.close(); A.wait_for_timeout(300); s=state(A)
    chk('the menu closes after opening Google Earth', not s['spot'] and not s['pin'], s)
    # 5b. Copy Coordinates copies "lat, lon" of the (dragged) spot and closes the menu
    A.context.grant_permissions(['clipboard-read','clipboard-write'], origin='http://127.0.0.1:8766')
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(400); A.click('.spotmenu button[data-spot=copy]'); A.wait_for_timeout(400)
    clip=A.evaluate("navigator.clipboard.readText()"); want=f"{ll[1]:.6f}, {ll[0]:.6f}"
    chk('Copy Coordinates copies "lat, lon" of the spot', clip==want, (clip,want))
    chk('the menu closes after copying, with a toast', not state(A)['spot'] and want in A.evaluate("$('toast').textContent"), A.evaluate("$('toast').textContent"))
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(400)
    pb=A.evaluate("(()=>{const r=document.querySelector('.spotpin img').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height*0.35}})()")
    A.mouse.move(pb['x'],pb['y']); A.mouse.down(); A.mouse.move(pb['x']+50,pb['y']-40,steps=10); A.mouse.up(); A.wait_for_timeout(400)
    dl=A.evaluate("spot.ll"); A.click('.spotmenu button[data-spot=copy]'); A.wait_for_timeout(300)
    chk('after dragging, Copy Coordinates copies the new spot', A.evaluate("navigator.clipboard.readText()")==f"{dl[1]:.6f}, {dl[0]:.6f}", dl)
    chk('the fallback copier works without the clipboard API', A.evaluate("(async()=>{const o=navigator.clipboard.writeText;navigator.clipboard.writeText=()=>Promise.reject(new Error('no'));const r=await copyText('1.000000, 2.000000');navigator.clipboard.writeText=o;return r})()"))
    # 6. Create Marker opens the new-pin page where the pin was
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(400); A.click('.spotmenu button[data-spot=pin]'); A.wait_for_timeout(600); s=state(A)
    chk('Create Marker opens the new pin page with the pin there', s['draft'] and s['page']=='pin' and abs(s['draft']['lon']-ll[0])<1e-5 and abs(s['draft']['lat']-ll[1])<1e-5 and not s['spot'], s)
    chk('the new pin is draggable (marker shown)', s['drag'], s)
    # 7. drag the draft still works
    pb=A.evaluate("(()=>{const r=document.querySelector('.pindrag img').getBoundingClientRect();return {x:r.left+r.width/2,y:r.top+r.height*0.35}})()")
    A.mouse.move(pb['x'],pb['y']); A.mouse.down(); A.mouse.move(pb['x']-30,pb['y']+20,steps=6); A.mouse.move(pb['x']-60,pb['y']+40,steps=6); A.mouse.up(); A.wait_for_timeout(500); s=state(A)
    chk('dragging the new pin still moves it', s['draft'] and abs(s['draft']['lon']-ll[0])>1e-4, s)
    # 8. click elsewhere discards the unsaved new pin (nothing saved)
    A.mouse.click(cx+200,cy-120); A.wait_for_timeout(500); s=state(A)
    chk('left click elsewhere discards the unsaved new pin', s['draft'] is None and not s['drag'] and s['pins']==n0 and s['page']!='pin', s)
    # 9. a named draft asks first
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(300); A.click('.spotmenu button[data-spot=pin]'); A.wait_for_timeout(400)
    A.evaluate("pinDraft.name='Test Spot'"); A.mouse.click(cx+200,cy-120); A.wait_for_timeout(500)
    dlg=A.evaluate("!$('dlg').hidden")
    chk('a new pin with a name asks before discarding', dlg and state(A)['draft'] is not None, dlg)
    A.click('#dlg [data-dlg="0"]'); A.wait_for_timeout(300)
    chk('choosing Cancel keeps the new pin', state(A)['draft'] is not None, state(A)['draft'])
    A.mouse.click(cx+200,cy-120); A.wait_for_timeout(400)
    A.click('#dlg [data-dlg="1"]'); A.wait_for_timeout(400)
    chk('choosing Discard removes it', state(A)['draft'] is None and state(A)['pins']==n0, state(A))
    # 10. Create Marker then Save Pin saves one pin
    A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(300); A.click('.spotmenu button[data-spot=pin]'); A.wait_for_timeout(400)
    A.evaluate("savePin()"); A.wait_for_timeout(300)
    chk('Save Pin after Create Marker saves one pin', state(A)['pins']==n0+1, state(A)['pins'])
    A.evaluate("data.pins.pop(); touch(); syncPins()")
    # 11. near the right edge the menu opens to the left of the pin
    A.mouse.click(box['x']+box['w']-60,cy,button='right'); A.wait_for_timeout(300); s=state(A)
    chk('near the right edge the menu opens on the left side', 'anchor-right' in s['anchor'], s['anchor'])
    A.keyboard.press('Escape')
    # 12. the route editor's own right-click is untouched (no menu while drawing)
    A.evaluate("startEditor('route',{})"); A.wait_for_timeout(300); A.mouse.click(cx,cy,button='right'); A.wait_for_timeout(300)
    chk('no menu while the route editor is open', not state(A)['spot'], state(A))
    A.evaluate("cancelEditor ? cancelEditor() : null; editor=null; renderSide()") if A.evaluate("typeof cancelEditor==='function'") else A.evaluate("editor=null; renderSide()")
    chk('map style intact, no page errors', A.evaluate("!!map.getLayer('o-bg')") and not A.errs, A.errs[:3])
    # 13. phone: press-and-hold menu, release does not close it, it fits on screen
    P=phone(b); P.evaluate("data.settings.autoTrails=false; map.jumpTo({center:[-110.80,43.74],zoom:13})"); P.wait_for_timeout(600)
    P.evaluate("(()=>{const c=map.getCenter();showSpotMenu([c.lng,c.lat],true)})()"); P.wait_for_timeout(300)
    P.evaluate("map.fire('click',{lngLat:map.getCenter(),point:{x:10,y:10},originalEvent:{target:map.getCanvas()}})")
    chk('phone: the click that ends a press-and-hold does not close the menu', P.evaluate("!!spot"))
    P.evaluate("map.fire('touchend',{originalEvent:{target:map.getCanvas(),touches:[]}}); map.fire('click',{lngLat:map.getCenter(),point:{x:10,y:10},originalEvent:{target:map.getCanvas()}})")
    chk('phone: still open right after lifting the finger', P.evaluate("!!spot"))
    r=P.evaluate("(()=>{const r=document.querySelector('.spotpop').getBoundingClientRect();return [r.left,r.right,r.top,r.bottom,innerWidth]})()")
    chk('phone: the menu fits on screen', r[0]>=0 and r[1]<=r[4], r)
    P.screenshot(path='/tmp/v2311_phone.png')
    P.wait_for_timeout(600); P.evaluate("map.fire('click',{lngLat:map.getCenter(),point:{x:10,y:10},originalEvent:{target:map.getCanvas()}})")
    chk('phone: a later tap elsewhere closes it', not P.evaluate("!!spot"))
    chk('phone: no page errors', not P.errs, P.errs[:3])
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
