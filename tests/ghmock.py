"""A pretend GitHub API (user, private repository, contents file) for the test suites."""
import json,base64,hashlib
TOK='ghp_good';OWNER='Hugetries';NAME='vault-data';FILE='vault.json'
S={'private':True,'file':None,'sha':None,'puts':0,'conflict_once':False}
def _sha(t):return hashlib.sha1((t+str(S['puts'])).encode()).hexdigest()
def api(route):
  req=route.request;u=req.url.replace('https://api.github.com','');hdr={'Access-Control-Allow-Origin':'*','Content-Type':'application/json'}
  if req.method=='OPTIONS':return route.fulfill(status=204,headers={**hdr,'Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'*'})
  if req.headers.get('authorization')!='Bearer '+TOK:return route.fulfill(status=401,headers=hdr,body='{}')
  if u=='/user':return route.fulfill(headers=hdr,body=json.dumps({'login':OWNER}))
  base=f'/repos/{OWNER}/{NAME}'
  if u==base:return route.fulfill(headers=hdr,body=json.dumps({'full_name':f'{OWNER}/{NAME}','private':S['private']}))
  if u==base+'/contents/'+FILE:
    if req.method=='PUT':
      b=json.loads(req.post_data)
      if S['conflict_once']:S['conflict_once']=False;S['puts']+=1;S['sha']=_sha(S['file'] or '');return route.fulfill(status=409,headers=hdr,body='{"message":"conflict"}')
      if S['file'] is not None and b.get('sha')!=S['sha']:return route.fulfill(status=409,headers=hdr,body='{"message":"conflict"}')
      S['puts']+=1;S['file']=base64.b64decode(b['content']).decode();S['sha']=_sha(S['file'])
      return route.fulfill(status=200,headers=hdr,body=json.dumps({'content':{'sha':S['sha']}}))
    if S['file'] is None:return route.fulfill(status=404,headers=hdr,body='{}')
    if 'raw' in (req.headers.get('accept') or ''):return route.fulfill(headers={**hdr,'Content-Type':'text/plain'},body=S['file'])
    enc=base64.b64encode(S['file'].encode()).decode();enc='\n'.join(enc[i:i+60] for i in range(0,len(enc),60))
    return route.fulfill(headers=hdr,body=json.dumps({'encoding':'base64','content':enc,'sha':S['sha'],'size':len(S['file'])}))
  return route.fulfill(status=404,headers=hdr,body='{}')
def remote():return json.loads(S['file'])['store']
def put_remote(st):
  S['puts']+=1;S['file']=json.dumps({'app':'password-vault','v':2,'store':st});S['sha']=_sha(S['file'])

# ---- account keys: captured from the key screen, typed back in at sign-in ----
KEYS={}
def kit(pg,wait=3000):
  """If the account-key screen appears (new account / changed key), remember the key and confirm it."""
  try:pg.wait_for_selector('#kitOv',state='visible',timeout=wait)
  except Exception:return None
  key=pg.inner_text('#kitKey').strip()
  u=(pg.inner_text('#who').strip() if pg.is_visible('#who') and pg.inner_text('#who').strip() else pg.input_value('#acct').strip().lower())
  KEYS[u]=key;pg.check('#kitSaved');pg.click('#kitOk')
  pg.wait_for_selector('#kitOv',state='hidden',timeout=30000);pg.wait_for_timeout(300)
  return key
def setkey(pg):
  u=pg.input_value('#acct').strip().lower()
  pg.evaluate("v=>{document.getElementById('akey').value=v}",KEYS.get(u,''))
def setcpkey(pg):
  pg.evaluate("v=>{document.getElementById('cpKey').value=v}",KEYS.get(pg.inner_text('#who').strip(),''))
