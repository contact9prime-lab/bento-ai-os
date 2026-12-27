'use strict';
const $=s=>document.querySelector(s);
let ws=null, running=false, currentConv=null, cfg=null;

/* ================= voice / Jarvis mode =================
   (previously mis-placed inside the <style> block, which left JARVIS and these
    functions undefined and threw on every turn — now a live part of the app) */
let JARVIS={on:false,phase:'idle',rec:null,cid:null,busy:false};
let jarvisReply='';
function jarvisSetPhase(p,status){
  JARVIS.phase=p;const ov=$('#jarvis-ov');if(!ov)return;
  ov.classList.remove('listening','thinking','speaking');
  if(p!=='idle')ov.classList.add(p);
  document.body.classList.remove('js-listening','js-thinking','js-speaking');
  if(p!=='idle')document.body.classList.add('js-'+p);       // animate the Jarvis-experience orb too
  if(status){const st=$('#j-status');if(st)st.textContent=status;const jv=$('#js-voice');if(jv)jv.textContent=status}
  jarvisWave(p==='listening');
}
function jarvisMode(on){
  const ov=$('#jarvis-ov');if(!ov)return;
  if(on){
    JARVIS.on=true;JARVIS.srBroken='';JARVIS.quiet=0;ov.classList.add('show');jarvisFit();
    $('#j-transcript').textContent='';$('#j-reply').textContent='';
    JARVIS.cid=JARVIS.cid||currentConv;
    if(typeof voiceAgentsLoad==='function')voiceAgentsLoad();   // the names a spoken request may open with
    jarvisListen();
  }else{
    JARVIS.on=false;ov.classList.remove('show');
    jarvisHush();
    try{typeof speechStop==='function'?speechStop():speechSynthesis.cancel()}catch(e){}
    jarvisSetPhase('idle');
  }
}
/* Listening is a small panel in the corner by default, so the screen stays yours (a game, a
   window you are working in). It was a full-screen blur, reported as "it takes the whole
   screen, I should be able to have the recording along with other things". The full screen
   is one tap (⤢) and remembered per browser. The Mind keeps its own: its core is the orb. */
function jarvisIsBig(){try{return localStorage.getItem('jarvis.big')==='1'}catch(e){return false}}
function jarvisFit(){const ov=$('#jarvis-ov');if(!ov)return;
  const big=jarvisIsBig()||document.body.classList.contains('imm-mind');
  ov.classList.toggle('compact',!big);
  const b=$('#j-size');if(b){b.textContent=big?'⤡':'⤢';b.title=big?'Small, in the corner':'Full screen';
    b.setAttribute('aria-label',b.title)}}
function jarvisBig(on){try{localStorage.setItem('jarvis.big',on?'1':'0')}catch(e){}jarvisFit()}

/* Who turns the voice into words. Reported as "when I am on the mic it is not transcribing":
   the browser's recogniser failed (no permission, its service off or unreachable) and every
   error but "nothing said" was ignored, so it started again in silence and read "listening…"
   for ever. Now the browser's own recogniser is used when it works, this machine's hearing
   (hearing.py: whisper.cpp, a free Groq or Gemini key, a voice key) when it doesn't or when
   Settings → Voice → Listening chose one, and a failure is a sentence with its fix. */
function jarvisHear(){let h={};try{h=(kioskFace().hear)||{}}catch(e){}return h}
function jarvisEar(){
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition,h=jarvisHear();
  const server=!!h.engine&&h.engine!=='browser';
  const chosen=!!h.setting&&h.setting!=='auto'&&h.setting!=='browser';
  if(server&&(chosen||!SR||JARVIS.srBroken))return 'server';
  if(SR&&!JARVIS.srBroken)return 'browser';
  return server?'server':'';
}
var JV_FIX='Add a free Groq or Gemini key under Settings → Voice → Listening, and Bento will understand you itself.';
function jarvisErrWords(er){
  const mac=/Mac/.test(navigator.platform||navigator.userAgent||'');
  if(er==='not-allowed')return 'The microphone is blocked for this page. Allow it from the icon in the address bar, then tap the mic.';
  if(er==='service-not-allowed')return 'This browser’s speech service is turned off.'
    +(mac?' On a Mac, turn on Dictation in System Settings → Keyboard.':'')+' Or: '+JV_FIX;
  if(er==='network')return 'This browser can’t reach its speech service. '+JV_FIX;
  if(er==='audio-capture')return 'No microphone was found. Plug one in, or check it isn’t muted.';
  if(er==='language-not-supported')return 'This browser can’t understand that language. '+JV_FIX;
  return 'The browser stopped listening ('+er+'). '+JV_FIX;
}
/* Stop listening and say why, with the way to fix it one tap away. The mic starts it again. */
function jarvisHalt(why,fix){
  jarvisHush();
  jarvisSetPhase('idle','not listening');
  const r=$('#j-reply');if(!r)return;
  r.textContent=why;
  if(fix!==false&&/Settings → Voice/.test(why)){
    const b=document.createElement('button');b.className='endbtn j-fix';b.type='button';b.textContent='Listening settings';
    b.onclick=()=>{openApp('settings');setTimeout(()=>{try{settingsGo('voice','Listening')}catch(e){}},150)};
    r.appendChild(document.createElement('br'));r.appendChild(b);
  }
}
function jarvisHush(){
  try{JARVIS.rec&&JARVIS.rec.abort()}catch(e){}
  try{JARVIS.mic&&JARVIS.mic.stop&&JARVIS.mic.stop()}catch(e){}
  JARVIS.mic=null;
}
function jarvisMicTap(){
  if(JARVIS.phase==='listening'){
    if(JARVIS.mic){jarvisHalt('Tap the mic to talk.',false);return}   // this machine's ear: stop
    try{JARVIS.rec.stop()}catch(e){}                                    // the browser's: finish now
  }else{$('#j-reply').textContent='';jarvisListen()}
}
function jarvisListen(){
  if(!JARVIS.on)return;
  const ear=jarvisEar();
  if(!window.isSecureContext)return jarvisHalt('The browser won’t give this page the microphone, because it is plain http. '
    +'Open Bento at its https address, or at localhost on this computer.');
  if(!ear)return jarvisHalt('This browser can’t understand speech, and nothing on this machine can yet. '+JV_FIX);
  if(ear==='server')return jarvisServerListen();
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  try{JARVIS.rec&&JARVIS.rec.abort()}catch(e){}
  const rec=new SR();JARVIS.rec=rec;
  rec.lang=(VOICE&&VOICE.lang)||'en-IN';rec.interimResults=true;rec.continuous=false;
  let finalText='',halt='';
  jarvisSetPhase('listening','listening…');
  let acted=false;
  rec.onresult=e=>{
    let interim='';finalText='';
    for(let i=0;i<e.results.length;i++){const r=e.results[i];if(r.isFinal)finalText+=r[0].transcript;else interim+=r[0].transcript}
    const heard=(finalText||interim).trim();
    $('#j-transcript').textContent=heard;
    // a name this desktop can act on by itself (04h-recordings.js): done as soon as it has
    // been said, without the pause that ends a sentence and without a model
    if(!acted&&typeof quickHear==='function')quickHear(heard,!!finalText,hit=>{
      acted=true;$('#j-reply').textContent='↯ '+hit.label;try{rec.abort()}catch(err){}});
  };
  rec.onerror=ev=>{
    const er=String(ev.error||'');
    if(er==='no-speech'||er==='aborted')return;          // onend listens again
    if(typeof pageReport==='function')pageReport('voice','speech recogniser: '+er);
    // the browser's own service can't: this machine's hearing takes over when it has one
    if(er==='network'||er==='service-not-allowed'||er==='language-not-supported'){
      JARVIS.srBroken=er;if(jarvisEar()==='server')return}
    halt=jarvisErrWords(er);
  };
  rec.onend=()=>{
    if(!JARVIS.on||JARVIS.rec!==rec)return;
    if(halt)return jarvisHalt(halt);
    const t=$('#j-transcript').textContent.trim();
    if(acted){setTimeout(jarvisListen,500);return}   // done here, nothing to ask the agent
    if(t){jarvisAsk(t)}else{jarvisListen()}   // nothing heard → keep listening
  };
  try{rec.start()}catch(e){setTimeout(jarvisListen,400)}
}
/* This machine's ear: one utterance recorded here (micOnce, cut at the pause) and turned into
   words by /api/speech/hear, the kiosk's way. The wave is fed from the same recording. */
async function jarvisServerListen(){
  jarvisWave(false);                                     // the recording below gives the level
  const ctl={};JARVIS.mic=ctl;
  jarvisSetPhase('listening','listening…');
  let wav;
  try{wav=await micOnce({wait:12000,ctl,onLevel:jarvisLevel})}
  catch(e){
    if(JARVIS.mic!==ctl||!JARVIS.on)return;               // stopped on purpose
    JARVIS.mic=null;
    const m=String(e.message||e);
    // a quiet room is not an error: listen again, and say so after a few
    if(/did not hear anything/.test(m)&&++JARVIS.quiet<3)return jarvisListen();
    if(/too short/.test(m))return jarvisListen();
    return jarvisHalt(m);
  }
  if(JARVIS.mic!==ctl||!JARVIS.on)return;
  JARVIS.mic=null;JARVIS.quiet=0;
  jarvisSetPhase('thinking','understanding…');
  const lang=String((typeof VOICE!=='undefined'&&VOICE.lang)||'').slice(0,5);
  let d={};
  try{const r=await fetch('/api/speech/hear?lang='+encodeURIComponent(lang),{method:'POST',headers:{'Content-Type':'audio/wav'},body:wav});
    d=await r.json().catch(()=>({}));if(!r.ok)return jarvisHalt(d.error||('this machine could not understand that ('+r.status+')'))}
  catch(e){return jarvisHalt('This machine could not be reached.')}
  if(!JARVIS.on)return;
  const t=String(d.text||'').trim();
  if(!t)return jarvisListen();
  $('#j-transcript').textContent=t;
  jarvisAsk(t);
}

/* The sound wave. Reported as "it should show a sound wave, a blip when a voice is recorded,
   as tall as it is loud". A flat line in a quiet room; each bar is a moment's loudness, newest
   on the right. With the browser's recogniser (which gives no sound of its own) the page opens
   the microphone too and reads its level; with this machine's ear the level comes from the
   recording itself. Drawn only while listening, and the microphone is closed after. */
var JWAVE={levels:[],raf:0,last:0,stream:null,ctx:null,an:null,buf:null};
var JWAVE_BARS=40,JWAVE_STEP_MS=60;
function jarvisLevel(v){
  const now=performance.now();
  if(now-JWAVE.last<JWAVE_STEP_MS){const i=JWAVE.levels.length-1;if(i>=0)JWAVE.levels[i]=Math.max(JWAVE.levels[i],v);return}
  JWAVE.last=now;JWAVE.levels.push(Math.max(0,Math.min(1,v)));
  while(JWAVE.levels.length>JWAVE_BARS)JWAVE.levels.shift();
}
function jarvisWave(on){
  if(!on){
    cancelAnimationFrame(JWAVE.raf);JWAVE.raf=0;
    try{JWAVE.stream&&JWAVE.stream.getTracks().forEach(t=>t.stop())}catch(e){}
    try{JWAVE.ctx&&JWAVE.ctx.close()}catch(e){}
    JWAVE.stream=JWAVE.ctx=JWAVE.an=null;JWAVE.levels=[];return;
  }
  if(!JWAVE.raf)JWAVE.raf=requestAnimationFrame(jarvisWaveDraw);
  // the browser's recogniser hears without telling the page how loud: listen alongside it
  if(JARVIS.mic||JWAVE.stream||!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia)return;
  JWAVE.stream='opening';
  navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}}).then(st=>{
    if(JARVIS.phase!=='listening'||JWAVE.stream!=='opening'){st.getTracks().forEach(t=>t.stop());if(JWAVE.stream==='opening')JWAVE.stream=null;return}
    const AC=window.AudioContext||window.webkitAudioContext,ctx=new AC();
    const an=ctx.createAnalyser();an.fftSize=1024;ctx.createMediaStreamSource(st).connect(an);
    JWAVE.stream=st;JWAVE.ctx=ctx;JWAVE.an=an;JWAVE.buf=new Float32Array(an.fftSize);
    try{if(ctx.state==='suspended')ctx.resume()}catch(e){}
  }).catch(()=>{JWAVE.stream=null});
}
function jarvisWaveDraw(){
  JWAVE.raf=0;
  if(JARVIS.phase!=='listening')return;
  if(JWAVE.an){
    JWAVE.an.getFloatTimeDomainData(JWAVE.buf);let sum=0;
    for(let i=0;i<JWAVE.buf.length;i++)sum+=JWAVE.buf[i]*JWAVE.buf[i];
    jarvisLevel(Math.min(1,Math.sqrt(sum/JWAVE.buf.length)*12));      // micOnce's scale
  }else if(!JARVIS.mic)jarvisLevel(0);
  const cv=document.getElementById('j-wave');
  if(cv&&cv.offsetParent!==null){
    const dpr=Math.min(2,window.devicePixelRatio||1),w=cv.clientWidth,h=cv.clientHeight;
    if(cv.width!==Math.round(w*dpr)||cv.height!==Math.round(h*dpr)){cv.width=Math.round(w*dpr);cv.height=Math.round(h*dpr)}
    const g=cv.getContext('2d');g.setTransform(dpr,0,0,dpr,0,0);g.clearRect(0,0,w,h);
    const col=getComputedStyle(document.getElementById('j-status')||document.body).color;
    g.fillStyle=col;
    const gap=w/JWAVE_BARS,bw=Math.max(2,gap*.55),mid=h/2,L=JWAVE.levels,off=JWAVE_BARS-L.length;
    for(let i=0;i<JWAVE_BARS;i++){
      const v=i<off?0:L[i-off];
      // a floor of two pixels is the flat line; loudness raises the bar on both sides
      const bh=Math.max(2,Math.min(h,Math.pow(v,.7)*h));
      const x=i*gap+(gap-bw)/2;
      g.globalAlpha=v>0.06?1:.45;
      if(g.roundRect){g.beginPath();g.roundRect(x,mid-bh/2,bw,bh,bw/2);g.fill()}else g.fillRect(x,mid-bh/2,bw,bh);
    }
    g.globalAlpha=1;
  }
  JWAVE.raf=requestAnimationFrame(jarvisWaveDraw);
}
function jarvisAsk(text){
  if(!ws||ws.readyState!==1){jarvisSetPhase('idle','not connected');return}
  jarvisSetPhase('thinking',agentName()+' is working…');
  $('#j-reply').textContent='';
  JARVIS.busy=true;jarvisReply='';
  // "at researcher, at writer, …" said out loud → "@researcher @writer …": a huddle
  if(typeof voiceAddress==='function')text=voiceAddress(text);
  ws.send(JSON.stringify({type:'chat',text,conversation_id:JARVIS.cid,model:''}));
  setRunning(true);
}
function jarvisSpeakAndListen(text){
  jarvisSetPhase('speaking',agentName()+' is speaking…');
  const clean=(text||'').replace(/```[\s\S]*?```/g,' code block. ').replace(/[*_#`>|]/g,'').slice(0,900);
  if(!clean.trim()){if(JARVIS.on)jarvisListen();return}
  // queued, never cancelled: the agents who spoke in this turn (a huddle, a question to
  // a colleague) are still being heard in their own voices, and the reply comes after.
  // speakAs is the one door to every voice engine (08-wallpaper-jarvis-voice.js).
  speakAs('@agent',clean,()=>{if(JARVIS.on)jarvisListen();else jarvisSetPhase('idle')});
}
const RUNNING=new Set();   // conversation_ids with a live turn (several may run at once)
const STREAMS={};          // conversation_id -> {html, text}: buffered stream for chats not on screen
const QUEUES={};           // conversation_id -> [{id,text,status,reason}]: typed while a turn ran.
                           // The server owns it; this is the mirror the composer renders as "Up next".
var STEER_SEEN={};           // ids of mid-run messages already drawn as taken in (several agents may read one)
let APPS_READY=false;   // APPS (const) is in the temporal dead zone until its definition — gate on this
let curBody=null, curThink=null, curText='';
let feed=null, chatEl=null, input=null, sendBtn=null;   // bound when the Chat window is open

/* ================= helpers ================= */
/* For HTML text and attribute values. It is not enough inside an inline handler: the browser
   turns &#39; back into a quote BEFORE the JavaScript is read. In a handler use jsq, or better,
   doAttrs. tests/test_ui_handlers.py refuses esc() or a bare string in one. */
var ESC_MAP={'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','\\':'&#92;'};
function esc(s){return String(s).replace(/[&<>"'\\]/g,c=>ESC_MAP[c])}
/* The inside of a '…' JavaScript string inside a "…" attribute. Nothing that means anything
   to HTML or to JavaScript survives, so neither reading can end the string. */
function jsq(s){return String(s).replace(/[^A-Za-z0-9 _.,:\/@+=~-]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))}
/* A click that carries somebody else's words, with no JavaScript in the markup at all:
   <button ${doAttrs('briefAct',id,'decide',option)}>. Only DO_FNS can be reached. */
var DO_FNS=new Set(['briefAct','briefOpenMail','tlPassHuddle','tlStandRemove','tlMissionStop',
  'ocpReview','ocpInstall','ocpEnable','ocpUpdate','ocpNative','ocpVerify','ocpReport','ocpHold','ocpUninstall','ocpSendBrief',
  'teamLinkAnswer','teamLinkWithdraw','openTeamChat','teamLinkRemove',
  'chanSave',
  'wifiJoin','wifiAct','btRemove','speechSet',
  // the Brief's Suggested and How I'm doing tabs (24bb-selfloop.js)
  'briefGoal','selfTab','selfGo','sugAct','sugAgain','selfGapDismiss']);
function doAttrs(fn,...args){return ` data-do="${esc(fn)}" data-do-args="${esc(JSON.stringify(args))}"`}
document.addEventListener('click',e=>{
  const b=e.target&&e.target.closest&&e.target.closest('[data-do]');if(!b||b.disabled)return;
  const fn=b.dataset.do;if(!DO_FNS.has(fn)||typeof window[fn]!=='function')return;
  let args=[];try{args=JSON.parse(b.dataset.doArgs||'[]')}catch(_){return}
  window[fn].apply(b,args);
},true);
function md(src){
  const blocks=[]; src=src.replace(/```(\w*)\n?([\s\S]*?)(```|$)/g,(m,l,c)=>{blocks.push('<pre><code>'+esc(c)+'</code></pre>');return '\x00B'+(blocks.length-1)+'\x00';});
  let h=esc(src);
  h=h.replace(/`([^`\n]+)`/g,'<code>$1</code>');
  h=h.replace(/\*\*([^*\n]+)\*\*/g,'<strong>$1</strong>');
  h=h.replace(/(?<![\w*])\*([^*\n]+)\*(?![\w*])/g,'<em>$1</em>');
  h=h.replace(/\[([^\]]+)\]\((https?:[^)\s]+)\)/g,'<a href="$2" target="_blank" rel="noopener">$1</a>');
  /* Relative .md links navigate inside the Docs app. The leading `\.{0,2}\/?` is
     load-bearing: the old pattern required a word character first, so `../users.md`
     — the normal way a page in docs/design/ points back up — matched nothing and
     rendered as literal text. A dead link in the manual is worse than no link,
     because it reads as the manual being wrong about itself. */
  h=h.replace(/\[([^\]]+)\]\(((?:\.{1,2}\/)*[\w][\w./-]*\.md(?:#[\w-]*)?)\)/g,'<a href="#" class="doclink" data-doc="$2">$1</a>');
  /* Bare URLs, in docs and in every chat reply. The agent writes them constantly
     and a URL you cannot click is the most obviously broken thing on a page.
     Anything that is ALREADY a link — or code — is set aside first, or an href
     ends up with a second href inside it. */
  const links=[];
  h=h.replace(/<a\b[\s\S]*?<\/a>|<code>[\s\S]*?<\/code>/g,m=>{links.push(m);return '\x00A'+(links.length-1)+'\x00'});
  h=h.replace(/(^|[\s(>])((?:https?:\/\/|www\.)[^\s<>()"']+[^\s<>()"'.,;:!?])/g,
    (m,pre,u)=>pre+'<a href="'+(u.startsWith('www.')?'https://'+u:u)+'" target="_blank" rel="noopener">'+u+'</a>');
  h=h.replace(/\x00A(\d+)\x00/g,(m,i)=>links[+i]);
  h=h.replace(/^#### (.+)$/gm,'<h4>$1</h4>').replace(/^### (.+)$/gm,'<h3>$1</h3>').replace(/^## (.+)$/gm,'<h2>$1</h2>').replace(/^# (.+)$/gm,'<h1>$1</h1>');
  h=h.replace(/^ {0,3}(?:-{3,}|\*{3,}|_{3,})\s*$/gm,'<hr>');
  h=h.replace(/((?:^&gt;.*\n?)+)/gm,m=>'<blockquote>'+m.replace(/^&gt; ?/gm,'').trim().replace(/\n/g,'<br>')+'</blockquote>');
  h=h.replace(/((?:^\|.*\|[ \t]*\n?)+)/gm,m=>{
    const rows=m.trim().split(/\n/).map(r=>r.replace(/^\s*\|/,'').replace(/\|\s*$/,'').split('|').map(c=>c.trim()));
    if(rows.length<2||!/^[:\s-]+$/.test(rows[1].join('')))return m;   // not a table
    const cells=(r,tag)=>'<tr>'+r.map(c=>`<${tag}>${c}</${tag}>`).join('')+'</tr>';
    return '<table><thead>'+cells(rows[0],'th')+'</thead><tbody>'+rows.slice(2).map(r=>cells(r,'td')).join('')+'</tbody></table>';
  });
  h=h.replace(/((?:^[ \t]*[-*] .+\n?)+)/gm,m=>'<ul>'+m.trim().split(/\n/).map(l=>'<li>'+l.replace(/^[ \t]*[-*] /,'')+'</li>').join('')+'</ul>');
  h=h.replace(/((?:^[ \t]*\d+\. .+\n?)+)/gm,m=>'<ol'+(parseInt(m,10)>1?' start="'+parseInt(m,10)+'"':'')+'>'+m.trim().split(/\n/).map(l=>'<li>'+l.replace(/^[ \t]*\d+\. /,'')+'</li>').join('')+'</ol>');
  h=h.split(/\n{2,}/).map(p=>/^<(h\d|hr|ul|ol|pre|table|blockquote|\x00)/.test(p.trim())?p:'<p>'+p.replace(/\n/g,'<br>')+'</p>').join('');
  return h.replace(/\x00B(\d+)\x00/g,(m,i)=>blocks[+i]);
}
/* A conversation follows new text only while you're at its end. Reported as "when the chat is
   going on and I scroll up, it doesn't let me": every streamed word, and the working timer each
   second, set scrollTop to the bottom. Now scrolling up stops the following, a "↓ Latest" button
   says there's more and brings you back, and reaching the end again follows again. Your own message
   and opening a conversation still go to the end (`force`). Programmatic scrolls only ever move
   down, so a scroll that goes UP is yours (`_stickAt`); nothing here guesses from timing. */
var STICK_PX = 64;
var STICK = new WeakMap();
function stickTrack(el){
  if(!el || STICK.has(el)) return;
  STICK.set(el, true);
  el.addEventListener('scroll', ()=>{
    const gap = el.scrollHeight - el.scrollTop - el.clientHeight;
    if(gap < STICK_PX){ STICK.set(el, true); stickPill(el, false) }
    else if(el.scrollTop < (el._stickAt||0) - 4) STICK.set(el, false);
    el._stickAt = Math.max(0, Math.min(el._stickAt||0, el.scrollTop));
  }, {passive:true});
}
function stickPill(el, on){
  let b = el._stickPill;
  if(!on){ if(b) b.hidden = true; return }
  if(!b){
    b = el._stickPill = document.createElement('button');
    b.type = 'button'; b.className = 'stick-pill'; b.textContent = '↓ Latest';
    b.setAttribute('aria-label', 'Jump to the latest message');
    b.onclick = ()=>stickDown(el, true);
  }
  if(b.parentNode !== el) el.appendChild(b);   // last, so position:sticky keeps it at the bottom
  b.hidden = false;
}
function stickDown(el, force){
  if(!el) return;
  stickTrack(el);
  if(force || STICK.get(el) !== false){
    el.scrollTop = el.scrollHeight; el._stickAt = el.scrollTop; STICK.set(el, true); stickPill(el, false);
  } else stickPill(el, true);
}
function scrollDown(force){ stickDown(chatEl, force) }
/* What KIND of news a toast is, so it can say so with an icon and a colour rather
   than asking the reader to parse the sentence. `act.kind` decides when a caller
   knows; the ~400 older calls are read by their first words ("could not…" is a
   failure, "saved…" a success). A guess only picks an icon — the words are always
   shown as written, so a wrong guess costs a colour, never the message. */
/* A machine-only route refused this account (machineroutes.py). One door, so every button that
   reaches one says why. A read is not something the person pressed, and a call the desktop makes
   by itself says `quiet`. */
if(window.fetch&&!window.__adminFetch){
  window.__adminFetch=window.fetch;
  window.fetch=async function(u,o){
    const r=await window.__adminFetch.apply(this,arguments);
    if(r.status===403&&r.headers.get('X-Bento-Admin-Only')&&o&&o.method&&o.method!=='GET'&&!o.quiet)toast('Only an admin can do that on this machine.',{kind:'warn'});
    return r;
  };
}
var TOAST_IC={ok:'M5 12.5l4.5 4.5L19 7.5',err:'M7 7l10 10M17 7L7 17',warn:'M12 6.5v7M12 17v.5',info:'M12 10.5v7M12 6.5v.5'};
/* one greeting for the whole page: at twenty past four in the morning Home said good night and the Brief good
   evening. "Good night" is what you say when you leave. */
function dayHello(h){return h<5?'Hello':h<12?'Good morning':h<17?'Good afternoon':'Good evening'}
function toastKind(t,act){
  if(act&&act.kind&&TOAST_IC[act.kind])return act.kind;
  const s=String(t==null?'':t).trim().toLowerCase();
  if(/^[✗✕✖]|^(could not|couldn.t|can.t |cannot|failed|error|invalid|refused|not allowed|not connected|not a valid|no such |no valid |no link|the server did not answer|install failed)/.test(s))return 'err';
  if(/^[!⚠]|^(warning|careful|glass effects turned down)/.test(s))return 'warn';
  if(/^[✓✔]|^(saved|done|deleted|removed|linked|copied|imported|installed|updated|allowed|granted|stopped|sent|created|applied|revoked|recorded|moved|renamed|promoted|drafted)\b|now works with/.test(s))return 'ok';
  return 'info';
}
/* toast(text) says something happened. toast(text,{label,go,ms,kind,key,until}) also offers the
   one tap that deals with it. How they behave, and where they stand: 00m-pops.js.
   `key` is what it's about (a newer one takes its place), `until` is asked every second and ends it. */
function toast(t,act){
  act=act||{};
  let box=document.getElementById('toasts');
  if(!box){box=document.createElement('div');box.id='toasts';box.setAttribute('role','status');
    box.setAttribute('aria-live','polite')}
  if(typeof popsAdd==='function')popsAdd(box);else if(!box.isConnected)document.body.appendChild(box);
  // the glyph a caller wrote ("✓ saved") is now the icon; the words stay as written
  const kind=toastKind(t,act),words=String(t==null?'':t).replace(/^\s*[✓✔✗✕✖⚠]\s*/,'');
  const again=[...box.children].find(d=>d._words===words&&!d._gone);
  if(again&&!act.key){again._again();return again}
  if(act.key)[...box.children].forEach(d=>{if(d.dataset.key===act.key)d.remove()});
  const d=document.createElement('div');d.className='toast k-'+kind;d._words=words;
  if(act.key)d.dataset.key=act.key;
  if(kind==='err')d.setAttribute('role','alert');
  const has=!!(act.label&&typeof act.go==='function');
  // as long as it takes to read, and time to reach for the button when there is one
  const read=Math.min(9000,Math.max(3200,1800+words.length*48));
  const ms=act.ms||Math.max(read,kind==='err'?7000:0,has?8000:0),waits=ms>=60000;
  d.style.setProperty('--toast-ms',ms+'ms');
  d.innerHTML=`<i class="toast-ic" aria-hidden="true"><svg viewBox="0 0 24 24" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="${TOAST_IC[kind]}"/></svg></i><span class="toast-t"></span>`;
  d.querySelector('.toast-t').textContent=words;
  let h=0,left=ms,started=Date.now(),n=1,held=false,tuck=0,ask=0;
  const run=()=>{clearTimeout(h);started=Date.now();h=setTimeout(leave,Math.max(900,left))};
  const hold=()=>{if(held)return;held=true;clearTimeout(h);left-=Date.now()-started;d.classList.add('held');d.classList.remove('tucked')};
  const free=()=>{if(!held||document.hidden)return;held=false;d.classList.remove('held');run()};
  const seen=()=>document.hidden?hold():free();
  const leave=()=>{clearTimeout(h);clearTimeout(tuck);clearInterval(ask);document.removeEventListener('visibilitychange',seen);
    if(!d.isConnected||d._gone)return;d._gone=true;
    const done=()=>d.remove();
    if(typeof Motion!=='undefined')Motion.run(d,[{transform:'none',opacity:1},{transform:'translateX(40px)',opacity:0}],{duration:180,easing:'cubic-bezier(.4,0,.7,.2)'}).finished.then(done);
    else done()};
  d._leave=leave;
  d._again=()=>{n++;let c=d.querySelector('.toast-n');if(!c){c=document.createElement('b');c.className='toast-n';d.querySelector('.toast-t').after(c)}
    c.textContent='×'+n;left=ms;if(!held)run();
    const bar=d.querySelector('.toast-bar');if(bar){bar.style.animation='none';void bar.offsetWidth;bar.style.animation=''}};
  if(has){
    const b=document.createElement('button');b.className='endbtn toast-act';b.textContent=act.label;
    b.onclick=()=>{leave();act.go()};d.classList.add('has-act');d.appendChild(b);
  }
  const x=document.createElement('button');x.className='toast-x';x.setAttribute('aria-label','Dismiss');x.textContent='✕';
  x.onclick=leave;d.appendChild(x);
  if(waits)tuck=setTimeout(()=>{if(!held)d.classList.add('tucked')},9000);      // it waits, without sitting on your work
  else{const bar=document.createElement('i');bar.className='toast-bar';bar.setAttribute('aria-hidden','true');d.appendChild(bar)}
  if(typeof act.until==='function')ask=setInterval(()=>{let end=false;try{end=act.until()}catch(e){}if(end)leave()},1000);
  d.onmouseenter=hold;d.onmouseleave=free;
  document.addEventListener('visibilitychange',seen);
  // a flick to the side sends it away, on a touch screen
  let x0=null;
  d.addEventListener('pointerdown',e=>{if(e.pointerType!=='mouse'){x0=e.clientX;hold()}});
  d.addEventListener('pointermove',e=>{if(x0!==null){const dx=e.clientX-x0;d.style.transform=Math.abs(dx)>6?`translateX(${dx}px)`:''}});
  const up=e=>{if(x0===null)return;const dx=e.clientX-x0;x0=null;if(Math.abs(dx)>70){d.remove();leave()}else{d.style.transform='';free()}};
  d.addEventListener('pointerup',up);d.addEventListener('pointercancel',up);
  box.prepend(d);
  // three at most: good news goes first, then the oldest without a button
  const list=()=>[...box.children].filter(c=>!c._gone);
  while(list().length>3){const l=list().reverse();
    (l.find(c=>c!==d&&!c.classList.contains('has-act')&&!c.classList.contains('k-err'))||l.find(c=>c!==d&&!c.classList.contains('has-act'))||l[0]).remove()}
  if(typeof Motion!=='undefined')Motion.run(d,[{transform:'translateX(40px)',opacity:0},{transform:'none',opacity:1}],{duration:220,easing:'cubic-bezier(.22,1,.36,1)'});
  if(document.hidden)hold();else run();
  return d;
}
const fmtBytes=b=>b>=1e12?(b/1e12).toFixed(2)+' TB':b>=1e9?(b/1e9).toFixed(1)+' GB':(b/1e6).toFixed(0)+' MB';

