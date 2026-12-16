from playwright.sync_api import sync_playwright
import http.server,threading,functools,json,itertools
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8790),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:120]))
URL='http://127.0.0.1:8790/';EXT=[];TOK='ghp_good';GISTS={};ids=itertools.count(1);CALLS=[]
def api(route):
  req=route.request;u=req.url.replace('https://api.github.com','');CALLS.append(req.method+' '+u)
  hdr={'Access-Control-Allow-Origin':'*','Content-Type':'application/json'}
  if req.method=='OPTIONS':return route.fulfill(status=204,headers={**hdr,'Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'*'})
  if req.headers.get('authorization')!='Bearer '+TOK:return route.fulfill(status=401,headers=hdr,body='{}')
  if u=='/user':return route.fulfill(headers=hdr,body=json.dumps({'login':'Hugetries'}))
  if u.startswith('/gists?'):return route.fulfill(headers=hdr,body=json.dumps([{'id':k,'files':{n:{} for n in g['files']}} for k,g in GISTS.items()]))
  if u=='/gists' and req.method=='POST':
    b=json.loads(req.post_data);k=str(next(ids));GISTS[k]={'id':k,'files':{n:{'content':f['content'],'truncated':False} for n,f in b['files'].items()},'public':b['public']}
    return route.fulfill(status=201,headers=hdr,body=json.dumps(GISTS[k]))
  if u.startswith('/gists/'):
    k=u.split('/')[2]
    if k not in GISTS:return route.fulfill(status=404,headers=hdr,body='{}')
    if req.method=='PATCH':
      b=json.loads(req.post_data)
      for n,f in b['files'].items():GISTS[k]['files'][n]={'content':f['content'],'truncated':False}
    return route.fulfill(headers=hdr,body=json.dumps(GISTS[k]))
  route.fulfill(status=500,headers=hdr,body='{}')
with sync_playwright() as p:
  b=p.chromium.launch(args=['--no-sandbox'])
  def dev(scheme='light',vp=None):
    c=b.new_context(color_scheme=scheme,permissions=['clipboard-read','clipboard-write'],viewport=vp or {'width':1100,'height':900},service_workers='block')
    c.add_init_script("addEventListener('securitypolicyviolation',e=>console.error('CSPV '+e.violatedDirective+' '+e.blockedURI))")
    c.on('request',lambda r: EXT.append(r.url) if not r.url.startswith(('http://127.0.0.1','https://api.github.com','data:','blob:')) else None)
    c.route('https://api.github.com/**',api);c.route(lambda u:'fonts.g' in u,lambda r:r.abort())
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m: errs.append(m.text) if 'CSPV' in m.text else None);pg.goto(URL);pg.wait_for_timeout(600);return pg
  errs=[]
  A=dev();W=A.wait_for_timeout
  A.fill('#mp','password1234');ok('Strength meter shows Weak','Weak' in A.inner_text('#sTxt'),A.inner_text('#sTxt'))
  A.fill('#mp2','password1234');A.click('#lkGo');W(300);ok('Weak master refused','easy' in A.inner_text('#lkErr'),A.inner_text('#lkErr'))
  A.fill('#mp','short1!');A.fill('#mp2','short1!');A.click('#lkGo');W(300);ok('Short master refused','12' in A.inner_text('#lkErr'))
  A.fill('#mp','mango river laptop');ok('Strong phrase rated well',any(x in A.inner_text('#sTxt') for x in ('Good','Strong')),A.inner_text('#sTxt'))
  A.fill('#mp2','mango river laptop');A.click('#lkGo');W(2500)
  ok('A: vault created',A.is_visible('#vault'))
  ok('A: empty state','empty' in A.inner_text('#list'))
  A.click('#addBtn');ok('Sheet opens',A.is_visible('#ov'))
  A.fill('#fSite','gmail.com');A.fill('#fUser','andrew');A.fill('#fPw','Gm@il2026!');A.click('#fSave');W(500)
  A.click('#addBtn');A.fill('#fSite','shopee');A.click('#fGen');A.click('#fSave');W(500)
  ok('A: 2 entries',A.inner_text('#count')=='2 saved',A.inner_text('#count'))
  A.click('#t-make');A.click('#newKey');W(500);A.fill('#plain','gmail andrew');W(1500);pwA=A.inner_text('#outPw')
  ok('A: make password',len(pwA)==20,pwA)
  A.screenshot(path='d_make.png')
  # connect sync
  A.click('#t-sync');A.fill('#tok','ghp_bad');A.click('#ghConnect');W(800)
  ok('Bad token refused',A.is_visible('#ghSetup') and 'not accepted' in A.inner_text('#ghStatTxt').lower(),A.inner_text('#ghStatTxt'))
  A.fill('#tok','ghp_good');A.click('#ghConnect');W(1500)
  ok('Connected and synced',A.inner_text('#ghStatTxt')=='Synced',A.inner_text('#ghStatTxt'))
  ok('Secret gist created',len(GISTS)==1 and list(GISTS.values())[0]['public']==False)
  content=list(GISTS.values())[0]['files']['password-vault.json']['content']
  ok('Gist has no plaintext',all(x not in content for x in ['Gm@il2026','gmail.com','andrew','shopee','key1.','ghp_good']))
  ok('Token not stored plainly',('ghp_good' not in A.evaluate("JSON.stringify(localStorage)")))
  A.screenshot(path='d_sync.png')
  # device B fresh, mobile dark
  B=dev('dark',{'width':390,'height':844})
  ok('B: setup screen offers GitHub',B.is_visible('#ghFirst'))
  B.screenshot(path='m_lock.png')
  B.click('#ghFirst');B.fill('#tok1','ghp_good');B.click('#tok1Go');W(1500)
  ok('B: downloaded, shows unlock',B.inner_text('#lkTitle')=='Vault locked',B.inner_text('#lkTitle'))
  B.fill('#mp','mango river laptop');B.click('#lkGo');W(3000)
  ok('B: has 2 entries',B.inner_text('#count')=='2 saved',B.inner_text('#count'))
  ok('B: sync on after unlock',B.is_visible('#syncPill'),B.inner_text('#syncTxt'))
  B.click('#t-make');W(300);B.fill('#plain','gmail andrew');W(1500);ok('B: same made password',B.inner_text('#outPw')==pwA)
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
  A.fill('#mp','mango river laptop');A.click('#lkGo');W(3000);ok('Sync resumes after unlock',A.inner_text('#syncTxt')=='Synced',A.inner_text('#syncTxt'))
  A.screenshot(path='d_vault.png')
  # throttle
  A.click('#lockBtn');W(200)
  for i in range(3):A.fill('#mp','wrong guess number '+str(i));A.click('#lkGo');W(2200)
  ok('3 wrong tries -> wait',('Wait' in A.inner_text('#lkErr')),A.inner_text('#lkErr'))
  A.fill('#mp','mango river laptop');A.click('#lkGo');W(500);ok('Correct pw blocked during wait','Too many' in A.inner_text('#lkErr'),A.inner_text('#lkErr'))
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  A.fill('#mp','mango river laptop');A.click('#lkGo');W(3000);ok('Unlock after wait',A.is_visible('#vault'))
  # change master password on A, B follows
  A.click('#t-sync');A.fill('#cpOld','wrong old pass!');A.fill('#cpNew','purple ocean bicycle 42');A.fill('#cpNew2','purple ocean bicycle 42');A.click('#cpGo');W(2500)
  ok('Change pw: wrong current refused','wrong' in A.inner_text('#cpErr').lower(),A.inner_text('#cpErr'))
  A.fill('#cpOld','mango river laptop');A.click('#cpGo');W(6000)
  ok('Change pw: done',A.inner_text('#cpErr')=='' ,A.inner_text('#cpErr'))
  A.click('#t-vault');W(300);ok('Entries intact after change',A.inner_text('#count')=='2 saved',A.inner_text('#count'))
  A.click('#t-make');W(300);A.fill('#plain','gmail andrew');W(1500);ok('Key intact after change',A.inner_text('#outPw')==pwA)
  A.click('#lockBtn');A.fill('#mp','mango river laptop');A.click('#lkGo');W(2500);ok('Old master no longer works','Wrong' in A.inner_text('#lkErr'))
  A.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  A.fill('#mp','purple ocean bicycle 42');A.click('#lkGo');W(3000);ok('New master works',A.is_visible('#vault'))
  W(1500);B.click('#t-sync');B.click('#syncNow');W(2000)
  ok('B told about change, locked',B.is_visible('#lockScr') and 'changed' in B.inner_text('#lkErr'),B.inner_text('#lkErr'))
  B.fill('#mp','purple ocean bicycle 42');B.click('#lkGo');W(3500);ok('B unlocks with new pw, 2 entries',B.inner_text('#count')=='2 saved',B.inner_text('#count'))
  ok('B sync still on',B.inner_text('#syncTxt')=='Synced',B.inner_text('#syncTxt'))
  B.click('#addBtn');B.fill('#fSite','after-change');B.fill('#fPw','x1Y2z3!!');B.click('#fSave');W(2500)
  A.click('#t-sync');A.click('#syncNow');W(1500);A.click('#t-vault');W(300);ok('Sync works after change',A.inner_text('#count')=='3 saved',A.inner_text('#count'))
  # reveal auto-hide + clipboard clear (fake clock)
  A.clock.install();A.click('#list button[aria-label="Show password"] >> nth=0');W(400);ok('Reveal shown',A.locator('.reveal').count()==1)
  A.clock.fast_forward(21000);W(300);ok('Reveal hides after 20s',A.locator('.reveal').count()==0)
  A.click('#list button[aria-label="Copy password"] >> nth=0');W(300);ok('Copied',A.evaluate('navigator.clipboard.readText()')!='')
  A.clock.fast_forward(31000);W(300);ok('Clipboard cleared after 30s',A.evaluate('navigator.clipboard.readText()')=='')
  # wipe B
  B.click('#t-sync');B.fill('#wipeTxt','nope');B.click('#wipeGo');W(200);ok('Wipe needs DELETE',B.evaluate("!!localStorage.getItem('pwvault-store-v1')"))
  B.click('#t-sync') if B.is_visible('#t-sync') else None
  B.fill('#wipeTxt','DELETE');B.click('#wipeGo');W(500);ok('Wipe clears device',B.evaluate("localStorage.length")==0 and B.inner_text('#lkTitle')=='Create your vault')
  ok('GitHub copy kept after wipe',len(GISTS)==1)
  ok('No outside requests (fonts self-hosted)',not EXT,EXT)
  # disconnect
  A.click('#t-sync');A.click('#ghOff');A.click('#ghOff');W(300);ok('Disconnect',A.is_visible('#ghSetup'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
