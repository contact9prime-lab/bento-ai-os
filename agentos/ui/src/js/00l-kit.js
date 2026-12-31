/* ================= The kit: builders for the only components an app on it may use =================
   docs/design/guidelines.md says what each one is for; css/52-kit.css draws them. Every builder makes
   elements with text nodes, so a name, a goal or a commit message is shown as words and never parsed as
   markup. An app on the kit builds its page from these and nothing else (tests/test_design_kit.py).

   Numbered 00l so any file can call it; only function declarations here (they hoist across the bundle),
   no top-level let/const. Options are one plain object, so a call reads as what it draws:
     kBtn('Make it',go,{kind:'primary',icon:'plus'})
     kHead({eyebrow:'Landing page',title:'Launch',sub:'Get 500 people…',mark:{icon:'k_target',tint},actions:[…]})

   GUI: this. TUI: not drawn there; each app's terminal verbs are its face. SUI: the same page. */

function kEl(tag,cls,text){
  const e=document.createElement(tag);
  if(cls)e.className=cls;
  if(text!==undefined&&text!==null&&text!=='')e.textContent=String(text);
  return e;
}
function kKids(e,kids){(kids||[]).flat(9).forEach(c=>{if(c===null||c===undefined||c===false||c==='')return;e.append(c instanceof Node?c:document.createTextNode(String(c)))});return e}
function kIc(name,px){
  const d=(typeof UI_ICONS!=='undefined'&&UI_ICONS[name])||'';
  const s=kEl('span','k-ic');s.setAttribute('aria-hidden','true');
  if(!d)return s;
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),p=document.createElementNS(ns,'path');
  svg.setAttribute('viewBox','0 0 24 24');svg.setAttribute('fill','none');svg.setAttribute('stroke','currentColor');
  svg.setAttribute('stroke-width','1.75');svg.setAttribute('stroke-linecap','round');svg.setAttribute('stroke-linejoin','round');
  if(px){svg.setAttribute('width',px);svg.setAttribute('height',px)}
  p.setAttribute('d',d);svg.append(p);s.append(svg);return s;
}
function kTint(e,tint){if(tint)e.style.setProperty('--tint',tint);return e}

/* the root of an app on the kit: scrolls, sets the tokens, and is what the container queries measure */
function kRoot(...kids){return kKids(kEl('div','k'),kids)}
function kPage(o,...kids){o=o||{};return kKids(kEl('div','k-page'+(o.wide?' wide':'')),kids)}

function kBtn(label,on,o){
  o=o||{};
  const b=kEl(o.href?'a':'button','k-btn'+(o.kind?' '+o.kind:'')+(o.size?' '+o.size:''));
  if(o.href){b.href=o.href;b.target='_blank';b.rel='noopener noreferrer'}else b.type='button';
  if(o.icon)b.append(kIc(o.icon));
  b.append(document.createTextNode(label));
  if(o.out)b.append(kIc('k_out'));
  if(o.title)b.title=o.title;
  if(o.disabled)b.disabled=true;
  if(on)b.onclick=on;
  return b;
}
function kLink(label,href){const a=kEl('a','k-link',label);a.href=href;a.target='_blank';a.rel='noopener noreferrer';return a}

function kMark(icon,tint,size,busy){const m=kEl('span','k-mark'+(size?' '+size:'')+(busy?' busy':''));kTint(m,tint);m.append(kIc(icon||'sparkles'));m.setAttribute('aria-hidden','true');return m}

/* one of the person's own apps: the icon the dock draws for it (01-app-icons.js) */
function kAppMark(icon,name,seed,px){const m=kEl('span','k-appmark');m.append(iconTileEl(icon,name,seed,px||40));m.setAttribute('aria-hidden','true');return m}

/* An app, shown: its own mark on its ground, and over it what it looks like once there is a picture. `src` is a shipped
   one; without it the server takes one (apppic.py) and `app_pic` brings it here (09-websocket.js). `version` shows it as it was then. */
function kAppPic(a){
  const p=kEl('span','k-apppic'),m=kAppMark(a.icon,a.name,a.id||a.name);kTint(p,a.tint);p.append(m);
  const put=()=>{const i=kEl('img','k-photo');i.alt='';i.decoding='async';i.onload=()=>{p.classList.add('on')};i.onerror=()=>i.remove();
    p.querySelectorAll('img.k-photo').forEach(x=>x.remove());p.append(i);i.src=a.src||'/api/apps/'+encodeURIComponent(a.id)+'/picture?'+(a.version?'version='+a.version+'&':'')+'v='+encodeURIComponent(a.v||'')+(p._n=(p._n||0)+1)};
  if(a.id&&!a.src){p.dataset.appPic=a.id+(a.version?':'+a.version:'');p._put=put}
  put();return p;
}
function kAppPicNew(id,version){if(version)id+=':'+version;document.querySelectorAll('[data-app-pic]').forEach(p=>{if(p.dataset.appPic===id&&p._put)p._put()})}

function kHead(o){
  // a picture of the thing itself takes the place of its mark and its wash: the words beside it, larger
  if(o.pic)return kHeadPic(o);
  const h=kEl('header','k-head'+(o.tint?' tinted':''));kTint(h,o.tint);
  if(o.back){const bk=kBtn(o.back.label,o.back.on,{kind:'quiet',icon:'arrowLeft',size:'sm'});bk.classList.add('k-back');h.append(bk)}
  const top=kEl('div','k-head-top');
  if(o.mark)top.append(o.mark instanceof Node?o.mark:kMark(o.mark.icon,o.mark.tint||o.tint,o.mark.size||'lg'));
  const txt=kEl('div','k-head-txt');
  if(o.eyebrow)txt.append(kEl('div','k-eyebrow',o.eyebrow));
  txt.append(kEl('h1','k-title'+(o.say?' say':''),o.title));
  if(o.sub)txt.append(kEl('p','k-sub',o.sub));
  top.append(txt);
  if(o.actions&&o.actions.length)top.append(kKids(kEl('div','k-acts'),o.actions));
  h.append(top);
  if(o.facts&&o.facts.length)h.append(kKids(kEl('div','k-facts'),o.facts.map(f=>f instanceof Node?f:kChip(f))));
  return h;
}

function kHeadPic(o){
  const h=kEl('header','k-head '+(o.strip?'k-strip':'k-hero')+(o.short?' short':'')),w=kEl('div','k-head-w'),p=kEl('div','k-pic');
  if(o.back){const bk=kBtn(o.back.label,o.back.on,{kind:'quiet',icon:'arrowLeft',size:'sm'});bk.classList.add('k-back');w.append(bk)}
  if(o.eyebrow)w.append(kEl('div','k-eyebrow',o.eyebrow));
  w.append(kEl('h1','k-title'+(o.say?' say':''),o.title));
  if(o.sub)w.append(kEl('p','k-sub',o.sub));
  const facts=(o.facts||[]).map(f=>f instanceof Node?f:kChip(f)),acts=o.actions||[];
  if(o.strip?facts.length+acts.length:facts.length)w.append(kKids(kEl('div','k-facts'),o.strip&&acts.length?[...facts,kKids(kEl('div','k-acts'),acts)]:facts));
  if(acts.length&&!o.strip)w.append(kKids(kEl('div','k-acts'),acts));
  p.append(o.pic);h.append(w,p);return h;
}
function kTabs(items,active,on){
  const t=kEl('nav','k-tabs');t.setAttribute('role','tablist');
  items.forEach(it=>{
    const b=kEl('button','k-tab'+(it.id===active?' on':''));b.type='button';b.setAttribute('role','tab');
    b.setAttribute('aria-selected',it.id===active?'true':'false');b.dataset.tab=it.id;
    b.append(document.createTextNode(it.label));
    if(it.n!==undefined&&it.n!==null)b.append(kEl('span','k-n',it.n));
    if(it.live){const d=kEl('span','k-live');d.setAttribute('role','img');d.setAttribute('aria-label',it.live);d.title=it.live;b.append(d)}      // where it is this minute
    b.onclick=()=>on(it.id);t.append(b);
  });
  requestAnimationFrame(()=>{const b=t.querySelector('.on');if(b&&t.scrollWidth>t.clientWidth+2)t.scrollLeft=b.offsetLeft-t.offsetLeft-24});   // the open one is never cut off
  return t;
}

/* A service's own icon on a tile, taken from its own site by the machine (connlogo.py). Until it is here, and for a service
   with none, its first letter on a colour that is always the same for that name. `icon`: one of ours, for a thing that runs here. */
var KLOGO={};
function kLogo(key,name,size,icon){
  const t=kEl('span','k-logo'+(size?' '+size:'')),n=String(name||key||'?').trim();t.setAttribute('aria-hidden','true');let h=0;for(const c of n.toLowerCase())h=(h*31+c.charCodeAt(0))>>>0;
  t.style.setProperty('--hue',[232,262,292,328,352,18,32,152,172,190,205,218][h%12]);
  if(icon){t.classList.add('own');t.append(kIc(icon));return t}
  t.append(kEl('b','',(n.match(/[\p{L}\p{N}]/u)||['?'])[0].toUpperCase()));
  if(!key||KLOGO[key]==='none')return t;
  const i=kEl('img');i.alt='';i.decoding='async';if(KLOGO[key]==='here')t.classList.add('pic');
  i.onload=()=>{KLOGO[key]='here';t.classList.add('pic')};i.onerror=()=>{KLOGO[key]='none';t.classList.remove('pic');i.remove()};
  i.src='/api/connectors/logo/'+encodeURIComponent(key);t.append(i);return t;
}
/* several of them, laid out as things on a table: the picture beside a page about what is connected */
function kLogos(list){const w=kEl('div','k-logos');list.slice(0,9).forEach(x=>w.append(kLogo(x.key,x.name,'xl',x.icon)));return w}
/* one service in a list of them: all of it opens its page, and the one thing to do next has a button of its own */
function kConn(o){
  const c=kEl('article','k-conn'+(o.tone?' '+o.tone:'')),b=kEl('button','k-conn-o'),t=kEl('span','k-conn-t');b.type='button';b.onclick=o.on;
  t.append(kEl('b','',o.title),kEl('small','',o.by||''));b.append(o.logo,t);c.append(b);
  if(o.body)c.append(kEl('p','k-conn-b',o.body));
  c.append(kKids(kEl('div','k-conn-f'),o.foot||[]));return c;
}

/* A shelf: a few compartments that are always there, in the same order, each saying how many it holds and the newest.
   One opens below when pressed, and closes when pressed again. For things somebody comes back to find. */
function kShelf(items,value,on){
  const g=kEl('div','k-shelf');g.setAttribute('role','group');
  items.forEach(it=>{const b=kEl('button','k-shelf-b'+(it.id===value?' on':'')+(it.n?'':' none'));b.type='button';b.setAttribute('aria-expanded',it.id===value?'true':'false');b.dataset.on=it.id;
    kTint(b,it.tint);const t=kEl('span','k-shelf-t');t.append(kEl('span','k-shelf-l',it.label),kEl('span','k-shelf-n',it.n||0));
    b.append(kMark(it.icon,it.tint,'sm'),t,kEl('span','k-shelf-s',it.n?it.last||'':'None yet'));b.onclick=()=>on(it.id);g.append(b)});
  return g;
}
function kSec(o,...kids){
  o=o||{};
  const s=kEl('section','k-sec');
  if(o.title||o.actions){
    const h=kEl('div','k-sec-h'),t=kEl('div');
    if(o.title)t.append(kEl('h2','k-sec-t',o.title));
    if(o.sub)t.append(kEl('p','k-sec-s',o.sub));
    h.append(t);
    if(o.actions&&o.actions.length)h.append(kKids(kEl('div','k-bar'),o.actions));
    s.append(h);
  }
  return kKids(s,kids);
}

function kCard(o,...kids){
  o=o||{};
  const c=kEl(o.on?'button':(o.tag||'div'),'k-card'+(o.tint?' tinted':'')+(o.flush?' flush':'')+(o.sunk?' sunk':'')+(o.selected?' on':''));
  kTint(c,o.tint);
  if(o.on){c.type='button';c.onclick=o.on}
  if(o.label)c.setAttribute('aria-label',o.label);
  if(o.pic){const p=kEl('div','k-pic');p.append(o.pic);c.append(p)}
  if(o.eyebrow)c.append(kEl('div','k-card-e',o.eyebrow));
  if(o.big)c.classList.add('big');
  if(o.title||o.mark){
    const top=kEl('div','k-card-top');
    if(o.mark)top.append(o.mark instanceof Node?o.mark:kMark(o.mark.icon,o.mark.tint||o.tint,o.mark.size||'sm'));
    const t=kEl('div','k-row-txt');
    if(o.title)t.append(kEl('div','k-card-t',o.title));
    if(o.sub)t.append(kEl('div','k-card-s',o.sub));
    top.append(t);
    if(o.side)top.append(o.side);
    c.append(top);
  }
  if(o.body)c.append(kEl('p','k-card-b',o.body));
  kKids(c,kids);
  if(o.foot&&o.foot.length)c.append(kKids(kEl('div','k-card-f'),o.foot.map(f=>f instanceof Node?f:kChip(f))));
  return c;
}

function kGrid(min,...kids){const g=kEl('div','k-grid');if(min)g.style.setProperty('--min',min+'px');return kKids(g,kids)}
function kSplit(side,...kids){const g=kEl('div','k-split');if(side)g.style.setProperty('--side',side);return kKids(g,kids)}
function kStack(...kids){return kKids(kEl('div','k-stack'),kids)}
/* fill: a field and its button on one line at every width, the field taking what is left */
/* stay: what the page is for, in reach however long it is. It has a ground of its own only while it is over
   something: on a page that fits, a white slab behind one button read as a mistake. */
function kBar(o,...kids){o=o||{};const b=kKids(kEl('div','k-bar'+(o.end?' end':'')+(o.fill?' fill':'')+(o.stay?' stay':'')),kids);if(o.stay)requestAnimationFrame(()=>barStays(b));return b}
function barStays(b){
  let s=b.parentElement;while(s&&!/auto|scroll/.test(getComputedStyle(s).overflowY))s=s.parentElement;
  if(!s)return;
  const ro=new ResizeObserver(()=>on()),on=()=>{
    if(!b.isConnected){s.removeEventListener('scroll',on);return ro.disconnect()}
    const pad=parseFloat(getComputedStyle(s).paddingBottom)||0;
    b.classList.toggle('over',s.scrollHeight-s.scrollTop-s.clientHeight>6&&b.getBoundingClientRect().bottom>s.getBoundingClientRect().bottom-pad-3);
  };
  s.addEventListener('scroll',on,{passive:true});ro.observe(s);if(b.parentElement!==s)ro.observe(b.parentElement);on();
}

/* `acts`: buttons that answer it without opening it. They stand beside the row, never inside it: a button in a button is neither */
function kRow(o){
  if(o.acts&&o.acts.filter(Boolean).length){const w=kEl('div','k-rowacts');w.append(kRow({...o,acts:null}),kKids(kEl('div','k-acts'),o.acts));return w}
  const r=kEl(o.on?'button':'div','k-row');
  if(o.on){r.type='button';r.onclick=o.on}
  if(o.lead)r.append(o.lead);
  const t=kEl('div','k-row-txt');t.append(kEl('div','k-row-t',o.title));
  if(o.sub)t.append(kEl('div','k-row-s',o.sub));
  r.append(t);
  const m=kEl('div','k-row-m');
  (o.meta||[]).forEach(x=>m.append(x instanceof Node?x:kChip(x)));
  if(o.on&&!o.noChev){const c=kIc('k_chevron');c.classList.add('k-chev');m.append(c)}
  if(m.childNodes.length)r.append(m);
  return r;
}
function kList(rows){const l=kEl('div','k-list');rows.forEach(r=>l.append(r instanceof Node?r:kRow(r)));return kCard({flush:true},l)}
/* one thing and what belongs under it, in one card: `head` is the row that opens the whole, the rest hang from it on a rail.
   For a goal and its missions, a company and its departments. `none` says so when nothing hangs from it */
function kNest(head,rows,none){
  const l=kEl('div','k-list k-nest'),u=kEl('div','k-nest-u');l.append(head instanceof Node?head:kRow(head));
  rows.forEach(r=>u.append(r instanceof Node?r:kRow(r)));if(!rows.length&&none)u.append(kEl('div','k-nest-n',none));
  if(rows.length||none)l.append(u);return kCard({flush:true},l);
}

function kField(label,control,hint){
  const f=kEl('label','k-field');
  if(label)f.append(kEl('span','k-label',label));
  f.append(control);
  if(hint)f.append(kEl('span','k-hint',hint));
  return f;
}
function kInput(o){
  o=o||{};
  const i=kEl(o.rows?'textarea':'input','k-in');
  if(o.rows)i.rows=o.rows;else i.type=o.type||'text';
  if(o.value!==undefined&&o.value!==null)i.value=o.value;
  if(o.placeholder)i.placeholder=o.placeholder;
  if(o.max)i.maxLength=o.max;
  if(o.label)i.setAttribute('aria-label',o.label);
  // a field given a value is the app's to remember; one that isn't is kept by kKeep across a redraw
  i.addEventListener('input',()=>{if(o.value===undefined)i.dataset.typed='1';if(o.on)o.on(i.value)});
  if(o.enter)i.addEventListener('keydown',e=>{if(e.key==='Enter'&&!o.rows){e.preventDefault();o.enter(i.value)}});
  return i;
}
/* a key or a token: drawn as dots, never a password field (a browser treats a password field as a
   login form and fills somebody's saved username into the box before it) */
function kSecret(placeholder){
  const i=kInput({placeholder:placeholder||''});i.classList.add('k-secret');
  i.autocomplete='off';i.spellcheck=false;i.setAttribute('data-1p-ignore','');i.setAttribute('data-lpignore','true');
  return i;
}
/* A page is drawn again when something it shows changed, and that must not lose what somebody is in the
   middle of typing. Call it before drawing: what comes back puts the words, the caret and the focus
   into the same field of the new page. A button that has used a field's words calls kUsed on it. What was
   opened to be read stays open. */
function kKeep(root){
  const sig=()=>{const seen={},m=[];root.querySelectorAll('input.k-in,textarea.k-in').forEach(i=>{
    const k=(i.getAttribute('aria-label')||'')+'|'+(i.placeholder||'')+'|'+i.type;seen[k]=(seen[k]||0)+1;m.push([k+'#'+seen[k],i])});return m};
  const kept=new Map();
  sig().forEach(([k,i])=>{const at=document.activeElement===i;if(!i.dataset.typed&&!at)return;
    let from=null,to=null;if(at)try{from=i.selectionStart;to=i.selectionEnd}catch(e){}
    kept.set(k,{typed:!!i.dataset.typed,value:i.value,at,from,to})});
  const opened=()=>{const n={};return [...root.querySelectorAll('details')].map(d=>{const k=((d.querySelector('summary')||{}).textContent||'').slice(0,160);n[k]=(n[k]||0)+1;return [k+'#'+n[k],d]})},was=new Set(opened().filter(([,d])=>d.open).map(([k])=>k));
  return ()=>{opened().forEach(([k,d])=>{if(was.has(k))d.open=true});if(kept.size)sig().forEach(([k,i])=>{const o=kept.get(k);if(!o)return;
    if(o.typed&&i.value!==o.value){i.value=o.value;i.dispatchEvent(new Event('input'))}else if(o.typed)i.dataset.typed='1';
    if(o.at){i.focus({preventScroll:true});if(o.from!=null)try{i.setSelectionRange(o.from,o.to)}catch(e){}}})};
}
function kUsed(...fields){fields.forEach(i=>{delete i.dataset.typed})}
function kSelect(options,value,on){
  const s=kEl('select','k-in');
  options.forEach(o=>{const op=kEl('option','',o.label);op.value=o.value;if(o.value===value)op.selected=true;s.append(op)});
  if(on)s.onchange=()=>on(s.value);
  return s;
}
function kCheck(label,checked,on){
  const l=kEl('label','k-check'),i=kEl('input');i.type='checkbox';i.checked=!!checked;
  if(on)i.onchange=()=>on(i.checked);
  l.append(i,kEl('span','',label));return l;
}
function kSeg(items,value,on){
  const s=kEl('div','k-seg');s.setAttribute('role','radiogroup');
  items.forEach(it=>{const b=kEl('button',it.value===value?'on':'',it.label);b.type='button';
    b.setAttribute('role','radio');b.setAttribute('aria-checked',it.value===value?'true':'false');b.onclick=()=>on(it.value);s.append(b)});
  requestAnimationFrame(()=>{const b=s.querySelector('.on');if(b&&b.getBoundingClientRect().right>s.getBoundingClientRect().right-4)s.scrollLeft=b.offsetLeft-s.offsetLeft-24});   // the chosen one is never cut off
  return s;
}
/* a choice shown as cards: picking one is the whole question (a kind of project, an autonomy level) */
function kChoices(items,value,on,min){
  return kGrid(min||220,...items.map(it=>{
    const c=kCard({on:()=>on(it.value),selected:it.value===value,tint:it.tint,mark:it.icon?{icon:it.icon,tint:it.tint}:null,
      title:it.title,sub:it.sub,body:it.body,foot:it.foot,label:it.title,eyebrow:it.eyebrow});
    c.setAttribute('aria-pressed',it.value===value?'true':'false');
    return c;
  }));
}

function kChip(text,tone,dot){return kEl('span','k-chip'+(tone?' '+tone:'')+(dot||(tone&&tone!=='acc')?' dot':''),text)}
function kStat(value,label,on){
  const s=kEl(on?'button':'div','k-stat');if(on){s.type='button';s.onclick=on}
  s.append(kEl('b','',value),kEl('span','',label));return s;
}
/* how far along: a filled bar with its words above it (0 to 1). The words carry the meaning, the bar shows it */
function kMeter(share,words){
  const p=Math.round(Math.max(0,Math.min(1,+share||0))*100),m=kEl('div','k-meter'),t=kEl('div','k-meter-t'),b=kEl('div','k-meter-b');
  t.append(kEl('span','',words||''),kEl('b','',p+'%'));
  b.setAttribute('role','progressbar');b.setAttribute('aria-valuenow',p);b.setAttribute('aria-valuemin',0);b.setAttribute('aria-valuemax',100);
  if(words)b.setAttribute('aria-label',words);
  b.style.setProperty('--share',p+'%');b.append(kEl('i'));m.append(t,b);return m;
}
function kEmpty(o){
  const e=kEl('div','k-empty'),ic=kEl('div','k-empty-ic');ic.append(kIc(o.icon||'sparkles'));
  e.append(ic,kEl('b','',o.title));
  if(o.body)e.append(kEl('p','',o.body));
  if(o.action)e.append(o.action);
  return e;
}
function kNote(text,tone){
  const n=kEl('div','k-note'+(tone?' '+tone:''));
  n.append(kIc(tone==='ok'?'check':tone==='warn'||tone==='err'?'k_alert':'k_info'),kEl('div','',text));
  return n;
}
function kText(text,strong){return kEl('p',strong?'k-p k-strong':'k-p',text)}
function kCode(text,big){return kEl(big?'div':'pre',big?'k-big-code':'k-code',text)}
function kSep(){return kEl('hr','k-sep')}

function kFaces(srcs,max){
  const f=kEl('div','k-faces');
  srcs.slice(0,max||5).forEach(s=>{const i=kEl('img');i.src=s;i.alt='';i.loading='lazy';f.append(i)});
  return f;
}
function kFace(src,big){const i=kEl('img','k-face'+(big?' lg':''));i.src=src;i.alt='';i.loading='lazy';return i}

/* a page shown inside the app: always sandboxed, never same-origin */
function kFrame(src,address,o){
  o=o||{};
  const f=kEl('div','k-frame'),bar=kEl('div','k-frame-bar');
  bar.append(kEl('i'),kEl('i'),kEl('i'),kEl('span','',address||src));
  if(o.open)bar.append(kLink('Open',o.open));
  const ifr=kEl('iframe');ifr.src=src;ifr.title=o.title||address||'preview';ifr.loading='lazy';
  ifr.setAttribute('sandbox','allow-scripts allow-forms');ifr.setAttribute('referrerpolicy','no-referrer');
  if(o.height)f.style.setProperty('--h',o.height+'px');
  f.append(bar,ifr);return f;
}

/* where a wizard is: numbered steps in a row, the one you're on lit; a step already done can be
   gone back to (`on`), one ahead can't be skipped to */
function kStepper(labels,current,on){
  const n=kEl('ol','k-stepper');n.setAttribute('aria-label','Steps');
  labels.forEach((l,i)=>{
    const st=i<current?'done':i===current?'now':'';
    const b=kEl('button','k-stp'+(st?' '+st:''));b.type='button';
    b.append(kEl('span','k-stp-n',i<current?'✓':String(i+1)),kEl('span','k-stp-l',l));
    if(i===current)b.setAttribute('aria-current','step');
    if(i<current&&on)b.onclick=()=>on(i);else b.disabled=true;
    const li=kEl('li');li.append(b);n.append(li);
  });
  return n;
}

/* steps in order: each {label, state: 'done'|'now'|'fail'|''} */
function kSteps(steps){
  const s=kEl('ol','k-steps');
  steps.forEach(st=>s.append(kEl('li','k-step'+(st.state?' '+st.state:''),st.label)));
  return s;
}

function kCount(n,one,many){return n+' '+(n===1?one:many)}

/* a drawing surface (a graph, a chart): a canvas in a framed box `height` tall; the caller draws.
   Returns the box; its canvas is box.firstChild */
function kCanvas(height,label){
  const b=kEl('div','k-canvas'),c=kEl('canvas');
  if(height)b.style.setProperty('--h',height+'px');
  if(label){c.setAttribute('role','img');c.setAttribute('aria-label',label)}
  b.append(c);return b;
}

/* the person's own chat, pinned to one conversation (the desktop's chat panel, 04a-copilot.js),
   for a page that has a thread of its own, like a project. It is the same conversation as Chat's,
   so a message from either place is one thread. The panel is the one element the kit doesn't draw
   itself; keep the box and move it between repaints, never build it again (it replays the thread). */
function kChat(w,cid,title,height,placeholder){
  const box=kEl('div','k-chat');
  if(height)box.style.setProperty('--h',height+'px');
  const p=document.createElement('div');p.className='task-chat';p.dataset.cid=cid;p.dataset.title=title||'';
  box.append(p);
  if(typeof initCopilot==='function')initCopilot(w,p);
  const i=p.querySelector('.cp-in');if(i&&placeholder)i.placeholder=placeholder;
  box._tops=new Map();box.addEventListener('scroll',e=>{if(box.isConnected)box._tops.set(e.target,e.target.scrollTop)},true);
  box.addEventListener('input',()=>{box._typed=Date.now()},true);
  return box;
}
/* A page is never drawn again under a finger or a mouse button that is down: the button would be another one by the time it is let
   go, and the press would be lost. `kHeld(fn)` says so and draws once it is up. Leaving a field to press something was enough. */
var K_PRESS={down:false,owed:new Map(),t:0};
(function(){
  if(typeof document==='undefined'||!document.addEventListener)return;
  const up=()=>{clearTimeout(K_PRESS.t);K_PRESS.t=setTimeout(()=>{K_PRESS.down=false;const all=[...K_PRESS.owed.values()];K_PRESS.owed.clear();all.forEach(f=>f())},60)};
  document.addEventListener('pointerdown',()=>{K_PRESS.down=true;clearTimeout(K_PRESS.t);K_PRESS.t=setTimeout(up,2500)},true);
  ['pointerup','pointercancel','dragend'].forEach(e=>document.addEventListener(e,up,true));
})();
function kHeld(key,fn){if(!K_PRESS.down)return false;K_PRESS.owed.set(key,fn);return true}
/* A page with a chat beside it may be drawn again while the chat has the cursor, only not under a hand that is typing:
   true says wait, and `redo` is called when the hand has rested. Before, a cursor resting in the chat held back all news. */
function kChatBusy(box,redo){
  const i=document.activeElement,left=box&&box.contains(i)&&i.value!==''?2500-(Date.now()-(box._typed||0)):0;   // an emptied box was just sent
  if(left<=0)return false;
  if(!box._redo)box._redo=setTimeout(()=>{box._redo=0;redo()},left+40);
  return true;
}
/* moving the panel takes its cursor away: call before the page is replaced, and what it returns after */
function kChatCursor(box){
  const a=box&&box.contains(document.activeElement)?document.activeElement:null;if(!a)return ()=>{};
  let f=null,t=null;try{f=a.selectionStart;t=a.selectionEnd}catch(e){}
  return ()=>{if(!a.isConnected)return;a.focus({preventScroll:true});if(f!=null)try{a.setSelectionRange(f,t)}catch(e){}};
}
/* The panel is moved into each repaint of its page, and a browser puts a moved element back at its top. Reported as
   "I am not able to scroll the chat to the bottom, it takes me to the top again". So its place is put back, before
   anything new is written into it: read as a scroll up, it would also have stopped following the conversation. */
function kChatBack(box){
  if(!box||!box._tops)return;
  const put=()=>{if(box.isConnected)box._tops.forEach((t,n)=>{if(Math.abs(n.scrollTop-t)>1)n.scrollTop=t})};
  queueMicrotask(put);requestAnimationFrame(put);
}
/* main content with something kept beside it (a chat): two columns on a wide page, one under the
   other on a narrow one */
function kAside(main,aside,wide){const a=kEl('div','k-aside');if(wide)a.style.setProperty('--aside',wide+'px');kChatBack(aside);return kKids(a,[main,aside])}

/* A page and its chat, with either one in the middle: the chat, with the whole page beside it to press, or the page, with the chat
   beside it. One choice for every goal, mission and project, remembered in this browser. On a narrow page the page comes first and
   the chat is under it, as ever. `redo` draws the page again after a swap; `o.with` stands with the page's words (a belief). */
function kLay(){try{return localStorage.getItem('page.lay')==='page'?'page':'chat'}catch(e){return 'chat'}}
function kBeside(main,chat,redo,o){
  const mid=kLay()==='chat',more=o&&o.with,swap=kBtn(mid?'Page in the middle':'Chat in the middle',()=>{try{localStorage.setItem('page.lay',mid?'page':'chat')}catch(e){}redo()},{size:'sm',kind:'quiet',icon:'k_layout'});
  swap.dataset.lay=mid?'chat':'page';
  const a=kEl('div','k-duo'+(mid?' mid':'')),page=kKids(kEl('div','k-duo-p'),[kKids(kEl('div','k-stack k-beside'),[main,more])]),side=kKids(kEl('div','k-duo-c'),[kBar({end:true},swap)]);
  a.append(page,side);a._chat=chat;
  // the chat goes in when this page is really shown (kShow keeps the one that is there), so it is never lifted out from under a hand
  a._fill=()=>{if(chat.parentNode!==side){side.append(chat);kChatBack(chat)}};
  queueMicrotask(()=>{if(a.isConnected)a._fill()});
  return a;
}
/* Put a page on screen. When it has the same chat beside it as the one that is there, only the page's own column is written again:
   the chat stays where it is, with its scroll, its cursor and whatever is half typed. Reported as "the chat on the right doesn't
   allow me to scroll": a goal at work redrew its page every few seconds, and each time the chat was taken out and put back in the
   middle of the movement. `key` names the page: another one opens at its top. */
function kShow(root,page,key){
  const now=page.querySelector('.k-duo'),was=root.querySelector('.k-duo');
  if(now&&was&&now._chat===was._chat&&was.contains(was._chat)&&now.className===was.className){
    const p=was.firstElementChild,at=was._key===key?p.scrollTop:0,wrap=was.parentNode,extra=[...page.children].filter(x=>x!==now&&!x.contains(now));
    p.replaceChildren(...now.firstElementChild.childNodes);[...wrap.children].forEach(x=>{if(x!==was)x.remove()});extra.reverse().forEach(x=>wrap.prepend(x));
    p.scrollTop=at;was._key=key;return true;
  }
  root.replaceChildren(page);
  if(now){now._fill();now._key=key;kDuoFit(root,now)}
  return false;
}
/* on a wide page the two columns are as tall as the window and scroll by themselves */
function kDuoFit(root,duo){
  const fit=()=>{if(root.clientHeight>200)duo.style.setProperty('--duo',(root.clientHeight-parseFloat(getComputedStyle(duo.parentNode).paddingTop)*2)+'px')};
  requestAnimationFrame(fit);if(duo._fit)duo._fit.disconnect();duo._fit=new ResizeObserver(fit);duo._fit.observe(root);
}

/* something you can open to read more: one line, and what is under it. `open` starts it open */
function kFold(label,o,...kids){
  const d=kEl('details','k-fold');if(o&&o.open)d.open=true;
  d.append(kEl('summary','',label));return kKids(d,[kKids(kEl('div','k-fold-b'),kids)]);
}

/* a search box: the magnifier, then the field; `on` hears each change (the caller waits a beat) */
function kSearch(placeholder,value,on){
  const w=kEl('label','k-search');w.append(kIc('search'));
  const i=kInput({placeholder:placeholder||'Search',value:value||'',label:placeholder||'Search',on});i.type='search';
  w.append(i);return w;
}

/* a sheet over everything, for one decision that needs more than yes or no (change a project,
   choose what deleting takes). Its own root is `k`, so the kit's colours and sizes hold inside it.
   Returns {el, close}; Esc and a tap outside close it, and `onClose` hears that. */
function kSheet(o,...kids){
  const scr=kEl('div','k k-scrim'),sh=kEl('div','k-sheet');
  sh.setAttribute('role','dialog');sh.setAttribute('aria-modal','true');sh.tabIndex=-1;
  if(o.title)sh.setAttribute('aria-label',o.title);
  const head=kEl('div','k-sheet-h'),txt=kEl('div');
  txt.append(kEl('h2','k-sec-t',o.title||''));
  if(o.sub)txt.append(kEl('p','k-sec-s',o.sub));
  head.append(txt);
  const x=kBtn('',null,{kind:'quiet',size:'sm',icon:'x',title:'Close'});x.setAttribute('aria-label','Close');head.append(x);
  const body=kKids(kEl('div','k-sheet-b'),kids);
  sh.append(head,body);
  if(o.actions&&o.actions.length)sh.append(kKids(kEl('div','k-bar end'),o.actions));
  scr.append(sh);
  let done=false;
  const close=()=>{if(done)return;done=true;scr.remove();if(o.onClose)o.onClose()};
  x.onclick=close;
  scr.addEventListener('mousedown',e=>{if(e.target===scr)close()});
  scr.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
  document.body.append(scr);
  setTimeout(()=>{const f=sh.querySelector('.k-in,.k-btn.primary');(f||sh).focus()},0);
  return {el:sh,close};
}

/* the kit inside a page that isn't on it yet (a step of setup): the tokens and the components, with no
   scrolling and no page of its own */
function kInline(...kids){return kKids(kEl('div','k k-inline'),kids)}

/* what happens, top to bottom: each part {title, lines, on, selected, state, tint, kids} is a card on a
   line, pressable when it has `on`. For a mission's parts, a flow's steps, anything that runs in order */
function kFlow(parts){
  const f=kEl('ol','k-flow');
  parts.filter(Boolean).forEach(p=>{
    const li=kEl('li','k-flow-i'+(p.state?' '+p.state:''));kTint(li,p.tint);
    const c=kCard({title:p.title,sub:p.sub,side:p.side,on:p.on,selected:p.selected,label:p.label});
    if(p.on)c.setAttribute('aria-pressed',p.selected?'true':'false');
    if((p.lines||[]).length)c.append(kLines(p.lines));
    kKids(c,p.kids);
    li.append(c);f.append(li)});
  return f;
}
/* a finished text to take somewhere else: its name, Copy, and the words. Long ones start folded */
function kCopy(title,text,open){
  const c=kEl('div','k-copy');c.append(kFold(title,{open},kWords(text,true)),kBtn('Copy',()=>chatClip(text),{size:'sm'}));return c;
}
function kLines(lines){const d=kEl('div','k-lines');lines.filter(Boolean).forEach(l=>d.append(l instanceof Node?l:kEl('div','',l)));return d}

/* the other things like this one, beside the one that's open: {value,title,sub}. A narrow page has no
   room for it and goes back to the list instead */
function kSide(items,value,on,...main){
  const n=kEl('nav','k-nav');
  items.forEach(it=>{const b=kEl('button','k-nav-i'+(it.value===value?' on':''));b.type='button';
    if(it.value===value)b.setAttribute('aria-current','true');
    b.append(kEl('b','',it.title));if(it.sub)b.append(kEl('span','',it.sub));
    b.onclick=()=>on(it.value);n.append(b)});
  const w=kEl('div','k-side');w.append(n,kKids(kEl('div','k-stack'),main));return w;
}

/* a name inside a sentence that opens what it names */
function kInLink(text,on,title){const b=kEl('button','k-in-link',text);b.type='button';if(title)b.title=title;
  b.onclick=e=>{e.stopPropagation();on(e)};return b}
/* a word and the things it leads to, on one line: "For Paper Box, Ten customers" */
function kLinks(word,links){return kKids(kEl('div','k-links',word),links)}
/* words somebody wrote (a brief, an answer), kept as they wrote them */
function kWords(text,plain){return kEl('div','k-words'+(plain?' plain':''),text)}

/* a long text somebody wrote in Markdown (a guide, a soul), set to be read. Text nodes only: anything it says in
   HTML is shown as the words inside it. o.on(address) opens a link inside the app; o.pic(address) says where a
   picture is, and one that isn't there is left out with its caption. kDocParts() is the list for "On this page". */
function kDoc(src,o){
  o=o||{};
  const root=kEl('article','k-doc'),L=kDocPlain(src).split('\n');let i=0,n=0;
  const special=l=>/^\s*(#{1,4}\s|```|>|\|.*\||([-*+]|\d+[.)])\s+|!\[)/.test(l)||/^ {0,3}([-*_])(\s*\1){2,}\s*$/.test(l);
  while(i<L.length){
    const l=L[i];let m;
    if(!l.trim()){i++;continue}
    if((m=l.match(/^\s*```/))){const c=[];i++;while(i<L.length&&!/^\s*```/.test(L[i]))c.push(L[i++]);i++;root.append(kEl('pre','k-code',c.join('\n')));continue}
    if((m=l.match(/^\s*(#{1,4})\s+(.*?)\s*#*$/))){const h=kDocWords(kEl('h'+m[1].length),m[2],o);h.id='kd-'+(n++);root.append(h);i++;continue}
    if(/^ {0,3}([-*_])(\s*\1){2,}\s*$/.test(l)){root.append(kEl('hr','k-sep'));i++;continue}
    if((m=l.match(/^\s*!\[([^\]]*)\]\(([^)\s]+)[^)]*\)\s*$/))){const f=kDocPic(m[2],m[1],o);if(f)root.append(f);i++;continue}
    if(/^\s*\|.*\|\s*$/.test(l)){
      const rows=[];while(i<L.length&&/^\s*\|.*\|\s*$/.test(L[i]))rows.push(L[i++].trim().slice(1,-1).split(/(?<!\\)\|/).map(c=>c.trim().replace(/\\\|/g,'|')));
      const t=kEl('table'),head=rows[1]&&rows[1].every(c=>/^:?-+:?$/.test(c));
      rows.forEach((r,k)=>{if(head&&k===1)return;const tr=kEl('tr');r.forEach(c=>tr.append(kDocWords(kEl(head&&!k?'th':'td'),c,o)));t.append(tr)});
      const w=kEl('div','k-doc-table');w.append(t);root.append(w);continue}
    if(/^\s*>/.test(l)){const q=[];while(i<L.length&&/^\s*>/.test(L[i]))q.push(L[i++].replace(/^\s*> ?/,''));const b=kEl('blockquote');b.append(...kDoc(q.join('\n'),o).childNodes);root.append(b);continue}
    if(/^\s*([-*+]|\d+[.)])\s+/.test(l)){
      const at=[];                                        // the lists open now, by how far each is indented
      while(i<L.length&&L[i].trim()){
        const x=L[i].match(/^(\s*)([-*+]|\d+[.)])\s+(.*)$/);
        if(x){const d=x[1].length;while(at.length&&at[at.length-1].d>d)at.pop();
          if(!at.length||at[at.length-1].d<d){const e=kEl(/\d/.test(x[2])?'ol':'ul');if(/\d/.test(x[2]))e.start=parseInt(x[2],10);(at.length&&at[at.length-1].li||root).append(e);at.push({d,e,li:null})}
          const li=kEl('li');li._t=x[3];at[at.length-1].e.append(li);at[at.length-1].li=li;i++;continue}
        if(special(L[i])&&!/^\s{2,}/.test(L[i]))break;
        const li=at.length&&at[at.length-1].li;if(!li)break;li._t+=' '+L[i].trim();i++}
      root.querySelectorAll('li').forEach(li=>{if(li._t===undefined)return;const kids=[...li.childNodes];kDocWords(li,li._t,o);li.append(...kids);delete li._t});
      continue}
    const p=[l.trim()];i++;while(i<L.length&&L[i].trim()&&!special(L[i]))p.push(L[i++].trim());
    root.append(kDocWords(kEl('p'),p.join(' '),o));
  }
  return root;
}
/* the little HTML the guides carry, as the Markdown it stands for: a link, a picture, a line break */
function kDocPlain(s){
  const keep=[];s=String(s||'').replace(/```[\s\S]*?(```|$)|`[^`\n]+`/g,m=>{keep.push(m);return '\u0001'+(keep.length-1)+'\u0001'});
  s=s.replace(/<!--[\s\S]*?-->/g,'').replace(/<br\s*\/?>/gi,'\n').replace(/&nbsp;/g,' ')
    .replace(/<img\b[^>]*>/gi,m=>{const g=k=>(m.match(new RegExp('\\b'+k+'\\s*=\\s*"([^"]*)"','i'))||[])[1]||'';return '\n\n!['+g('alt').replace(/[\[\]]/g,'')+']('+g('src')+')\n\n'})
    .replace(/<a\b[^>]*href="([^"]*)"[^>]*>([\s\S]*?)<\/a>/gi,(m,h,t)=>'['+t.trim()+']('+h+')')
    .replace(/<\/?(p|sub|sup|div|picture|source|details|summary|kbd|b|i|em|strong|table|tr|td|th|tbody|thead|span|center|h[1-6])\b[^>]*>/gi,'');
  return s.replace(/\u0001(\d+)\u0001/g,(m,k)=>keep[+k]);
}
function kDocWords(e,text,o){
  const rx=/`([^`]+)`|!\[([^\]]*)\]\(([^)\s]+)[^)]*\)|\[((?:[^\[\]]|\[[^\]]*\])+)\]\(([^)\s]+)[^)]*\)|\*\*([\s\S]+?)\*\*|(?<![\w*])\*([^*\n]+)\*(?![\w*])|(https?:\/\/[^\s<>()"']+[^\s<>()"'.,;:!?])/g;
  let at=0,m;
  while((m=rx.exec(text))){
    if(m.index>at)e.append(text.slice(at,m.index));at=rx.lastIndex;
    if(m[1]!==undefined)e.append(kEl('code','',m[1]));
    else if(m[3]!==undefined){const f=kDocPic(m[3],m[2],o);if(f)e.append(f)}
    else if(m[5]!==undefined||m[8]!==undefined){const h=m[5]||m[8],out=/^https?:\/\//i.test(h);
      if(out){const a=kLink('',h);if(m[4])kDocWords(a,m[4],{});else a.textContent=h;e.append(a)}
      else if(o.on){const b=kInLink('',()=>o.on(h));kDocWords(b,m[4],{});e.append(b)}
      else kDocWords(e,m[4],{})}
    else e.append(kDocWords(kEl(m[6]!==undefined?'strong':'em'),m[6]!==undefined?m[6]:m[7],o));
  }
  if(at<text.length)e.append(text.slice(at));return e;
}
function kDocPic(addr,alt,o){
  const src=o&&o.pic&&o.pic(addr);if(!src)return null;
  const f=kEl('figure'),i=kEl('img');i.alt=alt||'';i.loading='lazy';i.onerror=()=>f.remove();i.src=src;f.append(i);if(alt)f.append(kEl('figcaption','',alt));return f;
}
/* where the parts of a kDoc are, to go to: its second-level headings */
function kDocParts(doc){
  const hs=[...doc.querySelectorAll('h2')];if(hs.length<3)return null;
  const n=kEl('nav','k-nav k-doc-parts');n.setAttribute('aria-label','On this page');n.append(kEl('div','k-eyebrow','On this page'));
  hs.forEach(h=>{const b=kEl('button','k-nav-i');b.type='button';b.append(kEl('b','',h.textContent));b.onclick=()=>h.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'});n.append(b)});
  return n;
}
/* a real picture of a thing on its card: what it looks like. One that isn't there takes itself away. */
function kPhoto(src,alt){const i=kEl('img','k-photo');i.loading='lazy';i.alt=alt||'';i.onerror=()=>{const p=i.parentElement;if(p&&p.classList.contains('k-pic'))p.remove();else i.remove()};i.src=src;return i}

/* A theme, seen as a small desktop in its own colours: v is the theme's tokens. */
function kThemePic(v){
  const d=kEl('div','k-tpic'),w=kEl('div','k-tpic-w');d.setAttribute('aria-hidden','true');
  [['a','bg'],['b','bg2'],['c','bg3'],['l','line'],['t','txt'],['m','dim'],['p','acc'],['q','acc2']].forEach(([k,n])=>{if(v[n])d.style.setProperty('--tp-'+k,v[n])});
  w.append(kEl('b'),kEl('i'),kEl('i'),kEl('u'));d.append(kEl('span'),w,kEl('em'));return d;
}

/* What is inside a file, seen small on its card: the picture itself, the first page of something Bento made (sandboxed,
   as everywhere), the opening words of a text, or its kind. o: {src, text, page, kind}. */
function kPeek(o){
  if(o.src)return kPhoto(o.src,'');
  const p=kEl('div','k-peek'+(o.text?'':' none'));p.setAttribute('aria-hidden','true');
  if(o.page){const f=kEl('iframe');f.setAttribute('sandbox','');f.setAttribute('referrerpolicy','no-referrer');f.loading='lazy';f.tabIndex=-1;f.src=o.page;p.append(f)}
  else p.append(kEl('div','k-peek-t',o.text||String(o.kind||'file').toUpperCase()));
  return p;
}

/* a picture, a video or a sound at its full size */
function kPlayer(kind,src){
  if(kind==='image'){const i=kEl('img','k-shown');i.src=src;i.alt='';return i}
  const v=kEl(kind==='audio'?'audio':'video',kind==='audio'?'':'k-video');v.src=src;v.controls=true;v.preload='metadata';return v;
}

/* A team, seen from above as a bento box: a compartment for each department in its own colour, its people sitting in it.
   rooms: [{name, tint, people:[{src, busy}], note}]. `small` for a card. */
function kRooms(rooms,small){
  const b=kEl('div','k-rooms'+(small?' sm':''));b.setAttribute('aria-hidden','true');
  const n=rooms.length;b.style.setProperty('--b',n===4?'40%':n<4?'26%':n<7?'28%':'21%');      // two by two, three and two: a box, never one long row
  rooms.forEach(r=>{const d=kEl('div','k-room'),w=kEl('div','k-room-w'),ps=(r.people||[]).slice(0,small?5:8);kTint(d,r.tint);d.style.setProperty('--g',Math.max(2,ps.length+1));
    ps.forEach(p=>{const i=kEl('img',p.busy?'now':'');i.src=p.src;i.alt='';i.loading='lazy';w.append(i)});
    if((r.people||[]).length>ps.length)w.append(kEl('span','','+'+(r.people.length-ps.length)));
    d.append(kEl('div','k-room-n',r.name),w);if(r.note&&!small)d.append(kEl('div','k-room-s',r.note));b.append(d)});
  return b;
}
/* a small number as a word, for a sentence: "two things", "14 things" */
function kSpell(n){return ['no','one','two','three','four','five','six','seven','eight','nine','ten','eleven','twelve'][n]||Number(n).toLocaleString()}
/* the day a moment (in seconds) was on, as somebody would say it */
function kDayName(ts){const d=new Date(ts*1000),n=new Date(),off=Math.round((new Date(n.getFullYear(),n.getMonth(),n.getDate())-new Date(d.getFullYear(),d.getMonth(),d.getDate()))/864e5);
  return off===0?'Today':off===1?'Yesterday':d.toLocaleDateString(undefined,off>1&&off<7?{weekday:'long'}:{weekday:'short',day:'numeric',month:'long'})}
/* something told day by day: {title, sub, kids}, the day beside what happened in it (above it on a phone) */
function kDays(days){
  return kKids(kEl('div','k-days'),days.map(d=>{const s=kEl('section','k-day'),h=kEl('div','k-day-h');
    h.append(kEl('h2','k-sec-t',d.title));if(d.sub)h.append(kEl('p','k-sec-s',d.sub));
    return kKids(s,[h,kKids(kEl('div','k-day-b'),d.kids)])}));
}
/* one measure over a row of days (or any even steps): thin bars in one colour, a line that reads out the one
   you point at, the largest named, and the same numbers as a list. items: [{label, n, words}], `label` under
   the bar where there is room, `words` the whole of it; o: {fmt, say, height} */
function kBars(items,o){
  o=o||{};
  const f=o.fmt||(x=>x.toLocaleString()),max=Math.max(...items.map(x=>x.n),0),w=kEl('div','k-bars'),read=kEl('p','k-bars-r',o.say||''),p=kEl('div','k-bars-p');
  let step=1;if(max>0){const e=Math.pow(10,Math.floor(Math.log10(max/3)));step=[1,2,2.5,5,10].map(x=>x*e).find(x=>x*3>=max*.999)||e*10}
  const top=max>0?step*Math.ceil(max/step-.001):1,best=items.findIndex(x=>x.n===max&&max>0),every=items.length<=7?1:Math.ceil(items.length/5);
  if(o.height)p.style.setProperty('--h',o.height+'px');
  if(max>0)for(let t=step;t<=top*1.001;t+=step){const g=kEl('span','k-bars-g',f(t));g.style.setProperty('--v',t/top*100+'%');p.append(g)}
  const row=kEl('div','k-bars-c');
  items.forEach((x,i)=>{
    const b=kEl('div','k-bars-i'),bar=kEl('i');b.tabIndex=0;b.title=x.words;b.setAttribute('role','img');b.setAttribute('aria-label',x.words);
    b.style.setProperty('--v',x.n/top*100+'%');if(x.n>0)b.append(bar);
    if(i===best)bar.append(kEl('b','',f(x.n)));
    if((items.length-1-i)%every===0)b.append(kEl('span','',x.label));
    b.onpointerenter=b.onfocus=()=>{read.textContent=x.words};b.onpointerleave=b.onblur=()=>{read.textContent=o.say||''};
    row.append(b)});
  p.append(row);
  return kKids(w,[read,p,kFold('The numbers',{},kLines(items.slice().reverse().map(x=>x.words)))]);
}
/* a few amounts of one kind, each with its name and its number: what something costs, how many came, by which way.
   Items {label, n, words}: `words` is the number as it is said ("33%"). Kept in the order given; for things over time use kBars */
function kAmounts(items,o){
  const max=Math.max(...items.map(x=>x.n),0)||1,f=kEl('figure','k-amt'),l=kEl('div','k-amt-l');
  if((o||{}).title)f.append(kEl('figcaption','',o.title));
  items.forEach(x=>{const b=kEl('div','k-amt-b'),i=kEl('i');b.style.setProperty('--share',Math.max(1,x.n/max*100)+'%');b.append(i);l.append(kEl('span','',x.label),b,kEl('b','',x.words))});
  f.append(l);return f;
}
/* who a page is about, standing: whole characters from the one painter, each with a name. For kHead's `pic` */
function kFigures(who){
  return kKids(kEl('div','k-figs'),who.map(x=>{const f=kEl('figure'),i=kEl('img');i.src=x.src;i.alt='';f.append(i,kEl('figcaption','',x.name));return f}));
}
/* who reaches what: two columns of names with a line for each pair. `left` and `right` are [{id,label,n,lead|icon}],
   `links` [{a,b,n,tone: allow|deny|both,title}]. The one picked keeps its lines, the rest step back. On a narrow
   page there's no room for lines: the right column becomes a row above, and the words beside it say it all. */
function kReach(o){
  const w=kEl('div','k-reach'),ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),at={};
  w.setAttribute('role','group');if(o.label)w.setAttribute('aria-label',o.label);
  const col=(items,cls)=>kKids(kEl('div','k-reach-c'+cls),items.map(it=>{
    const b=kEl('button','k-reach-n'+(it.id===o.value?' on':''));b.type='button';b.setAttribute('aria-pressed',it.id===o.value?'true':'false');
    b.append(it.lead||kIc(it.icon),kEl('b','',it.label),kEl('span','',it.n));b.onclick=()=>o.on(it.id);at[it.id]=b;return b}));
  const lines=kEl('div','k-reach-l');svg.setAttribute('aria-hidden','true');lines.append(svg);
  w.append(col(o.left,''),lines,col(o.right,' end'));
  const draw=()=>{
    const r=svg.getBoundingClientRect();if(!r.width)return svg.replaceChildren();
    const y=id=>{const q=at[id].getBoundingClientRect();return q.top+q.height/2-r.top},W=r.width;
    svg.setAttribute('viewBox','0 0 '+W+' '+r.height);
    const mine=l=>l.a===o.value||l.b===o.value;
    svg.replaceChildren(...[...o.links].sort((p,q)=>mine(p)-mine(q)).filter(l=>at[l.a]&&at[l.b]).map(l=>{
      const p=document.createElementNS(ns,'path'),t=document.createElementNS(ns,'title'),a=y(l.a),b=y(l.b);
      p.setAttribute('class',l.tone+(mine(l)?' on':''));p.setAttribute('stroke-width',Math.min(1.2+Math.log2(l.n+1)*.6,3.6).toFixed(1));
      p.setAttribute('d','M0,'+a.toFixed(1)+' C'+W*.5+','+a.toFixed(1)+' '+W*.5+','+b.toFixed(1)+' '+W+','+b.toFixed(1));
      t.textContent=l.title||'';p.append(t);return p}));
  };
  if(typeof ResizeObserver==='function'){const ro=new ResizeObserver(()=>{if(w.isConnected)draw();else ro.disconnect()});ro.observe(w)}
  requestAnimationFrame(draw);return w;
}

/* a fixed order something goes down until one of them answers: each {title, sub, state: done|now|off, side, hint,
   tone}. Close together, because it's read as one list; the one that answered is lit in the colour of its answer */
function kGate(steps){
  const l=kEl('ol','k-gate');
  steps.forEach((s,i)=>{const li=kEl('li',(s.state||'')+(s.tone?' '+s.tone:'')),n=kEl('span','k-gate-n'),t=kEl('div','k-row-txt');
    if(s.state==='done')n.append(kIc('check'));else n.textContent=String(i+1);
    t.append(kEl('b','',s.title),kEl('span','',s.sub));li.append(n,t);
    if(s.side){const x=s.tone?kChip(s.side,s.tone):kEl('span','k-gate-c',s.side);if(s.hint)x.title=s.hint;li.append(x)}
    if(s.state==='now')li.setAttribute('aria-current','step');l.append(li)});
  return l;
}

/* a number a day, split into two or three named parts. Every day says its own numbers when it's pointed at,
   tapped or reached with the keyboard, the names are a legend in words, and the same numbers are a list
   below. `parts` run from the quiet one at the bottom to the one that matters most at the top */
function kDayBars(o){
  const w=kEl('figure','k-dbar'),bars=kEl('div','k-dbar-b'),read=kEl('p','k-dbar-r'),key=kEl('div','k-dbar-k'),sum=d=>d.n.reduce((a,b)=>a+b,0),peak=Math.max(1,...o.days.map(sum));
  const say=d=>d.label+': '+o.parts.map((p,i)=>d.n[i]+' '+p.toLowerCase()).join(', '),rest='The most in a day was '+peak+'. Tap or point at a day to read it.';
  o.parts.forEach((p,i)=>{const k=kEl('span','',p);k.dataset.part=i;key.append(k)});
  read.textContent=rest;read.setAttribute('aria-live','polite');bars.setAttribute('role','group');bars.setAttribute('aria-label',o.label||'');
  o.days.forEach((d,j)=>{
    const c=kEl('div','k-dbd'),box=kEl('span','k-dbd-s'),st=kEl('span');box.append(st);c.tabIndex=0;c.setAttribute('role','img');c.title=say(d);c.setAttribute('aria-label',say(d));
    st.style.setProperty('--h',(100*sum(d)/peak).toFixed(1)+'%');
    d.n.map((n,i)=>[n,i]).reverse().forEach(([n,i])=>{if(!n)return;const x=kEl('i');x.dataset.part=i;x.style.setProperty('--n',n);st.append(x)});
    const l=kEl('span','k-dbd-l',d.label);if((o.days.length-1-j)%3)l.dataset.quiet='1';
    c.append(box,l);const on=()=>{read.textContent=say(d)};c.onmouseenter=c.onfocus=c.onclick=on;c.onmouseleave=c.onblur=()=>{read.textContent=rest};bars.append(c)});
  return kKids(w,[key,bars,read,kFold('The same numbers as a list',{},kLines([...o.days].reverse().map(d=>say(d)+'.')))]);
}

/* every component on one page, made by the builders above: the picture in docs/design/guidelines.md
   and a place to look at a change to the kit on every theme (packaging/dev/projects/run.py shoots it) */
function kGallery(){
  const noop=()=>{};
  return kRoot(kPage({},
    kHead({eyebrow:'Design kit',title:'Every component',sub:'What an app on the kit is built from. One primary action per view, colour that means something, short words.',
      mark:{icon:'k_layout'},tint:'#6d5bd0',actions:[kBtn('Primary',noop,{kind:'primary',icon:'plus'}),kBtn('Secondary',noop)],
      facts:['A fact','Another fact',kChip('Working','ok'),kChip('Needs you','warn')]}),
    kSec({title:'Services'},kGrid(240,kConn({logo:kLogo('','Harbour'),title:'Harbour',by:'By Harbour Ltd',body:'Boats, moorings and tides.',on:noop,foot:[kChip('Connected','ok'),kBtn('Open',noop,{size:'sm'})]}),
      kConn({tone:'warn',logo:kLogo('','','','folder'),title:'Files',by:'On this computer',body:'Reads and writes in one folder.',on:noop,foot:[kChip('Sign in','warn')]})),kLogos([{name:'Ada'},{name:'Bo'},{name:'Nora'}])),
    kHead({eyebrow:'With who it is about',title:'I know '+kSpell(6)+' things about you.',sub:'Whole characters from the one painter.',
      pic:kFigures([{src:avatarSrc('@me',{crop:''}),name:'You'},{src:avatarSrc('@agent',{crop:''}),name:'Bento'}])}),
    kNow({tone:'busy',icon:'refresh',eyebrow:'Fill the pottery class \u00b7 Clay Room',title:'Working',line:'Write to people who came once',facts:[kClock(Date.now()/1000-130,'For '),'12 of 40 students'],actions:[kBtn('Pause',noop)],
      track:[{label:'Study',state:'done'},{label:'Think',state:'done'},{label:'Work',state:'now'},{label:'Look back'},{label:'Sleep'}]}),
    kNow({small:true,tone:'you',icon:'k_ask',title:'It has a question for you',line:'Which evening suits you?',actions:[kBtn('Pause',noop,{size:'sm',kind:'quiet'})],
      gauges:[{label:'Smaller goals',words:'1 of 4 reached',frac:.25},{label:'Students',words:'31 of 40',frac:.68},{label:'Time',words:'12 days to go',frac:.8},{label:'Today\u2019s AI',words:'85% used',frac:.85,tone:'warn'}],
      held:kHolds([{tone:'warn',words:'It waits for your answer: Which evening suits you?',when:kClock(Date.now()/1000-720,'For '),btn:kBtn('Answer',noop,{size:'sm'})},
        {tone:'',words:'Two things it wanted to know couldn\u2019t be found out. It works without them.',btn:kBtn('See which',noop,{size:'sm',kind:'quiet'})}],{more:1})}),
    kHolds([],{clear:'Nothing is holding it up.'}),
    kRoad([{title:'Find out what fills a class',state:'done',on:noop},{title:'Fill the Tuesdays',sub:'2 missions out',state:'now',busy:'Being worked on now',on:noop},{title:'Open a second evening',on:noop}]),
    kRoad([{title:'Find out what fills a class',state:'done',on:noop,picked:false,label:'Show this one'},{title:'Fill the Tuesdays',sub:'2 missions out',state:'now',on:noop,picked:true,label:'Show this one'},{title:'Open a second evening',on:noop,picked:false,label:'Show this one'}]),
    kNest({lead:kMark('k_target','#0f766e','sm'),title:'Fill the pottery class',sub:'12 of 40 students',meta:[kChip('Working','ok')],on:noop},
      [{lead:kMark('zap','#6d5bd0','sm'),title:'Write to people who came once',sub:'Fill the Tuesdays \u203a Growth \u00b7 Reading the class list',meta:[kChip('Working','ok')],on:noop},
       {lead:kMark('check','#6d5bd0','sm'),title:'Find out what fills a class',sub:'Four of eleven visitors joined.',meta:[kChip('Done','ok')],on:noop}]),
    kThread([{eyebrow:'Goal',title:'Fill the pottery class',sub:'12 of 40 students',frac:.3,on:noop},{eyebrow:'Smaller goal 2 of 3',title:'Fill the Tuesdays',sub:'4 of 10 seats',frac:.4,on:noop},{eyebrow:'This mission',title:'Write to people who came once',sub:'Working',here:true}]),
    kTrail([{who:'Growth',what:'Read a file',detail:'class-list.csv',came:'41 rows',took:'1 s'},{who:'Growth',what:'Ran a calculation',detail:'Who came once',state:'going',since:Date.now()/1000-9}]),
    kThoughts([{when:'2 min ago',title:'Write to people who came once',open:true,saw:true,parts:[['It saw','Four of eleven visitors joined.'],['Because','They know the room.'],['Expects','1 to 3 new students']],opts:[{title:'Write to people who came once',why:'They know the room',on:true},{title:'Another paid ad',why:'The last one brought nobody'}]}]),
    kTalk([{q:'Why not another ad?',a:'The last one ran three days and nobody joined.'}]),kHold(kText('A card from another part of Bento.')),
    kTabs([{id:'a',label:'Overview'},{id:'b',label:'People',n:4},{id:'c',label:'Settings'}],'a',noop),
    kShelf([{id:'a',label:'Files',icon:'k_book',tint:'#0f766e',n:7,last:'Class-plan.xlsx'},{id:'b',label:'Findings',icon:'search',tint:'#b45309',n:0}],'a',noop),
    kStepper(['What','Name and goal','Who','Files','Make it'],2,noop),
    kBar({},kSearch('Search the graph','',noop),kBtn('Edit',noop,{icon:'k_edit'}),kBtn('Delete',noop,{kind:'danger',icon:'k_trash'}),
      kBtn('Open a sheet',()=>{const s=kSheet({title:'A sheet',sub:'One decision that needs more than yes or no.',
        actions:[kBtn('Cancel',()=>s.close(),{kind:'quiet'}),kBtn('Save',()=>s.close(),{kind:'primary'})]},kField('Name',kInput({value:'Launch'})))},{kind:'quiet'})),
    kSplit('1fr',
      kSec({title:'Buttons and chips',sub:'Primary once per view; the rest are quiet.'},kCard({},
        kBar({},kBtn('Primary',noop,{kind:'primary'}),kBtn('Secondary',noop),kBtn('Quiet',noop,{kind:'quiet'}),kBtn('Danger',noop,{kind:'danger'}),kBtn('Small',noop,{size:'sm'})),
        kBar({},kChip('A fact'),kChip('Connected','ok'),kChip('Waiting','warn'),kChip('Not answering','err'),kChip('New','acc')),
        kSeg([{value:'a',label:'One'},{value:'b',label:'Two'},{value:'c',label:'Three'}],'a',noop))),
      kSec({title:'Fields',sub:'A label above, the control, a hint below.'},kCard({},
        kField('Name',kInput({value:'Launch'}),'The folder is named from it.'),
        kField('Kind',kSelect([{value:'a',label:'Landing page'},{value:'b',label:'SaaS web app'}],'a')),
        kCheck('Private',true,noop)))),
    kSec({title:'Cards and choices',sub:'A pressable card lifts; the chosen one is ringed.'},kChoices([
      {value:'a',title:'Landing page',icon:'k_target',tint:'#d97706',body:'A fast page with a waitlist.',foot:['Netlify','Supabase']},
      {value:'b',title:'Mobile app',icon:'k_phone',tint:'#0284c7',body:'One codebase for both phones.',foot:['Supabase']},
      {value:'c',title:'Ad campaign',icon:'k_megaphone',tint:'#ea580c',body:'Copy, creatives and a spend check.',foot:['Meta Ads']}],'a',noop,220)),
    kGrid(170,kStat('12','people on it',noop),kStat('3 of 4','extensions set up'),kStat('48','things it knows'),kStat('2 of 3','missions on')),
    kCard({title:'How far along'},kMeter(.4,'4 of 10 customers')),
    kAsk({title:'Send the invitation to 86 people?',sub:'Something waiting for you, with its answers.'},[kBtn('Read it',noop),kBtn('Yes, do it',noop,{kind:'primary'})]),
    kCourse({n:19,to:40,from:12,unit:'students',start:0,now:26*86400,end:'28 Feb',points:[[0,12],[7,13],[13,15],[19,16],[26,19]].map(([d,n])=>({at:d*86400,n})),
      band:[[0,12,12],[26,20,24],[60,29,34],[89,38,40]].map(([d,low,high])=>({at:d*86400,low,high})),words:['students now. Expected 20 to 24 by today.','Class list, 2 hours ago']}),
    kLoop([{id:'a',label:'Prepare',sub:'6 questions answered',state:'done'},{id:'b',label:'What\u2019s next',sub:'Write to five offices',state:'done'},{id:'c',label:'Act',sub:'Growth is on it',state:'now'},{id:'d',label:'Look back',sub:'Nothing judged yet'}],noop),
    kBars([420,0,380,610,905,300,540].map((n,i)=>({label:'Mon Tue Wed Thu Fri Sat Sun'.split(' ')[i],n,words:'Mon Tue Wed Thu Fri Sat Sun'.split(' ')[i]+': '+n+' steps'})),{say:'Point at a day to read it.'}),
    kAmounts([['A friend told them',42],['The window',23],['An ad',8]].map(([label,n])=>({label,n,words:n+'%'})),{title:'How people heard of the classes'}),
    kDays([{title:'Today',sub:'Two things',kids:[kLog([{when:'14:20',lead:kMark('k_book','#6d5bd0','sm'),text:'Learned that Dana reorders in June.',more:['From a chat.']},{when:'09:05',lead:kMark('image','#0284c7','sm'),text:'Made a picture of the shelf.'}])]},
      {title:'Yesterday',sub:'One thing',kids:[kLog([{when:'18:40',lead:kMark('k_flag','#16a34a','sm'),text:'The weekly report ran.'}])]}]),
    kLog([{when:'2 h ago',text:'Dropped the paid ad.',more:['Why: the last one brought nobody.']},{when:'yesterday',text:'You changed it: weekday evenings only.',tone:'you'}]),
    kSec({title:'A flow',sub:'What happens, top to bottom. A part you can press opens beside it.'},kFlow([
      {title:'Starts',lines:['every weekday at 08:00'],state:'done'},
      {title:'What it is told',lines:['Read the page and say what changed.'],on:noop,selected:true,state:'now'},
      {title:'Delivers',lines:['to your Brief']}])),
    kDayBars({label:'Decisions a day',parts:['Allowed','Asked you','Refused'],days:[['Mon',9,1,0],['Tue',14,2,1],['Wed',6,0,0],['Thu',18,3,4],['Fri',11,1,0]].map(([label,...n])=>({label,n}))}),
    kSplit('1fr',kGate([{title:'Is it stopped?',sub:'Somebody pressed pause.',state:'done'},{title:'Your rules',sub:'What you allowed or refused.',state:'now',tone:'ok',side:'Allowed'},{title:'Anything else',sub:'You\u2019re asked.',state:'off'}]),
      kReach({label:'Who reaches what',value:'a',on:noop,left:[{id:'a',label:'Researcher',icon:'agent',n:3},{id:'b',label:'Habit tracker',icon:'grid',n:2}],right:[{id:'x',label:'Files',icon:'folder',n:2},{id:'y',label:'Web',icon:'globe',n:3}],
        links:[{a:'a',b:'x',n:1,tone:'allow'},{a:'a',b:'y',n:2,tone:'deny'},{a:'b',b:'x',n:1,tone:'allow'},{a:'b',b:'y',n:1,tone:'allow'}]})),
    kSplit('1fr',
      kSec({title:'A list'},kList([
        kRow({lead:kMark('k_puzzle','#16a34a','sm'),title:'Supabase',sub:'The database and sign-in',meta:[kChip('Connected · 2 tools','ok')]}),
        kRow({lead:kMark('k_puzzle','#d97706','sm'),title:'Netlify',sub:'Putting the site online',meta:[kBtn('Set up',noop,{size:'sm'})]}),
        kRow({lead:kMark('bell','#d97706','sm'),title:'Invite last month\u2019s visitors',sub:'Ready to send',meta:[kChip('Waiting for your yes','warn')],on:noop,acts:[kBtn('Read it',noop,{size:'sm'}),kBtn('Yes, do it',noop,{kind:'primary',size:'sm'})]}),
        kRow({lead:kMark('zap','#6d5bd0','sm',true),title:'Weekly report',sub:'Reading last week\u2019s orders',on:noop})])),
      kSec({title:'Notes and steps'},kNote('Something worth knowing.'),kNote('It worked.','ok'),kNote('This needs you.','warn'),
        kCard({sunk:true},kSteps([{label:'Start the repository',state:'done'},{label:'Make the company',state:'now'},{label:'Push the first commit'}])))),
    kFold('More about this',{},kText('What most people never need, one tap away.')),
    kEmpty({icon:'k_book',title:'Nothing here yet',body:'An empty place says what fills it, with the one action that does.',action:kBtn('Add the first one',noop,{kind:'primary'})})));
}

/* a thing being made, as its parts: each {name, does, state: todo|doing|done|stuck, who, file}. What's
   finished is solid, what's being made now is lit, what's still to come is an outline. The state is
   always said in words too */
function kPlan(parts){
  const l=kEl('ol','k-plan'),say={todo:'To come',doing:'Being made now',done:'Done',stuck:'Stuck'};
  parts.forEach((p,i)=>{
    const s=say[p.state]?p.state:'todo',li=kEl('li','k-part '+s),n=kEl('span','k-part-n');
    if(s==='done')n.append(kIc('check'));else if(s==='stuck')n.append(kIc('k_alert'));else n.textContent=String(i+1);
    const t=kEl('div','k-part-t');t.append(kEl('b','',p.name));
    if(p.does)t.append(kEl('span','',p.does));
    const f=kEl('div','k-part-f',[say[s],p.who&&p.who!=='you'?'by '+p.who:'',s==='done'&&p.file?p.file.split('/').pop():''].filter(Boolean).join(' · '));
    li.append(n,t,f);l.append(li)});
  return l;
}
/* a short plan in a card: who does each step is said when it's the person */
function kTodo(steps){
  const l=kEl('ol','k-todo');
  steps.forEach(s=>{const li=kEl('li'),t=kEl('span','',s.what);if(s.who==='you')t.append(' ',kChip('You','acc'));li.append(t);l.append(li)});
  return l;
}
/* something that goes round and round, as its parts: each {id, label, sub, state: done|now|''}. The one it's
   at is lit and says so; pressing a part opens what it did there. Where there is little room every part keeps
   its name, and one line under them says how it stands with the lit one */
function kLoop(parts,on){
  const l=kEl('ol','k-loop');l.setAttribute('aria-label','Where it is');
  parts.forEach((p,i)=>{
    const li=kEl('li'),b=kEl('button','k-lp'+(p.state?' '+p.state:'')),n=kEl('span','k-lp-n');b.type='button';
    if(p.state==='done')n.append(kIc('check'));else n.textContent=String(i+1);
    const t=kEl('span','k-lp-t');t.append(kEl('b','',p.label),kEl('span','',p.sub));
    if(p.state==='now')b.setAttribute('aria-current','step');
    b.append(n,t);b.onclick=()=>on(p.id);b.dataset.part=p.id;li.append(b);l.append(li)});
  const at=parts.find(p=>p.state==='now');
  return kKids(kEl('div','k-loop-w'),[l,at?kEl('p','k-loop-at',at.label+': '+at.sub):null]);
}
/* one thing waiting for the person: what it is, a line about it, and the answers beside it */
function kAsk(o,acts){
  const a=kEl('div','k-ask'+(o.tall?' tall':'')),t=kEl('div','k-ask-t');t.append(kEl('b','',o.title));if(o.sub)t.append(kEl('span','',o.sub));
  a.append(t,kKids(kEl('div','k-bar'),acts));return a;
}
/* how long something has been going, counted on the page: "2 min 10 s" */
function kLasts(s){s=Math.max(0,Math.floor(s));return s<60?s+' s':s<3600?Math.floor(s/60)+' min '+(s%60?s%60+' s':''):s<86400?Math.floor(s/3600)+' h '+Math.floor(s%3600/60)+' min':kCount(Math.floor(s/86400),'day','days')}
function kClock(at,before){const c=kEl('span','k-clock');c.dataset.since=at;c.dataset.before=before||'';kTick(c);tickClocks();return c}
/* one slow tick for every clock on the page, only while there is one: "At it for 0 s" stood still for 18 s */
var K_TICK=0;
function tickClocks(){
  if(K_TICK)return;
  K_TICK=setTimeout(()=>{K_TICK=0;const l=document.querySelectorAll('.k-clock[data-since]');if(!l.length)return;if(!document.hidden)l.forEach(kTick);tickClocks()},1000);
}
function kTick(root){(root.matches&&root.matches('[data-since]')?[root]:root.querySelectorAll('[data-since]')).forEach(c=>{c.textContent=c.dataset.before+kLasts(Date.now()/1000-c.dataset.since)})}
/* What something that works by itself is doing now, said first and large. The tone and the icon say it before the words do:
   `busy` turns, `you` needs the person, `rest` is quiet, `done` is over. `box` is what they answer, inside it. `track` is the
   round it goes through: [{label, state: done|now|''}]. */
function kNow(o){
  const n=kEl('section','k-now '+(o.tone||'rest')+(o.small?' sm':'')),m=kEl('span','k-now-m'),t=kEl('div','k-now-t');n.setAttribute('aria-live','polite');
  m.append(kIc(o.icon||'k_info',26));m.setAttribute('aria-hidden','true');
  if(o.eyebrow)t.append(kEl('div','k-eyebrow',o.eyebrow));
  t.append(kEl(o.small?'h3':'h1','k-title',o.title));if(o.line)t.append(kEl('p','k-now-l',o.line));
  if(o.links)t.append(o.links);                     // the things the line names, as doors to them
  if((o.facts||[]).length)t.append(kKids(kEl('div','k-now-f'),o.facts.map(f=>f instanceof Node?f:kEl('span','',f))));
  if(o.back){const bk=kBtn(o.back.label,o.back.on,{kind:'quiet',icon:'arrowLeft',size:'sm'});bk.classList.add('k-back');n.append(bk)}
  n.append(m,t);if((o.actions||[]).length)n.append(kKids(kEl('div','k-acts'),o.actions));
  // how far it is comes before what it waits for: the gauges are read at a glance, and the answer below them is where the hand goes
  if((o.gauges||[]).length)n.append(kGauges(o.gauges));if(o.box)n.append(kKids(kEl('div','k-now-b'),[o.box]));if(o.held)n.append(o.held);
  if((o.track||[]).length)n.append(kTrack(o.track));
  return n;
}
/* bring one thing on the page into view and mark it for a moment, so a button that says "Answer" shows where */
function kSeek(el){
  if(!el)return false;
  el.scrollIntoView({block:'center',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'});
  el.classList.add('k-seek');setTimeout(()=>el.classList.remove('k-seek'),1800);return true;
}
/* how far it is, in a few small gauges side by side: {label, words, frac, tone: ''|warn|err}. Each says its number in
   words; the bar only shows the share */
function kGauges(list){
  const g=kEl('div','k-gauges');
  list.forEach(m=>{const d=kEl('div','k-gauge '+(m.tone||'')),b=kEl('div','k-gauge-b'),p=Math.round(Math.max(0,Math.min(1,+m.frac||0))*100);
    b.setAttribute('role','progressbar');b.setAttribute('aria-valuenow',p);b.setAttribute('aria-valuemin',0);b.setAttribute('aria-valuemax',100);b.setAttribute('aria-label',m.label+': '+m.words);
    b.style.setProperty('--share',p+'%');b.append(kEl('i'));if(m.id)d.dataset.gauge=m.id;d.append(kEl('span','k-gauge-l',m.label),kEl('b','k-gauge-w',m.words),b);g.append(d)});
  return g;
}
/* what holds it up, each with the way on: rows of {tone: warn|'', words, when: a node or words, btn}. With none, one
   quiet line says so (`clear`), because "nothing is in the way" is worth knowing too. `more` counts what isn't listed */
function kHolds(rows,o){
  o=o||{};const h=kEl('div','k-holds'+(rows.length?'':' none'));
  if(!rows.length){if(!o.clear)return null;h.append(kIc('check',16),kEl('span','',o.clear));return h}
  h.append(kEl('div','k-eyebrow',rows.some(r=>r.tone==='warn')?'Held up by':'Worth knowing'));
  rows.forEach(r=>{const li=kEl('div','k-holds-r '+(r.tone==='warn'?'warn':'quiet')),w=kEl('div','k-holds-w');
    w.append(kEl('span','',r.words));if(r.when){const t=kEl('span','k-holds-t');t.append(r.when);w.append(t)}
    li.append(kIc(r.tone==='warn'?'k_alert':'k_info',18),w);if(r.btn)li.append(r.btn);if(r.id)li.dataset.held=r.id;h.append(li)});
  if(o.more)h.append(kEl('div','k-holds-t','And '+kCount(o.more,'more thing','more things')+'.'));
  return h;
}
function kTrack(parts){
  const l=kEl('ol','k-track');l.setAttribute('aria-label','Where it is');
  parts.forEach(p=>{const li=kEl('li',p.state||'',p.label);if(p.state==='now')li.setAttribute('aria-current','step');l.append(li)});return l;
}
/* a plan as a path of stages: {title, sub, state: done|now|''}. Across on a wide page, down on a narrow one. The one it is
   on says what shows it is done; the ones after it only their name */
function kRoad(stages){
  const l=kEl('ol','k-road');l.setAttribute('aria-label','The plan');
  stages.forEach((s,i)=>{const li=kEl('li',(s.state||'')+(s.busy?' busy':'')+(s.picked?' picked':'')),d=kEl('span','k-road-d'),t=kEl(s.on?'button':'div','k-road-t');
    if(s.on){t.type='button';t.onclick=s.on;t.setAttribute('aria-label',s.label||'Change '+s.title);if(s.picked!==undefined)t.setAttribute('aria-pressed',s.picked?'true':'false')}
    if(s.state==='done')d.append(kIc('check',14));else d.textContent=String(i+1);
    if(s.state==='now'){li.setAttribute('aria-current','step');t.append(kEl('span','k-eyebrow',s.busy||'Now'))}
    t.append(kEl('b','',s.title));if(s.sub)t.append(kEl('span','k-road-s',s.sub));
    li.append(d,t);l.append(li)});
  return l;
}
/* where one thing sits in something larger, top down, each part a door to itself: {eyebrow, title, sub, frac, on, label, here}.
   The last is the page you are on and isn't a door. `frac` (0..1) draws how far that part is. On a narrow page they stack. */
function kThread(parts){
  const n=kEl('nav','k-thread'),l=kEl('ol');n.setAttribute('aria-label','Where this is');
  parts.filter(Boolean).forEach(p=>{const li=kEl('li',p.here?'here':''),t=kEl(p.on&&!p.here?'button':'div','k-thread-t');
    if(p.on&&!p.here){t.type='button';t.onclick=p.on;t.setAttribute('aria-label',p.label||'Open '+p.title)}
    if(p.here)li.setAttribute('aria-current','page');
    if(p.eyebrow)t.append(kEl('span','k-eyebrow',p.eyebrow));
    t.append(kEl('b','',p.title));if(p.sub)t.append(kEl('span','k-thread-s',p.sub));
    if(p.frac!==undefined&&p.frac!==null){const b=kEl('span','k-thread-b');b.setAttribute('role','progressbar');b.setAttribute('aria-valuemin',0);b.setAttribute('aria-valuemax',100);
      const pc=Math.round(Math.max(0,Math.min(1,+p.frac||0))*100);b.setAttribute('aria-valuenow',pc);b.setAttribute('aria-label',p.sub||p.title);b.style.setProperty('--share',pc+'%');b.append(kEl('i'));t.append(b)}
    li.append(t);l.append(li)});
  n.append(l);return n;
}
/* the steps of a piece of work as it happens, oldest first (`newest` turns it round, for one being watched): {face, who, what, detail, came, state: going|ok|bad|wait|todo, since, took}.
   Only the last few show; the ones before are one tap away */
function kTrail(rows,o){
  o=o||{};const l=kEl('ol','k-trail'),keep=o.keep||8,older=rows.length>keep?rows.slice(0,-keep):[];
  const line=r=>{const li=kEl('li',r.state||'ok'),d=kEl('span','k-trail-d'),t=kEl('div','k-trail-t'),h=kEl('div','k-trail-h');
    if(r.state==='bad'||r.state==='wait')d.append(kIc(r.state==='bad'?'x':'k_alert',12));else if(!['going','todo'].includes(r.state))d.append(kIc('check',12));
    h.append(kEl('b','',r.what));if(r.who)h.append(kEl('span','',r.who));
    if(r.detail)t.append(h,r.detail instanceof Node?kKids(kEl('div','k-trail-s'),[r.detail]):kEl('div','k-trail-s',r.detail));else t.append(h);
    if(r.came)t.append(kEl('div','k-trail-c',r.came));
    li.append(d,t,r.since?kClock(r.since):kEl('span','k-clock',r.took||''));return li};
  const before=()=>{if(!older.length)return;const li=kEl('li','k-trail-more');li.append(kFold(kCount(older.length,'earlier step','earlier steps'),{},kKids(kEl('ol','k-trail'),older.map(line))));l.append(li)};
  if(o.newest){rows.slice(-keep).reverse().forEach(r=>l.append(line(r)));before()}
  else{before();rows.slice(-keep).forEach(r=>l.append(line(r)))}
  return l;
}
/* what somebody has been thinking, look by look, newest first: {when, title, chip, parts:[[label, words]], opts:[{title, why, on}], more: a node, open} */
function kThoughts(items){
  const l=kEl('ol','k-think');
  items.forEach(x=>{const li=kEl('li'),b=kEl('div','k-think-b');
    (x.parts||[]).filter(p=>p[1]).forEach(([k,v])=>{const p=kEl('p','k-think-p');p.append(kEl('span','',k),document.createTextNode(v));b.append(p)});
    if(x.more)b.append(x.more);
    if((x.opts||[]).length){const u=kEl('ul','k-think-o');x.opts.forEach(o=>{const i=kEl('li',o.on?'on':'');i.append(kEl('b','',o.title));if(o.why)i.append(kEl('span','',o.why));u.append(i)});
      b.insertBefore(u,b.children[x.saw?1:0]||null)}
    const h=kEl('div','k-think-h');h.append(kEl('b','',x.title));if(x.chip)h.append(x.chip);
    li.append(kEl('span','k-think-w',x.when));
    if(b.childNodes.length){const d=kEl('details'),s=kEl('summary');s.append(h);d.append(s,b);d.open=!!x.open;d.ontoggle=()=>{if(x.onOpen)x.onOpen(d.open)};li.append(d)}else li.append(h);
    l.append(li)});
  return l;
}
/* a question and its answer, over and over, oldest first, with a place to ask the next one */
function kTalk(turns,waiting){
  const t=kEl('div','k-talk');t.setAttribute('aria-live','polite');
  turns.forEach(x=>{t.append(kEl('div','k-talk-q',x.q));if(x.a)t.append(kWords(x.a,true))});
  if(waiting)t.append(kEl('div','k-talk-q',waiting),kEl('div','k-talk-w','Reading its record\u2026'));
  requestAnimationFrame(()=>{t.scrollTop=t.scrollHeight});return t;
}
/* a card another part of Bento draws, in a place on this page (an approval: every face shows the same one) */
function kHold(node){const h=kEl('div','k-hold');h.append(node);return h}
/* what happened, newest first: {when, text, tone, more}. A row with `more` opens; `more` may be a function,
   asked for what is under the line the first time it is opened. `lead` is a face or a small mark before the
   words, `pic` a picture of what was made, `open`/`onOpen` for a list that is drawn again while it is read */
function kLog(rows){
  const l=kEl('ol','k-log');
  rows.forEach(r=>{const li=kEl('li',(r.tone||'')+(r.lead?' lead':''));li.append(kEl('span','k-log-w',r.when));
    if(r.lead)li.append(r.lead);
    const late=typeof r.more==='function';let d;
    if(late||(r.more||[]).length){
      d=kEl('details');d.append(kEl('summary','',r.text));
      const fill=()=>{if(!d.fill){d.fill=1;d.append(kLines([].concat(late?r.more():r.more)))}};
      if(!late||r.open)fill();
      if(r.open)d.open=true;
      d.ontoggle=()=>{if(d.open)fill();if(r.onOpen)r.onOpen(d.open)};
    }else d=kEl('div','',r.text);
    if(r.act)d.append(r.act);
    if(r.pic){const p=kEl('div','k-pic');p.append(r.pic);d=kKids(kEl('div'),[d,p])}
    li.append(d);l.append(li)});
  return l;
}
/* a number on its way somewhere: how it stands in large type, and beside it what was expected (a
   band) against what happened (the line). `band` is [{at,low,high}], `points` [{at,n}], times in
   seconds. Drawn at its real size and again when that changes, so its words are never scaled. The
   same numbers are one tap away as a list. */
function kCourse(o){
  const w=kEl('div','k-course'),t=kEl('div','k-course-n'),pic=kEl('div','k-course-p'),pts=o.points||[],band=o.band||[];
  const f=x=>(Math.round(x*100)/100).toLocaleString();
  t.append(kEl('b','',o.n==null?'\u2013':f(o.n)));(o.words||[]).filter(Boolean).forEach(x=>t.append(kEl('span','',x)));
  w.append(t);
  if(o.to==null||(pts.length<2&&!band.length))return w;
  const ns='http://www.w3.org/2000/svg',el=(n,a,x)=>{const e=document.createElementNS(ns,n);Object.entries(a).forEach(([k,v])=>e.setAttribute(k,v));if(x!==undefined)e.textContent=x;return e};
  const day=s=>new Date(s*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'}),read=kEl('div','k-course-r');
  const draw=()=>{
    const W=pic.clientWidth,H=160;if(W<80)return;
    const t0=o.start,t1=band.length?band[band.length-1].at:Math.max(o.now,...pts.map(p=>p.at)),all=[o.to,...pts.map(p=>p.n),...band.flatMap(b=>[b.low,b.high])];
    if(o.from!=null)all.push(o.from);
    let lo=Math.min(...all),hi=Math.max(...all);if(lo===hi)hi=lo+1;
    const R=64,T=16,B=28,x=s=>2+(W-R-4)*Math.max(0,Math.min(1,(s-t0)/Math.max(1,t1-t0))),y=n=>H-B-(H-T-B)*(n-lo)/(hi-lo);
    const s=el('svg',{width:W,height:H,viewBox:`0 0 ${W} ${H}`,role:'img','aria-label':`${f(o.n==null?0:o.n)} of ${f(o.to)} ${o.unit||''}`});
    s.append(el('line',{x1:0,x2:W-R,y1:H-B+6,y2:H-B+6,class:'ax'}));
    if(band.length)s.append(el('path',{d:'M'+band.map(b=>x(b.at)+','+y(b.high)).join('L')+'L'+band.slice().reverse().map(b=>x(b.at)+','+y(b.low)).join('L')+'Z',class:'band'}));
    s.append(el('line',{x1:0,x2:W-R,y1:y(o.to),y2:y(o.to),class:'goal'}),el('text',{x:W-R+8,y:y(o.to)+4},'Goal '+f(o.to)));
    s.append(el('text',{x:0,y:H-4},day(t0)),el('text',{x:W-R,y:H-4,'text-anchor':'end'},o.end||day(t1)));
    if(pts.length){
      const last=pts[pts.length-1],px=x(last.at),py=y(last.n);
      s.append(el('path',{d:'M'+pts.map(p=>x(p.at)+','+y(p.n)).join('L'),class:'line'}),el('circle',{cx:px,cy:py,r:5,class:'dot'}));
      // its label goes where the line isn't: under the point, or over it when that would leave the drawing
      const under=py+20<H-B,right=px+70<W-R;
      s.append(el('text',{x:right?px+10:px-10,y:under?py+18:py-12,'text-anchor':right?'start':'end',class:'now'},'Now '+f(last.n)));
      const cur=el('line',{y1:T,y2:H-B+6,class:'cur',visibility:'hidden'});s.append(cur);
      s.addEventListener('pointermove',e=>{const at=e.clientX-s.getBoundingClientRect().left,p=pts.reduce((a,b)=>Math.abs(x(b.at)-at)<Math.abs(x(a.at)-at)?b:a);
        cur.setAttribute('x1',x(p.at));cur.setAttribute('x2',x(p.at));cur.setAttribute('visibility','visible');
        const b=band.reduce((a,c)=>!a||Math.abs(c.at-p.at)<Math.abs(a.at-p.at)?c:a,null);read.textContent=day(p.at)+': '+f(p.n)+(b?'. Expected '+f(Math.floor(b.low))+' to '+f(Math.ceil(b.high)):'')});
      s.addEventListener('pointerleave',()=>{cur.setAttribute('visibility','hidden');read.textContent=still});
    }
    pic.replaceChildren(s);
  };
  const still=band.length?'The band is what it expected. The line is what happened.':'';read.textContent=still;
  const box=kEl('div','k-course-b');
  box.append(pic,kKids(kEl('div','k-course-u'),[read,kFold('The numbers',{},kLines(pts.slice(-30).reverse().map(p=>day(p.at)+': '+f(p.n)+' '+(o.unit||''))))]));w.append(box);
  if(typeof ResizeObserver==='function'){const ro=new ResizeObserver(()=>{if(pic.isConnected)draw();else ro.disconnect()});ro.observe(pic)}
  requestAnimationFrame(draw);return w;
}
/* a room that holds a picture on one side and words on the other; one under the other when it's narrow */
function kStage(pic,...side){const g=kEl('div','k-stage'),s=kEl('div','k-stack');kKids(s,side);if(pic)g.append(pic);else g.className='k-stage alone';g.append(s);return g}
