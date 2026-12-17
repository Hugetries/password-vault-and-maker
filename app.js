{
if(window.top!==window.self)throw new Error('Refusing to run inside a frame'); // anti-clickjacking: page stays hidden
document.getElementById('noframe').remove();
const $=id=>document.getElementById(id);
const te=new TextEncoder(),td=new TextDecoder();
const FAIL='pwvault-fail-v1',ITER=600000,CHECK='vault-ok-v1',CHECK2='vault-ok-v2',LOCK_MS=5*60*1000;
// each account has its own storage slot, named by a hash of the username (the screen never lists accounts)
const L_STORE='pwvault-store-v1',L_SYNC='pwvault-sync-v1',L_PREV='pwvault-prev-v1',L_LAST='pwvault-totp-last-v1';
let STORE=null,SYNC=null,PREV=null,LAST=null,acctName=null,acctSlot=null;
const akey=(slot,part)=>'pwv2:'+slot+':'+part;
function useAcct(slot,name){acctSlot=slot;acctName=name;STORE=akey(slot,'store');SYNC=akey(slot,'sync');PREV=akey(slot,'prev');LAST=akey(slot,'last')}
function noAcct(){acctSlot=acctName=STORE=SYNC=PREV=LAST=null}
const normUser=u=>u.trim().toLowerCase();
async function slotOf(u){return b64(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode('pwvault-acct-v1|'+normUser(u))))).slice(0,22)}
// new accounts (kdf 2) mix the username into the key, so a copy of the data also needs the username
const kdfIn=(user,pw,kdf,key)=>kdf===3?normUser(user)+'\n'+pw+'\n'+(key||''):kdf===2?normUser(user)+'\n'+pw:pw;
// account key: 160 random bits, shown once, never stored on the device
const KEYRE=/[A-Z2-7]{4}(?:-[A-Z2-7]{4}){7}/;
function genAcctKey(){return b32enc(rnd(20)).match(/.{4}/g).join('-')}
function normKey(v){const f=(v||'').toUpperCase().match(KEYRE);if(f)v=f[0];   // pasted the whole key file? take just the key
  const m=(v||'').toUpperCase().replace(/0/g,'O').replace(/1/g,'I').replace(/8/g,'B').replace(/[^A-Z2-7]/g,'');return m.length===32?m:''}   // 0/1/8 never appear in a key: read them as O/I/B
const accountsExist=()=>Object.keys(localStorage).some(k=>/^pwv2:.+:store$/.test(k))||!!(()=>{try{return JSON.parse(localStorage.getItem(L_STORE)).vault}catch(e){return null}})();
const legacyExists=()=>{try{return !!JSON.parse(localStorage.getItem(L_STORE)).vault}catch(e){return false}};
const b64=u=>{let s='';for(const b of u)s+=String.fromCharCode(b);return btoa(s).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')};
const unb64=s=>{s=s.replace(/-/g,'+').replace(/_/g,'/');while(s.length%4)s+='=';return Uint8Array.from(atob(s),c=>c.charCodeAt(0))};
const rnd=n=>crypto.getRandomValues(new Uint8Array(n));
const aesKey=(raw,use)=>crypto.subtle.importKey('raw',raw,'AES-GCM',false,use);
const gcm=(iv,aad)=>aad?{name:'AES-GCM',iv,additionalData:te.encode(aad)}:{name:'AES-GCM',iv};
async function encB(key,bytes,aad){const iv=rnd(12);const ct=new Uint8Array(await crypto.subtle.encrypt(gcm(iv,aad),key,bytes));const a=new Uint8Array(12+ct.length);a.set(iv);a.set(ct,12);return b64(a)}
async function decB(key,s,aad){const a=unb64(s);return new Uint8Array(await crypto.subtle.decrypt(gcm(a.slice(0,12),aad),key,a.slice(12)))}
// every record is bound to its own id and time, so an old copy or a copy under another id will not decrypt
let strict=false;
const bind=(id,t)=>id+'|'+t;
async function encDoc(id,t,bytes,key=vk){return encB(key,bytes,bind(id,t))}
async function decDoc(id,d,key=vk){try{return await decB(key,d.m,bind(id,d.t))}catch(e){if(strict)throw e;return decB(key,d.m)}}
async function verifyDoc(id,d,key=vk){
  try{
    if(d.del){if(!d.m)return !strict;return td.decode(await decDoc(id,d,key))==='del'}
    const pt=await decDoc(id,d,key);
    if(id==='totp'){const j=JSON.parse(td.decode(pt));return typeof j.s==='string'&&Array.isArray(j.rec)}
    if(id.startsWith('e-')){const j=JSON.parse(td.decode(pt));return typeof j.site==='string'&&typeof j.k==='string'}
    if(id.startsWith('d-')){const j=JSON.parse(td.decode(pt));return typeof j.name==='string'&&typeof j.last==='number'}
    if(id.startsWith('x-'))return td.decode(pt)==='kicked';
    return true;
  }catch(e){return false}
}
async function delRecord(id){const t=Date.now();return {del:true,t,m:await encDoc(id,t,te.encode('del'))}}
async function deriveVault(pw,salt,iter){
  const k=await crypto.subtle.importKey('raw',te.encode(pw),'PBKDF2',false,['deriveKey']);
  return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt:unb64(salt),iterations:iter},k,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
}
const SETS=['abcdefghijkmnpqrstuvwxyz','ABCDEFGHJKLMNPQRSTUVWXYZ','23456789','!@#$%^&*-_=+?'];
function pick(bytes,L){const all=SETS.join('');let i=0;
  while(i<bytes.length){let o='';while(o.length<L&&i<bytes.length){const x=bytes[i++];if(x<256-256%all.length)o+=all[x%all.length]}
    if(o.length===L&&SETS.every(c=>[...o].some(ch=>c.includes(ch))))return o}return null}
const STYLES={all:SETS,alnum:SETS.slice(0,3),pin:['0123456789']};
function pickFrom(bytes,L,sets){const all=sets.join('');let i=0;
  while(i<bytes.length){let o='';while(o.length<L&&i<bytes.length){const x=bytes[i++];if(x<256-256%all.length)o+=all[x%all.length]}
    if(o.length===L&&sets.every(c=>[...o].some(ch=>c.includes(ch))))return o}return null}
const WORDS='able acid aged also area army away baby back ball band bank base bath bear beat bell belt best bird blue boat body bone book boot born both bowl brave bread brick bring brown build burn bush busy cake calm camp card care cart cash cast cave chair chalk chess chip city clay clean clock cloud coal coast coat code coin cold comb cook cool copy corn cost crab crew crop crow cube cup curl cute dark dawn deep deer desk dial dice dish dock door dove draw dream dress drop drum duck dust each early earth east easy edge eight empty even fact fair farm fast feet fern fill film find fire fish five flag flat flute foam fog fold food foot fork fox free frog fruit fuel full game gate gift glad glass glow goal gold good grape grass green grid gulf hair half hand happy harp hawk heat herb hill home honey hook horn horse hour huge idea inch iron island jade jam jazz jelly jump kale keep kind king kite knee lake lamp land last leaf lemon light lily lime lion list loaf long loud lucky lunar magic mango map maple march mask meal melon mild milk mint moon moss mouse music nail navy neat nest night noble north oak ocean olive open orbit owl paint palm paper park peach pearl pen pepper piano pilot pink pine plum pond pool quiet rain red reef rice ring river road rock roof rose ruby sail salt sand seed shell ship silk silver sky snow soap sock soft solar song spoon star stone storm sugar sun swan table tea tent tiger toast tree tulip wave wind wolf wood yard'.split(' ');
async function expand(alg,key,plain){   // 512 bytes from plain text + key, different for each method
  const tk=te.encode(key),tp=te.encode(plain);
  if(alg==='pbkdf2'){const k=await crypto.subtle.importKey('raw',tp,'PBKDF2',false,['deriveBits']);
    return new Uint8Array(await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt:te.encode('mkpw-v1|'+key),iterations:200000},k,4096))}
  if(alg==='pbkdf512'){const k=await crypto.subtle.importKey('raw',tp,'PBKDF2',false,['deriveBits']);
    return new Uint8Array(await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-512',salt:te.encode('mkpw-v2|sha512|'+key),iterations:600000},k,4096))}
  if(alg==='hmac256'||alg==='hmac512'){const h=alg==='hmac256'?'SHA-256':'SHA-512',n=alg==='hmac256'?16:8;
    const k=await crypto.subtle.importKey('raw',tk,{name:'HMAC',hash:h},false,['sign']);const out=[];
    for(let i=0;i<n;i++)out.push(new Uint8Array(await crypto.subtle.sign('HMAC',k,te.encode('mkpw-v2|'+alg+'|'+i+'|'+plain))));
    const r=new Uint8Array(512);let o=0;for(const b of out){r.set(b,o);o+=b.length}return r}
  if(alg==='aes'){const kb=await crypto.subtle.digest('SHA-256',te.encode('mkpw-v2|aes|'+key));
    const k=await crypto.subtle.importKey('raw',kb,'AES-CTR',false,['encrypt']);
    const ctr=new Uint8Array(await crypto.subtle.digest('SHA-256',te.encode('mkpw-v2|aes-iv|'+plain))).slice(0,16);ctr.fill(0,12);
    return new Uint8Array(await crypto.subtle.encrypt({name:'AES-CTR',counter:ctr,length:32},k,new Uint8Array(512)))}
  throw new Error('method')}
function shape(bytes,style,L){
  if(style==='words'){const w=[];for(let i=0;i<L;i++)w.push(WORDS[bytes[i]]);w[0]=w[0][0].toUpperCase()+w[0].slice(1);
    return w.join('-')+'-'+(bytes[L]%90+10)}
  return pickFrom(bytes,L,STYLES[style]||SETS)}
const LENS={all:[12,40,20],alnum:[12,40,20],pin:[4,12,6],words:[3,8,4]};
function genPw(L=20){for(;;){const r=pick(rnd(512),L);if(r)return r}}
const ICON={copy:'<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h10"/>',user:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',eye:'<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',eyeoff:'<path d="M3 3l18 18M10.6 5.1A10 10 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.2M6.6 6.6A17 17 0 0 0 2 12s3.5 7 10 7a9.7 9.7 0 0 0 5.4-1.6M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',key:'<circle cx="8" cy="15" r="4"/><path d="M10.8 12.2 20 3M17 6l3 3M15 8l2 2"/>',edit:'<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13 7 4 4"/>',trash:'<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>'};
const svg=n=>`<svg class="i" viewBox="0 0 24 24" aria-hidden="true">${ICON[n]}</svg>`;
let toastT;function toast(t,ms=1800,kind=''){const e=$('toast');e.textContent=t;e.className='toast on '+kind;clearTimeout(toastT);toastT=setTimeout(()=>e.classList.remove('on'),ms)}
let clipT=null,clipAt=0;
function clearClip(){clearTimeout(clipT);if(clipT){clipT=null;try{navigator.clipboard.writeText('').catch(()=>{})}catch(e){}}}
async function copy(text,what){
  try{await navigator.clipboard.writeText(text)}catch(e){toast('Copy failed');return}
  if(what==='Username'){toast('Username copied');return}
  clearTimeout(clipT);clipAt=Date.now()+30000;clipT=setTimeout(clearClip,30000);toast(what+' copied · clears in 30s');
}
const toggle=(inp,btn)=>{$(btn).onclick=()=>{const i=$(inp),s=i.type==='password';i.type=s?'text':'password';$(btn).textContent=s?'Hide':'Show'}};
toggle('mp','mpShow');toggle('akey','akeyShow');toggle('fPw','fPwShow');toggle('mkKey','mkKeyShow');

// master password strength
const WEAK=['password','123456','qwerty','abc123','iloveyou','admin','welcome','letmein','andrew','malaysia','111111','000000'];
function strength(pw){
  let pool=0;if(/[a-z]/.test(pw))pool+=26;if(/[A-Z]/.test(pw))pool+=26;if(/\d/.test(pw))pool+=10;if(/[^a-zA-Z\d]/.test(pw))pool+=33;
  let bits=pw.length*Math.log2(pool||1)*Math.min(1,new Set(pw).size/Math.max(4,pw.length*0.5));
  const low=pw.toLowerCase();if(WEAK.some(w=>low.includes(w)))bits*=0.6;if(/(.)\1{3,}/.test(pw))bits*=0.6;
  return Math.round(bits);
}
function showStr(pw,bar,txt){
  const b=strength(pw),lv=b<45?['Weak','var(--bad)',25]:b<60?['Okay','#e0a800',50]:b<80?['Good','#6fbf3a',75]:['Strong','var(--good)',100];
  $(bar).style.width=pw?lv[2]+'%':'0';$(bar).style.background=lv[1];$(txt).textContent=pw?lv[0]+' · about '+b+' bits':'';return b;
}
$('mp').addEventListener('input',()=>{if(mode==='create')showStr($('mp').value,'sBar','sTxt')});
$('cpNew').addEventListener('input',()=>showStr($('cpNew').value,'cBar','cTxt'));

// tabs
// ---------- Back button: close panel -> back to Passwords -> press twice to lock ----------
let skipPop=0,backArm=false;
const navTop=()=>history.state&&history.state.pv;
function navPush(v){if(vk&&navTop()!==v)history.pushState({pv:v},'')}
function navPop(v){if(navTop()===v){skipPop++;history.back()}}
addEventListener('popstate',()=>{
  if(skipPop){skipPop--;return}
  if(pending){cancelKit();return}
  if(!vk)return;
  if(!$('ov').hidden){closeForm(true);return}
  if(!$('v-sync').hidden){tab('vault',true);return}
  if(backArm){backArm=false;lock();return}
  backArm=true;toast('Press back again to lock');history.pushState({pv:'main'},'');setTimeout(()=>{backArm=false},2000);
});
function tab(t,fromBack){
  if(vk&&!fromBack){if(t==='sync')navPush('sync');else navPop('sync')}if(!vk)t='vault';['vault','sync'].forEach(k=>{$('t-'+k).setAttribute('aria-selected',k===t);$('v-'+k).hidden=k!==t})}
$('t-vault').onclick=()=>tab('vault');$('t-sync').onclick=()=>tab('sync');$('syncBanner').onclick=()=>tab('sync');

// ---------- validation of anything loaded from storage, backups or GitHub ----------
const MAXB=5*1024*1024,B64=/^[A-Za-z0-9_-]+$/,IDRE=/^(vault|mkkey|totp|[edxk]-[A-Za-z0-9_-]{1,40})$/;
const s64=(v,max)=>typeof v==='string'&&v.length>0&&v.length<=max&&B64.test(v);
const num=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
function cleanT(t){const lim=Date.now()+300000;return num(t)?Math.min(t,lim):0}
function validVault(v){
  if(!v||typeof v!=='object')return null;
  let salt;try{salt=s64(v.salt,64)&&unb64(v.salt)}catch(e){return null}
  if(!salt||salt.length<16||!Number.isInteger(v.iter)||v.iter<100000||v.iter>10000000||!s64(v.check,200))return null;
  const o={salt:v.salt,iter:v.iter,check:v.check,created:num(v.created)?v.created:0,t:cleanT(v.t)};
  if(v.prev!==undefined){if(!s64(v.prev,64))return null;o.prev=v.prev}
  if(v.kdf===2||v.kdf===3)o.kdf=v.kdf;
  return o;
}
function sanitize(src){
  const out=Object.create(null);if(!src||typeof src!=='object'||Array.isArray(src))return {};
  for(const id of Object.keys(src)){
    if(!IDRE.test(id))continue;const d=src[id];if(!d||typeof d!=='object')continue;
    if(id==='vault'){const v=validVault(d);if(v)out.vault=v;continue}
    if(d.del===true){const o={del:true,t:cleanT(d.t)};if(s64(d.m,400))o.m=d.m;out[id]=o;continue}
    if(id==='totp'){if(s64(d.m,4000))out[id]={m:d.m,t:cleanT(d.t)};continue}
    if(id==='mkkey'){if(s64(d.m,400))out[id]={m:d.m,t:cleanT(d.t)};continue}
    if(/^[dxk]-/.test(id)){if(s64(d.m,20000))out[id]={m:d.m,t:cleanT(d.t)};continue}
    if(s64(d.p,8000)&&s64(d.m,20000))out[id]={p:d.p,m:d.m,t:cleanT(d.t)};
  }
  return Object.assign({},out);
}

// ---------- local store (with delete markers so sync can spread deletions) ----------
const readJ=(k,d)=>{try{return JSON.parse(localStorage.getItem(k))||d}catch(e){return d}};
let store={},meta=null,mode=accountsExist()?'signin':'create',vk=null,docs=[],keyDoc=null,savedKey=null;
let dec=new Map(),open=new Set(),details=new Set(),editId=null,armed=null,lockT=null,keyArm=false;
function save(fromSync){if(!STORE)return;localStorage.setItem(STORE,JSON.stringify(store));refresh();if(!fromSync)queueSync()}
function setDoc(id,d){store[id]=d;save()}
async function delDoc(id){store[id]=await delRecord(id);save()}
function refresh(){
  meta=store.vault||null;
  docs=Object.entries(store).filter(([id,d])=>id.startsWith('e-')&&!d.del).map(([id,data])=>({id,data}));
  keyDoc=store.mkkey&&!store.mkkey.del?store.mkkey:null;
  if(vk){decryptAll().then(()=>{loadKey();render()})}else showLock();
}
addEventListener('storage',e=>{if(STORE&&e.key===STORE){store=sanitize(readJ(STORE,{}));refresh()}});
try{navigator.storage&&navigator.storage.persist&&navigator.storage.persist()}catch(e){}

// ---------- lock screen ----------
function showLock(){
  $('whoChip').hidden=true;$('lockScr').hidden=false;$('vault').hidden=true;$('lockBtn').hidden=true;$('tabs').hidden=true;$('v-sync').hidden=true;$('v-vault').hidden=false;$('lkForm').hidden=false;$('who').textContent='';
  const setup=mode==='create';
  $('lkTitle').textContent=setup?'Create account':'Sign in';
  $('lkText').textContent=setup?'Pick a username and a plain text you can remember. Next, the app gives you an account key to keep safe.':'';$('lkText').hidden=!setup;
  $('mpLbl').textContent=setup?'Master password':'Password';
  $('mp2Wrap').hidden=!setup;$('strWrap').hidden=!setup;$('setupNotes').hidden=!setup;$('lkGo').textContent=setup?'Create account':'Sign in';
  $('moreOpts').hidden=false;$('moreOpts').textContent=setup?'Other options':'Use my account from another device';$('setupAlt').hidden=true;
  $('codeWrap').hidden=setup||!askCode;$('keyWrap').hidden=setup;$('mpLbl').textContent=setup?'Plain text you can remember':'Plain text';
  $('modeLink').textContent=setup?'Already have an account? Sign in':'Create a new account';
  $('legacyNote').hidden=setup||!legacyExists();
  syncUI();tfaUI();waitTick();
}
$('akeyFile').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f)return;
  if(f.size>10000){$('lkErr').textContent="That isn't a key file.";return}
  const m=(await f.text()).toUpperCase().match(KEYRE);if(m){$('akey').value=m[0];$('lkErr').textContent='';toast('Key loaded')}else $('lkErr').textContent="No account key found in that file."};
$('modeLink').onclick=()=>{askCode=false;mode=mode==='create'?'signin':'create';$('lkErr').textContent='';['mp','mp2','code'].forEach(i=>$(i).value='');$('sBar').style.width='0';$('sTxt').textContent='';showLock();$('acct').focus()};
function lock(){
  if(vk&&acctSlot)pendingSlot=pendingRemote?acctSlot:pendingSlot;store={};meta=null;docs=[];keyDoc=null;noAcct();if(!accountsExist())mode='create';else mode='signin';
  askCode=false;strict=false;tfaSecret=null;recShown=null;stage2=null;useRec=false;setRecMode();vk=null;token=null;savedKey=null;dec.clear();open.clear();details.clear();editId=null;armed=null;closeForm();
  ['acct','akey','cpKey','mp','mp2','fPw','fSite','fUser','fNote','q','mkKey','plain','tok','cpOld','cpNew','cpNew2','cpCode','wipeTxt','repo','repo1','code','tfaCode','tfaOffCode'].forEach(i=>$(i).value='');
  $('outPw').textContent='—';$('list').replaceChildren();keyNote();tab('vault');showLock();
}
$('lockBtn').onclick=lock;
let waitT=null;
function waitTick(){   // live countdown: the Sign in button is paused until the wait ends, then everything clears by itself
  clearTimeout(waitT);const left=Math.ceil((readJ(FAIL,{until:0}).until-Date.now())/1000),b=$('lkGo');
  if(left>0&&mode!=='create'){b.disabled=true;b.textContent=`Wait ${left}s`;$('lkWait').hidden=false;$('lkWait').textContent=`Too many tries. You can sign in again in ${left} second${left>1?'s':''}.`;waitT=setTimeout(waitTick,1000)}
  else{$('lkWait').hidden=true;if(b.textContent.startsWith('Wait')){b.disabled=false;b.textContent=mode==='create'?'Create account':'Sign in'}}
}
async function finishUnlock(){localStorage.removeItem(FAIL);if(!strict)await migrate();if(await kickedHere()){goKicked();return}await noteSignIn();await decryptAll();loadKey();showVault();bump();await loadToken()}
function bump(){if(!vk)return;clearTimeout(lockT);lockT=setTimeout(lock,LOCK_MS)}
['click','keydown','touchstart'].forEach(e=>addEventListener(e,bump,{passive:true}));
// Leaving the app locks an open vault at once. On the sign-in screen (and while the new key is shown) you get 2 minutes,
// so you can switch to your authenticator app or save the key and come back without losing what you typed.
const GRACE=120000;let leftAt=0;
const clearSignin=()=>{cancelKit();askCode=false;$('codeWrap').hidden=true;['acct','akey','mp','mp2','code'].forEach(i=>$(i).value='');$('lkErr').textContent=''};
const leave=()=>{if(vk&&$('kitOv').hidden){lock();return}leftAt=Date.now()};
const back=()=>{if(leftAt&&Date.now()-leftAt>GRACE){cancelKit();if(vk)lock();else clearSignin()}leftAt=0};
document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();else{back();if(clipT&&Date.now()>clipAt)clearClip()}});
addEventListener('pageshow',e=>{if(e.persisted)back()});
addEventListener('pagehide',leave);

let askCode=false;   // the 6-digit box only appears once we know two-step login is on for this account
const DUMMY=b64(new Uint8Array(16));
$('lkForm').onsubmit=async e=>{
  e.preventDefault();$('lkErr').textContent='';
  const user=normUser($('acct').value),pw=$('mp').value,code=$('code').value.trim(),create=mode==='create';
  if(!user){$('lkErr').textContent='Type your username';return}
  if(!pw){$('lkErr').textContent=create?'Type a master password':'Type your password';return}
  const fl=readJ(FAIL,{n:0,until:0});
  if(!create&&Date.now()<fl.until){waitTick();return}
  const fail=()=>{const now=Date.now();if(now-(fl.t||0)>15*60000)fl.lvl=0;fl.t=now;fl.n=(fl.n||0)+1;
    if(fl.n>=5){fl.lvl=(fl.lvl||0)+1;fl.until=now+Math.min(30000,10000*fl.lvl);fl.n=0}   // every 5 wrong tries: a wait (10s, 20s, max 30s), then 5 fresh tries
    localStorage.setItem(FAIL,JSON.stringify(fl));setTimeout(waitTick,50);
    return new Error('Sign-in failed. Check your details and try again. First time on this device? Tap "Use my account from another device" below to bring your account here.')};
  $('lkGo').disabled=true;const was=$('lkGo').textContent;$('lkGo').textContent=create?'Creating…':'Signing in…';
  try{
    const slot=await slotOf(user);
    if(create){
      if(user.length<3||user.length>64)throw new Error('Username needs 3 to 64 characters');
      if(localStorage.getItem(akey(slot,'store')))throw new Error('That username is already used on this device. Pick another one.');
      if(pw.length<8)throw new Error('Use at least 8 characters for your plain text');
      if(strength(pw)<25)throw new Error('Too simple. Use a few words, like a short sentence.');
      if(pw!==$('mp2').value)throw new Error("The two plain texts don't match");
      pending={kind:'create',user,pw,slot,key:genAcctKey()};$('mp').value='';$('mp2').value='';$('sBar').style.width='0';$('sTxt').textContent='';showKit(pending.key);return;
    }else{
      let st=sanitize(readJ(akey(slot,'store'),{})),legacy=false;
      if(!st.vault&&legacyExists()){st=sanitize(readJ(L_STORE,{}));legacy=true}
      const typedKey=normKey($('akey').value);
      if($('akey').value.trim()&&!typedKey)throw new Error('That account key is incomplete. It has 32 letters and numbers in 8 groups of 4.');
      const tryKey1=async(v,p)=>{try{const k=await deriveVault(kdfIn(user,p,v.kdf||1,typedKey),v.salt,v.iter),c=td.decode(await decB(k,v.check));if(c===CHECK2){strict=true;return k}if(c===CHECK){strict=false;return k}return null}catch(e){return null}};
      const tryKey=async v=>(await tryKey1(v,pw))||(pw!==pw.trim()&&pw.trim()?await tryKey1(v,pw.trim()):null);   // phone keyboards may add a space
      if(!st.vault){await deriveVault(pw,DUMMY,ITER);throw fail()}   // same delay whether or not the username exists
      let k=null,adopt=null;
      if(pendingRemote&&pendingSlot===slot&&!legacy){
        k=await tryKey(pendingRemote.vault);
        if(k)adopt=pendingRemote;
        else{k=await tryKey(st.vault);if(k){pendingRemote=null;paused=true;setTimeout(()=>{setSync('bad','Sync paused');toast('Sync is paused: the synced copy did not match this password.')},400)}}
      }else k=await tryKey(st.vault);
      if(!k){if(!legacy)noteFail(slot);throw fail()}
      useAcct(slot,user);store=adopt||st;meta=store.vault;
      let rec=null;
      if(totpOn()&&!code){store={};meta=null;noAcct();askCode=true;$('codeWrap').hidden=false;$('code').focus();
        throw new Error('Two-step login is on. Type the 6-digit code from your authenticator app, then tap Sign in.')}
      if(totpOn()){rec=await verifySecond(k,code);if(!rec){store={};meta=null;noAcct();noteFail(slot);fail();throw new Error(code.trim()?'That 6-digit code did not work. If your authenticator app has more than one entry for this app, try the other one, and use the newest code.':'Type the 6-digit code from your authenticator app.')}}
      if(adopt){localStorage.setItem(PREV,JSON.stringify(st));pendingRemote=null;pendingSlot=null;paused=false}
      if(legacy){   // first sign-in after the accounts update: move the old single vault into this account
        localStorage.setItem(STORE,JSON.stringify(store));
        const ls=localStorage.getItem(L_SYNC);if(ls)localStorage.setItem(SYNC,ls);
        const ll=localStorage.getItem(L_LAST);if(ll)localStorage.setItem(LAST,ll);
        [L_STORE,L_SYNC,L_PREV,L_LAST].forEach(x=>localStorage.removeItem(x));
        setTimeout(()=>toast(`Your vault now belongs to the account "${user}"`),500);
      }
      vk=k;save(true);
      if(rec==='rec'){const left=(await readTotp(vk)).rec.length;setTimeout(()=>toast(`Recovery code used. ${left} left.`),300)}
    }
    $('mp').value='';$('mp2').value='';$('code').value='';$('akey').value='';useRec=false;setRecMode();
    await finishUnlock();
  }catch(x){$('lkErr').textContent=x.message||'Something went wrong. Try again.'}
  finally{$('lkGo').disabled=false;$('lkGo').textContent=was}
};

// one-time upgrade of older vaults: bind every record to its id and time
async function migrate(){
  const now=Date.now(),next={};
  for(const [id,d] of Object.entries(store)){
    if(id==='vault'){next[id]=d;continue}
    if(d.del){next[id]={del:true,t:now,m:await encDoc(id,now,te.encode('del'))};continue}
    try{next[id]={...d,m:await encDoc(id,now,await decB(vk,d.m)),t:now}}catch(e){next[id]=d}
  }
  next.vault={...store.vault,check:await encB(vk,te.encode(CHECK2))};
  store=next;strict=true;dec.clear();save();
}

// ---------- vault ----------
async function decryptAll(){
  for(const d of docs){
    const c=dec.get(d.id);if(c&&c.raw===d.data)continue;
    try{dec.set(d.id,{raw:d.data,...JSON.parse(td.decode(await decDoc(d.id,d.data)))})}
    catch(e){dec.set(d.id,{raw:d.data,site:'(could not decrypt)',user:'',note:'',k:null})}
  }
  for(const id of [...dec.keys()])if(!docs.some(d=>d.id===id))dec.delete(id);
}
function showVault(){if(navTop()!=='main')history.pushState({pv:'main'},'');$('who').textContent=acctName||'';$('whoAv').textContent=(acctName||'?')[0].toUpperCase();$('whoChip').hidden=!acctName;$('lockScr').hidden=true;$('vault').hidden=false;$('lockBtn').hidden=false;$('tabs').hidden=false;render();syncUI()}
const COLORS=['#ffd84a','#7cc4ff','#8de0a6','#ffb38a','#c9b6ff','#ff9db5','#7fe0d4'];
const colorOf=s=>{let h=0;for(const c of s)h=(h*31+c.charCodeAt(0))>>>0;return COLORS[h%COLORS.length]};
const el=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
function ab(icon,label,cls,fn,showLabel){const b=el('button','btn '+(showLabel?'':'ib ')+(cls||''));b.type='button';b.innerHTML=svg(icon);if(showLabel)b.append(label);b.title=label;b.setAttribute('aria-label',label);b.onclick=fn;return b}
async function plainOf(id){const d=dec.get(id);return td.decode(await decB(await aesKey(unb64(d.k),['decrypt']),d.raw.p))}

function render(){
  if(!vk)return;
  const q=$('q').value.trim().toLowerCase();
  const rows=docs.map(d=>({id:d.id,...dec.get(d.id)})).filter(r=>r.site!=null)
    .filter(r=>!q||(r.site+' '+r.user).toLowerCase().includes(q)).sort((a,b)=>a.site.localeCompare(b.site));
  $('count').textContent=docs.length?(q?`${rows.length} of ${docs.length}`:`${docs.length} saved`):'';
  const list=$('list');list.replaceChildren();
  if(!docs.length||!rows.length){
    const e=el('div','empty');e.innerHTML=`<div class="art">${svg(docs.length?'eye':'key')}</div>`;
    e.append(el('h3','',docs.length?'Nothing matches':'Your vault is empty'),el('div','',docs.length?'Try another search.':'Tap "Add password" to save your first one.'));
    list.append(e);return;
  }
  for(const r of rows){
    const it=el('article','card item'),top=el('div','top');
    const av=el('div','av',(r.site.replace(/^https?:\/\/(www\.)?/,'')[0]||'?').toUpperCase());av.style.background=colorOf(r.site);
    const nm=el('div','nm'),bt=el('b','',r.site);if(r.mk)bt.append(el('span','tag','Made from key'));nm.append(bt,el('span','',r.user||'No username'));const mk=el('div','mask','••••••••••');mk.setAttribute('aria-hidden','true');top.append(av,nm,mk);it.append(top);
    const acts=el('div','acts');
    const cp=ab('copy','Copy password','pri grow',async()=>copy(await plainOf(r.id),'Password'),true);acts.append(cp);
    if(r.user)acts.append(ab('user','Copy username','',()=>copy(r.user,'Username')));
    acts.append(ab(open.has(r.id)?'eyeoff':'eye',open.has(r.id)?'Hide password':'Show password','',()=>{if(open.has(r.id))open.delete(r.id);else{open.add(r.id);setTimeout(()=>{if(open.delete(r.id))render()},20000)}render()}));
    acts.append(ab('key',details.has(r.id)?'Hide keys':'Show keys','',()=>{details.has(r.id)?details.delete(r.id):details.add(r.id);render()}));
    acts.append(ab('edit','Edit','',()=>openForm(r.id)));
    const del=ab('trash',armed===r.id?'Tap again to delete':'Delete','bad'+(armed===r.id?' cf':''),()=>{
      if(armed!==r.id){armed=r.id;render();setTimeout(()=>{if(armed===r.id){armed=null;render()}},4000);return}
      armed=null;delDoc(r.id).then(()=>toast('Deleted'));
    },armed===r.id);
    acts.append(del);it.append(acts);
    if(open.has(r.id)){const p=el('div','reveal mono','…');it.append(p);plainOf(r.id).then(t=>p.textContent=t).catch(()=>p.textContent='Could not decrypt')}
    if(r.note)it.append(el('div','note',r.note));
    if(details.has(r.id)&&r.k){const dt=el('div','det');if(r.mk){const kn=(keys.find(k=>k.id===(r.mk.key||'mkkey'))||{name:'(deleted key)'}).name,an=({pbkdf2:'Standard',pbkdf512:'PBKDF2-SHA512',hmac256:'HMAC-SHA256',hmac512:'HMAC-SHA512',aes:'AES-256'})[r.mk.alg||'pbkdf2'];
      dt.append(el('b','','Made from plain text'),el('div','mono',`${r.mk.plain}  ·  ${r.mk.len} ${r.mk.style==='words'?'words':r.mk.style==='pin'?'digits':'characters'}  ·  key: ${kn}  ·  ${an}`))}dt.append(el('b','','Encrypted password'),el('div','mono','enc1.'+r.raw.p),el('b','','Its own key (locked by your master password)'),el('div','mono','key1.'+r.k));it.append(dt)}
    list.append(it);
  }
}
$('q').addEventListener('input',render);

// add / edit sheet
function openForm(id){navPush('form');
  editId=id;$('ov').hidden=false;$('fErr').textContent='';$('fPw').type='password';$('fPwShow').textContent='Show';
  made=null;$('plain').value='';$('mkUsed').textContent='';$('outPw').textContent='—';
  if(id){const d=dec.get(id);$('fTitle').textContent='Edit password';$('fSite').value=d.site;$('fUser').value=d.user||'';$('fNote').value=d.note||'';$('fPw').value='';plainOf(id).then(t=>{if(editId===id)$('fPw').value=t});
    if(d.mk){$('mkKeySel').value=keys.some(k=>k.id===d.mk.key)?d.mk.key:'mkkey';$('mkAlg').value=d.mk.alg||'pbkdf2';$('mkStyle').value=d.mk.style||'all';setLens(true);
      $('plain').value=d.mk.plain;$('len').value=d.mk.len;$('lenV').textContent=d.mk.len;made={key:'mkkey',alg:'pbkdf2',style:'all',...d.mk,pw:null};remake(true)}}
  else{$('fTitle').textContent='Add password';['fSite','fUser','fNote','fPw'].forEach(i=>$(i).value='');$('mkAlg').value='pbkdf2';$('mkStyle').value='all';setLens(false);if(keys[0])$('mkKeySel').value=keys[0].id}
  $('mkNoKey').hidden=keys.length>0;
  $('fSite').focus();
}
function closeForm(fromBack){if(!fromBack)navPop('form');$('ov').hidden=true;editId=null;made=null;$('fPw').value='';$('plain').value='';$('outPw').textContent='—'}
$('addBtn').onclick=()=>openForm(null);
$('fCancel').onclick=closeForm;
$('ov').addEventListener('click',e=>{if(e.target===$('ov'))closeForm()});
addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('ov').hidden)closeForm()});
$('fGen').onclick=()=>{made=null;$('mkUsed').textContent='';$('fPw').value=genPw();$('fPw').type='text';$('fPwShow').textContent='Hide'};
$('form').onsubmit=async e=>{
  e.preventDefault();$('fErr').textContent='';
  const site=$('fSite').value.trim(),user=$('fUser').value.trim(),note=$('fNote').value.trim(),pw=$('fPw').value;
  if(!site||!pw){$('fErr').textContent='Site and password are needed';return}
  $('fSave').disabled=true;
  try{
    const raw=rnd(32),k=await aesKey(raw,['encrypt']);
    const id=editId||'e-'+b64(rnd(9)),wasEdit=!!editId,t=Date.now();
    const mk=made&&made.pw===pw?{plain:made.plain,len:made.len,key:made.key,alg:made.alg,style:made.style}:undefined;
    const p=await encB(k,te.encode(pw)),m=await encDoc(id,t,te.encode(JSON.stringify({site,user,note,k:b64(raw),mk})));
    closeForm();setDoc(id,{p,m,t});toast(wasEdit?'Saved changes':'Password saved');
  }catch(x){$('fErr').textContent='Could not save. Try again.'}
  finally{$('fSave').disabled=false}
};

// ---------- make password ----------
async function makePw(plain,key,L,alg='pbkdf2',style='all'){return shape(await expand(alg,key,plain),style,L)}
// named keys: the original key is "Main" (record mkkey); others are k-<id> records holding {name,key}
let keys=[];   // [{id,name,key}]
async function loadKeys(){
  const out=[];if(savedKey)out.push({id:'mkkey',name:'Main',key:savedKey});
  for(const [id,d] of Object.entries(store)){if(!id.startsWith('k-')||d.del)continue;
    try{const j=JSON.parse(td.decode(await decDoc(id,d)));if(typeof j.name==='string'&&typeof j.key==='string')out.push({id,name:j.name.slice(0,40),key:j.key})}catch(e){}}
  out.sort((a,b)=>a.id==='mkkey'?-1:b.id==='mkkey'?1:a.name.localeCompare(b.name));keys=out;keysUI();fillKeySel()}
const keyOf=id=>(keys.find(k=>k.id===id)||{}).key||'';
function fillKeySel(){const sel=$('mkKeySel'),cur=sel.value;sel.replaceChildren(...keys.map(k=>{const o=document.createElement('option');o.value=k.id;o.textContent=k.name;return o}));
  if(keys.some(k=>k.id===cur))sel.value=cur;$('mkNoKey').hidden=keys.length>0}
function setLens(keep){const st=$('mkStyle').value,[a,b,d]=LENS[st]||LENS.all,r=$('len');r.min=a;r.max=b;if(!keep||+r.value<a||+r.value>b)r.value=d;
  $('lenV').textContent=r.value;$('lenU').textContent=st==='words'?'words':st==='pin'?'digits':'characters'}
let mkJob=0,mkT,made=null;
// keepPw: when opening an existing entry, show the made password without replacing what is saved
function remake(keepPw){
  clearTimeout(mkT);const my=++mkJob,p=$('plain').value,kid=$('mkKeySel').value,k=keyOf(kid),L=+$('len').value,alg=$('mkAlg').value,style=$('mkStyle').value;
  if(!p||!k){$('outPw').textContent='—';$('mkUsed').textContent='';if(!keepPw)made=null;return}
  $('outPw').textContent='Working…';
  mkT=setTimeout(async()=>{const r=await makePw(p,k,L,alg,style);if(my!==mkJob)return;$('outPw').textContent=r||'Try a longer length';if(!r)return;
    if(keepPw===true){if(made)made.pw=$('fPw').value===r?r:null;$('mkUsed').textContent=made&&made.pw?'in use':'';return}
    made={plain:p,len:L,key:kid,alg,style,pw:r};$('fPw').value=r;$('mkUsed').textContent='in use';},250);
}
$('plain').addEventListener('input',()=>remake());
$('suggest').onclick=()=>{const v=[$('fSite').value.trim(),$('fUser').value.trim()].filter(Boolean).join(' ');if(!v){toast('Type the site and username first');return}$('plain').value=v;remake()};
$('len').addEventListener('input',()=>{$('lenV').textContent=$('len').value;if($('plain').value)remake()});
['mkKeySel','mkAlg'].forEach(i=>$(i).addEventListener('change',()=>{if($('plain').value)remake()}));
$('mkStyle').addEventListener('change',()=>{setLens(false);if($('plain').value)remake()});
function keyNote(){
  const n=$('keyNote');n.className='keyst';n.replaceChildren();
  $('keyCard').hidden=!vk;
  if(!vk)n.textContent='Unlock your vault to see your key.';
  else if(savedKey){n.classList.add('ok');n.textContent='✓ Key saved in your vault and used for Make password'}
  else n.textContent='No key yet. Press Generate new key to make your first one.';
}
async function loadKey(){
  if(!vk)return;
  if(keyDoc){try{savedKey=td.decode(await decDoc('mkkey',keyDoc))}catch(e){savedKey=null}}else savedKey=null;
  if(savedKey&&$('mkKey').value!==savedKey){$('mkKey').value=savedKey}
  keyNote();await loadKeys();
}
$('newKey').onclick=async()=>{
  if(!vk){keyNote();toast('Unlock your vault first');return}
  if(savedKey&&!keyArm){keyArm=true;$('newKey').textContent='Replace key? Tap again';$('newKey').classList.add('cf');setTimeout(()=>{keyArm=false;$('newKey').textContent='Generate new key';$('newKey').classList.remove('cf')},5000);return}
  keyArm=false;$('newKey').textContent='Generate new key';$('newKey').classList.remove('cf');
  const k='key1.'+b64(rnd(32));savedKey=k;$('mkKey').value=k;const kt=Date.now();setDoc('mkkey',{m:await encDoc('mkkey',kt,te.encode(k)),t:kt});keyNote();toast('New key saved');
};
$('copyKey').onclick=()=>{const k=$('mkKey').value.trim();if(k)copy(k,'Key')};


// ---------- GitHub sync (private repository) ----------
let manualSync=false,syncWasBad=false,pendingRemote=null,pendingSlot=null,paused=false,token=null,syncing=false,again=false,syncQ,lastOk=0,syncState={s:'off',t:'Not connected'};
const RFILE='vault.json',DEFREPO='vault-data';
const cfg=()=>readJ(SYNC,{});const setCfg=c=>localStorage.setItem(SYNC,JSON.stringify(c));
const syncOn=()=>{const c=cfg();return !!(c.tok&&c.repo)};
function b64std(u){let s='';for(let i=0;i<u.length;i+=8192)s+=String.fromCharCode(...u.subarray(i,i+8192));return btoa(s)}
async function gh(path,opt={},tk=token,accept='application/vnd.github+json'){
  const r=await fetch('https://api.github.com'+path,{...opt,cache:'no-store',headers:{Authorization:'Bearer '+tk,Accept:accept,'X-GitHub-Api-Version':'2022-11-28',...(opt.body?{'Content-Type':'application/json'}:{})}});
  if(r.status===401)throw Object.assign(new Error('Your GitHub token is wrong or has expired.'),{auth:true});
  if(r.status===404)return null;
  if(r.status===409||r.status===422&&opt.method==='PUT')throw Object.assign(new Error('Changed on another device'),{conflict:true});
  if(r.status===403)throw Object.assign(new Error("Your token can't use that repository. Give it Contents: Read and write for it."),{perm:true});
  if(!r.ok)throw new Error('GitHub error '+r.status);
  return accept.endsWith('raw+json')?r.text():r.json();
}
const repoPath=repo=>'/repos/'+repo.split('/').map(encodeURIComponent).join('/');
async function resolveRepo(name,tk){
  name=(name||DEFREPO).trim().replace(/^https:\/\/github\.com\//,'').replace(/\/+$/,'');
  if(!/^[A-Za-z0-9_.-]+(\/[A-Za-z0-9_.-]+)?$/.test(name))throw new Error('That repository name looks wrong.');
  if(!name.includes('/')){const u=await gh('/user',{},tk);if(!u)throw new Error('Token not accepted');name=u.login+'/'+name}
  await checkPrivate(name,tk);return name;
}
async function checkPrivate(repo,tk){
  const r=await gh(repoPath(repo),{},tk);
  if(!r)throw new Error(`Repository ${repo} not found. Create it as a private repository, and make sure your token is allowed to use it.`);
  if(r.private!==true)throw Object.assign(new Error(`${repo} is PUBLIC. Make it private (Settings → Danger Zone → Change visibility) before syncing.`),{pub:true});
}
async function readRemote(repo,tk){
  const r=await gh(repoPath(repo)+'/contents/'+RFILE,{},tk);
  if(!r)return {rs:null,sha:null};
  let txt;
  if(r.encoding==='base64'&&r.content)txt=td.decode(unb64(r.content.replace(/\s/g,'').replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,'')));
  else txt=await gh(repoPath(repo)+'/contents/'+RFILE,{},tk,'application/vnd.github.raw+json');
  if(txt.length>MAXB)throw new Error('The copy on GitHub is too large. Something is wrong with it.');
  return {rs:sanitize(JSON.parse(txt).store),sha:r.sha};
}
async function writeRemote(repo,tk,st,sha){
  const body={message:'Update vault (encrypted)',content:b64std(te.encode(JSON.stringify({app:'password-vault',v:2,updated:Date.now(),store:st})))};
  if(sha)body.sha=sha;
  return gh(repoPath(repo)+'/contents/'+RFILE,{method:'PUT',body:JSON.stringify(body)},tk);
}
function merge(a,b){
  a=sanitize(a);b=sanitize(b);const out={...a};
  for(const [id,d] of Object.entries(b)){
    if(id==='vault'){if(!out.vault)out.vault=d;continue}
    const x=out[id];if(!x||(d.t||0)>(x.t||0))out[id]=d;
  }
  return out;
}
const live=s=>Object.entries(s).some(([id,d])=>id!=='vault'&&!d.del);
function setSync(s,t,why){syncState={s,t,why};syncUI()}
function syncUI(){
  const on=syncOn(),c=cfg();
  $('syncPill').hidden=!on;$('syncPill').className='pill '+({ok:'ok',busy:'busy',bad:'bad'}[syncState.s]||'');$('syncTxt').textContent=syncState.t;
  $('ghSetup').hidden=!vk||on;$('ghOn').hidden=!vk||!on;
  const st=$('ghStat');st.className='stat '+({ok:'ok',busy:'busy',bad:'bad'}[syncState.s]||'');
  $('ghStatTxt').textContent=!vk?(on?'Sync is set up. Unlock your vault to sync.':'Unlock your vault to set up sync.'):on?(syncState.s==='ok'?'Synced with private repository '+c.repo:syncState.t):syncState.s==='bad'?syncState.t:'Not connected yet.';
  $('lastSync').textContent=on&&lastOk?'Synced '+new Date(lastOk).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'}):'';
  const og=c.oldGist||c.gist;$('oldGist').hidden=!og;if(og){$('oldGistLink').href='https://gist.github.com/'+encodeURIComponent(og)}
  $('secCard').hidden=!vk;$('cpCodeWrap').hidden=!totpOn();
  const bad=on&&!!vk&&syncState.s==='bad';$('syncBanner').hidden=!bad;if(bad)$('syncBannerTxt').textContent=`Sync isn't working: ${syncState.why||syncState.t}`;
}
function queueSync(ms=1500){if(!token)return;clearTimeout(syncQ);syncQ=setTimeout(sync,ms)}
async function sync(){
  if(!token||!vk||paused)return;
  if(syncing){again=true;return}
  syncing=true;setSync('busy','Syncing…');let gotN=0,sentN=0;const manual=manualSync;manualSync=false;
  const repo=cfg().repo;
  try{
    await checkPrivate(repo,token);
    for(let attempt=0;;attempt++){
      const {rs,sha}=await readRemote(repo,token);
      let overwrite=false;
      if(rs&&rs.vault&&store.vault&&rs.vault.salt!==store.vault.salt&&rs.vault.prev===store.vault.salt&&(rs.vault.t||0)>(store.vault.t||0)){
        const tk=token;pendingRemote=rs;pendingSlot=acctSlot;lock();pendingTok=tk;setSync('busy','Waiting for new password');
        $('lkErr').textContent='Your password was changed on another device. Sign in with the new one.';return;
      }
      if(rs&&rs.vault&&store.vault&&rs.vault.salt!==store.vault.salt&&store.vault.prev===rs.vault.salt)overwrite=true;
      else if(rs&&rs.vault&&store.vault&&rs.vault.salt!==store.vault.salt){
        if(!live(store)&&!store.mkkey){localStorage.setItem(PREV,JSON.stringify(store));store=rs;save(true);setSync('ok','Synced');lock();toast('Downloaded your vault from GitHub');$('lkErr').textContent='Your vault was downloaded from GitHub. Unlock it with its master password.';return}
        throw new Error('GitHub has a different vault. Disconnect, or export and clear this one first.');
      }
      const merged=rs&&!overwrite?merge(store,rs):store;
      let rejected=0;
      for(const id of Object.keys(merged)){
        if(id==='vault'||merged[id]===store[id])continue;
        if(!(await verifyDoc(id,merged[id]))){rejected++;if(store[id])merged[id]=store[id];else delete merged[id]}
      }
      if(rejected)setTimeout(()=>toast(`Ignored ${rejected} record${rejected>1?'s':''} from GitHub that failed the integrity check`),600);
      const diff=(a,b)=>Object.keys({...a,...b}).filter(k=>k!=='vault'&&JSON.stringify(a[k])!==JSON.stringify(b[k])).length;
      gotN=diff(merged,store);sentN=rs?diff(merged,rs):Object.keys(merged).length-1;
      if(JSON.stringify(merged)!==JSON.stringify(store)){store=merged;save(true)}
      if(await kickedHere()){goKicked();return}
      if(rs&&JSON.stringify(merged)===JSON.stringify(rs))break;
      try{await writeRemote(repo,token,merged,sha);break}
      catch(e){if(!e.conflict||attempt>=2)throw e}
    }
    lastOk=Date.now();setSync('ok','Synced');if(!$('v-sync').hidden)devicesUI();
    if(syncWasBad)toast('✓ Sync is working again',3000,'good');
    else if(gotN)toast(`✓ Synced · ${gotN} update${gotN>1?'s':''} from your other device`,3000,'good');
    else if(manual)toast(sentN?`✓ Synced · ${sentN} change${sentN>1?'s':''} sent to GitHub`:'✓ Synced · everything is up to date',3000,'good');
    syncWasBad=false;
  }catch(e){
    if(e.pub){paused=true}
    const off=navigator.onLine===false||e instanceof TypeError;
    const why=e.auth?'GitHub did not accept the token (it may have expired). Paste a new token in Sync & security.':e.pub?'The vault-data repository is public. Make it private on GitHub.':e.perm?'The token cannot write to vault-data. Give it Contents: Read and write.':off?'No internet connection. It will try again when you are back online.':(e.message||'Something went wrong.');
    setSync('bad',e.auth?'Token expired':e.pub?'Repository is public':e.perm?'No access to repository':off?'Offline':'Sync problem',why);
    if(manual||!syncWasBad)toast('⚠ Sync failed: '+why,6000,'bad');   // tell once when it breaks, and every time you tap Sync now
    syncWasBad=true;
  }finally{syncing=false;if(again){again=false;queueSync(500)}}
}
setInterval(()=>{if(token&&vk&&!document.hidden)sync()},60000);
addEventListener('online',()=>queueSync(500));
async function saveToken(tk){const c=cfg();c.tok=await encB(vk,te.encode(tk));c.salt=store.vault.salt;setCfg(c)}
async function loadToken(){
  const c=cfg();if(pendingTok&&c.repo){await saveToken(pendingTok);token=pendingTok;pendingTok=null}
  else if(c.tok&&c.repo&&c.salt===(meta&&meta.salt)){try{token=td.decode(await decB(vk,c.tok))}catch(e){token=null}}
  syncUI();if(token)sync();
}
$('ghConnect').onclick=async()=>{
  const tk=$('tok').value.trim();if(!tk){toast('Paste your GitHub token first');return}
  $('ghConnect').disabled=true;setSync('busy','Checking token and repository…');
  try{
    paused=false;const repo=await resolveRepo($('repo').value,tk);
    const c=cfg();c.repo=repo;if(c.gist){c.oldGist=c.gist;delete c.gist}setCfg(c);await saveToken(tk);token=tk;$('tok').value='';toast('Connected to '+repo);await sync();
  }catch(e){setSync('bad',e.auth?'Token not accepted':e.message||'Could not reach GitHub');toast(e.auth?'GitHub did not accept that token':e.message||'Could not reach GitHub. Check your connection.')}
  finally{$('ghConnect').disabled=false;syncUI()}
};
$('syncNow').onclick=()=>{paused=false;manualSync=true;sync()};
$('oldGistDone').onclick=()=>{const c=cfg();delete c.oldGist;delete c.gist;setCfg(c);syncUI()};
let offArm=false;
$('ghOff').onclick=()=>{
  if(!offArm){offArm=true;$('ghOff').textContent='Tap again to disconnect';setTimeout(()=>{offArm=false;$('ghOff').textContent='Disconnect this device'},4000);return}
  offArm=false;$('ghOff').textContent='Disconnect this device';localStorage.removeItem(SYNC);token=null;lastOk=0;setSync('off','Not connected');toast('Sync turned off on this device');
};
// first-time download on a new device
let pendingTok=null,replArm=null;
$('ghFirst').onclick=()=>{replArm=null;$('tok1Go').textContent='Download my vault';$('ghFirstBox').hidden=!$('ghFirstBox').hidden;if(!$('ghFirstBox').hidden)$('tok1').focus()};
$('acct').addEventListener('input',()=>{if(replArm){replArm=null;$('tok1Go').textContent='Download my vault'}});
$('tok1Go').onclick=async()=>{
  if(!normUser($('acct').value)){$('lkErr').textContent='Type your username first (the same one as on your other device).';return}
  const tk=$('tok1').value.trim();if(!tk){$('lkErr').textContent='Paste your GitHub token';return}
  $('tok1Go').disabled=true;$('lkErr').textContent='';
  try{
    const repo=await resolveRepo($('repo1').value,tk);
    const {rs}=await readRemote(repo,tk);if(!rs||!rs.vault)throw new Error('No vault in '+repo+' yet. Set up sync on your other device first.');
    const user=normUser($('acct').value);if(!user)throw new Error('Type your username first (the same one as on your other device).');
    const slot=await slotOf(user),cur=readJ(akey(slot,'store'),null);
    if(cur&&cur.vault&&cur.vault.salt!==rs.vault.salt){   // a different vault with this username is on the device
      if(replArm!==slot){replArm=slot;$('tok1Go').textContent="Replace this device's copy";
        $('lkErr').textContent=`This device already has a different "${user}" that does not match GitHub. Tap "Replace this device's copy" to use the one on GitHub instead. The old copy is kept as a backup.`;return}
      localStorage.setItem(akey(slot,'prev'),JSON.stringify(cur));
    }
    replArm=null;$('tok1Go').textContent='Download my vault';
    localStorage.setItem(akey(slot,'store'),JSON.stringify(rs));localStorage.setItem(akey(slot,'sync'),JSON.stringify({repo}));pendingTok=tk;
    $('tok1').value='';$('ghFirstBox').hidden=true;mode='signin';showLock();$('acct').value=user;
    $('lkErr').textContent='';toast('Vault downloaded. Sign in with your password.');
  }catch(e){$('lkErr').textContent=e.auth?'GitHub did not accept that token.':(e.message||'Could not reach GitHub.')}
  finally{$('tok1Go').disabled=false}
};

// ---------- change master password ----------
// ---------- devices & sign-ins (travel through sync, encrypted like everything else) ----------
function devId(){const k=akey(acctSlot,'dev');let v=localStorage.getItem(k);if(!v){v=b64(rnd(12));localStorage.setItem(k,v)}return v}
function devName(){
  const u=navigator.userAgent;
  const os=/Android/.test(u)?'Android':/iPhone|iPad/.test(u)?'iPhone/iPad':/Windows/.test(u)?'Windows':/Mac OS/.test(u)?'Mac':/CrOS/.test(u)?'Chromebook':/Linux/.test(u)?'Linux':'Unknown device';
  const br=/Edg\//.test(u)?'Edge':/OPR\//.test(u)?'Opera':/SamsungBrowser/.test(u)?'Samsung Internet':/Firefox\//.test(u)?'Firefox':/Chrome\//.test(u)?'Chrome':/Safari\//.test(u)?'Safari':'Browser';
  let app='';try{if(matchMedia('(display-mode: standalone)').matches)app=' (installed app)'}catch(e){}
  return `${br} on ${os}${app}`;
}
const region=()=>{try{return Intl.DateTimeFormat().resolvedOptions().timeZone||'Unknown'}catch(e){return 'Unknown'}};
async function readDev(id){try{return JSON.parse(td.decode(await decDoc(id,store[id])))}catch(e){return null}}
async function noteSignIn(){
  const id='d-'+devId(),prev=(store[id]&&!store[id].del&&await readDev(id))||{};
  const fk=akey(acctSlot,'fails'),fails=readJ(fk,[]).slice(-20);localStorage.removeItem(fk);
  const now=Date.now(),rec={name:devName(),tz:region(),first:prev.first||now,last:now,count:(prev.count||0)+1,hist:[now,...(prev.hist||[])].slice(0,10),fails};
  setDoc(id,{m:await encDoc(id,now,te.encode(JSON.stringify(rec))),t:now});
}
function noteFail(slot){const k=akey(slot,'fails');const a=readJ(k,[]);a.push(Date.now());localStorage.setItem(k,JSON.stringify(a.slice(-50)))}
async function kickedHere(){const id='x-'+devId(),d=store[id];if(!d||d.del)return false;try{return td.decode(await decDoc(id,d))==='kicked'}catch(e){return false}}
function goKicked(){
  const name=acctName;[STORE,SYNC,PREV,LAST,akey(acctSlot,'dev'),akey(acctSlot,'fails')].forEach(k=>localStorage.removeItem(k));
  store={};lock();$('lkErr').textContent=`This device was signed out of "${name}" from another device.`;
}
const fmt=t=>new Date(t).toLocaleString([], {day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'});
let kickArm=null;
async function devicesUI(){
  if(!vk)return;
  const list=$('devList'),me='d-'+devId();
  $('devNote').hidden=syncOn();
  const rows=[];
  for(const id of Object.keys(store))if(id.startsWith('d-')&&!store[id].del){const r=await readDev(id);if(r)rows.push({id,...r})}
  rows.sort((a,b)=>(b.id===me)-(a.id===me)||b.last-a.last);
  list.replaceChildren();
  for(const r of rows){
    const it=el('div','dev');const head=el('div','devh');
    const nm=el('b','',r.name);if(r.id===me)nm.append(el('span','tag','This device'));head.append(nm);it.append(head);
    it.append(el('div','devm',`Last sign-in ${fmt(r.last)} · ${r.tz}`));
    it.append(el('div','devm',`${r.count} sign-in${r.count===1?'':'s'} since ${fmt(r.first)}`));
    if(r.fails&&r.fails.length)it.append(el('div','devw',`${r.fails.length} failed sign-in attempt${r.fails.length===1?'':'s'} on this device before its last sign-in (latest ${fmt(r.fails[r.fails.length-1])})`));
    if(r.id!==me){
      const dev=r.id.slice(2),b=el('button','btn sm bad'+(kickArm===dev?' cf':''),kickArm===dev?'Tap again to kick out':'Kick out');b.type='button';
      b.onclick=async()=>{
        if(kickArm!==dev){kickArm=dev;devicesUI();setTimeout(()=>{if(kickArm===dev){kickArm=null;devicesUI()}},4000);return}
        kickArm=null;const t=Date.now(),xid='x-'+dev;
        setDoc(xid,{m:await encDoc(xid,t,te.encode('kicked')),t});await delDoc('d-'+dev);
        toast('Kicked out. That device is signed out the next time it syncs.');$('devTip').hidden=false;devicesUI();
      };
      it.append(b);
    }
    list.append(it);
  }
  if(!rows.length)list.append(el('div','devm','No sign-ins recorded yet.'));
}

// ---------- account key kit (create account / change plain text and key) ----------
let pending=null;
function showKit(key){$('kitKey').textContent=key;$('kitSaved').checked=false;$('kitErr').textContent='';$('kitOv').hidden=false}
function cancelKit(){if(!pending)return;const k=pending.kind;pending=null;$('kitOv').hidden=true;$('kitKey').textContent='';
  if(k==='create')$('lkErr').textContent='Account not created. Your key was not saved.';else $('cpErr').textContent='Nothing was changed.'}
$('kitCancel').onclick=cancelKit;
$('kitCopy').onclick=()=>{if(pending)copy(pending.key,'Key')};
$('kitDl').onclick=()=>{if(!pending)return;
  const d=new Date(),day=d.toISOString().slice(0,10),hm=String(d.getHours()).padStart(2,'0')+String(d.getMinutes()).padStart(2,'0');
  const txt=`Password vault - account key\n\nMade on: ${d.toLocaleString()}\n\n${pending.key}\n\nTo sign in you need your username, your plain text and this key.\nIf you have several key files, the one that works is the one made with that account.\nKeep this file private. It is not saved in the app.\n`;
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/plain'}));a.download=`password-vault-key-${day}-${hm}.txt`;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),5000);toast('Key file saved to Downloads')};
$('kitOk').onclick=async()=>{
  if(!pending)return;if(!$('kitSaved').checked){$('kitErr').textContent='Save your key first, then tick the box.';return}
  const p=pending;$('kitOk').disabled=true;$('kitOk').textContent='Working…';
  try{
    const key=normKey(p.key);
    if(p.kind==='create'){
      const salt=b64(rnd(16)),k=await deriveVault(kdfIn(p.user,p.pw,3,key),salt,ITER);
      useAcct(p.slot,p.user);vk=k;strict=true;store={vault:{salt,iter:ITER,check:await encB(k,te.encode(CHECK2)),created:Date.now(),t:Date.now(),kdf:3}};save();
      pending=null;$('kitOv').hidden=true;$('kitKey').textContent='';await finishUnlock();
    }else{
      if(token)await sync();
      const salt=b64(rnd(16)),nk=await deriveVault(kdfIn(acctName,p.n,3,key),salt,ITER),now=Date.now(),next={};
      for(const [id,d] of Object.entries(store)){
        if(id==='vault')continue;
        if(d.del){next[id]={del:true,t:now,m:await encDoc(id,now,te.encode('del'),nk)};continue}
        next[id]={...d,m:await encDoc(id,now,await decDoc(id,d),nk),t:now};
      }
      next.vault={salt,iter:ITER,check:await encB(nk,te.encode(CHECK2)),created:meta.created,t:now,prev:meta.salt,kdf:3};
      store=next;vk=nk;strict=true;dec.clear();
      if(token)await saveToken(token);
      save();pending=null;$('kitOv').hidden=true;$('kitKey').textContent='';tfaUI();toast('Plain text and key changed');
    }
  }catch(e){$('kitErr').textContent='Something went wrong. Nothing was changed.'}
  finally{$('kitOk').disabled=false;$('kitOk').textContent='Continue'}
};
$('cpGo').onclick=async()=>{
  const err=$('cpErr');err.textContent='';
  if(!vk){err.textContent='Unlock your vault first.';return}
  const o=$('cpOld').value,n=$('cpNew').value,n2=$('cpNew2').value,ck=normKey($('cpKey').value);
  if(!o||!n){err.textContent='Fill in all the boxes.';return}
  if(meta.kdf===3&&!ck){err.textContent='Enter your current account key.';return}
  if(totpOn()&&!$('cpCode').value.trim()){err.textContent='Enter the code from your authenticator app.';return}
  if(n.length<8||strength(n)<25){err.textContent='The new plain text is too simple. Use a few words, like a short sentence.';return}
  if(n!==n2){err.textContent="The new plain texts don't match.";return}
  $('cpGo').disabled=true;$('cpGo').textContent='Checking…';
  try{
    const ok=await deriveVault(kdfIn(acctName,o,meta.kdf||1,ck),meta.salt,meta.iter);
    try{const c=td.decode(await decB(ok,meta.check));if(c!==CHECK&&c!==CHECK2)throw 0}catch(x){throw new Error('Current plain text or key is wrong.')}
    if(totpOn()&&!(await verifySecond(vk,$('cpCode').value.trim())))throw new Error('Wrong authenticator code. Nothing was changed.');
    ['cpOld','cpNew','cpNew2','cpCode','cpKey'].forEach(i=>$(i).value='');$('cTxt').textContent='';$('cBar').style.width='0';
    pending={kind:'change',n,key:genAcctKey()};showKit(pending.key);
  }catch(e){err.textContent=e.message||'Could not change it. Nothing was changed.'}
  finally{$('cpGo').disabled=false;$('cpGo').textContent='Change plain text and key'}
};
// ---------- wipe this device ----------
$('wipeGo').onclick=()=>{
  if($('wipeTxt').value.trim()!=='DELETE'){toast('Type DELETE to confirm');return}
  const name=acctName;[STORE,SYNC,PREV,LAST,akey(acctSlot,'dev'),akey(acctSlot,'fails')].forEach(k=>localStorage.removeItem(k));store={};lock();tab('vault');toast(`Account "${name}" was removed from this device`);
};

// ---------- two-step login (TOTP, RFC 6238) ----------
let stage2=null,useRec=false,tfaSecret=null;
const B32='ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
function b32enc(u){let bits=0,v=0,o='';for(const x of u){v=(v<<8)|x;bits+=8;while(bits>=5){o+=B32[(v>>>(bits-5))&31];bits-=5}}if(bits>0)o+=B32[(v<<(5-bits))&31];return o}
function b32dec(s){s=s.toUpperCase().replace(/[^A-Z2-7]/g,'');let bits=0,v=0;const o=[];for(const c of s){v=(v<<5)|B32.indexOf(c);bits+=5;if(bits>=8){o.push((v>>>(bits-8))&255);bits-=8}}return new Uint8Array(o)}
async function totp(secret,step){
  const k=await crypto.subtle.importKey('raw',b32dec(secret),{name:'HMAC',hash:'SHA-1'},false,['sign']);
  const c=new Uint8Array(8);let x=step;for(let i=7;i>=0;i--){c[i]=x&255;x=Math.floor(x/256)}
  const h=new Uint8Array(await crypto.subtle.sign('HMAC',k,c)),o=h[19]&15;
  return String((((h[o]&127)<<24)|(h[o+1]<<16)|(h[o+2]<<8)|h[o+3])%1e6).padStart(6,'0');
}
async function codeOk(secret,code,consume){
  const s=Math.floor(Date.now()/30000),tag=secret.slice(0,6),[lt,ls]=((LAST&&localStorage.getItem(LAST))||':0').split(':'),last=lt===tag?+ls||0:0;
  for(const d of [0,-1,1])if(s+d>last&&await totp(secret,s+d)===code){if(consume&&LAST)localStorage.setItem(LAST,tag+':'+(s+d));return true}return false}
const totpOn=()=>!!(store.totp&&!store.totp.del);
const sha=async t=>b64(new Uint8Array(await crypto.subtle.digest('SHA-256',te.encode(t))));
const normRec=t=>t.toUpperCase().replace(/[^A-Z0-9]/g,'');
async function readTotp(key){return JSON.parse(td.decode(await decDoc('totp',store.totp,key)))}
async function writeTotp(key,obj){const t=Date.now();setDoc('totp',{m:await encDoc('totp',t,te.encode(JSON.stringify(obj)),key),t})}
// returns 'code' | 'rec' | false ; consumes a recovery code
async function verifySecond(key,input){
  const j=await readTotp(key),c=input.replace(/\s/g,'');
  if(/^\d{6}$/.test(c)&&await codeOk(j.s,c,true))return 'code';
  const h=await sha(normRec(input)),i=j.rec.indexOf(h);
  if(normRec(input).length>=10&&i>=0){j.rec.splice(i,1);await writeTotp(key,j);return 'rec'}
  return false;
}
function setRecMode(){
  $('code').value='';$('code').maxLength=useRec?20:6;$('code').inputMode=useRec?'text':'numeric';
  $('codeLbl').textContent=useRec?'Recovery code':'Verification code';$('useRec').textContent=useRec?'Use a verification code':'Use a recovery code';
}
$('useRec').onclick=()=>{useRec=!useRec;setRecMode();$('code').focus()};
$('moreOpts').onclick=()=>{$('setupAlt').hidden=!$('setupAlt').hidden};
// settings card
function newRecCodes(){const A='ABCDEFGHJKLMNPQRSTUVWXYZ23456789';return Array.from({length:8},()=>{const b=rnd(10);let s='';for(const x of b)s+=A[x%32];return s.slice(0,5)+'-'+s.slice(5)})}
let recShown=null;
async function tfaUI(){
  devicesUI();
  if(vk&&meta){$('cpOldNote').hidden=meta.kdf===3;$('cpKeyWrap').hidden=meta.kdf!==3}
  $('cpCodeWrap').hidden=!totpOn();$('secCard').hidden=!vk;
  ['tfaOff','tfaSetup','tfaRec','tfaOn'].forEach(i=>$(i).hidden=true);
  const st=$('tfaStat');
  if(!vk){st.className='stat';$('tfaTxt').textContent=totpOn()?'Two-step login is on. Unlock to manage it.':'Unlock your vault to manage two-step login.';return}
  if(recShown){$('tfaRec').hidden=false;st.className='stat ok';$('tfaTxt').textContent='Two-step login is on';return}
  if(tfaSecret){$('tfaSetup').hidden=false;st.className='stat busy';$('tfaTxt').textContent='Setting up…';return}
  if(totpOn()){let n='?';try{n=(await readTotp(vk)).rec.length}catch(e){}st.className='stat ok';$('tfaTxt').textContent=`On · ${n} recovery codes left`;$('tfaOn').hidden=false}
  else{st.className='stat';$('tfaTxt').textContent='Off';$('tfaOff').hidden=false}
}
$('t-sync').addEventListener('click',()=>{syncUI();tfaUI()});
$('tfaStart').onclick=()=>{
  tfaSecret=b32enc(rnd(20));
  const uri=`otpauth://totp/${encodeURIComponent('Password vault')}?secret=${tfaSecret}&issuer=${encodeURIComponent('Password vault')}&algorithm=SHA1&digits=6&period=30`;
  try{const q=qrcode(0,'M');q.addData(uri);q.make();$('qrImg').src=q.createDataURL(5,2)}catch(e){$('qrImg').alt='QR code unavailable, use the setup key'}
  $('tfaKey').textContent=tfaSecret.match(/.{1,4}/g).join(' ');$('tfaErr').textContent='';$('tfaCode').value='';tfaUI();
};
$('tfaCopyKey').onclick=()=>copy(tfaSecret,'Setup key');
$('tfaCancel').onclick=()=>{tfaSecret=null;tfaUI()};
$('tfaConfirm').onclick=async()=>{
  const c=$('tfaCode').value.replace(/\s/g,'');
  if(!/^\d{6}$/.test(c)||!(await codeOk(tfaSecret,c,true))){$('tfaErr').textContent='That code is not right. Type the code your app shows now.';return}
  const codes=newRecCodes(),rec=[];for(const r of codes)rec.push(await sha(normRec(r)));
  await writeTotp(vk,{s:tfaSecret,rec});tfaSecret=null;recShown=codes;
  $('recList').replaceChildren(...codes.map(r=>el('span','',r)));toast('Two-step login is on');tfaUI();
};
$('recCopy').onclick=()=>{if(recShown)copy(recShown.join('\n'),'Recovery codes')};
$('recDone').onclick=()=>{recShown=null;$('recList').replaceChildren();tfaUI()};
async function tfaGate(){
  const v=$('tfaOffCode').value.trim();$('tfaOffErr').textContent='';
  if(!v){$('tfaOffErr').textContent='Type the code from your app first.';return false}
  const r=await verifySecond(vk,v);if(!r){$('tfaOffErr').textContent='Wrong code.';return false}
  $('tfaOffCode').value='';return true;
}
$('tfaOffGo').onclick=async()=>{if(!(await tfaGate()))return;setDoc('totp',await delRecord('totp'));toast('Two-step login is off');tfaUI()};
$('tfaNewRec').onclick=async()=>{
  if(!(await tfaGate()))return;
  const j=await readTotp(vk),codes=newRecCodes();j.rec=[];for(const r of codes)j.rec.push(await sha(normRec(r)));
  await writeTotp(vk,j);recShown=codes;$('recList').replaceChildren(...codes.map(r=>el('span','',r)));tfaUI();
};

// ---------- backup ----------
$('expBtn').onclick=()=>{
  const blob=new Blob([JSON.stringify({app:'password-vault',v:1,exported:Date.now(),store},null,1)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);
  const d=new Date();a.download=`vault-backup-${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}.json`;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),5000);toast('Backup saved to Downloads');
};
let impArm=null;
async function doImport(e){
  const f=e.target.files[0];e.target.value='';if(!f)return;
  if(f.size>MAXB){$('bkMsg').textContent='That file is too large to be a vault backup.';$('lkErr').textContent=vk?'':'That file is too large to be a vault backup.';return}
  try{
    const raw=JSON.parse(await f.text());if(raw.app!=='password-vault')throw 0;
    const j={store:sanitize(raw.store)};if(!j.store.vault)throw 0;
    if(!vk){
      const user=normUser($('acct').value);if(!user){$('lkErr').textContent='Type the username for this account first (the same one you used before).';return}
      const slot=await slotOf(user);if(localStorage.getItem(akey(slot,'store'))){$('lkErr').textContent='That username is already used on this device.';return}
      localStorage.setItem(akey(slot,'store'),JSON.stringify(j.store));mode='signin';showLock();$('acct').value=user;$('lkErr').textContent='Backup restored. Sign in with your password.';return;
    }
    if(meta&&j.store.vault.salt!==meta.salt){
      if(impArm!==f.name){impArm=f.name;$('bkMsg').textContent="This backup is from a different vault. Importing replaces everything here, and you'll unlock with that backup's master password. Choose the file again to confirm.";return}
      store=j.store;
    }else store=merge(store,j.store);
    impArm=null;$('bkMsg').textContent='';localStorage.setItem(PREV,JSON.stringify(readJ(STORE,{})));save();lock();tab('vault');toast('Backup imported');$('lkErr').textContent='Backup imported. Sign in again.';
  }catch(x){const m="That file isn't a vault backup.";$('bkMsg').textContent=m;$('lkErr').textContent=vk?'':m}
}
$('impFile').onchange=doImport;$('impFile2').onchange=doImport;

// ---------- install ----------
let deferred=null;
addEventListener('beforeinstallprompt',e=>{e.preventDefault();deferred=e;$('install').hidden=false});
$('install').onclick=async()=>{if(!deferred)return;deferred.prompt();await deferred.userChoice;deferred=null;$('install').hidden=true};
if('serviceWorker' in navigator&&location.protocol!=='file:')navigator.serviceWorker.register('sw.js').catch(()=>{});

keyNote();refresh();

// ---------- named keys (Sync & security) ----------
function keysUI(){
  const list=$('keyList');list.replaceChildren();
  for(const k of keys.filter(k=>k.id!=='mkkey')){
    const row=el('div','krow'),nm=el('b','',k.name),val=el('span','mono','••••-••••-••••-••••');
    const show=el('button','btn sm','Show'),cp=el('button','btn sm','Copy'),dl=el('button','btn sm','Download'),rm=el('button','btn sm dg','Delete');
    [show,cp,dl,rm].forEach(b=>b.type='button');
    show.onclick=()=>{const on=show.textContent==='Show';val.textContent=on?k.key:'••••-••••-••••-••••';show.textContent=on?'Hide':'Show'};
    cp.onclick=()=>copy(k.key,'Key');dl.onclick=()=>keyFile(k.name,k.key);
    let arm=false;rm.onclick=async()=>{if(!arm){arm=true;rm.textContent='Delete? Tap again';setTimeout(()=>{arm=false;rm.textContent='Delete'},5000);return}
      await delDoc(k.id);toast(`Key "${k.name}" deleted`)};
    row.append(nm,val,el('div','kbtns'));row.lastChild.append(show,cp,dl,rm);list.append(row)}
  $('keyListNone').hidden=keys.some(k=>k.id!=='mkkey');
}
function keyFile(name,key){const d=new Date(),day=d.toISOString().slice(0,10);
  const txt=`Password vault - make-password key\n\nKey name: ${name}\nMade on: ${d.toLocaleString()}\n\n${key}\n\nAdd it on another device in Sync & security > Make-password keys > Add a key I already have.\nKeep this file private.\n`;
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([txt],{type:'text/plain'}));a.download=`make-password-key-${name.replace(/[^a-z0-9_-]/gi,'')||'key'}-${day}.txt`;
  document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),5000);toast('Key file saved to Downloads')}
async function addKey(name,key){
  name=name.trim().slice(0,40);if(!name){$('kErr').textContent='Give the key a name, like Work or Personal.';return false}
  if(keys.some(k=>k.name.toLowerCase()===name.toLowerCase())){$('kErr').textContent='You already have a key with that name.';return false}
  const id='k-'+b64(rnd(9)),t=Date.now();setDoc(id,{m:await encDoc(id,t,te.encode(JSON.stringify({name,key}))),t});$('kErr').textContent='';$('kName').value='';$('kVal').value='';return true}
const KFILE=/(?:key1\.[A-Za-z0-9_-]{20,})|(?:[A-Z2-7]{4}(?:-[A-Z2-7]{4}){7})/;
$('kNew').onclick=async()=>{if(!vk)return;const key=genAcctKey();if(await addKey($('kName').value,key)){toast('New key made. Download it to keep a copy.',3000)}};
$('kAdd').onclick=async()=>{if(!vk)return;const v=$('kVal').value.trim(),m=v.match(KFILE);
  if(!m){$('kErr').textContent='Paste the key (8 groups of 4 letters, or a key1.… key), or load the key file.';return}
  if(keys.some(k=>k.key===m[0])){$('kErr').textContent='That key is already in your vault.';return}
  if(await addKey($('kName').value,m[0]))toast('Key added')};
$('kFile').onchange=async e=>{const f=e.target.files[0];e.target.value='';if(!f||f.size>10000){$('kErr').textContent="That isn't a key file.";return}
  const t=await f.text(),m=t.match(KFILE),n=t.match(/Key name: (.+)/);if(!m){$('kErr').textContent='No key found in that file.';return}
  $('kVal').value=m[0];if(n&&!$('kName').value)$('kName').value=n[1].trim();$('kErr').textContent='Key loaded. Tap Add key.'};
$('kFileBtn').onclick=()=>$('kFile').click();
}
