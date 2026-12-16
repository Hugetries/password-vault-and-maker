import json,itertools,http.server,threading,functools,base64,re,pyotp,cv2,numpy as np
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
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:140]))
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
with sync_playwright() as p:
  b=p.chromium.launch(args=['--no-sandbox']);errs=[]
  def dev(vp=None,scheme='light'):
    c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write'],viewport=vp or {'width':1100,'height':900},color_scheme=scheme);c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:errs.append(m.text) if m.type=='error' and 'Failed to load resource' not in m.text else None);pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');W(2500)
  A.click('#addBtn');A.fill('#fSite','gmail.com');A.fill('#fPw','Gm@il2026!');A.click('#fSave');W(400)
  A.click('#t-sync');W(300);ok('2FA shows Off',A.inner_text('#tfaTxt')=='Off')
  A.click('#tfaStart');W(300)
  key=A.inner_text('#tfaKey').replace(' ','');ok('Setup key shown (32 base32 chars)',re.fullmatch('[A-Z2-7]{32}',key) is not None,key)
  src=A.get_attribute('#qrImg','src');img=cv2.imdecode(np.frombuffer(base64.b64decode(src.split(',')[1]),np.uint8),cv2.IMREAD_GRAYSCALE)
  img=cv2.resize(cv2.copyMakeBorder(img,20,20,20,20,cv2.BORDER_CONSTANT,value=255),None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST)
  data,_,_=cv2.QRCodeDetector().detectAndDecode(img)
  ok('QR code decodes to correct otpauth link',data.startswith('otpauth://totp/') and 'secret='+key in data,data)
  A.screenshot(path='t_setup.png',full_page=True)
  A.fill('#tfaCode','000000');A.click('#tfaConfirm');W(300);ok('Wrong setup code refused','not right' in A.inner_text('#tfaErr'))
  totp=pyotp.TOTP(key);A.fill('#tfaCode',fresh(totp));A.click('#tfaConfirm');W(800)
  recs=A.inner_text('#recList').split();ok('8 recovery codes shown',len(recs)==8 and all(re.fullmatch('[A-Z2-9]{5}-[A-Z2-9]{5}',r) for r in recs),recs)
  A.screenshot(path='t_rec.png',full_page=True)
  A.click('#recDone');W(300);ok('Status On',A.inner_text('#tfaTxt').startswith('On · 8'),A.inner_text('#tfaTxt'))
  st=A.evaluate("localStorage.getItem('pwvault-store-v1')");ok('Secret not stored in plain text',key not in st and not any(r in st for r in recs))
  # unlock flow
  A.click('#lockBtn');A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500)
  ok('After master password: code step, vault still hidden',A.is_visible('#codeForm') and not A.is_visible('#vault'))
  A.screenshot(path='t_code.png')
  A.fill('#code','123456');A.click('#codeGo');W(400);ok('Wrong code refused',not A.is_visible('#vault') and 'Wrong code' in A.inner_text('#codeErr'))
  A.fill('#code',fresh(totp));A.click('#codeGo');W(1500);ok('Right code unlocks',A.is_visible('#vault'))
  # recovery code
  A.click('#lockBtn');A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500)
  A.click('#useRec');A.fill('#code',recs[0].lower());A.click('#codeGo');W(1500);ok('Recovery code unlocks (any case)',A.is_visible('#vault'))
  A.click('#lockBtn');A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500)
  A.click('#useRec');A.fill('#code',recs[0]);A.click('#codeGo');W(600);ok('Recovery code works only once',not A.is_visible('#vault'))
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  # leaving during code step
  A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");W(200)
  A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false})")
  ok('Leaving during code step goes back to password',A.is_visible('#lkForm') and not A.is_visible('#codeForm'))
  # code step cannot be skipped by tab switching
  A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500);A.click('#t-make');W(200)
  ok('Make password has no key while code pending',A.input_value('#mkKey')=='')
  A.click('#t-vault');A.fill('#code',fresh(totp));A.click('#codeGo');W(1500)
  # sync to B, B must also ask for code
  A.click('#t-sync');A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
  B=dev({'width':390,'height':844},'dark');B.click('#ghFirst');B.fill('#tok1',TOK);B.click('#tok1Go');W(1500)
  B.fill('#mp','mango river laptop');B.click('#lkGo');W(2500);ok('Synced device also asks for code',B.is_visible('#codeForm'))
  B.screenshot(path='t_code_mobile.png')
  B.fill('#code',fresh(totp));B.click('#codeGo');W(2500);ok('Synced device unlocks with code',B.is_visible('#vault'))
  # attacker removes 2FA via gist without proof
  g=list(GISTS.values())[-1];gs=json.loads(g['files']['password-vault.json']['content'])
  gs['store']['totp']={'del':True,'t':int(__import__('time').time()*1000)+1000};g['files']['password-vault.json']['content']=json.dumps(gs)
  A.click('#syncNow');W(2000);A.click('#t-vault');A.click('#t-sync');W(500)
  ok('Forged "2FA off" from GitHub ignored',A.inner_text('#tfaTxt').startswith('On'),A.inner_text('#tfaTxt'))
  # attacker replaces with own secret (garbage ciphertext)
  gs['store']['totp']={'m':'QUJD'*20,'t':int(__import__('time').time()*1000)+2000};g['files']['password-vault.json']['content']=json.dumps(gs)
  A.click('#syncNow');W(2000);A.click('#t-vault');A.click('#t-sync');W(500)
  ok('Forged 2FA secret from GitHub ignored',A.inner_text('#tfaTxt').startswith('On'),A.inner_text('#tfaTxt'))
  # new recovery codes
  A.fill('#tfaOffCode',fresh(totp));A.click('#tfaNewRec');W(800);r2=A.inner_text('#recList').split();ok('New recovery codes',len(r2)==8 and r2[0]!=recs[0]);A.click('#recDone')
  # turn off on A, spreads to B
  
  A.fill('#tfaOffCode','111111');A.click('#tfaOffGo');W(300);ok('Turn off needs right code',A.inner_text('#tfaTxt').startswith('On'))
  A.fill('#tfaOffCode',fresh(totp));A.click('#tfaOffGo');W(2500);ok('Turned off',A.inner_text('#tfaTxt')=='Off')
  B.click('#t-sync');B.click('#syncNow');W(2000);B.click('#lockBtn');B.fill('#mp','mango river laptop');B.click('#lkGo');W(2500)
  ok('Real "off" spreads to other device',B.is_visible('#vault'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
