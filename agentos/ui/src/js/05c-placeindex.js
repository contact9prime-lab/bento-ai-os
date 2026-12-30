/* ================= every setting, findable by its words =================
   Asked for as "in Bento's chat and search, all the keywords in Bento should be indexed:
   sometimes I want to say remote, or jail … based on the permissions, so an admin can jail
   and others may not". PLACES (05b-places.js) is written by hand and had about forty
   entries; "remote" and "jail" found nothing, though both are switches somebody uses.

   So the index is also BUILT from Settings itself: every tab is drawn once into a detached
   element (setTab with all, as Settings' own search draws them), and each row and card
   becomes a place with its title, the words Settings already searches by (`data-f`), the
   tab and the section (SETSUBS) it lives in. Nothing is written twice, so a new setting is
   findable the day it is added. The drawing's deferred paints are not run (setTimeout is held
   for the call): those fetch lists that a title does not need.

   What an account can't use isn't offered: a card in ADMIN_CARDS, or a place marked `adm`
   in PLACES, is left out for somebody who isn't an admin on a machine with accounts
   (placeAdmin). The server still refuses the change itself; this only keeps the list honest.

   Built once, a few seconds after the page is up (and again after a config change, at most
   every PLACEIDX_TTL), never on a keystroke. `var`: the bundle is one script. */
var PLACEIDX={rows:[],at:0,busy:null};
var PLACEIDX_TTL=10*60*1000;
/* [tab id, a card title or section (a RegExp over "card · section")]: the machine's, an admin's. */
var ADMIN_CARDS=[
  ['system',/^(People|Users|Backup|Snapshots|Put Bento in the cloud|Cloud standby|Encrypt|Machine|Factory reset|Footprint|Light mode|Copies elsewhere|Railway)/i],
  ['network',/^(Network|Set machines up|New machines|Devices without Bento|Discovery|Community|This machine on the network|Remote|Firewall|Cloudflare|Listening for links)/i],
  ['executors',/.*/],
  ['permissions',/^(Folder jail|Sandbox|Ethics library|Ledger repair)/i],
];
function placeAdmin(){
  try{const m=(typeof USERS!=='undefined'&&USERS)?USERS.me:null;return !(m&&m.multiuser&&!m.admin)}catch(e){return true}
}
function placeIsAdmin(tab,card,section){
  const k=(card||'')+' · '+(section||'');
  return ADMIN_CARDS.some(([t,re])=>t===tab&&(re.test(card||'')||re.test(section||'')||re.test(k)));
}
/* Every place this account may go to: the hand-written ones, then the built ones. */
function placesAll(){
  placesIndexSoon();
  const ok=placeAdmin();
  return PLACES.concat(PLACEIDX.rows,typeof connPlaces==='function'?connPlaces():[]).filter(p=>ok||!p.adm);
}
function placesIndexSoon(){
  if(PLACEIDX.busy||Date.now()-PLACEIDX.at<PLACEIDX_TTL)return;
  PLACEIDX.busy=placesIndexBuild().catch(e=>{try{console.warn('place index',e)}catch(x){}})
    .finally(()=>{PLACEIDX.busy=null;PLACEIDX.at=Date.now()});
}
function placeWords(s){
  return String(s||'').toLowerCase().replace(/[^a-z0-9'+&\s-]/g,' ').split(/\s+/).filter(w=>w.length>1);
}
async function placesIndexBuild(){
  if(typeof setTab!=='function'||typeof SETTINGS_TABS==='undefined')return;
  try{if(typeof loadConfig==='function')await loadConfig()}catch(e){}
  if(typeof cfg==='undefined'||!cfg)return;
  const host=document.createElement('div');host.innerHTML='<div id="prefs-main"></div>';
  const keepTab=typeof SETTAB!=='undefined'?SETTAB:'';
  const st=window.setTimeout;
  window.setTimeout=function(){return 0};          // no deferred paints for a drawing nobody sees
  try{setTab(host,true)}catch(e){}finally{window.setTimeout=st;try{SETTAB=keepTab}catch(e){}}
  const main=host.querySelector('#prefs-main');if(!main)return;
  const byLabel={};SETTINGS_TABS.forEach(([id,,label])=>{byLabel[String(label).toLowerCase()]=id});
  const subs=typeof SETSUBS!=='undefined'?SETSUBS:{};
  const rows=[],seen=new Set();
  let tab='',tabLabel='',section='',card='';
  const add=(label,words,el)=>{
    label=String(label||'').replace(/\s+/g,' ').trim();if(!label||label.length>60)return;
    const key=tab+'|'+section+'|'+card+'|'+label;if(seen.has(key))return;seen.add(key);
    const hint='Settings → '+tabLabel+(section&&section!==card?' → '+section:'')+(card&&card!==label?' → '+card:'');
    const t=tab,sub=section,lab=label;
    rows.push({label,app:'settings',hint,tab:t,auto:true,adm:placeIsAdmin(t,card,section),
      words:[...new Set([label.toLowerCase(),card.toLowerCase(),...placeWords(words),...placeWords(label)].filter(Boolean))],
      go:()=>{if(typeof watchNote==='function')watchNote('place',lab);placeSettings(t,sub||undefined)();placeFlash(lab)}});
  };
  const walk=node=>{
    for(const el of node.children){
      if(el.tagName==='H2'){tabLabel=el.textContent.trim();tab=byLabel[tabLabel.toLowerCase()]||'';section='';card='';continue}
      if(!tab){walk(el);continue}
      if(el.classList.contains('pgroup')){
        const h=el.querySelector(':scope > h3');card=h?h.textContent.trim():'';
        const s=(subs[tab]||[]).find(([,start])=>card&&card.toLowerCase().startsWith(String(start).toLowerCase()));
        if(s)section=s[0];
        if(card)add(card,el.getAttribute('data-f'),el);
        el.querySelectorAll('.prow').forEach(r=>{
          const b=r.querySelector('.pl b');if(b)add(b.textContent,r.getAttribute('data-f'),r)});
        continue;
      }
      if(el.children&&el.children.length)walk(el);
    }
  };
  walk(main);
  PLACEIDX.rows=rows;
}
/* Land on the row itself: open its section, scroll to it, and light it for a moment. */
function placeFlash(label){
  let n=0;const find=()=>{
    const pm=document.getElementById('prefs-main');
    const el=pm&&[...pm.querySelectorAll('.prow .pl b, .pgroup > h3')].find(b=>b.textContent.trim()===label);
    if(!el){if(++n<12)window.setTimeout(find,150);return}
    const row=el.closest('.prow')||el.closest('.pgroup');
    if(typeof setSubReveal==='function')setSubReveal(row);
    // scroll the pane, never the page: scrollIntoView moves whatever scrolls above it too
    const a=row.getBoundingClientRect(),b=pm.getBoundingClientRect();
    pm.scrollTop+=a.top-b.top-pm.clientHeight/3;row.classList.add('place-hit');
    window.setTimeout(()=>row.classList.remove('place-hit'),2200);
  };
  window.setTimeout(find,250);
}
/* Built a few seconds after the page is up, so the first search has it. */
if(typeof window!=='undefined')window.setTimeout(()=>{try{placesIndexSoon()}catch(e){}},5000);
