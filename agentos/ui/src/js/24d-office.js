/* ================= Office: the playground where the crew is seen at work =================
   A comic-strip office drawn from THIS machine's agents: your agent in the corner office
   behind the mission board, each specialist at a desk in its department, a meeting room
   where huddles gather, a lounge. The chat is the column on the right (the window's own
   agent panel, moved into the layout), so you ask on the right and watch it happen on
   the left.

   What moves, and why only that:

   - **Every movement is an event.** A paper flies to a desk because a mission handed that
     specialist work (`node_add`) or your agent delegated to it (`delegate`); the monitor
     lights and the hands type because its run started (`status`); a burst names each tool
     it calls (`step`); one agent walks across the floor to another because it really asked
     it something (`agent_msg`), and walks back after the answer; a huddle gathers round the
     meeting table because one started (`turn_start.huddle` / `agent_say`). Idle agents sit
     at their desks, breathing and blinking. They do NOT wander for the look: an office
     where everybody strolls about is an office that says work is happening when none is,
     which is the dead-control lie in a friendlier drawing. The pet wanders; it is decor,
     and it is visibly not an agent.
   - **The cast is the real one.** The rooms and who sits in them come from /api/office
     (agentos/office.py), and every face is the server's own character sheet — the same
     person as in Chat, Logs and the Crew stage. This file paints rooms and furniture and
     nobody: there is no second painter (tests/test_avatars.py).
   - **One seam for events.** scenePulse() in 01c forwards to the Crew stage and here, so
     a new scene is not five more edits in the websocket.
   - **The words are there too.** The canvas is a picture; the log under it says the same
     things in sentences (aria-live), and it is what a screen reader reads.

   Cost: one canvas, the rooms pre-rendered once into an offscreen layer and blitted; at
   most 30 frames a second while something moves and 6 while everybody sits; no frame at
   all while the window is asleep (minimised, another desktop, covered, tab hidden); one
   still frame per event under reduced motion. No filter, no blur, no canvas shadow.

   Faces — GUI: this window. SUI: identical, a page; nothing touches the compositor.
   TUI: `bento office` prints the plan (rooms and who sits where) and edits it with the
   same closed set; the play itself cannot exist in a terminal and the verb says so.
   Phone: the chat becomes a sheet behind a Chat button, every control at the tap floor.
   `var`, not `let`: the bundle is one script. */
var OFFICE={w:null,cv:null,ctx:null,raf:0,last:0,t:0,view:null,brains:{},L:null,bg:null,
  people:{},papers:[],bursts:[],pops:[],runs:{},convWho:{},missions:{},handed:{},flowRuns:{},meet:{},meeting:null,huddle:null,
  pet:null,extras:[],ball:null,dpr:1,s:1,cw:0,ch:0,font:'',static:false,log:[],sheets:{},design:false,loaded:false};
var OF_K=3;               // world units per sprite pixel: a 16x26 character is 48x78 units
var OF_INK='#191827';     // the comic line: one ink for every outline
var OF_SPEED=170;         // walking, world units a second
var OF_WALK_S=3.2;        // the longest any walk may take, whatever the distance
var OF_SAY_MS=5200;       // a speech balloon's life
var OF_WORK_MS=12000;     // a desk stays lit this long after the last thing it did
var OF_DESK_W=130, OF_WALL=46, OF_ROOM_H=206, OF_HALL=40, OF_SPINE=34, OF_M=14, OF_GAP=12;
var OF_MAX_PX=6e6;
var OF_STUCK_MS=180000;     // a failed or timed-out step stays shown at its desk this long         // backing-store pixels per canvas before the dpr steps down (WebKit blanks big ones)
function renderOffice(el,w){
  // A re-render (refreshApp, a websocket `office` event) reloads the plan and keeps
  // everybody where they are — rebuilding the canvas would teleport a walker home.
  if(OFFICE.w===w&&el.querySelector('.of-wrap')){officeLoad();return}
  // the desktop scene may be holding the Office: the window takes it over, and the
  // scene gets it back when the window closes (officeClose)
  // The 3D renderer goes with the scene: left alive, it kept drawing into the scene's
  // canvas while the window's stayed dark (reported as "I cannot see the office").
  cancelAnimationFrame(OFFICE.raf);clearTimeout(OFFICE.wait);OFFICE.raf=0;OFFICE.fit=false;of3Dispose();
  OFFICE.w=w;OFFICE.people={};OFFICE.papers=[];OFFICE.bursts=[];OFFICE.pops=[];OFFICE.sheets={};
  OFFICE.static=matchMedia('(prefers-reduced-motion: reduce)').matches;
  try{OFFICE.font=getComputedStyle(document.body).fontFamily||'sans-serif'}catch(e){OFFICE.font='sans-serif'}
  // the window's ✦ would open a second copy of the chat that is already on the right
  const cb=w.el.querySelector('.cp-btn');if(cb)cb.style.display='none';
  el.classList.add('of-body');
  el.innerHTML=`<div class="of-wrap">
    <div class="of-stage">
      <div class="of-bar"><b class="of-title">Office</b><span class="of-line" id="of-line">opening…</span>
        <span style="flex:1"></span>
        <button class="endbtn of-co" title="Your company: its departments, their work, and a task for any of them">▦ Company</button>
        <button class="endbtn of-vz" title="Visit a linked team's office">⇄ Visit</button>
        <button class="endbtn of-snap" data-ic="camera" title="Send the office right now, as a picture, to your phone">◉ Snap</button>
        <button class="endbtn of-dz" data-ic="palette" title="Change how the office looks and who sits where">✎ Design</button>
        <button class="endbtn of-fl" title="Everything your agents made">▤ Files</button>
        <button class="endbtn of-ct" title="Talk to your agent">Chat</button></div>
      <div class="of-scroll"><canvas class="of-cv" aria-hidden="true"></canvas>
        <div class="of-cards"></div>
        <div class="of-empty" hidden></div></div>
      <div class="of-log" role="log" aria-live="polite" aria-label="What the office is doing"></div>
      <div class="of-design" hidden></div>
      <div class="of-company" hidden></div>
      <div class="of-visit" hidden></div>
      <div class="of-files" hidden></div>
    </div>
    <div class="of-chat"></div>
  </div>`;
  OFFICE.cv=el.querySelector('.of-cv');OFFICE.ctx=OFFICE.cv.getContext('2d');
  el.querySelector('.of-dz').onclick=()=>officeDesign(!OFFICE.design);
  el.querySelector('.of-co').onclick=()=>officeCompany(!COMPANY.open);
  el.querySelector('.of-snap').onclick=officeSnap;
  el.querySelector('.of-vz').onclick=()=>officeVisit(OFFICE.visiting===undefined?'':null);
  el.querySelector('.of-fl').onclick=()=>officeFiles();
  el.querySelector('.of-ct').onclick=()=>el.querySelector('.of-wrap').classList.toggle('chat-open');
  OFFICE.cv.addEventListener('click',officeTap);
  const chat=el.querySelector('.of-chat');
  if(typeof initCopilot==='function')initCopilot(w,chat);
  const sc=el.querySelector('.of-scroll');
  if(typeof ResizeObserver!=='undefined'){w._ofro=new ResizeObserver(()=>officeLayout());w._ofro.observe(sc)}
  // ms:0 — nothing to poll; this only restarts the loop the moment the window is seen again
  winTick(w,officeKick,0,{key:'office'});
  officeLog('the office is open');
  officeLoad();
}
function officeClose(w){
  cancelAnimationFrame(OFFICE.raf);clearTimeout(OFFICE.wait);OFFICE.raf=0;
  of3Dispose();
  try{w._ofro&&w._ofro.disconnect()}catch(e){}
  OFFICE.w=null;OFFICE.cv=null;OFFICE.ctx=null;OFFICE.bg=null;OFFICE.design=false;OFFICE.visiting=undefined;
  COMPANY.open=false;clearTimeout(COMPANY.timer);
  setTimeout(officeSceneAttach,0);
  return true;
}
/* ---------------- the Office as a desktop scene ----------------
   Settings → Appearance → Scene → Office. The same office, drawn by the same code,
   in the lower half of the desktop behind every window, so nobody has to open an app
   to see who is working. There is ONE office state (OFFICE), so the scene and the
   window never both draw: opening the window takes it over, closing it hands it back.
   View only, like the Crew stage: the wall is under the desktop and cannot be
   tapped, and the home screen's "See them at work" chip is the door to the window.
   Faces: GUI/SUI this canvas inside #wall; TUI has no wallpaper (bento office is its
   roll call). */
var OFFICE_SCENE={on:false,host:null,wake:0,hq:false,island:false};
function officeSceneStart(){
  if(OFFICE_SCENE.on)return;
  const wall=document.getElementById('wall');if(!wall)return;
  let host=document.getElementById('office-scene');
  if(!host){host=document.createElement('div');host.id='office-scene';host.setAttribute('aria-hidden','true');
    host.innerHTML='<div class="of-scroll"><canvas class="of-cv"></canvas></div>';wall.appendChild(host)}
  OFFICE_SCENE.on=true;OFFICE_SCENE.host=host;
  host.classList.toggle('hq',!!OFFICE_SCENE.hq);
  // the band starts under the home screen's last line, and follows it when a line
  // appears there (a working line, the office chip): the greeting must never sit on
  // top of the office
  const home=document.getElementById('home');
  if(home&&typeof ResizeObserver!=='undefined'){OFFICE_SCENE.ro=new ResizeObserver(officeSceneResize);
    [...home.children].forEach(c=>OFFICE_SCENE.ro.observe(c))}
  officeSceneFit();
  addEventListener('resize',officeSceneResize);
  document.addEventListener('visibilitychange',officeKick);
  officeSceneAttach();
}
function officeSceneStop(){
  const S=OFFICE_SCENE;if(!S.on)return;
  S.on=false;clearTimeout(S.wake);
  try{S.ro&&S.ro.disconnect()}catch(e){}S.ro=null;
  removeEventListener('resize',officeSceneResize);
  document.removeEventListener('visibilitychange',officeKick);
  if(OFFICE.w&&OFFICE.w.scene){cancelAnimationFrame(OFFICE.raf);clearTimeout(OFFICE.wait);OFFICE.raf=0;of3Dispose();
    OFFICE.w=null;OFFICE.cv=null;OFFICE.ctx=null;OFFICE.bg=null;OFFICE.fit=false}
  // the next start makes a new host with no top of its own: the measured top goes with this
  // one, or officeSceneFit found it "unchanged" and left the band at the stylesheet's 42%,
  // over the home screen's last lines (found switching away from the Office and back)
  if(S.host)S.host.remove();S.host=null;S.top=undefined;
}
function officeSceneAttach(){
  const S=OFFICE_SCENE;if(!S.on||!S.host||OFFICE.w)return;
  const cv=S.host.querySelector('canvas');
  OFFICE.w={scene:true,el:S.host};OFFICE.people={};OFFICE.papers=[];OFFICE.bursts=[];OFFICE.pops=[];
  OFFICE.sheets={};OFFICE.handed={};OFFICE.fit=true;
  OFFICE.static=matchMedia('(prefers-reduced-motion: reduce)').matches;
  try{OFFICE.font=getComputedStyle(document.body).fontFamily||'sans-serif'}catch(e){OFFICE.font='sans-serif'}
  OFFICE.cv=cv;OFFICE.ctx=cv.getContext('2d');
  officeLoad();
}
function officeSceneFit(){
  const S=OFFICE_SCENE,home=document.getElementById('home');if(!S.host)return false;
  // the kiosk face and Office HQ: the whole screen
  if(document.body.classList.contains('kiosk')||S.hq){
    if(S.top===0)return false;S.top=0;S.host.style.top='0px';return true}
  let top=Math.round(innerHeight*.42);
  if(home&&!home.hidden)[...home.children].forEach(c=>{const r=c.getBoundingClientRect();if(r.height)top=Math.max(top,Math.round(r.bottom)+14)});
  top=Math.min(top,innerHeight-96-160);          // never less than a strip of office
  if(S.top===top)return false;
  S.top=top;S.host.style.top=top+'px';return true;
}
function officeSceneResize(){officeSceneFit();if(OFFICE.w&&OFFICE.w.scene)officeLayout()}
/* Can anybody see the office right now? A window asks the window manager; the scene
   asks what the Crew stage asks (hidden tab, a full-screen or maximised window, a
   phone sheet). */
function officeAwake(){
  const w=OFFICE.w;if(!w)return false;
  if(w.scene)return !!(w.el&&w.el.isConnected)&&!(typeof crewCovered==='function'?crewCovered():document.hidden);
  return winAwake(w);
}
async function officeLoad(){
  try{
    const [v,sa]=await Promise.all([apiJSON('/api/office'),
      fetch('/api/subagents').then(r=>r.json()).catch(()=>({}))]);
    // the town in somebody's hands is the one on screen, not the one last kept
    if(typeof TG==='object'&&TG.on&&OFFICE.view)v.town=OFFICE.view.town;
    OFFICE.view=v;OFFICE.brains={};
    OFFICE.about={};
    (sa.subagents||sa.agents||[]).forEach(s=>{if(!s||!s.name)return;
      OFFICE.brains[s.name]=(s.brain&&s.brain.provider_name)||'';
      OFFICE.about[s.name]=[s.description,s.mission].filter(Boolean).join(' ')});
    OFFICE.brains['@agent']=(sa.agent_brain&&sa.agent_brain.provider_name)||'';
    if(typeof avatarsLoad==='function'&&(v.agents||[]).some(n=>!AVATARS.by[n]))await avatarsLoad();
    OFFICE.loaded=true;
    officeLayout();
    officeCatchUp();
    if(OFFICE.design)officeDesignPaint();
    companyLoad();
  }catch(e){const l=document.getElementById('of-line');if(l)l.textContent='could not load the office — '+(e.message||e)}
}
/* The roster moved (a specialist made or deleted, a face changed): reload the plan. */
function officeReload(){if(OFFICE.w)officeLoad()}
function officeContext(){
  const v=OFFICE.view;if(!v)return 'the Office playground (loading)';
  const rooms=v.rooms.filter(r=>r.kind==='dept'||r.kind==='floor').map(r=>`${r.name}: ${r.members.join(', ')||'empty'}`);
  const busy=Object.values(OFFICE.people).filter(p=>p.busy).map(p=>p.label);
  return `the Office playground, "${v.office.name}" in the ${v.style.label} style — ${rooms.join('; ')||'no departments'}.`
    +(busy.length?` Working right now: ${busy.join(', ')}.`:' Nobody is working right now.')
    +' To change how it looks or who sits where, use set_office.';
}

/* ---------------- layout: rooms into rows, desks into rooms ---------------- */
function officeLayout(){
  const O=OFFICE,v=O.view;if(!O.cv||!v)return;
  // rooms around the Brain, in 3D (24k-office3d.js), unless this screen cannot draw it
  if(of3Wanted())return of3Layout();
  of3Off();
  const sc=O.cv.parentElement;let cw=Math.max(280,sc.clientWidth);
  const phone=cw<640;
  // The kiosk face (24h-kiosk.js) is the whole screen of a small machine: people are
  // drawn bigger, to be read from across a room, and the rooms take the height there is
  const kiosk=!!(O.w&&O.w.scene&&document.body.classList.contains('kiosk'));
  // (a Pi's 480-wide screen may go down to half size, so its rooms sit side by side as on any
  // landscape screen rather than stacked in a narrow column with the sides empty)
  O.s=kiosk?Math.max(cw<720?.5:.9,Math.min(1.8,cw/720,sc.clientHeight/300))
    :phone?cw/560:Math.max(.78,Math.min(1.3,cw/1100));
  // each room's natural width: a desk slot per member, and never narrower than a room
  const want=r=>r.kind==='lead'?(officeTwinOf(r)?420:300):r.kind==='meeting'?280:r.kind==='lounge'?250
    :Math.max(250,Math.max(1,r.members.length)*OF_DESK_W+40);
  // The office band on the desktop is short and wide. Wrapped at the window's scale the
  // plan grew row after row and was then shrunk to fit, which drew ten rooms as a
  // sliver 142px wide (reported: "the 2D comic office I can't see"). So the band tries
  // one to four rows and keeps the scale that draws people biggest.
  if(O.fit&&!kiosk&&!phone&&sc.clientHeight>0){
    const total=v.rooms.reduce((a,r)=>a+want(r)+OF_GAP,0),edge=OF_M*2+OF_SPINE;
    let best=O.s;
    for(let k=1;k<=4;k++){
      const fit=Math.min(cw/(total/k*1.08+edge),sc.clientHeight/(OF_M*2+k*(OF_ROOM_H+OF_HALL)));
      if(k===1||fit>best)best=fit;
    }
    O.s=Math.max(.2,Math.min(1.3,best));
  }
  const W=cw/O.s, x0=OF_M+OF_SPINE, avail=W-x0-OF_M;
  const rows=[];let row=[],used=0;
  v.rooms.forEach(r=>{
    const wn=Math.min(avail,want(r));
    if(row.length&&used+OF_GAP+wn>avail){rows.push(row);row=[];used=0}
    row.push({r,wn});used+=(row.length>1?OF_GAP:0)+wn;
  });
  if(row.length)rows.push(row);
  const plan=rows.map(rw=>{
    const sum=rw.reduce((a,b)=>a+b.wn,0)+OF_GAP*(rw.length-1), extra=(avail-sum)/sum;
    // desks that do not fit one line wrap to a second, and the whole row grows with them
    const lay=rw.map(o=>{const w=o.wn*(1+Math.max(0,extra));
      const per=Math.max(1,Math.floor((w-30)/OF_DESK_W));
      const lines=(o.r.kind==='dept'||o.r.kind==='floor')?Math.max(1,Math.ceil(o.r.members.length/per)):1;
      return {o,w,per,lines}});
    return {lay,h:OF_ROOM_H+(Math.max(...lay.map(l=>l.lines))-1)*112};
  });
  // a short office on a tall window: the rooms get more floor rather than leaving a
  // dark band under them (capped, so one row of rooms does not become a ballroom)
  const natural=OF_M*2+plan.reduce((a,r)=>a+r.h+OF_HALL,0)-OF_HALL*.5, room=sc.clientHeight/O.s;
  const grow=kiosk?Math.max(0,Math.min(400,(room-natural)/plan.length))
    :(phone||O.fit)?0:Math.max(0,Math.min(140,(room-natural)/plan.length));
  const rooms=[];let y=OF_M;
  plan.forEach((row,ri)=>{
    const h=row.h+grow;let x=x0;
    row.lay.forEach(l=>{rooms.push({...l.o.r,x,y,w:l.w,h,row:ri,per:l.per,door:x+l.w/2,grow});x+=l.w+OF_GAP});
    y+=h+OF_HALL;
  });
  const H=y+OF_M-OF_HALL+OF_HALL*.5;
  // the scene has a fixed band of the screen: the whole office fits in it, smaller,
  // rather than scrolling behind the windows where nobody can scroll it
  const band=O.fit?sc.clientHeight:0;
  if(band>0&&H*O.s>band){O.s=band/H;cw=Math.round(W*O.s)}
  O.L={W,H,rooms,rowsY:rows.map((_,i)=>{const r=rooms.find(q=>q.row===i);return r.y+r.h+OF_HALL/2}),spineX:OF_M+OF_SPINE/2};
  // the canvas is as tall as the office: a phone scrolls it rather than shrinking people to ants
  O.cw=cw;O.ch=Math.ceil(H*O.s);O.dpr=Math.min(2,devicePixelRatio||1);
  // Two backing stores this size (the canvas and the painted rooms). Past a few
  // million pixels WebKit quietly stops drawing a canvas, which is how a full-screen
  // Office on a Retina Mac came up blank; a slightly softer office is the better trade.
  while(O.dpr>1&&cw*O.ch*O.dpr*O.dpr>OF_MAX_PX)O.dpr=Math.max(1,O.dpr-.25);
  O.cv.style.width=cw+'px';O.cv.style.height=O.ch+'px';
  O.cv.width=Math.round(cw*O.dpr);O.cv.height=Math.round(O.ch*O.dpr);
  officeSeat();
  officeBg();
  officeEmpty();
  companyCards();
  officeLine();
  // resizing a canvas clears it, so paint now rather than leave a blank frame
  // until the loop's next tick (at rest that is a sixth of a second away)
  if(officeAwake())officeDraw();
  officeKick();
}
/* Everybody gets a home: a chair at a desk. A person already on the floor keeps
   walking; one whose department changed walks to the new desk rather than jumping. */
function officeSeat(){
  if(OFFICE.L&&OFFICE.L.radial)return of3Seat();
  const O=OFFICE,keep=O.people,seen={};
  O.L.rooms.forEach(r=>{
    if(r.kind==='lead'){
      const tw=officeTwinOf(r),hx=r.x+r.w*(tw?.3:.36), hy=r.y+OF_WALL+84+(r.grow||0)*.4;
      seen['@agent']=officePerson(keep['@agent'],'@agent',(typeof agentName==='function'?agentName():'Bento'),r,hx,hy,true);
      if(tw)seen[tw.name]=officeTwinSeat(keep[tw.name],tw,r,r.x+r.w*.76,hy,seen['@agent']);
    }
    if(r.kind!=='dept'&&r.kind!=='floor')return;
    const slot=Math.min(OF_DESK_W+30,(r.w-20)/Math.min(r.per,Math.max(1,r.members.length)));
    r.members.forEach((m,i)=>{
      const col=i%r.per,line=Math.floor(i/r.per),n=Math.min(r.per,r.members.length-line*r.per);
      const x=r.x+r.w/2+(col-(n-1)/2)*slot, y=r.y+OF_WALL+78+line*112+(r.grow||0)*.4;
      seen[m]=officePerson(keep[m],m,m,r,x,y,false);
      seen[m].head=r.lead===m;seen[m].title=(r.titles||{})[m]||'';
    });
  });
  O.people=seen;
  if(!O.pet||O.pet.kind!==O.view.office.pet)O.pet=O.view.office.pet!=='none'?officePetNew():null;
  officeExtrasPlace();
}
/* The lead's other self (twin.py): the same person at the desk beside it, answering on another
   agent CLI. It is drawn from the LEAD's sheet (one painter, one face) as a copy: tinted like a
   projection, a light passing down it, blinking and breathing with the lead. It steps out of the
   lead the first time it is seen, and a line of light joins the two desks while it works. Its work
   arrives under its own name (a run of subagent/<twin>), so officeMatch finds it like anyone. */
function officeTwinOf(r){return r&&r.twin&&r.twin.name?r.twin:null}
function officeTwinSeat(old,tw,r,x,y,lead){
  const p=officePerson(old,tw.name,tw.name,r,x,y,false);
  p.twin=tw;p.sheetKey='@agent';p.phase=lead.phase;
  // every face door (avatarSrc) paints the twin as the lead; the office may know it first
  if(typeof AVATARS!=='undefined')AVATARS.twin=tw.name;
  if(!old)p.born=OFFICE.static?0:performance.now();
  return p;
}
function officeTwinBorn(p){return p&&p.born?Math.min(1,(performance.now()-p.born)/1500):1}
function officePerson(p,key,label,room,x,y,lead){
  const home={x,y};
  if(!p)return {key,label,room,home,x,y,mode:'seat',path:[],busy:0,say:null,lead,then:null,phase:Math.random()*6.28};
  p.room=room;p.home=home;p.label=label;p.lead=lead;
  if(p.mode==='seat'){p.x=x;p.y=y}
  else if(!p.path.length&&!p.visit)officeWalk(p,home,'seat');
  return p;
}
function officeRoomOf(kind){return OFFICE.L&&OFFICE.L.rooms.find(r=>r.kind===kind)}

/* ---------------- walking ---------------- */
/* A route along the floor plan: out of this room's door into the hallway below it,
   along the spine on the left if the other room is on another row, and in through
   that room's door. Nobody walks through a wall. */
function officeRoute(p,to){
  if(OFFICE.L&&OFFICE.L.radial)return of3Route(p,to);
  const L=OFFICE.L,from=p.mode==='seat'?{x:p.home.x,y:p.home.y+50}:{x:p.x,y:p.y};
  const ra=officeRoomAt(from),rb=officeRoomAt(to);
  const pts=[];
  if(p.mode==='seat')pts.push({x:p.home.x+40,y:p.home.y+56});   // stand up, step round the desk
  if(ra&&rb&&ra!==rb){
    const ya=L.rowsY[ra.row],yb=L.rowsY[rb.row];
    pts.push({x:ra.door,y:ra.y+ra.h-14},{x:ra.door,y:ya});
    if(ra.row!==rb.row)pts.push({x:L.spineX,y:ya},{x:L.spineX,y:yb});
    pts.push({x:rb.door,y:yb},{x:rb.door,y:rb.y+rb.h-14});
  }
  pts.push(to);
  return pts;
}
function officeRoomAt(pt){return OFFICE.L.rooms.find(r=>pt.x>=r.x-2&&pt.x<=r.x+r.w+2&&pt.y>=r.y&&pt.y<=r.y+r.h+4)}
function officeWalk(p,to,mode,then){
  if(!p||!OFFICE.L)return;
  // somebody without a desk (the 3D office's big departments) goes back to the door
  const desk=mode==='seat'&&!p.bench;
  const route=officeRoute(p,desk?officeStepOut(p.home):to);
  if(desk)route.push({x:p.home.x,y:p.home.y,sit:1});
  p.path=route;p.mode='walk';p.then={mode,fn:then||null};
  // a walk across a big office at a stroll takes ten seconds, long after the thing it
  // was showing has happened: nobody takes longer than OF_WALK_S to get anywhere
  let len=0,at={x:p.x,y:p.y};route.forEach(q=>{len+=Math.hypot(q.x-at.x,q.y-at.y);at=q});
  p.speed=Math.max(OF_SPEED,len/OF_WALK_S);
  if(OFFICE.static){const last=route[route.length-1];p.x=last.x;p.y=last.y;officeArrive(p)}
  officeKick();
}
function officeArrive(p){
  p.path=[];const t=p.then||{};p.then=null;
  p.mode=t.mode||'stand';
  if(p.mode==='seat'){p.x=p.home.x;p.y=p.home.y}
  if(t.fn)t.fn();
}
/* The step beside a desk where somebody stands up to and sits down from. In the 3D
   office a desk faces a wall (home.fx/fy), so the step is behind the chair. */
function officeStepOut(h){return h.fx!==undefined?of3Behind(h):{x:h.x+40,y:h.y+56}}
/* Where somebody stands to talk to a person at their desk: beside the chair, or in
   front of the boss's desk, between the two visitors' chairs. */
function officeBeside(h,dx,dy){
  if(h.fx===undefined)return {x:h.x+dx,y:h.y+dy};
  if(h.boss)return {x:h.x+h.fx*82,y:h.y+h.fy*82};
  return {x:h.x-h.fx*46-h.fy*30,y:h.y-h.fy*46+h.fx*30};
}
function officeHome(p){if(p&&(p.mode!=='seat'||p.path.length)){p.visit=null;officeWalk(p,p.home,'seat')}}

/* ---------------- what happened: the one seam's other end ---------------- */
function officeLog(text){
  const O=OFFICE;O.log.unshift({text:String(text).slice(0,160),at:Date.now()});O.log.length=Math.min(O.log.length,4);
  const el=O.w&&O.w.el.querySelector('.of-log');if(!el)return;
  el.innerHTML=O.log.map((e,i)=>`<div class="of-le${i?'':' new'}"><span>${new Date(e.at).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}</span>${esc(e.text)}</div>`).join('');
}
function officeMatch(label){
  if(!label)return null;
  const k=String(label).toLowerCase().replace(/[^a-z0-9@]/g,'');
  if(k==='@agent'||k==='agent')return OFFICE.people['@agent']||null;
  // the lead by its own name: a hand-over to another team is said as "Aria asks lead@…"
  const lead=OFFICE.people['@agent'];
  if(lead&&typeof agentName==='function'&&agentName().toLowerCase().replace(/[^a-z0-9@]/g,'')===k)return lead;
  for(const n in OFFICE.people){const q=n.toLowerCase().replace(/[^a-z0-9@]/g,'');if(q&&q===k)return OFFICE.people[n]}
  // One agent on screen (buddy): a specialist's work lights the lead's desk, since the
  // lead is the only one drawn. Nothing else is invented: no label, no second figure.
  if(faceBuddy())return OFFICE.people['@agent']||null;
  return null;
}
/* Is only the lead drawn? The office route answers for the window (face.buddy on the
   server), /api/platform for the desktop scene before the Office was ever opened. */
function faceBuddy(){
  if(typeof OFFICE!=='undefined'&&OFFICE.view&&OFFICE.view.buddy!==undefined)return !!OFFICE.view.buddy;
  // PLATFORM is a `let` in 22-quicksettings.js: read before that file ran it throws
  try{return !!(PLATFORM&&PLATFORM.face&&PLATFORM.face.buddy)}catch(e){return false}
}
function officeSay(p,text,kind,ms){
  if(!p)return;
  of3Need(p);
  p.say={text:String(text||'').replace(/\s+/g,' ').trim().slice(0,140),kind:kind||'say',at:performance.now(),ms:ms||OF_SAY_MS};
  officeKick();
}
function officeWork(p,on){if(!p)return;p.busy=on?performance.now():0;if(on)of3Need(p);officeLine();officeKick()}
function officePop(p,text){if(!p)return;OFFICE.pops.push({p,text,at:performance.now()});officeKick()}
function officeBurst(p,tool){
  if(!p)return;const now=performance.now();
  // the same step can arrive twice (the chat stream and the run's own telemetry)
  if(OFFICE.bursts.some(b=>b.p===p&&b.tool===tool&&now-b.at<700))return;
  of3Need(p);
  OFFICE.bursts.push({p,tool,word:comicWord(tool),
    at:now,rot:(Math.random()-.5)*.3});
  if(OFFICE.bursts.length>12)OFFICE.bursts.shift();
  p.busy=now;officeKick();
}
/* A paper from somewhere to somebody: the moment a piece of work changes hands. */
function officePaper(from,to,onArrive){
  if(!to)return onArrive&&onArrive();
  OFFICE.papers.push({from,to,at:performance.now(),ms:OFFICE.static?1:950,fn:onArrive});
  officeKick();
}
function officeBoardPoint(){
  const r=officeRoomOf('lead');if(!r)return {x:OF_M,y:OF_M};
  return OFFICE.view.office.decor.includes('whiteboard')?{x:r.x+r.w*.78,y:r.y+OF_WALL+10}:{x:r.door,y:r.y+r.h};
}
function officeHead(p){return p.mode==='seat'?{x:p.x,y:p.y-50}:{x:p.x,y:p.y-80}}
function officeName(k){return k==='@agent'?(typeof agentName==='function'?agentName():'your agent'):k}

/* Is this person answering a conversation that is still running? A turn open in chat
   is work, even when nothing has arrived for a while (a forwarded brain streams its
   answer only at the end), so their desk stays lit until turn_end. */
function officeLive(p){
  const O=OFFICE;if(!p||typeof RUNNING==='undefined')return false;
  for(const c in O.convWho){
    if(O.convWho[c]!==p.key)continue;
    if(RUNNING.has(c))return true;
    // an App Studio build is not a chat, so RUNNING never had it: the lead's desk went
    // dark twelve seconds into a build that ran for minutes ("the office is silent")
    if(c==='build'&&typeof BUILD_LIVE!=='undefined'&&BUILD_LIVE)return true;
  }
  // a run of theirs still open (a specialist in a mission, a department's head): a CLI
  // or a long think sends no steps for minutes, and the desk went dark after twelve seconds
  for(const r in O.runs)if(O.runs[r]===p.key)return true;
  return false;
}
/* What is already running when the Office opens (or is rebuilt). Events only reach an
   Office that exists, so a chat or a build started before it opened lit nothing: the
   Office sat silent through work the rest of the desktop showed. A chat's speaker is
   learned from its next event; until then it is the lead's, as a new turn's is. */
function officeCatchUp(){
  const O=OFFICE;if(!O.w||!O.L)return;
  const lead=O.people['@agent'];if(!lead)return;
  const open=[];
  if(typeof RUNNING!=='undefined')RUNNING.forEach(c=>{if(!O.convWho[c]){O.convWho[c]='@agent';open.push(c)}});
  if(typeof BUILD_LIVE!=='undefined'&&BUILD_LIVE&&!O.convWho.build){O.convWho.build='@agent';open.push('build')}
  if(!open.length)return;
  officeWork(lead,true);
  if(!lead.say)officeSay(lead,'…','think',600000);
}
function officePulse(kind,label,ev){
  const O=OFFICE;if(!O.w||!O.L)return;
  ev=ev||{};
  if(kind==='turn'){
    const who=ev.speaker?officeMatch(ev.speaker):O.people['@agent'];
    if(label)O.convWho[label]=who?who.key:'@agent';
    if(ev.huddle&&ev.huddle.length)officeHuddle(ev.huddle,label);
    // a thinking balloon for as long as the turn is open: Claude Code says nothing until
    // its answer is done (measured: 50 silent seconds), and a desk that went dark after
    // 12 of them read as the Office not noticing the chat at all
    else if(who){officeWork(who,true);officePop(who,'!');officeSay(who,'…','think',600000)}
    return;
  }
  if(kind==='turnend'){
    const who=O.people[O.convWho[label]||'@agent'];
    if(O.huddle&&O.huddle.cid===label)officeHuddleEnd();
    delete O.convWho[label];
    // one piece of work ending is not the desk going quiet: a build (or another chat)
    // the same person is on keeps it lit
    if(who&&!officeLive(who)){officeWork(who,false);if(who.say&&who.say.kind==='think')who.say=null}
    return;
  }
  if(kind==='tool'){
    const who=O.people[(ev.conversation_id&&O.convWho[ev.conversation_id])||'@agent']||O.people['@agent'];
    if(label==='delegate'){
      const to=officeMatch((ev.args||{}).subagent);
      if(to){officeHandOver(who,to,(ev.args||{}).task||'');
        officeLog(`${officeName(who.key)} handed ${to.label} some work`)}
    }
    // a task for a whole department: the lead walks it to that department's head
    if(label==='department_task'){
      const d=String((ev.args||{}).department||'').toLowerCase();
      const room=((O.view&&O.view.rooms)||[]).find(r=>r.kind==='dept'&&String(r.name||'').toLowerCase()===d);
      const to=room&&room.lead?officeMatch(room.lead):null;
      if(to&&to!==who){officeHandOver(who,to,(ev.args||{}).task||'');
        officeLog(`${officeName(who.key)} handed ${room.name} a task: ${String((ev.args||{}).task||'').slice(0,90)}`)}
      else if(room)officeLog(`${officeName(who.key)} handed ${room.name} a task`);
    }
    if(OF_WRITES.has(label)){const c=officeCabinetAt();
      if(c)officePaper(officeHead(who),{x:c.x+c.w/2,y:c.y+10,board:1},()=>{O.newFiles=(O.newFiles||0)+1;officeKick()})}
    officeBurst(who,label);
    of3Tool(who,label);       // the 3D office: a memory tool sends a spark to the Brain
    return;
  }
  if(kind==='say'){
    if(ev.kind==='talk')return;              // agents asking each other arrive as 'msg'
    if(ev.kind==='freetalk')return officeFreeTalk(label,ev);
    const p=officeMatch(label);if(!p)return;
    if(!O.huddle||O.huddle.until<performance.now())officeHuddle([label],ev.conversation_id||'');
    officeHuddleJoin(p);officeSay(p,ev.text,'say',OF_SAY_MS+1500);
    O.huddle.until=performance.now()+25000;
    officeLog(`${p.label} (huddle): ${String(ev.text||'').slice(0,90)}`);
    return;
  }
  if(kind==='msg')return officeMsg(ev);
  if(kind==='flow')return officeFabric(ev);
  if(kind==='done'){
    if(label&&O.missions[label]){delete O.missions[label];officeKick()}
    return;
  }
}
/* Handing work over is a walk, not a teleport: the one handing it stands up, carries
   the paper to the other desk, says what it wants, hears "on it" and walks back. When
   the specialist finishes it walks the result over to whoever handed it the work. If
   the giver is already away from its desk (asking someone, in a huddle) the paper flies
   instead, because a person cannot be in two places. */
function officeHandOver(from,to,task){
  const O=OFFICE,start=()=>{officeWork(to,true);officePop(to,'!');officeSay(to,'on it'+(task?': '+task:''),'think',3600)};
  if(!to)return;
  of3Need(to);      // a big department's idle member takes a desk before anybody walks over
  if(!from||from===to||from.visit||from.mode!=='seat'||O.static)return officePaper(from?officeHead(from):officeBoardPoint(),to,start);
  O.handed[to.key]=from.key;
  const visit={to:to.key,handover:1};from.visit=visit;officeWork(from,true);
  officeWalk(from,officeBeside(to.home,34,62),'stand',()=>{
    if(from.visit!==visit)return;
    officeSay(from,'@'+to.label+(task?' '+task:' this one is yours'),'say',2600);
    setTimeout(()=>{start();setTimeout(()=>{if(from.visit===visit)officeHome(from)},1400)},1300);
  });
}
/* A finished department task walks UP its review chain (company.chain): whoever did the
   last piece carries it to their head, each boss carries it on to the next, and the last
   one takes it to the lead's office. Every walk is a review the server started, and each
   answer is said at the reviewer's desk. A send-back flies back to the department's head.
   The server is faster than a walk (a model answers in a second, a walk takes three), so a
   run's review events are QUEUED and played in order: the work arrives, then the answer,
   then the next boss. Played as they came, an answer was said before the work reached the
   desk, and the next boss's start overwrote the walk still on its way. */
function officeReview(ev){
  const O=OFFICE;O.reviewing=O.reviewing||{};
  const R=O.reviewing[ev.run_id]=O.reviewing[ev.run_id]||{q:[],busy:false,head:''};
  R.q.push(ev);
  if(!R.busy)officeReviewNext(ev.run_id);
}
function officeReviewNext(run){
  const O=OFFICE,R=(O.reviewing||{})[run];if(!R)return;
  const ev=R.q.shift();
  if(!ev){R.busy=false;if(R.over)delete O.reviewing[run];return}
  R.busy=true;
  const next=ms=>setTimeout(()=>officeReviewNext(run),O.static?0:ms);
  const to=ev.lead?O.people['@agent']:officeMatch(ev.reviewer);
  if(ev.phase==='start'){
    if(ev.level===0&&to)R.head=to.key;
    officeLog(`${ev.department}'s task went to ${ev.reviewer} for sign-off${ev.round?` (round ${ev.round+1})`:''}`);
    if(!to)return next(0);
    const ask=()=>{officeWork(to,true);officePop(to,'?');officeSay(to,'reading it…','think',180000);next(500)};
    const from=officeMatch(ev.from);
    if(!from||from===to||from.visit||from.mode!=='seat'||O.static)
      return officePaper(from?officeHead(from):officeBoardPoint(),to,ask);
    const visit={to:to.key,review:1};from.visit=visit;officeWork(from,true);
    officeWalk(from,officeBeside(to.home,34,62),'stand',()=>{
      if(from.visit!==visit)return ask();
      officeSay(from,`@${to.label} ${ev.department}'s work, for your sign-off`,'say',2600);
      setTimeout(()=>{ask();setTimeout(()=>{if(from.visit===visit){officeWork(from,false);officeHome(from)}},1400)},1300);
    });
    return;
  }
  const n=(ev.notes||[])[0]||'';
  officeLog(`${ev.reviewer} ${({approve:'signed off',send_back:'sent back',escalate:'passed up',skipped:'could not review',unchecked:'gave no clear answer on'})[ev.answer]||'reviewed'} ${ev.department}'s task${n?': '+n.slice(0,80):''}`);
  if(ev.level===ev.of-1||ev.answer==='unchecked')R.over=true;
  if(!to)return next(0);
  officeWork(to,false);
  const said={approve:'approved ✓',send_back:'sending it back ↩'+(n?' '+n:''),
    escalate:'this is above me ↑'+(n?' '+n:''),unchecked:'hm, not sure…'}[ev.answer];
  if(said)officeSay(to,said,'say',ev.answer==='approve'?3000:5200);
  if(ev.answer==='send_back'){
    const head=O.people[R.head];
    officePaper(officeHead(to),head&&head!==to?head:officeBoardPoint(),head&&head!==to?()=>{officePop(head,'!');officeSay(head,'on it, fixing that','think',4000)}:null);
  }
  next(ev.answer==='approve'?1500:2600);
}
/* The result comes back the same way: on foot, to the desk of whoever handed it over. */
function officeReport(p,ok){
  const O=OFFICE,boss=O.people[O.handed[p.key]];delete O.handed[p.key];
  if(!boss||boss===p||p.visit||O.static)return false;
  const visit={to:boss.key,report:1};p.visit=visit;
  officeWalk(p,officeBeside(boss.home,44,62),'stand',()=>{
    if(p.visit!==visit)return;
    officeSay(p,ok?'done ✓ here it is':'hit a snag ✗ have a look','say',2600);
    setTimeout(()=>{if(boss.mode==='seat')officeSay(boss,ok?'thanks!':'hm, ok','say',1600);
      setTimeout(()=>{if(p.visit===visit)officeHome(p)},900)},1400);
  });
  return true;
}
/* One agent asking another (fabric.message). The asker walks to the other's desk and
   asks there; the answer is said at that desk, and then the asker walks back. From a
   mission's master or another team there is nobody here to walk, so the question
   arrives on paper instead. */
/* A Zero's chat is worked HERE (fabric.zero_chat): the question comes in by the door on paper
   and is said at the lead's desk, the answer goes back out on paper. The desk itself is lit by
   the turn (turn_start), like any chat; this is only who asked. */
function officeZero(ev){
  const O=OFFICE;if(!O.w||!O.L)return;
  const lead=O.people['@agent'],who='◫ '+(ev.zero||'a Zero');if(!lead)return;
  const door=officeBoardPoint();
  if(ev.phase==='start'){
    officePaper(door,lead,()=>officeSay(lead,who+': '+(ev.text||''),'say',OF_SAY_MS+4000));
    officeLog(`${who} asked: ${String(ev.text||'').slice(0,90)}`);
  }else{
    officeSay(lead,'→ '+who+': '+(ev.text||''),'say',OF_SAY_MS+2000);
    officePaper(officeHead(lead),door,()=>{});
    officeLog(`answered ${who}`);
  }
}
function officeMsg(ev){
  const O=OFFICE,from=officeMatch(ev.from),to=officeMatch(ev.to);
  if(ev.phase==='progress'){
    // the other machine saying where our question is: over whoever is waiting for it
    const w=to||OFFICE.people['@agent'];
    if(w)officeSay(w,ev.from+': '+(ev.text||''),'think',OF_SAY_MS+4000);
    officeLog(`${ev.from}: ${String(ev.text||'').slice(0,90)}`);
    return;
  }
  if(ev.phase==='ask'){
    if(!to&&String(ev.to||'').includes('@')){
      // work going to ANOTHER team: nobody here to walk to, so it leaves on paper by the
      // door, with the words over the one who sent it (the lead, or the specialist asking)
      const f=from||OFFICE.people['@agent'];
      if(f){officeWork(f,true);officeSay(f,'→ '+ev.to+': '+(ev.text||''),'say',OF_SAY_MS+2000);
        officePaper(f,officeBoardPoint(),()=>{})}
      officeLog(`${ev.from} handed ${ev.to} on a linked team: ${String(ev.text||'').slice(0,90)}`);
      return;
    }
    if(!to)return;
    officeWork(to,true);
    if(from&&from!==to){
      const visit={to:to.key,asked:false,reply:null};
      from.visit=visit;
      officeWalk(from,officeBeside(to.home,34,62),'stand',()=>{
        if(from.visit!==visit)return;
        officeSay(from,'@'+to.label+' '+(ev.text||''),'say');
        visit.asked=true;
        // the answer came back while it was still walking over: it is heard now, after
        // the question, never before it
        if(visit.reply){const r=visit.reply;setTimeout(()=>officeReply(from,to,r),OFFICE.static?0:1800)}
        else officeSay(to,'…','think',60000);
      });
    }else{
      officePaper(officeBoardPoint(),to,()=>{officeSay(to,(ev.from||'someone')+' asks: '+(ev.text||''),'say')});
    }
    officeLog(`${ev.from} asked ${ev.to}: ${String(ev.text||'').slice(0,90)}`);
    return;
  }
  // the reply: said by the one who was asked, at its own desk
  const who=officeMatch(ev.from),asker=officeMatch(ev.to);
  officeLog(`${ev.from} answered ${ev.to}: ${String(ev.text||'').slice(0,90)}`);
  if(!who&&String(ev.from||'').includes('@')){
    // the other team's answer comes back on paper to whoever sent the work
    if(asker)officePaper(officeBoardPoint(),asker,()=>officeSay(asker,ev.from+': '+(ev.text||''),'say',OF_SAY_MS+2000));
    return;
  }
  if(asker&&asker.visit&&asker.visit.to===(who&&who.key)&&!asker.visit.asked){asker.visit.reply=ev.text;return}
  officeReply(asker,who,ev.text);
}
/* The answer, at the answerer's desk; the asker thanks it and walks back. */
function officeReply(asker,who,text){
  if(who){officeSay(who,text,'say',OF_SAY_MS+2000);officeWork(who,true)}
  if(asker&&asker.visit){
    const a=asker,v=a.visit;
    setTimeout(()=>{if(a.visit===v){officeSay(a,'thanks!','say',1800);officeHome(a)}},OFFICE.static?0:OF_SAY_MS);
  }
}
/* A run of a mission, or of one specialist. The run id → who map is how a bare `step`
   (which names a tool and no agent) lands on the right desk. */
function officeFabric(ev){
  const O=OFFICE,e=ev.event;
  if(e==='flow_start'||e==='flow_end'||e==='approval'||e==='parked'||e==='audit'||e==='review'||(e==='status'&&ev.status!=='running'))companySoon();
  if(e==='review')return officeReview(ev);
  if(e==='flow_start'){O.missions[ev.flow]=performance.now();if(ev.run_id)O.flowRuns[ev.run_id]=ev.flow;
    officeLog(`mission ${ev.flow} started`);officeKick();return}
  if(e==='flow_end'){if(ev.flow)delete O.missions[ev.flow];else O.missions={};
    if(ev.run_id){const set=O.meet[ev.run_id];delete O.meet[ev.run_id];
      if(O.meeting&&O.meeting.run===ev.run_id){O.meeting=null;
        (set?[...set]:[]).forEach(k=>{const p=O.people[k];if(p&&p.visit&&p.visit.meet)officeHome(p)})}
      delete O.flowRuns[ev.run_id]}
    return}
  if(e==='node_add'){
    const to=officeMatch(ev.agent);
    if(to){officePaper(officeBoardPoint(),to,()=>{officeWork(to,true);officePop(to,'!');
      officeSay(to,'on it: '+(ev.task||''),'think',20000)});
      officeLog(`${to.label} got work: ${String(ev.task||'').slice(0,90)}`)}
    else if(ev.agent&&String(ev.agent).includes('@'))officeLog(`work went to ${ev.agent} on a linked team`);
    return;
  }
  if(e==='status'&&ev.ref){
    const p=officeMatch(ev.ref);if(!p)return;
    // a boss's sign-off run: officeReview draws it from the review events, so the run's
    // own start and end must not also light a meeting or send a "done ✓"
    if(ev.kind==='review')return;
    // a free-talk message is a run too, but saying something is not finishing a task:
    // its words are drawn at the table (officeFreeTalk), so its end draws no "done ✓"
    if(ev.kind==='freetalk'&&ev.status!=='running'){delete O.runs[ev.run_id];return}
    if(ev.status==='running'){O.runs[ev.run_id]=p.key;officeWork(p,true);p.stuck=0;
      if(ev.parent_run&&O.flowRuns[ev.parent_run]){(O.meet[ev.parent_run]=O.meet[ev.parent_run]||new Set()).add(p.key);
        officeMeetSync(ev.parent_run)}
      return}
    delete O.runs[ev.run_id];
    const ok=ev.status==='ok'||ev.status==='done';
    officeWork(p,false);
    if(p.hand)officeDeEscalate(p,ok);
    if(ev.parent_run&&O.meet[ev.parent_run]){O.meet[ev.parent_run].delete(p.key);
      if(p.visit&&p.visit.meet===ev.parent_run){p.visit=null;if(!O.handed[p.key])officeHome(p)}
      officeMeetSync(ev.parent_run)}
    // stalled work stays said at the desk until the agent runs again
    if(!ok){p.stuck=performance.now();p.stuckWhy=ev.status==='timeout'?'timed out':ev.status==='cancelled'?'stopped':'hit a snag'}
    if(officeReport(p,ok))return;
    officeSay(p,ok?'done ✓':'hit a snag ✗','say',3200);
    if(ev.parent_run)officePaper(officeHead(p),{x:officeBoardPoint().x,y:officeBoardPoint().y+20,board:1});
    return;
  }
  // what someone is doing right now, said over their desk until the next thing
  if(e==='thinking'){const p=O.people[O.runs[ev.run_id]];
    if(p&&ev.text&&(!p.say||p.say.kind==='think')&&performance.now()-(p.thinkAt||0)>4000){p.thinkAt=performance.now();
      officeSay(p,'… '+String(ev.text).replace(/\s+/g,' ').trim().slice(-90),'think',15000)}return}
  if(e==='step'&&ev.status==='start'){const p=O.people[O.runs[ev.run_id]];if(p){officeBurst(p,ev.tool);
    officeSay(p,String(ev.tool||'working')+(ev.detail?' · '+String(ev.detail):''),'think',60000);
    if(OF_WRITES.has(ev.tool)){const c=officeCabinetAt();
      if(c)officePaper(officeHead(p),{x:c.x+c.w/2,y:c.y+10,board:1},()=>{O.newFiles=(O.newFiles||0)+1;officeKick()})}}return}
  if(e==='approval'){
    const p=officeMatch(ev.ref)||O.people[O.runs[ev.run_id]];if(!p)return;
    if(ev.state==='asked'){officeEscalate(p,ev.tool);
      officeLog(`${p.label} is waiting for you to allow ${ev.tool||'a step'}`)}
    else officeDeEscalate(p,ev.state==='allowed');
  }
}
/* ---------------- huddles: the meeting room ---------------- */
function officeHuddle(names,cid){
  const O=OFFICE;
  if(O.meeting){const run=O.meeting.run;O.meeting=null;
    (O.meet[run]?[...O.meet[run]]:[]).forEach(k=>{const p=O.people[k];if(p&&p.visit&&p.visit.meet)officeHome(p)})}
  O.huddle={cid:cid||'',who:[],until:performance.now()+25000};
  (names||[]).forEach(n=>{const p=officeMatch(n);if(p)officeHuddleJoin(p)});
  officeLog(`huddle: ${(names||[]).join(', ')}`);
}
function officeHuddleJoin(p){
  const O=OFFICE,h=O.huddle;if(!h||h.who.includes(p))return;
  h.who.push(p);officeWork(p,true);
  const r=officeRoomOf('meeting')||officeRoomOf('lounge')||officeRoomOf('lead');
  p.visit={huddle:1};
  officeWalk(p,officeTableSpot(h.who.length-1),'stand');
}
/* A seat at the meeting table: three behind it (feet at its far edge), three in front,
   then the two ends. Huddles and missions share the one table. */
function officeTableSpot(i){
  const r=officeRoomOf('meeting')||officeRoomOf('lounge')||officeRoomOf('lead');
  const cx=r.x+r.w/2, ty=r.y+OF_WALL+92+(r.grow||0)*.45;
  // the first two sit apart, so two people and the card on the table can all be read
  const spots=[[-70,-30],[70,-30],[0,-36],[-58,64],[58,64],[0,68],[-128,20],[128,20]];
  const s=spots[i%spots.length];return {x:cx+s[0],y:ty+s[1]};
}
/* A mission working with two or more specialists at once meets at the table, with the
   mission's name on the card, and each goes back to its desk as its part ends. One
   specialist working alone stays at its desk: a meeting of one is not a meeting. A
   huddle has the room first. */
function officeMeetSync(runId){
  const O=OFFICE,set=O.meet[runId];if(!set)return;
  const who=[...set].map(k=>O.people[k]).filter(Boolean);
  if(who.length>=2&&!O.huddle&&(!O.meeting||O.meeting.run===runId)){
    O.meeting={run:runId,flow:O.flowRuns[runId]||'mission'};
    who.forEach((p,i)=>{
      if(p.visit&&p.visit.meet===runId)return;
      if(p.visit&&!p.visit.meet)return;          // asking someone, escalating: it comes later
      p.visit={meet:runId};officeWalk(p,officeTableSpot(i),'stand');
    });
    officeLog(`${O.meeting.flow}: ${who.map(p=>p.label).join(', ')} are working on it together`);
  }else if(who.length<2&&O.meeting&&O.meeting.run===runId){
    O.meeting=null;who.forEach(p=>{if(p.visit&&p.visit.meet===runId)officeHome(p)});
  }
  officeKick();
}
/* Waiting for you is a walk to your agent's office, hand up. The bubble counts the
   minutes, so a question nobody has answered looks like one. Answered, it goes back
   to the table or its desk. */
function officeEscalate(p,tool){
  const O=OFFICE,lead=O.people['@agent'];
  of3Need(p);
  p.hand=1;p.waitSince=performance.now();p.waitTool=tool||'a step';
  officeSay(p,'? needs you: '+p.waitTool,'shout',36e5);
  if(p===lead||!lead||O.static)return;
  p.back=p.visit&&p.visit.meet?p.visit.meet:null;
  const visit={escalate:1};p.visit=visit;
  officeWalk(p,officeBeside(lead.home,64,58),'stand');
}
function officeDeEscalate(p,ok){
  p.hand=0;p.waitSince=0;
  officeSay(p,ok?'thanks!':'ok, not that','say',2000);
  if(p.visit&&p.visit.escalate){
    const back=p.back;p.back=null;p.visit=null;
    const O=OFFICE,set=back&&O.meet[back];
    if(set&&set.has(p.key)&&O.meeting&&O.meeting.run===back){
      p.visit={meet:back};officeWalk(p,officeTableSpot([...set].indexOf(p.key)),'stand')}
    else setTimeout(()=>officeHome(p),OFFICE.static?0:900);
  }
}
/* Free talk (24f) is the team hanging out: everybody in it gathers at the meeting table
   when the first word is said, each message is said there, and they go back to their
   desks when it ends. It used to be dropped here with the agents' asks, so the Office
   sat still while four of them talked, with a "done ✓" over a desk after each line.
   No end heard (a dropped socket) still ends it after OF_FT_QUIET with nothing said. */
var OF_FT_QUIET=90000;
function officeFreeTalk(label,ev){
  const O=OFFICE;
  if(ev.end){if(O.huddle&&O.huddle.ft===ev.id)officeHuddleEnd();return}
  if(!O.huddle||O.huddle.ft!==ev.id){officeHuddle(ev.agents&&ev.agents.length?ev.agents:[label],'');O.huddle.ft=ev.id}
  O.huddle.until=performance.now()+OF_FT_QUIET;
  const p=officeMatch(label);if(!p)return;
  // one line at a time: whoever spoke before fades as the next one starts
  const now=performance.now();
  O.huddle.who.forEach(q=>{if(q!==p&&q.say&&q.say.kind==='say')q.say.ms=Math.min(q.say.ms,now-q.say.at+1200)});
  officeHuddleJoin(p);officeSay(p,ev.text,'say',OF_SAY_MS+2500);
  officeLog(`${p.label} (free talk): ${String(ev.text||'').slice(0,90)}`);
}
function officeHuddleEnd(){
  const O=OFFICE,h=O.huddle;if(!h)return;O.huddle=null;
  h.who.forEach(p=>{officeWork(p,false);officeHome(p)});
}

/* ---------------- the loop ---------------- */
function officeKick(){
  const O=OFFICE;if(!O.w||!O.ctx)return;
  if(O.static||!officeAwake()){if(officeAwake())officeDraw();else officeSnooze();return}
  if(!O.raf){O.last=performance.now();O.raf=requestAnimationFrame(officeFrame)}
}
/* A window is re-kicked by winTick when it is seen again. The scene has nobody to do
   that, so it looks again once a second — a timer, not a frame loop. */
function officeSnooze(){
  const S=OFFICE_SCENE;if(!(OFFICE.w&&OFFICE.w.scene)||!S.on)return;
  clearTimeout(S.wake);S.wake=setTimeout(officeKick,1000);
}
function officeMoving(){
  const O=OFFICE;
  return O.papers.length||O.bursts.length||O.pops.length||Object.values(O.people).some(p=>p.mode==='walk'||p.busy||p.say||p.hop||officeTwinBorn(p)<1)
    ||!!(O.L&&O.L.radial&&of3Moving());
}
/* The pet and the game of fetch are decor, not work: on a small machine's own screen they
   move at a few frames a second. They kept a Pi 3 drawing 30 a second with nothing happening. */
function officeDecorMoving(){const O=OFFICE;return (O.pet&&O.pet.walking)||!!O.ball}
function officeLight(){return liteScreen()}   // a small machine's own screen (01b-immersive.js)
function officeFrame(now){
  const O=OFFICE;O.raf=0;
  if(!O.w||!O.ctx)return;
  if(!officeAwake())return officeSnooze();      // asleep: the next wake re-kicks
  const work=officeMoving(),decor=!work&&officeDecorMoving(),dt=(now-O.last)/1000;
  // On a small machine people step like an old arcade game (8 a second) rather than glide
  // at 30: the figures are pixel art already, and it is a quarter of the drawing.
  // At rest on a small machine nothing changes but a blink and the clock, so it draws once in
  // two seconds: measured, the comic office at two frames a second was a whole core of a
  // software-rendered screen.
  // The island's sea is the one thing that moves at rest, so on a machine with a real GPU it
  // ripples at 12 a second, like the World's water. Software rendering keeps 6.
  const sea=OF3.island&&(OF3.hq||OF3.live&&!O.static)&&OF3.cv&&OF3.cv.isConnected;
  const play=typeof TG==='object'&&TG.on,out=OF3.island&&OF3.hq&&OF3.view&&OF3.ch/OF3.view.h>125&&islStrolling();      // close enough to see a step
  const light=officeLight(),every=work?(light?1/8:1/30):decor?(light?1/4:1/30):(light?2:sea?1/15:1/6);
  // 1/75, not 1/60: a 60 Hz screen's frames are never exactly on time, and one judged early is skipped
  const due=play?(OF3.hq?1/75:1/30):tuEvery(out?Math.min(every,1/24):every,work);       // 24tm: how the town keeps up with a hand
  if(dt<due){
    // not due yet: wait on a timer, not on every refresh (a frame asked for is a frame drawn)
    O.raf=-1;O.wait=setTimeout(()=>{O.raf=requestAnimationFrame(officeFrame)},Math.max(4,(due-dt)*1000-4));return}
  O.last=now;tuPace(dt);
  // one bad frame must not end the loop: an exception here used to leave the
  // Office blank until it was closed and opened again
  try{officeStep(Math.min(.1,dt));officeDraw()}catch(e){console.warn('office frame',e)}
  O.raf=requestAnimationFrame(officeFrame);
}
function officeStep(dt){
  const O=OFFICE,now=performance.now();O.t+=dt;
  Object.values(O.people).forEach(p=>{
    if(p.mode==='walk'&&p.path.length){
      let d=(p.speed||OF_SPEED)*dt;
      while(d>0&&p.path.length){
        const q=p.path[0],dx=q.x-p.x,dy=q.y-p.y,l=Math.hypot(dx,dy);
        if(l<=d){p.x=q.x;p.y=q.y;d-=l;p.path.shift()}else{p.x+=dx/l*d;p.y+=dy/l*d;d=0}
      }
      if(!p.path.length)officeArrive(p);
    }
    if(p.busy&&now-p.busy>OF_WORK_MS&&!p.hand&&!officeLive(p))p.busy=0;
    // an unanswered question says how long it has waited
    if(p.hand&&p.waitSince&&p.say&&p.say.kind==='shout'){const m=Math.floor((now-p.waitSince)/60000);
      const t='? needs you: '+p.waitTool+(m?` · ${m} min`:'');if(p.say.text!==t)p.say.text=t}
    if(p.stuck&&now-p.stuck>OF_STUCK_MS)p.stuck=0;
    if(p.say&&now-p.say.at>p.say.ms)p.say=null;
  });
  O.papers=O.papers.filter(pp=>{if(now-pp.at>=pp.ms){if(pp.fn)pp.fn();return false}return true});
  O.bursts=O.bursts.filter(b=>now-b.at<1500);
  O.pops=O.pops.filter(b=>now-b.at<1100);
  if(O.huddle&&O.huddle.until<now&&!O.huddle.cid)officeHuddleEnd();
  if(O.pet)officePetStep(dt);
  officeExtrasStep(dt);
  officeLine();
}
function officeLine(){
  const el=OFFICE.w&&OFFICE.w.el.querySelector('#of-line');if(!el||!OFFICE.view)return;
  const ps=Object.values(OFFICE.people), n=ps.length-1, busy=ps.filter(p=>p.busy).length;
  const talk=ps.filter(p=>p.visit&&!p.visit.meet).length, jobs=Object.keys(OFFICE.missions).length+Object.keys(OFFICE.convWho).length;
  // one agent on screen: the specialists still exist and still work, so say how many
  const k=faceBuddy()?(OFFICE.view.agents||[]).length:n;
  const txt=`${OFFICE.view.office.name} · ${busy?busy+' working':'all quiet'}${jobs>1?' on '+jobs+' things':''}${talk?' · '+talk+' on the move':''} · ${k} ${k===1?'specialist':'specialists'}${faceBuddy()&&k?' behind your agent':''}`;
  if(el.textContent!==txt)el.textContent=txt;
  const t=OFFICE.w.el.querySelector('.of-title');if(t)t.textContent=OFFICE.view.style.label;
}

/* ---------------- drawing: the room layer (once per layout) ---------------- */
function ofRR(ctx,x,y,w,h,r){ctx.beginPath();if(ctx.roundRect)ctx.roundRect(x,y,w,h,r);else ctx.rect(x,y,w,h)}
function ofInk(ctx,lw){ctx.strokeStyle=OF_INK;ctx.lineWidth=lw||2.6;ctx.lineJoin='round';ctx.lineCap='round';ctx.stroke()}
function ofLum(h){const v=[1,3,5].map(i=>parseInt(String(h).slice(i,i+2),16)||0);return v[0]*.299+v[1]*.587+v[2]*.114}
function ofHash(s){let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}return (h>>>0)/4294967295}
function ofMix(a,b,t){const p=x=>[1,3,5].map(i=>parseInt(x.slice(i,i+2),16));const A=p(a),B=p(b);
  return '#'+A.map((v,i)=>Math.round(v+(B[i]-v)*t).toString(16).padStart(2,'0')).join('')}
function ofFont(ctx,size,weight,italic){ctx.font=`${italic?'italic ':''}${weight||700} ${size}px ${OFFICE.font||'sans-serif'}`}
function officeBg(){
  const O=OFFICE;if(!O.L||!O.cv)return;
  const c=O.bg||(O.bg=officeBgCanvas());
  c.width=O.cv.width;c.height=O.cv.height;O.bgLost=false;
  const ctx=c.getContext('2d'),st=O.view.style,L=O.L;
  ctx.setTransform(O.dpr*O.s,0,0,O.dpr*O.s,0,0);
  // the building: hallways and the spine, a flat tone under everything
  ctx.fillStyle=ofMix(st.wall,'#000000',.55);ctx.fillRect(0,0,L.W,L.H);
  ctx.fillStyle=ofMix(st.floor[1],'#000000',.18);
  L.rowsY.forEach(y=>ctx.fillRect(OF_M,y-OF_HALL/2+3,L.W-OF_M*2,OF_HALL-6));
  ctx.fillRect(OF_M,OF_M,OF_SPINE-6,L.H-OF_M*2);
  ofDots(ctx,OF_M,OF_M,OF_SPINE-6,L.H-OF_M*2,'#000000',.12,9);
  L.rooms.forEach((r,i)=>officeRoomBg(ctx,r,i));
  ctx.setTransform(1,0,0,1,0,0);
}
/* The rooms are painted ONCE, so a canvas the GPU dropped has to be painted again. Chrome
   blanks a 2D canvas when its GPU context is lost (memory pressure, a GPU process reset);
   the people are redrawn every frame and came back, the rooms stayed dark (reported with a
   screenshot of desks floating on black). */
function officeBgCanvas(){
  const c=document.createElement('canvas');
  c.addEventListener('contextlost',()=>{if(OFFICE.bg===c)OFFICE.bgLost=true});
  c.addEventListener('contextrestored',()=>{if(OFFICE.bg===c){officeBg();officeKick()}});
  return c;
}
function officeBgGone(){
  const O=OFFICE;if(O.bgLost)return true;
  try{const x=O.bg&&O.bg.getContext('2d');return !!(x&&x.isContextLost&&x.isContextLost())}catch(e){return false}
}
/* Halftone: the comic printer's dot, used for every shadow. */
function ofDots(ctx,x,y,w,h,color,alpha,step){
  ctx.save();ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip();
  ctx.globalAlpha=alpha;ctx.fillStyle=color;
  for(let j=0,yy=y;yy<y+h+step;yy+=step,j++)for(let xx=x+(j%2?step/2:0);xx<x+w+step;xx+=step){
    ctx.beginPath();ctx.arc(xx,yy,step*.22,0,6.283);ctx.fill()}
  ctx.restore();
}
function officeFloor(ctx,r,st,idx){
  const x=r.x,y=r.y+OF_WALL,w=r.w,h=r.h-OF_WALL,a=st.floor[0],b=st.floor[1];
  ctx.save();ctx.beginPath();ctx.rect(x,y,w,h);ctx.clip();
  ctx.fillStyle=a;ctx.fillRect(x,y,w,h);
  ctx.fillStyle=b;ctx.strokeStyle=b;ctx.lineWidth=2;
  const p=st.pattern;
  if(p==='dots'){ofDots(ctx,x,y,w,h,b,1,14)}
  else if(p==='planks'){for(let yy=y+22,k=0;yy<y+h;yy+=22,k++){ctx.beginPath();ctx.moveTo(x,yy);ctx.lineTo(x+w,yy);ctx.stroke();
      for(let xx=x+(k%2?40:95);xx<x+w;xx+=130){ctx.beginPath();ctx.moveTo(xx,yy-22);ctx.lineTo(xx,yy);ctx.stroke()}}}
  else if(p==='tiles'){for(let yy=y,j=0;yy<y+h;yy+=36,j++)for(let xx=x+(j%2)*36;xx<x+w;xx+=72)ctx.fillRect(xx,yy,36,36)}
  else if(p==='rug'){ofRR(ctx,x+18,y+22,w-36,h-40,18);ctx.fill();ctx.lineWidth=3;ctx.strokeStyle=ofMix(st.accent,a,.45);
    ofRR(ctx,x+28,y+32,w-56,h-60,12);ctx.stroke()}
  else if(p==='grid'){ctx.lineWidth=2;for(let yy=y;yy<y+h;yy+=48)for(let xx=x;xx<x+w;xx+=48){ctx.strokeRect(xx+3,yy+3,42,42);
      [[8,8],[40,8],[8,40],[40,40]].forEach(q=>{ctx.beginPath();ctx.arc(xx+q[0],yy+q[1],1.8,0,6.283);ctx.fill()})}}
  else if(p==='stone'){for(let k=0;k<Math.floor(w*h/1500);k++){const u=ofHash(r.name+k),v=ofHash(k+r.name+'y');
      ctx.beginPath();ctx.ellipse(x+u*w,y+v*h,10+u*9,6+v*5,u*3,0,6.283);ctx.fill()}}
  // the wall's shadow on the floor, in dots
  ofDots(ctx,x,y,w,16,'#000000',.22,7);
  ctx.restore();
}
function officeRoomBg(ctx,r,idx){
  const O=OFFICE,st=O.view.style,col=O.view.colors[r.color]||st.accent,decor=O.view.office.decor;
  officeFloor(ctx,r,st,idx);
  // the wall band, lit from above
  ctx.fillStyle=st.wall;ctx.fillRect(r.x,r.y,r.w,OF_WALL);
  ctx.fillStyle=ofMix(st.wall,'#ffffff',.18);ctx.fillRect(r.x,r.y,r.w,6);
  // the sign first in the reading order — a plaque in the department's colour, inside the
  // wall band — and the windows share out whatever wall is left beside it
  ofFont(ctx,12.5,800);const label=r.name.toUpperCase();
  const tw=Math.min(r.w*.6,ctx.measureText(label).width+22);
  const board=r.kind==='lead'&&decor.includes('whiteboard'), poster=decor.includes('posters')&&r.w>260&&r.kind!=='lead';
  const wx0=r.x+tw+26, wx1=r.x+r.w-(board?r.w*.4:poster?54:12);
  const nwin=Math.max(0,Math.min(3,Math.floor((wx1-wx0)/120)));
  for(let i=0;i<nwin;i++)officeWindow(ctx,wx0+(i+.5)*(wx1-wx0)/nwin-26,r.y+10,52,26,st);
  if(poster){
    const px=r.x+r.w-44;ctx.fillStyle=col;ofRR(ctx,px,r.y+8,30,30,3);ctx.fill();ofInk(ctx,2);
    ofFont(ctx,10,900,true);ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';
    ctx.fillText(['POW!','ZAP!','SHIP','WOW!'][Math.floor(ofHash(r.name)*4)],px+15,r.y+23);
  }
  // furniture that never moves
  if(decor.includes('plants')){officePlant(ctx,r.x+r.w-22,r.y+r.h-14,col);if(r.w>300)officePlant(ctx,r.x+22,r.y+r.h-14,col)}
  if(r.kind==='meeting')officeTable(ctx,r);
  if(r.kind==='lounge')officeLounge(ctx,r,decor,st);
  // below the mission board, never behind it
  if(r.kind==='lead'&&decor.includes('bookshelf'))officeShelf(ctx,r.x+r.w-40,r.y+OF_WALL+130+(r.grow||0)*.4);
  if(r.kind==='lead')officeCabinetBg(ctx,r);
  // the room's outline, broken for the door
  const dw=46;
  ctx.beginPath();ctx.moveTo(r.door-dw/2,r.y+r.h);ctx.lineTo(r.x+6,r.y+r.h);ctx.arcTo(r.x,r.y+r.h,r.x,r.y,6);
  ctx.arcTo(r.x,r.y,r.x+r.w,r.y,6);ctx.arcTo(r.x+r.w,r.y,r.x+r.w,r.y+r.h,6);ctx.arcTo(r.x+r.w,r.y+r.h,r.x,r.y+r.h,6);
  ctx.lineTo(r.door+dw/2,r.y+r.h);ofInk(ctx,3.4);
  ctx.beginPath();ctx.moveTo(r.x,r.y+OF_WALL);ctx.lineTo(r.x+r.w,r.y+OF_WALL);ofInk(ctx,2.2);
  ctx.fillStyle=ofMix(col,'#000000',.2);ofRR(ctx,r.door-dw/2+6,r.y+r.h-3,dw-12,8,3);ctx.fill();
  ctx.fillStyle=col;ofRR(ctx,r.x+10,r.y+11,tw,24,5);ctx.fill();ofInk(ctx,2.4);
  ofFont(ctx,12.5,800);ctx.fillStyle='#fff';ctx.textAlign='left';ctx.textBaseline='middle';
  ctx.save();ctx.beginPath();ctx.rect(r.x+10,r.y+8,tw-8,32);ctx.clip();
  ctx.fillText(label,r.x+21,r.y+23.5);ctx.restore();
  if((r.kind==='floor'||r.kind==='dept')&&!r.members.length){
    ofFont(ctx,12,600);ctx.fillStyle=ofMix(st.floor[0],OF_INK,.6);ctx.textAlign='center';
    ctx.fillText(O.view.agents.length?'nobody here yet — move someone in with Design':'no specialists yet',r.x+r.w/2,r.y+OF_WALL+80);
  }
}
function officeWindow(ctx,x,y,w,h,st){
  const night=st.pattern==='grid'||ofLum(st.wall)<70;
  ctx.fillStyle=st.pattern==='grid'?'#070b18':night?'#1e1b4b':'#bfe8ff';
  if(st.pattern==='grid'){ctx.beginPath();ctx.ellipse(x+w/2,y+h/2,h/2+3,h/2,0,0,6.283);ctx.fill();ofInk(ctx,2.4);
    ctx.fillStyle='#fff';[[.3,.4],[.6,.25],[.7,.7],[.45,.65]].forEach(q=>ctx.fillRect(x+w/2-h/2+q[0]*h,y+q[1]*h,1.6,1.6));return}
  ofRR(ctx,x,y,w,h,3);ctx.fill();
  if(!night){ctx.fillStyle='#fff';ctx.beginPath();ctx.arc(x+16,y+15,5,0,6.283);ctx.arc(x+22,y+13,6,0,6.283);ctx.arc(x+28,y+16,4.5,0,6.283);ctx.fill()}
  else{ctx.fillStyle='#fde68a';ctx.beginPath();ctx.arc(x+w-13,y+9,4,0,6.283);ctx.fill()}
  ofRR(ctx,x,y,w,h,3);ofInk(ctx,2.2);ctx.beginPath();ctx.moveTo(x+w/2,y);ctx.lineTo(x+w/2,y+h);ofInk(ctx,1.6);
}
/* The filing cabinet: where everything your agents made is kept. It stands in your
   agent's office, a paper flies into it when an agent saves a file, and a tap (or the
   bar's Files button) opens the list, each with Open and Download. */
var OF_WRITES=new Set(['write_file','save_report','save_asset','Write','Edit','NotebookEdit']);
function officeCabinetAt(){
  const r=officeRoomOf('lead');if(!r)return null;
  return {x:r.x+14,y:r.y+OF_WALL+56+(r.grow||0)*.3,w:34,h:62};
}
function officeCabinetBg(ctx,r){
  const c=officeCabinetAt();if(!c)return;
  ctx.fillStyle='#8b95a7';ofRR(ctx,c.x,c.y,c.w,c.h,3);ctx.fill();ofInk(ctx,2.2);
  for(let i=0;i<3;i++){const y=c.y+5+i*19;
    ctx.fillStyle='#aeb7c6';ofRR(ctx,c.x+4,y,c.w-8,15,2);ctx.fill();ofInk(ctx,1.4);
    ctx.fillStyle=OF_INK;ctx.fillRect(c.x+c.w/2-5,y+6,10,2.4)}
  ofFont(ctx,8.5,900);ctx.fillStyle=OF_INK;ctx.textAlign='center';ctx.textBaseline='top';
  ctx.fillText('FILES',c.x+c.w/2,c.y+c.h+3);
}
function officeMeetingDraw(ctx){
  const O=OFFICE;if(!O.meeting)return;const r=officeRoomOf('meeting');if(!r)return;
  const cx=r.x+r.w/2,cy=r.y+OF_WALL+92+(r.grow||0)*.45;
  ofFont(ctx,10.5,900);const t=O.meeting.flow.length>22?O.meeting.flow.slice(0,21)+'…':O.meeting.flow;
  const w=Math.max(60,ctx.measureText(t).width+16);
  ctx.fillStyle='#fde68a';ofRR(ctx,cx-w/2,cy-9,w,18,3);ctx.fill();ofInk(ctx,1.6);
  ctx.fillStyle=OF_INK;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(t,cx,cy+.5);
}
function officeStuckDraw(ctx,p){
  // under its own name tag, so it cannot be read as the neighbour's
  ofFont(ctx,9.5,900);const t='✗ '+(p.stuckWhy||'stuck'),w=ctx.measureText(t).width+12;
  const x=p.home.x-w/2,y=p.home.y+47;
  ctx.fillStyle='#ef4444';ofRR(ctx,x,y,w,16,4);ctx.fill();ofInk(ctx,1.6);
  ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(t,p.home.x,y+8.5);
}
function officeCabinetDraw(ctx){
  const O=OFFICE,c=officeCabinetAt();if(!c||!O.newFiles)return;
  const bx=c.x+c.w-2,by=c.y+2;
  ctx.fillStyle='#ef4444';ctx.beginPath();ctx.arc(bx,by,9,0,6.283);ctx.fill();ofInk(ctx,1.8);
  ofFont(ctx,9.5,900);ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';
  ctx.fillText(O.newFiles>9?'9+':String(O.newFiles),bx,by+.5);
}
async function officeFiles(open){
  const O=OFFICE,el=O.w&&O.w.el.querySelector('.of-files');if(!el)return;
  if(open===undefined)open=el.hidden;
  el.hidden=!open;if(!open)return;
  O.newFiles=0;officeKick();
  el.innerHTML='<p class="mut">looking…</p>';
  let d;try{d=await apiJSON('/api/files/recent?limit=40')}catch(e){el.innerHTML=`<p class="mut">${esc(e.message||String(e))}</p>`;return}
  const ago=t=>{const s=(Date.now()/1000-t);return s<3600?Math.max(1,Math.round(s/60))+' min ago':s<86400?Math.round(s/3600)+' h ago':Math.round(s/86400)+' d ago'};
  const files=d.files||[];
  el.innerHTML=`<div class="of-fhead"><b>What your agents made</b>
      <button class="endbtn of-fx" aria-label="Close">✕</button></div>
    ${files.length?files.map(f=>`<div class="of-fitem">${fileChipHTML(f)}<small>${esc(ago(f.mtime))}${f.rel.includes('/')?' · '+esc(f.rel.split('/').slice(0,-1).join('/')):''}</small></div>`).join('')
      :'<p class="mut">Nothing yet. Ask your agent for a deck or a report and it lands here.</p>'}
    <button class="endbtn of-fall">Open the Files app</button>`;
  el.querySelector('.of-fx').onclick=()=>officeFiles(false);
  el.querySelector('.of-fall').onclick=()=>openApp('files');
  fileChipWire(el);
}
function officePlant(ctx,x,y,col){
  ctx.fillStyle='#16a34a';[[-7,-18,8],[6,-20,8],[0,-28,9],[-2,-14,7]].forEach(q=>{ctx.beginPath();ctx.ellipse(x+q[0],y+q[1],q[2]*.62,q[2],q[0]*.05,0,6.283);ctx.fill();ofInk(ctx,1.6)});
  ctx.fillStyle=ofMix(col,'#7c2d12',.55);ofRR(ctx,x-8,y-12,16,14,2);ctx.fill();ofInk(ctx,2);
}
function officeShelf(ctx,x,y){
  ctx.fillStyle='#8b5a2b';ofRR(ctx,x-18,y-40,36,64,3);ctx.fill();ofInk(ctx,2.2);
  const books=['#ef4444','#3b82f6','#f59e0b','#10b981','#a855f7','#f43f5e'];
  for(let s=0;s<3;s++){for(let b=0;b<4;b++){ctx.fillStyle=books[(s*4+b)%books.length];ctx.fillRect(x-14+b*7,y-36+s*21,5,16)}
    ctx.beginPath();ctx.moveTo(x-18,y-19+s*21);ctx.lineTo(x+18,y-19+s*21);ofInk(ctx,1.6)}
}
function officeTable(ctx,r){
  const cx=r.x+r.w/2,cy=r.y+OF_WALL+92+(r.grow||0)*.45;
  ctx.fillStyle='#00000026';ctx.beginPath();ctx.ellipse(cx,cy+10,112,34,0,0,6.283);ctx.fill();
  ctx.fillStyle='#f8fafc';ctx.beginPath();ctx.ellipse(cx,cy,108,30,0,0,6.283);ctx.fill();ofInk(ctx,3);
  ctx.fillStyle='#fde68a';ofRR(ctx,cx-14,cy-6,28,12,2);ctx.fill();ofInk(ctx,1.6);   // the notes nobody reads
}
function officeLounge(ctx,r,decor,st){
  const x=r.x,y=r.y+OF_WALL+(r.grow||0)*.4;
  // the sofa
  ctx.fillStyle=ofMix(st.accent,'#1e293b',.35);ofRR(ctx,x+24,y+40,120,44,10);ctx.fill();ofInk(ctx,2.6);
  ctx.fillStyle=ofMix(st.accent,'#ffffff',.15);ofRR(ctx,x+32,y+58,48,22,6);ctx.fill();ofInk(ctx,1.8);ofRR(ctx,x+88,y+58,48,22,6);ctx.fill();ofInk(ctx,1.8);
  if(decor.includes('coffee')){ctx.fillStyle='#334155';ofRR(ctx,x+r.w-58,y+18,34,46,4);ctx.fill();ofInk(ctx,2.4);
    ctx.fillStyle='#ef4444';ctx.beginPath();ctx.arc(x+r.w-41,y+30,4,0,6.283);ctx.fill();
    ctx.fillStyle='#fff';ofRR(ctx,x+r.w-47,y+46,12,12,2);ctx.fill();ofInk(ctx,1.4)}
  if(decor.includes('arcade')){const ax=x+r.w-100;ctx.fillStyle='#7c3aed';ofRR(ctx,ax,y+10,32,62,4);ctx.fill();ofInk(ctx,2.4);
    ctx.fillStyle='#22d3ee';ofRR(ctx,ax+5,y+18,22,16,2);ctx.fill();ofInk(ctx,1.4)}
  if(decor.includes('bookshelf'))officeShelf(ctx,x+r.w/2+30,y+60);
}

/* ---------------- drawing: every frame ---------------- */
function officeSheet(key){
  const a=(typeof AVATARS!=='undefined')&&AVATARS.by[key],v=a?a.v:0;
  let e=OFFICE.sheets[key];
  if(!e||e.v!==v){const img=new Image();img.decoding='async';img.onload=officeKick;
    img.src=avatarSrc(key,{sheet:1});e=OFFICE.sheets[key]={img,v}}
  return e.img.complete&&e.img.naturalWidth?e.img:null;
}
function officeDraw(){
  const O=OFFICE,ctx=O.ctx;if(!ctx||!O.L)return;
  if(O.L.radial)return of3Draw();
  const k=O.dpr*O.s;
  ctx.setTransform(1,0,0,1,0,0);ctx.clearRect(0,0,O.cv.width,O.cv.height);
  if(officeBgGone()){O.bg=null;officeBg()}       // a fresh canvas when the old one was dropped
  if(O.bg&&O.bg.width&&O.bg.height)ctx.drawImage(O.bg,0,0);
  ctx.setTransform(k,0,0,k,0,0);
  officeBoard(ctx);
  // desks in depth order, each with its owner if the owner is sitting at it
  const ps=Object.values(O.people).sort((a,b)=>a.home.y-b.home.y);
  ps.forEach(p=>officeDesk(ctx,p));
  officeTwinLink(ctx);
  // everybody on their feet, back to front
  Object.values(O.people).filter(p=>p.mode!=='seat').sort((a,b)=>a.y-b.y).forEach(p=>officeSprite(ctx,p,p.x,p.y,false));
  officeExtrasDraw(ctx);
  if(O.pet)officePetDraw(ctx);
  if(O.ball)officeBallDraw(ctx);
  officeCabinetDraw(ctx);
  officeMeetingDraw(ctx);
  Object.values(O.people).forEach(p=>{if(p.stuck)officeStuckDraw(ctx,p)});
  // your agent in several conversations at once: a count badge by its head
  const chats=Object.keys(O.convWho).length,lead=O.people['@agent'];
  if(lead&&chats>1){const h=officeHead(lead),bx=h.x+26,by=h.y-18;
    ctx.fillStyle='#ef4444';ctx.beginPath();ctx.arc(bx,by,11,0,6.283);ctx.fill();ofInk(ctx,2);
    ofFont(ctx,10.5,900);ctx.fillStyle='#fff';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText('×'+chats,bx,by+.5)}
  O.papers.forEach(pp=>officePaperDraw(ctx,pp));
  O.bursts.forEach(b=>officeBurstDraw(ctx,b));
  O.pops.forEach(b=>officePopDraw(ctx,b));
  // newest words on top, and every balloon placed clear of the ones already drawn — two
  // agents talking at once must read as two balloons, not one smudge
  const placed=[];
  Object.values(O.people).filter(p=>p.say).sort((a,b)=>b.say.at-a.say.at).forEach(p=>officeBubble(ctx,p,placed));
}
/* The mission board in the corner office: what is running, in marker. */
function officeBoard(ctx){
  const O=OFFICE,r=officeRoomOf('lead');if(!r||!O.view.office.decor.includes('whiteboard'))return;
  const x=r.x+r.w*.62,y=r.y+6,w=r.w*.34,h=72;
  ctx.fillStyle='#ffffff';ofRR(ctx,x,y,w,h,4);ctx.fill();ofInk(ctx,2.6);
  ofFont(ctx,10,900);ctx.fillStyle='#ef4444';ctx.textAlign='left';ctx.textBaseline='top';ctx.fillText('RIGHT NOW',x+8,y+7);
  const rows=officeNow();
  ofFont(ctx,10.5,700);ctx.fillStyle='#1d4ed8';
  if(!rows.length){ctx.fillStyle='#94a3b8';ctx.fillText('nothing running',x+8,y+26)}
  const cap=w-16,fit=t=>{while(t.length>4&&ctx.measureText(t).width>cap)t=t.slice(0,-2)+'…';return t};
  rows.slice(0,3).forEach((t,i)=>ctx.fillText(fit(i===2&&rows.length>3?`+${rows.length-2} more`:t),x+8,y+24+i*15));
}
/* Everything running at once, one line each: missions first, then conversations your
   agent is in, then how many specialists are at their desks working. The line under
   the title says the same in words (officeLine). */
function officeNow(){
  const O=OFFICE,rows=Object.keys(O.missions).map(n=>'▸ '+n);
  // an App Studio build sits in convWho as 'build'; it is a build, not a chat
  const chats=Object.keys(O.convWho).filter(c=>c!=='build').length;
  if('build' in O.convWho)rows.push('⚒ building an app');
  if(chats)rows.push(`✎ ${chats} ${chats===1?'chat':'chats'} going`);
  const busy=Object.values(O.people).filter(p=>p.busy&&p.key!=='@agent').length;
  if(busy)rows.push(`⚙ ${busy} at work`);
  return rows;
}
function officeDesk(ctx,p){
  const O=OFFICE,x=p.home.x,y=p.home.y,col=O.view.colors[p.room.color]||O.view.style.accent,st=O.view.style;
  const deskTop={pop:'#ffffff',loft:'#a0673a',tower:'#f1f5f9',cozy:'#d9a36a',space:'#9aa6b8',garden:'#ead9ad',night:'#6b5a80'}[O.view.office.style]||'#fff';
  const W=p.lead?128:104, now=performance.now(), lit=!!p.busy;
  // the twin's chair stands in a soft pool of its light, and says which CLI it answers on
  if(p.twin){const a=.22+(O.static?0:.08*Math.sin(now/600));ctx.fillStyle=`rgba(56,189,248,${a})`;
    ctx.beginPath();ctx.ellipse(x,y+44,W*.62,16,0,0,6.283);ctx.fill()}
  // the chair back, then its owner, then the desk in front of them
  ctx.fillStyle=ofMix(col,'#1e293b',.45);ofRR(ctx,x-22,y-40,44,46,10);ctx.fill();ofInk(ctx,2.2);
  if(p.twin&&p.twin.cli&&!p.say){ofFont(ctx,9.5,800);const t='◈ '+p.twin.cli,tw=ctx.measureText(t).width+14;
    ctx.fillStyle='#0c4a6e';ofRR(ctx,x+16,y-52,tw,15,7);ctx.fill();ctx.fillStyle='#e0f2fe';ctx.textAlign='left';ctx.textBaseline='middle';
    ctx.fillText(t,x+23,y-44.5)}
  if(p.mode==='seat')officeSprite(ctx,p,x,y+30,true);
  ctx.fillStyle=deskTop;ofRR(ctx,x-W/2,y-4,W,24,4);ctx.fill();ofInk(ctx,2.6);
  ctx.fillStyle=ofMix(deskTop,'#000000',.18);ofRR(ctx,x-W/2+4,y+20,W-8,30,3);ctx.fill();ofInk(ctx,2.6);
  ofDots(ctx,x-W/2+5,y+36,W-10,13,'#000000',.18,6);
  // the monitor beside them: dark until there is work, then lit in the department's colour
  const mx=x-W/2+6,my=y-30;
  ctx.fillStyle='#334155';ctx.fillRect(mx+14,my+22,6,10);
  ctx.fillStyle=lit?ofMix(col,'#ffffff',.25):'#1f2937';ofRR(ctx,mx,my,34,24,3);ctx.fill();ofInk(ctx,2.2);
  if(lit){ctx.fillStyle='#ffffffcc';for(let i=0;i<3;i++){const wl=8+((Math.sin(O.t*6+i*2+p.phase)+1)*8);ctx.fillRect(mx+5,my+5+i*6,wl,2.4)}}
  if(p.lead){ctx.fillStyle=lit?ofMix(col,'#ffffff',.25):'#1f2937';ofRR(ctx,x+W/2-40,my,34,24,3);ctx.fill();ofInk(ctx,2.2)}
  // a mug, so the desk is somebody's
  ctx.fillStyle=col;ofRR(ctx,x+W/2-(p.lead?52:20),y+2,10,11,2);ctx.fill();ofInk(ctx,1.6);
  // the nameplate on the desk front
  // a department's head wears a star on the nameplate (company.py); the lead agent has the blazer
  ofFont(ctx,11.5,800);const lb=(p.head?'★ ':'')+p.label,nm=lb.length>15?lb.slice(0,14)+'…':lb;
  const tw=Math.min(W-10,ctx.measureText(nm).width+16);
  ctx.fillStyle=lit?col:'#ffffff';ofRR(ctx,x-tw/2,y+26,tw,18,4);ctx.fill();ofInk(ctx,1.8);
  ctx.fillStyle=lit?'#ffffff':OF_INK;ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(nm,x,y+35.5);
  // working: what it answers on, in a tag above the monitor (the Crew stage's rule)
  const brain=O.brains[p.key];
  // hidden while a burst is up: the tool that just ran is the news, the brain is not
  if(lit&&brain&&p.mode==='seat'&&!p.say&&!O.bursts.some(b=>b.p===p)){ofFont(ctx,9.5,800);const bw=ctx.measureText(brain).width+18;
    ctx.fillStyle=OF_INK;ofRR(ctx,x-bw/2,y-78,bw,15,7);ctx.fill();
    ctx.fillStyle=`rgba(244,63,94,${.55+.45*Math.sin(now/180)})`;ctx.fillRect(x-bw/2+6,y-73,4,4);
    ctx.fillStyle='#fff';ctx.textAlign='left';ctx.fillText(brain,x-bw/2+13,y-70)}
}
/* A character from the server's sheet: stand, blink, one arm up, the other. Whole
   device pixels per sprite pixel, smoothing off — or it is not pixel art. */
/* Which frame of the sheet a person shows, and how far up they bob: stand, blink, type,
   walk, hand up, a hop when tapped. One rule for the flat office and the 3D one. */
function officeFrameOf(p,seated){
  const O=OFFICE,t=O.t,still=O.static,ph=p.phase;
  const walking=p.mode==='walk'&&!still;
  const blink=!still&&((t*.29+ph)%1)<.05;
  const frame=still?0:walking?(Math.floor(t*7)%2?3:2):p.hand?2:(p.busy&&seated)?(Math.floor(t*5+ph)%2?3:2):blink?1:0;
  let bob=walking?Math.floor(t*7)%2:(!still&&Math.sin(t*1.5+ph)>.4?1:0);
  // tapped: a little hop, two quick bounces over half a second
  if(p.hop&&!still){const a=(performance.now()-p.hop)/520;
    if(a<1)bob=Math.round(Math.abs(Math.sin(a*Math.PI*2))*(a<.5?5:2.5));else p.hop=0}
  return {frame,bob};
}
function officeSprite(ctx,p,x,feet,seated){
  const O=OFFICE,img=p.recipe?officeExtraSheet(p):officeSheet(p.sheetKey||p.key);
  const u=Math.max(2,Math.round(OF_K*O.s*O.dpr*(p.lead?1.1:1)));
  const {frame,bob}=officeFrameOf(p,seated);
  const k=O.dpr*O.s, dx=Math.round(x*k)-8*u, dy=Math.round(feet*k)-26*u-bob*u;
  if(!seated){ctx.fillStyle='#00000033';ctx.beginPath();ctx.ellipse(x,feet+1,15,4,0,0,6.283);ctx.fill()}
  if(!img)return;
  ctx.save();ctx.setTransform(1,0,0,1,0,0);ctx.imageSmoothingEnabled=false;
  if(p.twin)officeTwinSprite(ctx,img,frame,dx,dy,u,p,k);
  else ctx.drawImage(img,frame*16,0,16,26,dx,dy,16*u,26*u);
  ctx.restore();
  if(!seated){ofFont(ctx,10,p.recipe?600:800,!!p.recipe);ctx.fillStyle=p.recipe?'#64748b':OF_INK;ctx.textAlign='center';ctx.textBaseline='top';
    ctx.fillText(p.label.length>14?p.label.slice(0,13)+'…':p.label,x,feet+5)}
}
/* The twin's figure: the lead's frame, tinted, with scan lines and a light passing down it.
   Drawn through one small canvas the size of a figure, so the tint touches only the figure.
   On its first appearance it slides out of the lead and fades in, with a few sparks. */
function officeTwinSprite(ctx,img,frame,dx,dy,u,p,k){
  const O=OFFICE,w=16*u,h=26*u,now=performance.now(),b=officeTwinBorn(p),e=1-Math.pow(1-b,3);
  const c=O.twinCv||(O.twinCv=document.createElement('canvas'));
  if(c.width!==w||c.height!==h){c.width=w;c.height=h}
  const g=c.getContext('2d');g.globalCompositeOperation='source-over';g.clearRect(0,0,w,h);g.imageSmoothingEnabled=false;
  // its outline first: the figure's shape filled with the light's colour, drawn a pixel out
  // each way under the figure, so the copy has a bright edge and keeps the lead's own colours
  const o=O.twinEdge||(O.twinEdge=document.createElement('canvas'));
  if(o.width!==w||o.height!==h){o.width=w;o.height=h}
  const q=o.getContext('2d');q.globalCompositeOperation='source-over';q.clearRect(0,0,w,h);q.imageSmoothingEnabled=false;
  q.drawImage(img,frame*16,0,16,26,0,0,w,h);q.globalCompositeOperation='source-in';q.fillStyle='#7dd3fc';q.fillRect(0,0,w,h);
  g.drawImage(img,frame*16,0,16,26,0,0,w,h);
  g.globalCompositeOperation='source-atop';
  g.fillStyle='rgba(125,211,252,.16)';g.fillRect(0,0,w,h);
  if(!O.static){const band=((now/1600)%1)*(h+6*u)-3*u;g.fillStyle='rgba(240,249,255,.55)';g.fillRect(0,band,w,u)}
  const lead=O.people['@agent'],off=lead&&b<1?Math.round((lead.home.x-p.home.x)*k*(1-e)):0;
  ctx.globalAlpha=(.7+.3*e)*(.25+.75*e);
  [[-u,0],[u,0],[0,-u],[0,u]].forEach(([ox,oy])=>ctx.drawImage(o,dx+off+ox,dy+oy));
  ctx.globalAlpha=.92*(.25+.75*e);ctx.drawImage(c,dx+off,dy);ctx.globalAlpha=1;
  if(b<1){const cx=dx+off+w/2,cy=dy+h*.45;ctx.fillStyle='rgba(186,230,253,.9)';
    for(let i=0;i<7;i++){const a=i/7*6.283+now/300,rr=(12+18*b)*u/3;ctx.globalAlpha=1-b;ctx.fillRect(cx+Math.cos(a)*rr-u/2,cy+Math.sin(a)*rr-u/2,u,u)}
    ctx.globalAlpha=1}
}
/* A line of light between the lead's desk and its twin's while the twin works: the hand-over
   and the second opinion are one person thinking twice. Dashes run towards whoever answers. */
function officeTwinLink(ctx){
  const O=OFFICE,lead=O.people['@agent'];if(!lead)return;
  Object.values(O.people).forEach(p=>{
    if(!p.twin||!(p.busy||lead.busy&&p.say))return;
    const a={x:lead.home.x,y:lead.home.y-18},b={x:p.home.x,y:p.home.y-18};
    ctx.save();ctx.lineWidth=3;ctx.strokeStyle='rgba(56,189,248,.85)';ctx.setLineDash([8,7]);
    ctx.lineDashOffset=O.static?0:-(performance.now()/40)%15;
    ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.quadraticCurveTo((a.x+b.x)/2,Math.min(a.y,b.y)-34,b.x,b.y);ctx.stroke();ctx.restore();
  });
}
/* A comic balloon: white, inked, a tail to the speaker's head. Thoughts are clouds. */
function officeBubble(ctx,p,placed){
  const O=OFFICE,s=p.say,now=performance.now(),age=(now-s.at)/s.ms;
  const a=age>.85?Math.max(0,(1-age)/.15):1, h0=officeHead(p);
  ofFont(ctx,11.5,700);
  const maxW=O.L.W<700?150:200, lines=[];let cur='';
  s.text.split(' ').forEach(wd=>{const t=cur?cur+' '+wd:wd;if(ctx.measureText(t).width>maxW&&cur){lines.push(cur);cur=wd}else cur=t});
  if(cur)lines.push(cur);
  if(lines.length>3){lines.length=3;lines[2]=lines[2].replace(/\s*\S*$/,'')+'…'}
  const bw=Math.min(maxW,Math.max(...lines.map(l=>ctx.measureText(l).width)))+20, bh=lines.length*14+12;
  let bx=Math.max(4,Math.min(O.L.W-bw-4,h0.x-bw/2+ (p.key.length%2?14:-14))), by=h0.y-bh-18;
  const hit=q=>placed&&placed.find(o=>bx<o.x+o.w+4&&bx+bw+4>o.x&&by<o.y+o.h+4&&by+bh+4>o.y);
  for(let n=0,o;n<6&&(o=hit());n++){
    // try beside it first (a tail can reach sideways), then above it
    const right=o.x+o.w+6, left=o.x-bw-6;
    if(right+bw<O.L.W-4&&Math.abs(right-h0.x)<bw+60&&!placed.some(z=>z!==o&&right<z.x+z.w&&right+bw>z.x&&by<z.y+z.h&&by+bh>z.y))bx=right;
    else if(left>4&&Math.abs(left+bw-h0.x)<bw+60)bx=left;
    else by=o.y-bh-6;
  }
  if(by<4)by=4;
  if(placed)placed.push({x:bx,y:by,w:bw,h:bh});
  ctx.globalAlpha=a;
  const shout=s.kind==='shout';
  ctx.fillStyle=shout?'#fff7d6':'#ffffff';
  if(s.kind==='think'){
    ofRR(ctx,bx,by,bw,bh,bh/2);ctx.fill();ofInk(ctx,2.2);
    [[0,10,5],[-8,16,3]].forEach(q=>{ctx.beginPath();ctx.arc(h0.x+q[0],by+bh+q[1]-4,q[2],0,6.283);ctx.fillStyle='#fff';ctx.fill();ofInk(ctx,1.8)});
  }else{
    ofRR(ctx,bx,by,bw,bh,10);ctx.fill();
    // the tail: drawn over the outline so the balloon and its tail are one shape
    const tx=Math.max(bx+12,Math.min(bx+bw-12,h0.x));
    ctx.beginPath();ctx.moveTo(tx-7,by+bh-1);ctx.lineTo(h0.x,h0.y-4);ctx.lineTo(tx+7,by+bh-1);ctx.closePath();ctx.fill();
    ofRR(ctx,bx,by,bw,bh,10);ofInk(ctx,shout?3:2.2);
    ctx.beginPath();ctx.moveTo(tx-7,by+bh);ctx.lineTo(h0.x,h0.y-4);ctx.lineTo(tx+7,by+bh);ofInk(ctx,2.2);
    ctx.fillStyle=shout?'#fff7d6':'#ffffff';ctx.fillRect(tx-5.5,by+bh-3,11,3);
  }
  ctx.fillStyle=OF_INK;ctx.textAlign='left';ctx.textBaseline='top';ofFont(ctx,11.5,shout?800:700);
  lines.forEach((l,i)=>ctx.fillText(l,bx+10,by+7+i*14));
  ctx.globalAlpha=1;
}
/* A tool call: a jagged burst with the comic word, and the real tool name under it. */
function officeBurstDraw(ctx,b){
  const now=performance.now(),q=(now-b.at)/1500,p=b.p,h0=officeHead(p);
  const grow=OFFICE.static?1:Math.min(1,q*6), a=q>.7?(1-q)/.3:1, x=h0.x+34, y=h0.y-6-q*16;
  ctx.save();ctx.globalAlpha=Math.max(0,a);ctx.translate(x,y);ctx.rotate(b.rot);ctx.scale(grow,grow);
  ctx.beginPath();for(let i=0;i<18;i++){const r=i%2?15:25,an=i/18*6.283;ctx.lineTo(Math.cos(an)*r*1.5,Math.sin(an)*r)}
  ctx.closePath();ctx.fillStyle='#ffe14d';ctx.fill();ofInk(ctx,2.4);
  ofFont(ctx,12,900,true);ctx.fillStyle='#e11d48';ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(b.word,0,0);
  ctx.restore();
  if(b.word.replace('!','').toLowerCase()!==String(b.tool).replace(/_/g,' ')){
    ctx.globalAlpha=Math.max(0,a);ofFont(ctx,9,700);ctx.fillStyle=OF_INK;ctx.textAlign='center';ctx.fillText(String(b.tool),x,y+30);ctx.globalAlpha=1}
}
function officePopDraw(ctx,b){
  const q=(performance.now()-b.at)/1100,h0=officeHead(b.p),s=OFFICE.static?1:Math.min(1,q*5)*(1+.15*Math.sin(q*12));
  ctx.save();ctx.globalAlpha=q>.75?(1-q)*4:1;ctx.translate(h0.x-26,h0.y-10);ctx.scale(s,s);
  ofFont(ctx,26,900,true);ctx.textAlign='center';ctx.textBaseline='middle';ctx.lineWidth=5;ctx.strokeStyle=OF_INK;
  ctx.strokeText(b.text,0,0);ctx.fillStyle='#ffd23f';ctx.fillText(b.text,0,0);ctx.restore();
}
function officePaperDraw(ctx,pp){
  const q=Math.min(1,(performance.now()-pp.at)/pp.ms),e=1-Math.pow(1-q,2);
  const to=pp.to.key?officeHead(pp.to):pp.to, x=pp.from.x+(to.x-pp.from.x)*e, y=pp.from.y+(to.y-pp.from.y)*e-Math.sin(q*Math.PI)*60;
  ctx.save();ctx.translate(x,y);ctx.rotate(q*6);
  ctx.fillStyle='#ffffff';ctx.fillRect(-9,-12,18,24);ctx.strokeStyle=OF_INK;ctx.lineWidth=2;ctx.strokeRect(-9,-12,18,24);
  ctx.fillStyle='#94a3b8';for(let i=0;i<4;i++)ctx.fillRect(-6,-8+i*5,12-(i%2)*4,1.6);
  ctx.restore();
}
/* ---------------- the pet: decor that is visibly not an agent ---------------- */
function officePetNew(){
  const r=officeRoomOf('lounge')||officeRoomOf('floor')||OFFICE.L.rooms[OFFICE.L.rooms.length-1];
  return {kind:OFFICE.view.office.pet,room:r,x:r.x+r.w*.6,y:r.y+r.h-40,tx:0,ty:0,wait:2,walking:false,dir:1};
}
function officePetStep(dt){
  // it sits still under reduced motion and on a small machine's own screen: fetch never ends,
  // and on a Pi's software-rendered screen it kept the office drawing four times a second
  const p=OFFICE.pet,r=p.room;if(!r||OFFICE.static||officeLight())return;
  if(!OFFICE.L.rooms.includes(r)){OFFICE.pet=officePetNew();return}
  if(officeExtra('sitter'))return officeFetchStep(dt);
  if(p.walking){const dx=p.tx-p.x,dy=p.ty-p.y,l=Math.hypot(dx,dy);
    if(l<2){p.walking=false;p.wait=3+Math.random()*6}else{p.x+=dx/l*40*dt;p.y+=dy/l*40*dt;p.dir=dx<0?-1:1}}
  else if((p.wait-=dt)<=0){p.tx=r.x+30+Math.random()*(r.w-60);p.ty=r.y+OF_WALL+60+Math.random()*(r.h-OF_WALL-80);p.walking=true}
}
function officePetDraw(ctx){
  const p=OFFICE.pet,x=p.x,y=p.y,b=p.walking?Math.abs(Math.sin(OFFICE.t*10))*2:0;
  ctx.save();ctx.translate(x,y-b);ctx.scale(p.dir,1);
  ctx.fillStyle='#00000030';ctx.beginPath();ctx.ellipse(0,b+1,14,3.5,0,0,6.283);ctx.fill();
  if(p.kind==='robot'){ctx.fillStyle='#cbd5e1';ofRR(ctx,-11,-20,22,18,4);ctx.fill();ofInk(ctx,2);ctx.fillStyle='#22d3ee';ctx.fillRect(-6,-15,4,4);ctx.fillRect(3,-15,4,4);
    ctx.beginPath();ctx.moveTo(0,-20);ctx.lineTo(0,-27);ofInk(ctx,2);ctx.fillStyle='#ef4444';ctx.beginPath();ctx.arc(0,-28,2.5,0,6.283);ctx.fill();ctx.restore();return}
  const fur=p.kind==='cat'?'#f59e0b':'#a16207';
  ctx.fillStyle=fur;ctx.beginPath();ctx.ellipse(-2,-8,12,7,0,0,6.283);ctx.fill();ofInk(ctx,2);
  ctx.beginPath();ctx.arc(10,-14,6.5,0,6.283);ctx.fill();ofInk(ctx,2);
  if(p.kind==='cat'){ctx.beginPath();ctx.moveTo(6,-18);ctx.lineTo(7,-24);ctx.lineTo(11,-19);ctx.moveTo(11,-19);ctx.lineTo(14,-23);ctx.lineTo(15,-17);ctx.fill();ofInk(ctx,1.6);
    ctx.beginPath();ctx.moveTo(-13,-9);ctx.quadraticCurveTo(-22,-16,-18,-24);ofInk(ctx,2.4)}
  else{ctx.beginPath();ctx.ellipse(6,-13,2.5,5,.4,0,6.283);ctx.fill();ofInk(ctx,1.6);ctx.beginPath();ctx.moveTo(-13,-10);ctx.lineTo(-19,-15);ofInk(ctx,2.4)}
  ctx.fillStyle=OF_INK;ctx.fillRect(11,-15,1.8,1.8);
  ctx.restore();
}

/* ---------------- the lounge regulars: people who are visibly not agents ----------------
   Asked for as "the lounge needs someone just sitting around, like a security guard or a
   person playing with the dog or cat". They are decor, like the pet, and the rules that
   keep the office honest hold for them too:
   - they are not the crew. Nobody here is in /api/office, a tap on them asks nobody, and
     their tag is grey and italic under their feet, never a nameplate on a desk.
   - they do not wander. The guard sits in the armchair with the paper; the pet sitter
     stands in one spot. Only the pet runs, fetching what it is thrown.
   - one painter. Their look is a fixed recipe drawn by the server's painter through
     avatarRecipeSrc, the same door a linked team's face uses. The guard's cap and badge
     are props drawn over the sprite, like a desk's mug.
   They come with the lounge: switch the lounge off and they go. The sitter needs a pet. */
var OF_EXTRAS={
  guard:{label:'security',recipe:{skin:3,hair:0,style:'short',pants:3,glasses:false,blush:false,hue:202,outfit:'shirt'}},
  sitter:{label:'pet sitter',recipe:{skin:1,hair:4,style:'bun',pants:0,glasses:true,blush:true,hue:96,outfit:'hoodie'}}};
function officeExtra(role){return OFFICE.extras.find(e=>e.role===role)}
function officeExtraSheet(p){
  const k='x:'+p.role;let e=OFFICE.sheets[k];
  if(!e){const img=new Image();img.decoding='async';img.onload=officeKick;
    img.src=avatarRecipeSrc(p.recipe,{sheet:1});e=OFFICE.sheets[k]={img,v:0}}
  return e.img.complete&&e.img.naturalWidth?e.img:null;
}
function officeExtrasPlace(){
  const O=OFFICE,r=officeRoomOf('lounge');
  if(!r){O.extras=[];O.ball=null;return}
  const floor=r.y+r.h-46, mk=(role,x,y)=>{const was=officeExtra(role);
    return {...OF_EXTRAS[role],role,key:'extra:'+role,room:r,x,y,home:{x,y},mode:role==='guard'?'seat':'stand',path:[],phase:was?was.phase:Math.random()*6.28,
      wait:was?was.wait:3+Math.random()*4,page:was?was.page:0}};
  O.extras=[mk('guard',r.x+r.w-96,floor-4)];
  if(O.pet)O.extras.push(mk('sitter',r.x+96,floor));
  else O.ball=null;
}
function officeExtrasStep(dt){
  const g=officeExtra('guard');
  // the guard turns a page now and then, and looks up over the paper
  if(g&&!OFFICE.static&&(g.wait-=dt)<=0){g.page=(g.page+1)%4;g.wait=6+Math.random()*9}
}
/* Fetch: the sitter throws, the pet runs to it and brings it back (a cat bats it back
   instead, and the ball rolls home on its own). */
function officeFetchStep(dt){
  const O=OFFICE,p=O.pet,s=officeExtra('sitter'),r=p.room,now=performance.now();if(!s)return;
  const b=O.ball;
  if(!b){
    if(s.hand&&now-s.hand>380)s.hand=0;
    if(!p.walking&&(p.wait-=dt)<=0){
      const tx=r.x+r.w*(.45+Math.random()*.35), ty=r.y+OF_WALL+70+Math.random()*(r.h-OF_WALL-100);
      O.ball={x0:s.x+14,y0:s.y-30,x:s.x+14,y:s.y-30,tx,ty,at:now,ms:850,state:'fly'};s.hand=now;
    }else if(!p.walking&&Math.hypot(p.x-(s.x+26),p.y-s.y)>6){p.tx=s.x+26;p.ty=s.y;p.walking=true}
  }else if(b.state==='fly'){
    const a=Math.min(1,(now-b.at)/b.ms);
    b.x=b.x0+(b.tx-b.x0)*a;b.y=b.y0+(b.ty-b.y0)*a-Math.sin(a*Math.PI)*60;
    if(a>=1)b.state='wait';
    if(!p.walking){p.tx=b.tx;p.ty=b.ty;p.walking=true}
  }else if(b.state==='roll'){
    const dx=s.x+10-b.x,dy=s.y-b.y,l=Math.hypot(dx,dy);
    if(l<4){O.ball=null;p.wait=4+Math.random()*6}else{b.x+=dx/l*90*dt;b.y+=dy/l*90*dt}
  }
  if(p.walking){
    const dx=p.tx-p.x,dy=p.ty-p.y,l=Math.hypot(dx,dy),sp=b&&b.state!=='carry'?95:70;
    if(l<3){p.walking=false;
      if(b&&b.state==='wait'){
        if(p.kind==='cat'){b.state='roll';p.wait=2}
        else{b.state='carry';p.tx=s.x+26;p.ty=s.y;p.walking=true}
      }else if(b&&b.state==='carry'){O.ball=null;p.wait=4+Math.random()*6;officePop(s,'good!')}
    }else{p.x+=dx/l*sp*dt;p.y+=dy/l*sp*dt;p.dir=dx<0?-1:1}
  }
  if(O.ball&&O.ball.state==='carry'){O.ball.x=p.x+12*p.dir;O.ball.y=p.y-12}
}
function officeBallDraw(ctx){
  const b=OFFICE.ball,cat=OFFICE.pet&&OFFICE.pet.kind==='cat';
  if(b.state==='fly'){ctx.fillStyle='#00000026';ctx.beginPath();ctx.ellipse(b.x0+(b.tx-b.x0)*Math.min(1,(performance.now()-b.at)/b.ms),
    b.y0+(b.ty-b.y0)*Math.min(1,(performance.now()-b.at)/b.ms)+4,5,1.6,0,0,6.283);ctx.fill()}
  ctx.fillStyle=cat?'#f472b6':'#facc15';ctx.beginPath();ctx.arc(b.x,b.y,4.5,0,6.283);ctx.fill();ofInk(ctx,1.6);
  if(cat){ctx.beginPath();ctx.moveTo(b.x-3,b.y-1);ctx.quadraticCurveTo(b.x,b.y+2,b.x+3,b.y-1);ofInk(ctx,1)}
}
function officeExtrasDraw(ctx){
  const O=OFFICE;
  O.extras.forEach(e=>{
    if(e.role==='guard'){
      const x=e.x,y=e.y;
      // the armchair back, the guard, then the arms and seat in front of the legs
      ctx.fillStyle='#475569';ofRR(ctx,x-26,y-58,52,46,12);ctx.fill();ofInk(ctx,2.2);
      officeSprite(ctx,e,x,y,true);
      const top=y-78;
      ctx.fillStyle='#1e3a8a';ofRR(ctx,x-19,top+4,38,11,5);ctx.fill();ofInk(ctx,1.8);          // the cap
      ctx.fillStyle='#172554';ofRR(ctx,x-4,top+13,26,4,2);ctx.fill();ofInk(ctx,1.4);            // its brim
      ctx.fillStyle='#fbbf24';ctx.beginPath();ctx.arc(x-9,y-40,3,0,6.283);ctx.fill();ofInk(ctx,1.2); // the badge
      ctx.fillStyle='#64748b';ofRR(ctx,x-30,y-26,60,18,6);ctx.fill();ofInk(ctx,2.2);
      ofRR(ctx,x-32,y-40,10,32,5);ctx.fill();ofInk(ctx,2);ofRR(ctx,x+22,y-40,10,32,5);ctx.fill();ofInk(ctx,2);
      // the paper, lowered for a moment on every other page to look over it
      if(e.page%2===0){ctx.fillStyle='#f8fafc';ofRR(ctx,x-20,y-44,40,22,2);ctx.fill();ofInk(ctx,1.6);
        ctx.fillStyle='#94a3b8';for(let i=0;i<3;i++)ctx.fillRect(x-16,y-39+i*5,i===0?32:22,2)}
      else{ctx.fillStyle='#f8fafc';ofRR(ctx,x-18,y-30,36,8,2);ctx.fill();ofInk(ctx,1.6)}
      ofFont(ctx,10,600,true);ctx.fillStyle='#64748b';ctx.textAlign='center';ctx.textBaseline='top';ctx.fillText(e.label,x,y-4);
    }else officeSprite(ctx,e,e.x,e.y,false);
  });
}

/* ---------------- a tap: who is this, and ask them ---------------- */
function officeTap(e){
  const O=OFFICE;if(!O.L)return;
  const r=O.cv.getBoundingClientRect(),x=(e.clientX-r.left)/O.s,y=(e.clientY-r.top)/O.s;
  const c=officeCabinetAt();
  if(c&&x>=c.x-6&&x<=c.x+c.w+6&&y>=c.y-6&&y<=c.y+c.h+14)return officeFiles(true);
  const hit=Object.values(O.people).find(p=>{const h=officeHead(p);return Math.abs(x-h.x)<34&&y>h.y-34&&y<h.y+60});
  officeTapPerson(hit);
}
/* Somebody was tapped: they hop, answer in their own words, and the chat is ready to
   ask them (the flat office and the 3D one both end here). */
function officeTapPerson(hit){
  const O=OFFICE;if(!hit||!O.w)return;
  const i=O.w.el.querySelector('.of-chat .cp-in');
  if(hit.key!=='@agent'&&i){i.value='@'+hit.key+' ';i.focus();
    O.w.el.querySelector('.of-wrap').classList.add('chat-open')}
  hit.hop=performance.now();officePop(hit,hit.busy?'…':'!');
  officeSay(hit,officeGreet(hit),'say',2600);
}
/* What an agent says when it is tapped. Its own voice: the opener is picked from its
   name (so two agents never answer alike), the rest from what it is FOR, read off its
   description. A second tap gets the next line rather than the same one again. */
var OF_OPENERS=['Yes?','Hm?','You rang?','Yep!','Hey!','Mm-hm?','Oh, hi!','Right here.'];
var OF_ROLES=[
  [/research|find|search|dig|source/,['Point me at a question and I\'ll dig.','Want me to look something up?','I\'ve got a hunch about that one.']],
  [/writ|draft|copy|blog|email|edit/,['Need words for something?','I can draft that in a minute.','Tell me the tone and I\'ll write it.']],
  [/valid|review|check|test|qa|audit|verif/,['Show me what needs checking.','I\'ll find the hole in it.','Anything I should double-check?']],
  [/deck|slide|present|pitch/,['Got something that needs slides?','I\'ll make it look sharp.','Ten slides or three?']],
  [/tool|smith|build|code|engineer|develop|script|app/,['What should I build?','I\'ve got my tools out.','Give me a spec and I\'ll make it.']],
  [/analy|number|data|metric|report|financ/,['Got numbers for me?','Let\'s see what the data says.','I love a good spreadsheet.']],
  [/watch|monitor|alert|track|keep an eye/,['What should I keep an eye on?','Nothing slips past me.','I\'m watching.']],
  [/mail|inbox|calendar|meeting|assist|schedul/,['Want me to sort your inbox?','Shall I check your day?','What can I take off your plate?']],
  [/design|look|brand|ui|image/,['Want something to look better?','I have opinions about colours.','Show me the sketch.']],
];
function officeGreet(p){
  if(p.busy)return ['Busy, but ask away.','Mid-task. What is it?','One sec, nearly there.'][(p.taps=(p.taps||0)+1)%3];
  const n=(p.taps=(p.taps||0)+1)-1, h=Math.floor(ofHash(p.key)*1e6);
  const open=OF_OPENERS[(h+n)%OF_OPENERS.length];
  if(p.key==='@agent')return [open+' What shall we do?',open+' I\'ll get the team on it.',open+' Say the word.'][(h+n)%3];
  const text=(p.label+' '+((OFFICE.about||{})[p.key]||'')).toLowerCase();
  const role=OF_ROLES.find(r=>r[0].test(text));
  if(role)return open+' '+role[1][(h+n)%role[1].length];
  const what=String((OFFICE.about||{})[p.key]||'').split(/[.;\n]/)[0].trim().replace(/^(i am|i'm|an?|the)\s+/i,'');
  return open+(what?' '+what.charAt(0).toUpperCase()+what.slice(1,70)+'. That\'s me.':' What do you need?');
}
function officeEmpty(){
  const el=OFFICE.w&&OFFICE.w.el.querySelector('.of-empty');if(!el)return;
  const none=!OFFICE.view.agents.length;
  el.hidden=!none||faceBuddy();     // one agent on screen is a choice, not an empty office
  if(none)el.innerHTML=`<b>Your office has one person in it: ${esc(officeName('@agent'))}.</b>
    <span>Specialists take a desk here as soon as they exist. Set up a whole company with ▦ Company, or ask for one person in the chat.</span>`;
}

/* ---------------- Design: how the office looks, and who sits where ---------------- */
function officeDesign(open){
  const O=OFFICE,el=O.w&&O.w.el.querySelector('.of-design');if(!el)return;
  if(open&&O.visiting!==undefined)officeVisit(null);   // one panel over the office at a time
  if(open&&COMPANY.open)officeCompany(false);
  O.design=open;el.hidden=!open;
  O.w.el.querySelector('.of-dz').classList.toggle('on',open);
  if(open)officeDesignPaint();
}
function officeDesignPaint(){
  const O=OFFICE,el=O.w&&O.w.el.querySelector('.of-design'),v=O.view;if(!el||!v)return;
  const of=v.office,depts=of.departments;
  const where={};depts.forEach(d=>d.members.forEach(m=>where[m]=d.name));
  const opt=(val,label,sel)=>`<option value="${esc(val)}"${sel?' selected':''}>${esc(label)}</option>`;
  el.innerHTML=`<div class="of-dh"><b>Design your office</b><button class="of-x" aria-label="Close">✕</button></div>
    <div class="of-sec">Describe it</div>
    <div class="of-row"><input class="of-ask" placeholder="a cosy space station with a research wing"><button class="endbtn primary of-askb">Design it</button></div>
    <div class="of-said mut" aria-live="polite"></div>
    <div class="of-sec">Style</div>
    <div class="of-styles">${Object.entries(v.styles).map(([k,s])=>`<button class="of-style${k===of.style?' on':''}" data-st="${k}" title="${esc(s.blurb)}">
      <i style="background:linear-gradient(135deg,${s.wall} 0 38%,${s.floor[0]} 38% 72%,${s.accent} 72%)"></i><span>${esc(s.label)}</span></button>`).join('')}</div>
    <div class="of-sec">Look</div>
    <div class="of-chips">${Object.entries(v.looks||{'3d':'3D','flat':'Flat'}).map(([k,l])=>`<button class="of-chip${(of.look||'3d')===k?' on':''}" data-look="${k}" aria-pressed="${(of.look||'3d')===k}">${esc(l)}</button>`).join('')}</div>
    ${OF3.why&&['3d','island'].includes(of.look||'3d')?`<div class="mut of-row">${esc(OF3.why)}</div>`:''}
    ${of.look==='island'&&typeof islDesignHTML==='function'?islDesignHTML(v):''}
    <div class="of-sec">Name on the door</div>
    <div class="of-row"><input class="of-name" maxlength="24" value="${esc(of.name)}"></div>
    <div class="of-sec">Departments <span class="mut">${depts.length} of ${v.max_departments}</span></div>
    ${depts.map((d,i)=>`<div class="of-row of-dept" data-i="${i}"><i class="of-sw" style="background:${v.colors[d.color]}"></i>
      <input class="of-dn" maxlength="24" value="${esc(d.name)}" aria-label="Department name">
      <select class="of-dc" aria-label="Colour">${Object.keys(v.colors).map(c=>opt(c,c,c===d.color)).join('')}</select>
      <button class="endbtn of-drm" aria-label="Remove ${esc(d.name)}">✕</button></div>`).join('')}
    ${depts.length<v.max_departments?`<div class="of-row"><input class="of-newd" maxlength="24" placeholder="New department, e.g. Research"><button class="endbtn of-addd">Add</button></div>`:''}
    <div class="of-sec">Who sits where</div>
    ${v.agents.length?v.agents.map(a=>`<div class="of-row of-who">${typeof avatarImg==='function'?avatarImg(a,'av-who'):''}<span class="of-an">${esc(a)}</span>
      <select class="of-mv" data-a="${esc(a)}" aria-label="Department for ${esc(a)}">${opt('','Open floor',!where[a])}${depts.map(d=>opt(d.name,d.name,where[a]===d.name)).join('')}</select></div>`).join('')
      :'<div class="mut of-row">No specialists yet — ask for one in the chat and they take a desk.</div>'}
    <div class="of-sec">Shared rooms</div>
    <div class="of-chips">${[['meeting','Meeting room — huddles gather here'],['lounge','Lounge']].map(([k,l])=>`<button class="of-chip${of[k]?' on':''}" data-flag="${k}" aria-pressed="${!!of[k]}">${esc(l)}</button>`).join('')}</div>
    <div class="of-sec">Decor</div>
    <div class="of-chips">${v.decor.map(d=>`<button class="of-chip${of.decor.includes(d)?' on':''}" data-dec="${d}" aria-pressed="${of.decor.includes(d)}">${esc(d)}${d==='whiteboard'?' (mission board)':''}</button>`).join('')}</div>
    <div class="of-sec">Office pet</div>
    <div class="of-chips">${v.pets.map(p=>`<button class="of-chip${of.pet===p?' on':''}" data-pet="${p}">${esc(p)}</button>`).join('')}</div>`;
  const q=s=>el.querySelector(s),qa=s=>el.querySelectorAll(s);
  q('.of-x').onclick=()=>officeDesign(false);
  // the server designs it (not the chat): a turn forwarded to an executor has no set_office
  const ask=()=>officeDescribe(q('.of-ask'),q('.of-said'),q('.of-askb'));
  q('.of-askb').onclick=ask;q('.of-ask').onkeydown=e=>{if(e.key==='Enter')ask()};
  qa('.of-style').forEach(b=>b.onclick=()=>officeSave({style:b.dataset.st}));
  q('.of-name').onchange=e=>officeSave({name:e.target.value});
  // ...d first: a department's head, mandate, desk and titles (company.py) ride along,
  // or renaming a room would quietly take its head away
  const deptsNow=()=>[...qa('.of-dept')].map(r=>{const d=depts[+r.dataset.i];
    return {...d,name:r.querySelector('.of-dn').value,color:r.querySelector('.of-dc').value,members:d.members}});
  qa('.of-dn,.of-dc').forEach(x=>x.onchange=()=>officeSave({departments:deptsNow()}));
  qa('.of-drm').forEach(b=>b.onclick=()=>{const i=+b.closest('.of-dept').dataset.i;
    officeSave({departments:deptsNow().filter((_,j)=>j!==i)})});
  const add=()=>{const n=q('.of-newd').value.trim();if(n)officeSave({departments:[...deptsNow(),{name:n,members:[]}]})};
  if(q('.of-addd')){q('.of-addd').onclick=add;q('.of-newd').onkeydown=e=>{if(e.key==='Enter')add()}}
  qa('.of-mv').forEach(s=>s.onchange=async()=>{
    const r=await fetch('/api/office/place',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({agent:s.dataset.a,department:s.value})});
    const d=await r.json();if(!r.ok)return toast(d.error||'could not move them');
    officeLog(`${s.dataset.a} moved to ${s.value||'the open floor'}`);OFFICE.view=d;officeLayout();officeDesignPaint()});
  qa('[data-flag]').forEach(b=>b.onclick=()=>officeSave({[b.dataset.flag]:!of[b.dataset.flag]}));
  qa('[data-dec]').forEach(b=>b.onclick=()=>{const d=b.dataset.dec;
    officeSave({decor:of.decor.includes(d)?of.decor.filter(x=>x!==d):[...of.decor,d]})});
  qa('[data-pet]').forEach(b=>b.onclick=()=>officeSave({pet:b.dataset.pet}));
  qa('[data-look]').forEach(b=>b.onclick=()=>officeSave({look:b.dataset.look}));
  if(of.look==='island'&&typeof islDesignWire==='function')islDesignWire(el,v);
}
/* "Describe it", in the Office, Settings → Appearance and the setup step: one call to
   /api/office/design, which asks the machine's brain to choose from the closed set and
   says when it matched the words instead. Applied at once, so the answer is an Undo. */
async function officeDescribe(input,said,btn){
  const t=(input&&input.value||'').trim();if(!t){toast('describe it first — a few words is enough');return null}
  if(btn)btn.disabled=true;if(said)said.textContent='designing…';
  let d;
  try{d=await apiJSON('/api/office/design',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({description:t})})}
  catch(e){if(said)said.textContent=e.message;if(btn)btn.disabled=false;return null}
  if(btn)btn.disabled=false;input.value='';
  const how=d.how==='brain'?`designed by ${d.who||'your agent'}`:d.said;
  const drop=(d.dropped||[]).length?` · not used: ${d.dropped.join(', ')}`:'';
  if(OFFICE.w){OFFICE.view=d;officeLayout();if(OFFICE.design)officeDesignPaint()}
  // the design panel repaints itself above, so the line may be a fresh element now
  if(said&&!said.isConnected&&OFFICE.w)said=OFFICE.w.el.querySelector('.of-said');
  if(said){said.innerHTML=`${esc(how)} — ${esc(d.office.name)}, ${esc((d.styles[d.office.style]||{}).label||d.office.style)}${esc(drop)} <button class="endbtn of-undo">Undo</button>`;
    said.querySelector('.of-undo').onclick=async()=>{await officeSave(d.previous);
      const s2=said.isConnected?said:OFFICE.w&&OFFICE.w.el.querySelector('.of-said');if(s2)s2.textContent='put back as it was'}}
  officeLog('office redesigned: '+t);
  return d;
}
/* Visit a linked team's office. Their answer is the look, their lead and ONLY the
   agents this link may ask (fabric.office_for_link on their side, cleaned by
   teamlink.clean_office on ours) and the picture is drawn HERE by our painter, so
   nothing they send reaches this page as anything but a value. A person in it is a
   door to a chat: one of YOUR agents carries the question (linkedAsk), because that
   is the path the matrix and their gate already govern.
   `label`: '' opens the list, a label visits it, null closes the panel. */
async function officeVisit(label){
  const O=OFFICE,el=O.w&&O.w.el.querySelector('.of-visit');if(!el)return;
  if(label===null){el.hidden=true;O.visiting=undefined;O.w.el.querySelector('.of-vz').classList.remove('on');return}
  if(O.design)officeDesign(false);
  if(COMPANY.open)officeCompany(false);
  el.hidden=false;O.visiting=label;O.w.el.querySelector('.of-vz').classList.add('on');
  el.innerHTML=`<div class="of-dh"><b>Visit a linked team</b><button class="of-x" aria-label="Close">✕</button></div><div class="of-vbody mut">…</div>`;
  el.querySelector('.of-x').onclick=()=>officeVisit(null);
  const body=el.querySelector('.of-vbody');
  let links;try{links=(await apiJSON('/api/team/links')).links||[]}catch(e){body.textContent=e.message;return}
  if(!links.length){body.innerHTML=`No linked teams yet. A link connects your team with another Bento, or another account here —
      <button class="endbtn" onclick="openLinkedTeams()">Link a team</button>`;return}
  const face=l=>{const id=l.peer_identity||{};return id.agent?avatarRecipeImg(id.agent,'',(id.agent_name||l.label)):''};
  const list=links.map(l=>`<button class="of-vteam${l.label===label?' on':''}" data-l="${esc(l.label)}">${face(l)}
      <span class="grow"><b>${esc(l.label)}</b> <span class="mut">${l.kind==='account'?'an account here':'another machine'}</span></span></button>`).join('');
  if(!label){body.classList.remove('mut');body.innerHTML=list;
    body.querySelectorAll('.of-vteam').forEach(b=>b.onclick=()=>officeVisit(b.dataset.l));return}
  body.innerHTML=list+'<div class="of-vat mut">knocking…</div>';
  body.querySelectorAll('.of-vteam').forEach(b=>b.onclick=()=>officeVisit(b.dataset.l));
  const at=body.querySelector('.of-vat');
  let v;try{v=await apiJSON('/api/team/links/'+encodeURIComponent(label)+'/office')}catch(e){at.textContent=e.message;return}
  if(O.visiting!==label)return;
  at.classList.remove('mut');
  const people=v.rows.filter(r=>r.key!=='@agent');
  const lead=v.rows.find(r=>r.key==='@agent');
  at.innerHTML=`<img class="of-vpic" alt="${esc(v.office.name)}, ${esc(label)}'s office, with the people you may ask" src="/api/team/links/${encodeURIComponent(label)}/office.png?t=${Date.now()}">
    ${lead?`<div class="of-vwho">${avatarRecipeImg(lead.recipe,'',lead.label)}<span class="grow"><b>${esc(lead.label)}</b> <span class="mut">their lead</span></span></div>`:''}
    ${people.map(r=>`<div class="of-vwho">${avatarRecipeImg(r.recipe,'',r.label)}<span class="grow"><b>${esc(r.label)}</b>
        <span class="mut">${r.working?'busy':'free'}</span></span><button class="endbtn" data-ask="${esc(r.key)}">Ask ${esc(r.label)}</button></div>`).join('')
      ||`<p class="mut">None of their agents may be asked over this link yet — that is their cell to tick, on their side.</p>`}
    <p class="mut">What you see is what this link lets you ask, nothing more. A question goes through one of your agents, under your matrix, and is answered under theirs.</p>`;
  at.querySelectorAll('[data-ask]').forEach(b=>b.onclick=()=>linkedAsk(b.dataset.ask,label));
}
/* Start a chat with somebody on a linked team: Chat opens with the question addressed
   to one of YOUR specialists, who asks them (ask_agent → the matrix → their gate).
   Prefilled, never sent — the person finishes the sentence. With no specialist here
   there is nobody to carry it, and the toast says so with the door to make one. */
async function linkedAsk(who,label){
  let mine=[];
  try{mine=((await apiJSON('/api/subagents')).subagents||[]).filter(s=>s.enabled!==false).map(s=>s.name)}catch(e){}
  if(!mine.length)return toast('agents on another team are reached through one of yours — make a specialist first',
    {label:'New agent',go:()=>{openApp('settings');setTimeout(()=>typeof agentEdit==='function'&&agentEdit(''),400)}});
  const carrier=mine.includes('researcher')?'researcher':mine[0];
  openApp('chat');
  setTimeout(()=>{const i=$('#input');if(i){i.value=`@${carrier} ask ${who}@${label}: `;i.focus();i.dispatchEvent(new Event('input'))}},250);
  toast(`finish the question — @${carrier} carries it to ${who} on ${label}`);
}
/* Snap: the roll-call picture (who is at work, as /office draws it) to Telegram and
   WhatsApp, whichever are set up. With neither, the refusal says which to set up and
   the picture is still one tap away — never a button that does nothing. */
async function officeSnap(){
  const b=OFFICE.w&&OFFICE.w.el.querySelector('.of-snap');if(b)b.disabled=true;
  try{
    const r=await fetch('/api/office/snap',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});
    const d=await r.json().catch(()=>({}));
    if(r.status===404)return toast('this Bento server is running older code than this page — restart it to snap',{kind:'err'});
    if(!r.ok)return toast('could not send it — '+(d.error||'HTTP '+r.status),
      {kind:'warn',label:'Open the picture',go:()=>window.open('/api/office/rollcall.png?t='+Date.now(),'_blank')});
    toast('✓ the office, sent to '+d.sent.join(' and ')+((d.notes||[]).length?' · '+d.notes.join(' · '):''));
    officeLog('snapped to '+d.sent.join(' and '));
  }finally{if(b)b.disabled=false}
}
/* Settings → Appearance → Office. The Office window's own Design panel is the full
   editor; this is the part that belongs with the look. */
async function officeSettingsPaint(){
  const box=document.getElementById('s-office');if(!box)return;
  let v;try{v=await apiJSON('/api/office')}catch(e){box.innerHTML='<div class="ghint mut">Could not load the office. '+esc(e.message)+'</div>';return}
  OFFICE.view=OFFICE.view||v;
  const of=v.office,opt=(val,label,sel)=>`<option value="${esc(val)}"${sel?' selected':''}>${esc(label)}</option>`;
  // the same rows as the rest of Settings (pRow): the labels were plain text beside
  // every other bold one, and the describe line ran to two lines with a semicolon
  const cap=t=>{t=String(t||'');return t.charAt(0).toUpperCase()+t.slice(1)};
  box.innerHTML=[
    pRow('Style',`<select id="s-of-style" aria-label="Office style">${Object.entries(v.styles).map(([k,st])=>opt(k,st.label,k===of.style)).join('')}</select>`,
      {desc:`<span id="s-of-blurb">${esc(cap((v.styles[of.style]||{}).blurb))}</span>`,f:'office style'}),
    pRow('Name on the door',`<input id="s-of-name" maxlength="24" value="${esc(of.name)}">`,{f:'office name door'}),
    pRow('Office pet',`<select id="s-of-pet" aria-label="Office pet">${v.pets.map(p=>opt(p,p,p===of.pet)).join('')}</select>`,{f:'office pet'}),
    pRow('Describe it',`<input id="s-of-ask" maxlength="300" placeholder="a cosy space station"><button class="endbtn" id="s-of-askb">Design it</button>`,
      {desc:'Your agent picks a style, name, rooms and pet from your words.',more:'With no brain set up, the words are matched to the choices instead, and it says so.',f:'office describe design'}),
    `<div class="prow"><div class="pl"><small class="mut" id="s-of-said" aria-live="polite"></small></div>
      <div class="pc"><button class="endbtn" onclick="openApp('office')">Open the Office</button></div></div>`].join('');
  const put=async patch=>{await officeSave(patch);officeSettingsPaint()};
  box.querySelector('#s-of-style').onchange=e=>put({style:e.target.value});
  box.querySelector('#s-of-name').onchange=e=>put({name:e.target.value});
  box.querySelector('#s-of-pet').onchange=e=>put({pet:e.target.value});
  const ask=async()=>{const d=await officeDescribe(box.querySelector('#s-of-ask'),box.querySelector('#s-of-said'),box.querySelector('#s-of-askb'));
    if(!d)return;box.querySelector('#s-of-style').value=d.office.style;
    box.querySelector('#s-of-blurb').textContent=cap((d.styles[d.office.style]||{}).blurb);box.querySelector('#s-of-name').value=d.office.name;
    box.querySelector('#s-of-pet').value=d.office.pet};
  box.querySelector('#s-of-askb').onclick=ask;box.querySelector('#s-of-ask').onkeydown=e=>{if(e.key==='Enter')ask()};
}
async function officeSave(patch){
  try{
    const r=await fetch('/api/office',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)});
    const d=await r.json();
    if(!r.ok)return toast(d.error||'could not change the office');
    if(d.dropped&&d.dropped.length)toast('not placed — nobody here is called '+d.dropped.join(', '));
    OFFICE.view=d;officeLayout();officeDesignPaint();
  }catch(e){toast('could not change the office')}
}
// first paint: 01b ran before this file existed, so the scene starts itself
if(typeof IMMERSIVE!=='undefined'&&IMMERSIVE.on&&['office','hq','island'].includes(immersiveSceneNow())){const sc=immersiveSceneNow();OFFICE_SCENE.island=sc==='island';OFFICE_SCENE.hq=sc==='hq'||OFFICE_SCENE.island;officeSceneStart()}
