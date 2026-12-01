import json, sys, time
sys.path.insert(0,'.')
from mock import Repo, serve
from playwright.sync_api import sync_playwright
serve()
atlas=json.load(open('/home/claude/teton-atlas-data/data/atlas.json'))
history=open('/home/claude/teton-atlas-data/data/history.json').read()
R=Repo(); R.put_file('data/atlas.json', json.dumps(atlas)); R.put_file('data/photos.json', json.dumps({'photos':{}})); R.put_file('data/history.json', history)
results=[]
def check(name, cond, info=''):
    results.append((name, bool(cond))); print(('PASS ' if cond else 'FAIL ')+name, info if not cond else '')
CFG={'owner':'mackayoakey','repo':'teton-atlas-data','dir':'data','branch':'main','token':'github_pat_test'}
def device(b, name, local=None, cfg=CFG):
    ctx=b.new_context(); pg=ctx.new_page(); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    ctx.route('https://api.github.com/**', R.handle)
    pre = "localStorage.clear();"
    if local is not None: pre += f"localStorage.setItem('teton-atlas-v1', {json.dumps(json.dumps(local))});"
    if cfg: pre += f"localStorage.setItem('teton-sync-v1', {json.dumps(json.dumps(cfg))});"
    pre += f"localStorage.setItem('teton-device-v1', JSON.stringify({{id:'{name}', name:'{name}'}}));"
    ctx.add_init_script(f"if(!sessionStorage.getItem('init')){{sessionStorage.setItem('init',1);{pre}}}")
    pg.goto('http://127.0.0.1:8766/index.html'); pg.wait_for_timeout(2500); waitsync(pg)
    pg.errs=errs; return pg
def waitsync(pg):
    for _ in range(200):
        if pg.evaluate("!sync.busy && !(typeof syncSoon.tm!=='undefined' && false)"): break
        pg.wait_for_timeout(100)
def sync(pg):
    waitsync(pg); pg.evaluate("syncNow()"); pg.wait_for_timeout(200); waitsync(pg)
    return pg.evaluate("sync.msg")
def ev(pg, js): return pg.evaluate(js)
def edit(pg, js):   # change data, mark it edited (like the UI does), and don't let the debounce sync fire on its own
    pg.evaluate(f"(()=>{{ {js}; touch({{noRender:true}}); clearTimeout(syncSoon.tm); }})()")
local_seed={'savedAt':atlas['savedAt'],'data':atlas['data'],'refs':None}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=device(b,'devA',local_seed); B=device(b,'devB',local_seed)
    c0=R.commits
    check('both start synced, nothing re-uploaded', sync(A).startswith('Synced') and sync(B).startswith('Synced') and R.commits==c0, (A.evaluate('sync.msg'), R.commits-c0, R.log[-4:]))
    t0,t1,t2 = [ev(A,f"data.tracks[{i}].id") for i in range(3)]
    p0,p1 = ev(A,"data.pins[0].id"), ev(A,"data.pins[1].id")
    # ---- branch off: both devices edit before either syncs ----
    edit(A, f"data.tracks.find(t=>t.id==='{t0}').name='Renamed on A'; data.pins=data.pins.filter(x=>x.id!=='{p0}'); data.range=[[-111,43.5],[-110.6,43.5],[-110.6,44],[-111,44],[-111,43.5]]")
    B.wait_for_timeout(30)
    edit(B, f"data.tracks.find(t=>t.id==='{t0}').rating=5; data.tracks.find(t=>t.id==='{t1}').notes='Note from B'; data.pins.push({{id:'newpinB',lat:43.7,lon:-110.8,type:'other',status:'been',name:'Pin from B'}})")
    sync(A); sync(B); sync(A)
    for nm,pg in [('A',A),('B',B)]:
        st=ev(pg, f"(()=>{{const x=data.tracks.find(t=>t.id==='{t0}'),y=data.tracks.find(t=>t.id==='{t1}');return [x.name,x.rating,y.notes,data.pins.some(q=>q.id==='{p0}'),data.pins.some(q=>q.id==='newpinB'),!!(data.range&&data.range.length===5)]}})()")
        check(f'{nm}: both devices\' edits combined (rename A, rating B, note B, pin deleted A, pin added B, outline A)', st==['Renamed on A',5,'Note from B',False,True,True], st)
    c1=R.commits; sync(A); sync(B); sync(A)
    check('settled: further syncs upload nothing', R.commits==c1, R.log[-6:])
    # ---- same field changed on both: newest wins ----
    edit(A, f"data.tracks.find(t=>t.id==='{t2}').name='Old name from A'"); A.wait_for_timeout(50)
    edit(B, f"data.tracks.find(t=>t.id==='{t2}').name='Newer name from B'")
    sync(A); sync(B); sync(A)
    check('same field on both: newer edit wins on both devices', ev(A,f"data.tracks.find(t=>t.id==='{t2}').name")==ev(B,f"data.tracks.find(t=>t.id==='{t2}').name")=='Newer name from B', (ev(A,f"data.tracks.find(t=>t.id==='{t2}').name"), ev(B,f"data.tracks.find(t=>t.id==='{t2}').name")))
    # ---- outline edited on both: newest wins; outline edited on one only: taken everywhere ----
    edit(B, "data.range=[[-111.1,43.4],[-110.5,43.4],[-110.5,44.1],[-111.1,44.1],[-111.1,43.4]]")
    sync(B); sync(A)
    check('outline edited on B reaches A', ev(A,"JSON.stringify(data.range)")==ev(B,"JSON.stringify(data.range)") and ev(A,"data.range[0][0]")==-111.1)
    # ---- delete vs edit: edit kept ----
    edit(A, f"(()=>{{const t=data.tracks.find(t=>t.id==='{t1}'); trashPut('track', t); matchTrack({{id:t.id,segments:[]}});}})()")
    edit(B, f"data.tracks.find(t=>t.id==='{t1}').notes='Edited on B after A deleted'")
    sync(A); sync(B); sync(A)
    check('deleted on A but edited on B: the edit is kept on both', ev(A,f"(data.tracks.find(t=>t.id==='{t1}')||{{}}).notes")==ev(B,f"(data.tracks.find(t=>t.id==='{t1}')||{{}}).notes")=='Edited on B after A deleted')
    # ---- plain delete propagates, with its visits, even after B re-matched (new visit ids) ----
    vb=ev(B,f"Object.values(data.visits).flat().filter(v=>v.trackId==='{t0}').length")
    edit(A, f"(()=>{{const t=data.tracks.find(t=>t.id==='{t0}'); trashPut('track', t); matchTrack({{id:t.id,segments:[]}});}})()")
    B.evaluate("for (const l of Object.values(data.visits)) for (const v of l) v.vid=uid()"); B.evaluate("touch({noRender:true}); clearTimeout(syncSoon.tm)")
    sync(A); sync(B); sync(A)
    st=[(ev(pg,f"data.tracks.some(t=>t.id==='{t0}')"), ev(pg,f"Object.values(data.visits).flat().filter(v=>v.trackId==='{t0}').length"), ev(pg,f"data.trash.some(x=>x.item&&x.item.id==='{t0}')")) for pg in (A,B)]
    check(f'deleted hike gone on both, its {vb} visits too, and in Deleted Items', st==[(False,0,True),(False,0,True)], st)
    c2=R.commits; sync(A); sync(B); sync(A); sync(B)
    check('settled again: no ping-pong uploads', R.commits==c2, R.log[-6:])
    # ---- simultaneous upload: one gets a conflict, merges and retries ----
    edit(A, "data.pins.push({id:'pinA2',lat:43.6,lon:-110.7,type:'other',status:'been',name:'A2'})")
    edit(B, "data.pins.push({id:'pinB2',lat:43.6,lon:-110.75,type:'other',status:'been',name:'B2'})")
    A.evaluate("syncNow()"); B.evaluate("syncNow()"); waitsync(A); waitsync(B); sync(A)
    st=[ev(pg,"['pinA2','pinB2'].every(id=>data.pins.some(q=>q.id===id))") for pg in (A,B)]
    check('uploads at the same moment: both pins on both devices', st==[True,True], (st, [x for x in R.log if x[0]=='409'][-3:]))
    # ---- an edit made during an upload is not lost ----
    A.evaluate("(async()=>{ const orig=syncWrite; window.__w=0; syncWrite=async (...a)=>{ if(a[1]==='atlas.json'&&!window.__w){window.__w=1; data.pins.push({id:'pinDuring',lat:43.61,lon:-110.71,type:'other',status:'been',name:'during'}); touch({noRender:true}); clearTimeout(syncSoon.tm);} return orig(...a); }; })()")
    edit(A, "data.pins[0].name='trigger'"); sync(A)
    check('edit made while uploading stays waiting', ev(A,"sync.st.pending")==True)
    sync(A); sync(B)
    check('...and reaches the other device on the next sync', ev(B,"data.pins.some(q=>q.id==='pinDuring')"))
    # ---- third computer: never synced, has its own outline and an extra hike ----
    own=json.loads(json.dumps(atlas['data'])); own['range']=[[-111.2,43.3],[-110.4,43.3],[-110.4,44.2],[-111.2,44.2],[-111.2,43.3]]
    own['tracks'].append({'id':'onlyOnC','name':'Hike only on C','date':'2026-08-01','segments':[{'src':'manual','pts':[[-110.8,43.7],[-110.79,43.71]]}]})
    own['editedAt']=int(time.time()*1000)
    C=device(b,'devC',{'savedAt':own['editedAt'],'data':own,'refs':None}); sync(C); sync(A); sync(B)
    for nm,pg in [('A',A),('B',B),('C',C)]:
        st=ev(pg,"[data.tracks.some(t=>t.id==='onlyOnC'), data.range&&data.range[0][0], data.pins.some(q=>q.id==='newpinB'), data.pins.some(q=>q.id==='pinDuring')]")
        check(f'{nm}: first sync of a never-synced computer keeps its outline + hike and gets everything else', st==[True,-111.2,True,True], st)
    print('page errors', A.errs[:2], B.errs[:2], C.errs[:2])
    print("409 conflicts seen:", sum(1 for x in R.log if x[0]=="409"), "commits:", R.commits)
    b.close()
print(f"\n{sum(r for _,r in results)}/{len(results)} passed")
