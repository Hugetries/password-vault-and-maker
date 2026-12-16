import sys,os,json,itertools,http.server,threading,functools,time,pyotp
from playwright.sync_api import sync_playwright
import time as _t
_used={}
def fresh(T):
  k=T.secret
  while True:
    st=int(_t.time()//30)
    if _used.get(k,-1)<st:_used[k]=st;return T.at(_t.time())
    _t.sleep(30-_t.time()%30+0.3)

http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT)
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('SAFE' if c else 'VULN',n,str(x)[:150]))
TOK='ghp_good';GISTS={};ids=itertools.count(1)
def api(route):
  req=route.request;u=req.url.replace('https://api.github.com','');hdr={'Access-Control-Allow-Origin':'*','Content-Type':'application/json'}
  if req.method=='OPTIONS':return route.fulfill(status=204,headers={**hdr,'Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'*'})
  if req.headers.get('authorization')!='Bearer '+TOK:return route.fulfill(status=401,headers=hdr,body='{}')
  if u=='/user':return route.fulfill(headers=hdr,body='{"login":"Hugetries"}')
  if u.startswith('/gists?'):return route.fulfill(headers=hdr,body=json.dumps([{'id':k,'files':{n:{} for n in g['files']}} for k,g in GISTS.items()]))
  if u=='/gists':
    b=json.loads(req.post_data);k=str(next(ids));GISTS[k]={'id':k,'files':{n:{'content':f['content'],'truncated':False} for n,f in b['files'].items()}}
    return route.fulfill(status=201,headers=hdr,body=json.dumps(GISTS[k]))
  k=u.split('/')[2]
  if req.method=='PATCH':
    for n,f in json.loads(req.post_data)['files'].items():GISTS[k]['files'][n]={'content':f['content'],'truncated':False}
  return route.fulfill(headers=hdr,body=json.dumps(GISTS[k]))
def gist():g=list(GISTS.values())[-1];return json.loads(g['files']['password-vault.json']['content'])['store']
def put(st):g=list(GISTS.values())[-1];g['files']['password-vault.json']['content']=json.dumps({'app':'password-vault','v':1,'store':st})
now=lambda:int(time.time()*1000)
try:
 with sync_playwright() as p:
   b=p.chromium.launch(args=['--no-sandbox'])
   c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write']);c.route('https://api.github.com/**',api)
   A=c.new_page();W=A.wait_for_timeout;A.goto(URL);W(500)
   def unlock(code=None):
     A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500)
     if code is not None and A.is_visible('#codeForm'):A.fill('#code',code);A.click('#codeGo');W(1500)
   def sync():A.click('#t-sync');W(200);A.click('#syncNow');W(1800);A.click('#t-vault');W(200)
   A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');W(2500)
   A.click('#addBtn');A.fill('#fSite','bank');A.fill('#fPw','OldPass#1');A.click('#fSave');W(300)
   A.click('#addBtn');A.fill('#fSite','gmail');A.fill('#fPw','Gmail#1');A.click('#fSave');W(300)
   A.click('#t-sync');A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
   old=gist();bank_id=[k for k in old if k.startswith('e-')];
   # --- rollback a password
   A.click('#t-vault');A.fill('#q','bank');W(200);A.click('#list button[aria-label=Edit]');W(400);A.fill('#fPw','NewPass#2');A.click('#fSave');W(2500);A.fill('#q','')
   cur=gist();bid=[k for k in cur if k.startswith('e-') and cur[k]['m']!=old.get(k,{}).get('m')][0]
   st=gist();st[bid]=dict(old[bid],t=now()+1000);put(st);sync()
   A.fill('#q','bank');W(200);A.click('#list button[aria-label="Copy password"]');W(300);v=A.evaluate('navigator.clipboard.readText()');A.fill('#q','')
   ok('Rollback: old copy of a password replayed from GitHub is rejected',v=='NewPass#2',v)
   # --- swap: copy gmail record onto bank id
   st=gist();gid=[k for k in st if k.startswith('e-') and k!=bid][0];st[bid]=dict(st[gid],t=now()+1500);put(st);sync()
   ok('Swap: record copied to another id is rejected',A.inner_text('#list').count('gmail')==1 and 'bank' in A.inner_text('#list'),A.inner_text('#list').replace('\n',' ')[:80])
   # --- unsigned delete
   st=gist();st[gid]={'del':True,'t':now()+2000};put(st);sync()
   ok('Unsigned delete from GitHub is rejected','gmail' in A.inner_text('#list'))
   # --- 2FA: on, capture, new codes, replay old
   A.click('#t-sync');A.click('#tfaStart');W(300);key=A.inner_text('#tfaKey').replace(' ','');T=pyotp.TOTP(key)
   A.fill('#tfaCode',fresh(T));A.click('#tfaConfirm');W(1000);rec1=A.inner_text('#recList').split();A.click('#recDone');W(1500);sync()
   totp_old=gist()['totp']
   A.click('#t-sync');A.fill('#tfaOffCode',fresh(T));A.click('#tfaNewRec');W(1000);A.click('#recDone');W(1500);sync()
   st=gist();st['totp']=dict(totp_old,t=now()+2500);put(st);sync()
   A.click('#lockBtn');A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500);A.click('#useRec');A.fill('#code',rec1[1]);A.click('#codeGo');W(1500)
   ok('Replay: old (revoked) recovery codes restored from GitHub do not work',not A.is_visible('#vault'))
   if not A.is_visible('#vault'):
     A.evaluate("localStorage.removeItem('pwvault-fail-v1')");A.fill('#code','');A.click('#useRec') if 'Recovery' in A.inner_text('#codeLbl') else None
     A.fill('#code',fresh(T));A.click('#codeGo');W(1500)
   # --- 2FA off-proof replay: off, capture tombstone, on again, replay
   A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
   A.click('#t-sync');A.fill('#tfaOffCode',fresh(T));A.click('#tfaOffGo');W(2000);sync();off_old=gist()['totp']
   A.click('#t-sync');W(500);A.click('#tfaStart');W(300);key2=A.inner_text('#tfaKey').replace(' ','');T2=pyotp.TOTP(key2);A.fill('#tfaCode',fresh(T2));A.click('#tfaConfirm');W(1000);A.click('#recDone');W(1500);sync()
   st=gist();st['totp']=dict(off_old,t=now()+3000);put(st);sync()
   A.click('#t-sync');W(300);ok('Replay: old "2FA off" record cannot switch 2FA off again',A.inner_text('#tfaTxt').startswith('On'),A.inner_text('#tfaTxt'))
   # --- TOTP code reuse
   A.click('#lockBtn');code=fresh(T2);A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500);A.fill('#code',code);A.click('#codeGo');W(1500)
   A.click('#lockBtn');A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500);A.fill('#code',code);A.click('#codeGo');W(1500)
   ok('Same 6-digit code cannot be used twice',not A.is_visible('#vault'))
   b.close()
except Exception as e:
  import traceback;print("STOPPED:",str(e).splitlines()[0],[l for l in traceback.format_exc().splitlines() if "vapt2.py" in l][-1:])
srv.shutdown()
for x in R:print(*x)
