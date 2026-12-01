import json, hashlib, base64, re, http.server, threading, functools
from urllib.parse import urlparse
ROOT='/home/claude/teton-atlas'
class Repo:
    def __init__(s, owner='mackayoakey', name='teton-atlas-data', visible=None):
        s.owner, s.name = owner, name; s.files={}; s.blobs={}; s.commits=0; s.log=[]
        s.visible = visible   # list of full names the token can see; None = this repo
        s.pause_put=None
    def put_file(s, path, text):
        sha=hashlib.sha1(text.encode()+str(s.commits).encode()).hexdigest(); s.blobs[sha]=text; s.files[path]=sha; s.commits+=1; return sha
    def handle(s, route, req):
        u=urlparse(req.url); path=u.path; m=req.method
        full=f'/repos/{s.owner}/{s.name}'
        vis = s.visible if s.visible is not None else [f'{s.owner}/{s.name}']
        can = f'{s.owner}/{s.name}'.lower() in [v.lower() for v in vis]
        def j(code, obj): route.fulfill(status=code, body=json.dumps(obj), headers={'content-type':'application/json','access-control-allow-origin':'*'})
        if path=='/user': return j(200, {'login':'mackayoakey'})
        if path=='/user/repos': return j(200, [{'full_name':v} for v in vis])
        if not path.lower().startswith(full.lower()) or not can: return j(404, {'message':'Not Found'})
        rest=path[len(full):]
        if rest=='' : return j(200, {'full_name':f'{s.owner}/{s.name}'})
        if rest.startswith('/git/blobs/'):
            sha=rest.split('/')[-1]; return route.fulfill(status=200, body=s.blobs[sha], headers={'access-control-allow-origin':'*'})
        mm=re.match(r'/contents/(.*)$', rest); p=mm.group(1)
        if m=='GET':
            items=[{'name':k.split('/')[-1],'sha':v} for k,v in s.files.items() if k.rsplit('/',1)[0]==p]
            return j(200, items) if items else j(404, {})
        if m=='PUT':
            b=json.loads(req.post_data); cur=s.files.get(p)
            if (cur or None)!=(b.get('sha') or None): s.log.append(('409',p)); return j(409, {'message':'conflict'})
            text=base64.b64decode(b['content']).decode('utf-8') if not p.endswith('.jpg') else b['content']
            sha=s.put_file(p, text); s.log.append(('put',p)); return j(200, {'content':{'sha':sha}})
        j(405,{})
def serve():
    h=functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT)
    class Q(h.func):
        def log_message(self,*a): pass
    srv=http.server.ThreadingHTTPServer(('127.0.0.1',8766),functools.partial(Q, directory=ROOT)); threading.Thread(target=srv.serve_forever,daemon=True).start()
