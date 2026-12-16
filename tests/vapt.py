import sys,json,itertools,http.server,threading,functools
from playwright.sync_api import sync_playwright
http.server.SimpleHTTPRequestHandler.log_message=lambda *a:None
import os;ROOT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')
h=functools.partial(http.server.SimpleHTTPRequestHandler,directory=ROOT)
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),h);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_address[1]}/'
R=[];ok=lambda n,c,x='':R.append(('SAFE' if c else 'VULN',n,str(x)[:150]))
TOK='ghp_good';GISTS={};ids=itertools.count(1)
def api(route):
  req=route.request;u=req.url.replace('https://api.github.com','');hdr={'Access-Control-Allow-Origin':'*','Content-Type':'application/json'}
  if req.method=='OPTIONS':return route.fulfill(status=204,headers={**hdr,'Access-Control-Allow-Headers':'*','Access-Control-Allow-Methods':'*'})
  if req.headers.get('authorization')!='Bearer '+TOK:return route.fulfill(status=401,headers=hdr,body='{}')
  if u=='/user':return route.fulfill(headers=hdr,body='{"login":"Hugetries"}')
  if u.startswith('/gists?'):return route.fulfill(headers=hdr,body=json.dumps([{'id':k,'files':{n:{} for n in g['files']}} for k,g in GISTS.items()]))
  if u=='/gists':
    b=json.loads(req.post_data);k=str(next(ids));GISTS[k]={'id':k,'files':{n:{'content':f['content'],'truncated':False} for n,f in b['files'].items()}}
    return route.fulfill(status=201,headers=hdr,body=json.dumps(GISTS[k]))
  k=u.split('/')[2]
  if req.method=='PATCH':
    for n,f in json.loads(req.post_data)['files'].items():GISTS[k]['files'][n]={'content':f['content'],'truncated':False}
  return route.fulfill(headers=hdr,body=json.dumps(GISTS[k]))
with sync_playwright() as p:
  b=p.chromium.launch(args=['--no-sandbox'])
  c=b.new_context(service_workers='block',permissions=['clipboard-read','clipboard-write']);c.route('https://api.github.com/**',api)
  alerts=[];pg=c.new_page();pg.on('dialog',lambda d:(alerts.append(d.message),d.dismiss()));W=pg.wait_for_timeout
  pg.goto(URL);W(500)
  # autocomplete leakage
  ac=pg.evaluate("[...document.querySelectorAll('input[type=password]')].map(i=>i.id+':'+i.autocomplete)")
  ok('Browser will not offer to save master/entry passwords',all(x.endswith(':off') for x in ac),ac)
  pg.fill('#mp','mango river laptop');pg.fill('#mp2','mango river laptop');pg.click('#lkGo');W(2500)
  # XSS in every field
  X='<img src=x onerror=alert(1)><script>alert(2)</script>"><svg onload=alert(3)>'
  pg.click('#addBtn');pg.fill('#fSite',X);pg.fill('#fUser',X);pg.fill('#fNote',X);pg.fill('#fPw',X);pg.click('#fSave');W(600)
  pg.click('#list button[aria-label="Show password"]');pg.click('#list button[aria-label="Show keys"]');W(600)
  pg.fill('#q',X);W(200);pg.fill('#q','')
  ok('Stored XSS (site/user/note/password fields)',not alerts and pg.locator('#list img, #list script, #list svg[onload]').count()==0,alerts)
  # clickjacking
  fr=b.new_page();fr.set_content(f'<iframe id=f src="{URL}" style="width:800px;height:600px"></iframe>');W(1500)
  vis=fr.frame_locator('#f').locator('body').evaluate("b=>getComputedStyle(b).display!=='none'&&!!document.getElementById('lkTitle')&&getComputedStyle(document.documentElement).visibility!=='hidden'")
  ok('Clickjacking: app refuses to run inside another site\'s frame',not vis,'framed and usable' if vis else 'blocked')
  # malicious backup: proto keys + future tombstone + oversized fields
  st=json.loads(pg.evaluate("localStorage.getItem('pwvault-store-v1')"))
  eid=[k for k in st if k.startswith('e-')][0]
  evil={'app':'password-vault','v':1,'store':{**st,'__proto__':{'polluted':1},'constructor':{'x':1},eid:{'del':True,'t':9e15},'zzz':{'m':'A'*10,'p':'B','t':1}}}
  open('/tmp/evil.json','w').write(json.dumps(evil))
  pg.click('#t-sync');pg.set_input_files('#impFile','/tmp/evil.json');W(600)
  after=json.loads(pg.evaluate("localStorage.getItem('pwvault-store-v1')") or '{}')
  ok('Import: rejects junk keys (__proto__/constructor/unknown ids)',not any(k in after for k in ('__proto__','constructor','zzz')),[k for k in after])
  ok('Import: future-dated delete cannot permanently kill an entry',not (after.get(eid,{}).get('t',0)>4e12),after.get(eid))
  ok('No prototype pollution',pg.evaluate("({}).polluted===undefined"))
  # oversized import
  open('/tmp/big.json','w').write('{"app":"password-vault","store":{"vault":{"salt":"x"},"pad":"'+'A'*30_000_000+'"}}')
  pg.set_input_files('#impFile','/tmp/big.json');W(1500)
  ok('Import: oversized file refused',('too large' in pg.inner_text('#bkMsg').lower()),pg.inner_text('#bkMsg'))
  # fake master-password rotation pushed through gist by token thief
  pg.evaluate("localStorage.removeItem('pwvault-store-v1');localStorage.removeItem('pwvault-sync-v1')");pg.reload();W(500)
  pg.fill('#mp','mango river laptop');pg.fill('#mp2','mango river laptop');pg.click('#lkGo');W(2500)
  pg.click('#addBtn');pg.fill('#fSite','bank');pg.fill('#fPw','RealSecret1!');pg.click('#fSave');W(400)
  pg.click('#t-sync');pg.fill('#tok',TOK);pg.click('#ghConnect');W(2000)
  real=json.loads(pg.evaluate("localStorage.getItem('pwvault-store-v1')"))
  g=list(GISTS.values())[-1];gs=json.loads(g['files']['password-vault.json']['content'])
  gs['store']={'vault':{'salt':'QUJDREVGR0hJSktMTU5PUA','iter':600000,'check':'AAAA','created':1,'t':9e15,'prev':real['vault']['salt']}}
  g['files']['password-vault.json']['content']=json.dumps(gs)
  pg.click('#syncNow');W(2000)
  now=json.loads(pg.evaluate("localStorage.getItem('pwvault-store-v1')"))
  ok('Fake "password changed" from GitHub cannot replace local vault',now.get('vault',{}).get('salt')==real['vault']['salt'] and any(k.startswith('e-') for k in now),'local vault replaced by attacker data' if now.get('vault',{}).get('salt')!=real['vault']['salt'] else 'kept')
  # still able to unlock own vault afterwards
  if pg.is_visible('#lockScr'):
    pg.fill('#mp','mango river laptop');pg.click('#lkGo');W(2500)
  ok('Owner can still open their own vault after the attack',pg.is_visible('#vault') and 'bank' in pg.inner_text('#list'))
  # leaving the app locks it, clipboard kept for pasting
  pg.click('#list button[aria-label="Copy password"] >> nth=0');W(300)
  pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});document.dispatchEvent(new Event('visibilitychange'))");W(300)
  ok('Leaving the app locks the vault',pg.is_visible('#lockScr') and not pg.is_visible('#vault'))
  ok('Copied password still pasteable after leaving',pg.evaluate('navigator.clipboard.readText()')=='RealSecret1!')
  pg.evaluate("Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});document.dispatchEvent(new Event('visibilitychange'))")
  pg.fill('#mp','mango river laptop');pg.click('#lkGo');W(2500)
  # token handling
  reqs=[];c.on('request',lambda r:reqs.append((r.url,r.headers.get('authorization'))))
  pg.click('#t-sync');pg.click('#syncNow') if pg.is_visible('#syncNow') else None;W(1500)
  ok('Token only sent to api.github.com',all(u.startswith('https://api.github.com') for u,a in reqs if a),[u for u,a in reqs if a and not u.startswith('https://api.github.com')])
  ls=pg.evaluate("JSON.stringify(localStorage)")
  ok('No secrets readable in localStorage',all(x not in ls for x in (TOK,'RealSecret1','bank','mango')))
  b.close()
srv.shutdown()
for x in R:print(*x)
