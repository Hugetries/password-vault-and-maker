"""Make password: methods, styles, several named keys, key files, sync to another device."""
import sys,os,re,http.server,threading,functools
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from ghmock import api,TOK,kit
from playwright.sync_api import sync_playwright
CHROME=os.environ.get('CHROME') or None
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..'))
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('PASS' if c else 'FAIL',n,str(x)[:160]))
with sync_playwright() as p:
  b=p.chromium.launch(executable_path=CHROME,args=['--no-sandbox']);errs=[]
  def dev():
    c=b.new_context(service_workers='block',accept_downloads=True,permissions=['clipboard-read','clipboard-write']);c.route('https://api.github.com/**',api)
    pg=c.new_page();pg.on('pageerror',lambda e:errs.append(str(e)));pg.goto(URL);pg.wait_for_timeout(500);return pg
  A=dev();W=A.wait_for_timeout
  A.fill('#acct','andrew');A.fill('#mp','mango river laptop');A.fill('#mp2','mango river laptop');A.click('#lkGo');kit(A)
  A.click('#t-sync');A.click('#newKey');W(500)
  # named keys
  A.fill('#kName','Work');A.click('#kNew');W(800)
  ok('New named key appears in the list','Work' in A.inner_text('#keyList'),A.inner_text('#keyList'))
  A.click('#keyList button:has-text("Show")');W(100);wk=re.search(r'[A-Z2-7]{4}(-[A-Z2-7]{4}){7}',A.inner_text('#keyList'))
  ok('Named key looks like the account key (8 groups of 4)',bool(wk));wk=wk.group(0) if wk else ''
  A.fill('#kName','Work');A.click('#kNew');W(300);ok('Duplicate names refused','already' in A.inner_text('#kErr'))
  A.fill('#kName','Old laptop key');A.fill('#kVal','key1.'+'A'*43);A.click('#kAdd');W(800)
  ok('Existing key can be added','Old laptop key' in A.inner_text('#keyList'))
  with A.expect_download() as d:A.click('#keyList .krow:has-text("Work") button:has-text("Download")')
  txt=open(d.value.path()).read();ok('Key file holds name and key','Key name: Work' in txt and wk in txt)
  ok('Key file name has the key name and date',re.match(r'make-password-key-Work-\d{4}-\d\d-\d\d\.txt',d.value.suggested_filename),d.value.suggested_filename)
  # make passwords
  A.click('#t-vault');A.click('#addBtn');W(200)
  opts=A.evaluate("[...document.getElementById('mkKeySel').options].map(o=>o.text)")
  ok('Key picker lists Main and named keys',opts[0]=='Main' and 'Work' in opts and 'Old laptop key' in opts,opts)
  def make(plain,key='Main',alg='pbkdf2',style='all',L=None):
    A.select_option('#mkKeySel',label=key);A.select_option('#mkAlg',alg);A.select_option('#mkStyle',style)
    if L:A.evaluate("L=>{const r=document.getElementById('len');r.value=L;r.dispatchEvent(new Event('input'))}",L)
    A.fill('#plain',plain);W(2500 if alg=='pbkdf512' else 1200);return A.inner_text('#outPw')
  base=make('gmail andrew')
  outs={a:make('gmail andrew',alg=a) for a in ('pbkdf2','pbkdf512','hmac256','hmac512','aes')}
  ok('Standard method unchanged from before',outs['pbkdf2']==base)
  ok('Each method gives a different password',len(set(outs.values()))==5,outs)
  ok('Same inputs give the same password again',make('gmail andrew',alg='hmac512')==outs['hmac512'])
  ok('Different key gives a different password',make('gmail andrew',key='Work')!=base)
  an=make('gmail andrew',style='alnum',L=16);ok('Letters and numbers style',len(an)==16 and an.isalnum(),an)
  pin=make('bank card',style='pin');ok('PIN style: 6 digits by default',pin.isdigit() and len(pin)==6,pin)
  wd=make('netflix',style='words');ok('Words style: 4 words + number',re.fullmatch(r'[A-Z][a-z]+(-[a-z]+){3}-\d\d',wd) is not None,wd)
  # save with a recipe, edit restores it
  final=make('steam games',key='Work',alg='aes',style='alnum',L=18)
  A.fill('#fSite','steam');A.click('#fSave');W(800)
  A.click('#list button[aria-label="Show keys"]');W(300);t=A.inner_text('#list')
  ok('Details show key, method and style','key: Work' in t and 'AES-256' in t and '18 characters' in t,t[:200])
  A.click('#list button[aria-label="Edit"]');W(1800)
  ok('Edit restores key, method, style and length',A.input_value('#mkKeySel')!='mkkey' and A.input_value('#mkAlg')=='aes' and A.input_value('#mkStyle')=='alnum' and A.input_value('#len')=='18' and A.inner_text('#outPw')==final,(A.input_value('#mkAlg'),A.input_value('#mkStyle'),A.input_value('#len')))
  A.click('#fCancel')
  # keys sync to another device
  A.click('#t-sync');W(200);A.fill('#tok',TOK);A.click('#ghConnect');W(2500)
  B=dev();B.click('#moreOpts');B.fill('#acct','andrew');B.click('#ghFirst');B.fill('#tok1',TOK);B.click('#tok1Go');W(2000)
  from ghmock import setkey
  B.fill('#acct','andrew');B.fill('#mp','mango river laptop');setkey(B);B.click('#lkGo');W(3500)
  B.click('#t-sync');W(300)
  ok('Named keys arrive on the other device','Work' in B.inner_text('#keyList') and 'Old laptop key' in B.inner_text('#keyList'))
  B.click('#t-vault');B.click('#list button[aria-label="Edit"]');W(2000)
  ok('Other device makes the same password from the recipe',B.inner_text('#outPw')==final)
  B.click('#fCancel')
  # delete a key
  A.click('#t-sync');A.click('#keyList .krow:has-text("Old laptop key") button:has-text("Delete")');A.click('#keyList .krow:has-text("Old laptop key") button:has-text("Delete")');W(800)
  ok('Key can be deleted','Old laptop key' not in A.inner_text('#keyList'))
  ok('No page errors',not errs,errs)
for r in R:print(*r)
print(f"{sum(r[0]=='PASS' for r in R)}/{len(R)} passed");sys.exit(1 if any(r[0]=='FAIL' for r in R) else 0)
