"""Sign-in with username + plain text + account key (key never stored on the device)."""
import sys,os,http.server,threading,functools,tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,S,TOK,kit,setkey,setcpkey,KEYS
from playwright.sync_api import sync_playwright
CHROME=os.environ.get('CHROME') or None
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:140]))
TMP=tempfile.mkdtemp()
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);errs=[]
  def dev():
    c=b.new_context(service_workers='block',accept_downloads=True,permissions=['clipboard-read','clipboard-write']);c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  dump=lambda pg:pg.evaluate("JSON.stringify(localStorage)").upper().replace('-','')
  def signin(pg,u,pt,key):
    pg.fill('#acct',u);pg.fill('#mp',pt);pg.evaluate("v=>{document.getElementById('akey').value=v}",key);pg.click('#lkGo')
    for _ in range(40):
      if pg.is_visible('#vault') or pg.inner_text('#lkErr'):break
      pg.wait_for_timeout(150)
  def nofail(pg):pg.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  # create: key screen first, account only after confirming
  A.fill('#acct','andrew');A.fill('#mp','andrew swims at 7');A.fill('#mp2','andrew swims at 7');A.click('#lkGo');W(800)
  ok('New account shows the key screen first',A.is_visible('#kitOv') and not A.is_visible('#vault'))
  ok('Nothing is saved before the key is confirmed',not A.evaluate("Object.keys(localStorage).some(k=>k.startsWith('pwv2:'))"))
  A.click('#kitCancel');W(300)
  ok('Cancel: no account created',not A.is_visible('#kitOv') and not A.evaluate("Object.keys(localStorage).some(k=>k.startsWith('pwv2:'))") and 'not created' in A.inner_text('#lkErr'))
  A.fill('#acct','andrew');A.fill('#mp','andrew swims at 7');A.fill('#mp2','andrew swims at 7');A.click('#lkGo');W(800)
  key=A.inner_text('#kitKey')
  ok('Key looks like 8 groups of 4',len(key)==39 and key.count('-')==7,key)
  with A.expect_download() as d:A.click('#kitDl')
  kf=os.path.join(TMP,'key.txt');d.value.save_as(kf);txt=open(kf).read()
  ok('Key file holds the key but not the username',key in txt and 'andrew' not in txt.lower())
  A.click('#kitOk');W(200);ok('Continue needs the "I saved my key" tick','tick' in A.inner_text('#kitErr'))
  A.check('#kitSaved');A.click('#kitOk');W(3500)
  ok('Account created after confirming',A.is_visible('#vault') and A.inner_text('#who')=='andrew')
  ok('Key is not stored on the device',key.replace('-','') not in dump(A))
  A.click('#addBtn');A.fill('#fSite','bank');A.fill('#fPw','B@nk#1');A.click('#fSave');W(400)
  A.click('#lockBtn');W(300)
  ok('Sign-in screen asks for the account key',A.is_visible('#akey'))
  signin(A,'andrew','andrew swims at 7','');ok('Without the key: Sign-in failed',not A.is_visible('#vault') and A.inner_text('#lkErr').startswith('Sign-in failed'));nofail(A)
  signin(A,'andrew','andrew swims at 7','AAAA-BBBB-CCCC-DDDD-EEEE-FFFF-GGGG-HHHH');ok('Wrong key: Sign-in failed',not A.is_visible('#vault'));nofail(A)
  signin(A,'andrew','wrong plain text','');nofail(A)
  signin(A,'andrew','andrew swims at 7',key.lower().replace('-',' '));ok('Key works in any case / spacing',A.is_visible('#vault') and 'bank' in A.inner_text('#list'))
  ok('Key field is empty after signing in',A.input_value('#akey')=='')
  A.click('#lockBtn');W(200)
  A.set_input_files('#akeyFile',kf);W(300);ok('Load key file fills the key',A.input_value('#akey')==key)
  A.fill('#acct','andrew');A.fill('#mp','andrew swims at 7');A.click('#lkGo');W(3500);ok('Sign in with loaded key file',A.is_visible('#vault'))
  A.click('#lockBtn');W(200)
  bad=os.path.join(TMP,'bad.txt');open(bad,'w').write('hello');A.set_input_files('#akeyFile',bad);W(300)
  ok('A file without a key is refused','No account key' in A.inner_text('#lkErr'))
  # leaving the app while the key is on screen
  A.click('#modeLink');A.fill('#acct','sister');A.fill('#mp','purple ocean bicycle');A.fill('#mp2','purple ocean bicycle');A.click('#lkGo');W(600)
  A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");W(200);A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");W(200)
  ok('Quick switch away (to save the key) keeps the key on screen',A.is_visible('#kitOv') and A.inner_text('#kitKey')!='')
  A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");W(200);A.evaluate("Date.now=(n=>()=>n()+121000)(Date.now)");A.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))");W(300)
  ok('Away more than 2 minutes: key hidden and new account cancelled',not A.is_visible('#kitOv') and A.inner_text('#kitKey')=='' and not A.evaluate("Object.keys(localStorage).filter(k=>/^pwv2:.+:store$/.test(k)).length>1"))
  # change plain text and key
  if A.inner_text('#lkTitle')!='Sign in':A.click('#modeLink')
  signin(A,'andrew','andrew swims at 7',key);A.click('#t-sync');W(300)
  ok('Change card asks for the current key',A.is_visible('#cpKeyWrap') and not A.is_visible('#cpOldNote'))
  A.fill('#cpOld','andrew swims at 7');A.fill('#cpNew','andrew runs at 6');A.fill('#cpNew2','andrew runs at 6');A.click('#cpGo');W(300)
  ok('Change needs the current key','current account key' in A.inner_text('#cpErr'))
  A.fill('#cpKey','AAAA-BBBB-CCCC-DDDD-EEEE-FFFF-GGGG-HHHH');A.fill('#cpOld','andrew swims at 7');A.fill('#cpNew','andrew runs at 6');A.fill('#cpNew2','andrew runs at 6');A.click('#cpGo');W(3000)
  ok('Wrong current key refused','wrong' in A.inner_text('#cpErr').lower(),A.inner_text('#cpErr'))
  A.fill('#cpKey',key);A.fill('#cpOld','andrew swims at 7');A.fill('#cpNew','andrew runs at 6');A.fill('#cpNew2','andrew runs at 6');A.click('#cpGo');W(3000)
  ok('A new key is shown',A.is_visible('#kitOv'));key2=A.inner_text('#kitKey');A.go_back();W(300)
  ok('Back button cancels the change',not A.is_visible('#kitOv') and 'Nothing was changed' in A.inner_text('#cpErr'))
  A.fill('#cpKey',key);A.fill('#cpOld','andrew swims at 7');A.fill('#cpNew','andrew runs at 6');A.fill('#cpNew2','andrew runs at 6');A.click('#cpGo');W(3000)
  key2=A.inner_text('#kitKey');A.check('#kitSaved');A.click('#kitOk');W(4000)
  ok('Change done',not A.is_visible('#kitOv') and key2!=key)
  A.click('#lockBtn');W(200)
  signin(A,'andrew','andrew swims at 7',key);ok('Old plain text + old key no longer work',not A.is_visible('#vault'));nofail(A)
  signin(A,'andrew','andrew runs at 6',key);ok('New plain text with old key does not work',not A.is_visible('#vault'));nofail(A)
  signin(A,'andrew','andrew runs at 6',key2);ok('New plain text + new key work',A.is_visible('#vault') and 'bank' in A.inner_text('#list'))
  ok('New key not stored either',key2.replace('-','') not in dump(A))
  # second device through sync needs the key too
  A.click('#t-sync');A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
  B=dev();B.click('#moreOpts');B.fill('#acct','andrew');B.click('#ghFirst');B.fill('#tok1',TOK);B.click('#tok1Go');W(1500)
  signin(B,'andrew','andrew runs at 6','');ok('Synced copy does not open without the key',not B.is_visible('#vault'));B.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  signin(B,'andrew','andrew runs at 6',key2);ok('Synced copy opens with plain text + key',B.is_visible('#vault') and 'bank' in B.inner_text('#list'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
