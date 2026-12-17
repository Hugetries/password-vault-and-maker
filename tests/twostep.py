import json,itertools,http.server,threading,functools,base64,re,pyotp,cv2,numpy as np
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,remote,put_remote,S,TOK,kit,setkey,setcpkey
CHROME=os.environ.get('CHROME') or None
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

with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);errs=[]
  def dev(vp=None,scheme='light'):
    c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write'],viewport=vp or {'width':1100,'height':900},color_scheme=scheme);c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:errs.append(m.text) if m.type=='error' and 'Failed to load resource' not in m.text else None);pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');kit(A)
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
  st=A.evaluate("localStorage.getItem(Object.keys(localStorage).find(k=>/^pwv2:.+:store$/.test(k)))");ok('Secret not stored in plain text',key not in st and not any(r in st for r in recs))
  # sign-in: password and code on one screen, one generic error
  A.click('#lockBtn');W(200)
  ok('Sign-in screen shows no code box before the plain text and key are right',A.is_visible('#mp') and not A.is_visible('#code') and not A.is_visible('#vault') and A.inner_text('#lkTitle')=='Sign in')
  ok('Sign-in screen does not mention GitHub, vault or two-step',all(w not in A.inner_text('#lockScr').lower() for w in ('github','two-step','master','backup','authenticator')),A.inner_text('#lockScr'))
  A.screenshot(path='t_code.png')
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(400);ok('Code is required',not A.is_visible('#vault') and 'code' in A.inner_text('#lkErr'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("v=>{document.getElementById('code').value=v}",'123456');setkey(A);A.click('#lkGo');W(3000);e1=A.inner_text('#lkErr')
  ok('Wrong code refused',not A.is_visible('#vault') and 'code did not work' in e1,e1)
  A.fill('#acct','andrew');A.fill('#mp','wrong password here!');A.evaluate("v=>{document.getElementById('code').value=v}",fresh(totp));setkey(A);A.click('#lkGo');W(3000);e2=A.inner_text('#lkErr')
  ok('Wrong password gives a generic message (no hint which part)',e2.startswith('Sign-in failed') and 'password' not in e2.lower() and 'code' not in e2.lower(),e2)
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("v=>{document.getElementById('code').value=v}",fresh(totp));setkey(A);A.click('#lkGo');W(3000);ok('Right password + code unlocks',A.is_visible('#vault'))
  # recovery code
  A.click('#lockBtn');A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("document.getElementById('useRec').click()");A.evaluate("v=>{document.getElementById('code').value=v}",recs[0].lower());setkey(A);A.click('#lkGo');W(3000);ok('Recovery code unlocks (any case)',A.is_visible('#vault'))
  A.click('#lockBtn');A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("document.getElementById('useRec').click()");A.evaluate("v=>{document.getElementById('code').value=v}",recs[0]);setkey(A);A.click('#lkGo');W(3000);ok('Recovery code works only once',not A.is_visible('#vault'))
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  # leaving the app wipes what was typed on the sign-in screen
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("v=>{document.getElementById('code').value=v}",'12')
  A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");W(200);A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");W(200)
  ok('Quick switch to the authenticator app keeps what was typed',A.input_value('#mp')=='mango river laptop' and A.input_value('#code')=='12')
  A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");W(200);A.evaluate("window._dn=Date.now;Date.now=()=>window._dn()+121000");A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");W(200);A.evaluate("Date.now=window._dn")
  ok('Away more than 2 minutes clears the sign-in form',A.input_value('#mp')=='' and A.input_value('#code')=='')
  ok('Sync & security not reachable before sign-in',not A.is_visible('#tabs') and not A.is_visible('#v-sync') and A.input_value('#mkKey')=='')
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("v=>{document.getElementById('code').value=v}",fresh(totp));setkey(A);A.click('#lkGo');W(3000)
  # sync to B, B must also ask for code
  A.click('#t-sync');A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
  B=dev({'width':390,'height':844},'dark');B.click('#moreOpts');B.click('#ghFirst');B.fill('#tok1',TOK);B.fill('#acct','andrew');B.click('#tok1Go');W(1500)
  B.fill('#acct','andrew');B.fill('#mp','mango river laptop');setkey(B);B.click('#lkGo');W(3000);ok('Synced device also needs the code (box appears after plain text + key)',B.is_visible('#code') and not B.is_visible('#vault') and 'code' in B.inner_text('#lkErr'))
  B.screenshot(path='t_code_mobile.png')
  B.evaluate("v=>{document.getElementById('code').value=v}",fresh(totp));B.click('#lkGo');W(3000);ok('Synced device unlocks with code',B.is_visible('#vault'))
  # attacker removes 2FA via the repository without proof
  gs={'store':remote()}
  gs['store']['totp']={'del':True,'t':int(__import__('time').time()*1000)+1000};put_remote(gs['store'])
  A.click('#syncNow');W(2000);A.click('#t-vault');A.click('#t-sync');W(500)
  ok('Forged "2FA off" from GitHub ignored',A.inner_text('#tfaTxt').startswith('On'),A.inner_text('#tfaTxt'))
  # attacker replaces with own secret (garbage ciphertext)
  gs['store']['totp']={'m':'QUJD'*20,'t':int(__import__('time').time()*1000)+2000};put_remote(gs['store'])
  A.click('#syncNow');W(2000);A.click('#t-vault');A.click('#t-sync');W(500)
  ok('Forged 2FA secret from GitHub ignored',A.inner_text('#tfaTxt').startswith('On'),A.inner_text('#tfaTxt'))
  # new recovery codes
  A.fill('#tfaOffCode',fresh(totp));A.click('#tfaNewRec');W(800);r2=A.inner_text('#recList').split();ok('New recovery codes',len(r2)==8 and r2[0]!=recs[0]);A.click('#recDone')
  # turn off on A, spreads to B
  
  A.fill('#tfaOffCode','111111');A.click('#tfaOffGo');W(300);ok('Turn off needs right code',A.inner_text('#tfaTxt').startswith('On'))
  A.fill('#tfaOffCode',fresh(totp));A.click('#tfaOffGo');W(2500);ok('Turned off',A.inner_text('#tfaTxt')=='Off')
  B.click('#t-sync');B.click('#syncNow');W(2000);B.click('#lockBtn');B.fill('#acct','andrew');B.fill('#mp','mango river laptop');setkey(B);B.click('#lkGo');W(2500)
  ok('Real "off" spreads to other device',B.is_visible('#vault'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
