from playwright.sync_api import sync_playwright
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,remote,put_remote,S,TOK,kit,setkey,setcpkey
CHROME=os.environ.get('CHROME') or None
import http.server,threading,functools,json,itertools
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8790),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
def waitText(pg,sel,txt,ms=8000):
  for _ in range(ms//250):
    if pg.inner_text(sel)==txt:return
    pg.wait_for_timeout(250)
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:120]))
URL='http://127.0.0.1:8790/';EXT=[];
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox'])
  def dev(scheme='light',vp=None):
    c=b.new_context(color_scheme=scheme,permissions=['clipboard-read','clipboard-write'],viewport=vp or {'width':1100,'height':900},service_workers='block')
    c.add_init_script("addEventListener('securitypolicyviolation',e=>console.error('CSPV '+e.violatedDirective+' '+e.blockedURI))")
    c.on('request',lambda r: EXT.append(r.url) if not r.url.startswith(('http://127.0.0.1','https://api.github.com','data:','blob:')) else None)
    c.route('https://api.github.com/**',api);c.route(lambda u:'fonts.g' in u,lambda r:r.abort())
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m: errs.append(m.text) if 'CSPV' in m.text else None);pg.goto(URL);pg.wait_for_timeout(600);return pg
  errs=[]
  A=dev();W=A.wait_for_timeout
  A.fill('#acct','andrew');A.fill('#mp','password');ok('Strength meter shows Weak','Weak' in A.inner_text('#sTxt'),A.inner_text('#sTxt'))
  A.fill('#mp2','password');A.click('#lkGo');kit(A);ok('Weak master refused','simple' in A.inner_text('#lkErr'),A.inner_text('#lkErr'))
  A.fill('#acct','andrew');A.fill('#mp','short1!');A.fill('#mp2','short1!');A.click('#lkGo');kit(A);ok('Short master refused','8 characters' in A.inner_text('#lkErr'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');ok('Strong phrase rated well',any(x in A.inner_text('#sTxt') for x in ('Good','Strong')),A.inner_text('#sTxt'))
  A.fill('#mp2','mango river laptop');A.click('#lkGo');kit(A)
  ok('A: vault created',A.is_visible('#vault'))
  ok('A: empty state','empty' in A.inner_text('#list'))
  A.click('#addBtn');ok('Sheet opens',A.is_visible('#ov'))
  A.fill('#fSite','gmail.com');A.fill('#fUser','andrew');A.fill('#fPw','Gm@il2026!');A.click('#fSave');W(500)
  A.click('#addBtn');A.fill('#fSite','shopee');A.click('#fGen');A.click('#fSave');W(500)
  ok('A: 2 entries',A.inner_text('#count')=='2 saved',A.inner_text('#count'))
  A.click('#t-sync');A.click('#newKey');W(500);A.click('#t-vault');A.click('#addBtn');A.fill('#plain','gmail andrew');W(1500);pwA=A.inner_text('#outPw');A.click('#fCancel')
  ok('A: make password',len(pwA)==20,pwA)
  A.screenshot(path='d_make.png')
  # connect sync
  A.click('#t-sync');A.fill('#tok','ghp_bad');A.click('#ghConnect');W(800)
  ok('Bad token refused',A.is_visible('#ghSetup') and 'not accepted' in A.inner_text('#ghStatTxt').lower(),A.inner_text('#ghStatTxt'))
  A.fill('#tok','ghp_good');A.click('#ghConnect');W(1500)
  ok('Connected and synced',A.inner_text('#ghStatTxt').startswith('Synced'),A.inner_text('#ghStatTxt'))
  ok('Vault saved to the private repository',S['file'] is not None)
  content=S['file']
  ok('Repository copy has no plaintext',all(x not in content for x in ['Gm@il2026','gmail.com','andrew','shopee','key1.','ghp_good']))
  ok('Token not stored plainly',('ghp_good' not in A.evaluate("JSON.stringify(localStorage)")))
  A.screenshot(path='d_sync.png')
  # device B fresh, mobile dark
  B=dev('dark',{'width':390,'height':844})
  ok('B: setup screen hides GitHub behind Other options',B.is_visible('#moreOpts') and not B.is_visible('#ghFirst'))
  B.screenshot(path='m_lock.png')
  B.click('#moreOpts');B.click('#ghFirst');B.fill('#tok1','ghp_good');B.fill('#acct','andrew');B.click('#tok1Go');W(1500)
  ok('B: downloaded, shows unlock',B.inner_text('#lkTitle')=='Sign in',B.inner_text('#lkTitle'))
  ok('B: sign-in screen offers only "Get my vault from GitHub"',B.inner_text('#moreOpts')=='Use my account from another device' and not B.is_visible('#ghFirst'))
  B.fill('#acct','andrew');B.fill('#mp','mango river laptop');setkey(B);B.click('#lkGo');W(3000)
  ok('B: has 2 entries',B.inner_text('#count')=='2 saved',B.inner_text('#count'))
  ok('B: sync on after unlock',B.is_visible('#syncPill'),B.inner_text('#syncTxt'))
  B.click('#t-vault');B.click('#addBtn');W(300);B.fill('#plain','gmail andrew');W(1500);ok('B: same made password',B.inner_text('#outPw')==pwA);B.click('#fCancel')
  B.click('#t-vault');B.screenshot(path='m_vault.png',full_page=True)
  # B adds, A receives
  B.click('#addBtn');B.fill('#fSite','tryswim');B.fill('#fPw','Swim!2026');B.screenshot(path='m_sheet.png');B.click('#fSave');W(2500)
  A.click('#t-vault');A.click('#syncNow') if A.is_visible('#syncNow') else None
  A.click('#t-sync');A.click('#syncNow');W(1500);A.click('#t-vault');W(300)
  ok('A: got B new entry',A.inner_text('#count')=='3 saved',A.inner_text('#count'))
  # A deletes, B loses it
  A.fill('#q','shopee');W(200);A.click('#list button[aria-label=Delete]');W(200);A.click('#list button[aria-label="Tap again to delete"]');W(2500);A.fill('#q','');W(200)
  B.click('#t-sync');B.click('#syncNow');W(1500);B.click('#t-vault');W(300)
  ok('Delete spreads to B',B.inner_text('#count')=='2 saved' and 'shopee' not in B.inner_text('#list'),B.inner_text('#count'))
  # edit conflict: newer wins
  A.fill('#q','gmail');W(200);A.click('#list button[aria-label=Edit]');W(400);A.fill('#fPw','NewOne#1');A.click('#fSave');W(2500)
  B.click('#t-sync');B.click('#syncNow');W(1500);B.click('#t-vault');B.fill('#q','gmail');W(300)
  B.click('#list button[aria-label="Copy password"]');W(300);ok('Edit spreads to B',B.evaluate('navigator.clipboard.readText()')=='NewOne#1')
  # lock clears token, unlock restores sync
  A.click('#lockBtn');W(300);ok('Lock works',A.is_visible('#lockScr'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(3000);waitText(A,'#syncTxt','Synced');ok('Sync resumes after unlock',A.inner_text('#syncTxt')=='Synced',A.inner_text('#syncTxt'))
  A.screenshot(path='d_vault.png')
  # throttle
  B.click('#t-vault')   # keep B active (auto-lock after 5 min idle)
  A.click('#lockBtn');W(200)
  for i in range(5):A.fill('#acct','andrew');A.fill('#mp','wrong guess number '+str(i));setkey(A);A.click('#lkGo');W(2200)
  ok('5 wrong tries -> short wait with countdown',A.is_visible('#lkWait') and 'again in' in A.inner_text('#lkWait') and A.is_disabled('#lkGo'),A.inner_text('#lkWait'))
  ok('Sign in button paused during wait',A.inner_text('#lkGo').startswith('Wait'),A.inner_text('#lkGo'))
  A.evaluate("localStorage.setItem('pwvault-fail-v1',JSON.stringify({n:0,lvl:1,t:Date.now(),until:Date.now()+1500}))");W(2600);ok('Wait ends by itself (max 10s after 5 tries)',not A.is_visible('#lkWait') and not A.is_disabled('#lkGo') and A.inner_text('#lkGo')=='Sign in',A.inner_text('#lkGo'))
  A.fill('#acct','andrew');A.fill('#mp','wrong after wait');setkey(A);A.click('#lkGo');W(2500);ok('After the wait you get fresh tries (one wrong try does not lock again)',not A.is_visible('#lkWait') and not A.is_disabled('#lkGo'),A.inner_text('#lkGo'))
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(3000);ok('Unlock after wait',A.is_visible('#vault'))
  # change master password on A, B follows
  A.click('#t-sync');A.fill('#cpOld','wrong old pass!');A.fill('#cpNew','purple ocean bicycle 42');A.fill('#cpNew2','purple ocean bicycle 42');setcpkey(A);A.click('#cpGo');kit(A)
  ok('Change pw: wrong current refused','wrong' in A.inner_text('#cpErr').lower(),A.inner_text('#cpErr'))
  A.fill('#cpOld','mango river laptop');setcpkey(A);A.click('#cpGo');kit(A)
  ok('Change pw: done',A.inner_text('#cpErr')=='' ,A.inner_text('#cpErr'))
  A.click('#t-vault');W(300);ok('Entries intact after change',A.inner_text('#count')=='2 saved',A.inner_text('#count'))
  A.click('#t-vault');A.click('#addBtn');W(300);A.fill('#plain','gmail andrew');W(1500);ok('Key intact after change',A.inner_text('#outPw')==pwA);A.click('#fCancel')
  A.click('#lockBtn');A.fill('#acct','andrew');A.fill('#mp','mango river laptop');setkey(A);A.click('#lkGo');W(2500);ok('Old master no longer works','Sign-in failed' in A.inner_text('#lkErr'))
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  A.fill('#acct','andrew');A.fill('#mp','purple ocean bicycle 42');setkey(A);A.click('#lkGo');W(3000);ok('New master works',A.is_visible('#vault'))
  W(1500)
  if B.is_visible('#vault'):B.click('#t-sync');B.click('#syncNow');W(2000)   # B may already have noticed by itself
  ok('B told about change, locked',B.is_visible('#lockScr') and 'changed' in B.inner_text('#lkErr'),B.inner_text('#lkErr'))
  B.fill('#acct','andrew');B.fill('#mp','purple ocean bicycle 42');setkey(B);B.click('#lkGo');W(3500);ok('B unlocks with new pw, 2 entries',B.inner_text('#count')=='2 saved',B.inner_text('#count'))
  waitText(B,'#syncTxt','Synced');ok('B sync still on',B.inner_text('#syncTxt')=='Synced',B.inner_text('#syncTxt'))
  B.click('#addBtn');B.fill('#fSite','after-change');B.fill('#fPw','x1Y2z3!!');B.click('#fSave');W(2500)
  A.click('#t-sync');A.click('#syncNow');W(1500);A.click('#t-vault');W(300);ok('Sync works after change',A.inner_text('#count')=='3 saved',A.inner_text('#count'))
  # reveal auto-hide + clipboard clear (fake clock)
  A.clock.install();A.click('#list button[aria-label="Show password"] >> nth=0');W(400);ok('Reveal shown',A.locator('.reveal').count()==1)
  A.clock.fast_forward(21000);W(300);ok('Reveal hides after 20s',A.locator('.reveal').count()==0)
  A.click('#list button[aria-label="Copy password"] >> nth=0');W(300);ok('Copied',A.evaluate('navigator.clipboard.readText()')!='')
  A.clock.fast_forward(31000);W(300);ok('Clipboard cleared after 30s',A.evaluate('navigator.clipboard.readText()')=='')
  # wipe B
  B.click('#t-sync');B.fill('#wipeTxt','nope');B.click('#wipeGo');W(200);ok('Wipe needs DELETE',B.evaluate("!!localStorage.getItem(Object.keys(localStorage).find(k=>/^pwv2:.+:store$/.test(k)))"))
  B.click('#t-sync') if B.is_visible('#t-sync') else None
  B.fill('#wipeTxt','DELETE');B.click('#wipeGo');W(500);ok('Removing the account clears it from the device',not B.evaluate("Object.keys(localStorage).some(k=>k.startsWith('pwv2:'))") and B.inner_text('#lkTitle')=='Create account')
  ok('GitHub copy kept after wipe',S['file'] is not None)
  ok('No outside requests (fonts self-hosted)',not EXT,EXT)
  # disconnect
  A.click('#t-sync');A.click('#ghOff');A.click('#ghOff');W(300);ok('Disconnect',A.is_visible('#ghSetup'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
