/* The tour: the camera walks the Town, room by room, and says what is happening in each.

   Asked for as "people should be able to take the tour of what's happening". What is said comes
   from /api/office/tour (agentos/towntour.py): the runs, approvals and schedules the board counts,
   so the tour is never a script. It is asked again at every stop, so a stop says what is true when
   you reach it. The rooms with something on come first.

   It moves on by itself, and Pause, Back and Next are always there; with reduced motion it waits
   for Next. Reading aloud is off until pressed, because the tour names your work. It changes
   nothing: "Look inside" opens the room the way a tap does. Every word is set as text.

   Faces: this, in the Town; "take the tour" in the prompt bar or by voice (05b-places.js);
   `bento office tour` in a terminal. */
var TT={el:null,stops:[],i:0,on:false,play:false,loud:false,timer:0,n:0,back:null};
async function ttOpen(){
  if(TG.on||TT.on||!await tgBring('take the tour'))return;
  if(TW.el)twClose();
  let d;try{d=await apiJSON('/api/office/tour')}catch(e){toast('The tour could not start: '+(e.message||e),{kind:'err'});return}
  if(TT.on||TG.on)return;
  TT.on=true;TT.stops=d.stops||[];TT.i=0;TT.play=!OFFICE.static;TT.loud=false;TT.back=document.activeElement;
  const e=TT.el=tgE('section','tt',null,{role:'dialog','aria-label':'Tour of the town',tabindex:'-1'});
  e.onkeydown=ev=>{const k={Escape:ttClose,ArrowRight:()=>ttGo(1),ArrowLeft:()=>ttGo(-1)}[ev.key];if(k){ev.preventDefault();ev.stopPropagation();k()}};
  document.body.append(e);document.body.classList.add('tt-on');tourPaint();e.focus();ttStand();
}
function ttClose(){
  if(!TT.on)return;TT.on=false;TT.n++;clearTimeout(TT.timer);if(TT.loud)speechStop();TT.loud=false;
  TT.el.remove();TT.el=null;document.body.classList.remove('tt-on');OF3.padSig=of3PadSig();OF3.fit=tuFront(of3FitView);of3Focus(null);
  if(TT.back&&TT.back.isConnected)TT.back.focus();
}
/* To another stop, with what is true there now. The order stays the one the tour began with. */
async function ttGo(d){
  const to=TT.i+d;if(!TT.on||to<0)return;if(to>=TT.stops.length)return ttClose();
  clearTimeout(TT.timer);if(TT.loud)speechStop();TT.i=to;const n=++TT.n;ttStand();
  try{const now=await apiJSON('/api/office/tour');if(!TT.on||n!==TT.n)return;
    TT.stops=TT.stops.map(s=>(now.stops||[]).find(x=>x.room===s.room&&x.kind===s.kind)||s)}catch(e){}
  if(TT.on&&n===TT.n){tourPaint();ttTime()}
}
function ttStand(){
  const s=TT.stops[TT.i];if(!s)return ttClose();
  tourPaint();
  OF3.focus=null;OF3.userMoved=true;OF3.follow=s.room||'';OF3.padSig=of3PadSig();OF3.fit=tuFront(of3FitView);
  of3Go(s.room?tuFront(()=>of3RoomView(s.room,true)):OF3.fit,1100);ttTime();
}
/* Somebody answering a chat right now is work the rows don't hold yet: the page sees it. */
function ttSay(s){
  const busy=s.people.filter(m=>{const p=OFFICE.people[m];return p&&p.busy}).map(officeName);
  return busy.length&&!s.running?[...s.say.filter(x=>x!=='Nothing is running here right now.'),busy.join(' and ')+(busy.length>1?' are':' is')+' busy in a chat right now.']:s.say;
}
/* Long enough to read it, or until it has been read out. */
function ttTime(){
  clearTimeout(TT.timer);const s=TT.stops[TT.i];if(!s||!TT.on)return;
  const text=[s.title+'.',...ttSay(s)].join(' '),n=TT.n;
  if(TT.loud){speechStop();speakAs('@agent',text,()=>{if(TT.on&&TT.loud&&n===TT.n&&TT.play)TT.timer=setTimeout(()=>ttGo(1),500)});return}
  if(TT.play)TT.timer=setTimeout(()=>ttGo(1),2600+text.split(/\s+/).length*300);
}
function ttPlay(){TT.play=!TT.play;if(!TT.play){clearTimeout(TT.timer);if(TT.loud)speechStop()}tourPaint();if(TT.play)ttTime()}
function ttLoud(){TT.loud=!TT.loud;if(!TT.loud)speechStop();tourPaint();ttTime()}
function ttInside(){const s=TT.stops[TT.i];ttClose();if(s&&s.room)of3Focus(s.room)}
function tourPaint(){
  const e=TT.el,s=TT.stops[TT.i];if(!e||!s)return;
  const held=document.activeElement&&e.contains(document.activeElement)?document.activeElement.dataset.k:'',last=TT.i===TT.stops.length-1;
  const b=(k,label,fn,o)=>tgE('button','tw-b'+(k==='next'?' pri':''),label,Object.assign({type:'button','data-k':k,onclick:fn},o||{}));
  e.replaceChildren(tgE('header','',[tgE('b','tt-h',s.title),tgE('small','',`${TT.i+1} of ${TT.stops.length}`),b('close','✕',ttClose,{'aria-label':'End the tour'})]),
    tgE('div','tt-say',ttSay(s).map(x=>tgE('p',/^Waiting for you|for your answer/.test(x)&&s.waiting?'you':'',x)),{'aria-live':'polite'}),
    tgE('div','tt-acts',[b('back','Back',()=>ttGo(-1),{disabled:!TT.i}),b('play',TT.play?'Pause':'Play',ttPlay),b('loud','Read aloud',ttLoud,{'aria-pressed':String(TT.loud)}),
      s.room&&s.people.length&&b('in','Look inside',ttInside),b('next',last?'Finish':'Next',()=>ttGo(1))].filter(Boolean)));
  if(held){const n=e.querySelector(`[data-k="${held}"]:not(:disabled)`);(n||e).focus({preventScroll:true})}
}
