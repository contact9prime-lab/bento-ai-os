/* ================= the kiosk face =================
   This machine's own screen as the Office, full screen, with the mic on: say the
   agent's name and what you want, and the answer is spoken while the office shows
   the agents doing the work. Asked for as "a kiosk mode as well where mic would be
   on and agents would be working in the office", for a Raspberry Pi with a screen.

   What decides it is agentos/face.py (`face.kiosk`, `face.wake`), read from
   /api/platform. Three rules:
   - Only the screen plugged into the machine gets it (not a remote browser), or a
     page opened with #kiosk. A phone looking at the same box keeps its desktop.
   - Hearing is the SERVER's (agentos/hearing.py): Chromium on a Pi has no key for
     the browser's own recogniser. The page records one utterance at a time (16 kHz
     WAV, cut at the pause) and posts it to /api/speech/hear. When nothing on the
     machine can understand speech, the kiosk says so and shows no live mic.
   - A turn here is an ordinary chat turn in its own thread (origin `kiosk`), so the
     gate, the approvals and the ledger are the ones every other turn gets. An
     approval card still floats over the kiosk.
   TUI: not applicable, a terminal has no office to show; `bento face` sets it.
   SUI: the chrome is hidden, so suiChrome() gives the bands back (00-sui.js). */
var KIOSK={on:false,cid:'',phase:'',line:'',heard:'',reply:'',follow:0,speaking:false,busy:false,
  stream:null,ctx:null,src:null,node:null,rec:null,chunks:[],pre:[],talking:false,quiet:0,started:0,
  floor:0.004,sending:false,muted:false,net:null,nets:[],netT:0,wifiOpen:false,wifiPick:'',wifiBusy:false,wifiErr:'',log:[],sideW:0};
var KIOSK_RATE=16000;          // what whisper.cpp and the OpenAI endpoint both want
var KIOSK_FOLLOW_MS=20000;     // after an answer, no name needed for a follow-up
var KIOSK_SILENCE_MS=900;      // a pause this long ends an utterance
var KIOSK_MIN_MS=450;          // shorter is a cough or a door
var KIOSK_MAX_MS=15000;        // longer is cut and sent (hearing.MAX_BYTES holds ~2 min)
var KIOSK_PRE_MS=300;          // kept from before the voice started, so the first word is whole

function kioskFace(){try{return (PLATFORM&&PLATFORM.face)||{}}catch(e){return {}}}
/* Is this the screen the kiosk face is for? */
function kioskWanted(){
  if(location.hash==='#kiosk')return true;
  const f=kioskFace();if(!f.kiosk)return false;
  try{if(sessionStorage.getItem('kiosk.left')==='1')return false}catch(e){}
  return !(typeof remoteClient==='function'&&remoteClient());
}
function kioskApply(){
  const want=kioskWanted();
  if(want&&!KIOSK.on)kioskStart();
  else if(!want&&KIOSK.on)kioskStop();
  else if(KIOSK.on)kioskPaint();
}
function kioskStart(){
  KIOSK.on=true;
  document.body.classList.add('kiosk');
  if(typeof applyDevice==='function'&&applyDevice()&&typeof phoneApply==='function')phoneApply();   // a kiosk is never the phone layout
  let hud=document.getElementById('kiosk-hud');
  if(!hud){hud=document.createElement('div');hud.id='kiosk-hud';document.body.appendChild(hud)}
  hud.innerHTML=`<div class="kh-who">${typeof avatarImg==='function'?avatarImg('@agent','kh-face'):''}
      <div class="kh-txt"><b class="kh-name"></b><span class="kh-line"></span></div><span class="kh-hub" hidden></span></div>
    <div class="kh-log" role="log" aria-live="polite" aria-label="The conversation"></div>
    <div class="kh-heard" hidden></div><div class="kh-reply" hidden></div>
    <form class="kh-type" hidden><input class="kh-in" autocomplete="off" enterkeyhint="send" aria-label="Type a message">
      <button type="submit" class="kh-send">Send</button></form>
    <div class="kh-upd" hidden></div>
    <div class="kh-wifi" hidden></div>
    <div class="kh-acts"><button class="kh-net" hidden aria-label="Wi-Fi">Wi-Fi</button><button class="kh-mic" aria-label="Microphone"></button>
      <button class="kh-key" aria-label="Type instead">⌨ Type</button>
      <button class="kh-leave" aria-label="Leave the kiosk">Leave</button></div>`;
  hud.querySelector('.kh-mic').onclick=()=>kioskMicTap();
  hud.querySelector('.kh-net').onclick=()=>{KIOSK.wifiOpen=!KIOSK.wifiOpen;KIOSK.wifiPick='';KIOSK.wifiErr='';
    if(KIOSK.wifiOpen)kioskNet(true);kioskWifiPaint()};
  // a keyboard is another way in: the answer still comes here, in the band, and nothing
  // opens unless the agent shows something
  hud.querySelector('.kh-key').onclick=()=>{KIOSK.typing=!KIOSK.typing;kioskPaint();
    if(KIOSK.typing)hud.querySelector('.kh-in').focus()};
  hud.querySelector('.kh-type').onsubmit=e=>{e.preventDefault();const i=hud.querySelector('.kh-in'),t=i.value.trim();
    if(!t||KIOSK.busy)return;i.value='';KIOSK.heard=t;kioskAsk(t)};
  hud.querySelector('.kh-in').onkeydown=e=>{if(e.key==='Escape'){KIOSK.typing=false;kioskPaint()}};
  hud.querySelector('.kh-leave').onclick=()=>kioskLeave();
  // one drawer of the office state at a time (officeSceneAttach): an open Office
  // window would keep the scene empty behind it, and windows are hidden here
  if(typeof OFFICE!=='undefined'&&OFFICE.w&&!OFFICE.w.scene&&typeof closeWin==='function')closeWin(OFFICE.w);
  if(typeof officeSceneStart==='function'){
    if(typeof OFFICE_SCENE!=='undefined'&&OFFICE_SCENE.on)officeSceneResize();else officeSceneStart();
  }
  if(typeof suiSyncStruts==='function')suiSyncStruts();
  addEventListener('resize',kioskSide);
  kioskSide();
  kioskPaint();
  if(typeof kfaceLoad==='function')kfaceLoad();
  kioskHistory();
  kioskListen();
  kioskNet(false);
}
/* A landscape screen gets the chat as a column on the right, the whole height, with the
   conversation so far in it; the Office takes what is left. Asked for as "the Zero look and
   feel has to be a big screen view of chat on the right". A tall or narrow screen keeps the
   band at the bottom, where a column would leave the office a sliver. */
function kioskSideWanted(){return (typeof kfaceLayout!=='function'||kfaceLayout()==='chat')
  &&innerWidth>=640&&innerWidth/Math.max(1,innerHeight)>=1.15}
function kioskSide(){
  if(!KIOSK.on)return;
  const on=kioskSideWanted();
  if(document.body.classList.contains('kiosk-side')===on&&KIOSK.sideW===innerWidth)return;
  KIOSK.sideW=innerWidth;
  document.body.classList.toggle('kiosk-side',on);
  KIOSK.hudH=-1;kioskPaint();
  if(typeof officeSceneResize==='function')officeSceneResize();
}
/* Today's conversation at this screen, so the column opens on what was said, not empty.
   On a Zero the turns run on its hub; this is the screen's own copy of them. */
async function kioskHistory(){
  const cid=await kioskThread();if(!cid)return;
  try{const d=await apiJSON('/api/conversations/'+encodeURIComponent(cid));
    KIOSK.log=(d.messages||[]).filter(m=>m.role==='user'||m.role==='assistant')
      .map(m=>({who:m.role==='user'?'you':'agent',text:String(m.content||'')})).slice(-KIOSK_LOG)}catch(e){KIOSK.log=[]}
  kioskPaint();
}
var KIOSK_LOG=40;             // messages the column keeps on screen
function kioskLogHTML(){
  const face=typeof avatarImg==='function'?avatarImg('@agent','kh-lf'):'';
  const rows=(KIOSK.log||[]).slice();
  // the turn in flight: what was heard, and the answer as it arrives
  if(KIOSK.busy){if(KIOSK.heard)rows.push({who:'you',text:KIOSK.heard});rows.push({who:'agent',text:KIOSK.reply||'',live:1})}
  if(!rows.length)return `<p class="kh-empty">${esc(agentName())} is here. Say its name, or type below.</p>`;
  return rows.map(r=>r.who==='you'?`<div class="kh-m you"><p>${esc(r.text)}</p></div>`
    :`<div class="kh-m agent${r.live?' live':''}">${face}<p>${r.text?esc(r.text.slice(-4000)):'<i class="kh-dots"><b></b><b></b><b></b></i>'}</p></div>`).join('');
}
function kioskStop(){
  KIOSK.on=false;
  clearTimeout(KIOSK.netT);KIOSK.wifiOpen=false;
  kioskMicOff();
  document.body.classList.remove('kiosk','kiosk-side');removeEventListener('resize',kioskSide);
  if(typeof applyDevice==='function'&&applyDevice()&&typeof phoneApply==='function')phoneApply();
  if(typeof kfaceStop==='function')kfaceStop();
  const strip=document.getElementById('kf-strip');if(strip)strip.remove();
  document.body.style.removeProperty('--kiosk-hud');KIOSK.hudH=0;
  const hud=document.getElementById('kiosk-hud');if(hud)hud.remove();
  if(KIOSK.cid&&typeof sinkOff==='function')sinkOff(KIOSK.cid);
  // the office scene stays only if the immersive look asked for it
  if(typeof officeSceneStop==='function'&&!(typeof IMMERSIVE!=='undefined'&&IMMERSIVE.on&&['office','hq','island'].includes(immersiveSceneNow())))officeSceneStop();
  else if(typeof officeSceneResize==='function')officeSceneResize();
  if(typeof suiSyncStruts==='function')suiSyncStruts();
}
/* Leave for this session. The setting stays on, so the screen comes back as a kiosk
   after a restart; turning it off for good is Settings → Appearance or `bento face`. */
function kioskLeave(){
  try{sessionStorage.setItem('kiosk.left','1')}catch(e){}
  if(location.hash==='#kiosk')history.replaceState(null,'',location.pathname+location.search);
  kioskStop();
}
function kioskShort(t){const s=String(t||'');const i=s.search(/[:.]\s/);return i>0?s.slice(0,i)+'.':s}
function kioskSay(line,phase){KIOSK.line=line||'';if(phase)KIOSK.phase=phase;kioskPaint()}
function kioskPaint(){
  const hud=document.getElementById('kiosk-hud');if(!hud)return;
  const name=agentName(),f=kioskFace(),hear=f.hear||{};
  hud.querySelector('.kh-name').textContent=name;
  // nothing that hears: say where to type, never "listening"
  const waiting=KIOSK.phase==='listening'&&!hear.engine?(KIOSK.reply?'Type again below.':(hear.line||'Type below.'))
    :KIOSK.phase==='listening'?(kioskFollowing()?'Listening. Go ahead.'
      :(f.wake==='always'?'Listening.':`Say “${kioskWakeWords()[0]||name}” and what you need.`)):'';
  const net=KIOSK.net,off=!!(net&&net.ok!==false&&!net.online&&!net.why);
  // no network outranks everything else the line could say: nothing works without it
  hud.querySelector('.kh-line').textContent=off?'No network. Tap Wi-Fi to join one.':(KIOSK.line||waiting);
  const nb=hud.querySelector('.kh-net');nb.hidden=!(off||KIOSK.wifiOpen);nb.classList.toggle('on',KIOSK.wifiOpen);
  const h=hud.querySelector('.kh-heard'),r=hud.querySelector('.kh-reply');
  h.hidden=!KIOSK.heard;h.textContent=KIOSK.heard?'“'+KIOSK.heard+'”':'';
  r.hidden=!KIOSK.reply;r.textContent=KIOSK.reply.slice(-600);
  r.scrollTop=r.scrollHeight;          // the newest words, as they are said, on a screen too short for all of them
  const mic=hud.querySelector('.kh-mic');
  const can=!!hear.engine;
  mic.hidden=!can;
  // with nothing that hears, typing is the way in, so the box is simply there
  const typing=KIOSK.typing||!can,form=hud.querySelector('.kh-type'),key=hud.querySelector('.kh-key');
  form.hidden=!typing;key.hidden=!can;key.classList.toggle('on',typing);
  const inp=hud.querySelector('.kh-in');inp.placeholder=`Type to ${name}…`;inp.disabled=!!KIOSK.busy;
  mic.className='kh-mic'+(KIOSK.muted?' off':'')+(KIOSK.talking?' live':'');
  mic.textContent=KIOSK.muted?'Mic off':(KIOSK.talking?'Hearing you':'Mic on');
  hud.dataset.phase=KIOSK.phase||'';
  const side=document.body.classList.contains('kiosk-side');
  const lg=hud.querySelector('.kh-log');
  if(lg&&side){const near=lg.scrollHeight-lg.scrollTop-lg.clientHeight<80,html=kioskLogHTML();
    if(lg.innerHTML!==html){lg.innerHTML=html;if(near||KIOSK.busy)lg.scrollTop=lg.scrollHeight}}
  // a Zero says where its words are worked: on its hub
  const hb=hud.querySelector('.kh-hub'),hub=typeof zeroFace==='function'&&zeroFace()?zeroHub():'';
  if(hb){hb.hidden=!hub;hb.textContent=hub?'◫ on '+hub:''}
  // the office ends where this band begins: measured, because the answer grows it (a
  // column on the right takes no height from it)
  const band=side?0:Math.ceil(hud.getBoundingClientRect().height)+24;
  if(KIOSK.hudH!==band){KIOSK.hudH=band;document.body.style.setProperty('--kiosk-hud',band+'px');
    if(typeof officeSceneResize==='function')officeSceneResize()}
}
function kioskFollowing(){return KIOSK.follow&&Date.now()<KIOSK.follow}

/* ---------------- hearing ---------------- */
async function kioskListen(){
  if(!KIOSK.on||KIOSK.muted)return;
  const hear=kioskFace().hear||{};
  // one short sentence on the screen; the long one (what to install, which key) is in Settings
  if(!hear.engine){kioskSay(kioskShort(hear.line)||'I can’t hear yet.','deaf');return}
  if(hear.engine==='browser')return kioskBrowserListen();
  if(KIOSK.stream){kioskSay('','listening');return}
  if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia){
    kioskSay('This browser cannot use a microphone.','deaf');return}
  try{
    KIOSK.stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
  }catch(e){kioskSay('The microphone was not allowed. Allow it for this page, then tap Mic on.','deaf');return}
  const AC=window.AudioContext||window.webkitAudioContext;
  KIOSK.ctx=new AC();
  KIOSK.src=KIOSK.ctx.createMediaStreamSource(KIOSK.stream);
  // ScriptProcessor rather than an AudioWorklet: a worklet is a module file of its own,
  // and the page is one bundle. 4096 frames is ~90 ms at 44.1 kHz, plenty for a pause.
  KIOSK.node=KIOSK.ctx.createScriptProcessor(4096,1,1);
  KIOSK.node.onaudioprocess=e=>kioskFrame(e.inputBuffer.getChannelData(0));
  KIOSK.src.connect(KIOSK.node);KIOSK.node.connect(KIOSK.ctx.destination);
  if(KIOSK.ctx.state==='suspended'){
    // a page may not start audio by itself until somebody touched it
    kioskSay('Tap anywhere to start listening.','asleep');
    const wake=()=>{document.removeEventListener('pointerdown',wake,true);
      KIOSK.ctx&&KIOSK.ctx.resume().then(()=>kioskSay('','listening'))};
    document.addEventListener('pointerdown',wake,true);
    return;
  }
  kioskSay('','listening');
}
function kioskMicOff(){
  try{KIOSK.node&&KIOSK.node.disconnect();KIOSK.src&&KIOSK.src.disconnect()}catch(e){}
  try{KIOSK.stream&&KIOSK.stream.getTracks().forEach(t=>t.stop())}catch(e){}
  try{KIOSK.ctx&&KIOSK.ctx.close()}catch(e){}
  try{KIOSK.rec&&KIOSK.rec.abort()}catch(e){}
  KIOSK.stream=KIOSK.ctx=KIOSK.src=KIOSK.node=KIOSK.rec=null;KIOSK.chunks=[];KIOSK.pre=[];KIOSK.talking=false;
}
function kioskMicTap(){
  KIOSK.muted=!KIOSK.muted;
  if(KIOSK.muted){kioskMicOff();kioskSay('The microphone is off.','muted')}
  else{KIOSK.line='';kioskListen()}
  kioskPaint();
}
/* One frame of audio: a voice starts when the level rises well over the room's own
   noise, and ends after a pause. Nothing is kept while the agent is speaking, so it
   never answers itself. */
function kioskFrame(data){
  if(!KIOSK.on||KIOSK.muted||KIOSK.speaking||KIOSK.sending)return;
  let sum=0;for(let i=0;i<data.length;i++)sum+=data[i]*data[i];
  const rms=Math.sqrt(sum/data.length),now=performance.now();
  const frame=new Float32Array(data);
  const on=rms>Math.max(0.012,KIOSK.floor*3.2);
  if(!KIOSK.talking){
    KIOSK.floor=KIOSK.floor*0.95+rms*0.05;
    KIOSK.pre.push(frame);
    const keep=Math.ceil(KIOSK_PRE_MS/1000*KIOSK.ctx.sampleRate/data.length);
    while(KIOSK.pre.length>keep)KIOSK.pre.shift();
    if(on){KIOSK.talking=true;KIOSK.started=now;KIOSK.quiet=0;KIOSK.chunks=KIOSK.pre.slice();KIOSK.pre=[];kioskPaint()}
    return;
  }
  KIOSK.chunks.push(frame);
  KIOSK.quiet=on?0:(KIOSK.quiet||now);
  const long=now-KIOSK.started;
  if((KIOSK.quiet&&now-KIOSK.quiet>KIOSK_SILENCE_MS)||long>KIOSK_MAX_MS){
    const chunks=KIOSK.chunks;KIOSK.chunks=[];KIOSK.talking=false;kioskPaint();
    if(long-(KIOSK.quiet?now-KIOSK.quiet:0)<KIOSK_MIN_MS)return;
    kioskSend(kioskWav(chunks,KIOSK.ctx.sampleRate));
  }
}
/* Float frames at the device's rate → 16 kHz mono 16-bit WAV. */
function kioskWav(chunks,rate){
  let n=0;chunks.forEach(c=>n+=c.length);
  const all=new Float32Array(n);let o=0;chunks.forEach(c=>{all.set(c,o);o+=c.length});
  const step=rate/KIOSK_RATE,len=Math.floor(n/step),pcm=new Int16Array(len);
  for(let i=0;i<len;i++){
    const a=Math.floor(i*step),b=Math.min(n,Math.floor((i+1)*step));
    let s=0;for(let j=a;j<b;j++)s+=all[j];
    const v=Math.max(-1,Math.min(1,s/Math.max(1,b-a)));pcm[i]=v<0?v*0x8000:v*0x7fff;
  }
  const buf=new ArrayBuffer(44+pcm.length*2),dv=new DataView(buf);
  const str=(p,s)=>{for(let i=0;i<s.length;i++)dv.setUint8(p+i,s.charCodeAt(i))};
  str(0,'RIFF');dv.setUint32(4,36+pcm.length*2,true);str(8,'WAVE');str(12,'fmt ');
  dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,1,true);
  dv.setUint32(24,KIOSK_RATE,true);dv.setUint32(28,KIOSK_RATE*2,true);dv.setUint16(32,2,true);dv.setUint16(34,16,true);
  str(36,'data');dv.setUint32(40,pcm.length*2,true);
  new Int16Array(buf,44).set(pcm);
  return new Blob([buf],{type:'audio/wav'});
}
async function kioskSend(wav){
  KIOSK.sending=true;kioskSay('Understanding…','hearing');
  let text='';
  try{
    const lang=String((typeof VOICE!=='undefined'&&VOICE.lang)||'').slice(0,5);
    const r=await fetch('/api/speech/hear?lang='+encodeURIComponent(lang),
      {method:'POST',headers:{'Content-Type':'audio/wav'},body:wav});
    const d=await r.json().catch(()=>({}));
    if(!r.ok){KIOSK.sending=false;kioskSay(d.error||('could not understand that ('+r.status+')'),'listening');return}
    text=String(d.text||'').trim();
    // Only an enrolled voice wakes this screen (voiceprint.py): the server says whether this
    // one matched. A voice it does not know is ignored, and one too short to judge is told so.
    if(d.voice&&d.voice.match!==true&&text){
      KIOSK.sending=false;
      kioskSay(d.voice.match===false?'That is not a voice I know, so I did not act on it.'
        :'I could not tell whose voice that was. Say a little more.','listening');
      return}
  }catch(e){KIOSK.sending=false;kioskSay('The machine could not be reached.','listening');return}
  KIOSK.sending=false;
  kioskHeard(text);
}
/* The browser's own recogniser, for a machine whose browser has one that works. */
function kioskBrowserListen(){
  const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SR){kioskSay('This browser has no speech recogniser. Choose whisper.cpp or OpenAI in Settings.','deaf');return}
  const rec=new SR();KIOSK.rec=rec;
  rec.lang=(typeof VOICE!=='undefined'&&VOICE.lang)||'en-IN';rec.continuous=false;rec.interimResults=false;
  rec.onresult=e=>{const t=[...e.results].map(r=>r[0].transcript).join(' ');kioskHeard(t)};
  rec.onerror=e=>{if(e.error==='network'||e.error==='not-allowed')
    kioskSay(e.error==='network'?'This browser cannot reach its speech service. Choose whisper.cpp or OpenAI in Settings.'
      :'The microphone was not allowed.','deaf')};
  rec.onend=()=>{KIOSK.rec=null;if(KIOSK.on&&!KIOSK.muted&&!KIOSK.speaking&&KIOSK.phase!=='deaf')setTimeout(kioskListen,400)};
  try{rec.start();kioskSay('','listening')}catch(e){}
}

/* ---------------- what was said ---------------- */
/* The words after the agent's name, or '' when the name was not said. "Hey Aria,
   what's on today" → "what's on today". Whole words, so "Ariadne" is not "Aria". */
function kioskAddressed(text,name){
  const norm=s=>String(s).toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g,'');
  const t=norm(text),n=norm(name).trim();if(!n)return null;
  const re=new RegExp('(^|[^\\p{L}\\p{N}])'+n.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?=$|[^\\p{L}\\p{N}])','u');
  const m=re.exec(t);if(!m)return null;
  return String(text).slice(m.index+m[0].length).replace(/^[\s,.:;!?-]+/,'').trim();
}
/* Everything this screen answers to (face.wake_words): the person's own wake word
   first, then the agent's name, which always works. */
function kioskWakeWords(){
  const w=(kioskFace().wake_words||[]).filter(Boolean);
  const n=agentName();
  return w.length?w:(n?[n]:[]);
}
/* The words after whichever wake word was said first, or null. */
function kioskAddressedAny(text){
  let best=null;
  for(const w of kioskWakeWords()){
    const after=kioskAddressed(text,w);if(after===null)continue;
    const at=String(text).toLowerCase().indexOf(String(w).toLowerCase());
    if(!best||(at>=0&&at<best.at))best={at:at<0?1e9:at,after};
  }
  return best?best.after:null;
}
function kioskHeard(text){
  text=String(text||'').trim();
  if(!text){kioskSay('','listening');return}
  const f=kioskFace(),name=agentName();
  let ask=text;
  if(f.wake!=='always'&&!kioskFollowing()){
    const after=kioskAddressedAny(text);
    if(after===null){kioskSay('','listening');return}         // not for us: nothing is kept
    if(!after){KIOSK.heard=text;KIOSK.follow=Date.now()+KIOSK_FOLLOW_MS;
      kioskSpeak('Yes?');return}
    ask=after;
  }
  KIOSK.heard=text;KIOSK.reply='';
  kioskAsk(ask);
}
async function kioskThread(){
  if(KIOSK.cid)return KIOSK.cid;
  const day=new Date().toISOString().slice(0,10);
  try{const s=JSON.parse(localStorage.getItem('kiosk.thread')||'{}');if(s.day===day&&s.cid)KIOSK.cid=s.cid}catch(e){}
  if(!KIOSK.cid){
    try{
      const d=await (await fetch('/api/conversations',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({origin:'kiosk',title:'At the screen · '+day,surface:'gui'})})).json();
      KIOSK.cid=d.id||'';
      try{localStorage.setItem('kiosk.thread',JSON.stringify({day,cid:KIOSK.cid}))}catch(e){}
    }catch(e){}
  }
  return KIOSK.cid;
}
async function kioskAsk(text){
  if(typeof ws==='undefined'||!ws||ws.readyState!==1){kioskSay('Not connected to the machine.','listening');return}
  const cid=await kioskThread();
  if(!cid){kioskSay('Could not start a conversation.','listening');return}
  KIOSK.busy=true;KIOSK.heard=KIOSK.heard||text;kioskSay(agentName()+' is working…','working');
  sinkOn(cid,{
    delta:(t,all)=>{KIOSK.reply=all||((KIOSK.reply||'')+t);kioskPaint()},
    error:ev=>{KIOSK.busy=false;KIOSK.reply='';kioskSay(String(ev.message||'something went wrong'),'listening')},
    end:()=>{KIOSK.busy=false;const said=KIOSK.reply;
      KIOSK.log=(KIOSK.log||[]).concat([{who:'you',text:text},{who:'agent',text:said||''}].filter(x=>x.text)).slice(-KIOSK_LOG);
      if(said.trim())kioskSpeak(said);else kioskSay('','listening')},
  });
  if(typeof voiceAddress==='function')text=voiceAddress(text);
  ws.send(JSON.stringify({type:'chat',text,conversation_id:cid,model:''}));
  if(typeof setRunning==='function')setRunning(true);
}
/* Spoken through the one door every voice uses (speakAs), with the mic deaf until it
   is finished, then a short window where no name is needed. */
function kioskSpeak(text){
  const clean=String(text||'').replace(/```[\s\S]*?```/g,' code block. ').replace(/[*_#`>|]/g,'').slice(0,900);
  KIOSK.speaking=true;KIOSK.chunks=[];KIOSK.talking=false;
  kioskSay(agentName()+' is speaking…','speaking');
  const done=()=>{KIOSK.speaking=false;KIOSK.follow=Date.now()+KIOSK_FOLLOW_MS;kioskSay('','listening');
    if(kioskFace().hear&&kioskFace().hear.engine==='browser'&&!KIOSK.rec)kioskListen()};
  if(typeof speakAs==='function')speakAs('@agent',clean,done);else done();
}

/* ---------------- one utterance, for the voice step ----------------
   The kiosk's own recorder, once: the same level rule, the same 900 ms pause and the
   same 16 kHz WAV, so what the voice step proves is what the kiosk will do. It
   resolves with the WAV, or rejects with a sentence: no microphone, not allowed, or
   nothing said. `onLevel(0..1)` drives a meter so the person can see it hears them. */
function micOnce(opts){
  opts=opts||{};
  const maxWait=opts.wait||9000,onLevel=opts.onLevel||(()=>{});
  return new Promise(async(resolve,reject)=>{
    if(!navigator.mediaDevices||!navigator.mediaDevices.getUserMedia)return reject(new Error('This browser cannot use a microphone.'));
    let stream;
    try{stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}})}
    catch(e){return reject(new Error('The microphone was not allowed. Allow it for this page and try again.'))}
    const AC=window.AudioContext||window.webkitAudioContext,ctx=new AC();
    try{if(ctx.state==='suspended')await ctx.resume()}catch(e){}
    const src=ctx.createMediaStreamSource(stream),node=ctx.createScriptProcessor(4096,1,1);
    let floor=0.004,talking=false,chunks=[],pre=[],quiet=0,started=0,done=false;
    const t0=performance.now();
    const stop=()=>{done=true;try{node.disconnect();src.disconnect()}catch(e){}
      try{stream.getTracks().forEach(t=>t.stop())}catch(e){}try{ctx.close()}catch(e){}};
    // the caller may stop it (Jarvis's mic button, Exit voice): the promise is left unsettled
    if(opts.ctl)opts.ctl.stop=()=>{if(!done)stop()};
    node.onaudioprocess=e=>{
      if(done)return;
      const data=e.inputBuffer.getChannelData(0);let sum=0;
      for(let i=0;i<data.length;i++)sum+=data[i]*data[i];
      const rms=Math.sqrt(sum/data.length),now=performance.now(),frame=new Float32Array(data);
      onLevel(Math.min(1,rms*12));
      const on=rms>Math.max(0.012,floor*3.2);
      if(!talking){
        floor=floor*0.95+rms*0.05;pre.push(frame);
        const keep=Math.ceil(KIOSK_PRE_MS/1000*ctx.sampleRate/data.length);
        while(pre.length>keep)pre.shift();
        if(on){talking=true;started=now;quiet=0;chunks=pre.slice();pre=[]}
        else if(now-t0>maxWait){stop();reject(new Error('I did not hear anything. Is the microphone plugged in and not muted?'))}
        return;
      }
      chunks.push(frame);quiet=on?0:(quiet||now);
      if((quiet&&now-quiet>KIOSK_SILENCE_MS)||now-started>KIOSK_MAX_MS){
        const rate=ctx.sampleRate;stop();onLevel(0);
        if(now-started-(quiet?now-quiet:0)<KIOSK_MIN_MS)return reject(new Error('That was too short. Say the name and a few words.'));
        resolve(kioskWav(chunks,rate));
      }
    };
    src.connect(node);node.connect(ctx.destination);
  });
}
/* Record one utterance and ask this machine whether it heard its wake word.
   Shared by the voice step and Settings' Test button, so both prove the same thing. */
/* A voice print (voiceprint.py), for whoever is signed in: say the wake word three times. Each
   recording becomes numbers on the server and is thrown away; the print stays in that person's
   own home. Used by the setup step and by Settings → Voice. `fresh` starts the print over.
   TUI: `bento face print`. SUI: the same page; the host grants the microphone to it. */
var VOICEPRINT={busy:false};
async function voicePrintLoad(){try{return await apiJSON('/api/voiceprint')}catch(e){return {available:false,line:String(e.message||e),samples:0,need:3}}}
async function voicePrintSample(out,meter,fresh){
  const say=(t,c)=>{if(out){out.textContent=t;out.className='mut '+(c||'')}};
  say('Listening… say it now.');
  let wav;
  try{wav=await micOnce({onLevel:v=>{if(meter)meter.style.width=Math.round(v*100)+'%'}})}
  catch(e){say(String(e.message||e),'warn');return null}
  say('Taking your voice print…');
  const lang=String((typeof VOICE!=='undefined'&&VOICE.lang)||'').slice(0,5);
  let d;
  try{const r=await fetch('/api/voiceprint/enroll?lang='+encodeURIComponent(lang)+(fresh?'&fresh=1':''),
      {method:'POST',headers:{'Content-Type':'audio/wav'},body:wav});
    d=await r.json().catch(()=>({}));if(!r.ok){say(d.error||('could not use that ('+r.status+')'),'warn');return null}}
  catch(e){say('The machine could not be reached.','warn');return null}
  say(d.enrolled?`✓ Saved. ${d.samples} recordings make your voice print.`:`✓ ${d.samples} of ${d.need}. Say it again.`,'ok');
  return d;
}
/* The block both faces draw. `again` repaints whoever asked. */
function voicePrintHTML(v,word){
  const n=v.samples||0,need=v.need||3;
  if(!v.available)return `<div class="vp"><b>Your voice print</b>
    <p class="mut">Lets only your voice wake this screen. It needs a speaker model on this machine first.</p>
    <div class="sp-row"><button class="endbtn" data-vp="install">Install it here</button>
      <span class="mut">about 70 MB, Apache-2.0, runs on this machine</span></div></div>`;
  return `<div class="vp"><b>Your voice print</b>
    <p class="mut">${esc(v.line||'')} ${typeof pInfo==='function'?pInfo('It filters who can wake the screen. It never signs anybody in, and a recording of you could pass it. The print is kept in your own home on this machine; the recordings are not kept.'):''}</p>
    <div class="vp-dots" role="img" aria-label="${n} of ${need} recordings">${Array.from({length:need},(_,i)=>`<i class="${i<n?'on':''}"></i>`).join('')}</div>
    <p>Press the button and say: <b>“${esc(word)}, good morning.”</b></p>
    <div class="ob-meter"><i data-vp-meter></i></div>
    <p class="mut" data-vp-out aria-live="polite"></p>
    <div class="sp-row"><button class="wiz-next" data-vp="record">${n>=need?'Record once more':n?'Record again':'Record my voice'}</button>
      ${n?`<button class="endbtn" data-vp="fresh">Start over</button><button class="endbtn" data-vp="forget">Delete my voice print</button>`:''}</div>
    ${v.enrolled?`<label class="ck vp-only"><input type="checkbox" data-vp="only" ${v.only?'checked':''}> Only my voice wakes this screen</label>`:''}
    ${v.idle?'<p class="mut warn">The filter is on, but it is not running yet.</p>':''}</div>`;
}
function voicePrintWire(box,again){
  const q=s=>box.querySelector(s),out=q('[data-vp-out]'),meter=q('[data-vp-meter]');
  const rec=async fresh=>{if(VOICEPRINT.busy)return;VOICEPRINT.busy=true;
    const d=await voicePrintSample(out,meter,fresh);VOICEPRINT.busy=false;
    if(d)setTimeout(again,d.enrolled?1600:900)};
  box.querySelectorAll('[data-vp]').forEach(b=>{const a=b.dataset.vp;
    if(a==='install')b.onclick=async()=>{b.disabled=true;b.textContent='Installing… (a minute or two)';
      try{await installComponent('voice-print')}finally{again()}};
    if(a==='record')b.onclick=()=>rec(false);
    if(a==='fresh')b.onclick=()=>rec(true);
    if(a==='forget')b.onclick=async()=>{await fetch('/api/voiceprint',{method:'DELETE'});toast('Your voice print was deleted.');again()};
    if(a==='only')b.onchange=async()=>{const r=await fetch('/api/voiceprint',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({only:b.checked})});
      const d=await r.json().catch(()=>({}));if(!r.ok)toast(d.error||'could not change that',{kind:'err'});again()};
  });
}
async function voiceWakeTest(out,meter){
  const say=(t,c)=>{if(out){out.textContent=t;out.className='mut '+(c||'')}};
  const f=kioskFace(),hear=f.hear||{};
  if(!hear.engine){say(hear.line||'Nothing on this machine can understand speech yet.','warn');return null}
  let body,headers;
  if(hear.engine==='browser'){
    const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
    if(!SR){say('This browser has no speech recogniser. Choose whisper.cpp or OpenAI below.','warn');return null}
    say('Listening…');
    const text=await new Promise(res=>{const r=new SR();r.lang=(typeof VOICE!=='undefined'&&VOICE.lang)||'en-IN';
      r.onresult=e=>res([...e.results].map(x=>x[0].transcript).join(' '));r.onerror=()=>res('');r.onend=()=>res('');
      try{r.start()}catch(e){res('')}});
    body=JSON.stringify({text});headers={'Content-Type':'application/json'};
  }else{
    say('Listening… say it now.');
    let wav;
    try{wav=await micOnce({onLevel:v=>{if(meter)meter.style.width=Math.round(v*100)+'%'}})}
    catch(e){say(String(e.message||e),'warn');return null}
    say('Understanding…');
    body=wav;headers={'Content-Type':'audio/wav'};
  }
  const lang=String((typeof VOICE!=='undefined'&&VOICE.lang)||'').slice(0,5);
  let d;
  try{const r=await fetch('/api/face/wake-test?lang='+encodeURIComponent(lang),{method:'POST',headers,body});
    d=await r.json().catch(()=>({}));if(!r.ok){say(d.error||('could not test that ('+r.status+')'),'warn');return null}}
  catch(e){say('The machine could not be reached.','warn');return null}
  if(!d.text){say('I heard sound but no words. Try again a little closer.','warn');return d}
  if(!d.matched){say(`I heard “${d.text}”, but not ${d.words.map(w=>'“'+w+'”').join(' or ')}. Try again.`,'warn');return d}
  say(`✓ I heard “${d.text}”.`,'ok');
  if(typeof speakAs==='function')speakAs('@agent',d.after?`Yes, I heard you. You said: ${d.after}`:'Yes, I heard you.');
  if(typeof loadPlatform==='function')loadPlatform();
  return d;
}

/* ---------------- Settings → Appearance → On this screen ---------------- */
/* One agent, the kiosk, what it listens for, and what understands speech, from
   /api/face (admin only on a machine with accounts: a screen is the machine's). */
async function faceSettingsPaint(){
  const box=document.getElementById('s-face');if(!box)return;
  let d;try{d=await apiJSON('/api/face')}catch(e){box.innerHTML=`<div class="prow"><div class="pl"><small>${esc(String(e.message||e))}</small></div></div>`;return}
  const hear=d.hear||{};
  box.innerHTML=[
    pRow('One agent on screen',pSelect('s-face-buddy',[['auto','Auto: in Light mode'],['on','On'],['off','Off']],d.buddy_setting||'auto'),
      {desc:'Draws only your agent in the Office and on the desktop.',
       more:'Specialists still work. Their work lights your agent instead. Auto turns it on in Light mode, which a Raspberry Pi gets by itself.',
       f:'buddy one agent single light mode raspberry pi office crew'}),
    pRow('Kiosk',pSwitch('s-face-kiosk',!!d.kiosk),
      {desc:'This machine’s own screen shows the Office and listens.',
       more:'Only the screen plugged into this machine. A phone or another browser keeps the desktop. Add #kiosk to the address to try it anywhere.',
       f:'kiosk mic microphone always listening screen office raspberry pi wake word'}),
    faceScreenRow(d.screen),
    pRow('Faces','<div id="s-faces" class="kf-settings"><span class="mut">…</span></div>',
      {desc:'What the kiosk shows: the chat, the Office, a clock, a dashboard of widgets, or one of your own.',stack:true,
       more:'On the screen itself, tap ◐ or swipe sideways to change face. A widget you build in App Studio can go on a face too.',
       f:'faces face widgets dashboard clock ambient kiosk layout build widget pi screen'}),
    pRow('The kiosk listens for',pSelect('s-face-wake',[['name','Its wake word'],['always','Everything it hears']],d.wake||'name'),
      {desc:'With a wake word, anything else said in the room is ignored.',f:'wake word name always listening'}),
    pRow('Wake word',`<input id="s-face-word" maxlength="32" placeholder="${esc(agentName())}" value="${esc(d.wake_word||'')}">`,
      {desc:'Your agent’s name always works. Add one of your own if you like.',
       more:'A few words said in one breath, like “Hey Bento”.',f:'wake word hey phrase custom name'}),
    pRow('Test the wake word',`<button class="endbtn" id="s-face-test">Test it</button>`,
      {desc:esc(d.heard&&d.heard.at?`Last heard: “${d.heard.text||d.heard.word}”`:'Say the wake word and a question.'),
       f:'test microphone mic wake word voice hear check'}),
    // what understands speech is set under Voice (hearSettingsPaint); the kiosk
    // only says whether it can hear, and where to fix it when it cannot
    hear.engine?'':pRow('Hearing',`<button class="endbtn" id="s-face-voiceset">Voice settings</button>`,
      {desc:esc(hear.line||'Nothing here can understand speech yet.'),f:'kiosk hear speech to text voice'}),
  ].join('');
  if(typeof faceFacesPaint==='function')faceFacesPaint();
  const put=async body=>{
    const r=await fetch('/api/face',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json().catch(()=>({}));
    if(!r.ok||j.error){toast(j.error||'could not save that');faceSettingsPaint();return}
    toast('✓ '+(j.description||'saved'));
    try{sessionStorage.removeItem('kiosk.left')}catch(e){}
    if(typeof loadPlatform==='function')await loadPlatform();
    faceSettingsPaint();
  };
  box.querySelector('#s-face-buddy').onchange=e=>put({buddy:e.target.value});
  box.querySelector('#s-face-kiosk').onchange=e=>put({kiosk:e.target.checked});
  box.querySelector('#s-face-wake').onchange=e=>put({wake:e.target.value});
  const sb=box.querySelector('#s-face-screen');if(sb)sb.onclick=()=>faceScreenGo(sb,d.screen);
  box.querySelector('#s-face-word').onchange=e=>put({wake_word:e.target.value.trim()});
  const hb=box.querySelector('#s-face-voiceset');if(hb)hb.onclick=()=>settingsGo('voice');
  box.querySelector('#s-face-test').onclick=async e=>{
    const b=e.target,row=b.closest('.prow'),out=row&&row.querySelector('small');
    b.disabled=true;await voiceWakeTest(out);b.disabled=false;
  };
}
/* Open on this screen at start (screen.py): the kiosk drawn by this machine itself, by a
   desktop autostart or by cage on a machine with no desktop. Not offered off Linux. */
function faceScreenRow(st){
  st=st||{};if(!st.road)return '';
  const need=(st.missing||[]).length?` It installs ${st.missing.join(' and ')} first.`:'';
  return pRow('Open at start',`<button class="endbtn" id="s-face-screen">${st.on?'Turn off':'Turn on'}</button>`,
    {desc:esc(st.words||''),
     more:(st.why?st.why[0].toUpperCase()+st.why.slice(1)+'.':'')+need+' Turning it on lists every change first.',
     f:'open at start boot screen kiosk raspberry pi cage chromium hdmi display start'});
}
async function faceScreenGo(b,st){
  st=st||{};const on=!st.on;
  if(on&&!await osConfirm('Open Bento on this screen at start?',
    (st.road==='console'?'tty1 shows Bento instead of a login prompt, drawn by cage and Chromium.':
     'Bento opens full screen when the desktop logs in.')+((st.missing||[]).length?` ${st.missing.join(' and ')} will be installed.`:''),
    {confirmText:'Turn on'}))return;
  b.disabled=true;b.textContent=on?'Turning on…':'Turning off…';
  try{
    const r=await fetch('/api/screen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({on})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){
      toast(j.error||'could not change that',{kind:'err'});
      const row=b.closest('.prow'),out=row&&row.querySelector('small');
      if(out&&(j.needs||[]).length)out.textContent='Run this on the machine: '+j.needs.join('  ·  ');
      b.disabled=false;b.textContent=on?'Turn on':'Turn off';return}
    toast('✓ '+((j.screen||{}).words||'done'));
  }catch(e){toast(String(e.message||e),{kind:'err'})}
  faceSettingsPaint();
}
/* Settings → Voice → Listening: what understands speech on this machine, for the
   kiosk, the wake-word test and the mic. It lived under Appearance → On this screen,
   which is not where anybody looks for speech to text. Saved through /api/face, the
   same setting as before (face.py `hear`). */
async function hearSettingsPaint(){
  const box=document.getElementById('s-hear');if(!box)return;
  let d;try{d=await apiJSON('/api/face')}catch(e){box.innerHTML=`<div class="prow"><div class="pl"><small>${esc(String(e.message||e))}</small></div></div>`;return}
  const hear=d.hear||{};
  box.innerHTML=[
    pRow('Understanding speech',pSelect('s-face-hear',hearChoices(),hear.setting||'auto'),
      {desc:esc(hear.line||''),
       more:'Auto uses whisper.cpp when it is here, then the voice service above, then a free Groq or Gemini key under AI providers. Claude Code, Codex and the other agent apps can\u2019t turn speech into words for Bento.',
       f:'speech to text whisper openai elevenlabs google groq gemini free transcribe hearing stt'}),
    hear.engine?'':pRow('Make it hear',hearFixHTML(hear,'s-hear'),
      {desc:'A free Groq or Gemini key is the quickest way.',f:'install whisper voice key hear groq gemini free'}),
    '<div class="ghint" id="s-vp"></div>',
  ].join('');
  // your voice print (voiceprint.py): the same block the setup step draws
  const vpPaint=async()=>{const el=document.getElementById('s-vp');if(!el)return;
    const words=(d.wake_words||[]).filter(Boolean);
    el.innerHTML=voicePrintHTML(await voicePrintLoad(),words[0]||agentName());voicePrintWire(el,vpPaint)};
  vpPaint();
  box.querySelector('#s-face-hear').onchange=async e=>{
    const r=await fetch('/api/face',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({hear:e.target.value})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok||j.error)toast(j.error||'could not save that');else setSavedMark(true);
    hearSettingsPaint();
  };
  hearFixWire(box,'s-hear',hearSettingsPaint);
}
addEventListener('hashchange',()=>{if(location.hash==='#kiosk')try{sessionStorage.removeItem('kiosk.left')}catch(e){}
  if(typeof kioskApply==='function')kioskApply()});

/* What understands speech, one list for Settings and the setup step. The voice
   services are the ones under Settings → Voice: a key that speaks also hears. */
function hearChoices(){
  return [['auto','Auto'],['whisper.cpp','whisper.cpp on this machine'],['groq','Groq (free)'],
          ['gemini','Gemini (free)'],['elevenlabs','ElevenLabs'],['openai','OpenAI'],['google','Google Cloud'],
          ['browser','This browser']];
}
/* The keys that hear. Groq and Gemini are AI providers with a free allowance (saved there,
   checked first, the brain left alone); the rest are voice services (saved under Voice,
   where the same key makes the agents speak). */
var HEAR_KEYS=[['groq','Groq (free)','groq'],['gemini','Gemini (free)','google'],
  ['elevenlabs','ElevenLabs',''],['openai','OpenAI',''],['google','Google Cloud','']];
/* The two fixes for a machine that cannot hear, side by side: a voice key (the Voice
   engine in AI providers, where the same key makes the agents speak) and whisper.cpp installed here
   (components.py, with its licence and command shown before anything runs). */
function hearFixHTML(hear,pre){
  const inst=(hear.install||[]).includes('whisper-cpp');
  return `<div class="sp-row"><select id="${pre}-keng" aria-label="Which service">${HEAR_KEYS
      .map(([v,l])=>`<option value="${v}">${esc(l)}</option>`).join('')}</select>
    ${typeof secretField==='function'?secretField(pre+'-key','paste its API key'):`<input id="${pre}-key" placeholder="paste its API key">`}
    <button class="endbtn" id="${pre}-keygo">Use it</button></div>
    <p class="mut" id="${pre}-keyhow">Get a free key at console.groq.com/keys or aistudio.google.com/apikey. No card.</p>
    ${inst?`<div class="sp-row"><button class="endbtn" id="${pre}-whisper">Install whisper.cpp here</button>
      <span class="mut">free, private, about 150 MB</span></div>`:''}`;
}
function hearFixWire(box,pre,after,say){
  say=say||((t,k)=>toast(t,{kind:k==='warn'?'warn':'ok'}));
  const g=box.querySelector('#'+pre+'-keygo');
  if(g)g.onclick=async()=>{
    const eng=box.querySelector('#'+pre+'-keng').value,k=(box.querySelector('#'+pre+'-key').value||'').trim();
    if(!k)return say('paste the key first','warn');
    const row=HEAR_KEYS.find(x=>x[0]===eng)||[];
    g.disabled=true;g.textContent='Checking…';
    try{
      if(row[2]){
        const d=await apiJSON('/api/setup/check-key',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({provider:row[2],key:k,save:true,brain:false})});
        if(!d.ok)return say(d.error||'that key didn\u2019t work','warn');
        say('\u2713 saved under AI providers. '+row[1].replace(' (free)','')+' understands speech now.','ok');
      }else{
        await apiJSON('/api/speech',{method:'PUT',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({engine:eng,keys:{[eng]:k}})});
        if(typeof SPEECH!=='undefined'){SPEECH.loaded=false;SPEECH.warned=false}
        say('\u2713 saved under Voice. Your agents speak with it too.','ok');
      }
    }catch(e){return say(String(e.message||e),'warn')}
    finally{g.disabled=false;g.textContent='Use it'}
    if(typeof loadPlatform==='function')try{await loadPlatform()}catch(e){}   // the voice panel reads it
    if(typeof after==='function')after()};
  const w=box.querySelector('#'+pre+'-whisper');
  if(w)w.onclick=async()=>{w.disabled=true;w.textContent='Installing… (a few minutes)';
    try{await installComponent('whisper-cpp')}finally{if(typeof after==='function')after()}};
}

/* ---------------- Wi-Fi, from the kiosk ----------------
   The desktop's own network menu is under the kiosk, and a Pi that boots without its Wi-Fi
   had no way back ("I am not able to connect to wifi when it loads"). Checked every 20 s on a
   timer while the kiosk is on (not a frame loop); the panel scans only when it is open. */
var KIOSK_NET_MS=20000;
async function kioskNet(scan){
  clearTimeout(KIOSK.netT);
  if(!KIOSK.on)return;
  try{KIOSK.net=await apiJSON('/api/wifi'+(scan?'?scan=1':''))}catch(e){KIOSK.net=null}
  // the list is kept until a new scan: a status-only check must not forget which one is open
  if(KIOSK.net&&KIOSK.net.networks)KIOSK.nets=KIOSK.net.networks;
  if(!KIOSK.on)return;
  kioskPaint();if(KIOSK.wifiOpen)kioskWifiPaint();
  KIOSK.netT=setTimeout(()=>kioskNet(KIOSK.wifiOpen&&!KIOSK.wifiPick),KIOSK_NET_MS);
}
function kioskWifiPaint(){
  const box=document.querySelector('#kiosk-hud .kh-wifi');if(!box)return;
  box.hidden=!KIOSK.wifiOpen;
  if(!KIOSK.wifiOpen){kioskPaint();return}
  const net=KIOSK.net||{},list=KIOSK.nets||[];
  if(net.why){box.innerHTML=`<p class="kh-wifi-why">${esc(net.why)}</p>`;kioskPaint();return}
  if(KIOSK.wifiPick){
    const n=list.find(x=>x.ssid===KIOSK.wifiPick)||{secure:true};
    box.innerHTML=`<form class="kh-wifi-join"><b>${esc(KIOSK.wifiPick)}</b>
      ${n.secure?`<input class="kh-wifi-pw" type="text" autocomplete="off" data-lpignore="true" placeholder="Password" aria-label="Wi-Fi password">`:''}
      <button type="submit" class="kh-send"${KIOSK.wifiBusy?' disabled':''}>${KIOSK.wifiBusy?'Joining…':'Join'}</button>
      <button type="button" class="kh-wifi-back">Back</button>
      ${KIOSK.wifiErr?`<span class="kh-wifi-err">✗ ${esc(KIOSK.wifiErr)}</span>`:''}</form>`;
    box.querySelector('.kh-wifi-back').onclick=()=>{KIOSK.wifiPick='';KIOSK.wifiErr='';kioskWifiPaint()};
    const pw=box.querySelector('.kh-wifi-pw');if(pw&&!KIOSK.wifiBusy)pw.focus();
    box.querySelector('form').onsubmit=async e=>{e.preventDefault();if(KIOSK.wifiBusy)return;
      KIOSK.wifiBusy=true;KIOSK.wifiErr='';const password=pw?pw.value:'';kioskWifiPaint();
      try{const r=await fetch('/api/wifi/connect',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({ssid:KIOSK.wifiPick,password})});
        const d=await r.json().catch(()=>({}));
        if(!r.ok)throw new Error(d.error||'could not join');
        KIOSK.wifiOpen=false;KIOSK.wifiPick='';KIOSK.net=d.status||KIOSK.net;
        toast('✓ Joined '+(d.ssid||'the network'));
      }catch(err){KIOSK.wifiErr=String(err.message||err)}
      KIOSK.wifiBusy=false;kioskWifiPaint();kioskNet(false)};
    kioskPaint();return}
  box.innerHTML=list.length?`<div class="kh-wifi-list">${list.map(n=>`<button class="kh-wifi-n${n.in_use?' on':''}" data-ssid="${esc(n.ssid)}">
      <span>${esc(n.ssid)}</span><small>${n.secure?'🔒 ':''}${n.signal}%</small></button>`).join('')}</div>`
    :`<p class="kh-wifi-why">Looking for networks…</p>`;
  box.querySelectorAll('.kh-wifi-n').forEach(b=>b.onclick=()=>{KIOSK.wifiPick=b.dataset.ssid;KIOSK.wifiErr='';kioskWifiPaint()});
  kioskPaint();
}

/* A newer Bento, on the machine's own screen: the desktop's update card is hidden under the
   kiosk, so the offer and the progress are here. Asked for as "the Pi can check the update and
   ask the users to update itself". Installing goes through /api/update, which only this screen
   (loopback) may start, without the test suite: a Pi 3 would take most of an hour over it. */
function kioskUpdate(ev){
  const hud=document.getElementById('kiosk-hud');if(!hud)return;
  const box=hud.querySelector('.kh-upd');if(!box)return;
  if(ev.type==='update_progress'){box.hidden=false;box.innerHTML=`<span>⟳ ${esc(ev.message||'updating…')}</span>`;return}
  if(!ev.update_available)return;
  box.hidden=false;
  box.innerHTML=`<span>A newer Bento is ready${ev.latest&&ev.latest!==ev.current?' ('+esc(ev.latest)+')':''}.</span>
    <button class="kh-upd-go">Update</button><button class="kh-upd-x" aria-label="Not now">Later</button>`;
  box.querySelector('.kh-upd-x').onclick=()=>{box.hidden=true};
  box.querySelector('.kh-upd-go').onclick=async()=>{box.innerHTML='<span>⟳ updating…</span>';
    const r=await fetch('/api/update',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({run_tests:false})})
      .then(x=>x.json()).catch(e=>({error:String(e)}));
    if(r.error)box.innerHTML=`<span>✗ ${esc(r.error)}</span>`};
}

/* A schedule made at this screen, worked on the hub, said here (server._zero_say_from_hub). It
   joins the conversation column and is spoken unless the mic is muted; off the kiosk it is a toast. */
function kioskScheduled(ev){
  const text=String(ev.text||'').trim();if(!text)return;
  if(!KIOSK.on){toast('⏱ '+(ev.title||'A schedule')+': '+text.slice(0,140));return}
  KIOSK.log=(KIOSK.log||[]).concat([{who:'agent',text:'⏱ '+(ev.title||'')+'\n'+text}]).slice(-KIOSK_LOG);
  KIOSK.reply=text;KIOSK.heard='⏱ '+(ev.title||'A schedule');kioskPaint();
  if(!KIOSK.busy&&!KIOSK.muted)kioskSpeak(text);
}
