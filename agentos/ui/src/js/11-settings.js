/* ================= settings app ================= */
/* ---- preference primitives: every row is label+description left, control right ---- */
function pGroup(title,rows,o){
  o=o||{};
  return `<div class="pgroup${o.danger?' danger':''}${o.cls?' '+o.cls:''}${o.fold?' pfold':''}${o.fold&&o.open?' open':''}"${o.id?` id="${o.id}"`:''} data-f="${esc(o.f||title)}">
    ${title?`<h3>${esc(title)}</h3>`:''}${o.hint?`<div class="ghint">${o.hint}</div>`:''}
    ${rows.join('')}</div>`;
}
function pRow(label,control,o){
  o=o||{};
  const [d,m]=o.more!=null?[o.desc||'',o.more]:pSplit(o.desc);
  return `<div class="prow${o.stack?' stack':''}${o.danger?' danger':''}${o.cls?' '+o.cls:''}" data-f="${esc(o.f||label)} ${esc(pPlain(m))}">
    <div class="pl"><b>${esc(label)}</b>${m?pInfo(m):''}${d?`<small>${d}</small>`:''}</div>
    <div class="pc">${control}</div></div>`;
}
/* Settings text is a line or two under the label, and the rest behind an ⓘ that
   shows it on hover, focus or tap. Everything on this page is worth knowing, and
   nothing on it should be a wall somebody has to read to find a switch.
   `desc` is the line, `more` the rest; a desc written as one long paragraph is
   split at its first sentence, so no row ever shows a wall again. `pTidy` does the
   same for the group hints and leads, which are written inline all over the panes. */
var PTIP_AT=140;                     // visible characters a line may run to before it splits
function pPlain(html){return String(html||'').replace(/<[^>]*>/g,'').replace(/&nbsp;/g,' ').replace(/&amp;/g,'&')
  .replace(/&lt;/g,'<').replace(/&gt;/g,'>').replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/\s+/g,' ').trim()}
function pInfo(text){
  const t=pPlain(text);if(!t)return '';
  return `<button type="button" class="pinfo" data-tip="${esc(t)}" aria-label="${esc(t)}">i</button>`;
}
/* [the first sentence, the rest] — split only where no tag is open, so a <b> or a
   <code> is never cut in half, and only past the first 30 visible characters. */
function pSplit(html){
  html=String(html||'');
  if(pPlain(html).length<=PTIP_AT)return [html,''];
  const open=[];let vis=0;
  for(let i=0;i<html.length;i++){
    const c=html[i];
    if(c==='<'){const j=html.indexOf('>',i);if(j<0)break;
      const tag=html.slice(i+1,j);
      if(tag[0]==='/')open.pop();else if(!/\/$/.test(tag)&&!/^(br|img|input|hr|wbr)\b/i.test(tag))open.push(tag);
      i=j;continue}
    vis++;
    if(!open.length&&vis>=30&&/[.?!]/.test(c)&&/\s/.test(html[i+1]||'')&&!/\b(e\.g|i\.e|etc|vs)$/i.test(html.slice(Math.max(0,i-4),i)))
      return [html.slice(0,i+1),html.slice(i+2).trim()];
  }
  return [html,''];
}
function pTidy(root){
  (root||document).querySelectorAll('.ghint,.lead,.pl>small').forEach(el=>{
    if(el.dataset.tidy)return;el.dataset.tidy='1';
    if(el.querySelector('button,a,input,select,textarea,label,.pinfo'))return;   // a control inside stays where it is
    const [a,b]=pSplit(el.innerHTML);if(!b)return;
    if(el.matches('.pl>small')){el.innerHTML=a;const lb=el.parentNode.querySelector(':scope>b');
      if(lb&&!el.parentNode.querySelector(':scope>.pinfo'))lb.insertAdjacentHTML('afterend',pInfo(b))}
    else el.innerHTML=a+' '+pInfo(b);
  });
}
/* One tip for the whole page, placed by hand so it never runs off a 390px screen.
   Hover and focus show it; a tap on a touch screen toggles it (a finger has no hover). */
function pTipShow(btn){
  let t=document.getElementById('pinfo-tip');
  if(!t){t=document.createElement('div');t.id='pinfo-tip';t.setAttribute('role','tooltip');document.body.appendChild(t)}
  t.textContent=btn.dataset.tip||'';t.hidden=false;t.dataset.for='1';PTIP.btn=btn;
  const r=btn.getBoundingClientRect(),w=Math.min(320,innerWidth-24);t.style.maxWidth=w+'px';
  const tw=t.offsetWidth,th=t.offsetHeight;
  let x=Math.max(12,Math.min(r.left+r.width/2-tw/2,innerWidth-tw-12));
  let y=r.bottom+8;if(y+th>innerHeight-8)y=Math.max(8,r.top-th-8);
  t.style.left=x+'px';t.style.top=y+'px';
}
/* A switch that can't be moved here says why when it is pressed. Its reason was a hover title, so on a
   touch screen, or to anybody who simply clicked, it did nothing at all. */
document.addEventListener('click',e=>{const l=e.target.closest&&e.target.closest('label.psw'),i=l&&l.querySelector('input:disabled');
  if(i&&i.title)toast(i.title,{kind:'info'})});
function pTipHide(){const t=document.getElementById('pinfo-tip');if(t)t.hidden=true;PTIP.btn=null;PTIP.held=false}
var PTIP={btn:null,bound:false};
function pTipBind(){
  if(PTIP.bound)return;PTIP.bound=true;
  document.addEventListener('pointerover',e=>{const b=e.target.closest&&e.target.closest('.pinfo');if(b&&e.pointerType!=='touch')pTipShow(b)});
  document.addEventListener('pointerout',e=>{const b=e.target.closest&&e.target.closest('.pinfo');if(b&&e.pointerType!=='touch'&&!PTIP.held&&document.activeElement!==b)pTipHide()});
  document.addEventListener('focusin',e=>{if(e.target.classList&&e.target.classList.contains('pinfo'))pTipShow(e.target)});
  document.addEventListener('focusout',e=>{if(e.target.classList&&e.target.classList.contains('pinfo'))pTipHide()});
  document.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('.pinfo');
    if(b){e.preventDefault();e.stopPropagation();if(PTIP.btn===b&&PTIP.held)pTipHide();else{pTipShow(b);PTIP.held=true}return}      // a press keeps it open; the next closes it
    if(PTIP.btn)pTipHide()},true);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&PTIP.btn)pTipHide()});
  addEventListener('scroll',()=>{if(PTIP.btn)pTipHide()},true);
}
const pSwitch=(id,on)=>`<label class="psw"><input type="checkbox" id="${id}" ${on?'checked':''}><i></i></label>`;
/* A stored secret is never put back into an input: it shows as a locked chip
   with the last four characters, and "Replace" swaps in an empty field. That
   way nothing can echo the mask back to the server, and a shoulder-surfer sees
   nothing useful. */
/* A key box the browser must not take for a login form. Reported as "a saved username keeps coming
   back in the top right corner": a type=password field made Chrome see a sign-in page,
   and it filled the saved username into the text box before it, which is Settings' own
   search box, again on every repaint. So a key is a TEXT field drawn as dots
   (-webkit-text-security, where the engine has it) with the password managers' opt-outs;
   an engine without it keeps type=password, told it is a new password so nothing is
   filled. `secretField` is used by every key box in Settings and Voice. */
function secretField(id,ph,cls){
  const dots=typeof CSS!=='undefined'&&CSS.supports&&CSS.supports('-webkit-text-security','disc');
  return `<input ${dots?'type="text" class="secret-in'+(cls?' '+cls:'')+'"':'type="password"'+(cls?' class="'+cls+'"':'')} id="${id}" placeholder="${esc(ph||'')}"`
    +` autocomplete="new-password" autocorrect="off" autocapitalize="off" spellcheck="false" data-1p-ignore data-lpignore="true" data-form-type="other">`;
}
function pSecret(id,hasKey,masked,ph){
  if(!hasKey)return secretField(id,ph);
  return `<span class="psecret" id="${id}-wrap"><i>saved</i><code>${esc(masked||'••••')}</code>
    <button class="endbtn" onclick="pSecretReplace('${jsq(id)}')">Replace</button></span>`;
}
function pSecretReplace(id){
  const w=document.getElementById(id+'-wrap');if(!w)return;
  w.outerHTML=secretField(id,'new key…');
  const el=document.getElementById(id);if(el)el.focus();
}
const pText=(id,val,ph,type)=>`<input type="${type||'text'}" id="${id}" value="${esc(val==null?'':val)}" placeholder="${esc(ph||'')}">`;
const pSelect=(id,opts,cur)=>`<select id="${id}">${opts.map(([v,l])=>
  `<option value="${esc(v)}" ${String(v)===String(cur)?'selected':''}>${esc(l)}</option>`).join('')}</select>`;

// [id, glyph, label, icon]: the glyph is the standard desktop's, the icon
// (00d-icons.js) is what the immersive look shows in its coloured tile
const SETTINGS_TABS=[
  ['ai','✦','AI providers','sparkles'],
  ['agent','◈','Agents','agent'],
  ['companies','▦','Companies','bag'],
  ['executors','⇥','Executors','executors'],
  ['permissions','⛨','Permissions','shield'],
  ['channels','◇','Channels','channels'],
  ['accounts','✉','Accounts','accounts'],
  ['network','⌖','Network & Teams','wifi'],
  ['look','◧','Appearance','look'],
  ['voice','◉','Voice','voice'],
  ['keys','⌘','Shortcuts','keys'],
  ['locale','◐','Locale','locale'],
  ['system','⚙','System','system'],
];
/* thirteen names in one list is a list nobody reads: three short ones, by what they're about */
var SETTINGS_GROUPS={ai:'Your agents',channels:'Connections',look:'This computer'};
/* Team & Communications was merged into Network & Teams (2026-10): an old stored tab or link
   lands there. */
var SETTAB_ALIAS={team:'network'};
let SETTAB=(t=>SETTAB_ALIAS[t]||t)(localStorage.getItem('settab')||'ai');

async function renderSettings(body){
  // A redraw of the window (an agent saved, a theme picked, a company opened) must not throw
  // the person back to the top of the tab they were working in (setKeepTake, 11l-setsubs.js)
  const keep=typeof setKeepTake==='function'?setKeepTake(body):null;
  await loadConfig();
  if(zeroTabHidden(SETTAB))SETTAB='agent';   // a Zero has no AI providers or channels of its own
  body.innerHTML=`<div class="pshell">
      <div class="phead"><span class="set-saved" id="set-saved" role="status" aria-live="polite"></span><span class="sp"></span>
        <span class="psearch">${SVG_SEARCH}<input id="set-q" type="search" name="settings-find" placeholder="Find a setting…" autocomplete="off" data-1p-ignore data-lpignore="true" data-form-type="other"></span>
      </div>
      <div class="prefs">
        <div class="prefs-side">${SETTINGS_TABS.filter(([id])=>!zeroTabHidden(id)).map(([id,ic,label,ico])=>
          `${SETTINGS_GROUPS[id]?`<span class="pgrp">${SETTINGS_GROUPS[id]}</span>`:''}<button data-t="${id}" class="${SETTAB===id?'on':''}${label.length>16?' lng':''}"><span class="psi"><i>${ic}</i>${uiIcon(ico,14)}</span><span class="pst">${esc(label)}</span></button>`).join('')}</div>
        <div class="prefs-main" id="prefs-main"></div>
      </div>
    </div>`;
  body.querySelectorAll('.prefs-side button').forEach(b=>b.onclick=()=>{
    SETTAB=b.dataset.t;localStorage.setItem('settab',SETTAB);
    if(typeof watchNote==='function')watchNote('view','settings',SETTAB);
    body.querySelectorAll('.prefs-side button').forEach(x=>x.classList.toggle('on',x===b));
    setTab(body);
  });
  // search spans every category, so nothing hides behind a tab
  const q=body.querySelector('#set-q');
  let t;q.oninput=()=>{clearTimeout(t);t=setTimeout(()=>{
    const v=q.value.trim();
    if(v){setTab(body,true);const pm=body.querySelector('#prefs-main');pm.dataset.q=v;listFilter(pm,v);setSearchGroups(pm,v);setSearchTidy(pm,v);pm.scrollTop=0}
    else setTab(body);
  },140)};
  // every pane is painted in pieces (a provider list arrives later than the page),
  // so the tidy runs on whatever lands in the pane, not once after the first paint
  pTipBind();
  const pm=body.querySelector('#prefs-main');
  pm.addEventListener('change',e=>{
    // switching a folded card on opens the fields under it (a provider's key and models)
    const g=e.target&&e.target.closest&&e.target.closest('.pfold');
    if(g&&e.target.checked&&e.target.closest('.phead-row'))g.classList.add('open');
    setAutoSave(e);
  });
  if(typeof MutationObserver!=='undefined'){let q=0;
    new MutationObserver(()=>{if(q)return;q=1;queueMicrotask(()=>{q=0;pTidy(pm);
      // a card that arrives late is searched too, or it lands on top of the answer
      if(pm.classList.contains('searching')&&pm.dataset.q){listFilter(pm,pm.dataset.q);setSearchGroups(pm,pm.dataset.q);setSearchTidy(pm,pm.dataset.q)}
      if(typeof setSubsApply==='function')setSubsApply(pm);
      if(typeof setKeepHold==='function')setKeepHold(pm)})}).observe(pm,{childList:true,subtree:true})}
  if(typeof setKeepWatch==='function')setKeepWatch(pm);
  setTab(body);
  if(keep&&typeof setKeepGive==='function')setKeepGive(body,keep);
}
/* listFilter hides each [data-f] on its own words, and a card is one of them: a search
   for "api key" hid every provider card, because the card's words are its name while
   the matching row was inside it. So a card with a matching row stays, and a card that
   matches by its own words shows all of its rows. */
function setSearchGroups(pm,v){
  const q=String(v||'').toLowerCase();
  pm.querySelectorAll('.pgroup').forEach(g=>{
    const own=(g.getAttribute('data-f')||'').toLowerCase().includes(q);
    const rows=[...g.querySelectorAll('[data-f]')];
    if(own)rows.forEach(r=>r.style.display='');
    else if(rows.some(r=>r.style.display!=='none'))g.style.display='';
  });
}
/* What a search shows: the places it means first, as doors (the same index the prompt bar reads, so "dark" finds
   the theme), then only the cards with a match in them. Searching "theme" used to open on AI providers, with the
   answer five screens down and nothing said when there wasn't one. */
function setSearchTidy(pm,v){
  const q=String(v||'').trim();
  const shown=el=>el.style.display!=='none'&&(el.matches('[data-f]')||[...el.querySelectorAll('[data-f]')].some(x=>x.style.display!=='none'&&!x.closest('[data-f][style*="none"]')));
  let any=false,head=[];
  [...pm.children].forEach(el=>{
    if(el.id==='set-found')return;
    if(/^H[1-3]$/.test(el.tagName)||el.matches('p,.lead')){
      if(el.tagName==='H2')head=[];
      head.push(el);el.hidden=true;return}
    const on=shown(el);el.hidden=!on;
    if(on){any=true;head.forEach(h=>h.hidden=false);head=[]}
  });
  let box=pm.querySelector('#set-found');
  if(box&&box.dataset.q===q&&!!box.dataset.any===any)return;
  if(!box){box=document.createElement('div');box.id='set-found';pm.prepend(box)}
  box.dataset.q=q;box.dataset.any=any?'1':'';
  const seen=new Set(),hits=(typeof placesFind==='function'?placesFind(q,12):[]).filter(p=>{const k=p.label+p.hint;return !seen.has(k)&&seen.add(k)})
    .sort((a,b)=>(b.app==='settings')-(a.app==='settings')).slice(0,6);
  const kids=[];
  if(hits.length){
    const g=document.createElement('div');g.className='pgroup';
    hits.forEach(p=>{const b=document.createElement('button');b.type='button';b.className='set-hit';
      const t=document.createElement('b'),s=document.createElement('small');t.textContent=p.label;s.textContent=p.hint||'';b.append(t,s);
      b.onclick=()=>p.go();g.append(b)});
    kids.push(g);
  }else if(!any){
    const n=document.createElement('p');n.className='mut set-none';n.textContent=`Nothing in Settings matches “${q}”. Try another word, or ask ${agentName()} for it in Chat.`;kids.push(n);
  }
  box.replaceChildren(...kids);
}
function setTab(body,all){
  const main=(body||document).querySelector('#prefs-main');if(!main)return;
  // the same tab drawn again keeps its place; another tab starts at its top (11l-setsubs.js)
  const again=!all&&main.dataset.tab===SETTAB&&!main.classList.contains('searching');
  if(typeof setKeepSame==='function')setKeepSame(main,again);
  const p=cfg.providers;
  const P=[];
  const want=id=>(all||SETTAB===id)&&!zeroTabHidden(id);
  if(zeroFace())P.push(zeroSettingsNote());
  if(want('ai')){
    /* AI providers is the list of BRAINS this machine has: which are switched on and
       each one's own settings. WHO thinks with which is decided on the agent (Agents →
       Lead agent for the lead's brain and its backups, Agents → Models for the rest):
       asked for as "the AI providers section should show the providers that are
       activated and settings for each; Answering should move to Agents → Lead agent". */
    P.push(`<h2>AI providers</h2><p class="lead">The AI services and apps Bento can think with. Which agent uses which is in <a href="#" onclick="settingsGo('agent');return false">Agents</a>. ${pInfo('Cloud providers with a key, models running on this machine, other AI agents installed here like Claude Code, Antigravity CLI or Codex, and the services that make pictures and speech.')}</p>`);
    P.push(`<div class="pgroup" data-f="in use active providers switched on enabled which brains"><h3>In use</h3><div class="ghint">Everything switched on here, and who uses it.</div><div id="s-active" class="act-list"><p class="mut">…</p></div></div>`);
    setTimeout(paintActiveProviders,0);
    P.push(`<h3 class="pgh">Model providers</h3>`);
    P.push(pGroup('Local',[
      pRow('Ollama base URL',pText('s-ollama-url',p.ollama.base_url,'http://localhost:11434'),
        {desc:'Models running on this machine. Private and free.',f:'ollama local base url'}),
    ],{f:'ollama local'}));
    /* A provider you have not switched on is one line: its name, what it is, and the
       switch. The key and the model list open under it when you switch it on, so the
       page lists what you can add before it lists the fields you have not filled. */
    const prov=(key,name,idOn,idKey,idModels,ph,desc,obj)=>pGroup('',[
      pRow(name,pSwitch(idOn,obj&&obj.enabled),{desc,f:key+' '+name+' enable',cls:'phead-row'}),
      pRow('API key',pSecret(idKey,obj&&obj._has_key,(obj&&obj.api_key)||'',ph),
        {cls:'pmore',f:key+' api key',desc:(obj&&obj._has_key)?'Saved on this machine and never shown again.':'Paste it once. It stays hidden after that.'}),
      pRow('Models',pText(idModels,((obj&&obj.models)||[]).join(', '),'comma-separated'),{cls:'pmore',stack:true,f:key+' models'}),
    ],{f:key+' '+name,fold:true,open:!!(obj&&(obj.enabled||obj._has_key))});
    P.push(prov('anthropic','Anthropic','s-ant-on','s-ant-key','s-ant-models','sk-ant-…','Claude models.',p.anthropic));
    P.push(prov('openai','OpenAI','s-oai-on','s-oai-key','s-oai-models','sk-…','GPT models.',p.openai));
    P.push(prov('openrouter','OpenRouter','s-or-on','s-or-key','s-or-models','sk-or-…','One key, hundreds of models.',p.openrouter));
    P.push(prov('google','Google (Gemini)','s-goo-on','s-goo-key','s-goo-models','AIza…','Gemini chat and images. Get a free key at aistudio.google.com.',p.google||{}));
    P.push(prov('groq','Groq','s-groq-on','s-groq-key','s-groq-models','gsk_…','Fast open models. A free key, no card, at console.groq.com.',p.groq||{}));
    P.push(pGroup('',[
      pRow('Custom server',pSwitch('s-cus-on',p.custom.enabled),{desc:'Anything that speaks the OpenAI API, like LM Studio, vLLM or Groq.',f:'custom enable',cls:'phead-row'}),
      pRow('Base URL',pText('s-cus-url',p.custom.base_url||'','http://localhost:1234/v1'),{cls:'pmore',f:'custom base url'}),
      pRow('API key',pSecret('s-cus-key',p.custom._has_key,p.custom.api_key||'','optional'),{cls:'pmore',f:'custom key'}),
      pRow('Models',pText('s-cus-models',(p.custom.models||[]).join(', '),'comma-separated'),{cls:'pmore',stack:true,f:'custom models'}),
    ],{f:'custom openai compatible endpoint lm studio',fold:true,open:!!(p.custom.enabled||p.custom.base_url)}));
    /* Other AI agents installed on this machine are BRAINS too — Claude Code thinks
       with its own model and can answer a turn or run a mission through the bridge.
       They lived under "Executors" when that word meant "who runs the turn"; it now
       means an agent's hands (Settings → Executors), so they are listed here with the
       rest of the brains. The code still calls them executors (agentos/executors.py):
       renaming the identifier would cost every install its saved engine for a word
       nobody sees. */
    P.push(`<div class="pgroup" data-f="models on this computer ollama local model manager download pull remove gpu memory"><h3>Models on this computer</h3><div class="ghint">Private and free. They run here, so nothing you say leaves.</div><div id="s-local-models" class="s-inset"><p class="mut" style="padding:4px 16px 14px">Looking…</p></div></div>`);
    setTimeout(localModels,0);
    P.push(`<h3 class="pgh">AI agents installed here</h3><p class="mut" style="margin:0 0 8px">Switch on the ones your agents may think with. ${pInfo('Bento keeps control of the desktop and permissions. An installed agent only reaches the folder you choose. One that is off is never used, not even as a backup.')}</p>`);
    P.push(`<div id="exec-use" class="pgroup" data-f="installed agents on off use claude code antigravity cli agy codex hermes openclaw switch"><h3>Use them</h3><p class="mut">checking…</p></div>`);
    P.push(`<div id="exec-list" class="pgroup chan" data-f="executors claude code hermes openclaw installed agents brain"><h3>Claude Code</h3><p class="mut">checking…</p></div>`);
    P.push(`<div id="exec-offers"></div>`);
    P.push(`<div id="ocp-list" class="pgroup chan" data-f="openclaw plugins extensions clawhub"><h3>OpenClaw plugins</h3><p class="mut">checking…</p></div>`);
    setTimeout(renderExecutors,0);
    setTimeout(renderOcPlugins,0);
    P.push(pGroup('Image generation',[
      pRow('Provider',pSelect('s-img-prov',[['auto','auto'],['google','google'],['openai','openai'],['pollinations','pollinations']],(cfg.image&&cfg.image.provider)||'auto'),
        {desc:'Auto tries Google, then OpenAI, then the free pollinations.ai.',f:'image provider'}),
      pRow('Model',pText('s-img-model',(cfg.image&&cfg.image.model)||'','the provider’s default'),{f:'image model'}),
    ],{f:'image generation wallpaper'}));
    /* Video (agentos/videogen.py): Google's Gemini Omni Flash is the one video API left, so the
       section says what is gone and what each clip costs before anyone asks for one. The tool
       (generate_video) asks the person each time with the cost on the card. */
    {const v=cfg.video||{},gk=!!(p.google&&(p.google._has_key||p.google.api_key)),res=v.resolution||'720p';
     const price={'360p':0.023,'720p':0.07,'1080p':0.104,'4k':0.209}[res]||0.07;
     P.push(pGroup('Video',[
      pRow('Provider',pSelect('s-vid-prov',[['auto','Google (Gemini Omni Flash)'],['off','Off']],v.provider==='off'?'off':'auto'),
        {desc:gk?'Short clips from a description, 3 to 15 seconds.':'Needs a Google key: add it under Providers.',
         more:'OpenAI shut down Sora on 24 September 2026, and Google replaced Veo in the Gemini API with Gemini Omni Flash on 22 October 2026. Your agent asks you before each video.',
         f:'video generation provider google gemini omni flash veo sora'}),
      pRow('Quality',pSelect('s-vid-res',[['360p','360p'],['720p','720p'],['1080p','1080p'],['4k','4K']],res),
        {desc:`About $${(price*8).toFixed(2)} for an 8-second clip at this quality.`,
         more:'Google bills video per second and has no free tier: $0.023 a second at 360p, $0.07 at 720p, $0.104 at 1080p, $0.209 at 4K (checked 17 November 2026). Each clip is recorded in Usage.',
         f:'video resolution quality cost price per second'}),
      pRow('Model',pText('s-vid-model',v.model||'','gemini-omni-1.2-flash'),{f:'video model'}),
    ],{f:'video generation clips movie'}));}
    /* The engine that speaks (agentos/speech.py, 11f-speech.js): which service and its
       key live here with the other providers; how replies are read aloud (on or off,
       speed, each agent's voice) stays in Voice. */
    P.push(pGroup('Voice',[
      pRow('Voice engine','<div id="v-engine-box" class="sp-box mut">loading…</div>',
        {stack:true,desc:'This browser, this computer, or ElevenLabs, OpenAI or Google Cloud.',
         more:'The cloud voices sound more natural and cost money per character. Your keys stay on this computer, and every line is kept so a replay costs nothing. The same key lets a kiosk hear you.',
         f:'voice engine tts elevenlabs openai google cloud text to speech system say piper espeak natural voices key'}),
      pRow('How replies are read','<button class="endbtn" onclick="settingsGo(\'voice\')">Open Voice</button>',
        {desc:'Speaking aloud, speed, and each agent’s voice.',f:'voice speak aloud rate'}),
    ],{f:'voice speech engine tts'}));
  }
  if(want('executors')){
    /* Executors are HANDS (agentos/hands.py): what an agent can reach — which tools,
       which folders and whether it may write there, which web addresses, which MCP
       servers. A profile is a CEILING the gate checks before any permission (policy
       step 2a, rule "reach"); what an agent is ALLOWED inside it is still its grants.
       11e-hands.js draws the editor. TUI: `bento hands`, `bento agents hands`. SUI:
       this page — nothing native, nothing touching the compositor. */
    P.push(`<h2>Executors</h2><p class="lead">An executor is what an agent can reach. Pick one for each agent in <a href="#" onclick="settingsGo('agent');return false">Agents</a>. ${pInfo('It covers tools, folders (read-only or read-write), web addresses and MCP servers. An agent still needs permission to act, and every step is logged.')}</p>`);
    const own=()=>P.push(pGroup('The machine\u2019s own limit',[
      pRow('Folder jail',pSwitch('s-sb-on',cfg.sandbox&&cfg.sandbox.enabled),
        {desc:'Runs commands and the Terminal inside a sandbox.',
         more:'Everything outside the folder is read-only and other people\u2019s home files are hidden. A shell can reach whatever this jail allows, even past an executor\u2019s folders.',f:'sandbox jail bubblewrap shell'}),
      ...((typeof PLATFORM!=='undefined'&&PLATFORM&&PLATFORM.jail&&PLATFORM.jail.words)
        ?[pRow('Not working here yet',`<button class="endbtn" onclick="installComponent('sandbox')">Mend it</button>`,{desc:'Commands aren\u2019t boxed in, so each one asks you first. One small program mends it.',
           more:PLATFORM.jail.words,f:'sandbox jail bubblewrap missing not working'})]:[]),
      pRow('Folder',pText('s-sb-root',(cfg.sandbox&&cfg.sandbox.root)||cfg.workspace),{f:'sandbox root folder'}),
      pRow('Shared folders','<button class="endbtn" onclick="openApp(\'users\')">Open Users</button>',
        {desc:'Extra folders the agent and the Terminal can use, shared with chosen accounts.',
         more:'Each one is read-only or read-write. Manage them in Users, or with bento folders in a terminal.',f:'sandbox safe shared folders ro rw users data access'}),
    ],{f:'sandbox security jail'}));
    // when it isn't working it comes first: a finding that says so sends people here to mend it
    const mend=typeof PLATFORM!=='undefined'&&PLATFORM&&PLATFORM.jail&&PLATFORM.jail.words;
    if(mend)own();
    P.push(`<div id="hands-list" data-f="executors hands profile tools folders web mcp reach default read-only"><p class="mut">loading…</p></div>`);
    setTimeout(renderHands,0);
    if(!mend)own();
  }
  if(want('channels')){
    P.push(`<h2>Channels</h2><p class="lead">Every way you can reach this agent, and who can use each one. ${pInfo('They all share the same agent, memory and tools. What changes is who can speak through each one and how much it’s trusted.')}</p>`);
    P.push(`<div id="chan-list" data-f="channels notifications push phone lock screen alert telegram whatsapp api remote tui sui gui scheduled messaging permissions"><p class="mut">checking…</p></div>`);
    setTimeout(renderChannels,0);   // live state, not part of cfg
  }
  if(want('accounts')){
    P.push(`<h2>Accounts</h2><p class="lead">The mailbox and calendar your agent reads for you, and the GitHub account it pushes to. ${pInfo('Sign in with Google or Microsoft, or use an app password for anything else. Passwords are kept in the vault, and every read is logged.')}</p>`);
    P.push(`<div id="acct-list" data-f="accounts mail calendar sign in google microsoft oauth imap caldav ics gmail outlook icloud fastmail app password vault mcp"><p class="mut">checking…</p></div>`);
    setTimeout(renderAccounts,0);
    P.push(`<div id="site-list" data-f="websites browser signed in instagram linkedin portal login"><p class="mut">checking…</p></div>`);
    setTimeout(renderSites,0);
    P.push(`<div id="seal-card" data-f="secrets sealed vault password recovery code encrypted"></div>`);
    setTimeout(renderSeal,0);
    P.push(pGroup('GitHub',[
      pRow('Personal access token',pSecret('s-gh-token',cfg.github&&cfg.github._has_token,(cfg.github&&cfg.github.token)||'','github_pat_… / ghp_…'),
        {desc:(cfg.github&&cfg.github._has_token)?'A token is saved. Fine-grained tokens work best.':'Lets the agent create repos and push what it builds.',
         more:(cfg.github&&cfg.github._has_token)?'':'The token never shows up in commands or logs.',f:'github token push'}),
      pRow('Username',pText('s-gh-user',(cfg.github&&cfg.github.username)||'','optional'),{f:'github username'}),
    ],{f:'github git ship publish',cls:'chan'}));
  }
  if(want('agent')){
    /* Agents: the lead agent (always here) and the agents it works with. Each gets a
       BRAIN (AI providers), HANDS (Executors), AUTHORITY (its permissions) and SKILLS,
       and may talk to colleagues and linked teams — all of it read from ONE answer,
       agentmap.overview(), which the map below and `bento agents` read too.
       11e-hands.js draws the list and the map. */
    P.push(`<h2>Agents</h2><p class="lead">Your lead agent and the agents it works with. ${pInfo('Each one gets a brain, an executor, permissions and skills. Everything they do is logged.')}</p>`);
    P.push(pGroup('Lead agent',[
      pRow('Name',pText('s-name',cfg.agent_name||'Bento'),{desc:'What your agent is called everywhere.',f:'agent name'}),
      // the character is part of who the agent is, so it is edited HERE as well as in
      // Appearance — looking for it on the agent's own page and not finding it was the report
      pRow('Look',`<button class="endbtn av-set-btn" onclick="avatarEdit('@agent')" title="Change how your agent looks">${avatarImg('@agent','av-set')}Change…</button>`
        +`<button class="endbtn" onclick="avatarDesignAsk('@agent')">✦ Describe it</button>`,
        {desc:'Its character in Chat, Logs and the Office. Pick one or describe it.',f:'agent look character avatar face appearance'}),
      ...(zeroFace()?[]:[pRow('Plans ahead',pSwitch('s-next',!(cfg.next&&cfg.next.think===false)),
        {desc:'When something is finished, works out what would matter next and shows it on Home.',
         more:'At most six times a day, with your AI and none of its tools. Nothing starts until you press it. Off, Home still shows what plain rules find, such as a built site that isn’t online yet.',
         f:'next suggest plan ahead home think proactive'})]),
      // a Zero thinks with its hub's brain: there is no AI providers tab to send it to
      ...(zeroFace()?[pRow('Brain',`<span class="mut">${esc(zeroHub())}'s</span>`,
        {desc:'Your agent thinks on '+zeroHub()+', the hub this machine belongs to.',f:'lead agent brain model provider hub zero'})]:[
      /* The lead's brain and its backups, in priority order. They lived in AI providers as
         "Answering"; the brain is the lead's, so it is chosen on the lead (asked for as
         "Answering should be moved to Agents → Lead agent … the priority of the AI providers
         to be set here"). The picker is still one write (executors.set_brain). */
      pRow('Thinks with',
        `<span class="s-modelrow">
           <select id="s-brain" onchange="pickExecutor(this.value)" aria-label="Brain"><option value="">loading…</option></select>
           <select id="s-model" onchange="pickModel(this.value)" aria-label="Model"><option value="">loading…</option></select>
           <button class="endbtn" id="s-model-refresh" onclick="paintModelPicker(1)" title="Ask every provider that is on what it can run right now">↻ Refresh</button>
         </span>`,
        {desc:'First choice: the AI that answers you, and the model it uses.',
         more:'Chat, the prompt bar, Telegram and scheduled jobs all use it. Changes apply right away. Only providers and agents switched on in AI providers are offered.',
         f:'model default answers with picker which model refresh available executor engine brain lead thinks priority first'}),
      pRow('Then, in this order','<div id="s-fallbacks" class="fb-list"><span class="mut">…</span></div>',
        {desc:'Backups, asked in turn when the one above can’t answer.',stack:true,
         more:'A usage limit, a lapsed sign-in or a service that is down sends the same message to the next one. A turn you stopped, or one the rules refused, is never retried.',
         f:'fallback fallbacks pool backup backups priority order if not available next model brain failover'}),
      // its other self on another agent CLI (agentos/twin.py): one soul, two brains
      pRow('Other selves','<div id="s-twin" class="twin-set"><span class="mut">…</span></div>',
        {desc:'Your agent again, on other agent CLIs. Ask them all with @both, or talk to one by name.',stack:true,
         more:'They share the soul, memory and company. Each can have backups for when its CLI can’t run. With more than one, a choice put to them all is counted as a vote, and the decision stays yours.',
         f:'twin other self selves alter ego second opinion both codex claude code gemini antigravity cli two brains vote council democracy backup'}),
      pRow('Available','<span id="s-model-count" class="mut">…</span>',
        {desc:'What your providers can run right now.',more:'Refresh after you pull a model or add a key.',
         f:'available models count refresh providers'})]),
      pRow('Executor','<select id="s-lead-hands" onchange="setAgentHands(\'@agent\',this.value)"><option>…</option></select>',
        {desc:'What it can reach: tools, folders, web and MCP.',more:'Set up in Executors. Changes apply right away.',f:'lead agent hands executor profile reach tools folders'}),
    ],{f:'agent identity name look brain executor lead model fallback backup priority'}));
    if(!zeroFace()){setTimeout(paintModelPicker,0);setTimeout(paintFallbacks,0);setTimeout(paintTwin,0)}
    /* Who it is above, how it works here: these four are about a turn, not about the
       agent, and they used to sit under its name and face as one long list, with the
       conversation setting in a group of its own further down. */
    P.push(pGroup('How it works',[
      pRow('Workspace',pText('s-workspace',cfg.workspace),{desc:'Where it saves files, reports and projects.',f:'workspace directory'}),
      pRow('Max steps per turn',pText('s-steps',cfg.max_steps,'','number'),{desc:'How many tool steps one turn can take before it stops.',f:'max steps'}),
      pRow('Long conversations',pSelect('s-hist-compact',[
        ['on','Summarise older turns'],
        ['off','Drop older turns']],(cfg.history&&cfg.history.compact===false)?'off':'on'),
        {desc:'What happens when a thread no longer fits the model.',more:'Either way, the conversation tells you when it happens.',
         f:'history compaction summary context window long thread conversation'}),
      pRow('Build model','<select id="s-build-model"><option value="">Use my default model</option></select>',
        {desc:'The model App Studio builds apps with.',more:'Bento won’t switch to another model on its own.',f:'build model app studio'}),
    ],{f:'agent workspace steps history build'}));
    /* Moved here from Team & Communications (2026-10): the models each agent answers on, how
       agents and departments talk to each other, and huddles are about your agents, so they
       live with them. Asked for as "agents answer on their own providers should move to
       agents … the huddle must be part of the agents itself". */
    /* The team: each specialist may answer on its OWN provider — a researcher on a
       local model, a validator on Claude, a writer on GPT — and they can hand work to
       each other and talk it through in a huddle. One switch turns that off (one
       bill, one provider), and each row pins one agent. Both apply on the spot, like
       the brain above. The badge each agent wears on the Crew stage and in chat is
       the same answer these rows show (fabric.agent_brain). Terminal: `bento team`. */
    P.push(pGroup('Models',[
      pRow('Agents answer on their own providers',pSwitch('s-team-own',!cfg.team||cfg.team.own_brains!==false),
        {desc:'Let each agent use the model you pin for it.',
         more:'Agents on different providers can then work together and talk it through in a huddle. When off, every agent uses the brain above.',
         f:'team agents providers multiple own brain model per agent mix openai claude gemini huddle'}),
      pRow('Who answers on what','<div id="s-team-list" class="team-list mut">loading…</div>',
        {stack:true,desc:'Each agent’s first choice, then its backups in order.',
         more:'If none of them can run here (a provider off or with no key, an agent switched off), the agent uses your lead’s brain until that’s fixed.',
         f:'team agent model pin provider per agent'}),
    ],{f:'team agents providers models'}));
    /* Who may ask whom moved to Companies → Working together (2026-11): the Default company
       is every agent and holds the grid everyone starts from, and each company may set its own.
       Asked for as "working together should be brought in the company". Huddles and free talk
       stay here: they are things your agents do, not a company's rule. */
    P.push(pGroup('Huddles and free talk',[
      pRow('Who may ask whom','<button class="endbtn" onclick="settingsGo(\'companies\',\'Working together\')">Open Working together</button>',
        {desc:'Decided in Companies: the Default company for every agent, and each company for its own people.',
         f:'team matrix who may ask whom agents grid permission swarm talk message each other limits'}),
      pRow('Huddle','<button class="endbtn" onclick="openApp(\'chat\');setTimeout(()=>{if(typeof chatNewHuddle===\'function\'){convTab(\'huddles\');chatNewHuddle()}},400)">Start a huddle</button>',
        {desc:'Two to four agents talk a question through, each on its own brain.',
         more:'Start a message with two or more names, like @researcher @writer. Every huddle is kept in Chat under Huddles.',
         f:'huddle agents talk together question names chat huddles'}),
      /* Free talk (24f-freetalk.js): the one time agents talk with nobody asking them
         anything, so it is started here by the person, after a caution they tick, and it
         ends on its clock or its message count. And the one place that lists every time
         agents talked to each other. `bento team freetalk` / `bento team log`. */
      pRow('Let them talk','<div id="s-team-freetalk" class="ft-box mut">loading…</div>',
        {stack:true,desc:'Let your agents talk among themselves for a few minutes. Experimental.',
         more:'It stops at the time or message limit you pick, when they run out of things to say, or when you press Stop. Every message is kept.',
         f:'free talk let them talk agents talk among themselves open floor swarm minutes messages experimental risky'}),
      pRow('Agent-to-agent talk','<div id="s-team-talklog" class="ft-log mut">loading…</div>',
        {stack:true,desc:'Every time your agents talked to each other.',
         more:'Free talks, huddles and one agent asking another. Open one in Chat, or replay its run with every step.',
         f:'agent to agent chat talk log history conversation huddle ask transcript record'}),
    ],{f:'huddle free talk agents talk log'}));
    setTimeout(paintTeamBrains,0);
    setTimeout(freeTalkPaint,0);
    setTimeout(talkLogPaint,0);
    P.push(`<div id="agents-list" data-f="agents specialists sub agents brain hands permissions skills soul new agent"><p class="mut">loading…</p></div>`);
    setTimeout(renderAgentsList,0);
    P.push(`<div class="pgroup" data-f="map graph permissions who may reach what agents brains hands teams missions"><h3>The map</h3><div class="ghint">Your lead, your companies and departments, and every agent. Tap anything to open it and see its permissions, or find it by name.</div><div id="agents-graph" class="zm-host" data-zm="agentsmap"><p class="mut">loading…</p></div></div>`);
    setTimeout(renderAgentsGraph,0);

    /* Sharing the agent belongs on the page that answers "who is my agent" —
       11c-agentshare.js renders it, agentbundle.py decides everything. */
    P.push(`<div id="agent-share-box" data-f="share fork agent bundle export import publish host"><div class="pgroup"><h3>Share this agent</h3><div class="ghint mut">checking…</div></div></div>`);
    setTimeout(renderAgentShare,0);
  }
  if(want('companies')){
    // every company you keep, its line and objective, its folders, its departments and
    // whether it is in your Brief (11k-companies.js). The Office's ▦ Company panel is where
    // departments are designed; this is where the companies themselves are managed.
    P.push(`<h2>Companies</h2><p class="lead">The Default company is every agent. Each company of yours is its own setup: its people, goal, missions, memory, folders and rules. ${pInfo('Your own agent works for all of them. Open a company to work in it; the others are kept as they are. A company’s rules apply while work is in it, and anything it leaves empty follows the Default company.')}</p>`);
    P.push(`<div id="co-set" class="co-set-wrap"><p class="mut">loading…</p></div>`);
  }
  if(want('network')){
    /* Network & Teams: Team & Communications merged into Network (2026-10), in three parts.
       Discovery and linkage: the machines here (24n-network.js), setting machines up
       (24j-provision.js), linked teams, the community and the people on them. Team to agent
       mapping: who each Zero and team talks to here (your lead or one department) and what that
       gives it (24r-topology.js, topology.py). Maps: the logical map (lead, companies,
       departments, people, permissions) and the physical one (the devices). The machine list
       is admin only; linked teams and the mapping of your own are anybody's. TUI: `bento
       network`, `bento link`, `bento pool`, `bento network map`. */
    P.push(`<h2>Network &amp; Teams</h2><p class="lead">The machines on your network, the teams you link with, and who they talk to here. ${pInfo('Bento looks only at this machine’s own private network. Anything it runs on another machine is shown before it runs, and is a ledger row.')}</p>`);
    P.push(`<h3 class="net-part">Discovery and linkage</h3>`);
    P.push(`<div class="pgroup" data-f="network inventory devices machines scan discover install secure firewall ssh password updates hidden show again"><div id="s-net"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
    P.push(`<div class="pgroup" data-f="provision new machines discover enrolment key zero make a zero standard setup sd card ssh key raspberry pi add a machine"><div id="s-prov"></div></div>`);
    /* The Cloudflare connection (cfrelay.py, 24y-cloudflare.js): a relay in the person's own
       Cloudflare account carries linked teams with no port open. Admin only: it makes the machine
       reachable from the internet. Terminal: `bento cloudflare`. SUI: this page, nothing more. */
    P.push(`<div class="pgroup" data-f="cloudflare connection relay worker internet reach remote link no port tailscale"><h3>Cloudflare connection</h3><div id="s-cf"><p class="mut">…</p></div></div>`);
    P.push(pGroup('Linked teams',[
      /* Linked teams: another Bento (mutual TLS) or another account here. The way in is
         Ask → Approve with six digits on both screens (the OAuth device flow); an invite
         code is folded away for headless machines. A link grants nothing: what their
         agents may ask yours is chosen per agent, and never opened by swarm. `bento
         link` is the terminal's face; SUI is this page, nothing touches the compositor. */
      pRow('Link with another team','<div id="s-team-links" class="team-links mut">loading…</div>',
        {stack:true,desc:'Let your agents work with another team, on another machine or another account here.',
         more:'Both screens show the same six digits when you link. Nothing gets through until you choose which of your agents they can ask, and their answers are treated as untrusted.',
         f:'team linked teams remote machine mtls pair invite account handshake federation link request approve'}),
    ],{f:'team linked teams link remote'}));
    /* A community of machines (pool.py, 24i-pool.js): built on the linked teams above.
       One machine leads and lends its brain; small machines join, share notes and take
       pieces of bigger work. The machine's, so admin only. Terminal: `bento pool`. */
    P.push(`<div class="pgroup" data-f="community pool cluster machines raspberry pi leader elect shared memory notes members join"><h3>Community</h3><div id="s-pool"><div class="prow"><div class="pl"><small>…</small></div></div></div>
</div>`);
    P.push(pGroup('Messages',[
      pRow('People on linked teams','<button class="endbtn" onclick="openApp(\'teamchat\')">Open Team Chat</button> <button class="endbtn" onclick="tcRename()">Your name…</button>',
        {desc:'Write to the people on your linked teams. Your agents never read these.',
         more:'You can refuse messages from one team in Team Chat. On a machine with accounts your name is your account’s name.',
         f:'team chat messages people linked teams write talk name mute'}),
      pRow('Reach your agent','<button class="endbtn" onclick="settingsGo(\'channels\')">Channels</button>',
        {desc:'Telegram, WhatsApp and the other ways to talk to your agent.',f:'channels telegram whatsapp reach phone'}),
    ],{f:'messages communications team chat channels'}));
    P.push(`<h3 class="net-part">Team to agent mapping</h3>`);
    P.push(`<div class="pgroup" data-f="mapping team zero talks to department lead agent access permissions what it can reach caution"><div class="ghint">Who each Zero and linked team talks to here, and everything that gives it. ${pInfo('Your lead agent can reach every company, department and agent. A department keeps a team to that department’s people and permissions.')}</div><div id="s-net-mapping"><p class="mut">…</p></div></div>`);
    P.push(`<h3 class="net-part">Maps</h3>`);
    P.push(`<div class="pgroup" data-f="map topology logical physical devices departments companies permissions"><div id="s-net-maps"><p class="mut">…</p></div></div>`);
    setTimeout(()=>{if(typeof netPaint==='function')netPaint();if(typeof provPaint==='function')provPaint();
      if(typeof poolPaint==='function')poolPaint();if(typeof paintTeamLinks==='function')paintTeamLinks();
      if(typeof cfPaint==='function')cfPaint();
      if(typeof topoMappingPaint==='function')topoMappingPaint();if(typeof topoMapsPaint==='function')topoMapsPaint()},0);
  }
  if(want('permissions')){
    /* Permissions: what your agents may do on their own, how outside content is
       treated, and the ledger that records every decision. The detail (every grant,
       review, quarantine, rules, the ledger itself) is the Permissions app; this tab
       counts it and opens the right part (permGo). TUI: `bento grants`, `bento audit`. */
    P.push(`<h2>Permissions</h2><p class="lead">What your agents may do on their own, and the record of what they did. ${pInfo('Every decision is a row in the ledger. Each permission can be reviewed and revoked in the Permissions app.')}</p>`);
    P.push(pGroup('On their own',[
      pRow('Chat mode',pSelect('s-autonomy',[['paranoid','Ask: anything that changes asks'],
          ['balanced','Auto: sandboxed code runs, the rest asks'],['full',"Don't ask: asks only when it must"]],cfg.autonomy||'balanced'),
        {desc:'How much a chat asks you, unless the chat chose its own.',
         more:'Each chat can change it in its header. A mission has no mode: it does what you agreed when you set it up. Some steps always ask a person, like sending mail or acting on what a web page said.',
         f:'autonomy mode ask auto dont paranoid balanced full approve risky level'}),
      pRow('Local addresses',pText('s-fetch-allow',((cfg.security&&cfg.security.fetch_allow)||[]).join(', '),'nas.local, 192.168.1.20:8080'),
        {desc:'Things on your own network your agents and calendars may fetch.',
         more:'Anything on this machine or a private network is refused until it is listed here. Apps can never reach them. Loopback needs a port.',
         f:'local address network lan private fetch allow ssrf nas calendar'}),
      pRow('After reading a web page or an MCP reply',pSelect('s-taint',[
        ['ask','Ask before changing anything'],
        ['strict','Refuse to change anything'],
        ['off','No extra caution']],(cfg.security&&cfg.security.taint)||'ask'),
        {desc:'Web pages and outside servers can hide instructions meant to trick your agent.',
         more:'Either way it lasts for the rest of that turn, even at Full autonomy, which trusts your instructions and nobody else’s.',
         f:'taint injection untrusted prompt security web page mcp'}),
    ],{f:'autonomy security untrusted injection'}));
    // Ethics (agentos/ethics.py, 11m-ethics.js): what is yours to switch, and what has no switch
    P.push(`<div class="pgroup" data-f="ethics harm others attack scan delete wipe confirm type proof site rm nmap"><h3>Ethics</h3><div class="ghint">Whether a step should happen at all, whoever says yes. ${pInfo('Bento decides this itself from what it measures, before any permission. No AI can switch it, and only harm to your own things is yours to switch.')}</div><div id="s-ethics"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
    setTimeout(ethicsPaint,0);
    P.push(`<div class="pgroup" data-f="grants permissions allowed remembered missions matrix linked community apps review quarantine held"><h3>What's allowed right now</h3><div id="s-perm-sum"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
    setTimeout(permSummaryPaint,0);
    P.push(`<div class="pgroup sec-card" data-f="security watcher integrity seal signed lock alerts held changed code files"><h3>Security</h3><div id="s-sec-card"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
    setTimeout(secCardPaint,0);
    // an AI app outside Bento that reads and asks to change your parts of it (bentomcp.py, 11p-aiapps.js)
    P.push(`<div class="pgroup" data-f="other ai apps mcp server key claude desktop cursor connect external api token goals projects companies missions agents apps"><h3>Other AI apps</h3><div class="ghint">Claude Desktop, Cursor or a terminal assistant can work with your goals, projects, companies, missions, agents and apps. ${pInfo('Bento is an MCP server for them. Each app gets its own key, reaches only the parts you tick, and never your files, mail or settings.')}</div><div id="s-aiapps"></div></div>`);
    setTimeout(aiAppsPaint,0);
    P.push(pGroup('The ledger',[
      pRow('Stop what can’t be recorded',pSwitch('s-audit-strict',!!(cfg.security&&cfg.security.audit_fail_closed)),
        {desc:'Refuse an action if its ledger row could not be written.',
         more:'Off, the action still runs and the failure is logged. On, nothing happens without a record.',
         f:'ledger audit fail closed record strict'}),
      pRow('Check the ledger','<button class="endbtn" id="s-audit-verify" onclick="permVerifyLedger(this)">Check it</button>',
        {desc:'Make sure no row was changed or deleted.',more:'Each row is chained to the one before it. Admin only.',
         f:'ledger audit verify tamper chain check'}),
      pRow('Read it','<button class="endbtn" onclick="permGo(\'ledger\')">Open the ledger</button>',
        {desc:'Every decision, with who asked, what for, and the answer.',f:'ledger audit log history decisions'}),
    ],{f:'ledger audit'}));
    P.push(pGroup('Elsewhere',[
      pRow('What each agent can reach','<button class="endbtn" onclick="settingsGo(\'executors\')">Executors</button>',
        {desc:'Tools, folders, web and MCP servers. A limit no permission goes past.',f:'executors hands reach folders tools limit jail'}),
      pRow('Who may ask whom','<button class="endbtn" onclick="settingsGo(\'agent\')">Agents</button>',
        {desc:'Which of your agents may ask which, and what linked teams may ask.',f:'matrix who may ask whom linked team standing'}),
      pRow('Per channel','<button class="endbtn" onclick="settingsGo(\'channels\')">Channels</button>',
        {desc:'How much Telegram, WhatsApp and the others are trusted.',f:'channel permissions trust telegram whatsapp'}),
    ],{f:'permissions elsewhere'}));
  }
  if(want('locale')){
    P.push(`<h2>Locale</h2><p class="lead">Where and when you are, so news, weather, prices and holidays fit where you live. ${pInfo('The desktop session also takes your timezone and language from here.')}</p>`);
    P.push(`<div class="pgroup" data-f="locale region country timezone language units clock"><h3>Where and when</h3><div id="loc-box"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
  }
  if(want('keys')){
    P.push(`<h2>Shortcuts</h2><p class="lead">Click a shortcut, then press the keys you want. ${pInfo('Shortcuts marked session keep working even while a native app has the keyboard. The Shortcuts app lists them all for a Mac, Windows or Linux.')}</p>`);
    P.push(`<div class="pgroup" data-f="shortcuts keyboard keys bindings hotkeys"><h3>Keys</h3><div id="sc-list"></div></div>`);
    P.push(pGroup('Reset',[
      pRow('Every shortcut','<button class="endbtn" onclick="openApp(\'shortcuts\')">Open</button>',{desc:'The Shortcuts app lists them for a Mac, Windows and Linux.',f:'shortcuts app list cheat sheet'}),
      pRow('Restore defaults','<button class="endbtn" onclick="scReset()">Restore</button>',{desc:'Put every shortcut back the way it was.',f:'shortcuts reset'}),
      pRow('Re-apply to session','<button class="endbtn" onclick="scApplySession()">Apply</button>',{desc:'Send these shortcuts to the desktop session again.',f:'shortcuts session apply'}),
    ],{f:'shortcuts actions'}));
  }
  if(want('voice')){
    P.push(`<h2>Voice</h2><p class="lead">Replies read aloud, and what understands you when you speak.</p>`);
    P.push(pGroup('Speech',[
      pRow('Speak replies aloud',pSwitch('v-tts',VOICE.tts),{desc:'Read every answer out loud.',f:'tts speak voice'}),
      /* Which engine turns text into speech (agentos/speech.py, 11f-speech.js). The
         browser's own voices are the default; the rest are the server's, and the cloud
         ones cost money per character, so the engine is the machine's setting. */
      pRow('Voice engine','<span id="v-engine-now" class="mut">…</span> <button class="endbtn" onclick="settingsGo(\'ai\',\'Voice\')">Change</button>',
        {desc:'The service that speaks. You choose it and add its key in AI providers.',
         f:'voice engine tts elevenlabs openai google cloud text to speech'}),
      pRow('Voice','<select id="v-voice"></select>',{desc:'Your lead agent’s voice.',f:'tts voice picker'}),
      pRow('Each agent speaks in its own voice',pSwitch('v-agents',VOICE.agents!==false),
        {desc:'Hear huddles and free talk, with a different voice for each agent.',
         more:'Works with voice on, or in Jarvis mode. Voices come from this device, so a device with few voices tells them apart by pitch.',
         f:'voice agents each own voice huddle free talk jarvis multiple speakers'}),
      pRow('Speak as it answers',pSwitch('v-live',VOICE.live!==false),
        {desc:'Starts talking at the first sentence instead of waiting for the whole reply.',
         more:'With ElevenLabs or OpenAI the sound plays while it is being made. While your lead searches or reads something, it says what it is doing.',
         f:'realtime real time live streaming tts speak as it answers low latency socket engaged'}),
      pRow('Speech rate',pText('v-rate',VOICE.rate||1,'','number'),{desc:'1 is normal speed.',f:'speech rate'}),
    ],{f:'voice tts speech'}));
    /* Listening: the other direction. Speech to text for the kiosk and the wake word
       (24h-kiosk.js hearSettingsPaint) and the language the mic dictates in. */
    P.push(pGroup('Listening',[
      `<div id="s-hear" data-f="speech to text whisper hear listening understanding stt"><div class="prow"><div class="pl"><small>…</small></div></div></div>`,
      pRow('Mic language',pText('v-lang',VOICE.lang||'en-IN','en-IN, en-US, hi-IN…'),{desc:'The language dictation listens for.',f:'mic language dictation'}),
    ],{f:'voice listening microphone speech to text'}));
  }
  if(want('look')){
    P.push(`<h2>Appearance</h2><p class="lead">How the desktop looks. Themes can change colours, fonts and even the whole shell.</p>`);
    /* A look laid over the theme, not a theme: it is a switch here rather than
       a card in the gallery so that it composes with whichever theme is on.
       Applied the moment it is flipped, like the theme select above — Save is
       for the machine's settings, and this one lives in this browser. */
    P.push(pGroup('Look',[
      pRow('Desktop theme',pSelect('s-theme',Object.entries(allThemes()).map(([k,t])=>[k,(t.label||t.name||k)+(t.custom?' ·':'')]),CURRENT_THEME)
        +`<button class="endbtn" onclick="openApp('themes')">Gallery</button>`,{f:'theme appearance'}),
      pRow('Answer BIG',pSwitch('s-stage-big',typeof STAGE==='undefined'||STAGE.settings.big!==false)
        +`<button class="endbtn" onclick="openApp('stage')">Stage</button>`,
        {desc:'Offers to show an answer when seeing it would tell you more.',
         more:'Bento answers in words first, then asks. On a yes it makes a picture for that one question, which takes several minutes. Off, it only does that when you ask. Every picture is kept in the Stage. In a terminal, bento stage pictures tells them in words.',
         f:'answer big stage show map chart visual story immersive answers'}),
      typeof bigSettingsRows==='function'?bigSettingsRows():'',
      pRow('Immersive experience',pSwitch('s-imm',typeof immersiveOn==='function'&&immersiveOn()),
        {desc:'Adds depth, glass and richer colour on top of your theme.',
         more:'On by default and remembered by this browser. Themes → Effects tones it down on a slow machine. The TUI has no wallpaper or glass, so it has no switch.',
         f:'immersive experience beta premium look glass wallpaper parallax depth macos'}),
      /* The second scene draws the machine's own moving parts. Its cost is
         stated in the row, and so is the terminal's answer: none. */
      /* A small machine's own screen offers only the scenes it draws (01b-immersive.js
         liteScreen): a choice that changes nothing would be a dead control. */
      pRow('Scene',pSelect('s-imm-scene',[['aurora','Aurora'],['movement','Movement'],['crew','Crew at work'],['office','Office'],['hq','Office HQ (3D)'],['world','World (experimental)'],['mind','Mind'],['island','Town'],['devices','Devices'],['apps','App Hub'],['goals','Goals'],['plain','Plain']]
            .filter(o=>!liteScreen()||LITE_SCENES[o[0]]),
          (typeof IMMERSIVE!=='undefined'&&immersiveSceneNow())||'aurora'),
        {desc:liteScreen()?'This small machine shows Aurora, Office, Devices or Goals on its own screen.':'What this desktop shows behind your windows. Each desktop has its own, and the menu bar changes it too.',
         more:liteScreen()?'The other scenes draw in 3D or many times a second, which is too much for a machine this size. A phone or laptop that opens Bento here can show any of them. To draw them here anyway, run bento profile full.':'Aurora is a sky that follows the day. Office is the whole office behind your windows. Movement draws at most twenty times a second, pauses when hidden, holds still under reduced motion and uses no blur. Crew shows only the specialists you actually have. World is an experiment: your agents get feelings from what they really do, and all of it sleeps when you pick another scene. Mind draws every memory, fact, mission and run as a strand from your lead, and sparks only when something runs. Town puts your office in a place you choose, an island, a canal city, a castle or a forest. Each room is a building that opens while it works. Goals is a box with a compartment for everything you’re after, counted. Devices is every machine and sensor this hub looks after, live, with its alarms. Pick a scene on each desktop and switch between them from the desktop numbers.',
         f:'scene goals box bento movement watch automatic aurora wallpaper live crew characters avatars figures specialists animated world sims feelings emotions experimental mind brain neural connections island town venice canal castle forest railroad train builder devices sensors alarms faults hub floor desktop'}),
      pRow('Wallpaper','<button class="endbtn" onclick="openApp(\'personalize\')">Personalize</button><button class="endbtn" onclick="wpSystem()">Use system</button>',
        {desc:'Make one with AI, pick one from the gallery, or use your system’s.',f:'wallpaper background'}),
      pRow('Fullscreen','<button class="endbtn" onclick="toggleFullscreen()">Toggle (F11)</button>',{f:'fullscreen'}),
    ],{f:'appearance theme wallpaper immersive scene'}));
    /* The characters are not part of the immersive look: a face beside a message
       helps in the standard desktop too, so they have their own group, and their
       own switch for somebody who would rather read text. The faces shown here are
       the editor's doors; each specialist's is on its card in Missions → Agents.
       Terminal: `bento avatar` (list / show / set / reroll) — same recipes. */
    P.push(pGroup('Characters',[
      pRow('You and your agent',
        `<button class="endbtn av-set-btn" onclick="avatarEdit('@me')" title="Change how you look">${avatarImg('@me','av-set')}You</button>`
        +`<button class="endbtn av-set-btn" onclick="avatarEdit('@agent')" title="Change how your agent looks">${avatarImg('@agent','av-set')}Your agent</button>`,
        {desc:'You, your agent and every specialist each have a pixel-art character.',
         more:'Click a face to change it. You can also ask your agent, or use bento avatar in a terminal.',
         f:'characters avatars faces pixel art people specialists agent me chat logs crew look'}),
      pRow('Faces beside messages',pSwitch('s-av-on',!AVATARS.off),
        {desc:'Turn off to see plain names instead. Remembered by this browser.',
         f:'characters avatars faces off plain text chat logs'}),
      pRow('Notice my routines',pSwitch('s-watch',watchOn()),
        {desc:'When you do the same steps twice, offers to make them one click.',
         more:'Only which apps, tabs and places you open is noted, in this browser, never what is in them.',
         f:'watch routine repeat automation one click widget habits notice'}),
    ],{f:'characters avatars faces'}));
    /* The Office is the crew's scene, so its design lives beside the characters: the
       style, the name on the door, the pet — and "describe it", which the machine's
       brain turns into a design (POST /api/office/design, the same call as the
       Office's own Design panel and the setup step). Departments and who sits where
       stay in the Office, where you can see the desks. Terminal: `bento office`. */
    P.push(`<div class="pgroup" data-f="office scene crew playground design style pet name describe"><h3>Office</h3><div id="s-office"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
    /* This machine's own screen: one agent drawn (buddy) and the kiosk face, both the
       machine's (face.py), painted from /api/face by 24h-kiosk.js. Terminal: `bento face`. */
    P.push(`<div class="pgroup" data-f="on this screen buddy one agent kiosk mic listening raspberry pi light mode speech whisper"><h3>On this screen</h3><div id="s-face"><div class="prow"><div class="pl"><small>…</small></div></div></div></div>`);
  }
  if(want('system')){
    P.push(`<h2>System</h2><p class="lead">The machine itself. Network, displays, sound and the session are in System Settings.</p>`);
    P.push(pGroup('Version',[
      pRow('This build','<span id="s-ver" class="mut">checking…</span>',
        {desc:'Bento checks for updates and asks before installing one.',
         more:'An update is tested before it’s applied. Then the service restarts and this page reloads.',
         f:'version update upgrade check for updates auto-update'}),
      pRow('Check automatically',pSwitch('s-upd-on',true),
        {desc:'Only the check is automatic. Nothing installs without your OK.',f:'automatic update check'}),
      // Where updates come from is a setting, so a fork under test is followed
      // here, by the background check and by `bento update` alike.
      pRow('Update source',`<span class="row upd-src" style="gap:6px;flex-wrap:wrap">
          <input id="s-upd-repo" placeholder="owner/name" style="flex:1 1 180px;min-width:0" title="GitHub repository: owner/name or a github.com URL">
          <input id="s-upd-branch" placeholder="master" style="flex:0 1 140px;min-width:0" title="branch">
        </span><span id="s-upd-src" class="mut" style="display:block;margin-top:4px"></span>`,
        {desc:'The repository and branch updates come from.',
         more:'Point it at a fork to test one. Run bento update --official to go back.',
         f:'update source repository fork branch remote'}),
    ],{f:'version updates'}));
    setTimeout(paintVersion,0);      // live, and it makes a network call
    /* Accounts are a machine-level fact and this is where somebody looks for one,
       so the row belongs here — but the app stays the single place they are
       managed. A second roster in Settings would be two lists to keep true, and
       the one nobody demos is the one that drifts. */
    P.push(pGroup('People',[
      pRow('People on this machine','<button class="endbtn" onclick="openApp(\'users\')">Open Users</button>',
        {desc:'Who can sign in, their roles, and what they share.',
         more:'Bento stays single-user until you add the first account. After that it asks who you are, at the keyboard and from a phone.',
         f:'users accounts people roles admin executor sign in multi-user shared folders'}),
    ],{f:'users accounts multi-user'}));
    /* The Pi switch. It is in Settings and not only in the installer because the
       machine it matters on is the one you set up once and then reach over SSH
       from a phone — and because what it costs has to be readable before you
       choose it, not discovered the first time a search takes 30 seconds. */
    P.push(pGroup('Footprint',[
      pRow('Profile',pSelect('s-profile',[
          ['auto','Auto: decide from this machine'],
          ['full','Full: keep everything'],
          ['lite','Light: keep only what’s used']],cfg.profile||'auto'),
        {desc:'Light suits a small machine like a Raspberry Pi.',
         more:'Full keeps the MCP catalogue on disk and refreshes it daily. Light downloads it only while you search, and keeps telemetry for 7 days instead of 30.',
         f:'profile lite light footprint raspberry pi memory disk mcp catalogue small machine'}),
      pRow('Now','<span id="s-profile-now" class="mut">…</span>',
        {desc:'What this machine is using and keeping right now.',f:'profile current'}),
    ],{f:'footprint profile lite pi'}));
    setTimeout(paintProfile,0);
    const PA=x=>{if(placeAdmin())P.push(x)};          // the computer's own controls: an admin's
    P.push(pGroup('Setup',[
      pRow('Open Setup','<button class="endbtn" onclick="openApp(\'setup\')">Open the app</button>',
        {desc:'The setup steps in a normal window you can open any time.',
         more:'Steps you’ve already done show a tick. Nothing here deletes anything.',
         f:'setup onboarding wizard app steps arc walkthrough tour open'}),
      pRow('Run it again from the start','<button class="endbtn" onclick="obRestart()">Walk me through it</button>',
        {desc:'Go through setup again, full screen.',
         more:'Anything you skipped is offered again. This doesn’t reset anything. Use Factory reset below for that.',
         f:'setup onboarding wizard first run walkthrough tour again restart start over run through'}),
    ],{f:'setup onboarding'}));
    PA(pGroup('Backup',[
      '<div id="bk-offsite" class="bk-offsite" hidden></div>',
      '<div id="bk-last" class="bk-last"></div>',
      pRow('Back up this machine','<div id="bk-make"><span class="mut">…</span></div>',
        {stack:true,desc:'One encrypted file with everything, to keep safe or to move to another machine.',
         more:'Every account, memory, conversation, agent, mission, setting and saved password, plus your workspace folder. Only the passphrase opens it. In a terminal: bento backup.',
         f:'backup back up export save move machine migrate portable encrypted download copy new computer'}),
      pRow('Restore from a backup','<div id="bk-restore"></div>',
        {stack:true,desc:'Replace this machine’s Bento with a backup. What’s here now is kept aside.',
         more:'The whole file is checked before anything changes. Then Bento restarts and swaps it in. In a terminal: bento restore FILE.',
         f:'restore backup import move from another machine migrate new computer recover'}),
    ],{f:'backup restore export import move migrate'}));
    setTimeout(paintBackup,0);
    PA(pGroup('Put Bento in the cloud',[
      pRow('A cloud Bento in a few minutes','<div id="cd-box"><span class="mut">…</span></div>',
        {stack:true,desc:'Sign in to Railway and Bento sets it up there, free. It keeps working while your computer is off.',
         more:'Railway gives it a disk, so nothing is lost on a restart. Render, Fly.io and your own server are under Other ways. In a terminal: bento cloud railway.',
         f:'cloud deploy railway render fly host hosting server vps online internet always on one click sso sign in quick put move free'}),
    ],{f:'cloud deploy hosting'}));
    setTimeout(paintCloudDeploy,0);
    PA(pGroup('Cloud standby',[
      pRow('A cloud machine that takes over','<div id="sb-box"><span class="mut">…</span></div>',
        {stack:true,desc:'It runs your agent only while this machine is away, then hands the work back.',
         more:'This machine sends a sealed copy when something changes and a heartbeat every half minute. After a few quiet minutes the cloud takes over. In a terminal: bento standby.',
         f:'cloud standby failover offload take over hand back away server vps move jack lambda always on'}),
    ],{f:'cloud standby failover'}));
    setTimeout(paintStandby,0);
    /* Encrypted at rest: the databases (dbcrypt.py) and the disk (diskcrypt.py), read, never
       assumed. Terminal: bento vault at-rest, and bento doctor. */
    PA(pGroup('Encrypted at rest',[
      '<div id="ar-box" class="ar-box"><span class="mut">…</span></div>',
    ],{f:'encrypted encryption at rest database disk luks filevault bitlocker sqlcipher key stolen'}));
    setTimeout(paintAtRest,0);
    /* Bento's own browser (ownbrowser.py): which browser it drives, and one of its own on a yes.
       Terminal: bento browser. */
    PA(pGroup('Bento’s browser',[
      '<div class="ownb-box"><span class="mut">…</span></div>',
    ],{f:'browser chromium chrome web window recordings download own install update pictures screenshots'}));
    setTimeout(()=>ownbLoad().then(ownbPaintAll),0);
    PA(pGroup('Machine',[
      pRow('System Settings','<button class="endbtn" onclick="openApp(\'syssettings\')">Open</button>',
        {desc:'Network, Bluetooth, displays, sound, power, session and optional components.',f:'system settings network displays'}),
      pRow('Snapshots','<button class="endbtn" onclick="openApp(\'snapshots\')">Open</button>',{desc:'Quick restore points on this machine. To move machines, use Backup.',f:'snapshots restore'}),
    ],{f:'system machine'}));
    PA(pGroup('Danger zone',[
      pRow('Factory reset','<button class="endbtn" style="border-color:var(--err);color:var(--err)" onclick="factoryReset()">Reset…</button>',
        {danger:true,desc:'Erases everything and runs first-time setup again.',
         more:'Memory, knowledge, conversations, apps, agents, settings and accounts are all deleted. Only an admin can do it, on the machine itself or with bento reset. Take a Snapshot first.',f:'factory reset wipe danger environment start over clean onboarding again everything'}),
    ],{danger:true,f:'danger zone factory reset'}));
  }
  main.classList.toggle('searching',!!all);
  main.innerHTML=P.join('');
  const th=main.querySelector('#s-theme');
  if(th)th.onchange=()=>{applyTheme(th.value);toast('theme applied')};
  const sb=main.querySelector('#s-stage-big');
  if(sb){sb.onchange=()=>stageSettings({big:sb.checked});
    apiJSON('/api/stage').then(d=>{if(d.settings){STAGE.settings=d.settings;sb.checked=!!d.settings.big}}).catch(()=>{})}
  const nx=main.querySelector('#s-next');
  if(nx)nx.onchange=async()=>{const j=await nextSay({do:'think',on:nx.checked});if(j){cfg.next={think:!!j.think};toast(j.think?'Bento plans ahead.':'Bento waits to be asked.')}else nx.checked=!nx.checked};
  const im=main.querySelector('#s-imm');
  if(im)im.onchange=()=>setImmersive(im.checked);
  const avs=main.querySelector('#s-av-on');
  if(avs)avs.onchange=()=>setAvatarsOff(!avs.checked);
  const wch=main.querySelector('#s-watch');
  if(wch)wch.onchange=()=>setWatchOn(wch.checked);
  const tt=main.querySelector('#s-team-talk');
  if(tt)tt.onchange=async()=>{
    await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({team:{talk:tt.value}})});
    cfg.team={...(cfg.team||{}),talk:tt.value};paintTeamMatrix();
    toast({matrix:'agents ask you before messaging a new colleague',swarm:'swarm: your agents work together without asking you',off:'agents no longer message each other'}[tt.value])};
  const tw=main.querySelector('#s-team-own');
  if(tw)tw.onchange=async()=>{
    await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({team:{own_brains:tw.checked}})});
    cfg.team={...(cfg.team||{}),own_brains:tw.checked};paintTeamBrains();
    toast(tw.checked?'agents answer on their own providers':'every agent uses this machine\u2019s brain')};
  const sc=main.querySelector('#s-imm-scene');
  if(sc)sc.onchange=()=>setImmersiveScene(sc.value);
  const sl=main.querySelector('#s-stage-look');
  if(sl)sl.onchange=()=>{bigUse(sl.value);toast('\u2713 Saved for this device')};
  if(main.querySelector('#sc-list')){scLoad();scRender()}
  if(main.querySelector('#loc-box'))locRender();
  // autonomy applies on the spot, like the chat header's selector it mirrors
  const au=main.querySelector('#s-autonomy');
  if(au)au.onchange=async()=>{
    const r=await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({autonomy:au.value})});
    if(!r.ok)return toast('could not change autonomy');
    cfg.autonomy=au.value;if(typeof chatModeAccount==='function')chatModeAccount(au.value);
    toast('✓ Autonomy: '+au.options[au.selectedIndex].text.split(':')[0]);
  };
  if(main.querySelector('#s-office'))officeSettingsPaint();
  if(main.querySelector('#s-face'))faceSettingsPaint();
  if(main.querySelector('#s-hear'))hearSettingsPaint();
  if(main.querySelector('#v-voice'))settingsVoices();
  if(main.querySelector('#v-engine-box'))speechPaint();
  if(main.querySelector('#exec-use'))renderExecUse();
  if(main.querySelector('#v-engine-now'))voiceEnginePaint();
  const bm=main.querySelector('#s-build-model');
  if(bm)fetch('/api/models').then(r=>r.json()).then(d=>{
    const cur=(cfg.build&&cfg.build.model)||'';
    bm.innerHTML='<option value="">Use my default model'+(d.default?' · '+d.default:'')+'</option>'+
      (d.models||[]).map(m=>`<option value="${esc(m.id)}" ${m.id===cur?'selected':''}>${esc(m.id)}</option>`).join('');
    if(cur&&![...bm.options].some(o=>o.value===cur))
      bm.insertAdjacentHTML('beforeend',`<option value="${esc(cur)}" selected>${esc(cur)} · unavailable right now</option>`);
    bm.value=cur;
  }).catch(()=>{});
  if(want('companies')&&typeof coSetPaint==='function')coSetPaint();
  main.dataset.tab=all?'':SETTAB;
  if(typeof setSubsApply==='function')setSubsApply(main);
  if(typeof setKeepHold==='function')setKeepHold(main);
}
function settingsVoices(){
  const vsel=$('#v-voice');
  const fill=()=>{
    if(!window.speechSynthesis||!vsel)return;
    const vs=speechSynthesis.getVoices();
    vsel.innerHTML='<option value="">(default)</option>'+vs.map(v=>
      `<option value="${esc(v.name)}" ${VOICE.voice===v.name?'selected':''}>${esc(v.name)} · ${esc(v.lang)}</option>`).join('');
  };
  fill();
  if(window.speechSynthesis)speechSynthesis.onvoiceschanged=fill;
}
/* The model picker in Settings → AI providers. Fetched rather than read from
   cfg, because what can answer is a live question — a provider's catalogue, the
   models Ollama has pulled, and any executor this machine forwards to. */
/* The version row. Answers from the last check so opening Settings is instant;
   "Check now" is the one that goes and looks. */
/* Live, because the answer is a fact about the machine (how much RAM, what is on
   disk) rather than a setting — and because switching writes the retention keys,
   so the row has to be re-read rather than assumed. */
async function paintProfile(){
  const el=document.getElementById('s-profile-now');if(!el)return;
  const sel=document.getElementById('s-profile');
  if(sel&&!sel._wired){
    sel._wired=1;
    sel.onchange=async()=>{
      el.textContent='applying…';
      const r=await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({profile:sel.value})});
      const d=await r.json().catch(()=>({}));
      if(d.error)toast(d.error);else toast('✓ profile: '+sel.value);
      await loadConfig();paintProfile();
    };
  }
  try{
    const d=await (await fetch('/api/profile')).json();
    el.innerHTML=esc(d.description||'')
      +(d.mcp_cache_bytes?` · MCP cache ${Math.round(d.mcp_cache_bytes/1024)} kB on disk`
                         :' · nothing cached on disk');
  }catch(e){el.textContent='could not read it'}
}
async function paintVersion(check){
  const el=document.getElementById('s-ver'); if(!el)return;
  el.textContent='checking…';
  let d={};
  try{d=await (await fetch('/api/update'+(check?'?check=true':''))).json()}catch(e){
    el.textContent='could not check';return}
  const sw=document.getElementById('s-upd-on'); if(sw)sw.checked=d.enabled!==false;
  const rp=document.getElementById('s-upd-repo'),br=document.getElementById('s-upd-branch'),srcNote=document.getElementById('s-upd-src');
  if(rp&&document.activeElement!==rp)rp.value=d.repo||'';
  if(br&&document.activeElement!==br)br.value=d.branch||'';
  if(srcNote)srcNote.textContent=d.official===false
    ?`a fork, pulled from git remote '${d.remote||''}'. Origin still points at the official repository.`
    :'the official repository';
  const btn=`<button class="endbtn" style="margin-left:10px" onclick="paintVersion(1)">Check now</button>`
    +verOldPi(d);
  if(d.update_available){
    // Never a dead button: when an update cannot be installed the reason is the
    // sentence, not a control that fails when pressed.
    /* What is actually arriving, from git. "A new version is available" is not a
       reason to restart the machine somebody is working on; the list of changes
       is. CHANGELOG.md is still shown when there is one, but between releases it
       says nothing, and the commits always do. */
    const ch=(d.changes||[]).length?`<div class="upd-log">${
      (d.changes||[]).slice(0,15).map(c=>
        `<div><code>${esc(c.hash)}</code> ${esc(c.title)}</div>`).join('')}${
      (d.changes||[]).length>15?`<div class="mut">…and ${d.changes.length-15} more</div>`:''}</div>`:'';
    /* Two different pieces of news, and they used to be printed as one:
       "0.2.0 → 0.2.0 available" is what a machine says when it is behind by
       COMMITS and the version file has not moved. The version bump is a release;
       the commits are the code. */
    const bumped=d.latest&&d.latest!==d.current&&verNewer(d.latest,d.current);
    const n=d.behind||0;
    const head=bumped
      ? `<b>${esc(d.current)}</b> → <b style="color:var(--acc)">${esc(d.latest)}</b> available`
      : `<b>${esc(d.current)}</b>${d.build?` <code class="mut">${esc(d.build)}</code>`:''} <b style="color:var(--acc)">· ${n} change${n===1?'':'s'} waiting</b>`
        +` <span class="mut">on ${esc(d.tracks||'')}</span>`;
    /* On another branch and nothing else in the way: offer the switch as a button,
       with what it does in the confirm, rather than a sentence about a CLI flag. */
    const act=d.can_apply?` <button class="pact" style="margin-left:10px" onclick="updateNow(this)">Update now</button>`+updTestsPick()
      :d.can_switch?` <button class="pact" style="margin-left:10px" onclick="updateNow(this,true)">Switch to ${esc(d.tracks||d.branch||'')} and update</button>`+updTestsPick()
        +`<div class="mut" style="margin-top:4px">This copy is on ${esc(d.on_branch||'another branch')}. Updating checks out ${esc(d.tracks||d.branch||'')} first.</div>`
      :`<div class="mut" style="margin-top:4px">${esc(d.blocked_reason||'')}</div>`;
    el.innerHTML=head+act+btn+ch+verRollback(d);
  }else{
    /* "Up to date" has to say up to date WITH WHAT. A checkout sitting on another
       branch is the commonest reason a push seems to have no effect, and it was
       invisible here: the panel compared against a branch this copy is not on and
       reported the good news. */
    const where=d.mismatch
      ? `up to date with ${esc(d.tracks||'')}, but this copy is on ${esc(d.on_branch||'another branch')}`
      : (d.latest?`up to date with ${esc(d.tracks||'')}`:'not checked yet');
    el.innerHTML=`<b>${esc(d.current||'?')}</b>${d.build?` <code class="mut">${esc(d.build)}</code>`:''} `
      +(d.older&&!d.error?updOlderHTML(d):`<span class="mut">${d.error?esc(d.error):where}</span>`)+btn+verRollback(d);
  }
}
/* A 32-bit Pi is told it is deprecated, or that this is the last version it can run (oldpi.py). */
function verOldPi(d){
  const o=d&&d.oldpi;if(!o||!o.line)return '';
  return `<div class="mut" style="margin-top:6px;color:${o.too_old?'var(--err,#e5484d)':'var(--warn,#d9a400)'}">${esc(o.line)}</div>`;
}
/* The last update can be taken back while it is still what this copy runs. */
function verRollback(d){
  const r=d&&d.rollback;if(!r)return '';
  const when=r.at?new Date(r.at*1000).toLocaleString([],{dateStyle:'medium',timeStyle:'short'}):'';
  return `<div class="upd-back"><span class="mut">Updated${when?' '+esc(when):''}${r.version?' from '+esc(r.version):''}${r.branch?' on '+esc(r.branch):''}.</span>
    <button class="endbtn" onclick="updateRollback(this,'${jsq(r.to)}','${jsq(r.version||r.to)}')">Roll back to ${esc(r.version||r.to)}</button></div>`;
}
async function updateRollback(btn,to,label){
  if(!confirm('Roll back to '+label+' ('+to+')? Bento restarts on the older code. Your data stays, and you can update again later.'))return;
  btn.disabled=true;btn.textContent='Rolling back…';
  try{
    const r=await fetch('/api/update/rollback',{method:'POST'});
    const d=await r.json().catch(()=>({}));
    if(!d.ok){btn.disabled=false;btn.textContent='Roll back';toast(d.error||'could not roll back')}
    else toast('Rolling back to '+label+'. This page comes back on its own.');
  }catch(e){/* the server restarts mid-request on success */}
}
/* How much an update checks before it stands (updates.TEST_LEVELS). Quick is seconds and the
   default; the whole suite took minutes, and much longer on a Pi. Kept per browser. */
var UPD_TESTS=[['quick','Quick check'],['none','No tests'],['full','Full tests (minutes)']];
function updTests(){let v='';try{v=localStorage.getItem('update.tests')||''}catch(e){}
  return UPD_TESTS.some(x=>x[0]===v)?v:'quick'}
function updTestsSet(v){try{localStorage.setItem('update.tests',v)}catch(e){}}
function updTestsPick(){const cur=updTests();
  return ` <select class="upd-tests" aria-label="Tests before the update stands" title="Quick check: the new version starts and a few tests pass, in seconds. Full tests run the whole suite."
    onchange="updTestsSet(this.value)">${UPD_TESTS.map(([v,l])=>`<option value="${v}"${v===cur?' selected':''}>${l}</option>`).join('')}</select>`}
async function updateNow(btn,sw){
  if(sw&&!confirm('Check out the branch updates track, then update? Your own uncommitted changes would stop it, so nothing of yours is overwritten.'))return;
  btn.disabled=true;btn.textContent='Updating…';
  try{
    const r=await fetch('/api/update',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...(sw?{switch:true}:{}),tests:updTests()})});
    const d=await r.json();
    if(!d.ok&&d.error){btn.disabled=false;btn.textContent='Try again';toast(d.error,{kind:'err'});
      // the socket's update_done carries the same refusal: said once (updateFailed)
      if(typeof UPD_FAILED!=='undefined'){UPD_FAILED.msg=String(d.error);UPD_FAILED.at=Date.now()}}
  }catch(e){/* the server restarts mid-request on success — update_done is the real signal */}
}
/* The same two coupled selects as the chat header, painted from the same
   `/api/brains` state — executor, then one of ITS models. It used to be one
   select with engines in an optgroup above the models, and both halves marked
   their own selection: with Claude Code as the engine and a Gemini model still
   in config, TWO options carried `selected` and the browser kept the last one,
   so the control read "gemini" while the machine forwarded to Claude Code. */
async function paintModelPicker(refresh){
  const sel=document.getElementById('s-model'),ex=document.getElementById('s-brain');
  if(!sel&&!ex)return;
  const btn=document.getElementById('s-model-refresh');
  const count=document.getElementById('s-model-count');
  if(refresh&&btn){btn.disabled=true;btn.textContent='↻ Asking…'}
  if(refresh&&count)count.textContent='asking each provider…';
  // A refresh is a real round trip to every enabled provider, so it is asked for
  // rather than done on every repaint — a Settings tab that stalled behind three
  // network calls would be worse than a list that is a minute old.
  try{
    // refresh=1 rather than a cache-buster: the probes are cached SERVER-side
    // (each one is a process), so only an explicit ask should pay for them.
    const d=await (await fetch('/api/brains'+(refresh?'?refresh=1':''))).json();
    if(d&&d.executors)BRAINS=d;
  }catch(e){}
  if(btn){btn.disabled=false;btn.textContent='↻ Refresh'}
  const list=BRAINS.executors||[],cur=BRAINS.current||{};
  if(ex){
    const grp=(label,kind)=>{
      const items=list.filter(e=>e.kind===kind);
      if(!items.length)return '';
      return `<optgroup label="${esc(label)}">`+items.map(e=>
        `<option value="${esc(e.id)}"${e.id===cur.executor?' selected':''}${e.available?'':' disabled'}>`
        +esc(e.name)+(e.available?(e.detail?' · '+esc(e.detail):''):' · '+esc(e.reason||'not available'))
        +'</option>').join('')+'</optgroup>';
    };
    const none=cur.executor?'':'<option value="" selected>Nothing set</option>';
    ex.innerHTML=none+grp('Models, answered by '+((cfg&&cfg.agent_name)||'Bento'),'provider')
                +grp('Other agents','agent');
  }
  const chosen=list.find(e=>e.id===cur.executor);
  if(sel){
    const mods=(chosen&&chosen.models)||[];
    sel.innerHTML=mods.length?mods.map(m=>
      `<option value="${esc(m.id)}"${m.id===cur.model?' selected':''}>${esc(m.name||m.id)}</option>`).join('')
      :`<option value="">No models yet. Add a key in AI providers, or download one under This computer</option>`;
    // A model set in config that the providers no longer offer must stay visible
    // and selected, or opening Settings would silently look like something else
    // is answering.
    if(cur.model&&!mods.some(m=>m.id===cur.model))
      sel.insertAdjacentHTML('afterbegin',`<option value="${esc(cur.model)}" selected>${esc(cur.model)} (not currently offered)</option>`);
    sel.disabled=!mods.length;
  }
  // What was actually found, per executor — the answer to "did adding that key
  // work?" and "did my pull land?", which the picker alone cannot give.
  if(count){
    const provs=list.filter(e=>e.kind==='provider'&&e.available);
    const n=provs.reduce((s,e)=>s+e.models.length,0);
    const per=provs.map(e=>`${esc(e.id)} ${e.models.length}`).join(' · ');
    const agents=list.filter(e=>e.kind==='agent'&&e.available).map(e=>esc(e.name));
    count.innerHTML=n?`<b>${n}</b> model${n===1?'':'s'}: ${per}`
                     :`None found. Switch on a provider in <a href="#" onclick="settingsGo('ai','Providers');return false">AI providers</a> or pull one in <a href="#" onclick="openApp('models');return false">This computer</a>`;
    count.innerHTML+=agents.length?` · agents here: ${agents.join(', ')}`
      :` · no other agents on. See <a href="#" onclick="settingsGo('ai','Installed agents');return false">AI providers</a>`;
  }
}
async function pickExecutor(id){
  if(!id)return;
  const ex=(BRAINS.executors||[]).find(e=>e.id===id);
  if(await setBrain(id,ex?ex.model:''))paintModelPicker();
  if(typeof paintEngineSelect==='function'&&document.getElementById('s-engine'))renderExecutors();
}
async function pickModel(id){
  const cur=(BRAINS.current||{}).executor;
  if(!cur)return;
  if(await setBrain(cur,id)){paintModelPicker()}
}
async function saveSettings(){
  // only the open category is in the DOM, so save exactly what is on screen —
  // reading a field from a hidden tab would throw and lose the whole save
  const el=id=>document.getElementById(id);
  const val=id=>{const e=el(id);return e?e.value:undefined};
  const on=id=>{const e=el(id);return e?e.checked:undefined};
  const list=id=>{const v=val(id);return v===undefined?undefined:v.split(',').map(x=>x.trim()).filter(Boolean)};
  const put=(o,k,v)=>{if(v!==undefined&&v!=='')o[k]=v;return o};
  const prov=(key,idOn,idKey,idModels,idUrl)=>{
    const o={};
    if(on(idOn)!==undefined)o.enabled=on(idOn);
    const k=val(idKey);
    if(k!==undefined&&k!==''&&!k.startsWith('•'))o.api_key=k;   // masks are display-only
    if(list(idModels)!==undefined)o.models=list(idModels);
    if(idUrl&&val(idUrl)!==undefined)o.base_url=val(idUrl);
    return Object.keys(o).length?o:undefined;
  };
  if(el('v-tts')){
    VOICE.tts=on('v-tts');VOICE.voice=val('v-voice')||'';
    VOICE.rate=+val('v-rate')||1;VOICE.lang=(val('v-lang')||'').trim()||'en-IN';
    if(el('v-agents'))VOICE.agents=on('v-agents');
    if(el('v-live'))VOICE.live=on('v-live');
    saveVoice();
  }
  const patch={};
  put(patch,'workspace',val('s-workspace'));
  if(val('s-steps')!==undefined)patch.max_steps=+val('s-steps')||25;
  if(val('s-name')!==undefined)patch.agent_name=(val('s-name')||'').trim()||'Bento';
  /* NOT folders: this page no longer edits them, and sending the key at all
     would send an empty list and silently unshare everything. */
  if(on('s-sb-on')!==undefined)patch.sandbox={enabled:on('s-sb-on'),root:(val('s-sb-root')||'').trim()};
  if(val('s-taint')!==undefined||on('s-audit-strict')!==undefined){
    patch.security={};
    if(val('s-fetch-allow')!==undefined)patch.security.fetch_allow=list('s-fetch-allow');
    if(val('s-taint')!==undefined)patch.security.taint=val('s-taint');
    if(on('s-audit-strict')!==undefined)patch.security.audit_fail_closed=on('s-audit-strict');
  }
  if(val('s-hist-compact')!==undefined)patch.history={compact:val('s-hist-compact')!=='off'};
  const providers={};
  const add=(k,v)=>{if(v)providers[k]=v};
  add('ollama',val('s-ollama-url')!==undefined?{base_url:val('s-ollama-url')}:undefined);
  add('anthropic',prov('anthropic','s-ant-on','s-ant-key','s-ant-models'));
  add('openai',prov('openai','s-oai-on','s-oai-key','s-oai-models'));
  add('openrouter',prov('openrouter','s-or-on','s-or-key','s-or-models'));
  add('custom',prov('custom','s-cus-on','s-cus-key','s-cus-models','s-cus-url'));
  add('google',prov('google','s-goo-on','s-goo-key','s-goo-models'));
  add('groq',prov('groq','s-groq-on','s-groq-key','s-groq-models'));
  if(Object.keys(providers).length)patch.providers=providers;
  if(val('s-build-model')!==undefined)patch.build={model:val('s-build-model')};
  if(val('s-img-prov')!==undefined)patch.image={provider:val('s-img-prov'),model:(val('s-img-model')||'').trim()};
  if(val('s-vid-prov')!==undefined)patch.video={provider:val('s-vid-prov'),resolution:val('s-vid-res'),model:(val('s-vid-model')||'').trim()};
  const ght=(val('s-gh-token')||'').trim();
  if((ght&&!ght.startsWith('•'))||val('s-gh-user')!==undefined)
    patch.github={...(ght&&!ght.startsWith('•')?{token:ght}:{}),username:(val('s-gh-user')||'').trim()};
  /* `s-engine` is NOT read here: it applies the moment it changes, through
     /api/brain, so the executor and its model are written together. Sending it
     again with the page-wide Save is a second writer for one setting, and the
     one that wins is whichever ran last. */
  if(on('s-upd-on')!==undefined)patch.updates={enabled:on('s-upd-on')};
  const urp=document.getElementById('s-upd-repo'),ubr=document.getElementById('s-upd-branch');
  if(urp||ubr){patch.updates=patch.updates||{};
    if(urp&&urp.value.trim())patch.updates.repo=urp.value.trim();
    if(ubr&&ubr.value.trim())patch.updates.branch=ubr.value.trim();}
  // Executors: the tool list is checkboxes rather than a field, so it is read
  // from the DOM directly. Only present when the Executors tab is on screen.
  if(document.getElementById('s-exec-ws')!==null){
    patch.executors={claude_code:{
      workspace:(val('s-exec-ws')||'').trim(),
      model:(val('s-exec-model')||'').trim(),
      budget_usd:Number(val('s-exec-budget')||2),
      tools:[...document.querySelectorAll('[data-tool]')].filter(i=>i.checked).map(i=>i.dataset.tool),
      allow_source:on('s-exec-src'),
      ...(el('s-exec-nojail')?{unjailed_ok:on('s-exec-nojail')}:{}),
      ...(el('s-exec-accounts')?{shell_for_accounts:on('s-exec-accounts')}:{}),
    }};
  }
  if(!Object.keys(patch).length){if(el('v-tts'))setSavedMark(true);return}
  let ok=false;
  let why='';
  try{const r=await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(patch)});ok=r.ok;if(!ok)why=(await r.json().catch(()=>({}))).error||''}catch(e){}
  setSavedMark(ok);
  if(!ok){toast(why?'could not save: '+why:'could not save that setting');return}
  loadModels();loadConfig();
}
/* Settings save themselves. There used to be one Save at the foot of every tab, and
   it covered only some of what was on screen: autonomy, the brain, the theme and the
   team switches applied at once, channels and accounts had a Save of their own, and a
   name typed and then left for another tab was silently lost. Now a field that
   saveSettings reads saves when it is committed (a switch flipped, a list picked, a box
   left), and the header says Saved. saveSettings reads the whole pane synchronously
   before its first await, so a field committed by clicking another tab is still in the
   page when it is read. Cards with a form of their own (a channel, a mail account, the
   locale) keep their own button: those talk to another service and can be refused. */
var SET_AUTO=/^(s-(workspace|steps|name|sb-on|sb-root|taint|fetch-allow|audit-strict|hist-compact|ollama-url|ant-|oai-|or-|cus-|goo-|groq-|build-model|img-|vid-|gh-|upd-on|upd-repo|upd-branch|exec-)|v-(tts|voice|rate|lang|agents|live)$)/;
function setAutoSave(e){
  const t=e&&e.target;if(!t)return;
  if(!(t.dataset&&t.dataset.tool)&&!SET_AUTO.test(t.id||''))return;
  saveSettings();
}
function setSavedMark(ok){
  const m=document.getElementById('set-saved');if(!m)return;
  m.textContent=ok?'✓ Saved':'Not saved';m.className='set-saved on '+(ok?'ok':'err');
  clearTimeout(m._t);m._t=setTimeout(()=>m.classList.remove('on'),ok?1600:5000);
}


/* ---- shortcut editor: click a row, press the keys ---- */
let SC_REC=null;
function scRender(){
  const box=$('#sc-list');if(!box)return;
  box.innerHTML=scBindable().map(name=>{
    const sc=SHORTCUTS[name];
    return `<div class="sc-row" data-n="${esc(name)}">
      <span class="sc-l">${esc(sc.label||name)}${sc.session?'<em>session</em>':''}</span>
      <button class="sc-k" title="${esc(sc.keys||'')}">${esc(scLabel(name)||'—')}</button></div>`;
  }).join('');
  box.querySelectorAll('.sc-row').forEach(r=>{
    r.querySelector('.sc-k').onclick=()=>scRecord(r.dataset.n,r.querySelector('.sc-k'));
  });
}
function scRecord(name,btn){
  if(SC_REC&&SC_REC.btn)SC_REC.btn.classList.remove('rec');
  SC_REC={name,btn};btn.classList.add('rec');btn.textContent='press keys…';
  const done=e=>{
    e.preventDefault();e.stopPropagation();
    if(e.key==='Escape'){cancel();return}
    if(['Control','Alt','Shift','Meta'].includes(e.key))return;      // wait for a real key
    const parts=[];
    if(e.ctrlKey)parts.push('Ctrl');
    if(e.altKey)parts.push('Alt');
    if(e.shiftKey)parts.push('Shift');
    if(e.metaKey)parts.push('Meta');
    let k=e.key;
    if(e.code==='Space')k='Space';
    else if(k.length===1)k=k.toUpperCase();
    parts.push(k);
    const keys=parts.join('+');
    const clash=scBindable().find(n=>n!==name&&SHORTCUTS[n].keys===keys);
    SHORTCUTS[name].keys=keys;
    cleanup();
    scSave().then(()=>{scRender();toast(clash?`${keys} set. It was also ${SHORTCUTS[clash].label}`:`${keys} set`)});
  };
  const cancel=()=>{cleanup();scRender()};
  const cleanup=()=>{window.removeEventListener('keydown',done,true);SC_REC=null};
  window.addEventListener('keydown',done,true);
}
async function scSave(){
  const out={};scBindable().forEach(n=>out[n]=SHORTCUTS[n].keys);
  cfg.shortcuts=out;
  try{
    await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({shortcuts:out})});
    scApplySession(true);
  }catch(e){toast('could not save shortcuts')}
}
async function scReset(){
  SHORTCUTS=JSON.parse(JSON.stringify(SC_DEFAULTS));
  await scSave();scRender();toast('shortcuts restored');
}
async function scApplySession(quiet){
  try{
    const r=await fetch('/api/shortcuts/apply',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
    const d=await r.json();
    if(!quiet)toast(d.message||(d.ok?'session shortcuts applied':'not in session mode'));
  }catch(e){if(!quiet)toast('could not reach the session')}
}

/* ---- locale editor ---- */
let LOCALE=null;
async function locRender(){
  const box=$('#loc-box');if(!box)return;
  try{LOCALE=await (await fetch('/api/locale')).json()}
  catch(e){box.innerHTML=pRow('Locale','<span class="mut">could not read it</span>');return}
  const lo=LOCALE.locale, det=LOCALE.detected;
  const countries=Object.entries(LOCALE.countries).sort((a,b)=>a[1].localeCompare(b[1]));
  box.innerHTML=[
    pRow('Country / region',
      pSelect('loc-country',[['','Not set'],...countries.map(([c,n])=>[c,`${n} (${c})`])],lo.country),
      {desc:'Sets what “local” means for news, prices, holidays and sport.',f:'country region locale'}),
    pRow('Timezone',pSelect('loc-tz',[['','Not set'],...LOCALE.timezones.map(t=>[t,t])],lo.timezone),
      {desc:'Used for anything like “today” or “tonight”.',f:'timezone clock time'}),
    pRow('Language',pText('loc-lang',lo.language||'','en-IN'),{f:'language locale'}),
    pRow('City',pText('loc-city',lo.city||'','Bengaluru'),{desc:'Optional. Makes weather and local answers more precise.',f:'city location'}),
    pRow('Units',pSelect('loc-units',[['metric','Metric'],['imperial','Imperial']],lo.units),{f:'units metric imperial'}),
    pRow('Clock',pSelect('loc-clock',[['24h','24-hour'],['12h','12-hour']],lo.clock),{f:'clock 12 24 hour'}),
    pRow('Detected on this machine',
      `<button class="endbtn" onclick="locUseDetected()">Use detected</button>`,
      {desc:[det.country,det.timezone,det.language].filter(Boolean).map(esc).join(' · ')||'Nothing detected.',f:'detected locale'}),
    pRow('Apply',`<button class="pact" onclick="locSave()">Save locale</button>`,
      {desc:esc(LOCALE.describe.split('.')[0])+'.',f:'save locale apply session'}),
  ].join('');
}
async function locSave(){
  const payload={country:$('#loc-country').value,timezone:$('#loc-tz').value,
    language:$('#loc-lang').value.trim(),city:$('#loc-city').value.trim(),
    units:$('#loc-units').value,clock:$('#loc-clock').value};
  await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({locale:payload})});
  const r=await (await fetch('/api/locale/apply',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})).json();
  await loadConfig();tickClock();locRender();
  toast(r.message||'locale saved');
}
async function locUseDetected(){
  await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({locale:{country:'',timezone:'',language:'',city:'',units:'',clock:''}})});
  await loadConfig();tickClock();locRender();toast('using the machine\'s own locale');
}

/* ---- Executors: agents already on this machine that AgentOS can delegate to ----
   Availability is a live probe rather than config, so this panel is rendered
   after the tab paints. Every control here widens or narrows the envelope a
   delegated run gets, and the sentence under the switch always states the
   envelope in full — picking "Claude Code" in Chat should never be a blind grant. */
async function renderExecutors(){
  const box=document.getElementById('exec-list');if(!box)return;
  var d=null;
  try{d=await (await fetch('/api/executors')).json()}catch(e){}
  /* The engine list, from the roster. Every executor this OS knows appears —
     installed or not — because a brain you could have is a fact you need in
     order to choose, and hiding it reads as "this OS cannot". */
  paintEngineSelect(d);
  /* A card per executor that is NOT installed, with its licence and the exact
     command. Rendered before the Claude Code detail below so the offers are not
     buried under one executor's tool checkboxes. */
  /* One row per agent that is not installed: its name, one line on what it is, and
     Install with the exact command behind the ⓘ (and in the button's title), so the
     command is still read before anything runs. They were a card each, with the whole
     install script printed in it, and four of them buried the one that is installed. */
  const first=t=>{const m=String(t||'').match(/^.*?[.!?](\s|$)/);return (m?m[0]:String(t||'')).trim()};
  const offerRows=((d&&d.roster)||[]).filter(r=>!r.builtin&&!r.installed).map(r=>{
    const off=r.install||{};
    const rest=String(r.what||'').slice(first(r.what).length).trim();
    const how=off.command?`Install runs ${off.command}${off.available?'':'. '+(off.reason||'It is not available here')}`
      :'There is no installer for it here. Install it yourself and it shows up.';
    const more=[rest,r.why_not&&r.why_not!=='not installed'?r.why_not:'',how,'Licence: '+(r.licence||'unknown')].filter(Boolean).join(' ');
    const btns=(off.command?`<button class="endbtn" title="${esc(off.command)}" onclick="execInstallComponent('${jsq(r.id)}',this)">Install</button>`:'')
      +(r.docs?`<button class="endbtn" onclick="openInBrowser('${jsq(r.docs)}')">Docs</button>`:'');
    return pRow(r.title,btns||'<span class="mut">install it yourself</span>',
      {desc:esc(first(r.what))+` <span class="chdot">${esc(r.licence||'licence unknown')}</span>`,more,f:'install executor '+r.id+' '+r.title});
  });
  const offers=offerRows.length?pGroup('Not installed here',offerRows,{f:'install executors agents not installed'}):'';
  /* Into their own container, replaced rather than appended: `insertAdjacentHTML`
     on the panel put a second copy of every offer on screen each time this
     re-ran (and it re-runs after an install, which is exactly when somebody is
     looking at it). */
  const obox=document.getElementById('exec-offers');
  if(obox)obox.innerHTML=offers;
  const ex=d&&(d.executors||[]).find(e=>e.id==='claude_code');
  if(!ex){box.innerHTML=obox?'<p class="mut">could not read executors</p>'
                            :(offers||'<p class="mut">could not read executors</p>');return}
  if(!ex.available){
    /* "Not installed" used to end here, which is a dead end wearing an honest
       sentence. The exact command is shown before anything runs, and the button
       runs that command — nothing is installed without agreeing to it. */
    box.innerHTML=`<h3>Claude Code</h3><p class="mut">${esc(ex.reason||'not available')}</p>
      ${ex.install_cmd?`
        <div class="ghint">${esc(ex.install_note||'')}</div>
        ${pRow('Install it',`<button class="endbtn" id="exec-inst"
             onclick="execInstall()">Install Claude Code</button>`,
          {desc:`Runs <code>${esc(ex.install_cmd)}</code> in your own account, without sudo.`,
           f:'install claude code executor'})}
        <pre id="exec-instlog" class="exec-log" hidden></pre>`:''}
      ${ex.install?`<p class="mut"><button class="endbtn" onclick="openInBrowser('${jsq(ex.install)}')">Read the docs</button></p>`:''}`;
    return;
  }
  const c=ex.config||{}, tools=c.tools||[];
  const tool=(name,desc)=>`<label class="exec-tool"><input type="checkbox" data-tool="${name}" ${tools.indexOf(name)>=0?'checked':''}> <b>${name}</b> <span class="mut">${esc(desc)}</span></label>`;
  /* How a delegated run is paid for. "Delegate this turn" reads as free when it
     is a subscription and as nothing at all when it is a metered key, and those
     are very different things to click — so it is stated before the switch. */
  const b=ex.billing||{};
  const bill=b.detail?`<div class="ghint bill ${esc(b.mode||'')}">${
    {subscription:'◆',api:'$',none:'!'}[b.mode]||'·'} ${esc(b.detail)}${
    (b.stripped||[]).length?` <span class="mut">(${esc(b.stripped.join(', '))} is set in the environment but is not passed to it)</span>`:''}</div>`:'';
  box.innerHTML=`<h3>Claude Code <span class="mut">${esc(String(ex.version||'').replace(/\s*\(Claude Code\)\s*$/i,''))}</span></h3>
    <div class="ghint">${esc(ex.what||'')}</div>${ex.signin_hidden?'':bill}
    ${ex.needs_signin?`<div class="ghint bill none">! Installed, but nobody is signed in yet. Run <code>${esc(ex.signin_cmd||'claude')}</code> once in a terminal.</div>`:''}
    ${ex.signin_hidden?`<div class="ghint bill none">! It can't sign in inside the sandbox here. ${pInfo(ex.signin_words||'')}</div>`:''}
    ${pRow('Folder',pText('s-exec-ws',c.workspace),
      {desc:'The only folder it can read or write.',
       more:'The same folder and tools also apply to Antigravity CLI and Codex when one of them is the brain.',f:'executor workspace folder antigravity agy codex'})}
    ${pRow('Let it work on Bento itself',pSwitch('s-exec-src',c.allow_source),
      {desc:`Also gives it the Bento source at <code>${esc(ex.source_root||'')}</code>, so it can fix the OS itself.`,
       more:'Off until you turn it on. It’s told how the UI is built and that the tests must pass.',
       f:'executor agentos source develop self edit'})}
    ${pRow('Model',pText('s-exec-model',c.model,'its own default'),
      {desc:'Leave empty to let Claude Code choose.',more:'It signs in with its own account, separate from your Bento provider keys.',f:'executor model'})}
    ${pRow(b.mode==='subscription'?'Work limit':'Spend limit',
      pText('s-exec-budget',c.budget_usd,'','number'),
      {desc:b.mode==='subscription'
        ? 'A guard against runaway work. Your subscription isn’t billed per token.'
        : 'The most one run can spend, in US dollars. Claude Code enforces it.',
       more:b.mode==='subscription'?'Claude Code stops when its estimated cost reaches this. Ask it to carry on and it picks up where it stopped.':'',
       f:'executor budget cost limit work'})}
    ${pRow('Allowed tools',`<div class="exec-tools">
        ${tool('Read','read files')}${tool('Glob','find files')}${tool('Grep','search text')}
        ${tool('WebSearch','search the web')}${tool('WebFetch','read a page')}
        ${tool('Write','create files')}${tool('Edit','change files')}${tool('Bash','run commands')}
      </div>`,{stack:true,desc:'Anything left unticked can’t be used.',more:'You choose these before a run starts. This version of Claude Code can’t ask you for approval call by call.',f:'executor allowed tools permissions'})}
    ${ex.jail&&!ex.jail.ok?pRow('Allow its shell with no jail',pSwitch('s-exec-nojail',c.unjailed_ok),
      {desc:'Without a jail, its shell can reach everything you can.',
       more:esc(ex.jail.why||''),f:'executor jail sandbox bubblewrap shell'}):''}
    ${ex.accounts&&ex.jail&&ex.jail.ok?pRow('Let other accounts use its shell',pSwitch('s-exec-accounts',c.shell_for_accounts),
      {desc:'Their turns could read this machine’s Claude sign-in.',
       more:'The shell runs in a jail, but it shares that jail with the CLI, so the sign-in is in reach.',f:'executor jail accounts shell'}):''}
    <div class="ghint" id="exec-envelope">${esc(ex.envelope||'')}</div>`;
  const refresh=()=>{
    const t=[...box.querySelectorAll('[data-tool]')].filter(i=>i.checked).map(i=>i.dataset.tool);
    const writes=t.some(x=>x==='Write'||x==='Edit'||x==='Bash');
    const e=document.getElementById('exec-envelope');
    if(e)e.textContent=`Claude Code in ${document.getElementById('s-exec-ws').value} with `
      +(t.join(', ')||'no tools')+(writes?' (can change files and run commands)':' (read-only)')
      +`, up to $${Number(document.getElementById('s-exec-budget').value||0).toFixed(2)}`;
  };
  box.querySelectorAll('[data-tool],#s-exec-ws,#s-exec-budget').forEach(i=>{
    i.onchange=refresh;i.oninput=refresh;
  });
}

/* Installing is a visible act: the command was shown, the output streams here,
   and the panel re-probes when it finishes rather than claiming success. */
/* One list, three places it is rendered — here, in AI providers and in Chat. All
   three read /api/executors or /api/models, so none of them names an executor. */
function paintEngineSelect(d){
  const sel=document.getElementById('s-engine'); if(!sel)return;
  const cur=(cfg&&cfg.engine)||'aria';
  const rows=((d&&d.roster)||[]);
  if(!rows.length)return;                       // leave "checking…" rather than lie
  sel.innerHTML=rows.map(r=>{
    const label=r.builtin?((cfg.agent_name||'Bento')+' (the built-in agent)')
      :r.installed?(r.title+(r.version?' · '+r.version:''))
      :(r.title+' · '+(r.why_not||'not installed'));
    return `<option value="${esc(r.id)}"${r.id===cur?' selected':''}${
      r.installed?'':' disabled'}>${esc(label)}</option>`;
  }).join('');
}

/* Choosing here goes through /api/brain like every other brain change, so the
   model that executor should run on is written in the same breath. "aria" means
   "stop forwarding": the machine goes back to answering with whichever provider
   model it was last on, which is the only reading of that choice that leaves it
   ABLE to answer. */
async function pickEngine(id){
  if(!id)return;
  const list=BRAINS.executors||[];
  const target=id==='aria'
    ? (list.find(e=>e.kind==='provider'&&e.id===(BRAINS.current||{}).executor)
       ||list.find(e=>e.kind==='provider'&&e.available))
    : list.find(e=>e.id===id);
  if(!target)return toast(id==='aria'
    ?'no provider model to fall back to. Add a key or pull one first'
    :'that executor is not on this machine');
  if(await setBrain(target.id,target.model)){renderExecutors();paintModelPicker()}
}

/* Install any executor from the components catalogue. `execInstall` below is the
   Claude-Code-specific path that predates the roster and still serves its card;
   this one takes the id, so a new executor needs no new function. */
async function execInstallComponent(id,btn){
  const was=btn?btn.textContent:'';
  if(btn){btn.disabled=true;btn.textContent='Installing…'}
  try{
    const r=await fetch('/api/components/install',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({id})});
    const d=await r.json();
    toast(d.ok?('✓ '+(d.message||'installed')):(d.message||'could not install'));
    if(d.ok){await loadModels();renderExecutors()}
  }catch(e){toast('could not reach the server')}
  finally{if(btn){btn.disabled=false;btn.textContent=was}}
}

async function execInstall(){
  const btn=document.getElementById('exec-inst'), log=document.getElementById('exec-instlog');
  if(btn){btn.disabled=true;btn.textContent='Installing…'}
  if(log){log.hidden=false;log.textContent='starting…\n'}
  try{
    const r=await fetch('/api/executors/install',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({id:'claude_code'})});
    const d=await r.json();
    if(log){log.textContent+=(d.message||'')+'\n'}
    toast(d.ok?'✓ '+(d.message||'installed'):(d.message||'could not install'));
    if(d.ok)renderExecutors();
  }catch(e){ toast('could not reach the server') }
  finally{ if(btn){btn.disabled=false;btn.textContent='Install Claude Code'} }
}
/* Progress lines from the installer, broadcast so every open surface sees them. */
function execInstallLine(ev){
  const log=document.getElementById('exec-instlog');
  if(!log)return;
  log.hidden=false;
  if(ev.line){log.textContent+=ev.line+'\n';log.scrollTop=log.scrollHeight}
}

/* ---- channels: every way in, who may use it, and how far it is trusted ----
   Each card saves on its own (PUT /api/channels/<id>) rather than through the
   page-wide Save, because a channel is a self-contained decision and because the
   server answers with why it refused — "still needs Bot token", "that one shares
   a gate with This window" — which is worth showing next to the control that
   caused it rather than as one page-level error. */
var CHAN_POSTURES=[];
async function renderChannels(){
  const box=document.getElementById('chan-list');if(!box)return;
  var d=null;
  try{d=await (await fetch('/api/channels')).json()}catch(e){}
  if(!d||!d.channels){box.innerHTML='<p class="mut">could not read channels</p>';return}
  CHAN_POSTURES=d.postures||[];
  /* The ones you set up first (Telegram, WhatsApp, Remote): they were below five
     built-in cards that are always on and have nothing to fill in, so the page opened
     on the part nobody came for. */
  const own=d.channels.filter(c=>!c.builtin),built=d.channels.filter(c=>c.builtin);
  var html=`<h3 class="chsec">Authorization</h3><div class="pgroup chan" id="chan-auth"><p class="mut">checking…</p></div>`
    +`<h3 class="chsec">Approvals</h3><div class="pgroup chan" id="chan-approvals"><p class="mut">checking…</p></div>`
    +`<h3 class="chsec">Goals and missions</h3><div class="pgroup chan" id="chan-news"><p class="mut">checking…</p></div>`
    +`<h3 class="chsec">Notifications</h3><div id="chan-push"></div>`
    +(own.length?`<h3 class="chsec">Ways to reach it</h3>`+own.map(chanCard).join(''):'')
    +(built.length?`<h3 class="chsec">Built in <span class="mut">always on</span></h3>`+built.map(chanCard).join(''):'');
  box.innerHTML=html;
  if(typeof waPanel==='function'&&document.getElementById('wa-extra'))waPanel();
  if(typeof chanAuthPaint==='function')chanAuthPaint();
  if(typeof chanApprovalsPaint==='function')chanApprovalsPaint();
  if(typeof chanNewsPaint==='function')chanNewsPaint();
  if(typeof pushCard==='function')pushCard(document.getElementById('chan-push'));
}
function chanCard(c){
  const dot={on:'ok',off:'mut',needs:'warn'}[c.status]||'mut';
  const fields=(c.fields||[]).map(f=>pRow(f.label,
      f.secret?pSecret(`ch-${c.id}-${f.key}`,!!(c.set||{})[f.key],'••••',f.placeholder)
              :pText(`ch-${c.id}-${f.key}`,(c.values||{})[f.key],f.placeholder),
      {desc:f.help,f:c.id+' '+f.label})).join('');
  /* Postures are per IO gate. Channels that share a gate say whose posture they
     follow instead of showing a select that would never be consulted. */
  const posture=c.own_gate
    ? pRow('Permissions',pSelect(`ch-${c.id}-posture`,
        CHAN_POSTURES.map(p=>[p.id,p.label]),c.posture),
        {desc:(CHAN_POSTURES.find(p=>p.id===c.posture)||{}).help||'',
         f:c.id+' permissions posture autonomy'})
    : pRow('Permissions',`<span class="mut">follows ${esc(c.posture_from||'another channel')}</span>`,
        {desc:`Same rules as that channel: ${esc(c.posture_label)}.`,
         f:c.id+' permissions'});
  // a built-in channel is always on, and its heading's chip already says so
  const onoff=c.builtin?''
    : pRow('Switched on',pSwitch(`ch-${c.id}-on`,c.enabled),{f:c.id+' enable'});
  // who may talk to it: the people who wrote, each one switched on or off in its own app
  const people=c.id==='telegram'?pRow('Who can talk to it',
      `<button class="endbtn" onclick="openApp('telegram')">People</button>`,
      {desc:'Everyone who wrote to your bot, each one allowed or blocked.',
       more:'When somebody new writes, you get Allow and Block buttons on Telegram and an Allow on the desktop. To let somebody in before they write, add their @username or chat id under Also allow.',
       f:c.id+' allow people authorize authorise users who can talk'}):'';
  /* The walkthrough, open exactly when it is needed. "Create a bot with @BotFather
     and paste its token" is a fine label for the BOX; it is not instructions, and it
     assumes you know BotFather is a Telegram account you message, that /newbot
     exists, and that pairing afterwards is a separate act nobody mentioned.
     `status==='needs'` is the honest trigger: unfilled channels teach, a working one
     folds itself away rather than nagging. */
  // open only for a channel you switched on that still needs something: a channel
  // nobody has turned on is not waiting for anything, and six steps open read as a wall
  const steps=(c.setup||[]).length?`<details class="chsteps" ${c.status==='needs'&&c.enabled?'open':''}>
      <summary>How to set this up (${(c.setup||[]).length} steps)</summary>
      ${/* md() rather than a second inline-markdown pass: it escapes first, and it
            is what renders **bold** and `code` everywhere else in the OS. The <p>
            it wraps a single line in is styled flat below. */''}
      <ol>${c.setup.map(s=>`<li>${md(s)}</li>`).join('')}</ol>
    </details>`:'';
  return `<div class="pgroup chan" data-f="channel ${esc(c.id)} ${esc(c.title)}">
    <h3>${esc(c.title)} <span class="chdot ${dot}">${esc(c.detail)}</span></h3>
    <div class="ghint">${esc(c.what)}</div>
    ${pRow('Who can use it',`<span class="mut">${esc(c.reach)}</span>`,
      {desc:c.reach_panel?`Change that in ${esc(c.reach_panel)}.`:'',f:c.id+' who reach access'})}
    ${steps}
    ${onoff}${posture}${fields}${people}
    ${c.note?`<div class="ghint mut">${esc(c.note)}</div>`:''}
    ${/* WhatsApp's two facts a form cannot hold: the callback URL Meta needs, and
         whether the 24-hour window is open. Filled by waPanel() after render. */''}
    ${c.id==='whatsapp'?'<div id="wa-extra" class="wa-extra"></div>':''}
    ${(c.scoped_grants?`<div class="ghint mut">${c.scoped_grants} permission rule${c.scoped_grants==1?'':'s'} apply to this channel. See the Permissions app.</div>`:'')}
    <div class="prow"><div class="pl"><small id="ch-${c.id}-msg" class="mut"></small></div>
      <div class="pc"><button class="endbtn" ${doAttrs('chanSave',c.id)}>Save</button></div></div>
  </div>`;
}
async function chanSave(id){
  const msg=document.getElementById('ch-'+id+'-msg');
  const body={};
  const on=document.getElementById('ch-'+id+'-on'); if(on)body.enabled=on.checked;
  const po=document.getElementById('ch-'+id+'-posture'); if(po)body.posture=po.value;
  // only fields the user actually typed into: a saved secret shows as a chip
  // with no input, and sending '' for it would read as "clear this"
  document.querySelectorAll(`[id^="ch-${id}-"]`).forEach(el=>{
    const k=el.id.slice(('ch-'+id+'-').length);
    if(['on','posture','msg'].indexOf(k)>=0)return;
    if(el.tagName==='INPUT')body[k]=el.value;
  });
  if(msg){msg.textContent='saving…';msg.className='mut'}
  try{
    const r=await fetch('/api/channels/'+encodeURIComponent(id),
      {method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const j=await r.json();
    if(msg){msg.textContent=j.ok?'saved':(j.error||'could not save');msg.className=j.ok?'ok':'warn'}
    if(j.ok)renderChannels();
  }catch(e){if(msg){msg.textContent='could not reach the server';msg.className='warn'}}
}

/* One row per specialist: its face, the brain it answers on RIGHT NOW (the chip),
   and a picker of every model this machine can reach. The chip is the server's
   answer (fabric.agent_brain), so a pin on a switched-off provider reads as what it
   is — pinned, and on the machine's brain until the provider is on. */
async function paintTeamBrains(){
  const box=document.getElementById('s-team-list');if(!box)return;
  let sa={},mods={};
  try{[sa,mods]=await Promise.all([fetch('/api/subagents').then(r=>r.json()),brainChoices()])}catch(e){}
  const list=(sa.subagents||[]);
  if(!list.length){box.textContent='No specialists yet. Ask for one, or create one in Settings → Agents.';return}
  // provider models and the agent CLIs installed here (Claude Code, Antigravity CLI, Codex)
  const models=((mods||{}).models||[]).map(m=>m.id);
  const names={};((mods||{}).models||[]).forEach(m=>names[m.id]=m.name||m.id);
  box.classList.remove('mut');
  /* One row per agent: its company, its first choice, then its backups in order (the same
     priority list the lead has; fabric.agent_brain walks it). The chip says which one is
     answering now and why the ones before it can't. */
  const label=m=>m?esc(names[m]||m)+(models.includes(m)?'':' · not available now'):'This machine’s brain';
  box.innerHTML=list.map(s=>{
    const b=s.brain||{}, pin=s.model||'', ups=s.backups||[], wf=s.works_for||{};
    const opts=['',...models]; if(pin&&!opts.includes(pin))opts.push(pin);
    const free=models.filter(m=>m!==pin&&!ups.includes(m));
    return `<div class="team-row tb-row">${avatarImg(s.name,'av-set')}<b>${esc(s.name)}</b>
      <span class="tb-co" title="Where it works">${wf.company?esc(wf.company)+(wf.department?' · '+esc(wf.department):''):'Default company'}</span>
      <select data-agent="${esc(s.name)}" aria-label="First choice for ${esc(s.name)}">${opts.map(m=>
        `<option value="${esc(m)}"${m===pin?' selected':''}>${label(m)}</option>`).join('')}</select>
      <span class="team-now">${brainChip(b.model,b.provider_name)}${b.backup?` <span class="tb-bk">backup ${b.backup}</span>`:''}${b.note?` <span class="mut">${esc(b.note)}</span>`:''}</span>
      ${pin?`<div class="tb-ups"><span class="mut">Then:</span>${ups.map((m,i)=>`<span class="brainchip tb-up">${i+1}. ${label(m)}<button class="tb-x" data-agent="${esc(s.name)}" data-drop="${i}" aria-label="Remove backup ${i+1}">✕</button></span>`).join('')}
        ${ups.length<4&&free.length?`<select class="tb-add" data-agent="${esc(s.name)}" aria-label="Add a backup for ${esc(s.name)}"><option value="">＋ backup…</option>${free.map(m=>`<option value="${esc(m)}">${label(m)}</option>`).join('')}</select>`:''}</div>`:''}</div>`;
  }).join('');
  const put=async(name,body,said)=>{
    const r=await fetch('/api/subagents/'+encodeURIComponent(name)+'/brain',{method:'PUT',
      headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
    if(r.error){toast(r.error);paintTeamBrains();return}
    toast(said(r));paintTeamBrains();
  };
  box.querySelectorAll('select[data-agent]:not(.tb-add)').forEach(sel=>sel.onchange=()=>
    put(sel.dataset.agent,{model:sel.value},r=>sel.dataset.agent+' now answers on '+(r.brain.provider_name||'the default')));
  const upsOf=n=>((list.find(x=>x.name===n)||{}).backups||[]).slice();
  box.querySelectorAll('select.tb-add').forEach(sel=>sel.onchange=()=>{if(!sel.value)return;
    put(sel.dataset.agent,{backups:[...upsOf(sel.dataset.agent),sel.value]},()=>'Backup added for '+sel.dataset.agent)});
  box.querySelectorAll('[data-drop]').forEach(x=>x.onclick=()=>{const u=upsOf(x.dataset.agent);u.splice(+x.dataset.drop,1);
    put(x.dataset.agent,{backups:u},()=>'Backup removed')});
}

/* The matrix: rows ask, columns answer. Each cell is a grant row (fabric.matrix);
   a tap cycles ask → allow → block and writes it through PUT /api/team/matrix. In
   swarm mode an unset cell reads "swarm" (open) — only a block closes it. */
async function paintTeamMatrix(){
  const box=document.getElementById('s-team-matrix');if(!box)return;
  let d={};try{d=await (await fetch('/api/team/matrix')).json()}catch(e){}
  const names=d.agents||[], cells=d.cells||{}, talk=d.talk||'matrix';
  if(names.length<2){box.textContent='You need at least two specialists before they can message each other.';return}
  if(talk==='off'){box.classList.add('mut');box.textContent='Off. Agents can’t message each other. Choose “Ask me first” or “Swarm” above to turn it on.';return}
  box.classList.remove('mut');
  // the company can decide this per department instead (company.dept_matrix): one grid
  // of departments, colleagues free to ask each other, an agent-level block still holding
  const dm=d.departments||{},dn=dm.departments||[];
  if(dm.mode==='department'&&dn.length>=2){paintDeptMatrix(box,dm,talk);return}
  const blank=talk==='swarm'?'swarm':'ask';
  const label=(v)=>v==='allow'?'allow':v==='deny'?'block':blank;
  box.innerHTML=`<table><tr><th></th>${names.map(n=>`<th>${avatarImg(n,'')}${esc(n)}</th>`).join('')}</tr>
    ${names.map(a=>`<tr><th class="tm-row">${avatarImg(a,'')}${esc(a)}</th>${names.map(b=>{
      if(a===b)return '<td><div class="tm-self" aria-hidden="true"></div></td>';
      const v=cells[a+'>'+b]||'', cls=v==='allow'?'allow':v==='deny'?'deny':talk==='swarm'?'swarm':'';
      return `<td><button class="tm-cell ${cls}" data-a="${esc(a)}" data-b="${esc(b)}" data-v="${v}" title="${esc(a)} → ${esc(b)}: ${label(v)}" aria-label="${esc(a)} may ask ${esc(b)}: ${label(v)}">${label(v)}</button></td>`}).join('')}</tr>`).join('')}</table>
    <div class="tm-legend">${talk==='swarm'?'Swarm: every cell you haven’t blocked is open.':'Ask: you are asked the first time, and “Allow & remember” fills the cell.'}
      ${dn.length>=2?` <button class="co-link tm-level" data-mode="department">Decide it per department instead</button>`:''}</div>`;
  box.querySelector('.tm-level')?.addEventListener('click',e=>teamMatrixLevel(e.target.dataset.mode));
  box.querySelectorAll('.tm-cell').forEach(b=>b.onclick=async()=>{
    const next={'':'allow',allow:'deny',deny:'ask'}[b.dataset.v]||'ask';
    const r=await fetch('/api/team/matrix',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({from:b.dataset.a,to:b.dataset.b,effect:next})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
    if(r.error){toast(r.error);return}
    paintTeamMatrix();
  });
}
/* Repaint whichever grid is on screen: Companies → Working together, or the old one. */
function talkRepaint(){if(typeof coTalkPaint==='function'&&document.getElementById('co-talk'))coTalkPaint();else paintTeamMatrix()}

/* The department grid: the same cells, one level up. Rows ask, columns answer. */
function paintDeptMatrix(box,dm,talk){
  const names=dm.departments,cells=dm.cells||{},blank=talk==='swarm'?'swarm':'ask';
  const label=v=>v==='allow'?'allow':v==='deny'?'block':blank;
  box.innerHTML=`<table><tr><th></th>${names.map(n=>`<th>▦ ${esc(n)}</th>`).join('')}</tr>
    ${names.map(a=>`<tr><th class="tm-row">▦ ${esc(a)}</th>${names.map(b=>{
      if(a===b)return '<td><div class="tm-self" title="Colleagues in one department may always ask each other" aria-hidden="true"></div></td>';
      const v=cells[a+'>'+b]||'', cls=v==='allow'?'allow':v==='deny'?'deny':talk==='swarm'?'swarm':'';
      return `<td><button class="tm-cell ${cls}" data-a="${esc(a)}" data-b="${esc(b)}" data-v="${v}" title="${esc(a)} → ${esc(b)}: ${label(v)}" aria-label="${esc(a)} may ask ${esc(b)}: ${label(v)}">${label(v)}</button></td>`}).join('')}</tr>`).join('')}</table>
    <div class="tm-legend">Per department: people in one department may ask each other, and these cells decide between departments. A block between two agents still holds.
      <button class="co-link tm-level" data-mode="agent">Decide it per agent instead</button></div>`;
  box.querySelector('.tm-level').onclick=e=>teamMatrixLevel(e.target.dataset.mode);
  box.querySelectorAll('.tm-cell').forEach(b=>b.onclick=async()=>{
    const next={'':'allow',allow:'deny',deny:'ask'}[b.dataset.v]||'ask';
    const r=await fetch('/api/team/matrix',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({level:'department',from:b.dataset.a,to:b.dataset.b,effect:next})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
    if(r.error){toast(r.error);return}
    talkRepaint();
  });
}
async function teamMatrixLevel(mode){
  const r=await fetch('/api/company/permissions',{method:'PUT',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({mode})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
  if(r.error){toast(r.error);return}
  toast(mode==='department'?'Departments decide who may ask whom':'Each pair of agents decides who may ask whom');
  talkRepaint();
}
/* One number per limit, with its range from the server (fabric.LIMITS). Saved on
   change; a value out of range is refused with the sentence that says the range. */
async function paintTeamLimits(){
  const box=document.getElementById('s-team-limits');if(!box)return;
  let d={};try{d=await (await fetch('/api/team/limits')).json()}catch(e){}
  const L=d.limits||{},R=d.ranges||{};
  const label={hops:'Hops a question may travel',budget:'Questions per task',clarify:'Times a colleague may ask back',
    huddle_agents:'Agents in a huddle',huddle_rounds:'Rounds in a huddle'};
  box.classList.remove('mut');
  // one line each, a small number box on the right: the label already says what the
  // limit is, so the server's own sentence for it is the box's title
  box.innerHTML=Object.keys(R).map(k=>`<label class="tl-row" title="${esc(R[k].what)}"><span class="tl-l">${esc(label[k]||k)}<small class="mut">${R[k].min} to ${R[k].max}, default ${R[k].default}</small></span>
    <input type="number" data-lim="${esc(k)}" min="${R[k].min}" max="${R[k].max}" value="${L[k]}" aria-label="${esc(label[k]||k)}"></label>`).join('');
  box.querySelectorAll('input[data-lim]').forEach(inp=>inp.onchange=async()=>{
    const r=await fetch('/api/config',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({team:{limits:{[inp.dataset.lim]:+inp.value}}})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
    if(r&&r.error){toast(r.error);paintTeamLimits();return}
    toast((label[inp.dataset.lim]||inp.dataset.lim)+': '+inp.value);
  });
}

/* Linked teams. The way in is a REQUEST, the OAuth device flow: type the other
   machine's address (or pick an account here) and press Ask; its person gets an
   Approve / Deny card; both screens show the same six digits, computed on each side
   from the certificates that side saw — so the digits are how a person knows nobody
   is in the middle. The invite string is kept, folded away, for a machine with no
   screen to approve on. Everything is a call to /api/team/links*. */
var TEAM_INVITE=null;
function openLinkedTeams(){
  SETTAB='network';try{localStorage.setItem('settab','network')}catch(e){}
  openApp('settings');
  setTimeout(()=>{
    if(!document.getElementById('s-team-links'))document.querySelector('.prefs-side button[data-t="network"]')?.click();
    setTimeout(()=>{const e=document.getElementById('s-team-links');if(e){paintTeamLinks();if(typeof setSubReveal==='function')setSubReveal(e);e.scrollIntoView({block:'start',behavior:'smooth'})}},120);
  },250);
}
function tlkReqHTML(r){
  const who=esc(r.name||'?'), id=r.identity||{};
  const face=avatarRecipeImg(id.agent,'av-set',(id.agent_name||r.name)+'’s agent');
  const team=id.agent_name?` <span class="mut">· ${esc(id.agent_name)}’s team${id.person?', '+esc(id.person):''}</span>`:'';
  if(r.kind==='account')return `<div class="tlk-req">${face}<div><p><b>${who}</b>${team} asks to link teams with you.</p>
      <small class="mut">You’re both on this machine, so there’s nothing to compare.</small></div>
    <div class="tlk-req-act"><button class="pact" ${doAttrs('teamLinkAnswer',r.id,'approve')}>Approve</button><button class="endbtn" ${doAttrs('teamLinkAnswer',r.id,'deny')}>Deny</button></div></div>`;
  return `<div class="tlk-req">${face}<div><p><b>${who}</b>${team} <span class="mut">(${esc(r.addr||'')})</span> asks to link its team with yours.</p>
      <div class="tlk-sas-row">Check that ${who} shows <span class="tlk-sas">${esc(r.sas||'')}</span></div>
      <small class="mut">If the digits differ, something is in between you, so deny it. After you approve, you still choose which of your agents they can ask.</small></div>
    <div class="tlk-req-act"><button class="pact" ${doAttrs('teamLinkAnswer',r.id,'approve')}>Approve</button><button class="endbtn" ${doAttrs('teamLinkAnswer',r.id,'deny')}>Deny</button></div></div>`;
}
function tlkOutHTML(r){
  const who=esc(r.name||r.to_name||'?');
  const st=r.state||'pending';
  const line=st==='pending'
    ?(r.kind==='account'||!r.sas?`Waiting for <b>${esc(r.to_name||r.name)}</b> to approve.`
      :`Waiting for <b>${who}</b> to approve.</p><p class="tlk-sas-row">Make sure it shows <span class="tlk-sas">${esc(r.sas)}</span>`)
    :st==='approved'?`✓ <b>${who}</b> approved. You’re linked.`
    :st==='denied'?`<b>${who}</b> said no.`
    :st==='expired'?`Nobody at <b>${who}</b> answered in ten minutes.`
    :`<b>${who}</b>: ${esc(r.error||st)}`;
  return `<div class="tlk-req out"><div><p>${line}</p></div>${st==='pending'?`<div class="tlk-req-act"><button class="endbtn" ${doAttrs('teamLinkWithdraw',r.id)}>Withdraw</button></div>`:''}</div>`;
}
/* Where a linked machine is reached, in words. A relay address carries the other side's door code,
   which is theirs to share, so the row names the relay and leaves the code out. */
function tlkWhere(l){
  const u=String(l.url||'');
  const relay=s=>'through Cloudflare · '+String(s).slice(3).split('/')[0];
  if(!u)return l.relay?relay(l.relay):'they can reach you, you can’t reach them';
  if(u.startsWith('cf:'))return relay(u);
  return u+(l.relay?' · Cloudflare if that fails':'');
}
async function paintTeamLinks(){
  const box=document.getElementById('s-team-links');if(!box)return;
  let d={},sa={};
  try{[d,sa]=await Promise.all([fetch('/api/team/links').then(r=>r.json()),fetch('/api/subagents').then(r=>r.json()),
    typeof tieLists==='function'?tieLists():null])}catch(e){}
  const mine=(sa.subagents||[]).map(s=>s.name), me=d.me||{};
  const keep=box.querySelector('#tlk-addr')?.value||'', open=box.querySelector('.tlk-more')?.open;
  box.classList.remove('mut');
  const inv=TEAM_INVITE?`<div class="tlk-invite"><span><b>${TEAM_INVITE.kind==='account'?'Account code':'Invite'}</b>: share it privately. It works once, for ten minutes.</span>
      <div class="tlk-inv-row"><input readonly value="${esc(TEAM_INVITE.invite||TEAM_INVITE.code)}"><button class="endbtn" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.previousElementSibling.value);toast('copied')">Copy</button></div>
      ${TEAM_INVITE.fingerprint?`<small class="mut">This machine’s certificate: ${esc(TEAM_INVITE.fingerprint.slice(0,16))}…. The other side checks it before sending anything.</small>`:''}</div>`:'';
  const links=(d.links||[]).map(l=>{const id=l.peer_identity||{};return `<div class="tlk-card">
      <div class="tlk-head">${avatarRecipeImg(id.agent,'av-tool',(id.agent_name||'their agent'))}<b>${esc(l.label)}</b>${id.agent_name?`<span class="mut">${esc(id.agent_name)}’s team${id.person?' · '+esc(id.person):''}</span>`:''}<span class="brainchip">${l.kind==='account'?'account here':'machine · mTLS'}</span>
        <span class="mut">${esc(l.kind==='machine'?tlkWhere(l):'')}</span>
        <button class="endbtn" ${doAttrs('openTeamChat',l.label)}>Message</button>
        <button class="endbtn" onclick="teamLinkCheck('${jsq(l.label)}',this)">Check</button>
        <button class="endbtn" ${doAttrs('teamLinkRemove',l.label)}>Remove</button></div>
      ${l.pass?tlPassHTML(l):`<label class="tlk-sub tlk-chk"><input type="checkbox" data-link="${esc(l.label)}" data-agent="lead" ${(l.theirs_may_ask||[]).includes('lead')?'checked':''}> ${avatarImg('@agent','av-tool')}<span>They may hand whole tasks to ${esc(agentName())}, who works them with your team${pInfo('Your lead takes the task, hands parts to your specialists and departments, and answers. It can’t touch this machine’s files or shell for them, and anything that needs a person comes to you.')}</span></label>
      <div class="tlk-sub">Their agents may ask: ${mine.length?mine.map(n=>`<label class="tlk-chk"><input type="checkbox" data-link="${esc(l.label)}" data-agent="${esc(n)}" ${(l.theirs_may_ask||[]).includes(n)?'checked':''}> ${avatarImg(n,'av-tool')}${esc(n)}</label>`).join(''):'<span class="mut">you have no specialists here, so their work comes to your lead</span>'}</div>
      <div class="tlk-sub tlk-runs"><span>Their work here runs on</span>${typeof tieBrainSelect==='function'?tieBrainSelect({label:l.label,owner:l.owner||'',brain:l.brain||{}}).replace('data-tie="brain"','data-link-brain="'+esc(l.label)+'"'):''}</div>
      <label class="tlk-sub tlk-chk"><input type="checkbox" data-link-mine="${esc(l.label)}" ${l.mine_may_ask?'checked':''}><span>My agents may ask theirs without asking me each time</span></label>
      <label class="tlk-sub tlk-chk"><input type="checkbox" data-link-files="${esc(l.label)}" ${l.files_back?'checked':''}><span>Send back the files my agents make for their tasks${pInfo('Only files made while working their task, named in the answer, from your workspace or shared folders. Older files and hidden ones stay here. Files they send you land in from-'+esc(l.label)+' in your workspace.')}</span></label>
      ${tlMissionsHTML(l)}
      ${tlStandHTML(l,mine,d)}`}
      <div class="tlk-roster mut" id="tlk-r-${esc(l.label)}"></div></div>`}).join('');
  const others=d.others||[];
  box.innerHTML=`${(d.incoming||[]).length?`<div class="tlk-waiting"><b>Waiting for you</b>${d.incoming.map(tlkReqHTML).join('')}</div>`:''}
    <div class="tlk-ask">
      <div class="tlk-actions"><input id="tlk-addr" placeholder="Another Bento: office.local or 192.168.1.20" autocomplete="off" autocapitalize="off" spellcheck="false">
        <button class="pact" onclick="teamLinkRequest()">Ask to link</button></div>
      ${d.accounts&&others.length?`<div class="tlk-actions"><select id="tlk-acct">${others.map(o=>`<option value="${esc(o.id)}">${esc(o.name)}</option>`).join('')}</select>
        <button class="endbtn" onclick="teamLinkRequestAccount()">Ask this account to link</button></div>`:''}
      ${(d.outgoing||[]).map(tlkOutHTML).join('')}
    </div>
    <div class="tlk-me">This machine: <b>${esc(me.name||'')}</b> <small class="mut">certificate ${esc((me.fingerprint||'').slice(0,16))}…</small></div>
    ${d.can_listen?`<label class="tlk-chk"><input type="checkbox" id="tlk-listen" ${d.listening?'checked':''}><span>Let other machines ask to link (opens port ${esc(me.port)}, mutual TLS only)</span></label>`
      :`<p class="mut tlk-why">${d.listening?'Other machines can ask to link with this one.':'Other machines can’t ask to link with this one until an admin allows it. You can still ask them'+(d.accounts?', and link with another account here.':'.')}</p>`}
    ${d.can_listen&&!d.listening?(d.cloudflare?'<p class="mut tlk-why">Other machines can already reach this one through Cloudflare, with your relay address. Turn this on to be reached on your network too.</p>'
      :'<p class="mut tlk-why">You can already ask other machines. Turn this on so they can ask you.</p>'):''}
    ${tlLendHTML(d,mine)}
    ${links||'<p class="mut">No linked teams yet.</p>'}
    ${d.machine_links?`<p class="mut tlk-why">${d.machine_links} more ${d.machine_links===1?'link belongs':'links belong'} to this machine (a Pi installed from a terminal). <a href="#" onclick="placeSettings('network')();return false">Manage ${d.machine_links===1?'it':'them'} in Network</a>, where you can also make ${d.machine_links===1?'it':'them'} yours.</p>`:''}
    <details class="tlk-more"${open?' open':''}><summary>Use an invite code instead</summary>
      <p class="mut tlk-why">For a machine with no screen to approve on. Make a code on one side and paste it on the other.</p>
      <div class="tlk-actions">
        <button class="endbtn" onclick="teamLinkInvite('machine')" ${d.listening?'':'disabled'}>Invite a machine</button>
        ${d.cloudflare?`<button class="endbtn" onclick="teamLinkInvite('machine','cloudflare')" title="Works from anywhere: it goes through your Cloudflare relay">Invite through Cloudflare</button>`:''}
        <input id="tlk-join" placeholder="bento://link/… (an invite from the other machine)"><button class="endbtn" onclick="teamLinkJoin()">Join</button>
        ${d.accounts?`<button class="endbtn" onclick="teamLinkInvite('account')">Invite an account here</button>
          <input id="tlk-code" placeholder="code from another account"><button class="endbtn" onclick="teamLinkRedeem()">Redeem</button>`:''}
      </div>${d.listening||d.cloudflare?'':'<p class="mut tlk-why">To invite a machine, first let other machines ask to link (above), or set up the Cloudflare connection.</p>'}${inv}
    </details>`;
  const a=box.querySelector('#tlk-addr');if(a){a.value=keep;a.onkeydown=e=>{if(e.key==='Enter')teamLinkRequest()}}
  const ls=box.querySelector('#tlk-listen');
  if(ls)ls.onchange=async()=>{const r=await teamApi('/api/team/listen','PUT',{on:ls.checked});if(r)toast(r.listening?'other machines can ask to link (port '+r.port+')':'other machines can no longer ask to link');paintTeamLinks()};
  box.querySelectorAll('input[data-link]').forEach(cb=>cb.onchange=async()=>{
    const lab=cb.dataset.link, sel=[...box.querySelectorAll(`input[data-link="${CSS.escape(lab)}"]`)].filter(x=>x.checked).map(x=>x.dataset.agent);
    await teamApi('/api/team/links/'+encodeURIComponent(lab)+'/access','PUT',{theirs_may_ask:sel});});
  box.querySelectorAll('details.tlk-stand').forEach(x=>x.ontoggle=()=>{TL_STAND_OPEN[x.dataset.stand]=x.open});
  box.querySelectorAll('select[data-link-brain]').forEach(sel=>sel.onchange=async()=>{
    const [executor,...m]=String(sel.value||'').split('|');
    const r=await teamApi('/api/team/links/'+encodeURIComponent(sel.dataset.linkBrain)+'/brain','PUT',{executor:executor||'',model:m.join('|')});
    if(r&&typeof tieBrainWord==='function')toast(`✓ ${sel.dataset.linkBrain}’s work here runs on ${tieBrainWord(r.brain)}`)});
  box.querySelectorAll('input[data-link-mine]').forEach(cb=>cb.onchange=()=>teamApi('/api/team/links/'+encodeURIComponent(cb.dataset.linkMine)+'/access','PUT',{mine_may_ask:cb.checked}));
  box.querySelectorAll('input[data-link-files]').forEach(cb=>cb.onchange=()=>teamApi('/api/team/links/'+encodeURIComponent(cb.dataset.linkFiles)+'/access','PUT',{files_back:cb.checked}).then(r=>r&&toast(cb.checked?'Files made for '+cb.dataset.linkFiles+' go back with the answer':'Files stay here; '+cb.dataset.linkFiles+' gets words only')));
  tlPassTick();
}
/* Guest passes: lend one of your specialists to somebody for a few minutes. The pass is
   an invite that carries the agent; once redeemed it is a link whose one cell is that
   agent, expiring with the pass. The agent answers in words only (no tools on this
   machine), and the link ends itself on both sides when the time is up. On the other
   side the agent can sit in a huddle as name@link. Faces: TUI is `bento link pass`; SUI
   is this page. */
var TL_PASS=null;
function tlLendHTML(d,mine){
  const can=d.listening||d.accounts;
  const p=TL_PASS;
  return `<details class="tlk-more tlk-lend"${p?' open':''}><summary>Lend an agent for a few minutes</summary>
    <p class="mut tlk-why">A guest pass. They can bring your agent into their huddles. ${pInfo('Your agent answers in words only. It cannot use tools, read your files or see your keys here, and the link ends itself when the time is up.')}</p>
    ${mine.length?`<div class="tlk-actions"><select id="tlp-agent" aria-label="Which agent">${mine.map(n=>`<option>${esc(n)}</option>`).join('')}</select>
      <select id="tlp-min" aria-label="For how long">${[5,10,15,30,60].map(m=>`<option value="${m}"${m===10?' selected':''}>${m} min</option>`).join('')}</select>
      ${d.accounts?`<select id="tlp-kind" aria-label="To whom"><option value="machine"${d.listening?'':' disabled'}>another machine</option><option value="account"${d.listening?'':' selected'}>an account here</option></select>`:''}
      <button class="pact" onclick="tlLend()" ${can?'':'disabled'}>Make a pass</button></div>
      ${can?'':'<p class="mut tlk-why">To lend to another machine, first let other machines ask to link (above).</p>'}`
      :'<p class="mut tlk-why">You have no specialists to lend yet.</p>'}
    ${p?`<div class="tlk-invite"><b>${esc(p.guest.agent)} for ${p.guest.minutes} minutes</b> Share it privately. It works once, for ten minutes.
      <div class="tlk-inv-row"><input readonly value="${esc(p.invite||p.code)}"><button class="endbtn" onclick="navigator.clipboard&&navigator.clipboard.writeText(this.previousElementSibling.value);toast('copied')">Copy</button></div>
      <small class="mut">${esc(p.share||'')}</small></div>`:''}
  </details>`;
}
async function tlLend(){
  const g=id=>(document.getElementById(id)||{}).value;
  const r=await teamApi('/api/team/pass','POST',{agent:g('tlp-agent'),minutes:+g('tlp-min')||10,kind:g('tlp-kind')||'machine'});
  if(r){TL_PASS=r;paintTeamLinks()}
}
function tlPassHTML(l){
  const p=l.pass, lab=esc(l.label), lent=p.role==='lender';
  const left=`<b class="tlk-left" data-pass-until="${+p.until}"></b>`;
  if(!lent)avatarGuest(p.agent+'@'+l.label,p.look);
  const face=avatarImg(lent?p.agent:p.agent+'@'+l.label,'av-tool');
  return `<div class="tlk-pass">${face}
    <span>${lent?`You lent <b>${esc(p.agent)}</b>. It answers in words only.`:`<b>${esc(p.agent)}</b> is on loan to you.`} ${left} left</span>
    ${lent?'':`<button class="endbtn" ${doAttrs('tlPassHuddle',p.agent,l.label)}>Bring into a huddle</button>`}</div>`;
}
async function tlPassHuddle(agent,label){
  // a huddle seats two or more: the guest and one of yours. Prefilled, never sent.
  let mine=[];
  try{mine=((await apiJSON('/api/subagents')).subagents||[]).filter(s=>s.enabled!==false).map(s=>s.name)}catch(e){}
  const host=mine[0]?'@'+mine[0]+' ':'';
  openApp('chat');
  setTimeout(()=>{const i=$('#input');if(i){i.value=`${host}@${agent}@${label} `;i.focus();i.dispatchEvent(new Event('input'))}},250);
  toast(host?`ask them something, and ${agent} talks it through with ${mine[0]}`:'make a specialist first, so the huddle has one of yours in it');
}
/* The countdown: one timer while a pass is on screen, gone once none is. */
var TL_PASS_T=0;
function tlPassTick(){
  clearTimeout(TL_PASS_T);
  const els=[...document.querySelectorAll('[data-pass-until]')];if(!els.length)return;
  let over=false;
  els.forEach(e=>{const s=Math.max(0,Math.round(+e.dataset.passUntil-Date.now()/1000));
    if(!s)over=true;e.textContent=Math.floor(s/60)+':'+String(s%60).padStart(2,'0')});
  TL_PASS_T=setTimeout(over?()=>paintTeamLinks():tlPassTick,over?31000:1000);
}
/* Standing permissions: what a linked team may have one of YOUR agents change without a
   person here saying yes. A question from another team is untrusted, so by default it can
   make an agent read and answer, never write — this is that yes given ahead of time, for
   one agent, one action, one folder or tool. The same rows the approval card's "Always
   let …" writes and Permissions revokes; the server refuses what can never be standing
   (a shell, a home, a hidden folder) with a sentence, which is shown as it comes.
   Faces: TUI is `bento link let/standing/unlet` (no pointer needed); SUI is this page,
   nothing native — and the card that offers it goes only to the link owner's screens. */
var TL_STAND_OPEN={};
var TL_ACT_WORDS={'fs.write':'write files in','memory.write':'remember things','kg.write':'add to the knowledge graph',
  'media.generate':'generate images','media.write':'save assets','tool.use':'use the tool'};
function tlScope(s){return String(s||'').replace(/^(fs|tool):/,'').replace(/\/?\*$/,'')}
function tlStandHTML(l,mine,d){
  const rows=l.standing||[], lab=esc(l.label);
  return `<details class="tlk-stand" data-stand="${lab}"${TL_STAND_OPEN[l.label]?' open':''}><summary>Without asking me${rows.length?' · '+rows.length:''}</summary>
    <p class="mut tlk-why">Questions from ${lab} can make your agents read and answer, but any change needs a person here to say yes. ${pInfo('Allow one thing ahead of time: one agent, one action, in one folder. If the agent also read a web page or an email on the way, you’re asked again.')}</p>
    ${d.standing_note?`<p class="mut tlk-why">${esc(d.standing_note)}</p>`:''}
    ${rows.map(x=>`<div class="tlk-stand-row">${x.agent==='*'?'':avatarImg(x.agent,'av-tool')}<span><b>${x.agent==='*'?'Any agent here':esc(x.agent)}</b> may ${esc(TL_ACT_WORDS[x.action]||x.action)} <code>${esc(tlScope(x.scope))}</code>${x.expires_at?` <small class="mut">until ${new Date(x.expires_at*1000).toLocaleDateString()}</small>`:''}</span><button class="endbtn" ${doAttrs('tlStandRemove',l.label,x.id)}>Remove</button></div>`).join('')}
    ${mine.length?`<div class="tlk-actions tlk-stand-add"><select data-sa="agent" aria-label="Which of your agents">${mine.map(n=>`<option>${esc(n)}</option>`).join('')}</select>
      <select data-sa="action" aria-label="May do">${(d.standing_actions||[]).map(a=>`<option value="${esc(a)}">${esc(TL_ACT_WORDS[a]||a)}</option>`).join('')}</select>
      <input data-sa="scope" placeholder="~/shared · or ${esc((d.standing_tools||[]).join(', '))}" autocomplete="off" autocapitalize="off" spellcheck="false">
      <input data-sa="days" type="number" min="1" inputmode="numeric" placeholder="days (blank: until removed)">
      <button class="pact" onclick="tlStandAdd('${jsq(l.label)}',this)">Allow</button></div>`
      :'<p class="mut tlk-why">You have no specialists yet. This is for them.</p>'}
  </details>`;
}
/* Their missions that use YOUR agents — recorded here when they save one (or on its first
   question), so the side that does the work can see what the other side decided and stop
   it. Stop is a deny row the gate enforces (fabric.stop_mission); the record stays. The
   name is their machine's claim: to stop a MACHINE, untick the agent above. */
function tlMissionsHTML(l){
  const ms=l.missions||[], lab=esc(l.label);
  if(!ms.length)return '';
  const when=t=>t?new Date(t*1000).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}):'never';
  return `<div class="tlk-miss"><div class="tlk-miss-h">Their missions that use your agents</div>
    ${ms.map(m=>`<div class="tlk-miss-row${m.stopped?' stopped':''}">
      <div class="tlk-miss-main"><b>${esc(m.mission)}</b>
        <span class="brainchip">${m.stopped?'stopped by you':m.enabled===false?'off on their side':'on'}</span>
        ${(m.agents||[]).map(a=>avatarImg(a,'av-tool')+esc(a)).join(' ')}
        <div class="mut tlk-why">${m.schedule?esc(m.schedule)+' · ':''}asked ${m.runs} time${m.runs===1?'':'s'}, last ${esc(when(m.last_used))}${m.text?' · '+esc(m.text):''}</div></div>
      <button class="endbtn" ${doAttrs('tlMissionStop',l.label,m.mission,!m.stopped)}>${m.stopped?'Allow again':'Stop'}</button></div>`).join('')}
  </div>`;
}
async function tlMissionStop(label,mission,stop){
  if(stop&&!await osConfirm('Stop '+label+'’s mission “'+mission+'”?',
     'Its questions to your agents will be refused, and they’ll be told why. Allow again undoes it.',{confirmText:'Stop'}))return;
  const r=await teamApi('/api/team/links/'+encodeURIComponent(label)+'/missions/'+encodeURIComponent(mission)+'/'+(stop?'stop':'allow'),'POST',{});
  if(r){toast(stop?'stopped '+label+'’s mission':'allowed again');paintTeamLinks()}
}
async function tlStandAdd(label,btn){
  const box=btn.closest('.tlk-stand-add'),v=k=>(box.querySelector(`[data-sa="${k}"]`)||{}).value||'';
  if(!v('scope').trim()){toast('say which folder or tool');return}
  const r=await teamApi('/api/team/links/'+encodeURIComponent(label)+'/standing','POST',
    {agent:v('agent'),action:v('action'),scope:v('scope').trim(),days:v('days')?Number(v('days')):null});
  if(r){TL_STAND_OPEN[label]=true;toast(label+' may now have '+r.agent+' '+(TL_ACT_WORDS[r.action]||r.action)+' '+tlScope(r.scope)+' without asking');paintTeamLinks()}
}
async function tlStandRemove(label,id){
  if(await teamApi('/api/team/links/'+encodeURIComponent(label)+'/standing/'+encodeURIComponent(id),'DELETE')){
    TL_STAND_OPEN[label]=true;toast('removed. '+label+' needs a person to say yes again');paintTeamLinks()}
}
async function teamApi(url,method,body){
  const r=await fetch(url,{method,headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
  if(r&&r.error){toast(r.error);return null}
  return r;
}
async function teamLinkRequest(){
  const a=document.getElementById('tlk-addr'),v=(a&&a.value||'').trim();
  if(!v){toast('type the other machine’s name or address');a&&a.focus();return}
  toast('asking '+v+'…');
  const r=await teamApi('/api/team/links/request','POST',{address:v});
  if(r){if(a)a.value='';toast('asked '+r.request.name+'. Check it shows '+r.request.sas);paintTeamLinks()}
}
async function teamLinkRequestAccount(){
  const v=(document.getElementById('tlk-acct')||{}).value||'';
  const r=await teamApi('/api/team/links/request','POST',{account:v});
  if(r){toast('asked '+r.request.to_name+'. They approve from their account');paintTeamLinks()}
}
async function teamLinkAnswer(id,verb){
  const r=await teamApi('/api/team/links/requests/'+encodeURIComponent(id)+'/'+verb,'POST',{});
  if(r)toast(verb==='deny'?'refused':(r.note||('linked with '+((r.link||{}).label||''))));
  paintTeamLinks();
}
async function teamLinkWithdraw(id){if(await teamApi('/api/team/links/requests/'+encodeURIComponent(id),'DELETE'))paintTeamLinks()}
async function teamLinkInvite(kind,via){const r=await teamApi('/api/team/links/invite','POST',{kind,...(via?{via}:{})});if(r){TEAM_INVITE=r;paintTeamLinks()}}
async function teamLinkJoin(){const v=(document.getElementById('tlk-join')||{}).value||'';const r=await teamApi('/api/team/links/join','POST',{invite:v.trim()});if(r){toast('linked with '+r.link.label);paintTeamLinks()}}
async function teamLinkRedeem(){const v=(document.getElementById('tlk-code')||{}).value||'';const r=await teamApi('/api/team/links/redeem','POST',{code:v.trim()});if(r){toast('linked with '+r.link.label);paintTeamLinks()}}
async function teamLinkRemove(label){if(!await osConfirm('Remove the link with '+label+'?','Their agents lose every permission here, and yours theirs.',{danger:true,confirmText:'Remove'}))return;
  if(await teamApi('/api/team/links/'+encodeURIComponent(label),'DELETE')){toast('link removed');paintTeamLinks()}}
async function teamLinkCheck(label,btn){
  const el=document.getElementById('tlk-r-'+label);if(el)el.textContent='asking…';
  const r=await fetch('/api/team/links/'+encodeURIComponent(label)+'/roster').then(r=>r.json()).catch(()=>({error:'no answer'}));
  // they show only the agents they let your team ask — a link grants nothing, not even names
  if(el)el.textContent=!r.ok?(r.error||'not reachable')
    :(r.agents||[]).length?'Reachable. Your agents can ask '+r.agents.map(a=>a.name+' ('+a.provider+')').join(', ')+', as name@'+label+'.'
    :'Reachable. They haven’t let your team ask any of their agents yet. That’s up to them.';
}

/* ---------------- Settings → Permissions: the counts, and doors into the app ----------------
   The Permissions app holds the detail; this card counts what is allowed now, by where it
   came from, and what waits for you, and opens the app on the matching tab (permGo). */
function permGo(tab){
  if(typeof PERM!=='undefined')PERM.tab=tab;
  const had=typeof winsOf==='function'&&winsOf('permissions').length;
  openApp('permissions');
  if(had)refreshApp('permissions');
}
var PERM_SOURCES=[['user','You allowed','Allow and remember, or a grant you wrote'],
  ['definition','Missions','What each enabled mission was given'],
  ['matrix','Who may ask whom','Agents asking each other'],
  ['link','Linked teams','Standing permissions for another team'],
  ['pool','Community','Machines in your community'],
  ['manifest','Apps','What installed apps were approved for']];
async function permSummaryPaint(){
  const box=document.getElementById('s-perm-sum');if(!box)return;
  let gs=[],held=[],apps=[];
  try{gs=(await apiJSON('/api/grants')).grants||[]}catch(e){box.innerHTML=`<p class="mut pad">${esc(e.message||e)}</p>`;return}
  try{held=(await apiJSON('/api/quarantine')).held||[]}catch(e){}
  try{apps=((await apiJSON('/api/apps')).apps||[]).filter(a=>(a.manifest_status||'none')==='proposed')}catch(e){}
  const now=Date.now()/1000,live=gs.filter(g=>!g.revoked_at&&!(g.expires_at&&g.expires_at<now));
  const known=new Set(PERM_SOURCES.map(x=>x[0]));
  const rows=PERM_SOURCES.map(([src,label,desc])=>{
    const mine=live.filter(g=>(g.source||'user')===src||(src==='manifest'&&g.principal_kind==='app'&&!known.has(g.source||'')));
    if(!mine.length)return '';
    const deny=mine.filter(g=>g.effect==='deny').length;
    return pRow(label,`<span class="perm-n">${mine.length}${deny?` <small class="mut">(${deny} blocked)</small>`:''}</span>`,{desc,f:'permissions '+label.toLowerCase()});
  }).join('');
  const other=live.filter(g=>!known.has(g.source||'user')&&g.principal_kind!=='app').length;
  box.innerHTML=(rows||pRow('Nothing yet','<span class="mut">0</span>',{desc:'No agent or app holds a permission beyond what autonomy gives it.'}))
    +(other?pRow('Other',`<span class="perm-n">${other}</span>`,{desc:'Written some other way.'}):'')
    +pRow('Waiting for you',`<button class="endbtn" onclick="permGo('review')">Review${apps.length?' ('+apps.length+')':''}</button>`
      +` <button class="endbtn" onclick="permGo('quarantine')">Quarantine${held.length?' ('+held.length+')':''}</button>`,
      {desc:apps.length||held.length?`${apps.length} app${apps.length==1?'':'s'} to review, ${held.length} held.`:'Nothing is waiting.',
       more:'An app asking for more, or anything held for running too often, waits here until you decide.',f:'review quarantine held waiting'})
    +pRow('Every permission',`<button class="endbtn" onclick="permGo('map')">Policy map</button> <button class="endbtn" onclick="permGo('grants')">All grants</button> <button class="endbtn" onclick="permGo('rules')">Rules</button>`,
      {desc:'See, change or revoke any of them.',f:'policy map all grants rules revoke'});
  if(typeof pTidy==='function')pTidy(box);
}
async function permVerifyLedger(b){
  b.disabled=true;b.textContent='Checking…';
  let d;try{d=await apiJSON('/api/audit/verify')}catch(e){d={ok:false,reason:String(e.message||e)}}
  b.disabled=false;b.textContent='Check it';
  const small=b.closest('.prow')&&b.closest('.prow').querySelector('small');
  const line=d.ok?`✓ Intact: ${d.checked||0} rows checked.`:`✗ ${d.reason||d.error||'could not check'}${d.seq?' (row '+d.seq+')':''}`;
  if(small)small.textContent=line;toast(line);
}


/* The brains asked next when the lead's isn't available (agentos/fallback.py). Each row is
   one brain, picked from the same list as the picker above (tieBrainSelect's options), with
   up, down and remove; changes save on the spot, like the picker. */
var FB={rows:null};
async function paintFallbacks(){
  const box=document.getElementById('s-fallbacks');if(!box)return;
  try{const [r]=await Promise.all([apiJSON('/api/brain/fallbacks'),typeof tieLists==='function'?tieLists():null]);
    FB.rows=r.fallbacks||[];FB.max=r.max||4}catch(e){box.innerHTML=`<span class="mut">${esc(String(e.message||e))}</span>`;return}
  const opt=(fb,i)=>(typeof tieBrainSelect==='function'?tieBrainSelect({label:'fb'+i,owner:'',brain:fb}):'')
    .replace('data-tie="brain"','data-fb="'+i+'"').replace('<option value="">This machine’s brain</option>','<option value="">Choose…</option>');
  box.innerHTML=(FB.rows.length?FB.rows.map((fb,i)=>`<div class="fb-row${fb.usable?'':' off'}"><span class="fb-n">${i+1}</span>${opt(fb,i)}
      <button class="endbtn" data-fbup="${i}" ${i?'':'disabled'} aria-label="Move up" title="Move up">↑</button>
      <button class="endbtn" data-fbx="${i}" aria-label="Remove" title="Remove">✕</button>
      ${fb.usable?'':'<span class="fb-why mut">not on this machine right now, skipped</span>'}</div>`).join('')
    :'<p class="mut fb-none">None yet. If the brain above can’t answer, you’ll see why.</p>')
    +(FB.rows.length<FB.max?`<button class="endbtn fb-add" data-fbadd="1">＋ Add a fallback</button>`:'');
  box.querySelectorAll('select[data-fb]').forEach(sel=>sel.onchange=()=>{const i=+sel.dataset.fb,[ex,...m]=sel.value.split('|');
    if(!ex){FB.rows.splice(i,1)}else FB.rows[i]={executor:ex,model:m.join('|')};fbSave()});
  box.querySelectorAll('[data-fbup]').forEach(b=>b.onclick=()=>{const i=+b.dataset.fbup;[FB.rows[i-1],FB.rows[i]]=[FB.rows[i],FB.rows[i-1]];fbSave()});
  box.querySelectorAll('[data-fbx]').forEach(b=>b.onclick=()=>{FB.rows.splice(+b.dataset.fbx,1);fbSave()});
  const add=box.querySelector('[data-fbadd]');
  if(add)add.onclick=()=>{
    // the first brain on this machine that is not already the lead or on the list
    const have=new Set(FB.rows.map(r=>r.executor+'|'+r.model));
    const pick=(TIES.brains||[]).filter(x=>x.available).flatMap(x=>x.engine==='aria'?(x.models||[]).map(m=>({executor:'aria',model:m.id})):[{executor:x.id,model:''}])
      .find(c=>!have.has(c.executor+'|'+c.model)&&!(typeof CUR_ENGINE!=='undefined'&&CUR_ENGINE&&c.executor===CUR_ENGINE.engine));
    if(!pick)return toast('Every brain on this machine is already on the list');
    FB.rows.push(pick);fbSave()};
}
/* The lead's other self (agentos/twin.py): which CLI, which model, when it gives a second opinion,
   and whether it answers when the lead's brain is down. One write, PUT /api/twin. */
async function paintTwin(){
  const box=document.getElementById('s-twin');if(!box)return;
  let d;try{d=await apiJSON('/api/twin')}catch(e){box.innerHTML=`<span class="mut">${esc(String(e.message||e))}</span>`;return}
  const t=d.twin||{},on=!!t.engine,ch=d.choices||[],ss=d.selves||[],bc=d.backup_choices||[],mb=d.max_backups||2;
  const cur=ch.find(c=>c.id===t.engine);
  const many=ss.length>1;
  /* a self's backups: the brains it answers on, in order, when its own CLI can't run here */
  const bkHTML=(i,list)=>`<div class="twin-row twin-bk" data-i="${i}"><span class="mut">If it can't run here:</span>${
    Array.from({length:mb},(_,k)=>`<select class="twin-b" data-k="${k}" aria-label="Backup ${k+1}"><option value="">${k?'then nothing':'nothing'}</option>${
      bc.map(c=>`<option value="${esc(c.pin)}" ${(list||[])[k]===c.pin?'selected':''}>${k?'then ':''}${esc(c.title)}</option>`).join('')}</select>`).join('')}</div>`;
  const taken=new Set([t.engine,...(t.more||[]).map(m=>m.engine)]);
  const moreHTML=(t.more||[]).map((m,i)=>{
    const c=ch.find(x=>x.id===m.engine)||{};
    return `<div class="twin-more" data-i="${i}">
      <div class="twin-row"><b class="twin-n">@${esc((ss[i+1]||{}).name||'')}</b>
        <select class="twin-me" aria-label="Runs on">${ch.map(x=>`<option value="${esc(x.id)}" ${x.id===m.engine?'selected':''} ${(x.why||taken.has(x.id))&&x.id!==m.engine?'disabled':''}>${esc(x.title)}</option>`).join('')}</select>
        <select class="twin-mm" aria-label="Model">${(c.models||[]).map(([v,l])=>`<option value="${esc(v)}" ${v===(m.model||'')?'selected':''}>${esc(v?l:'Its own setting')}</option>`).join('')}</select>
        <button class="endbtn twin-drop" data-i="${i}" title="Remove this self">✕</button></div>
      ${bkHTML(i+1,m.backups)}</div>`}).join('');
  const free=ch.filter(c=>!c.why&&!taken.has(c.id));
  box.innerHTML=`<div class="twin-row">${on&&ss[0]?`<b class="twin-n">@${esc(ss[0].name)}</b>`:''}
      <select id="twin-engine" aria-label="Its other self runs on">
        <option value="">None</option>
        ${ch.map(c=>`<option value="${esc(c.id)}" ${c.id===t.engine?'selected':''} ${c.why&&c.id!==t.engine?'disabled':''}>${esc(c.title)}${c.why&&c.id!==t.engine?' (not here)':''}</option>`).join('')}
      </select>
      ${on?`<select id="twin-model" aria-label="Model">${((cur&&cur.models)||[]).map(([v,l])=>`<option value="${esc(v)}" ${v===(t.model||'')?'selected':''}>${esc(v?l:'Its own setting')}</option>`).join('')}</select>`:''}
    </div>
    ${on?`${bkHTML(0,t.backups)}${moreHTML}
    ${ss.length<(d.max||3)?`<button class="endbtn twin-add" ${free.length?'':'disabled title="No other agent CLI here can be another self"'}>＋ Add another self</button>`:''}
    <div class="twin-row">
      <select id="twin-opinion" aria-label="Second opinion">
        <option value="asked" ${t.opinion!=='always'?'selected':''}>${many?'Everyone answers on @both':'Second opinion on @both'}</option>
        <option value="always" ${t.opinion==='always'?'selected':''}>${many?'Everyone answers every time':'Second opinion every time'}</option>
      </select>
      <label class="twin-fb"><input type="checkbox" id="twin-fallback" ${t.fallback?'checked':''}> ${esc((ss[0]||{}).name||'It')} answers when your agent’s brain is down</label>
    </div>
    <p class="mut twin-words">${esc(d.words||'')} Talk to ${many?'one':'it'} as ${ss.map(x=>'<b>@'+esc(x.name)+'</b>').join(', ')}.${many?' With @both everyone answers, and a choice is counted as a vote. The decision stays yours.':''}</p>`
    :`<p class="mut twin-words">${ch.some(c=>!c.why)?'Pick a CLI to give your agent a second self.':'It needs a second agent app on this computer, like Codex or Antigravity. AI providers, Installed agents, has them.'}</p>`}`;
  const bks=i=>[...box.querySelectorAll(`.twin-bk[data-i="${i}"] .twin-b`)].map(x=>x.value).filter(Boolean);
  const moreRows=()=>[...box.querySelectorAll('.twin-more')].map(r=>{const i=+r.dataset.i,m=(t.more||[])[i]||{};
    const e=r.querySelector('.twin-me').value;return {engine:e,model:e===m.engine?(r.querySelector('.twin-mm')||{}).value||'':'',name:m.name||'',backups:bks(i+1)}});
  const save=async(extra)=>{
    const engine=(box.querySelector('#twin-engine')||{}).value||'';
    const body={engine,model:(box.querySelector('#twin-model')||{}).value||'',
      opinion:(box.querySelector('#twin-opinion')||{}).value||'asked',
      fallback:(box.querySelector('#twin-fallback')||{checked:true}).checked,
      backups:bks(0),more:extra||moreRows()};
    if(engine!==(t.engine||'')){body.model='';body.backups=[];body.more=[]}
    const r=await fetch('/api/twin',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify(body)})
      .then(x=>x.json()).catch(e=>({error:String(e)}));
    if(r.error)toast('✗ '+r.error);else toast(engine?'✓ '+(r.words||'Saved'):'Your agent answers on one brain now');
    paintTwin();
    // its face is the lead's, and it has a desk in the Office: both read the new name
    if(!r.error){if(typeof avatarsChanged==='function')avatarsChanged();if(typeof refreshApp==='function')refreshApp('office')}
  };
  box.querySelectorAll('select,input').forEach(el=>el.onchange=()=>save());
  box.querySelectorAll('.twin-drop').forEach(bt=>bt.onclick=()=>{const rows=moreRows();rows.splice(+bt.dataset.i,1);save(rows)});
  const add=box.querySelector('.twin-add');
  if(add)add.onclick=()=>{if(!free.length)return;save([...moreRows(),{engine:free[0].id,model:'',name:'',backups:[]}])};
}
async function fbSave(){
  const r=await fetch('/api/brain/fallbacks',{method:'PUT',headers:{'content-type':'application/json'},
    body:JSON.stringify({fallbacks:FB.rows.map(x=>({executor:x.executor,model:x.model}))})}).then(x=>x.json()).catch(e=>({error:String(e)}));
  if(r.error)toast('✗ '+r.error);
  paintFallbacks();
}
