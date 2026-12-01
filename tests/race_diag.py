import json, sys, time
sys.path.insert(0,'/home/claude/test')
import mock; mock.serve()
import two_helpers as H
from playwright.sync_api import sync_playwright
atlas=H.atlas; seed={'savedAt':atlas['savedAt'],'data':atlas['data'],'refs':None}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    A=H.device(b,'devA',seed); Bd=H.device(b,'devB',seed)
    # Real collision: another device uploads after A has read GitHub but before A writes (done inside the mock, no nested calls)
    orig=H.R.handle; state={'done':False}
    def handle(route, req):
        if req.method=='PUT' and req.url.endswith('/contents/data/atlas.json') and not state['done']:
            state['done']=True
            cur=json.loads(H.R.blobs[H.R.files['data/atlas.json']])
            cur['data']['pins'].append({'id':'pinB_mid','lat':43.6,'lon':-110.75,'type':'other','status':'been','name':'B mid'})
            cur['savedAt']=cur['data']['editedAt']=int(time.time()*1000)
            H.R.put_file('data/atlas.json', json.dumps(cur))
        return orig(route, req)
    H.R.handle=handle; A.context.unroute('https://api.github.com/**'); A.context.route('https://api.github.com/**', handle)
    n409=sum(1 for x in H.R.log if x[0]=='409')
    H.edit(A, "data.pins.push({id:'pinA_mid',lat:43.6,lon:-110.7,type:'other',status:'been',name:'A mid'})"); msg=H.sync(A)
    Bd.context.unroute('https://api.github.com/**'); Bd.context.route('https://api.github.com/**', orig); H.sync(Bd)
    st=[H.ev(pg,"['pinA_mid','pinB_mid'].every(id=>data.pins.some(q=>q.id===id))") for pg in (A,Bd)]
    H.check('real upload collision: conflict detected, merged and retried; both pins everywhere', st==[True,True] and sum(1 for x in H.R.log if x[0]=='409')>n409 and msg.startswith('Synced'), (st, msg, H.R.log[-5:]))
    # GitHub copy itself has both
    gh=json.loads(H.R.blobs[H.R.files['data/atlas.json']])['data']
    H.check('GitHub copy has both pins', all(any(q['id']==i for q in gh['pins']) for i in ['pinA_mid','pinB_mid']))
    b.close()
    # ---------- setup problems ----------
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    def try_cfg(cfg, visible, label, expect):
        H.R.visible=visible; H.R.handle=orig
        pg=H.device(b,'devX',seed,cfg); msg=H.sync(pg); saved=H.ev(pg,"JSON.parse(localStorage.getItem('teton-sync-v1'))")
        ok=expect(msg, saved); H.check(label, ok, (msg[:230], {k:saved[k] for k in ('owner','repo')}))
        pg.context.close()
    base=dict(H.CFG)
    try_cfg(dict(base, token='github_pat_x'), ['mackayoakey/personal-bests-data'], 'token for another app: says which repos it can see and how to fix',
        lambda m,s: 'personal-bests-data' in m and 'teton-atlas-data' in m and 'edit the token' in m)
    try_cfg(dict(base, token='github_pat_x'), [], 'token with no repos: says so',
        lambda m,s: 'no repositories' in m)
    try_cfg(dict(base, repo='teton-atlas-dat'), ['mackayoakey/teton-atlas-data'], 'typo in repo name: corrected automatically and synced',
        lambda m,s: m.startswith('Synced') and s['repo']=='teton-atlas-data')
    try_cfg(dict(base, owner='mackayoakey ', repo=' teton-atlas-data ', token=' "github_pat_x" '), None, 'stray spaces / quotes: cleaned and synced',
        lambda m,s: m.startswith('Synced') and s['owner']=='mackayoakey' and s['token']=='github_pat_x')
    try_cfg(dict(base, owner='', repo='https://github.com/mackayoakey/teton-atlas-data.git'), None, 'pasted the repo URL: understood',
        lambda m,s: m.startswith('Synced') and s['owner']=='mackayoakey' and s['repo']=='teton-atlas-data')
    b.close()
print(f"\n{sum(r for _,r in H.results)}/{len(H.results)} passed")
