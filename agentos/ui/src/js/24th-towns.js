/* Towns: the ready-made ones, the ones you kept, the ones from a file, and how this one looks.

   A sheet beside the picture (under it on a phone), so every change is seen on the town itself.
   "Towns" is the shelf (agentos/townkit.py): open one and the office stands in it, people and
   departments as they were. "How it looks" is office.py's `island.look`: parts and colours laid
   over the setting (islSetOf in 24t-island.js). Opening a town keeps the way back, so there is an
   Undo and no question, except where something built here is on no shelf yet.

   A town from a file is somebody else's text: every name is set as text, the little pictures are
   drawn from the closed table and checked colours, and the server has read it field by field.

   Faces: this sheet, in the Town and from the Office's Design panel; `bento office towns` and
   `bento office island look` in a terminal; the same sheet on a phone. */
var TW={el:null,tab:'towns',shelf:null,busy:false,said:'',back:null,prev:null};
async function twOpen(tab){
  if(TG.on)return;
  if(!await tgBring('see it'))return;
  TW.tab=tab||'towns';TW.said='';TW.prev=null;
  if(!TW.el){TW.back=document.activeElement;const e=TW.el=tgE('section','tw',null,{role:'dialog','aria-label':'Towns',tabindex:'-1'});
    e.onkeydown=ev=>{if(ev.key==='Escape'){ev.stopPropagation();twClose()}};document.body.append(e);document.body.classList.add('tw-on');e.focus();twFrame()}
  twPaint();
  try{TW.shelf=await apiJSON('/api/office/towns')}catch(e){TW.said='Could not read the towns: '+(e.message||e)}
  twPaint();
}
function twClose(){if(!TW.el)return;TW.el.remove();TW.el=null;document.body.classList.remove('tw-on');twFrame();if(TW.back&&TW.back.isConnected)TW.back.focus()}
/* The whole town in what the sheet leaves free, and back again. */
function twFrame(){if(!OF3.view||!OFFICE.L)return;OF3.focus=null;OF3.follow='';OF3.userMoved=false;OF3.padSig=of3PadSig();OF3.fit=tuFront(of3FitView);of3Go(OF3.fit,450)}
/* One change at a time: the sheet waits for the answer, and a refusal is said in it. */
async function twDo(fn){
  if(TW.busy)return;TW.busy=true;twPaint();
  try{await fn()}catch(e){TW.said=e.message||String(e)}
  TW.busy=false;twPaint();
}
function twJSON(url,method,body){return apiJSON(url,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})})}
function twShow(v){if(v.shelf)TW.shelf=v.shelf;OFFICE.view=v;officeLayout();if(OFFICE.design)officeDesignPaint()}
/* ---------------- the shelf ---------------- */
async function twUse(t,look){
  if(!look&&!t.skin&&TW.shelf&&TW.shelf.unkept){
    const a=await osDialog({icon:'⌂',title:'Open '+t.name+'?',message:'What you built here is not kept under a name. You can put it back until you build on in another town.',confirmText:'Open it',altText:'Keep mine first'});
    if(!a)return;if(a==='alt'){TW.said='Give your town a name first.';twPaint();const i=TW.el&&TW.el.querySelector('.tw-name');if(i)i.focus();return}}
  twDo(async()=>{const v=await twJSON('/api/office/towns/'+encodeURIComponent(t.id)+'/open','POST',{look:!!look});twShow(v);TW.said=look||t.skin?'Your town looks like '+t.name+' now. What you built is still here.':'You are in '+t.name+'.';TW.undo=true});
}
function twUndo(){twDo(async()=>{twShow(await twJSON('/api/office/towns/undo','POST'));TW.said='The town from before is back.';TW.undo=false})}
function twKeep(name,look){if(!name.trim()){TW.said='Give your town a name first.';return twPaint()}
  twDo(async()=>{const d=await twJSON('/api/office/towns','POST',{name,look:!!look});TW.shelf=d;TW.said=d.name+' is kept.'+twLeft(d.left)})}
function twLeft(l){return l&&l.length?' Left out: '+l.join(', ')+'.':''}
function twFile(f){if(!f)return;
  twDo(async()=>{if(f.size>400000)throw Error('That file is too big to be a town.');let o;try{o=JSON.parse(await f.text())}catch(e){throw Error("That isn't a town file.")}
    const d=await twJSON('/api/office/towns','POST',{file:o});TW.shelf=d;TW.said=d.name+' is here. Open it when you like.'+twLeft(d.left)})}
async function twRemove(t){
  if(await osDialog({title:'Remove '+t.name+'?',message:'It goes off this list for good. The town you are in stays as it is.',confirmText:'Remove',danger:true})!==true)return;
  twDo(async()=>{TW.shelf=await twJSON('/api/office/towns/'+encodeURIComponent(t.id),'DELETE');TW.said=t.name+' is removed.'})}
/* A town as a small picture: its own sky, water, ground, houses and landmark. */
function twPic(place){
  const S=islSetOf(place),st=S.house,wall=S.wall||{cottage:'#efe2cd',cube:'#f7f4ee',venetian:'#e0a27f',timber:'#efe3c8',cabin:'#8b5a33',gothic:'#b98c8c'}[st],
    roof=S.roof||{cottage:'#d8644c',cube:'#4f8fd0',venetian:'#b8573c',timber:'#5b4a44',cabin:'#3f5f3a',gothic:'#2f7f86'}[st],leaf=S.leaves||{round:'#5b8f45',olive:'#8a9a5b',cypress:'#3f6b45',pine:'#2f5d3a'}[S.tree],dk=c=>islHex(c,.16);
  const house=(x,y,w,h)=>{const r=st==='cube'?`<path d="M${x+w*.2} ${y-h}a${w*.3} ${w*.3} 0 0 1 ${w*.6} 0z" fill="${roof}"/>`:`<path d="M${x-3} ${y-h}L${x+w/2} ${y-h-(st==='venetian'?6:12)}L${x+w+3} ${y-h}z" fill="${roof}"/>`;
    return `<rect x="${x}" y="${y-h}" width="${w}" height="${h}" fill="${wall}"/><rect x="${x+w*.68}" y="${y-h}" width="${w*.32}" height="${h}" fill="${dk(wall)}"/>${r}<rect x="${x+w*.22}" y="${y-h*.62}" width="4" height="6" fill="#33455c"/>`};
  const tree=(x,y,s)=>S.tree==='pine'?`<path d="M${x-7*s} ${y}L${x} ${y-22*s}L${x+7*s} ${y}z" fill="${leaf}"/>`:S.tree==='cypress'?`<ellipse cx="${x}" cy="${y-10*s}" rx="${3.5*s}" ry="${11*s}" fill="${leaf}"/>`
    :`<path d="M${x} ${y}v-8" stroke="#6b5038" stroke-width="2"/><circle cx="${x}" cy="${y-12*s}" r="${7*s}" fill="${leaf}"/>`;
  const mk={lighthouse:`<path d="M96 40L98 12h8l2 28z" fill="#f6f1e8"/><path d="M97 30h10l.5 6h-11z" fill="#d8644c"/><rect x="99" y="7" width="6" height="5" fill="#ffd36b"/>`,windmill:`<path d="M96 40L98 17h8l2 23z" fill="#f7f4ee"/><path d="M91 9L113 27M113 9L91 27" stroke="#6b4a34" stroke-width="2.4"/>`,
    campanile:`<rect x="98" y="13" width="9" height="27" fill="#b5654e"/><path d="M96 13L102.500 1L109 13z" fill="#5f8f7a"/>`,keep:`<path d="M94 40V13h4v3h3v-3h4v3h3v-3h4v27z" fill="#a9a196"/>`,watchtower:`<path d="M97 40l2-18h8l2 18M98 32h10" stroke="#6f4627" stroke-width="2" fill="none"/><path d="M94 20h18v-7H94z" fill="#8b5a33"/><path d="M92 13L103 4L114 13z" fill="#3f5f3a"/>`,ember:`<path d="M97 40V14h9v26z" fill="${wall}"/><path d="M94 14h15v-3H94z" fill="#e3cabd"/><circle cx="101.500" cy="8" r="3" fill="#ff9a3c"/><path d="M96 6L101.500 -7L107 6z" fill="${roof}"/>`}[S.mark];
  const wallR=S.mark==='keep'&&islSetName(place)==='castle'?`<path d="M22 60q58 18 118 0v7q-60 18-118 0z" fill="#a9a196"/>`:'';
  return `<svg viewBox="0 0 160 72" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><rect width="160" height="84" fill="${S.grand?gvKeys(gvOf(S)).reduce((a,k)=>Math.abs(k[0]-S.own.hour)<Math.abs(a[0]-S.own.hour)?k:a)[2]:'#cfe4f5'}"/><rect y="38" width="160" height="46" fill="${S.shallow}"/><rect y="66" width="160" height="18" fill="${S.deep}" opacity=".55"/>`
    +`<ellipse cx="80" cy="56" rx="70" ry="19" fill="${S.cliff[0]}"/><ellipse cx="80" cy="51" rx="70" ry="18" fill="${S.grass[0]}"/><ellipse cx="80" cy="54" rx="26" ry="7" fill="${S.path[0]}"/>${mk}${tree(26,50,.9)}${tree(135,49,1)}${tree(121,44,.7)}${house(38,50,17,15)}${house(114,57,18,16)}${house(60,46,14,12)}${tree(100,63,.7)}${house(28,61,17,14)}${wallR}</svg>`;
}
function twCard(t){
  const pic=tgE('span','tw-pic');pic.innerHTML=twPic(t.place);      // our own shapes, checked colours, no words
  const what=t.skin?'A look: keeps what you built':t.age+' · '+t.pieces+' pieces',mine=t.from!=='bento';
  return tgE('li','tw-card',[pic,tgE('div','tw-t',[tgE('b','',t.name),t.blurb&&tgE('span','',t.blurb),tgE('small','',(ISL_SETS[t.place.setting]||{}).label+' · '+what+({file:' · from a file',registry:' · from the registry'}[t.from]||''))]),
    tgE('div','tw-acts',[tgE('button','tw-b pri',t.skin?'Wear it':'Open',{type:'button',disabled:TW.busy,'aria-label':(t.skin?'Wear ':'Open ')+t.name,onclick:()=>twUse(t)}),
      !t.skin&&tgE('button','tw-b','Just its look',{type:'button',disabled:TW.busy,title:'Changes how your town looks and keeps what you built','aria-label':'Just the look of '+t.name,onclick:()=>twUse(t,true)}),
      tgE('a','tw-b','Save as a file',{href:'/api/office/towns/'+encodeURIComponent(t.id)+'/file',download:'','aria-label':'Save '+t.name+' as a file'}),
      t.from==='mine'&&tgE('button','tw-b','Publish',{type:'button','aria-label':'Publish '+t.name+' to the registry',onclick:()=>{twClose();regPublishFrom('town',t.id)}}),
      mine&&tgE('button','tw-b','Remove',{type:'button',disabled:TW.busy,'aria-label':'Remove '+t.name,onclick:()=>twRemove(t)})])],{'data-town':t.id});
}
function twTowns(){
  const s=TW.shelf;if(!s)return [tgE('p','tw-mut','Reading the towns…')];
  const mine=s.towns.filter(t=>t.from!=='bento'),pick=tgE('input','',null,{type:'file',accept:'.json,application/json',hidden:true,onchange:e=>twFile(e.target.files[0])});
  const name=tgE('input','tw-name',null,{maxlength:'40',placeholder:'Name this town','aria-label':'A name for this town',onkeydown:e=>{if(e.key==='Enter')twKeep(name.value)}});
  return [tgE('div','tw-keep',[name,tgE('button','tw-b','Keep this one',{type:'button',disabled:TW.busy,onclick:()=>twKeep(name.value)}),tgE('button','tw-b','Keep only its look',{type:'button',disabled:TW.busy,title:'A skin: the place, parts and colours, without what is built',onclick:()=>twKeep(name.value,true)})]),
    tgE('div','tw-keep',[tgE('button','tw-b',[ 'Add a town from a file'],{type:'button',disabled:TW.busy,onclick:()=>pick.click()}),pick,tgE('button','tw-b','Find more in the registry',{type:'button',onclick:()=>{twClose();regTownBrowse()}}),s.undo&&tgE('button','tw-b','Put back the one before',{type:'button',disabled:TW.busy,onclick:twUndo})]),
    ...(mine.length?[tgE('h3','','Yours'),tgE('ul','tw-list',mine.map(twCard))]:[]),tgE('h3','','Ready-made'),tgE('ul','tw-list',s.towns.filter(t=>t.from==='bento').map(twCard)),
    tgE('p','tw-mut','Your people, departments and their houses come along to any of them.')];
}
/* ---------------- how it looks ---------------- */
function twIsl(){return (OFFICE.view.office||{}).island||{}}
function twLook(patch,all){
  const look=all||Object.assign({},twIsl().look,patch);Object.keys(look).forEach(k=>{if(!look[k])delete look[k]});
  twPlace({look});
}
function twPlace(island){twDo(async()=>{twShow(await twJSON('/api/office','PUT',{island}));TW.said='';if(TW.shelf)TW.shelf=await apiJSON('/api/office/towns')})}
function twDescribe(inp){
  const t=inp.value.trim();if(t.length<3){TW.said='Say what it should look like first.';return twPaint()}
  TW.said='Designing it…';
  twDo(async()=>{const d=await twJSON('/api/office/design','POST',{description:t,only:'town'});twShow(d);TW.prev=d.previous&&d.previous.island;TW.said=(d.how==='brain'?'Designed by '+(d.who||'your agent')+'.':d.said)});
}
function twLooks(){
  const isl=twIsl(),k=isl.look||{},t=OFFICE.view.town_look||{parts:{},colors:{}},S=islSetOf(isl),cur=islSetName(isl);
  const own={ground:S.grass[0],path:S.path[0],water:S.shallow,wall:'#efe2cd',roof:'#d8644c',leaves:'#5b8f45'};
  const sel=(label,opts,val,fn)=>{const id='tw-'+label.toLowerCase().replace(/[^a-z]/g,'');return tgE('div','tw-row',[tgE('label','',label,{for:id}),tgE('select','',opts.map(([v,l])=>tgE('option','',l,{value:v,selected:v===val})),{id,disabled:TW.busy,onchange:e=>fn(e.target.value)})])};
  const ask=tgE('input','tw-name',null,{maxlength:'300',placeholder:'a fishing village in our brand colours','aria-label':'Describe the town',onkeydown:e=>{if(e.key==='Enter')twDescribe(ask)}});
  return [tgE('h3','','Describe it'),tgE('div','tw-keep',[ask,tgE('button','tw-b pri','Design it',{type:'button',disabled:TW.busy,onclick:()=>twDescribe(ask)}),TW.prev&&tgE('button','tw-b','Undo',{type:'button',disabled:TW.busy,onclick:()=>{const p=TW.prev;TW.prev=null;twPlace(p)}})]),
    tgE('h3','','Its parts'),sel('Place',Object.keys(OFFICE.view.settings||{}).map(s=>[s,(ISL_SETS[s]||{}).label||s]),cur,v=>twPlace({setting:v})),
    ...[['view','View'],['house','Houses'],['mark','Landmark'],['tree','Trees']].map(([p,l])=>sel(l,[['','As the place has it'],...Object.entries(t.parts[p]||{})],k[p]||'',v=>twLook({[p]:v}))),
    sel('How many trees',(OFFICE.view.trees||['few','some','lots']).map(x=>[x,x[0].toUpperCase()+x.slice(1)]),isl.trees||'some',v=>twPlace({trees:v})),
    tgE('h3','','Its colours'),...Object.entries(t.colors).map(([c,l])=>tgE('div','tw-row',[tgE('label','',l,{for:'tw-c-'+c}),
      k[c]?tgE('button','tw-b','As it was',{type:'button',disabled:TW.busy,'aria-label':l+': the place\'s own colour',onclick:()=>twLook({[c]:''})}):tgE('small','',"the place's own"),
      tgE('input','',null,{type:'color',id:'tw-c-'+c,value:k[c]||own[c]||'#cccccc',disabled:TW.busy,onchange:e=>twLook({[c]:e.target.value.toLowerCase()})})])),
    Object.keys(k).length?tgE('div','tw-keep',[tgE('button','tw-b','All back to the place\'s own look',{type:'button',disabled:TW.busy,onclick:()=>twLook(null,{})})]):null,
    tgE('div','tw-keep',[tgE('button','tw-b','✎ Move and build things',{type:'button',onclick:()=>{twClose();tgEnter('edit')}})])];
}
function twPaint(){
  const e=TW.el;if(!e)return;const old=e.querySelector('.tw-body'),y=old?old.scrollTop:0,a=document.activeElement,held=a&&e.contains(a)?a.id||a.getAttribute('aria-label')||a.textContent:'',typed=[...e.querySelectorAll('.tw-name')].map(i=>i.value)[0]||'',same=e.dataset.tab===TW.tab;
  const tab=(k,l)=>tgE('button','tw-tab'+(TW.tab===k?' on':''),l,{type:'button',role:'tab','aria-selected':String(TW.tab===k),onclick:()=>{TW.tab=k;TW.said='';twPaint()}});
  const body=tgE('div','tw-body',(TW.tab==='look'?twLooks():twTowns()).filter(Boolean),{role:'tabpanel'});
  e.dataset.tab=TW.tab;e.setAttribute('aria-busy',String(TW.busy));
  e.replaceChildren(tgE('header','',[tgE('div','tw-tabs',[tab('towns','Towns'),tab('look','How it looks')],{role:'tablist'}),tgE('button','tw-b ic','✕',{type:'button','aria-label':'Close',onclick:twClose})]),
    tgE('p','tw-said',TW.busy&&!TW.said?'One moment…':TW.said,{'aria-live':'polite',hidden:!(TW.said||TW.busy)}),body);
  if(same){body.scrollTop=y;const i=e.querySelector('.tw-name');if(i&&typed&&!/ is kept\.| is here\./.test(TW.said))i.value=typed}
  if(held){const n=[...e.querySelectorAll('button,select,input,a')].find(x=>(x.id||x.getAttribute('aria-label')||x.textContent)===held&&!x.disabled);(n||e).focus({preventScroll:true})}
}
