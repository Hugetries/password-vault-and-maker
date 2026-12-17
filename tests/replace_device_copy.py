import sys,os,http.server,threading,functools,time as _t,pyotp
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,TOK,kit
from playwright.sync_api import sync_playwright
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')));threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
used=set()
def code(T):
  while True:
    c=T.now()
    if c not in used:used.add(c);return c
    _t.sleep(2)
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--no-sandbox']);errs=[]
  def dev():
    c=b.new_context(service_workers='block');c.route('https://api.github.com/**',api);pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  def signin(pg,u,pt,key,c=''):
    pg.evaluate("localStorage.removeItem('pwvault-fail-v1')");pg.fill('#acct',u);pg.fill('#mp',pt);pg.fill('#akey',key)
    pg.evaluate("v=>{document.getElementById('code').value=v}",c)
    pg.click('#lkGo')
    for _ in range(60):
      if pg.is_visible('#vault') or pg.inner_text('#lkErr'):break
      pg.wait_for_timeout(150)
    return pg.is_visible('#vault')
  A=dev();W=A.wait_for_timeout
  A.fill('#acct','andrew');A.fill('#mp','andrew swims at 7');A.fill('#mp2','andrew swims at 7');A.click('#lkGo');W(800);keyA=A.inner_text('#kitKey');kit(A)
  A.click('#addBtn');A.fill('#fSite','laptopsite');A.fill('#fPw','L@p1');A.click('#fSave');W(400)
  A.click('#t-sync');W(300);A.click('#tfaStart');W(300);T=pyotp.TOTP(A.inner_text('#tfaKey').replace(' ',''))
  A.fill('#tfaCode',code(T));A.click('#tfaConfirm');W(800)
  A.fill('#tok',TOK);A.click('#ghConnect');W(2500)
  B=dev()
  B.fill('#acct','andrew');B.fill('#mp','andrew swims at 7');B.fill('#mp2','andrew swims at 7');B.click('#lkGo');W(800);keyB=B.inner_text('#kitKey');kit(B)
  B.click('#lockBtn');W(300)
  print('phone: laptop key fails before fix:',not signin(B,'andrew','andrew swims at 7',keyA,code(T)),'|',B.inner_text('#lkErr'))
  print('signin screen link:',B.inner_text('#moreOpts'),B.inner_text('#lkTitle'))
  B.click('#moreOpts');B.fill('#acct','andrew');B.click('#ghFirst');B.fill('#tok1',TOK);B.click('#tok1Go');W(1500)
  print('first tap:',B.inner_text('#lkErr')[:90],'| btn:',B.inner_text('#tok1Go'))
  B.click('#tok1Go');W(1500)
  print('signin with laptop details:',signin(B,'andrew','andrew swims at 7',keyA,code(T)),B.inner_text('#list').replace('\n',' ')[:40] if B.is_visible('#list') else '')
  B.click('#t-sync');W(300);B.click('#syncNow');W(2500);print('phone sync:',B.inner_text('#syncTxt'))
  print('backup kept:',B.evaluate("Object.keys(localStorage).filter(k=>k.endsWith(':prev')).length"))
  C=dev();C.click('#moreOpts');C.fill('#acct','andrew');C.click('#ghFirst');C.fill('#tok1','ghp_bad');C.click('#tok1Go');W(1500);print('bad token:',C.inner_text('#lkErr'))
  print('errors',errs)
