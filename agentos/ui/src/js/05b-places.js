/* ================= places: the parts inside apps, findable by the words people use =================
   Reported as: "when I type something like channel it is not indexed; I say flow and it
   should relate to jobs". The launchers only knew app NAMES, and half of what a person
   looks for lives inside an app: Telegram and WhatsApp are a pane in Settings called
   Channels, flows are a tab in Missions, a model is a pane in Settings. Typing "channel"
   found nothing, and typing "flow" found nothing better than a description that happened
   to contain the word.

   PLACES is that index: each entry is one place inside an app, the words people use for
   it (including the old names: workflow, fabric, jobs), and how to go there. It is read
   by every launcher, so they cannot disagree about what a word finds:
   - the prompt bar (palActions / omniScore, 29 and 28a), under "In apps";
   - the wall launcher (deckPlacesHTML in 06a), shown only while you search;
   - the Jarvis shell's box (02), which opens the best match on Enter.
   Apps get words too (APP_WORDS), so "flow" finds Missions itself as well as its tab.

   A word only counts whole or as the start of a word ("chan" finds Channels, "annel"
   does not), which keeps this a launcher rather than a full-text search.

   Faces: GUI and SUI (this page). TUI: not applicable. The terminal's own index is
   `bento help --all`, and each place here has a verb there (bento telegram, bento flow,
   bento job, bento mail…). `var`, not `let`: the bundle is one script. */
var APP_WORDS={
  devices:['device','devices','device hub','machines','pi','raspberry pi','network','inventory','fleet','zero','remove bento','uninstall','demo','warehouse','simulation','simulated','esp32','esphome','sensors','try it','alarms','alarm','faults','fault','live'],
  jobs:['mission','missions','job','jobs','flow','flows','workflow','workflows','fabric','orchestrator','recipe'],
  settings:['preferences','prefs','config','configuration','options'],
  spaces:['company','companies','my companies','business','org','organisation','organization','team','people','agents','staff','space','spaces','project','projects'],
  timetravel:['undo','rewind','time machine','time travel','go back','revert','restore','fork','checkpoint','history of changes'],
  arena:['benchmark','compare','versus','vs','cage match','race','side by side','models','speed','tokens per second'],
  shortcuts:['shortcut','shortcuts','keyboard','keyboard shortcuts','keys','hotkey','hotkeys','key binding','cheat sheet','minimise all','show desktop'],
  drama:['clip','reel','video','comic','manga','strip','share','tantrum','story','record'],
  office:['crew','team','playground','floor','lounge','meeting room','company','departments','island','islands','town','venice','canals','castle','forest','railroad','railway','town builder'],
  brief:['inbox','today','digest','summary'],
  stage:['show','map','chart','story','visual','board','answer big','scenes'],
  permissions:['grants','grant','allow','deny','matrix','consent','policy','policies'],
  oversight:['oversight','security','monitor','audit','access','who has access','quarantine','pause','report','compliance','observability'],
  profile:['about me','what it knows','knowledge','memory','memories'],
  telegram:['bot'],
  teamchat:['messages','linked team','people'],
  files:['scripts','python','saved code','documents','folder','workspace','downloads','deck','pptx'],
  chat:['conversation','conversations','talk','ask'],
  store:['install','marketplace','extensions'],
  studio:['build an app','make an app','editor'],
  goals:['goal','goals','target','plan','habit','training','resolution','progress','milestone','today','next step','a to b'],
  projects:['project','projects','github','git','repo','repository','netlify','supabase','deploy','preview','ship','saas','website','web app','mobile app','expo','migration','pull request'],
  logs:['diary','events','errors'],
  tokens:['usage','cost','spend','billing'],
};
/* `sub` names a section of a long tab (SETSUBS in 11l-setsubs.js), so a place lands on it. */
function placeSettings(tab,sub){const go=()=>{
  tab=(typeof SETTAB_ALIAS!=='undefined'&&SETTAB_ALIAS[tab])||tab;
  SETTAB=tab;try{localStorage.setItem('settab',tab);if(sub)localStorage.setItem('setsub.'+tab,sub)}catch(e){}
  openApp('settings');
  // an open Settings window is already painted on another pane: move it
  setTimeout(()=>{if(typeof settingsGo==='function')settingsGo(tab)},60);
};go.tab=tab;return go}
/* A tab of the Brief (24bb-selfloop.js): Suggested, or How I'm doing. */
function placeBrief(tab){const go=()=>{if(typeof BRIEF==='object'&&BRIEF)BRIEF.tab=tab;openApp('brief');refreshApp('brief')};go.tab=tab;return go}
/* A folded app's tab (APP_FOLD in 04-wm.js): opening the old id picks the tab. */
function placeFold(id){return ()=>openApp(id)}
function placeMissions(tab,sub){return ()=>{
  if(typeof JOBS!=='undefined')JOBS.tab=tab;
  if(typeof JOBS!=='undefined'&&tab==='run'){JOBS.view=sub||'list';JOBS.pick=''}
  openApp('jobs');refreshApp('jobs');
}}
/* The Office's company panel (24g-company.js), opened once the window has painted. */
function placeCompany(){return ()=>{openApp('office');setTimeout(()=>{if(typeof officeCompany==='function')officeCompany(true)},500)}}
/* System Settings on a tab (23-syssettings.js), and Oversight on a tab (27c-oversight.js). */
function placeSys(i){return ()=>{try{SYS.tab=i}catch(e){}openApp('syssettings');refreshApp('syssettings')}}
function placeOversight(tab){return ()=>{try{OVERSIGHT.tab=tab}catch(e){}openApp('oversight');if(typeof ovPaint==='function')ovPaint()}}
// the hand-written places that are the machine's: hidden from somebody who isn't an admin
var PLACE_ADMIN=['Executors','Put Bento in the cloud','Network','New machines','Devices without Bento','Community','Cloud standby'];
// [label, the app it lives in, where it is in words, words, go, admin only]
var PLACES=[
  ['AI providers','settings','Settings → AI providers',['provider','providers','model','models','brain','api key','key','openai','anthropic','claude','gemini','ollama','openrouter','groq','free','llm'],placeSettings('ai')],
  ['Models on this computer','settings','Settings → AI providers → This computer',['model manager','ollama','gpu','local model','llm','download a model','vram'],placeFold('models')],
  ['Connectors','store','Store → Connectors',['mcp','mcp servers','tools','tool server','connectors','connect','integrations','extensions'],placeFold('mcp')],
  ['Skills','store','Store → Skills',['skills','skill','know-how','procedure','how-to'],placeFold('skills')],
  ['Agents','settings','Settings → Agents',['agent','agents','specialist','specialists','lead','persona'],placeSettings('agent')],
  ['Agents working together','settings','Settings → Agents',['team','swarm','huddle','talk','working together','matrix','who may ask whom','own providers','departments talk'],placeSettings('agent','Working together')],
  ['Network & Teams','settings','Settings → Network & Teams',['linked teams','link','team chat','messages','communications','teams and communication','mapping','talks to','topology','logical map','physical map'],placeSettings('network')],
  ['Ethics','settings','Settings → Permissions → Ethics',['ethics','ethical','harm','attack','hack','scan','wipe','delete my files','prove site','proof'],placeSettings('permissions','Ethics')],
  ['Permissions settings','settings','Settings → Permissions',['permissions','autonomy','paranoid','balanced','full autonomy','ledger','audit','untrusted','injection','grants','security'],placeSettings('permissions')],
  ['Free talk','settings','Settings → Agents',['free talk','let them talk','agent talk','agent to agent','agents talking','talk log','open floor'],placeSettings('agent','Working together')],
  ['Executors','settings','Settings → Executors',['executor','executors','hands','folders','folder access','claude code','codex','antigravity cli','agy','sandbox','reach'],placeSettings('executors')],
  ['Channels','settings','Settings → Channels',['channel','channels','telegram','whatsapp','messaging','phone','bot'],placeSettings('channels')],
  ['What Bento tells you on your phone','settings','Settings → Channels → What Bento tells you',['what bento tells me','telegram notifications','whatsapp notifications','channel notifications','approvals on my phone','reminders on my phone','mute','unmute','mute goals','mute missions','goal messages','mission messages','news on my phone','quiet'],placeSettings('channels','What Bento tells you')],
  ['Notifications','settings','Settings → Channels → Phones and browsers',['notification','notifications','notify','push','push notifications','lock screen','alert','alerts','tell my phone','buzz my phone','ping me'],placeSettings('channels','Phones and browsers')],
  ['Accounts','settings','Settings → Accounts',['account','accounts','mail','email','gmail','outlook','calendar','imap','caldav','sign in','google','microsoft'],placeSettings('accounts')],
  ['Locale','settings','Settings → Locale',['language','country','timezone','time zone','units','clock','region'],placeSettings('locale')],
  ['Change shortcuts','settings','Settings → Shortcuts',['shortcut','shortcuts','keyboard','keys','hotkey','hotkeys','key binding','rebind','change a key'],placeSettings('keys')],
  ['Voice','settings','Settings → Voice',['voice','speech','speak','tts','microphone','mic','wake word','dictation'],placeSettings('voice')],
  ['Appearance','settings','Settings → Appearance',['appearance','look','theme','immersive','scene','dark mode','font','wallpaper','office look','mind','brain','neural','island','town','goals scene','bento box','time of day'],placeSettings('look')],
  ['System','settings','Settings → System',['system','update','updates','version','reset','factory reset','backup','restore','light mode','profile','snapshots','users'],placeSettings('system')],
  ['Put Bento in the cloud','settings','Settings → System → Put Bento in the cloud',['deploy','cloud','render','fly','hosting','host','server','online','one click','storage','bucket','backblaze','keep memory'],placeSettings('system','Backup & cloud')],
  ['Network','settings','Settings → Network',['network','inventory','devices on the network','machines on my network','lan','secure a machine','secure it','harden','firewall','ssh password','security updates','teams and zeros','zeros','device map','what it runs on'],placeSettings('network')],
  ['New machines','settings','Settings → Network → Set machines up',['new machine','provision','discover','set up a pi','enrolment key','enroll','poap','zero touch','make a zero','zero'],placeSettings('network','Discovery')],
  ['Devices without Bento','settings','Settings → Network',['devices','network scan','scan the network','install bento','ssh','sd card','first boot','cloud-init','imager'],placeSettings('network','Discovery')],
  ['Community','settings','Settings → Network & Teams → Community',['community','pool','cluster','machines','raspberry pi','pi','leader','join','shared notes','shared memory','split work'],placeSettings('network','Community')],
  ['On this screen','settings','Settings → Appearance → On this screen',['kiosk','one agent','buddy','wake word','small screen'],placeSettings('look','This screen')],
  ['Listening','settings','Settings → Voice → Listening',['listen','listening','speech to text','whisper','hear','hearing','transcribe','mic language','dictation'],placeSettings('voice','Listening')],
  ['Cloud standby','settings','Settings → System → Cloud standby',['cloud','standby','failover','offload','take over','hand back','move to the cloud','vps','always on'],placeSettings('system','Backup & cloud')],
  ['Suggested','brief','Brief → Suggested',['suggestion','suggestions','suggested','ideas','proposal','proposals','what should i do','recommend','recommendations','proactive'],placeBrief('suggested')],
  ['How I’m doing','brief','Brief → How I’m doing',['self check','self-check','selfcheck','health','what can you do','capabilities','what is not working','not working','gaps','fell short','mistakes','self aware','self evaluation','evaluate','status'],placeBrief('self')],
  ['Missions','jobs','Missions',['workflow','workflows','mission','edit mission','missions','job','jobs','recipe','recipes','daily','describe a mission','catalogue'],placeMissions('run')],
  ['Flows','jobs','Missions → Flows',['flow','flows','workflow','workflows','recording','recordings','recorded','replay','steps','record steps','browser steps'],placeMissions('flows')],
  ['New mission','jobs','Missions → New mission',['new mission','trigger','triggers','webhook','cron','orchestrator','fabric','automation','build a mission'],placeMissions('run','new')],
  ['Companies','settings','Settings → Companies',['companies','company','new company','another company','switch company','company folders','objective','business','businesses'],placeSettings('companies')],
  ['Play the town','office','Town → Play',['play the town','play town','town game','game','games','fun','strategy','build a town','city builder','raid','raiders'],()=>tgOpen('play')],
  ['Edit the town','office','Town → Edit',['edit the town','edit town','town editor','move houses','move a department','place a house','paths','pond','land','trees'],()=>tgOpen('edit')],
  ['Towns','office','Town → Towns',['towns','ready-made towns','change town','another town','install a town','add a town','my towns','new world','build a world'],()=>twOpen('towns')],
  ['Walk in the town','office','Town → Walk',['walk','walk in the town','walk around','explore the town','street view','move around the city','free move','first person'],()=>wkOpenTown()],
  ['Tour of the town','office','Town → Tour',['take the tour','tour','take a tour','office tour','town tour','show me around','what is everybody doing','what is happening in the office'],()=>ttOpen()],
  ['How the town looks','office','Town → Towns → How it looks',['customise the town','customize the town','town colours','town colors','roof colour','landmark','make the town mine'],()=>twOpen('look')],
  ['Company','office','Office → Company',['company','departments','department','org','organisation','organization','startup','business','hr','finance','sales','marketing','admin','supply','operations'],placeCompany()],
  ['History','jobs','Missions → History',['run','runs','run history','history','what ran','last run','scheduled runs','schedule runs','did it run'],placeMissions('history')],
  ['Schedule','jobs','Missions → Your agent on a schedule',['scheduler','schedule','scheduled','cron','timer','task','tasks','reminder'],placeFold('tasks')],
  ['Shortcuts','jobs','Missions → Shortcuts',['shortcut','shortcuts','automation','automations','routine','routines','hot corner','hot corners','macro','sequence'],placeFold('automations')],
  ['Memory','profile','Profile → Memory',['memory','memories','remember','remembers','forget','pinned'],placeFold('memory')],
  ['Knowledge graph','profile','Profile → Graph',['knowledge graph','graph','kg','entities','facts','connections'],placeFold('kg')],
  ['Soul','profile','Profile → Soul',['soul','identity','personality','who it is'],placeFold('soul')],
  ['Approvals','permissions','Permissions → Rules → What you said yes to',['approvals','approved','remembered','remember','always allow','asked me','what i allowed'],()=>{if(typeof PERM!=='undefined')PERM.tab='approvals';openApp('permissions');refreshApp('permissions')}],
  ['Word patterns','permissions','Permissions → Rules → Word patterns',['policies','policy','rules','always allow','always deny'],placeFold('policies')],
  ['What happened','permissions','Permissions → What happened',['audit','ledger','what happened','decisions','history of decisions','who did what'],placeFold('audit')],
  ['How a request is decided','permissions','Permissions → How it’s decided',['why was it refused','why did it ask','try a request','gate','trace','order of steps'],()=>permGo('flow')],
  ['Quarantine','permissions','Permissions → Quarantine',['quarantine','held','stopped','blocked','suspended','runaway'],placeFold('quarantine')],
  // apps' own tabs: System Settings (23-syssettings.js) is the machine's, and so is Oversight's Exposure
  ['Remote access','syssettings','System Settings → Remote access',['remote','remote access','access from my phone','access from anywhere','open it on my phone','passphrase','lan','tailscale','cloudflare','https','port','reach it from elsewhere','sign in from another device'],placeSys(1),1],
  ['Network and Wi-Fi','syssettings','System Settings → Network',['wifi','wi-fi','wireless','ethernet','ip address','dns','hotspot','internet'],placeSys(0),1],
  ['Bluetooth','syssettings','System Settings → Bluetooth',['bluetooth','pair a device','headphones','speaker'],placeSys(2),1],
  ['Displays','syssettings','System Settings → Displays',['display','displays','screen','resolution','monitor','scale','night light','brightness'],placeSys(3),1],
  ['Keyboard and mouse','syssettings','System Settings → Keyboard & Mouse',['keyboard layout','mouse','trackpad','touchpad','pointer speed'],placeSys(4),1],
  ['Sound','syssettings','System Settings → Sound',['sound','volume','audio','output','input device','speakers'],placeSys(5),1],
  ['Power','syssettings','System Settings → Power',['power','battery','sleep','suspend','shut down','restart the machine','reboot'],placeSys(6),1],
  ['Session','syssettings','System Settings → Session',['session','log out','lock screen','desktop session','login screen'],placeSys(7),1],
  ['Components','syssettings','System Settings → Components',['components','install a component','extras','optional installs','licences','licenses'],placeSys(8),1],
  ['Exposure','oversight','Oversight → Exposure',['exposure','ports','open ports','listening','firewall','strict jail','jail','jailbox','jail box','sandbox','what can reach it','sign-ins','new place'],placeOversight('exposure'),1],
  ['Connections','oversight','Oversight → Connections',['connections','outgoing','who it talks to','network connections','net watch','allow a connection','block a connection'],placeOversight('connections'),1],
  ['Who has access','oversight','Oversight → Who can do what',['who has access','access','principals','what can do what'],placeOversight('access')],
  ['Findings','oversight','Oversight → Overview',['findings','risks','issues','problems','warnings'],placeOversight('findings')],
  ['Pause everything','oversight','Oversight → Overview',['pause','stop everything','emergency stop','kill switch','hold'],placeOversight('overview')],
].map(([label,app,hint,words,go,adm])=>({label,app,hint,words,tab:go.tab||'',
  // the machine's own controls are an admin's (placeAdmin, 05c-placeindex.js)
  adm:!!(adm||PLACE_ADMIN.includes(label)),
  // Watch me once notes a place as the step (00i-watch.js), not the app it opens
  go:()=>{if(typeof watchNote==='function')watchNote('place',label);return go()}}));

/* How well `q` names a place or an app by one of its words: 2.6 a whole word, 2.2 the
   start of one. The same scale as palScore, so a word hit ranks with a name hit. */
function placeWordScore(q,words){
  q=String(q||'').toLowerCase().trim();if(q.length<2||!words)return 0;
  let best=0;
  for(const w of words){
    if(w===q)return 2.6;
    if(w.startsWith(q)||w.split(' ').some(p=>p.startsWith(q)))best=Math.max(best,2.2);
    else if(q.length>=4&&q.startsWith(w)&&w.length>=4)best=Math.max(best,2.1);   // "flows?" "channels!"
  }
  return best;
}
function placeScore(q,p){return Math.max(typeof palScore==='function'?(palScore(q,p.label)>=2?palScore(q,p.label):0):0,placeWordScore(q,p.words))}
/* The places a query finds, best first. */
function placesFind(q,max){
  return placesAll().map(p=>({p,s:placeScore(q,p)})).filter(x=>x.s>=2).sort((a,b)=>b.s-a.s)
    .slice(0,max||5).map(x=>x.p);
}
