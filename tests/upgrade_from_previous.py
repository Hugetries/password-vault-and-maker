import http.server,threading,functools,shutil,os,pyotp,time,glob,subprocess,tempfile,io,tarfile
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,remote,put_remote,S,TOK,kit,setkey,setcpkey
CHROME=os.environ.get('CHROME') or None
# Serves the previous release (b3d39ed, before record binding) from a temp folder, creates a vault with it,
# then swaps in the current files and checks the vault upgrades cleanly.
REPO=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')
SITE=tempfile.mkdtemp();OLD=tempfile.mkdtemp()
tarfile.open(fileobj=io.BytesIO(subprocess.check_output(['git','-C',REPO,'archive','b3d39ed']))).extractall(OLD)
shutil.copytree(OLD,SITE,dirs_exist_ok=True)
from playwright.sync_api import sync_playwright
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=SITE)
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:120]))
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write'])
  URL=f'http://127.0.0.1:{srv.server_address[1]}/';A=c.new_page();W=A.wait_for_timeout;errs=[];A.on('pageerror',lambda e:errs.append(str(e)));A.goto(URL);W(500)
  A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');W(2500)
  A.wait_for_selector('#addBtn',state='visible',timeout=60000)  # old version: wait for the slow key derivation
  A.click('#addBtn');A.fill('#fSite','bank');A.fill('#fPw','Old#Secret1');A.click('#fSave');W(400)
  A.click('#addBtn');A.fill('#fSite','temp');A.fill('#fPw','x');A.click('#fSave');W(400)
  A.fill('#q','temp');A.click('#list button[aria-label=Delete]');A.click('#list button[aria-label="Tap again to delete"]');W(400);A.fill('#q','')
  A.click('#t-make');A.click('#newKey');W(500);A.fill('#plain','gmail andrew');W(1500);made=A.inner_text('#outPw')
  A.click('#t-sync');A.click('#tfaStart');W(300);T=pyotp.TOTP(A.inner_text('#tfaKey').replace(' ',''));A.fill('#tfaCode',T.now());A.click('#tfaConfirm');W(800);rec=A.inner_text('#recList').split();A.click('#recDone')
  old_store=A.evaluate("localStorage.getItem('pwvault-store-v1')")
  # upgrade the app files
  for f in glob.glob(SITE+'/*'):(shutil.rmtree if os.path.isdir(f) else os.remove)(f)
  shutil.copytree(REPO,SITE,dirs_exist_ok=True,ignore=shutil.ignore_patterns('.git'),copy_function=shutil.copy)
  state=c.storage_state();c.close()  # fresh browser cache, same saved data (like opening the app after an update)
  c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write'],storage_state=state)
  A=c.new_page();W=A.wait_for_timeout;A.on('pageerror',lambda e:errs.append(str(e)));A.goto(URL);W(800)
  ok('Old vault still asks to sign in (not create)',A.inner_text('#lkTitle')=='Sign in')
  ok('Update note tells you to pick a username',A.is_visible('#legacyNote'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(3500)
  ok('Old vault still asks for 2FA code',A.is_visible('#code') and 'code' in A.inner_text('#lkErr'),A.inner_text('#lkErr'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("document.getElementById('useRec').click()");A.evaluate("v=>{document.getElementById('code').value=v}",rec[0]);setkey(A);A.click('#lkGo');W(3500)
  ok('Old recovery code works after upgrade',A.is_visible('#vault'))
  ok('Entries intact after upgrade','bank' in A.inner_text('#list') and 'temp' not in A.inner_text('#list'))
  A.click('#list button[aria-label="Copy password"]');W(300);ok('Password intact',A.evaluate('navigator.clipboard.readText()')=='Old#Secret1')
  A.click('#t-vault');A.click('#addBtn');W(300);A.fill('#plain','gmail andrew');W(1500);ok('Make-password key intact',A.inner_text('#outPw')==made);A.click('#fCancel')
  new_store=A.evaluate("localStorage.getItem(Object.keys(localStorage).find(k=>/^pwv2:.+:store$/.test(k)))");import json;ns=json.loads(new_store)
  ok('Old storage moved into the account',A.evaluate("localStorage.getItem('pwvault-store-v1')===null") and A.inner_text('#who')=='andrew')
  ok('Upgraded to strict format',ns!=json.loads(old_store) and all('m' in d for k,d in ns.items() if k!='vault'))
  A.click('#lockBtn');A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("document.getElementById('useRec').click()");A.evaluate("v=>{document.getElementById('code').value=v}",rec[1]);setkey(A);A.click('#lkGo');W(3000)
  ok('Unlock works again after upgrade',A.is_visible('#vault'))
  ok('No errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
