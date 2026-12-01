import json, sys, time
sys.path.insert(0,'.')
from mock import Repo, serve
from playwright.sync_api import sync_playwright
atlas=json.load(open('/home/claude/teton-atlas-data/data/atlas.json'))
# Keep the fixture stable as the user's real data changes: no synced trail areas, Tetons Hikes Only on (what the suites were written for)
atlas['data']['tiles']=[]; atlas['data'].setdefault('settings',{})['tetonsOnly']=True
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
    pre += "localStorage.setItem('teton-auth-v1', JSON.stringify({at:Date.now(),until:Date.now()+6048e5}));"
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
