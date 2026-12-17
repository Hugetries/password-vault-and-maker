"""On-device accounts: username + password, separate vaults, nothing that reveals which accounts exist."""
import sys,os,time,http.server,threading,functools
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,S,TOK,kit,setkey,setcpkey
from playwright.sync_api import sync_playwright
CHROME=os.environ.get('CHROME') or None
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:140]))
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);errs=[]
  def dev():
    c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write']);c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  def create(u,pw):
    if A.inner_text('#lkTitle')!='Create account':A.click('#modeLink')
    A.fill('#acct',u);A.fill('#mp',pw);A.fill('#mp2',pw);A.click('#lkGo');kit(A)
  def signin(u,pw,pg=None):
    pg=pg or A;pg.fill('#acct',u);pg.fill('#mp',pw);t=time.time();setkey(pg);pg.click('#lkGo')
    for _ in range(40):
      if pg.is_visible('#vault') or pg.inner_text('#lkErr'):break
      pg.wait_for_timeout(150)
    return time.time()-t
  def clear_fail():A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  ok('Empty device opens on Create account',A.inner_text('#lkTitle')=='Create account' and A.is_visible('#acct'))
  create('Andrew','mango river laptop')
  ok('Account created and signed in',A.is_visible('#vault') and A.inner_text('#who')=='andrew')
  A.click('#addBtn');A.fill('#fSite','andrew-bank');A.fill('#fPw','A#1secret');A.click('#fSave');W(400)
  A.click('#lockBtn');W(300)
  ok('After locking: Sign in with empty username (not remembered)',A.inner_text('#lkTitle')=='Sign in' and A.input_value('#acct')=='')
  ok('Sign-in screen lists no accounts','andrew' not in A.inner_text('#lockScr').lower())
  create('andrew','another long password 9')
  ok('Same username cannot be created twice','already used' in A.inner_text('#lkErr'))
  A.fill('#acct','sister');A.fill('#mp','purple ocean bicycle 42');A.fill('#mp2','purple ocean bicycle 42');A.click('#lkGo');kit(A)
  ok('Second account created',A.is_visible('#vault') and A.inner_text('#who')=='sister')
  ok("Second account cannot see the first account's passwords",'andrew-bank' not in A.inner_text('#list'))
  A.click('#addBtn');A.fill('#fSite','sister-mail');A.fill('#fPw','S#2secret');A.click('#fSave');W(400);A.click('#lockBtn');W(300)
  signin('  ANDREW ','mango river laptop')
  ok('Username is not case-sensitive and ignores spaces',A.is_visible('#vault') and 'andrew-bank' in A.inner_text('#list') and 'sister-mail' not in A.inner_text('#list'))
  A.click('#lockBtn');W(200)
  # nothing on the device names the accounts
  keys=A.evaluate("Object.keys(localStorage)");dump=A.evaluate("JSON.stringify(localStorage)").lower()
  ok('Storage names do not contain usernames',all('andrew' not in k.lower() and 'sister' not in k.lower() for k in keys) and 'andrew' not in dump and 'sister' not in dump,keys)
  # wrong username vs wrong password: same message, similar time
  t1=signin('nobody-here','mango river laptop');e1=A.inner_text('#lkErr');clear_fail()
  t2=signin('andrew','wrong password here');e2=A.inner_text('#lkErr');clear_fail()
  ok('Unknown username and wrong password look the same',e1==e2 and e1.startswith('Sign-in failed'),(e1,e2))
  ok('Unknown username takes about as long as a wrong password',t1>0.4*t2,(round(t1,2),round(t2,2)))
  signin('sister','mango river laptop');ok("One account's password does not open another account",not A.is_visible('#vault'));clear_fail()
  # slow-down counts across usernames
  for u in ('a1x','b2y','c3z','d4w','e5v'):signin(u,'guess guess guess')
  A.wait_for_timeout(300);ok('Guessing many usernames still triggers the slow-down',A.is_visible('#lkWait'),A.inner_text('#lkWait'))
  clear_fail()
  # the username is part of the encryption: a copy under another name does not open with the right password
  A.evaluate("""(()=>{const ks=Object.keys(localStorage).filter(k=>/^pwv2:.+:store$/.test(k));window.__k=ks})()""")
  andrew_store=A.evaluate("""(async()=>{const e=new TextEncoder();const h=await crypto.subtle.digest('SHA-256',e.encode('pwvault-acct-v1|andrew'));let s='';for(const b of new Uint8Array(h))s+=String.fromCharCode(b);const slot=btoa(s).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'').slice(0,22);return localStorage.getItem('pwv2:'+slot+':store')})()""")
  A.evaluate("""(async d=>{const e=new TextEncoder();const h=await crypto.subtle.digest('SHA-256',e.encode('pwvault-acct-v1|thief'));let s='';for(const b of new Uint8Array(h))s+=String.fromCharCode(b);const slot=btoa(s).replace(/\\+/g,'-').replace(/\\//g,'_').replace(/=+$/,'').slice(0,22);localStorage.setItem('pwv2:'+slot+':store',d)})""",andrew_store)
  signin('thief','mango river laptop')
  ok("A copy of andrew's data cannot be opened under another username, even with the right password",not A.is_visible('#vault'))
  clear_fail()
  # sync settings are per account
  signin('andrew','mango river laptop');A.click('#t-sync');A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
  ok('Andrew connected sync',A.is_visible('#syncPill'))
  A.click('#lockBtn');signin('sister','purple ocean bicycle 42');W(800)
  ok("Sister's account has its own (empty) sync settings",not A.is_visible('#syncPill'))
  # remove one account only
  A.click('#t-sync');A.fill('#wipeTxt','DELETE');A.click('#wipeGo');W(500)
  signin('sister','purple ocean bicycle 42');ok('Removed account is gone',not A.is_visible('#vault'));clear_fail()
  signin('andrew','mango river laptop');ok('Other account still works after removing one',A.is_visible('#vault') and 'andrew-bank' in A.inner_text('#list'))
  # new device: needs the same username
  B=dev();B.click('#moreOpts');B.click('#ghFirst');B.click('#tok1Go');W(500)
  ok('Download asks for the username first','username' in B.inner_text('#lkErr').lower(),B.inner_text('#lkErr'))
  B.fill('#acct','andrew');B.fill('#tok1',TOK);B.click('#tok1Go');W(1500)
  ok('After download: Sign in with username kept',B.inner_text('#lkTitle')=='Sign in' and B.input_value('#acct')=='andrew')
  signin('andrew','mango river laptop',B);ok('Synced account opens on the new device',B.is_visible('#vault') and 'andrew-bank' in B.inner_text('#list'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
