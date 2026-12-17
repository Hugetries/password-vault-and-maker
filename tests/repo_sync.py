"""Private-repository sync rules and the protected master-password change."""
import sys,os,json,time,http.server,threading,functools,pyotp
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,remote,put_remote,S,TOK,kit,setkey,setcpkey
from playwright.sync_api import sync_playwright
CHROME=os.environ.get('CHROME') or None
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:140]))
_used={}
def fresh(T):
  while True:
    st=int(time.time()//30)
    if _used.get(T.secret,-1)<st:_used[T.secret]=st;return T.now()
    time.sleep(30-time.time()%30+0.3)
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);errs=[]
  def dev(init=None):
    c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write']);c.route('https://api.github.com/**',api)
    if init:c.add_init_script(init)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  # device A had the old gist sync set up
  A=dev();W=A.wait_for_timeout
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');kit(A)
  A.click('#addBtn');A.fill('#fSite','bank');A.fill('#fPw','B@nk1234');A.click('#fSave');W(300)
  # pretend this account used the old secret-gist sync
  A.evaluate("localStorage.setItem(Object.keys(localStorage).find(k=>/^pwv2:.+:store$/.test(k)).replace(':store',':sync'),JSON.stringify({gist:'abc123',tok:'x',salt:'y'}))")
  A.click('#t-sync');W(300)
  ok('Old gist users see a delete-your-gist notice',A.is_visible('#oldGist') and A.get_attribute('#oldGistLink','href')=='https://gist.github.com/abc123')
  ok('Old gist setup is not treated as connected',A.is_visible('#ghSetup'))
  ok('Change master password visible when unlocked',A.is_visible('#secCard'))
  # public repository refused
  S['private']=False;A.fill('#tok',TOK);A.click('#ghConnect');W(1200)
  ok('Public repository refused',A.is_visible('#ghSetup') and 'PUBLIC' in A.inner_text('#ghStatTxt') and S['file'] is None,A.inner_text('#ghStatTxt'))
  # wrong repo name
  S['private']=True;A.fill('#repo','not-there');A.fill('#tok',TOK);A.click('#ghConnect');W(1200)
  ok('Missing repository explained','not found' in A.inner_text('#ghStatTxt'),A.inner_text('#ghStatTxt'))
  A.fill('#repo','vault-data');A.fill('#tok',TOK);A.click('#ghConnect');W(2000)
  ok('Private repository accepted and vault uploaded',S['file'] is not None and A.inner_text('#ghStatTxt').startswith('Synced'),A.inner_text('#ghStatTxt'))
  ok('Uploaded file has no plaintext',all(x not in S['file'] for x in ('bank','B@nk1234',TOK)))
  ok('Gist notice stays until dismissed',A.is_visible('#oldGist'))
  A.click('#oldGistDone');W(200);ok('Gist notice dismissed',not A.is_visible('#oldGist'))
  # repository later made public -> sync stops uploading
  puts=S['puts'];S['private']=False
  A.click('#t-vault');A.click('#addBtn');A.fill('#fSite','after-public');A.fill('#fPw','x1!Yz9#q');A.click('#fSave');W(2500)
  ok('Repo turned public: nothing uploaded, warning shown',S['puts']==puts and 'public' in A.inner_text('#syncTxt').lower(),A.inner_text('#syncTxt'))
  S['private']=True;A.click('#t-sync');A.click('#syncNow');W(2000)
  ok('Back to private: sync resumes','after-public' not in S['file'] and S['puts']>puts)
  # conflict handling: someone else wrote between our read and write
  S['conflict_once']=True;A.click('#t-vault');A.click('#addBtn');A.fill('#fSite','conflict-entry');A.fill('#fPw','c0nfl!ct');A.click('#fSave');W(3500)
  st=remote();ok('Conflict (409) retried and saved',len([k for k in st if k.startswith('e-') and not st[k].get('del')])==3 and A.inner_text('#syncTxt')=='Synced',A.inner_text('#syncTxt'))
  # new device downloads from the repo
  B=dev();B.click('#moreOpts');B.click('#ghFirst');B.fill('#tok1',TOK);B.fill('#acct','andrew');B.click('#tok1Go');W(1500)
  B.fill('#acct','andrew');B.fill('#mp','mango river laptop');setkey(B);B.click('#lkGo');W(3000)
  ok('New device downloads from private repo',B.inner_text('#count')=='3 saved',B.inner_text('#count'))
  # protected master password change
  A.click('#t-sync');A.click('#tfaStart');W(300);T=pyotp.TOTP(A.inner_text('#tfaKey').replace(' ',''));A.fill('#tfaCode',fresh(T));A.click('#tfaConfirm');W(1000);A.click('#recDone');W(300)
  ok('Code box appears when 2FA is on',A.is_visible('#cpCodeWrap'))
  A.fill('#cpOld','mango river laptop');A.fill('#cpNew','purple ocean bicycle 42');A.fill('#cpNew2','purple ocean bicycle 42');setcpkey(A);A.click('#cpGo');kit(A)
  ok('Change refused without code','authenticator' in A.inner_text('#cpErr'),A.inner_text('#cpErr'))
  A.fill('#cpCode','123456');setcpkey(A);A.click('#cpGo');kit(A)
  ok('Change refused with wrong code, nothing changed','Wrong authenticator code' in A.inner_text('#cpErr'),A.inner_text('#cpErr'))
  A.click('#lockBtn');ok('Change master password hidden while locked',not A.is_visible('#secCard'))
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.evaluate("v=>{document.getElementById('code').value=v}",fresh(T));setkey(A);A.click('#lkGo');W(3000)
  ok('Old password still works after refused change',A.is_visible('#vault'))
  A.click('#t-sync');A.fill('#cpOld','mango river laptop');A.fill('#cpNew','purple ocean bicycle 42');A.fill('#cpNew2','purple ocean bicycle 42');A.fill('#cpCode',fresh(T));setcpkey(A);A.click('#cpGo');kit(A)
  ok('Change works with password + code',A.inner_text('#cpErr')=='' ,A.inner_text('#cpErr'))
  A.click('#lockBtn');A.fill('#acct','andrew');A.fill('#mp','purple ocean bicycle 42');A.evaluate("v=>{document.getElementById('code').value=v}",fresh(T));setkey(A);A.click('#lkGo');W(3000);ok('New master password accepted',A.is_visible('#vault'))
  ok('No page errors',not errs,errs)
  b.close()
srv.shutdown()
for x in R:print(*x)
