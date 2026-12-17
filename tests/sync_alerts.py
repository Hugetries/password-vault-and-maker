# Sync alerts: success / failure messages and the warning bar
import sys,os,http.server,threading,functools
HERE=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,HERE)
from ghmock import api,TOK,kit
from playwright.sync_api import sync_playwright
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(HERE,'..')));threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/';n=0;bad=[]
def ok(name,cond,info=''):
  global n;n+=1;print(('PASS ' if cond else 'FAIL ')+name+('' if cond else '  -> '+str(info)))
  if not cond:bad.append(name)
broken={'on':False}
def api2(route):
  if broken['on']:return route.fulfill(status=401,body='{"message":"Bad credentials"}',headers={'content-type':'application/json'})
  return api(route)
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('CHROME'),args=['--no-sandbox']);errs=[]
  def dev():
    c=b.new_context(service_workers='block');c.route('https://api.github.com/**',api2);pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  def toastTxt(pg,ms=4000):
    for _ in range(ms//100):
      if 'on' in (pg.get_attribute('#toast','class') or '') and pg.inner_text('#toast').strip():return pg.inner_text('#toast')
      pg.wait_for_timeout(100)
    return ''
  A.fill('#acct','andrew');A.fill('#mp','andrew swims at 7');A.fill('#mp2','andrew swims at 7');A.click('#lkGo');kit(A)
  A.click('#addBtn');A.fill('#fSite','laptopsite');A.fill('#fPw','L@p1');A.click('#fSave');W(400)
  A.click('#t-sync');W(300);A.fill('#tok',TOK);A.click('#ghConnect');W(2500)
  A.click('#syncNow');t=toastTxt(A);ok('Sync now: success message',t.startswith('✓ Synced'),t)
  # second device downloads, adds an entry; A gets an "updates" message on its next sync
  B=dev();B.click('#moreOpts');B.fill('#acct','andrew');B.click('#ghFirst');B.fill('#tok1',TOK);B.click('#tok1Go');W(2000)
  ok('Banner hidden while sync works',not A.is_visible('#syncBanner'))
  # break GitHub
  broken['on']=True;W(3200);A.click('#syncNow');t=toastTxt(A);ok('Failure message with reason',t.startswith('⚠ Sync failed') and 'token' in t,t)
  A.click('#t-vault');W(300);ok('Warning bar shows on the vault',A.is_visible('#syncBanner') and 'token' in A.inner_text('#syncBanner'),A.inner_text('#syncBanner') if A.is_visible('#syncBanner') else '')
  A.click('#syncBanner');W(300);ok('Tapping the bar opens Sync & security',A.is_visible('#v-sync'))
  W(6200);broken['on']=False;A.click('#syncNow');t=toastTxt(A);ok('Recovery message',t=='✓ Sync is working again',t)
  A.click('#t-vault');W(300);ok('Warning bar gone after recovery',not A.is_visible('#syncBanner'))
  print('errors',errs);ok('No page errors',not errs,errs)
print(f'{n-len(bad)}/{n} passed');sys.exit(1 if bad else 0)
