/* App Studio's start page, on the kit: one box to describe a new app, then every app you have.
   Asked as "App Studio should have a start page for all the apps". The editor opens when an app is
   picked, or when a new one is described: the words go into the Builder's own box and the build starts
   there, so there is still one way a build starts. TUI: `bento studio` lists the same apps. */
function studioGoHome(){STUDIO.home=true;STUDIO.sel='';STUDIO._hard=true;const w=WM.wins.get('studio');if(w)renderStudio(w.el.querySelector('.wbody'),w)}
function studioAgo(ts){
  if(!ts)return '';const s=Math.max(0,Date.now()/1000-ts);
  if(s<90)return 'just now';if(s<5400)return Math.round(s/60)+' min ago';
  if(s<129600)return Math.round(s/3600)+' h ago';return Math.round(s/86400)+' days ago';
}
function studioHome(body){
  body._ideSel='';
  const n=STUDIO.apps.length,old=body.querySelector('[data-studio-home]'),top=old?old.scrollTop:0,keep=kKeep(body);
  const box=kInput({rows:3,label:'What should it do?',placeholder:'A pomodoro timer that keeps a log of my sessions',
    value:STUDIO.homeDraft||'',on:v=>{STUDIO.homeDraft=v}});
  box.id='st-home-in';box.maxLength=4000;
  box.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();studioHomeBuild()}};
  const list=kStack();list.dataset.apps='1';
  const root=kRoot(kPage({},
    kHead({say:true,title:'What should your next app do?',sub:'Say it in your words. '+agentName()+' builds it, and you can change anything after.'}),
    kCard({},box,
      kBar({},kBtn('Build it',studioHomeBuild,{kind:'primary',icon:'sparkles'}),kBtn('Start from a blank file',()=>studioNewBlank()),
        kBtn('Look in the Registry first',()=>studioRegistry(),{kind:'quiet',title:'Free apps people shared'}))),
    n?kSec({title:'Your apps',sub:n===1?'One app.':n+' apps.'},n>6?kSearch('Search your apps',STUDIO.homeQ||'',v=>{STUDIO.homeQ=v;studioHomeGrid()}):null,list)
     :kEmpty({icon:'k_layout',title:'No apps yet',body:'The ones you make, or get from the Registry, show here.'})));
  root.dataset.studioHome='1';
  // a repaint (every save anywhere broadcasts `apps`) keeps what was typed here, and your place
  body.replaceChildren(root);studioHomeGrid();root.scrollTop=top;if(keep)keep(body);
}
function studioHomeGrid(){
  const w=WM.wins.get('studio'),box=w&&w.el.querySelector('[data-apps]');if(!box)return;
  belongsLoad(studioHomeGrid);
  const q=(STUDIO.homeQ||'').trim().toLowerCase();
  const apps=STUDIO.apps.filter(a=>!q||(a.name+' '+(a.description||'')).toLowerCase().includes(q));
  box.replaceChildren(apps.length?kGrid(270,apps.map(a=>kCard({title:a.name,sub:a.updated_at?'Changed '+studioAgo(a.updated_at):'',
      pic:kAppPic({id:a.id,name:a.name,icon:a.icon,v:a.updated_at}),body:a.description||'',
      foot:[kBtn('Edit',()=>studioSelect(a.id),{size:'sm',title:'Open '+a.name+' in the editor'}),
        kBtn('Open',()=>openApp('ua_'+a.id),{size:'sm',kind:'quiet',title:'Run '+a.name+' in its own window'})]},belongsLine(belongsOf('app',a.id)))))
    :kText('No app matches.'));
}
async function studioHomeBuild(){
  const req=(STUDIO.homeDraft||'').trim();
  if(!req){const i=$('#st-home-in');if(i)i.focus();return toast('Say what the app should do')}
  studioSelect('');
  for(let i=0;i<40&&!$('#st-prompt');i++)await new Promise(r=>setTimeout(r,50));
  const p=$('#st-prompt');if(!p)return;
  STUDIO.homeDraft='';p.value=req;studioBuildLabel();studioBuild();
}
