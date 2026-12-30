/* ================= the Goals scene: what you're after, as a bento box =================
   Asked for as "Goal can be the scene and it shows that, which will be different to Town". The Town shows your
   agents at work. This shows what the work is for: a lacquer box seen from above, a compartment for each goal
   and mission, and in it the count of how far you are (goalbox.py decides, assets/stage/box.js draws). Press a
   compartment and you go inside it, to the next step and what comes after.

   Six rules:
   - The words are this page's, over the picture, and never wait for it: with no picture yet, or none at all, the
     same compartments stand in plain colours with the same counts.
   - Every button is one that was there already (goalStep, briefAct, goalOpen, pursuitOpen, workOpen). Nothing new
     can be done from here, and nothing starts by itself.
   - Drawn live on a graphics card, in the Stage's locked frame; the finished pictures anywhere else (bigLevel).
     Live or not it is a still: it is drawn until it is fine and then costs nothing until a number changes.
   - A picture is only put under words it belongs to: the same compartments in the same places.
   - It says what Home says from Home's own answers (HOME, GOALS, /api/box); there is no second list.
   - Text nodes only: a goal, a step and a letter are somebody's words.

   GUI and SUI: this, in the desktop layer under every window. The phone: gbPhone, on its Home. TUI:
   `bento goals box`. State is `var`: Home and the scene switch call in before this file has run. */
var GB=GB||{on:false,el:null,d:null,at:'',seq:0,frame:null,next:null,spots:{},sig:'',live:false,night:null,one:null,t:0,mail:0,ph:null};
var GB_THINGS={stones:'Stepping stones',parcels:'Parcels',bowls:'Bowls',pages:'Pages',books:'Books',coins:'Coins',plants:'Plants',blocks:'Wooden blocks',letters:'Letters'};

function gbEl(tag,cls,text,...kids){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null&&text!=='')e.textContent=text;e.append(...kids.filter(Boolean));return e}
function gbBtn(text,on,cls){const b=gbEl('button','gb-b '+(cls||''),text);b.type='button';b.onclick=e=>{e.stopPropagation();on(b)};return b}
/* a dark desktop is always lamplit; a light one is from evening to morning */
function gbNight(){const h=new Date().getHours();return document.documentElement.dataset.theme!=='light'||h>=19||h<6}
function gbLive(){return !(typeof remoteClient==='function'&&remoteClient())&&typeof bigLevel==='function'&&bigLevel()!=='light'}

function gbStart(){
  if(GB.on)return;
  const desk=document.getElementById('desktop'),home=document.getElementById('home');if(!desk)return;
  GB.on=true;let el=document.getElementById('goalscene');
  if(!el){el=gbEl('div','gb');el.id='goalscene';el.setAttribute('role','region');el.setAttribute('aria-label','Your goals');desk.insertBefore(el,home?home.nextSibling:null)}
  GB.el=el;el.hidden=false;
  if(!el.firstChild)el.append(gbEl('div','gb-pics'),gbEl('div','gb-plain'),gbEl('div','gb-words'),gbEl('div','gb-foot'));
  GB.night=gbNight();gbLoad();
  if(!GB.bound){GB.bound=true;
    addEventListener('resize',()=>{clearTimeout(GB.rt);GB.rt=setTimeout(()=>{if(GB.on)gbDraw(true)},220)});
    addEventListener('keydown',e=>{if(e.key==='Escape'&&GB.on&&GB.at&&!document.body.classList.contains('has-win')&&!document.querySelector('.dlg-scrim,.k-scrim')){e.preventDefault();gbBack()}});
  }
}
function gbStop(){
  if(!GB.on)return;
  GB.on=false;GB.at='';gbFrameDrop();document.body.classList.remove('gb-inside');
  if(GB.el){GB.el.hidden=true;const p=GB.el.querySelector('.gb-in');if(p)p.remove()}
}
/* something Home shows changed: the box may stand differently */
function gbNews(ms){
  if(!GB.on&&!GB.ph&&!gbPics().length)return;
  clearTimeout(GB.t);GB.t=setTimeout(()=>{gbLoad();if(GB.at)gbInside(true)},ms||700);
}
async function gbAsk(shape){
  const r=await fetch('/api/box?shape='+shape+'&night='+gbNight());if(!r.ok)throw new Error(r.status);return r.json();
}
async function gbLoad(){
  if(GB.on){
    const seq=++GB.seq;let d;try{d=await gbAsk('wide')}catch(e){return}
    if(seq!==GB.seq||!GB.on)return;
    const same=GB.d&&JSON.stringify(GB.d.cells.map(c=>[c.ref,c.wide]))===JSON.stringify(d.cells.map(c=>[c.ref,c.wide]));
    const night=gbNight(),turned=night!==GB.night;GB.night=night;
    if(!same){GB.spots={};if(GB.at&&!d.cells.some(c=>c.ref===GB.at))gbBack()}
    GB.d=d;gbDraw(turned||!same);
  }
  if(GB.ph)gbPhoneLoad();
  if(gbPics().length)gbPicLoad();
}

/* ---- the room the box has, between the menu bar and the ask bar ---- */
function gbPad(){
  const mb=document.getElementById('menubar'),bar=document.getElementById('omnibar'),H=GB.el.clientHeight,W=GB.el.clientWidth;
  const top=(mb?mb.getBoundingClientRect().bottom:28)+18,b=bar&&!document.body.classList.contains('has-win')?bar.getBoundingClientRect().top:H-140;
  const low=Math.max(130,Math.min(H*.42,H-b+70));
  return GB.at?[Math.round(top),0,Math.round(low*.5),Math.min(500,Math.round(W*.42))]:[Math.round(top),30,Math.round(low),30];
}

/* ---- the picture: live, finished or plain ---- */
function gbDraw(fresh){
  const el=GB.el,d=GB.d;if(!el||!d||!GB.on)return;
  el.classList.toggle('night',!!GB.night);
  if(gbLive()&&!GB.failed){
    const key=d.sig+GB.night;
    if(GB.sig!==key||!GB.frame&&!GB.next)gbFrame(key);
    else if(fresh)gbPost({pad:gbPad()});
  }else{gbFrameDrop();gbStill()}
  gbWords();gbFoot();
}
function gbPost(m){const f=GB.frame||GB.next;if(f&&f.contentWindow)f.contentWindow.postMessage(m,'*')}
function gbFrameDrop(){for(const k of ['frame','next'])if(GB[k]){GB[k].remove();GB[k]=null}GB.live=false;GB.sig=''}
function gbFrame(key){
  GB.sig=key;if(GB.next)GB.next.remove();
  const f=GB.next=document.createElement('iframe');f.className='gb-frame';f.setAttribute('sandbox','allow-scripts');f.referrerPolicy='no-referrer';f.title='Your goals';f.tabIndex=-1;f.setAttribute('aria-hidden','true');
  f.src='/api/box/page?night='+GB.night+'&level='+bigLevel()+'&pad='+gbPad().join(',')+'&v='+GB.d.sig;GB.el.querySelector('.gb-pics').append(f);
}
addEventListener('message',e=>{
  const m=e.data,f=GB.next&&e.source===GB.next.contentWindow?GB.next:GB.frame&&e.source===GB.frame.contentWindow?GB.frame:null;
  if(!f||!m||typeof m!=='object'||m.big!==1)return;
  if(m.failed||Array.isArray(m.errors)&&m.errors.length){
    GB.failed=true;if(typeof pageReport==='function')pageReport('goals scene',String(m.failed||m.errors[0]).slice(0,200));gbFrameDrop();return gbDraw()}
  if(m.ready&&GB.at)f.contentWindow.postMessage({pad:gbPad(),shot:GB.at},'*');
  if(m.spots&&typeof m.spots==='object'){
    if(f===GB.next){if(GB.frame)GB.frame.remove();GB.frame=f;GB.next=null}
    f.classList.add('on');GB.live=true;GB.el.classList.add('drawn');
    if(m.shot==='box'){GB.spots=gbSpots(m.spots);gbWords()}
  }
});
function gbSpots(raw){const out={};for(const k in raw){const s=raw[k],n=v=>Math.max(-2,Math.min(3,+v||0));out[k]={x:n(s.x),y:n(s.y),w:n(s.w),h:n(s.h),l:n(s.l),r:n(s.r),ink:s.ink==='light'?'light':'dark'}}return out}
/* a finished picture is laid so its box fills the room, over a soft copy of itself */
function gbFit(p,W,H,pad){
  const s=Object.values(p.spots||{});if(!s.length)return null;const [iw,ih]=p.size;
  const a=Math.min(...s.map(q=>q.x))*iw,b=Math.max(...s.map(q=>q.x+q.w))*iw,c=Math.min(...s.map(q=>q.y))*ih,d=Math.max(...s.map(q=>q.y+q.h))*ih,m=(b-a)*.022;
  const k=Math.min((W-pad[1]-pad[3])/(b-a+2*m),(H-pad[0]-pad[2])/(d-c+2*m));
  const x=(pad[3]+W-pad[1])/2-(a+b)/2*k,y=(pad[0]+H-pad[2])/2-(c+d)/2*k,spots={};
  for(const r in p.spots){const q=p.spots[r];spots[r]={x:(x+q.x*iw*k)/W,y:(y+q.y*ih*k)/H,w:q.w*iw*k/W,h:q.h*ih*k/H,l:(q.l||0)*iw*k/W,r:(q.r||0)*iw*k/W,ink:q.ink}}
  return {x,y,w:iw*k,h:ih*k,spots};
}
function gbStillUrl(d,shape,shot){return '/api/box/still/'+d.sig+'/'+shape+'/'+(GB.night?'night':'day')+(shot?'?shot='+encodeURIComponent(shot):'')}
function gbStill(){
  const d=GB.d,p=d.picture||{},box=GB.el.querySelector('.gb-pics');
  if(!p.whole&&!p.busy&&!p.cant&&!p.failed)gbWant('wide');
  if(!p.ready){
    if(!Object.keys(GB.spots).length){box.textContent='';GB.el.classList.remove('drawn')}
    return;
  }
  const inside=GB.at&&(p.shots||[]).includes(GB.at),src=gbStillUrl(d,'wide',inside?GB.at:''),W=GB.el.clientWidth,H=GB.el.clientHeight,pad=gbPad(),fit=gbFit(p,W,H,GB.at?[pad[0],30,pad[2]*2,30]:pad);if(!fit)return;
  let im=box.querySelector('img.now');
  if(!im||im.dataset.src!==src){
    const n=gbEl('img','gb-img');n.alt='';n.dataset.src=src;n.onload=()=>{box.querySelectorAll('img').forEach(o=>{if(o!==n)o.remove()});const s=gbEl('img','gb-soft');s.alt='';s.src=src;box.prepend(s);n.classList.add('now');GB.el.classList.add('drawn')};n.src=src;box.append(n);im=n}
  if(inside){const k=Math.max((W-pad[3])/p.size[0],H/p.size[1]);Object.assign(im.style,{width:p.size[0]*k+'px',height:p.size[1]*k+'px',left:pad[3]+(W-pad[3]-p.size[0]*k)/2+'px',top:(H-p.size[1]*k)/2+'px',transform:''})}
  else{
    Object.assign(im.style,{width:fit.w+'px',height:fit.h+'px',left:fit.x+'px',top:fit.y+'px'});
    const q=GB.at&&fit.spots[GB.at];            // the picture from inside isn't there yet: go closer in this one
    if(q){const k=Math.min(3.2,(W-pad[3])/(q.w*W)*.96,H/(q.h*H)*.96);im.style.transformOrigin='0 0';im.style.transform=`translate(${(W+pad[3])/2-((q.x+q.w/2)*W-fit.x)*k-fit.x}px,${H/2-((q.y+q.h/2)*H-fit.y)*k-fit.y}px) scale(${k})`}else im.style.transform='';
  }
  GB.spots=fit.spots;
}
async function gbWant(shape){
  if(GB.asked===GB.d?.sig+shape+GB.night)return;GB.asked=GB.d?.sig+shape+GB.night;
  try{await fetch('/api/box/draw',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape,night:GB.night})})}catch(e){}
}

/* ---- the words over it ---- */
function gbPlace(){                    // where each compartment is, in pixels: on the picture, or where the plain box puts it
  const W=GB.el.clientWidth,H=GB.el.clientHeight,out={};
  if(GB.d.cells.every(c=>GB.spots[c.ref])){for(const c of GB.d.cells){const s=GB.spots[c.ref];out[c.ref]={x:s.x*W,y:s.y*H,w:s.w*W,h:s.h*H,l:(s.l||0)*W,r:(s.r||0)*W,ink:s.ink}}return {at:out,plain:false}}
  const p=gbPad(),w=Math.min(W-p[1]-p[3],(H-p[0]-p[2])*1.75),h=H-p[0]-p[2],x0=(W-w)/2;
  for(const c of GB.d.cells){const [a,b,q,e]=c.wide;out[c.ref]={x:x0+a*w,y:p[0]+q*h,w:(b-a)*w,h:(e-q)*h,ink:gbInk(c)}}
  return {at:out,plain:true,box:{x:x0,y:p[0],w,h}};
}
function gbInk(c){return ['letters','pages','coins'].includes(c.thing)?'light':'dark'}
function gbWords(){
  const el=GB.el,box=el&&el.querySelector('.gb-words');if(!box||!GB.d)return;
  const {at,plain,box:tray}=gbPlace(),all=Object.values(at),wide=Math.max(...all.map(q=>q.x+q.w))-Math.min(...all.map(q=>q.x));
  el.style.setProperty('--gk',Math.max(.76,Math.min(1.35,wide/1230)).toFixed(3));
  gbPlain(plain?tray:null,at);
  if(box.contains(document.activeElement)&&document.activeElement.tagName==='INPUT')return;
  const had=document.activeElement&&box.contains(document.activeElement)?document.activeElement.dataset.go:'';
  box.replaceChildren(...GB.d.cells.map((c,i)=>gbCell(c,at[c.ref],i)));gbTrim(box);
  if(had){const b=[...box.querySelectorAll('[data-go]')].find(x=>x.dataset.go===had);if(b)b.focus({preventScroll:true})}
}
/* a point that takes two lines has said enough: what is under it gives way */
function gbTrim(box){box.querySelectorAll('.gb-c').forEach(e=>{const p=e.querySelector('.gb-p'),s=e.querySelector('.gb-s');if(p&&s&&p.offsetHeight>parseFloat(getComputedStyle(p).lineHeight)*1.7)s.hidden=true})}
function gbCell(c,q,i){
  const e=gbEl('div','gb-c '+q.ink+(i===0?' first':'')+(q.w<200?' slim':'')+(c.kind==='new'?' new':''));e.dataset.cell=c.ref;Object.assign(e.style,{left:q.x+'px',top:q.y+'px',width:q.w+'px',height:q.h+'px'});e.style.setProperty('--l',Math.max(0,q.l||0)+'px');e.style.setProperty('--r',Math.max(0,q.r||0)+'px');   // the box narrows away from you
  if(c.kind==='new'){
    const f=gbEl('form','gb-new'),inp=gbEl('input');inp.placeholder='I want to…';inp.setAttribute('aria-label','What you want to reach');const b=gbEl('button','gb-b red','Plan it');b.type='submit';
    f.onsubmit=ev=>{ev.preventDefault();const v=inp.value.trim();if(v.length<4)return inp.focus();goalStartNew(v);goalMakeDraft()};f.append(inp,b);
    e.append(gbEl('h2','gb-p',c.point),gbEl('p','gb-s',c.sub),f);return e}
  const go=gbEl('button','gb-go');go.type='button';go.dataset.go=c.ref;go.setAttribute('aria-label',c.name+'. '+c.point+' '+c.sub+' '+c.each);go.onclick=()=>gbOpen(c.ref);
  e.append(go,gbEl('div','gb-n',c.name),gbEl('h2','gb-p',c.point));
  if(c.sub||c.each)e.append(gbEl('p','gb-s'+(c.tone==='warn'?' warn':''),[c.sub,c.each].filter(Boolean).join(' ')));
  if(c.step)e.append(gbStepBar(c));
  return e;
}
/* the taps that answer a step, the same ones as in Goals */
function gbStepBar(c){
  const s=c.step,bar=gbEl('div','gb-bar');
  if(s.kind==='checkpoint')bar.append(gbBtn('Yes',()=>goalStep(c.id,s.id,{action:'answer',note:'Yes'})),gbBtn('Not yet',()=>goalStep(c.id,s.id,{action:'answer',note:'Not yet'}),'quiet'));
  else bar.append(gbBtn('I did it',()=>goalStep(c.id,s.id,{action:'done'})),gbBtn('Not today',()=>goalStep(c.id,s.id,{action:'move'}),'quiet'));
  return bar;
}
/* the count in plain dots, as large as they fit under the words. A letter that waits is there, so it is never an empty outline */
function gbMarks(c,w,h,head,most){
  const m=gbEl('div','gb-pm'),W=w-32,H=h-head-16,wide=most&&c.thing==='letters'?1.5:1;let d=most||20;
  while(d>4&&Math.ceil(c.of/Math.max(1,Math.floor((W+d*.45)/(d*(wide+.45)))))*d*1.45>H)d-=.5;
  m.style.setProperty('--d',d+'px');for(let k=0;k<c.of;k++)m.append(gbEl('i',k<c.marks||c.kind==='mail'?'on':''));return m;
}
/* with no picture: the same box in plain colours, counted the same */
function gbPlain(tray,at){
  const box=GB.el.querySelector('.gb-plain');box.hidden=!tray;if(!tray){box.textContent='';return}
  Object.assign(box.style,{left:tray.x+'px',top:tray.y+'px',width:tray.w+'px',height:tray.h+'px'});
  box.replaceChildren(...GB.d.cells.map(c=>{const q=at[c.ref],e=gbEl('div','gb-pc t-'+c.thing);Object.assign(e.style,{left:q.x-tray.x+'px',top:q.y-tray.y+'px',width:q.w+'px',height:q.h+'px'});
    e.append(gbMarks(c,q.w,q.h,c.step?150:86));return e}));
}
/* one quiet line under the box: what was finished, else the next thing, and the rest of the goals */
function gbFoot(){
  const f=GB.el.querySelector('.gb-foot'),h=(typeof HOME!=='undefined'&&HOME&&HOME.d)||{},w=(h.finished||[])[0],n=(h.next||[])[0],kids=[];
  if(w)kids.push(gbEl('span','',(w.ok===false?'Stopped: ':'Ready: ')+w.title),gbBtn(w.ok===false?'See why':'Open it',()=>{workSeen(w);if(w.ok!==false&&w.app_id)openApp('ua_'+w.app_id);else workOpen(w.id)},'quiet line'));
  else if(n)kids.push(gbEl('span','','Next: '+n.title),gbBtn(n.button||'Start',()=>nextGo(n),'quiet line'),gbBtn('Not now',()=>nextAway(n,'later'),'quiet'));
  const more=GB.d.more,r=gbEl('div','gb-r');if(more)r.append(gbBtn('and '+more+' more',()=>{openApp('goals');goalBack()},'quiet line'));
  // the box is the open company's: what stands in the others is named, and one press goes there
  (GB.d.elsewhere||[]).slice(0,2).forEach(o=>r.append(gbBtn(o.n+' in '+o.name,()=>coOpenNamed(o.name),'quiet line')));
  if(GB.d.cells.some(c=>c.kind==='goal'||c.kind==='mission'))r.append(gbBtn('New goal',()=>goalStartNew(),'quiet line'));
  f.replaceChildren(gbEl('div','gb-l','',...kids),r);
}

/* ---- inside a compartment ---- */
function gbOpen(ref){
  const c=GB.d.cells.find(x=>x.ref===ref);if(!c)return;
  if(c.kind==='work')return workOpen(c.id);
  GB.at=ref;GB.one=null;GB.mail=0;document.body.classList.add('gb-inside');gbPost({pad:gbPad(),shot:ref});if(!GB.live)gbStill();gbInside();
}
function gbBack(){
  const was=GB.at;GB.at='';document.body.classList.remove('gb-inside');const p=GB.el.querySelector('.gb-in');if(p){p.classList.add('off');setTimeout(()=>p.remove(),360)}
  gbPost({pad:gbPad(),shot:'box'});if(!GB.live)gbStill();gbWords();
  const b=[...GB.el.querySelectorAll('[data-go]')].find(x=>x.dataset.go===was);if(b)b.focus({preventScroll:true});
}
async function gbInside(again){
  const c=GB.d.cells.find(x=>x.ref===GB.at);if(!c)return;
  const ref=GB.at;let p=GB.el.querySelector('.gb-in:not(.off)');
  if(!p){p=gbEl('section','gb-in');p.setAttribute('aria-label',c.name);GB.el.append(p)}
  if(again&&p.contains(document.activeElement)&&/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName))return;   // somebody is answering
  if(!again)gbPanel(p,c,null);
  try{
    if(c.kind==='goal')GB.one=await goalApi(goalUrl(c.id));
    else if(c.kind==='mission')GB.one=await apiJSON('/api/pursuits/'+encodeURIComponent(c.id));
    else{if(typeof briefLoad==='function')await briefLoad();if(typeof homeLoad==='function')await homeLoad(true)}
  }catch(e){GB.one={error:String(e.message||e)}}
  if(GB.at===ref&&p.isConnected)gbPanel(p,GB.d.cells.find(x=>x.ref===ref)||c,GB.one||{});
}
function gbPanel(p,c,d){
  const sc=p.scrollTop,back=gbBtn('‹ Your goals',gbBack,'quiet gb-back'),body=gbEl('div','gb-body');
  body.append(back,gbEl('div','gb-n',c.kind==='mail'?'':c.name));
  if(c.kind==='mail')gbMail(body,c);
  else{
    body.append(gbEl('h1','',c.said?c.said+'.':c.kind==='goal'&&c.step?c.name:c.point));
    if(d&&d.error)body.append(gbEl('p','gb-s',d.error));
    else if(d)(c.kind==='goal'?gbGoal:gbMission)(body,c,d);
  }
  p.replaceChildren(body);p.scrollTop=sc;if(!d&&!p.contains(document.activeElement))back.focus({preventScroll:true});
}
function gbRow(when,title,sub,on){const e=gbEl('div','gb-row','',gbEl('i','',when),gbEl('div','','',gbEl('b','',title),sub?gbEl('span','',sub):null));if(on){e.tabIndex=0;e.setAttribute('role','button');e.onclick=on;e.onkeydown=ev=>{if(ev.key==='Enter')on()}}return e}
/* one thing, large, with what answers it: a title, words and the taps. `eye` says what kind of thing it is */
function gbNow(eye,title,...kids){return gbEl('div','gb-now','',eye?gbEl('div','gb-eye',eye):null,gbEl('h2','',title),...kids.filter(Boolean))}
function gbP(t){return t?gbEl('p','',t):null}
function gbSay(label,send,ph){                           // their own words, and Enter
  const f=gbEl('form','gb-new'),i=gbEl('input');i.placeholder=ph;i.setAttribute('aria-label',label);
  const b=gbEl('button','gb-b red','Tell it');b.type='submit';f.append(i,b);f.onsubmit=e=>{e.preventDefault();const v=i.value.trim();if(!v)return i.focus();i.blur();send(v)};return f;
}
/* a question, with what Bento would say. An empty answer leaves it to Bento */
function gbQuestion(s,h,send){
  const say=h&&h.advice||'',opts=((s.options||[]).length?s.options:(h&&h.options)||[]).slice(0,4);
  return gbNow('Bento has a question for you',s.title,gbP(s.detail),opts.length?gbEl('div','gb-bar','',...opts.map(o=>gbBtn(o,()=>send(o),o===say?'red':''))):null,
    say?gbP((opts.includes(say)?'Bento would say “'+say+'”':'Bento would say: '+say)+(h.because?'. '+h.because:'.')):h&&h.because?gbP(h.because):null,
    gbSay(s.title,send,opts.length?'Or say it your way':'Your answer'),gbEl('div','gb-bar','',gbBtn('You choose',()=>send(''),'quiet line')));
}
/* what a mission waits for, answered here: the same words and the same answer as on its page */
function gbWaits(a,open){
  const say=async(yes,text)=>{try{await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',text?{yes:true,text}:{yes});toast(yes?'✓ Noted.':'Noted. It works around that.');goalsChanged();gbNews(150)}catch(e){toast(String(e.message||e),{kind:'err'})}};
  if(a.kind==='question')return gbQuestion({title:a.title,detail:a.sub,options:a.choices||[]},null,t=>say(!!t,t));
  if(a.kind==='turn'||a.kind==='brief')return gbNow('Your answer comes first',a.title,gbP(a.sub),gbEl('div','gb-bar','',gbBtn('See what would change',open,'red')));
  const w=pursuitYesNo(a.kind);
  return gbNow('Bento needs a yes from you',a.title,gbP(a.sub),a.body?gbEl('p','gb-draft',String(a.body).slice(0,900)):null,gbEl('div','gb-bar','',gbBtn(w[0],()=>say(true),'red'),gbBtn(w[1],()=>say(false),'quiet line'),gbBtn('Open it',open,'quiet')));
}
async function gbGuide(g,body,said){try{const r=await goalApi(goalUrl(g.id,'/guide'),'POST',body);toast('✓ '+(said||r.said||'Noted.'));goalsChanged();gbNews(150)}catch(e){toast(String(e.message||e),{kind:'err'})}}
/* the one next thing of a goal, the same as at the top of its page */
function gbNext(g,c){
  const f=g.now||{},s=f.step,h=f.help,cap=t=>t?t.charAt(0).toUpperCase()+t.slice(1):'';
  if(f.kind==='fit'){const x=f.fit,fresh=x.verdict==='new',me=c=>gbBtn('Just me and Bento',()=>gbGuide(g,{fit:'alone'}),c);
    const add=gbBtn(fresh?'Make '+x.name:x.missing.length===1?'Add them':'Add these '+x.missing.length,()=>gbGuide(g,{fit:x.verdict}),fresh?'quiet line':'red');
    // nobody new has to be made for a goal: with no company that fits, the two of you is the first answer
    return gbNow('Who should do this?',x.say,gbP(x.why),gbEl('div','gb-bar','',...(fresh?[me('red'),add]:[add,x.company_name?gbBtn('Use it as it is',()=>gbGuide(g,{fit:'keep'}),'quiet line'):null,me('quiet line')])))}
  if(f.kind==='mission')return gbWaits(f.ask,()=>pursuitOpen(f.ask.pid));
  if(f.kind==='question')return gbQuestion(s,h,t=>goalAnswer(g,s,t||(!s.ask&&h&&h.advice?h.advice+' (Bento’s choice)':'')));
  if(f.kind==='bento'){const w=g.working||{},a=w.asked,x=w.status;                  // what they asked of it first, then what it is doing
    if(a&&a.state!=='check')return gbNow(a.goal?'You changed the goal':'You asked: \u201c'+a.words+'\u201d',a.title,gbP(a.say));
    return x?gbNow('Nothing for you now',x.title,gbP([x.line,x.also].filter(Boolean).join(' '))):gbNow('Nothing for you now',s?(s.state==='doing'?'Bento is on it: ':'Bento does the next one: ')+s.title:'Bento is on it',gbP(s?s.wait||'':w.say))}
  if(f.kind==='wait')return gbNow('Nothing for you now',g.busy?'Bento is on it: '+g.busy:'The next one for you is '+s.when,gbP(cap(s.when)+': '+s.title));
  if(f.kind!=='step'&&f.kind!=='checkpoint')return null;
  const eye=(f.kind==='checkpoint'?'A checkpoint':'Your next step')+(s.when?', '+s.when:''),bar=gbStepBar({id:g.id,step:s});
  if(!h||f.kind==='checkpoint')return gbNow(eye,s.title,gbP(s.detail),bar);
  if(h.state==='making')return gbNow(eye,s.title,gbP('Bento is doing its part of this first.'),bar);
  if(h.choose){const ch=h.choose;return gbNow(eye,ch.ask,gbP(s.title),gbEl('div','gb-rows opts','',...[ch.options[ch.pick],...ch.options.filter((o,i)=>i!==ch.pick)].map((o,i)=>gbRow(i?'Or':'Bento’s pick',o.title,o.why,()=>gbGuide(g,{step:s.id,choose:o.title},o.title+'. Bento gets the rest ready with it.')))),
    gbEl('div','gb-bar','',gbBtn('You choose',()=>gbGuide(g,{step:s.id,choose:''},'Bento chose, and gets the rest ready.'),'red'),gbBtn('None of these',()=>goalOther(g,s,true),'quiet line')))}
  const n=(h.ready||[]).length;
  return gbNow(eye,s.title,gbP(h.say),n?gbEl('div','gb-bar','',gbBtn(n===1?'See the text it wrote':'See the '+n+' texts it wrote',()=>goalOpen(g.id),'red')):null,
    (h.yours||[]).length?gbEl('ol','gb-yours','',...h.yours.map(y=>gbEl('li','',y.text))):null,bar);
}
function gbGoal(body,c,g){
  const st=g.standing||{},now=g.state==='active'?gbNext(g,c):null;
  body.append(gbEl('p','gb-lead',[g.target,g.due_words?'By '+g.due_words+'.':'',st.words&&st.state!=='new'?st.words+'.':''].filter(Boolean).map(t=>/[.!?…]$/.test(t)?t:t+'.').join(' ')));
  if(now)body.append(now);
  const after=(g.now||{}).after||[];
  if(after.length)body.append(gbEl('div','gb-rows','',...after.map(a=>gbRow(a.who==='bento'?'Then Bento':'Then you',a.title,[a.who==='bento'&&goalBy(a.by)!=='Bento'?goalBy(a.by):'',a.when].filter(Boolean).join(', ')))));
  body.append(gbEl('div','gb-end','',gbBtn('Open the whole plan',()=>goalOpen(g.id),'quiet line')));
  gbThought(body,c,g);
}
function gbMission(body,c,m){
  body.append(gbEl('p','gb-lead',[m.target,c.said?m.due_words&&'By '+m.due_words:m.say,m.reach].filter(Boolean).map(t=>/[.!?…]$/.test(t)?t:t+'.').join(' ')));
  const w=(m.waiting||[])[0];
  if(w)body.append(gbWaits(w,()=>pursuitOpen(c.id)));
  const rows=[m.doing&&gbRow('Now',m.doing.title,m.doing.sub),m.next&&gbRow('Next',m.next.title,m.next.sub||m.next.why),m.did&&gbRow('Last',m.did.title,m.did.sub||m.did.words)].filter(Boolean);
  if(rows.length)body.append(gbEl('div','gb-rows','',...rows));
  body.append(gbEl('div','gb-end','',gbBtn('Open the goal',()=>pursuitOpen(c.id),'quiet line')));
  gbThought(body,c,m);
}
/* the thought behind the picture: why this thing, what one of them is, what will change, and whether they'd have it another way */
function gbThought(body,c,g){
  const t=c.thought;if(!t)return;
  const seen=async(thing,said)=>{try{const r=await fetch('/api/box/thing',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:c.ref,thing})});if(!r.ok)throw new Error((await r.json()).error);toast('✓ '+said);gbNews(50)}catch(e){toast(String(e.message||e),{kind:'err'})}};
  const other=async v=>{try{const r=await apiJSON('/api/box/see',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:c.ref,words:v})});
    if(r.thing){toast('✓ '+GB_THINGS[r.thing]+' it is.');return gbNews(50)}
    if(await osConfirm('A picture made only for this?','Bento can draw “'+v+'” as a picture of its own. It takes some minutes and uses more of your AI than an answer does. It opens on the Stage, and this box stays as it is.',{confirmText:'Draw it'})){
      const a=await apiJSON('/api/stage/big',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:('Show my goal “'+c.name+'” as '+v+'. '+(t.now||'')+' '+(c.said||'')).slice(0,390)})});
      toast('✓ Bento is drawing it. The Stage says when it’s ready.',{label:'Watch it',go:()=>openApp('stage')});return a}
  }catch(e){toast(String(e.message||e),{kind:'err'})}};
  const f=gbSay('How you would rather see it',other,'A road with a lamp for each one…');f.querySelector('button').textContent='Show me';f.querySelector('button').className='gb-b';
  body.append(gbEl('section','gb-thought','',gbEl('h3','','Why '+(GB_THINGS[t.thing]||'this').toLowerCase()),gbEl('p','',t.idea),gbEl('p','',[t.one,t.now].filter(Boolean).join(' ')),t.change?gbEl('p','',t.change):null,
    gbEl('h3','','Would you rather see it another way?'),gbEl('div','gb-bar','',...t.others.map(k=>gbBtn('As '+GB_THINGS[k].toLowerCase(),()=>seen(k,GB_THINGS[k]+' it is.'),'line quiet')),gbThing(c)),f));
}
function gbThing(c){
  const s=gbEl('select');s.setAttribute('aria-label','What stands for it');
  for(const k in GB_THINGS){const o=gbEl('option','',GB_THINGS[k]);o.value=k;o.selected=k===c.thing;s.append(o)}
  s.onchange=async()=>{s.blur();try{const r=await fetch('/api/box/thing',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:c.ref,thing:s.value})});if(!r.ok)throw new Error((await r.json()).error);gbNews(50)}catch(e){toast(String(e.message||e),{kind:'err'})}};
  return gbEl('label','gb-as','',s);
}
/* the letters: what waits for you, one at a time, with the taps the Brief has */
function gbMail(body,c){
  const rows=((HOME.d&&HOME.d.waiting)||[]),n=rows.length;GB.mail=Math.min(GB.mail,Math.max(0,n-1));const w=rows[GB.mail];
  body.append(gbEl('h1','',n?c.point:'Nothing needs you.'));if(!w)return;
  const it=((typeof BRIEF!=='undefined'&&BRIEF.page&&BRIEF.page.items)||[]).find(x=>x.id===w.id),card=gbEl('div','gb-letter');
  card.append(gbEl('div','gb-n',it?[it.who,it.due].filter(Boolean).join(', ')||'From your Brief':'Waiting for your yes'),gbEl('h2','',w.title));
  if(it){
    if(it.body)card.append(gbEl('p','',it.body));if(it.draft)card.append(gbEl('p','gb-draft',it.draft));
    const act=(a,ch)=>async()=>{await briefAct(it.id,a,ch);gbNews(150)};
    card.append(gbEl('div','gb-bar','',...(it.kind==='decide'?(it.options||[]).slice(0,4).map((o,i)=>gbBtn(typeof o==='string'?o:o.label,act('decide',typeof o==='string'?o:o.label),i?'quiet line':'red')):[gbBtn('Done',act('done'),'red')]),gbBtn('Later',act('later'),'quiet'),gbBtn('Open it',()=>homeWait(w).on(),'quiet')));
  }else card.append(gbEl('div','gb-bar','',gbBtn('See it and answer',()=>homeWait(w).on(),'red')));
  body.append(card);
  if(n>1)body.append(gbEl('div','gb-rows','',...rows.map((r,i)=>i===GB.mail?null:gbRow(r.kind==='decide'?'Decide':r.kind==='approval'?'Say yes or no':'For you',r.title,'',()=>{GB.mail=i;gbInside(true)})).filter(Boolean)));
}

/* ---- on a phone: the same box at the top of Home, with the finished picture ---- */
function gbPhone(){
  if(!GB.ph||!GB.ph.isConnected){GB.ph=gbEl('section','gb gb-ph');GB.ph.setAttribute('aria-label','Your goals')}
  if(!GB.phAt||Date.now()-GB.phAt>20000)gbPhoneLoad();
  return GB.ph;
}
async function gbPhoneLoad(){
  GB.phAt=Date.now();let d;try{d=await gbAsk('tall')}catch(e){return}
  const el=GB.ph;if(!el)return;GB.phd=d;GB.night=gbNight();el.classList.toggle('night',GB.night);
  const goals=d.cells.some(c=>c.kind==='goal'||c.kind==='mission');el.hidden=!goals;if(!goals)return;
  const p=d.picture||{};if(!p.whole&&!p.busy&&!p.cant&&!p.failed){GB.d=GB.d||d;const k=d.sig+'tall'+GB.night;if(GB.phAsk!==k){GB.phAsk=k;fetch('/api/box/draw',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape:'tall',night:GB.night})}).catch(()=>{})}}
  gbPhonePaint();
}
function gbPhonePaint(){
  const el=GB.ph,d=GB.phd;if(!el||!d||!el.isConnected)return;
  const W=el.clientWidth,p=d.picture||{},s=Object.values(p.spots||{}),at={};if(!W)return;let H=Math.round(W*1.36),fit=null;
  if(p.ready&&s.length){const [iw,ih]=p.size,a=Math.min(...s.map(q=>q.x))*iw,b=Math.max(...s.map(q=>q.x+q.w))*iw,c=Math.min(...s.map(q=>q.y))*ih,e=Math.max(...s.map(q=>q.y+q.h))*ih;H=Math.round((e-c)*W/(b-a)*1.0+34);fit=gbFit(p,W,H,[14,8,18,8])}
  // one goal alone would fill the phone's first screen with its picture, and an empty one was 490 px of beige
  const only=d.cells.length===1?d.cells[0].kind:'';
  el.style.height=(only==='new'?Math.min(H,176):only?Math.min(H,Math.max(280,Math.round(innerHeight*.46))):H)+'px';el.style.setProperty('--gk','.86');
  const src='/api/box/still/'+d.sig+'/tall/'+(GB.night?'night':'day');let im=el.querySelector('img');
  if(fit){if(!im||im.dataset.src!==src){im=gbEl('img','gb-img now');im.alt='';im.dataset.src=src;im.src=src}Object.assign(im.style,{width:fit.w+'px',height:fit.h+'px',left:fit.x+'px',top:fit.y+'px'})}else im=null;
  const plain=gbEl('div','gb-plain');plain.hidden=!!fit;
  for(const c of d.cells){const q=fit?fit.spots[c.ref]:null,[a,b,y,e]=c.tall;at[c.ref]=q?{x:q.x*W,y:q.y*H,w:q.w*W,h:q.h*H,l:(q.l||0)*W,r:(q.r||0)*W,ink:q.ink}:{x:6+a*(W-12),y:6+y*(H-12),w:(b-a)*(W-12),h:(e-y)*(H-12),ink:gbInk(c)};
    if(!fit){const o=at[c.ref],x=gbEl('div','gb-pc t-'+c.thing);Object.assign(x.style,{left:o.x+'px',top:o.y+'px',width:o.w+'px',height:o.h+'px'});x.append(gbMarks(c,o.w,o.h,62));plain.append(x)}}
  const words=gbEl('div','gb-words');
  words.append(...d.cells.map((c,i)=>{const e=gbCell({...c,step:null},at[c.ref],i),g=e.querySelector('.gb-go');if(g)g.onclick=()=>c.kind==='goal'?goalOpen(c.id):c.kind==='mission'?pursuitOpen(c.id):c.kind==='work'?workOpen(c.id):openApp('brief');return e}));
  el.replaceChildren(...[im,plain,words].filter(Boolean));gbTrim(words);
}

/* ---- the same picture on a page: a goal, a mission and the Brief open with their own compartment ----
   The element is always given and takes itself away when nothing stands for that thing. It never waits: plain
   counts first, then the finished picture from inside, and the box itself close up until that one is taken. */
function gbPics(){return [...document.querySelectorAll('.gb-pic')]}
function gbPic(ref){
  const e=gbEl('div','gb-pic');e.dataset.ref=ref;e.setAttribute('aria-hidden','true');
  if(GB.pd&&Date.now()-GB.pd.at<60000)gbPicPaint(e);else{e.hidden=!(GB.pd&&GB.pd.cells.some(c=>c.ref===ref));if(!e.hidden)gbPicPaint(e)}
  clearTimeout(GB.pt);GB.pt=setTimeout(gbPicLoad,60);return e;
}
async function gbPicLoad(){
  const all=gbPics();if(!all.length)return;
  let d;try{d=await gbAsk('wide')}catch(err){return}
  d.at=Date.now();d.night=gbNight();GB.pd=d;const p=d.picture||{},k=d.sig+d.night;
  if(!p.whole&&!p.busy&&!p.cant&&!p.failed&&GB.pAsk!==k&&d.cells.some(c=>all.some(e=>e.dataset.ref===c.ref))){GB.pAsk=k;
    fetch('/api/box/draw',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({shape:'wide',night:d.night})}).catch(()=>{})}
  gbPics().forEach(gbPicPaint);
}
function gbPicPaint(e){
  const d=GB.pd,c=d&&d.cells.find(x=>x.ref===e.dataset.ref);e.hidden=!c;if(!c)return;
  if(!c.of&&!(d.picture||{}).ready){e.hidden=true;return}            // nothing to count yet: an empty box of one colour says less than no box
  const p=d.picture||{},src='/api/box/still/'+d.sig+'/wide/'+(d.night?'night':'day'),q=(p.spots||{})[c.ref],inside=(p.shots||[]).includes(c.ref);
  const want=p.ready?(inside?src+'?shot='+encodeURIComponent(c.ref):q?src+'#'+c.ref:''):'';
  if(e.dataset.shown||want&&e.dataset.src===want)return;
  // the plain count stands there until a picture has arrived, and the last picture until the next one has
  if(!e.dataset.src)gbPicPlain(e,c);
  if(want){
    const i=gbEl('img');i.alt='';i.src=want;
    if(!inside){const w=Math.max(.08,q.w),h=Math.max(.08,q.h);Object.assign(i.style,{width:100/w+'%',height:100/h+'%',left:-q.x/w*100+'%',top:-q.y/h*100+'%'});i.className='near'}
    i.onload=()=>{if(e.dataset.shown)return;                   // its room's picture came first (24zn): this one, cut for another shape, would leave a blank corner of it
      e.dataset.src=want;e.replaceChildren(i)}}
}
function gbPicPlain(e,c){
  // sized from the place it was given, which it has only once it is on the page
  if(!e.clientWidth){if(!e._later)e._later=requestAnimationFrame(()=>{e._later=0;if(e.isConnected&&e.clientWidth&&!e.dataset.src)gbPicPaint(e)})}
  else{const plain=gbEl('div','gb-pc t-'+c.thing);plain.append(gbMarks(c,e.clientWidth*.84,e.clientHeight,28,Math.min(64,e.clientHeight*.34)));e.replaceChildren(plain)}
}
/* what the box says of one goal, for a page's own title: "5 of 21.1 km" */
function gbSaid(ref){const c=((GB.pd||GB.d||{}).cells||[]).find(x=>x.ref===ref);return c?c.said||'':''}
// the first paint runs before this file exists (01b applyImmersive), so the scene starts itself
if(typeof IMMERSIVE!=='undefined'&&IMMERSIVE.on&&immersiveSceneNow()==='goals')setTimeout(gbStart,0);
