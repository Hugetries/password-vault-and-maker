"""Devices & sign-ins list, failed-attempt warnings and kicking a device out."""
import sys,os,json,time,http.server,threading,functools
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,remote,put_remote,S,TOK,kit,setkey,KEYS
from playwright.sync_api import sync_playwright
CHROME=os.environ.get('CHROME') or None
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:150]))
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);errs=[]
  def dev(ua=None):
    c=b.new_context(service_workers='block',user_agent=ua,timezone_id='Asia/Kuala_Lumpur');c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  def signin(pg,pt='andrew swims at 7'):
    pg.fill('#acct','andrew');pg.fill('#mp',pt);setkey(pg);pg.click('#lkGo')
    for _ in range(40):
      if pg.is_visible('#vault') or pg.inner_text('#lkErr'):break
      pg.wait_for_timeout(150)
  def syncnow(pg):pg.click('#t-sync');pg.wait_for_timeout(200);pg.click('#syncNow');pg.wait_for_timeout(2000)
  A=dev('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 Edg/131.0');W=A.wait_for_timeout
  A.fill('#acct','andrew');A.fill('#mp','andrew swims at 7');A.fill('#mp2','andrew swims at 7');A.click('#lkGo');kit(A)
  A.click('#t-sync');W(400)
  t=A.inner_text('#devList')
  ok('This device is listed with name, time zone and sign-in time','Edge on Windows' in t and 'This device' in t and 'Asia/Kuala_Lumpur' in t and 'Last sign-in' in t,t.replace('\n',' | '))
  ok('Without sync: tip to turn it on',A.is_visible('#devNote'))
  ok('No kick button for this device',A.locator('#devList button').count()==0)
  A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
  ok('Device details are encrypted in the GitHub copy',all(x not in S['file'] for x in ('Edge','Windows','Kuala','andrew')))
  # phone signs in, with 2 wrong tries first
  B=dev('Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Mobile Safari/537.36')
  B.click('#moreOpts');B.fill('#acct','andrew');B.click('#ghFirst');B.fill('#tok1',TOK);B.click('#tok1Go');B.wait_for_timeout(1500)
  signin(B,'wrong one here');B.wait_for_timeout(200);signin(B,'wrong two here');B.evaluate("localStorage.removeItem('pwvault-fail-v1')")
  signin(B);B.wait_for_timeout(2500)
  ok('Phone signed in',B.is_visible('#vault'))
  syncnow(A);t=A.inner_text('#devList')
  ok('Laptop sees the phone',"Chrome on Android" in t and t.count('Last sign-in')==2,t.replace('\n',' | '))
  ok('Failed attempts on the phone are shown','2 failed sign-in attempts' in t,t.replace('\n',' | '))
  ok('Other device has a Kick out button',A.locator('#devList button').count()==1)
  # forged kick record for the laptop is ignored
  st=remote();me=[k for k in st if k.startswith('d-')]
  lap=A.evaluate("Object.keys(localStorage).find(k=>k.endsWith(':dev'))");lapdev=A.evaluate(f"localStorage.getItem('{lap}')")
  st['x-'+lapdev]={'m':'QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVo','t':int(time.time()*1000)};put_remote(st)
  syncnow(A);ok('Forged kick-out from GitHub is ignored',A.is_visible('#v-sync') and not A.is_visible('#lockScr'))
  # kick the phone
  A.click('#devList button');W(200);ok('Kick needs a second tap','Tap again' in A.inner_text('#devList'))
  A.click('#devList button');W(2500)
  ok('Kicked device disappears from the list',"Android" not in A.inner_text('#devList'))
  ok('Tip to also change plain text and key',A.is_visible('#devTip'))
  B.click('#t-sync');B.click('#syncNow');B.wait_for_timeout(2500)
  ok('Phone is signed out on its next sync',B.is_visible('#lockScr') and 'signed out' in B.inner_text('#lkErr'),B.inner_text('#lkErr'))
  ok('Account removed from the phone',not B.evaluate("Object.keys(localStorage).some(k=>/^pwv2:.+:(store|sync)$/.test(k))"))
  signin(B);ok('Phone can no longer sign in',not B.is_visible('#vault'))
  # laptop unaffected
  A.click('#lockBtn');signin(A);A.wait_for_timeout(1500);ok('Laptop still works',A.is_visible('#vault'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
