"""Make password inside the Add/Edit panel, with site and username."""
import sys,os,http.server,threading,functools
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
  def dev(vp=None):
    c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write'],viewport=vp or {'width':1100,'height':900});c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  ok('No separate Make password tab',A.locator('#t-make').count()==0)
  ok('Lock screen shows no Sync & security tab',not A.is_visible('#tabs') and not A.is_visible('#t-sync'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');kit(A)
  ok('Tabs appear inside the unlocked vault',A.is_visible('#t-sync') and A.inner_text('#t-vault').strip()=='Passwords')
  A.click('#addBtn');W(200)
  ok('Maker is inside the Add password panel',A.is_visible('#mkBox') and A.is_visible('#plain'))
  ok('Without a key it says how to make one',A.is_visible('#mkNoKey'))
  A.fill('#plain','gmail andrew');W(800);ok('Without a key nothing is filled in',A.input_value('#fPw')=='')
  A.click('#fCancel');A.click('#t-sync');A.click('#newKey');W(600);key=A.input_value('#mkKey')
  ok('Key made in Sync & security',key.startswith('key1.'))
  A.click('#t-vault');A.click('#addBtn');W(200);ok('Key hint hidden once a key exists',not A.is_visible('#mkNoKey'))
  A.fill('#fSite','gmail.com');A.fill('#fUser','andrewwijaya555@gmail.com')
  A.click('#suggest');W(1500)
  ok('Suggest uses site + username',A.input_value('#plain')=='gmail.com andrewwijaya555@gmail.com',A.input_value('#plain'))
  made=A.inner_text('#outPw');ok('Made password fills the password box',len(made)==20 and A.input_value('#fPw')==made,made)
  A.evaluate("()=>{const r=document.getElementById('len');r.value=28;r.dispatchEvent(new Event('input'))}");W(1500)
  made28=A.inner_text('#outPw');ok('Length change remakes it',len(made28)==28 and A.input_value('#fPw')==made28)
  A.click('#fSave');W(600)
  t=A.inner_text('#list');ok('Card shows site, username and "Made from key"','gmail.com' in t and 'andrewwijaya555@gmail.com' in t and 'Made from key' in t,t.replace('\n',' ')[:120])
  A.click('#list button[aria-label="Copy password"]');W(300);ok('Saved password is the made one',A.evaluate('navigator.clipboard.readText()')==made28)
  A.click('#list button[aria-label="Show keys"]');W(300);ok('Keys view shows the plain text used','gmail.com andrewwijaya555@gmail.com' in A.inner_text('#list') and '28 characters' in A.inner_text('#list'))
  A.click('#list button[aria-label="Edit"]');W(2000)
  ok('Edit remembers plain text and length',A.input_value('#plain')=='gmail.com andrewwijaya555@gmail.com' and A.input_value('#len')=='28' and A.input_value('#fPw')==made28)
  A.fill('#fNote','work account');A.click('#fSave');W(600);ok('Editing other fields keeps "Made from key"','Made from key' in A.inner_text('#list'))
  A.click('#list button[aria-label="Edit"]');W(1500);A.fill('#fPw','HandTyped#99');A.click('#fSave');W(600)
  ok('Typing your own password removes "Made from key"','Made from key' not in A.inner_text('#list'))
  A.click('#addBtn');A.fill('#fSite','shopee');A.fill('#plain','shopee andrew');W(1500);mp_=A.inner_text('#outPw');A.click('#fGen');W(100)
  ok('Generate (random) replaces a made password',A.input_value('#fPw')!=mp_ and len(A.input_value('#fPw'))==20)
  A.click('#fSave');W(500);ok('Random password saved without tag',A.inner_text('#list').count('Made from key')==0)
  A.click('#t-sync');W(200);A.click('#lockBtn');W(300)
  ok('Locking from Sync & security hides it again',not A.is_visible('#tabs') and not A.is_visible('#v-sync') and A.is_visible('#lockScr'))
  # phone Back button
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(3000)
  A.click('#addBtn');W(200);A.go_back();W(300)
  ok('Back closes the Add password panel',not A.is_visible('#ov') and A.is_visible('#vault'))
  A.click('#t-sync');W(200);A.go_back();W(300)
  ok('Back from Sync & security returns to Passwords',A.is_visible('#v-vault') and not A.is_visible('#v-sync') and A.is_visible('#vault'))
  A.go_back();W(300)
  ok('First Back on Passwords only warns',A.is_visible('#vault') and 'back again' in A.inner_text('#toast').lower())
  A.go_back();W(400)
  ok('Second Back locks',A.is_visible('#lockScr') and not A.is_visible('#vault'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(3000)
  A.click('#addBtn');A.click('#fCancel');W(200);A.click('#t-sync');A.click('#t-vault');W(200);A.go_back();W(300)
  ok('Buttons keep Back in step (Cancel, tab switches)',A.is_visible('#vault') and not A.is_visible('#ov') and 'back again' in A.inner_text('#toast').lower())
  A.click('#lockBtn');W(200)
  # mobile layout of the panel
  M=dev({'width':390,'height':844});M.fill('#acct','andrew');M.fill('#mp','mango river laptop');M.fill('#mp2','mango river laptop');M.click('#lkGo');kit(M);M.wait_for_timeout(2500)
  M.click('#t-sync');M.click('#newKey');M.wait_for_timeout(500);M.click('#t-vault');M.click('#addBtn');M.fill('#fSite','gmail');M.fill('#fUser','andrew');M.click('#suggest');M.wait_for_timeout(1500)
  M.screenshot(path='/tmp/make_mobile.png',full_page=False);A.screenshot(path='/tmp/make_desktop.png')
  ok('Panel fits a phone screen',M.evaluate("document.documentElement.scrollWidth<=window.innerWidth"))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
