/* ================= immersive experience (the default look) =================
   (Numbered 01b: it has to have put `immersive` on <body> before 02-themes
   applies a theme, or the first paint is the standard look and then jumps.)

   One switch, in Settings → Appearance, kept per browser like the theme —
   `localStorage.immersive` — because it is a choice about the screen in front
   of you, not about the machine: a phone looking at this desktop over the LAN
   may want the plain one. The look itself is entirely 20-immersive.css; this
   file owns the state, the one piece of motion CSS cannot do (a wallpaper that
   follows the pointer), and the things that must be re-done when the material
   changes (re-measure glass, re-send the chrome bands to a session host).

   Faces — GUI: this. SUI: identical, plus suiSyncStruts() because the dock
   grows by 2px. TUI: not applicable — a terminal has no wallpaper or glass; the
   switch's own text says so. */
/* Monday first, as the server counts them (flows.WEEKDAYS). Shared by the flow
   editor, the scheduler and the Missions catalogue. */
var WEEKDAY_NAMES=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
/* ON by default (2026-09): the immersive look is the desktop now, and the standard
   one is what somebody switches to. Only an explicit '0' — this browser switched it
   off — keeps it off; everything it restyles is still scoped to body.immersive, so
   off stays byte-for-byte the standard desktop. A storage that throws (a private
   window) gets the default. */
function immersiveStored(){try{return localStorage.getItem('immersive')}catch(e){return null}}
// a Studio build running for this person; set by buildPulse and state_sync (09-websocket)
var BUILD_LIVE=false;
/* The scene this browser chose, or null. A browser that never chose gets the Town, except
   on a Zero: its office is one person drawn flat, so it gets the sky (immersiveSceneNow). */
function sceneStored(){try{return localStorage.getItem('immersive.scene')}catch(e){return null}}
var IMMERSIVE={on:immersiveStored()!=='0',scene:sceneStored()||'island',chosen:!!sceneStored(),raf:0,tx:0,ty:0,bound:false,mo:null,homeT:0};
function immersiveOn(){return IMMERSIVE.on}
/* A small machine's own screen (a Pi) draws only the light scenes. Measured with software
   rendering, as a Pi without GPU drawing has it: the Town, the World and the Mind took every
   core, Movement and Crew 2.6 cores, Office HQ 1.3, the comic Office 1 and a still Aurora 0.3.
   A phone or laptop looking at the Pi draws for itself and keeps every scene. The choice
   stays the person's (IMMERSIVE.scene); only what this screen draws changes, and
   `bento profile full` lifts it. PLATFORM is a `let` in a later file and arrives later
   still, so until it does the last answer this browser heard is used (screen.lite). */
var LITE_SCENES={aurora:1,office:1,devices:1,plain:1,goals:1};
function liteScreen(){
  let p=null;try{p=PLATFORM}catch(e){}
  if(p&&typeof p.small==='boolean')return p.small&&!p.remote_client;
  try{return localStorage.getItem('screen.lite')==='1'}catch(e){return false}
}
/* Is this machine a Zero? PLATFORM arrives late, so the last answer heard is kept too. */
function zeroScreen(){
  let p=null;try{p=PLATFORM}catch(e){}
  if(p&&p.zero&&typeof p.zero==='object')return !!(p.zero.hub||p.zero.on_hub);
  try{return localStorage.getItem('screen.zero')==='1'}catch(e){return false}
}
/* Each desktop shows a scene of its own (asked for as "an easier way of switching between the
   device scene and the town scene, so the desktops could be used for that"). A desktop that was
   never given one shows the browser's scene, except on a hub with devices: there desktop 2 shows
   the Devices scene (01h-devscene.js), and on a browser that never chose, desktop 1 does and
   desktop 2 is the Town. Desktop 1's choice is still `immersive.scene`, as before desktops had
   scenes; the others are `immersive.scene.d<n>`. curDesk and DESKS are `let`s in a later file. */
var IMMERSIVE_NAMES={aurora:'Aurora',movement:'Movement',crew:'Crew',office:'Office',hq:'Office HQ',world:'World',mind:'Mind',island:'Town',devices:'Devices',apps:'App Hub',goals:'Goals',plain:'Plain'};
function deskNow(){try{return curDesk}catch(e){try{return +localStorage.getItem('curDesk')||1}catch(e2){return 1}}}
function deskCount(){try{return DESKS}catch(e){try{return +localStorage.getItem('desks')||2}catch(e2){return 2}}}
function deviceHub(){
  let p=null;try{p=PLATFORM}catch(e){}
  if(p&&typeof p.device_hub==='boolean')return p.device_hub;
  try{return localStorage.getItem('screen.devhub')==='1'}catch(e){return false}
}
/* The open company's own desktop (company.set_desktop): a scene and a theme it carries, or
   '' for either, which means this desktop's own. Asked for as "when I change the company in
   gui or sui the looks should change … a company with the scene of the mind but another one
   with the scene of Office". The server's answer arrives after the first paint, so the last
   one heard is kept (the liteScreen trick): a reload opens on the company's scene with no
   flash of the browser's. A company that never chose changes nothing here.
   `var`, and read in a try where a later file's `let` is involved: the bundle-order trap. */
var COLOOK=(()=>{try{const v=JSON.parse(localStorage.getItem('company.look')||'null');return v&&typeof v==='object'?v:{}}catch(e){return {}}})();
function companyScene(){const s=COLOOK&&(COLOOK.scene||(COLOOK.scenes||{})[deskNow()]);return s&&IMMERSIVE_SCENES.indexOf(s)>=0?s:''}
/* With two or more companies, what is picked while one is open is that company's, so coming back to it brings
   it back. With one, a pick is the desktop's and the account's, as it always was. */
function companyKeeps(){return !!(COLOOK&&COLOOK.id&&COLOOK.many)}
/* Which World the open company opens, when its scene is the World and it named one (a world
   the person built, or a scene from the registry). '' means this browser's own choice. */
function companyWorld(){return companyScene()==='world'&&COLOOK&&COLOOK.world?String(COLOOK.world):''}
function companyOwns(what){return what==='scene'?!!companyScene():!!(COLOOK&&COLOOK[what])}
/* Show the theme this desktop should be in: the open company's when it has one and this
   browser knows it, else the browser's own. Never written down as the person's choice. */
function companyThemeApply(){
  let all={},cur='',own='';
  try{all=allThemes();cur=CURRENT_THEME;own=localStorage.getItem(themeKey())||localStorage.getItem('theme')||''}catch(e){return}
  const want=COLOOK&&COLOOK.theme;
  const name=want&&all[want]?want:(all[own]?own:DEFAULT_THEME);
  if(name&&name!==cur&&typeof applyTheme==='function')applyTheme(name,true,true);
}
/* What the server says the open company's desktop is. Redraws only what changed. */
function companyLookSet(co,many){
  const next=co?{id:co.id||'',name:co.name||'',scene:co.scene||'',theme:co.theme||'',world:co.world||'',scenes:co.scenes||{},
    many:many===undefined?!!(COLOOK&&COLOOK.many):!!many}:{};
  const was=immersiveSceneNow(),themeWas=(COLOOK&&COLOOK.theme)||'',worldWas=companyWorld();
  const moved=!!(COLOOK&&COLOOK.id)&&COLOOK.id!==next.id;COLOOK=next;
  try{localStorage.setItem('company.look',JSON.stringify(next))}catch(e){}
  if(IMMERSIVE.on&&immersiveSceneNow()!==was){applyImmersive();
    if(typeof buildPager==='function')buildPager();if(typeof loadWallpaper==='function')loadWallpaper()}
  if((next.theme||'')!==themeWas)companyThemeApply();
  // both companies show the World, each its own: the scene stays and the world changes
  try{if(IMMERSIVE.on&&immersiveSceneNow()==='world'&&was==='world'&&companyWorld()&&companyWorld()!==worldWas
      &&typeof WORLD!=='undefined'&&WORLD.on&&WORLD.id!==companyWorld())worldGo(companyWorld())}catch(e){}
  if(typeof deskBtnPaint==='function')try{deskBtnPaint()}catch(e){}
  if(moved&&typeof companyWindows==='function')try{companyWindows()}catch(e){}
}
var COLOOK_T=0;
function companyLookLoad(){
  clearTimeout(COLOOK_T);
  COLOOK_T=setTimeout(async()=>{
    try{const r=await fetch('/api/companies',{quiet:true});if(!r.ok)return;
      const j=await r.json(),all=j.companies||[],co=all.find(c=>c.active)||null;
      if(typeof companyBoxBusy==='function'&&companyBoxBusy())return;        // the box is opening on it (01l)
      companyLookSet(co,all.length>1)}catch(e){}
  },250);
}
/* The person picked a scene or a theme while the open company has one of its own: that pick
   is the company's, so it goes to the company and every screen of the account follows. */
async function companyDesktopPut(fields,id){
  try{const r=await fetch('/api/companies/desktop',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:id===undefined?(COLOOK.id||''):id,...fields})});
    const j=await r.json().catch(()=>({}));
    if(!r.ok){if(typeof toast==='function')toast(j.error||'could not change the company’s desktop',{kind:'err'});return null}
    return j}
  catch(e){if(typeof toast==='function')toast('could not change the company’s desktop',{kind:'err'});return null}
}
function immersiveSceneKey(n){let s=null;try{s=localStorage.getItem(n===1?'immersive.scene':'immersive.scene.d'+n)}catch(e){}
  return s&&IMMERSIVE_SCENES.indexOf(s)>=0?s:null}
function immersiveSceneOf(n){
  const own=immersiveSceneKey(n);if(own&&(n!==1||IMMERSIVE.chosen))return own;
  if(deviceHub()){
    if(!IMMERSIVE.chosen)return n===1?'devices':n===2?'island':IMMERSIVE.scene;
    if(n===2&&IMMERSIVE.scene!=='devices')return 'devices';
  }
  // somebody who never chose a scene and keeps a goal lands on it; the Town is one desktop along
  else if(!IMMERSIVE.chosen&&goalDesk()&&!zeroScreen()&&n<3)return n===1?'goals':'island';
  // chose one: the second desktop shows the goals. The Town is who works, this is what for
  else if(n===2&&goalDesk()&&IMMERSIVE.scene!=='goals'&&!zeroScreen())return 'goals';
  return IMMERSIVE.scene;
}
/* Is there a goal in the box? The last answer heard decides the first paint, as for the other flags. */
function goalDesk(){try{return localStorage.getItem('screen.goals')==='1'}catch(e){return false}}
function goalDeskSet(on){
  const was=goalDesk(),scene=immersiveSceneNow();if(on===was)return;
  try{localStorage.setItem('screen.goals',on?'1':'0')}catch(e){return}
  if(IMMERSIVE.on)immersiveDeskChanged(scene);if(typeof buildPager==='function')buildPager();
  if(!on||!IMMERSIVE.on)return;
  try{if(localStorage.getItem('immersive.goals.said'))return;localStorage.setItem('immersive.goals.said','1')}catch(e){return}
  const n=deskShowing('goals');if(n&&n!==deskNow()&&typeof toast==='function'&&!(typeof phoneOn==='function'&&phoneOn()))toast(`Desktop ${n} shows your goals, as a box you can look into.`,{label:'Go there',go:()=>switchDesk(n),ms:12000});
}
/* The first desktop that shows a scene, or 0. */
function deskShowing(scene){for(let i=1;i<=deskCount();i++)if(immersiveSceneOf(i)===scene)return i;return 0}
function immersiveSceneNow(){
  const n=deskNow();
  let s=immersiveSceneOf(n);
  if(!IMMERSIVE.chosen&&zeroScreen()&&!immersiveSceneKey(n))s='aurora';
  // the open company's own scene comes before the desktop's (companyLookSet)
  const co=companyScene();if(co)s=co;
  // the phone layout covers the scene with its own Home, so nothing is drawn under it
  if(typeof phoneOn==='function'&&phoneOn())return 'aurora';
  return liteScreen()&&!LITE_SCENES[s]?'aurora':s;
}
/* Another desktop came to the front: its scene, if it is a different one. */
function immersiveDeskChanged(was){
  if(!IMMERSIVE.on||immersiveSceneNow()===was)return;
  applyImmersive();
  if(typeof loadWallpaper==='function')loadWallpaper();
}
/* The platform answer arrived: remember it for the next first paint, and redraw only when
   it changes what this screen shows. */
function liteScreenSet(){
  const on=liteScreen(),was=document.body.classList.contains('lite-screen');
  let zeroWas=false,hubWas=false;try{zeroWas=localStorage.getItem('screen.zero')==='1';hubWas=localStorage.getItem('screen.devhub')==='1'}catch(e){}
  const zero=zeroScreen(),hub=deviceHub();
  try{localStorage.setItem('screen.lite',on?'1':'0');localStorage.setItem('screen.zero',zero?'1':'0');
    localStorage.setItem('screen.devhub',hub?'1':'0')}catch(e){}
  if(on!==was||zero!==zeroWas||hub!==hubWas){applyImmersive();if(typeof buildPager==='function')buildPager()}
  if(hub&&!hubWas&&IMMERSIVE.on)deviceHubIntro();
  townIntro();
}
/* Bento opens on the Town. A browser that chose another scene before that was the default
   is moved to the Town once, after the update, with a toast to go back. */
/* A hub that has devices now: say once which desktop shows them. */
function deviceHubIntro(){
  try{if(localStorage.getItem('immersive.devhub.said'))return;localStorage.setItem('immersive.devhub.said','1')}catch(e){return}
  const n=deskShowing('devices');if(!n||typeof toast!=='function')return;
  if(n!==deskNow())toast(`Desktop ${n} shows your devices, live, with their alarms.`,{label:'Go there',go:()=>switchDesk(n),ms:12000});
}
function townIntro(){
  try{if(localStorage.getItem('immersive.town'))return;localStorage.setItem('immersive.town','1')}catch(e){return}
  if(!IMMERSIVE.on||!IMMERSIVE.chosen||zeroScreen()||liteScreen()||IMMERSIVE.scene==='island')return;
  const was=IMMERSIVE.scene,names={aurora:'Aurora',movement:'Movement',crew:'Crew',office:'Office',hq:'Office HQ',world:'World',mind:'Mind'};
  setImmersiveScene('island');
  if(typeof toast==='function')toast('Bento now opens on the Town.',{label:'Keep '+(names[was]||was),go:()=>setImmersiveScene(was),ms:12000});
}
function applyImmersive(){
  const scene=immersiveSceneNow();
  document.body.classList.toggle('lite-screen',liteScreen());
  document.body.classList.toggle('immersive',IMMERSIVE.on);
  document.body.classList.toggle('imm-movement',IMMERSIVE.on&&scene==='movement');
  document.body.classList.toggle('imm-crew',IMMERSIVE.on&&scene==='crew');
  document.body.classList.toggle('imm-office',IMMERSIVE.on&&scene==='office');
  // the Island is Office HQ drawn as an island (24t-island.js): it lays out as HQ does
  document.body.classList.toggle('imm-hq',IMMERSIVE.on&&(scene==='hq'||scene==='island'));
  document.body.classList.toggle('imm-island',IMMERSIVE.on&&scene==='island');
  document.body.classList.toggle('imm-world',IMMERSIVE.on&&scene==='world');
  document.body.classList.toggle('imm-mind',IMMERSIVE.on&&scene==='mind');
  document.body.classList.toggle('imm-devices',IMMERSIVE.on&&scene==='devices');
  document.body.classList.toggle('imm-apps',IMMERSIVE.on&&scene==='apps');
  document.body.classList.toggle('imm-goals',IMMERSIVE.on&&scene==='goals');
  // Plain: your wallpaper, the search bar and the widgets you pin, nothing else (07-widgets.js)
  document.body.classList.toggle('imm-plain',IMMERSIVE.on&&scene==='plain');
  if(typeof plainHint==='function')plainHint();
  immersiveParallax(IMMERSIVE.on);
  immersiveIcons(IMMERSIVE.on);
  homeRender();
  // the drawn scenes: the watch movement (01c) and the crew (01d). Both load
  // AFTER this file, so at first paint each is still undefined and starts itself;
  // from then on the switch is handled here. Each is tested separately — one
  // early `return` on the first undefined would leave the other permanently
  // unreachable on a first paint, which is the bundle-order trap in a new shape.
  if(typeof MOVEMENT!=='undefined'){if(IMMERSIVE.on&&scene==='movement')movementStart();else movementStop()}
  if(typeof CREW!=='undefined'){if(IMMERSIVE.on&&scene==='crew')crewStart();else crewStop()}
  // the Office scene (24d) loads later still; it starts itself on first paint
  // Office HQ is the same office, full screen and always in 3D (24k-office3d.js)
  if(typeof OFFICE_SCENE!=='undefined'){
    const sc=scene,want=IMMERSIVE.on&&(sc==='office'||sc==='hq'||sc==='island'),hq=want&&(sc==='hq'||sc==='island');
    const isl=want&&sc==='island';
    if(want&&OFFICE_SCENE.on&&!!OFFICE_SCENE.island!==isl)officeSceneStop();
    if(want&&OFFICE_SCENE.on&&OFFICE_SCENE.hq!==hq)officeSceneStop();
    if(want){OFFICE_SCENE.island=isl;OFFICE_SCENE.hq=hq;officeSceneStart()}
    else if(!document.body.classList.contains('kiosk'))officeSceneStop()}   // the kiosk keeps its office
  // the World (01e, experimental): leaving this scene is what puts the world to sleep
  if(typeof WORLD!=='undefined'){if(IMMERSIVE.on&&scene==='world')worldStart();else worldStop()}
  // the Mind (01g): your agents and what they know, as one picture
  if(typeof MIND!=='undefined'){if(IMMERSIVE.on&&scene==='mind')mindStart();else mindStop()}
  // the Devices scene (01h): the floor, live, with its alarms
  if(typeof DEVSCENE!=='undefined'){if(IMMERSIVE.on&&scene==='devices')devSceneStart();else devSceneStop()}
  // the Goals scene (01k): what you're after, counted, in a box
  if(typeof gbStart==='function'&&typeof GB!=='undefined'&&GB){if(IMMERSIVE.on&&scene==='goals')gbStart();else gbStop()}
  // the App Hub (01i): your apps and your widgets, as the desktop
  if(typeof APPHUB!=='undefined'){if(IMMERSIVE.on&&scene==='apps')appHubStart();else appHubStop()}
}
/* Which scene: 'aurora' (a sky that follows the day), 'movement' (a watch movement
   that shows what is running) or 'crew' (the roster, drawn, working). Per browser,
   like the look itself. An unknown name falls back to aurora rather than throwing —
   this value comes out of localStorage, which outlives any release that renames a
   scene, and a desktop that fails to paint because of a stale string is not a
   trade worth making. */
var IMMERSIVE_SCENES=['aurora','movement','crew','office','hq','world','mind','island','devices','apps','goals','plain'];
/* The scene of the desktop in front. A browser choosing for the first time keeps what every other
   desktop showed until then, so choosing on desktop 2 never moves desktop 1. */
function setImmersiveScene(scene){
  scene=IMMERSIVE_SCENES.indexOf(scene)<0?'aurora':scene;
  if(companyScene()||companyKeeps()){
    // the pick is the open company's: for every desktop when it has one scene for all of them, else for this desktop
    const all=!!COLOOK.scene,n=deskNow();
    COLOOK=all?{...COLOOK,scene}:{...COLOOK,scenes:{...(COLOOK.scenes||{}),[n]:scene}};
    try{localStorage.setItem('company.look',JSON.stringify(COLOOK))}catch(e){}
    companyDesktopPut(all?{scene}:{scene,desk:String(n)});
    applyImmersive();
    if(typeof buildPager==='function')buildPager();
    if(typeof loadWallpaper==='function')loadWallpaper();
    if(typeof refreshApp==='function')refreshApp('settings');
    return;
  }
  const n=deskNow(),put=(i,v)=>{try{localStorage.setItem(i===1?'immersive.scene':'immersive.scene.d'+i,v)}catch(e){}};
  if(!IMMERSIVE.chosen)for(let i=1;i<=deskCount();i++)if(i!==n)put(i,immersiveSceneOf(i));
  put(n,scene);
  IMMERSIVE.scene=immersiveSceneKey(1)||scene;IMMERSIVE.chosen=true;
  applyImmersive();
  if(typeof buildPager==='function')buildPager();
  if(typeof loadWallpaper==='function')loadWallpaper();
  if(typeof refreshApp==='function')refreshApp('settings');
}
/* A window opened: the prompt bar stands down (CSS), but a caret left in it —
   the wall hands focus back to the bar when it closes — would keep the bar up
   through :focus-within and, worse, swallow the keystrokes meant for the window.
   So the caret leaves the bar unless the bar was deliberately summoned. */
function immersiveWinChange(){
  if(typeof AIB!=='undefined'&&AIB.seen)setTimeout(aiBubble,60);   // back on Home, which says what finished
  if(!IMMERSIVE.on)return;
  immersiveBareAgain();
  const inp=document.getElementById('omni-in'),bar=document.getElementById('omnibar');
  if(!inp||!bar)return;
  if(typeof appHubSync==='function')appHubSync();
  if(document.body.classList.contains('has-win')&&document.activeElement===inp&&!bar.classList.contains('summoned')&&!bar.classList.contains('pop'))inp.blur();
}
/* The desktop is bare again (the last window closed). A scene chosen while a window was open
   measured the home screen and the prompt bar where they stand behind a window (the bar at
   the bottom, the home faded): the Office band covered the "Your office" chip and the Mind's
   ring was laid out round a bar that had moved. Reported from a MacBook as a scene "not
   loading properly" after changing it in Settings. They measure again here, once. */
function immersiveBareAgain(){
  const away=document.body.classList.contains('has-win');
  // after the bar's move back has settled (its transition), and only if still bare
  if(!away&&IMMERSIVE.away){clearTimeout(IMMERSIVE.bareT);IMMERSIVE.bareT=setTimeout(()=>{
    if(document.body.classList.contains('has-win'))return;
    if(typeof OFFICE_SCENE!=='undefined'&&OFFICE_SCENE.on&&typeof officeSceneResize==='function')officeSceneResize();
    if(typeof MIND!=='undefined'&&MIND.on&&typeof mindResize==='function')mindResize();
  },450)}
  IMMERSIVE.away=away;
}
/* The brain chip's text, as words. Its two spans (executor, model) have no
   separator between them in the DOM, so textContent reads "Claude Codedefault". */
function immersiveBrainText(){
  const chip=document.getElementById('fwdchip');
  if(!chip||chip.hidden)return '';
  return [...chip.childNodes].map(n=>n.textContent.replace(/\s+/g,' ').trim().replace(/^[^\p{L}\p{N}]+/u,'')).filter(Boolean).join(' · ');
}
/* The look's wallpaper follows the day: first light until late morning, the
   aurora through the afternoon and evening, the cold sky after dark. The home
   scene's minute tick re-checks the band and reloads only when it changes —
   a wallpaper that swaps under an open window every minute would be a bug. */
function immersiveWallBand(){const h=new Date().getHours();return h>=5&&h<11?'immersive-dawn':h>=11&&h<19?'immersive':'immersive-night'}
function immersiveWall(){const sc=immersiveSceneNow();return !IMMERSIVE.on?'':sc==='movement'?'immersive-movement':sc==='crew'?'immersive-crew':immersiveWallBand()}
/* ---- the home scene ----
   With no window open the desktop is a place, not a tile board: a greeting by
   the hour (and by name on a machine with accounts), the date, the prompt bar
   in the upper third, three things to try, and one line of what the agent is
   doing. It re-renders once a minute — the greeting and the date are the only
   things that move — and whenever the look is switched. Chips fill the prompt
   bar rather than sending, so the first message is still the person's. */
var HOME_CHIPS=['I want to run a half marathon in March. Help me get there.',
  'Build me an app that shows where my money goes each month.',
  'Every morning at 8, tell me what needs me today.',
  'Plan a week in Lisbon for two under 1,500 euros.',
  'Write a one-page plan for something I want to launch.',
  'Make a slide deck from the notes in my workspace.',
  'Watch a product page and tell me when the price drops.',
  'Tell me what is taking up the most space in my home folder.'];
/* The same three chips, but for the person who said who they are: a founder's
   first message should not be about disk space. Keyed on cfg.persona (a USER_KEY
   the Missions catalogue sets); the neutral list is the fallback. */
var HOME_CHIPS_BY={
  founder:['Watch my competitors\' pricing pages and tell me when they change.',
    'Draft my investor update every Friday from my notes folder.',
    'Tell me when my company or my competitors are in the news.',
    'What is the one thing I should do today, from what you know about me?',
    'Every morning at 8, brief me on my market.',
    'Remember that our runway ends in March.'],
  coder:['Write my standup from the repos in ~/code.',
    'Review what I pushed today and tell me what looks risky.',
    'Run the tests in my project every morning and tell me if they are red.',
    'Tell me when fastapi or pydantic ship a new release.',
    'What changed in this repo this week?',
    'Remember that I prefer small commits with tests.'],
  consultant:['Read what lands in my client\'s folder and tell me what they want.',
    'Draft the weekly status report for Acme every Friday.',
    'Tell me when my clients are in the news.',
    'What did I work on this week, by client?',
    'Every morning at 8, brief me on my clients\' industries.',
    'Remember that Acme\'s invoice terms are net 30.']};
function homeChips(){
  const p=(typeof cfg!=='undefined'&&cfg&&cfg.persona)||'';
  return HOME_CHIPS_BY[p]||HOME_CHIPS;
}
/* What to say first, on Home, on the phone and in an empty chat: about the goals you keep, then
   things worth asking for. It moves on by itself once a day. */
function homeOpeners(n){
  const pool=homeChips(),day=Math.floor(Date.now()/864e5);
  const mine=((typeof GOALS!=='undefined'&&GOALS&&GOALS.d&&GOALS.d.starters)||[]).filter(t=>!/^I did it/.test(t));   // that one is the card's own button
  return mine.slice(0,Math.max(1,n-1)).concat(Array.from({length:n},(_,i)=>pool[(day*3+i)%pool.length])).slice(0,n);
}
/* Today's step, on the desktop (27f-goals.js draws it). Read at most every half minute here;
   a change made anywhere asks for a fresh one. */
var HOME_GOAL={at:0,key:null};
function homeGoal(h){
  const box=h.querySelector('.hm-goal');if(!box||typeof goalHome!=='function'||typeof GOALS==='undefined'||!GOALS)return;
  if(Date.now()-HOME_GOAL.at>30000){HOME_GOAL.at=Date.now();goalsList(Date.now()-GOALS.at>30000).then(()=>homeGoal(h))}
  // the whole of Home is this column (01j-home.js): today's step is its second section
  const key=(typeof homeBoardKey==='function'&&HOME&&HOME.d)?homeBoardKey():goalHomeKey();
  if(typeof homeLoad==='function'&&HOME&&Date.now()-HOME.at>60000)homeLoad();
  if(key===HOME_GOAL.key)return;
  if(box.contains(document.activeElement)&&/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName))return;   // somebody is answering
  HOME_GOAL.key=key;
  if(typeof HOME!=='undefined'&&HOME&&HOME.d)homeBoardInto(box);
  else{const el=goalHome(1);box.replaceChildren(...(el?[el]:[]));box.hidden=!el}
  if(typeof workBar==='function')workBar();
  h.querySelector('.hm-chips').dataset.day='';
}
/* Linked teams on the home screen: one chip per team with the faces of the people this
   link lets you ask; a tap visits their office (the Office's Visit panel), where each
   person is a door to a chat. Fetched at most every five minutes — every visit is a
   call to another machine — and nothing is drawn for a machine with no links. */
var HOME_LINKS={at:0,teams:[]};
async function homeLinks(h){
  const box=h.querySelector('.hm-links');if(!box)return;
  if(!HOME_LINKS.at||Date.now()-HOME_LINKS.at>300000){
    HOME_LINKS.at=Date.now();
    try{HOME_LINKS.teams=((await (await fetch('/api/team/visitors')).json()).teams||[]).filter(t=>t.ok)}catch(e){HOME_LINKS.teams=[]}
  }
  const html=HOME_LINKS.teams.map(t=>`<button class="hm-link" data-l="${esc(t.label)}" title="Visit ${esc(t.name)} — ${esc(t.label)}'s office">`
    +(t.people||[]).slice(0,4).map(p=>avatarRecipeImg(p.recipe,'av-play',p.label)).join('')
    +`<span>${esc(t.label)} <em>· ${esc(t.name)}</em></span></button>`).join('');
  if(box.dataset.h!==html){box.dataset.h=html;box.innerHTML=html;
    box.querySelectorAll('.hm-link').forEach(b=>b.onclick=()=>{openApp('office');setTimeout(()=>officeVisit(b.dataset.l),350)})}
  box.hidden=!HOME_LINKS.teams.length;
}
function homeRender(){
  if(typeof phoneNews==='function')phoneNews();   // the phone's Home says the same things
  const h=document.getElementById('home');if(!h)return;
  if(!IMMERSIVE.on){h.hidden=true;clearInterval(IMMERSIVE.homeT);IMMERSIVE.homeT=0;return}
  const now=new Date(),hr=now.getHours();
  const part=dayHello(hr);
  const me=(typeof USERS!=='undefined'&&USERS.me&&USERS.me.multiuser)?String(USERS.me.display||USERS.me.name||'').trim().split(/\s+/)[0]:'';
  h.querySelector('.hm-hi').textContent=part+(me?', '+me:'');
  let date='';try{date=now.toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'})}catch(e){date=now.toDateString()}
  h.querySelector('.hm-date').textContent=date;
  const day=Math.floor(now/864e5);
  homeGoal(h);
  const chips=homeOpeners(3);
  const box=h.querySelector('.hm-chips');
  const key=String(day)+':'+((typeof cfg!=='undefined'&&cfg&&cfg.persona)||'');
  if(box.dataset.day!==key){box.dataset.day=key;
    box.innerHTML=chips.map(c=>`<button class="hm-chip">${esc(c)}</button>`).join('');
    box.querySelectorAll('.hm-chip').forEach((b,i)=>b.onclick=()=>{const inp=document.getElementById('omni-in');if(!inp)return;
      inp.value=chips[i];inp.dispatchEvent(new Event('input'));inp.focus();
      const n=inp.value.length;try{inp.setSelectionRange(n,n)}catch(e){}});}
  const n=(typeof RUNNING!=='undefined')?RUNNING.size:0;
  const who=(typeof agentName==='function')?agentName():'Bento';
  const brain=immersiveBrainText();
  const line=h.querySelector('.hm-now');
  const br=(typeof BRIEF!=='undefined'&&BRIEF.page&&BRIEF.page.open)?BRIEF.page.headline:'';
  // the agent's face on its own line: the one on the stage and beside every reply.
  // Rewritten only when the words change, so the image is not refetched every minute.
  // a build is work too: the line said "is ready" through a whole App Studio build
  const work=[n?`${n} ${n===1?'turn':'turns'}`:'',BUILD_LIVE?'an app in App Studio':''].filter(Boolean).join(' and ');
  const said=work?`${who} is working on ${work}`:(br?`Your Brief: ${br}`:(brain?`${who} · ${brain}`:`${who} is ready`));
  const html=(typeof avatarImg==='function'?avatarImg('@agent','av-home'):'')+esc(said);
  if(line.dataset.said!==html){line.dataset.said=html;line.innerHTML=html}
  line.classList.toggle('door',!work&&!!br);
  line.onclick=(!work&&br)?()=>openApp('brief'):null;
  // the playground's front door: the crew's own faces, one tap to the Office. The same
  // characters as everywhere else (avatarImg); nothing here says anyone is busy unless
  // a turn is running, because the Office itself is where that is shown.
  const play=h.querySelector('.hm-play');
  if(play){
    const crew=(typeof AVATARS!=='undefined'&&AVATARS.list||[]).filter(p=>p.key!=='@me').slice(0,5);
    const ph=crew.map(p=>avatarImg(p.key,'av-play')).join('')
      +`<span>${work?'See them at work in the Office':'Your office'}</span>`;
    if(play.dataset.h!==ph){play.dataset.h=ph;play.innerHTML=ph}
    play.hidden=!crew.length;
  }
  homeLinks(h);
  h.hidden=false;
  const band=immersiveWallBand();
  if(immersiveSceneNow()==='aurora'&&IMMERSIVE.band&&IMMERSIVE.band!==band&&typeof loadWallpaper==='function')loadWallpaper();
  IMMERSIVE.band=band;
  if(!IMMERSIVE.homeT){IMMERSIVE.homeT=setInterval(homeRender,60000);
    if(typeof briefLoad==='function')briefLoad().then(()=>homeRender());}
}
/* Glyph → icon. Any element with data-ic="name" is a unicode glyph in the
   standard desktop and the matching SVG (00d-icons.js) in this look. The glyph
   is kept on the element so switching back restores it byte for byte. Apps
   render their own markup whenever they open, so a MutationObserver swaps
   what arrives later — one query per added subtree, nothing per frame. */
function immersiveIconize(root){
  const els=root.querySelectorAll?root.querySelectorAll('[data-ic]'):[];
  els.forEach(el=>{
    if(IMMERSIVE.on){
      if(el.dataset.gl===undefined)el.dataset.gl=el.innerHTML;
      const svg=typeof uiIcon==='function'?uiIcon(el.dataset.ic,el.dataset.icpx?+el.dataset.icpx:15):'';
      if(svg&&!el.querySelector('svg.ic'))el.innerHTML=svg;
    }else if(el.dataset.gl!==undefined){el.innerHTML=el.dataset.gl;delete el.dataset.gl}
  });
}
function immersiveIcons(on){
  immersiveIconize(document);
  if(on&&!IMMERSIVE.mo&&window.MutationObserver){
    IMMERSIVE.mo=new MutationObserver(ms=>{if(!IMMERSIVE.on)return;
      ms.forEach(m=>{
        // a button whose glyph was (re)written in place — #omni-shot is set by
        // the omnibar after this file ran — is the parent of the mutation
        const t=m.target;
        if(t&&t.nodeType===1&&t.dataset&&t.dataset.ic!==undefined&&!t.querySelector('svg.ic')){delete t.dataset.gl;immersiveIconize({querySelectorAll:()=>[t]})}
        m.addedNodes.forEach(n=>{if(n.nodeType===1){if(n.dataset&&n.dataset.ic!==undefined)immersiveIconize({querySelectorAll:()=>[n]});immersiveIconize(n)}});
      })});
    IMMERSIVE.mo.observe(document.body,{childList:true,subtree:true});
  }
  if(!on&&IMMERSIVE.mo){IMMERSIVE.mo.disconnect();IMMERSIVE.mo=null}
}
function setImmersive(on){
  on=!!on;
  const changed=on!==IMMERSIVE.on;
  IMMERSIVE.on=on;localStorage.setItem('immersive',on?'1':'0');
  // crossfade, as a theme change does, instead of hard-cutting every surface at once
  if(changed&&document.startViewTransition&&!matchMedia('(prefers-reduced-motion: reduce)').matches){
    try{document.startViewTransition(applyImmersive)}catch(e){applyImmersive()}
  }else applyImmersive();
  if(!changed)return;
  if(typeof loadWallpaper==='function')loadWallpaper();     // the look ships a wallpaper; theme and file still outrank it
  if(typeof glassProbe==='function')glassProbe(true);       // one more blurred surface — can this machine still draw it?
  if(typeof suiSyncStruts==='function')suiSyncStruts();     // the dock's band changed height
  if(typeof refreshApp==='function'){refreshApp('settings');refreshApp('themes')}
  if(typeof toast==='function')toast(on?'Immersive experience on — Settings → Appearance turns it off':'Back to the standard desktop');
}
/* The wallpaper drifts a few pixels against the pointer, so the desktop reads as
   a scene with depth instead of a picture. It is a transform on one composited
   layer, throttled to a frame, and it is NOT offered where it would be wrong:
   a touch screen has no pointer to follow, and reduced-motion means it. */
function immersiveParallax(on){
  const w=document.getElementById('wall');if(!w)return;
  const ok=on&&!(typeof isTouch==='function'&&isTouch())&&!matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(ok&&!IMMERSIVE.bound){IMMERSIVE.bound=true;addEventListener('pointermove',immersivePointer,{passive:true})}
  if(!ok&&IMMERSIVE.bound){IMMERSIVE.bound=false;removeEventListener('pointermove',immersivePointer)}
  if(!ok){w.style.transform=''}
}
function immersivePointer(e){
  IMMERSIVE.tx=e.clientX/innerWidth-.5;IMMERSIVE.ty=e.clientY/innerHeight-.5;
  if(IMMERSIVE.raf)return;
  IMMERSIVE.raf=requestAnimationFrame(()=>{
    IMMERSIVE.raf=0;
    const w=document.getElementById('wall');if(!w||!IMMERSIVE.on)return;
    w.style.transform=`translate3d(${(-IMMERSIVE.tx*16).toFixed(1)}px,${(-IMMERSIVE.ty*12).toFixed(1)}px,0) scale(1.04)`;
  });
}
applyImmersive();
