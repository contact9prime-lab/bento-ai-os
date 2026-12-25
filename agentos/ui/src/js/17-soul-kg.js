/* ================= Profile, Soul: who your agent is, set to be read =================
   A soul is a page somebody wrote, so it opens as one (kDoc), with its own first sentence as the title, and
   Edit opens the text itself. A Zero's mind is on its hub (zeromind.py): on the Zero this page says where; on
   the hub, "Whose soul" picks this machine's or one of its Zeros', each kept in that Zero's section.
   Faces. GUI and SUI: this tab. TUI: `soul.md` in Bento's home, in any editor. */
var SOUL_ZERO='',SOULED={on:false,text:''};
function mindKeptOn(d){return kNote('Kept on '+d.kept_on+', in this machine\u2019s own section'+(d.section?' ('+d.section+')':'')+'.')}
/* its name (the first heading), its first paragraph when that is short enough to stand as a title, and the rest */
function soulParts(text){
  let t=String(text||'').trim(),name='',first='';
  const h=t.match(/^#\s+(.+)\n*/);if(h){name=h[1].trim();t=t.slice(h[0].length).trim()}
  const p=t.match(/^([^#\-*>|`\n][^\n]*(?:\n[^#\-*>|`\n][^\n]*)*)/);
  if(p&&p[1].length<=170&&!/[*_`\[\]]/.test(p[1])){first=p[1].replace(/\s+/g,' ').trim();t=t.slice(p[0].length).trim()}
  return {name,first,rest:t};
}
async function renderSoul(body){
  let d;
  try{d=await apiJSON('/api/soul'+(SOUL_ZERO?'?zero='+encodeURIComponent(SOUL_ZERO):''))}
  catch(e){if(SOUL_ZERO){SOUL_ZERO='';toast('That Zero\u2019s soul isn\u2019t kept here any more.',{kind:'warn'});return renderSoul(body)}return profileFail(body,e,'The soul couldn\u2019t be read')}
  if(PROFILE_TAB!=='soul')return;
  const zeros=d.zeros||[],name=SOUL_ZERO||agentName(),s=soulParts(d.content);let pick=null;
  if(zeros.length){
    pick=kSelect([{value:'',label:agentName()+', on this machine'}].concat(zeros.map(z=>({value:z,label:'Zero · '+z}))),SOUL_ZERO,v=>{SOUL_ZERO=v;SOULED.on=false;refreshApp('profile')});
    pick.id='soul-who';pick.setAttribute('aria-label','Whose soul');
  }
  const note=d.kept_on?mindKeptOn(d):null;
  if(SOULED.on){
    const t=kInput({rows:24,value:SOULED.text,label:'The soul of '+name,on:v=>{SOULED.text=v}});t.spellcheck=false;
    return profilePage(body,note,kHead({title:'Say who '+name+' is.',sub:'Write to it as you would to a person. A line starting with # is a heading, one with - is a point.',
      actions:[kBtn('Cancel',()=>{SOULED.on=false;refreshApp('profile')}),kBtn('Save',soulSave,{kind:'primary'})]}),t);
  }
  const edit=kBtn('Edit',()=>{SOULED={on:true,text:d.content};refreshApp('profile');setTimeout(()=>{const t=document.querySelector('[data-profile=soul] textarea');if(t){t.focus();t.setSelectionRange(0,0);t.scrollTop=0}},400)},{icon:'k_edit'});
  const face=AVATARS.off||SOUL_ZERO?null:kFigures([{src:avatarSrc('@agent',{crop:''}),name}]);
  const head=kHead({pic:face,eyebrow:'Who '+name+' is',title:s.first||s.name||name,say:!!s.first,sub:'It reads this before every chat. It may ask to change a line, and nothing changes until you say yes.',actions:[edit]});
  const doc=s.rest?kDoc(s.rest):kText('That is all it says so far.'),parts=s.rest?kDocParts(doc):null;
  profilePage(body,note,pick?kBar({},pick):null,head,parts?kAside(kStack(doc),parts,300):doc);
}
async function soulSave(){
  try{await apiJSON('/api/soul',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({content:SOULED.text,...(SOUL_ZERO?{zero:SOUL_ZERO}:{})})})}
  catch(e){return toast(e.message||'That couldn\u2019t be saved.',{kind:'err'})}
  toast('\u2713 Saved');SOULED.on=false;refreshApp('profile');
}
