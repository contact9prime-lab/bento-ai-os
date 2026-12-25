/* ================= Themes, on the kit =================
   A theme was a row of four colour squares. It is a small desktop in its own colours now (kThemePic), and picking one is
   tapping it. Making one with your agent, the builder, glass, and a theme as a file are under them. The actions are
   18's. GUI and SUI: this. Phone: the same page. TUI: a theme is drawn by a browser, so there is nothing to pick there. */
var THEMESAY='';
var GLASS_WORDS=[['auto','Automatic','Bento checks this computer and turns glass down only if it can\u2019t keep up.'],['full','Full','Every surface blurs, as the theme meant it.'],
  ['reduced','Less','Only the window you\u2019re in blurs, so the cost stays the same however many are open.'],['off','None','No blur anywhere. Best on a Raspberry Pi.']];
async function renderThemes(body){
  const keep=kKeep(body),old=body.querySelector('[data-themes]'),top=old?old.scrollTop:0;
  await loadThemes();
  const all=Object.entries(allThemes()).map(([k,t])=>({k,t,name:t.label||t.name||k,v:t.v||t.vars||{}})),now=all.find(x=>x.k===CURRENT_THEME)||all[0]||{name:'',t:{},v:{}};
  const say=kInput({value:THEMESAY,placeholder:'A warm evening, with glass windows',label:'What it should feel like',on:v=>{THEMESAY=v},enter:()=>go()}),go=()=>{themeAI(say.value);if(say.value.trim()){kUsed(say);THEMESAY=''}};
  const card=x=>kCard({pic:kThemePic(x.v),title:x.name,sub:(x.t.mode==='light'?'Light':'Dark')+(x.t.custom?' \u00b7 made here':''),label:'Use '+x.name,on:()=>{applyTheme(x.k);refreshApp('themes')},
    foot:[x.k===now.k?kChip('In use','ok'):null,x.t.custom?kInLink('Remove',()=>themeDel(x.k)):null].filter(Boolean)});
  const paste=kInput({rows:5,placeholder:'{ "name": "My theme", \u2026 }',label:'The theme\u2019s text'});
  const root=kRoot(kPage({},
    kHead({pic:kThemePic(now.v),say:true,eyebrow:'Themes',title:'You\u2019re using '+now.name+'.',sub:'A theme changes the colours, the type, the windows and the dock. It\u2019s yours, on every screen you sign in to.',
      actions:[kBtn('Build your own',themeBuilder,{kind:'primary',icon:'k_edit'})]}),
    kSec({title:'Pick one'},kGrid(230,all.map(card))),
    kSec({title:'Describe one',sub:agentName()+' designs it and puts it on.'},kCard({},kField('What it should feel like',say),kBar({end:true},kBtn('Design it',go,{icon:'sparkles'})))),
    kSec({title:'Glass',sub:(GLASS_WORDS.find(g=>g[0]===GLASS.pref)||GLASS_WORDS[0])[2]+(GLASS.pref==='auto'&&glassLevel()!=='full'?' It\u2019s turned down here now.':'')},
      kSeg(GLASS_WORDS.map(([value,label])=>({value,label})),GLASS.pref,v=>{setGlass(v);refreshApp('themes')})),
    kFold('A theme as a file',{},kText('Save the one you\u2019re using, or paste one somebody sent you.'),kBar({},kBtn('Save '+now.name,themeExport,{size:'sm'})),paste,kBar({end:true},kBtn('Use it',async()=>{if(!paste.value.trim())return paste.focus();await themeImport(paste.value)})))));
  root.dataset.themes='1';body.replaceChildren(root);root.scrollTop=top;if(keep)keep(body);
}
