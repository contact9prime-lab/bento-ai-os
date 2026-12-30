/* ---------------- Reels, what one is made with ----------------
   The music, the person's own styles, a clip or a picture for a line (their own, or made by a service they connected), the
   three first lines to choose from, and where the facts came from. Beside 24zp-reels.js, which is the room and the player.
   What a service makes and costs is the service's to say (agentos/reelmake.py): nothing here names one, and the step that
   spends is asked on an approval card every time.
   Faces: GUI, phone and SUI. TUI: `bento stage reel style`, `--find`, `--seconds`. Text nodes only. */
function reelLooks(){return [...REELS.looks,...(REELS.styles||[]).map(s=>({id:s.id,name:s.name,fits:s.line||(s.words||[])[0]||'',style:s}))]}
function reelLook(id){return reelLooks().find(l=>l.id===id)||null}
function reelStyleOf(id){return (REELS.styles||[]).find(s=>s.id===id)||null}
function reelBtnEl(cls,text,fn){const b=sEl('button',cls,text);b.type='button';if(fn)b.onclick=fn;return b}
/* the band's recordings and somebody's own song, each read once */
function reelBand(){return REELS.band=REELS.band||(async()=>{const M=await import('/assets/reel/music.js');const [a,b]=await Promise.all([fetch('/assets/reel/band.mp3').then(r=>r.arrayBuffer()),fetch('/assets/reel/band.json').then(r=>r.json())]);return M.band(a,b)})().catch(e=>{REELS.band=null;throw e})}
var REEL_SONGS={};
function reelSong(row){const m=row.reel.music||{};if(!m.song)return Promise.resolve(null);const k=row.id+'/'+m.song;return REEL_SONGS[k]=REEL_SONGS[k]||(async()=>{const M=await import('/assets/reel/music.js'),b=await (await fetch('/api/reels/'+encodeURIComponent(row.id)+'/pic/'+encodeURIComponent(m.song))).arrayBuffer(),A=new OfflineAudioContext(2,48000,48000),buf=await A.decodeAudioData(b);return {buffer:buf,...M.pulse(buf)}})().catch(e=>{delete REEL_SONGS[k];throw e})}
/* what the engine is given besides the lines: a style, the beat of a song, a clip that plays, the map */
async function reelScript(row,look){const x={...row.reel,look,accent:look===row.reel.look?row.reel.accent:''},st=reelStyleOf(look);if(st)x.style=st;if(x.music&&x.music.song&&!x.music.bpm){try{const s=await reelSong(row);x.music={...x.music,bpm:s.bpm,at:s.at};row.reel.music=x.music;if(row.id!=='demo')reelSave(row,{music:x.music},true)}catch(e){x.music={...x.music,song:''}}}return x}
function reelWorld(){return fetch('/assets/world-110m.json').then(r=>r.json())}
function reelClip(row,P){return n=>new Promise((ok,no)=>{const v=document.createElement('video');v.muted=true;v.playsInline=true;v.preload='auto';v.src='/api/reels/'+encodeURIComponent(row.id)+'/pic/'+encodeURIComponent(n);
  v.onloadeddata=()=>{v.width=v.videoWidth;v.height=v.videoHeight;if(!P.small){P.clips=P.clips||[];P.clips.push(v);v.live=true;v.at=u=>{const end=Math.max(0,(v.duration||0)-.06),t=Math.min(u,end);if(Math.abs(v.currentTime-t)>(P.on?.35:.04))v.currentTime=t;if(P.on&&v.paused&&t<end)v.play().catch(()=>{});else if(!P.on&&!v.paused)v.pause()};v.onseeked=()=>{if(!P.on&&!P.dead)P.draw()}}ok(v)};v.onerror=()=>no(new Error('no clip'))})}
async function reelScore(P,K){const m=P.row.reel.music||{};let band=null,song=null;try{band=await reelBand()}catch(e){}if(m.song)try{const s=await reelSong(P.row);song={buffer:s.buffer,at:m.at||0,gain:.8}}catch(e){}return K.score(P.R,P.voices||[],{band,song,music:!m.off})}
/* what is going on with it, in words */
function reelBusyWords(b){
  if(b.what==='find')return b.at?`Looking it up: ${b.at} page${b.at===1?'':'s'} so far…`:'Looking it up before writing a word…';
  if(b.what==='write')return b.of>1?`Writing part ${b.at||1} of ${b.of}…`:'Bento is writing it…';
  if(b.what==='make'){const n=reelMakerName(b.by),w={music:'music',voice:'narration',clip:'moving picture',pic:'picture'}[b.kind]||'part';return reelAsking(b)?`${n} is ready to make the ${w}. Your yes is needed: the card says what it costs.`:`${n} is making the ${w}…`+(b.doing?' ('+b.doing+')':'')}
  return b.of>1?`Making ${b.at||1} of ${b.of}: ${(reelLook(b.look)||{}).name||''}. Every frame is drawn, so it takes a minute or two.`:'Making the video. Every frame is drawn, so it takes a minute or two.';
}
/* the approval card of whoever is making it is up: said on the reel too, so nobody waits for a machine that waits for them */
function reelAsking(b){return !!b.run&&(REELS.asks||[]).includes(b.run)}
function reelAsked(ev,on){if(!ev.run_id&&!ev.id)return;const A=REELS.asked=REELS.asked&&typeof REELS.asked==='object'?REELS.asked:{};if(on)A[ev.id]=ev.run_id||'';else delete A[ev.id];REELS.asks=Object.values(A).filter(Boolean);if(REELS.words&&REELS.host&&REELS.host.isConnected)REELS.words()}
function reelMakerName(s){return s==='own'?'Your own key':((REELS.makers||[]).find(m=>m.server===s)||{}).name||s}
/* ---------- the music ---------- */
function reelMusic(host,r,P){
  const box=sEl('section','rl-mus'),m=()=>r.reel.music||{};host.append(box);
  const set=async(v,play)=>{if(!await reelSave(r,{music:v},true))return;P.track=null;const was=P.on;P.pause();P.t=0;await P.load();if(P.dead)return;P.lines&&P.lines();if(play||was){if(!P.sound){reelKeep('sound','1');P.sound=true;P.sounds&&P.sounds()}P.play()}paint()};
  const paint=()=>{
    box.textContent='';const x=m(),T=(REELS.tracks||[]).find(t=>t.id===(x.track||(P.R&&P.R.track))),head=sEl('div','rl-mus-h');
    head.append(sEl('b','',x.off?'No music':x.song?'♪ '+(x.song_name||'Your song'):'♪ '+(T?T.name:'Music')),sEl('span','mut',x.off?'Only the sounds and the voice.':x.song?`Cut to its beat, ${Math.round(x.bpm||0)||'…'} a minute.`:T?T.line[0].toUpperCase()+T.line.slice(1)+'.'+(x.track?'':' It goes with this look.'):''));box.append(head);
    const row=sEl('div','rl-tracks');(REELS.tracks||[]).forEach(t=>{const b=reelBtnEl('rl-tr'+(!x.off&&!x.song&&T&&T.id===t.id?' on':''),t.name,()=>set({track:t.id,seed:x.track===t.id?x.seed:0},true));b.title=t.line;row.append(b)});box.append(row);
    const ops=sEl('div','rl-own');if(!x.song&&!x.off)ops.append(reelBtnEl('rl-ghost','Another tune',()=>set({track:T?T.id:'',seed:((x.seed||0)+1)%1000},true)));
    const f=document.createElement('input');f.type='file';f.accept='audio/*';f.hidden=true;const mine=reelBtnEl('rl-ghost','My own song',()=>f.click());f.onchange=async()=>{const s=f.files[0];if(!s)return;mine.disabled=true;mine.textContent='Listening to it…';const n=await reelUpload(r,s);if(n)await set({song:n,song_name:s.name.replace(/\.[^.]+$/,'')},true);else paint()};ops.append(mine,f);
    if((REELS.makers||[]).some(k=>k.makes.includes('music')))ops.append(reelBtnEl('rl-ghost','Have one made',()=>{const d=box.querySelector('.rl-make-f');if(d)return d.remove();reelMakeForm(box,r,'music',null,P)}));
    ops.append(reelBtnEl('rl-ghost',x.off?'Music back on':'No music',()=>set(x.off?{}:{off:true})));box.append(ops);
    if(x.song)box.append(sEl('p','mut rl-note','A song you didn’t make may need its owner’s permission before you post it.'));
  };
  P.music=paint;paint();
}
async function reelUpload(r,file){try{const q=await fetch('/api/reels/'+encodeURIComponent(r.id)+'/media',{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:file}),d=await q.json();if(!q.ok)throw new Error(d.error||'it was refused');return d.name}catch(e){toast('That file couldn’t be used: '+(e.message||e),{kind:'err'});return ''}}
/* ---------- made by a service that is connected, or with a key of their own ---------- */
function reelMakeForm(host,r,kind,shot,P){
  const M=(REELS.makers||[]).filter(m=>m.makes.includes(kind)).map(m=>({id:m.server,name:m.name,prices:m.prices})),O=(REELS.own||[]).filter(o=>o.kind===kind).map(o=>({id:'own',name:o.name,cost:o.cost||'a few cents'}));const all=[...M,...O];
  const f=sEl('form','rl-make-f'),i=document.createElement('input');let by=all[0];i.type='text';i.maxLength=400;i.placeholder={music:'What should it feel like? Leave it empty to follow the reel.',voice:'What should the voice be like? A calm British woman…',clip:'What should it show? Leave it empty to follow the line.',pic:'What should it show? Leave it empty to follow the line.'}[kind];i.setAttribute('aria-label',i.placeholder);
  if(!all.length){f.append(sEl('p','mut rl-note','Connect a service that makes '+{music:'music',voice:'speech',clip:'video',pic:'pictures'}[kind]+' and it shows up here.'),reelBtnEl('rl-ghost','Open Connectors',()=>{STORE_TAB='extensions';openApp('store');refreshApp('store')}));host.append(f);return}
  const who=sEl('div','rl-tracks'),go=sEl('button','rl-main-b sm'),note=sEl('p','mut rl-note');go.type='submit';
  const paint=()=>{who.textContent='';all.forEach(a=>who.append(reelBtnEl('rl-tr'+(a===by?' on':''),a.name,()=>{by=a;paint()})));go.textContent='Ask '+(by.id==='own'?'for it':by.name);note.textContent=by.id==='own'?`It uses your own key: ${by.cost}.`:by.prices?'It says what it costs first. Nothing is made until you say yes on the card.':'Nothing is made until you say yes on the card. This service doesn’t say its price beforehand.'};
  if(all.length>1)f.append(who);const row=sEl('div','rl-chg');row.append(i,go);f.append(row,note);paint();
  f.onsubmit=async e=>{e.preventDefault();if(by.id==='own'&&!await osDialog({title:'Make it with your own key?',message:`This costs ${by.cost}, charged to your key.`,confirmText:'Make it'}))return;const s=P&&P.R;await reelAct(r,'make',{kind,by:by.id,ask:i.value.trim(),shot,yes:by.id==='own',seconds:s?s.dur:30,bpm:s?s.bpm:100});if(!REELS.err[r.id])f.remove()};host.append(f);if(!('ontouchstart' in window))i.focus();
}
/* ---------- the person's own styles ---------- */
function reelStyleBar(host,r){
  const s=reelStyleOf(REELS.look),old=host.querySelector('.rl-sty');if(old)old.remove();if(!s&&!REELS.styling)return;const box=sEl('section','rl-sty');
  const f=sEl('form','rl-chg'),i=document.createElement('input');i.type='text';i.maxLength=600;i.placeholder=s&&!REELS.styling?'Change it: slower cuts, a deeper green, jazz instead…':'Warm, like an old travel film, in our green, calm, with jazz…';i.setAttribute('aria-label',s&&!REELS.styling?'Change this style in your words':'What your style should be like');const go=sEl('button','rl-main-b sm',s&&!REELS.styling?'Change it':'Make the style');go.type='submit';f.append(i,go);
  if(s&&!REELS.styling){const w=sEl('div','rl-sty-w');w.append(sEl('b','',s.name));(s.words||[]).forEach(x=>w.append(sEl('span','',x)));box.append(w)}else box.append(sEl('b','','A look of your own'),sEl('p','mut rl-note','Say what it should feel like: colours, letters, how it cuts, the music, your name in the corner.'));
  box.append(f);if(s&&!REELS.styling){const o=sEl('div','rl-own');o.append(reelBtnEl('rl-ghost','Publish to the registry',()=>{if(typeof regPublishFrom==='function')regPublishFrom('reel',s.id)}),reelBtnEl('rl-ghost','Delete',async()=>{if(!await osDialog({title:'Delete this style?',message:'Reels made in it keep their videos.',confirmText:'Delete',danger:true}))return;try{await apiJSON('/api/reels/styles/'+s.id,{method:'DELETE'})}catch(e){}REELS.styles=REELS.styles.filter(x=>x.id!==s.id);REELS.pick.delete(s.id);REELS.look=REELS.looks[0].id;REELS.pick.add(REELS.look);if(r.reel.look===s.id)await reelSave(r,{look:s.base},true);reelPaint()}));box.append(o)}
  f.onsubmit=async e=>{e.preventDefault();const ask=i.value.trim();if(!ask){i.focus();return}go.disabled=true;go.textContent='Choosing…';try{const d=await apiJSON('/api/reels/styles',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ask,id:s&&!REELS.styling?s.id:''})});REELS.styles=[d.style,...REELS.styles.filter(x=>x.id!==d.style.id)];REELS.styling=false;REELS.look=d.style.id;REELS.pick=new Set([d.style.id]);if((d.said||[]).length)toast(d.said[0][0].toUpperCase()+d.said[0].slice(1)+'.');REELS.autoplay=true;reelPaint()}catch(err){go.disabled=false;go.textContent='Try again';toast('That didn’t work: '+(err.message||err),{kind:'err'})}};
  host.append(box);if(REELS.styling&&!('ontouchstart' in window))i.focus();
}
/* ---------- the first line, and the facts ---------- */
function reelOpenings(box,r){
  const O=r.reel.openings||[];if(!O.length)return;const w=sEl('div','rl-openings'),now=r.reel.shots[0];w.append(sEl('small','mut','Other ways to open'));
  O.forEach((o,k)=>{const b=reelBtnEl('rl-open-b',o,()=>reelSave(r,{shots:r.reel.shots.map((s,j)=>j?s:{...s,say:o,key:''}),openings:O.map((q,j)=>j===k?now.say:q)}));b.title='Open with this line';w.append(b)});box.append(w);
}
function reelFacts(box,r){
  if(!(r.facts||[]).length)return;const d=document.createElement('details');d.className='rl-facts';const s=document.createElement('summary');s.textContent=`Where the facts come from (${r.facts.length})`;d.append(s);const u=sEl('ul');r.facts.forEach(f=>{const li=sEl('li','',f.say+' '),a=document.createElement('a');a.href=f.url;a.target='_blank';a.rel='noopener noreferrer';a.textContent=f.from||f.url.replace(/^https?:\/\//,'').split('/')[0];li.append(a);u.append(li)});d.append(u);box.append(d);
}
/* the other parts of a series, one tap away */
function reelSeries(h,r){
  if(!r.series)return;const L=(REELS.list||[]).filter(x=>x.series&&x.series.id===r.series.id).sort((a,b)=>a.series.part-b.series.part);if(L.length<2)return;const w=sEl('div','rl-tracks rl-series');w.append(sEl('small','mut',r.series.title||'A series'));
  L.forEach(x=>{const b=reelBtnEl('rl-tr'+(x.id===r.id?' on':''),x.series.part+'. '+(x.reel.title||'Part '+x.series.part),()=>{REELS.cur=x.id;REELS.look=x.reel.look;REELS.pick=new Set([x.reel.look]);reelPaint()});w.append(b)});h.append(w);
}
var REEL_SIGN={bars:'▥',list:'☰',points:'📈',versus:'⇄',times:'⏱',share:'⣿',map:'🗺',chat:'💬',quote:'“'};
function reelSees(s){const k=Object.keys(REEL_SIGN).find(k=>s[k]);return s.num?s.num.value:k?REEL_SIGN[k]:'Aa'}
/* ---------- what is asked before one is written ---------- */
function reelAsks(f){
  const o=REELS.form,w=sEl('div','rl-opts');o.seconds=o.seconds||30;const seg=(name,rows,key)=>{const g=sEl('div','rl-shapes');g.setAttribute('role','group');g.setAttribute('aria-label',name);rows.forEach(([v,t,hint])=>{const b=reelBtnEl(o[key]===v?'on':'',t,()=>{o[key]=v;[...g.children].forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',String(x===b))})});b.title=hint||'';b.setAttribute('aria-pressed',String(o[key]===v));g.append(b)});return g};
  w.append(seg('How long',(REELS.lengths||[30]).map(n=>[n,n+' s',`About ${n} seconds`]),'seconds'));o.parts=o.parts||0;w.append(seg('How many',[[0,'One','One reel'],[3,'3 parts','A series: three that follow on from each other'],[5,'5 parts','A series: five that follow on from each other']],'parts'));
  if(REELS.find){if(o.find===undefined)o.find=true;const l=sEl('label','rl-find'),c=document.createElement('input');c.type='checkbox';c.checked=o.find;c.onchange=()=>{o.find=c.checked};l.append(c,sEl('span','','Look the facts up first'));l.title='Your AI searches the web and keeps where each fact came from. It takes a few minutes longer.';w.append(l)}
  f.after(w);
}
