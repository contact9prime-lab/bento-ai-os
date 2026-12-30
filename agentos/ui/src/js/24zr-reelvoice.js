/* ---------------- Reels, who reads one aloud ----------------
   The narrator card under the player (on or off, which voice, hear it before choosing), another voice for one line, the person's
   own voice read line by line into the microphone, and getting the free natural voices. Asked for as "it doesn't have an option to
   have speaker narration" and "it should have different voices". Who can speak here is the server's answer (agentos/reelvoice.py).
   `var`/function declarations only. */
var REEL_VLIST={},REEL_VF={who:'',accent:''};
function reelWho(r){const v=r.reel.voice;return v?(v.by==='off'?null:v):REELS.narrator||null}
function reelSource(by){return (REELS.voices_from||[]).find(x=>x.by===by)||{by,name:by}}
/* what a voice is, in a few words */
function reelVoiceIs(v){
  if(v.by==='take')return 'One recording, cut to the lines.';const L=(REEL_VLIST[v.by]||[]).find(x=>x.id===v.voice);
  if(L&&L.who)return `${/^[AEIOU]/.test(L.accent)?'An':'A'} ${L.accent} ${L.who}, reading every line.`;const s=reelSource(v.by);return `Reads every line. ${s.name}${s.paid?', on your key':''}.`;
}
async function reelVoiceList(by){if(REEL_VLIST[by])return REEL_VLIST[by];const d=await apiJSON('/api/speech/voices?engine='+encodeURIComponent(by));return REEL_VLIST[by]=d.voices||[]}
/* every line read, once for these words and this voice; the words on screen then land where they are said */
async function reelVoices(row,tell){
  const who=reelWho(row),S=row.reel.shots;if(row.voice_old||!who&&!S.some(s=>s.voice&&s.voice.by!=='off'))return [];
  const k=row.id+':'+JSON.stringify([who,S.map(s=>[s.say,s.voice||0])]);if(REELS.voices[k])return REELS.voices[k];const K=await reelKit();REELS.ac=REELS.ac||new AudioContext();let all=[],why='';
  if(who&&who.by==='take'){const b=await (await fetch('/api/reels/'+encodeURIComponent(row.id)+'/pic/'+encodeURIComponent(who.take))).arrayBuffer();all=K.takes(await REELS.ac.decodeAudioData(b),S.map(s=>s.say),who.cuts)}
  const L=[];for(let i=0;i<S.length;i++){const v=S[i].voice||(who&&who.by==='take'?null:who);if(S[i].voice&&S[i].voice.by==='off'){L.push(null);continue}if(!v){L.push(all[i]||null);continue}if(tell)tell(i+1,S.length);
    try{const r=await reelSay(S[i].say,v);if(!r.ok)throw new Error((await r.json()).error||'it was refused');L.push(K.heard(await REELS.ac.decodeAudioData(await r.arrayBuffer())))}catch(e){why=String(e.message||e);L.push(null)}}
  if(why&&!L.some(Boolean))throw new Error(why);return REELS.voices[k]=L;
}
function reelSay(text,v){return fetch('/api/speech/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text,lead:true,engine:v.by,voice:v.voice||''})})}
/* one line in one voice, now; another tap stops it */
async function reelHearOne(text,v,b){
  if(REELS.one){const same=REELS.one.b===b;REELS.one.a.pause();REELS.one.b.classList.remove('say');REELS.one=null;if(same)return}
  const a=new Audio(),me=REELS.one={a,b};b.classList.add('say');const end=()=>{b.classList.remove('say');if(REELS.one===me)REELS.one=null};
  try{const r=await reelSay(text,v);if(REELS.one!==me)return;if(!r.ok)throw new Error((await r.json()).error||'it was refused');a.src=URL.createObjectURL(await r.blob());a.onended=()=>{URL.revokeObjectURL(a.src);end()};await a.play()}catch(e){end();if(e.name!=='AbortError')toast('That voice couldn’t speak: '+(e.message||e),{kind:'err'})}
}
/* ---------- the card ---------- */
function reelNarrator(host,r,P){
  const box=sEl('section','rl-mus rl-nar');host.append(box);let open='';
  const set=async v=>{if(!await reelSave(r,{voice:v},true))return false;reelVoiceNew(P);paint();if(REELS.words)REELS.words();return true};
  const paint=()=>{
    box.textContent='';const who=reelWho(r),head=sEl('div','rl-nar-h'),t=sEl('div','rl-mus-h');
    t.append(sEl('b','',who?'🎙 '+(who.name||'Narrator'):'🎙 No narrator'),sEl('span','mut',P.reading||(who?r.voice_old?'You changed the lines after they were read. Read them again, or pick a voice.':reelVoiceIs(who):r.reel.voice?'Only the music and the words on screen.':'Nobody reads it aloud yet. Pick a voice.')));if(who&&r.voice_old)t.lastChild.classList.add('bad');
    const sw=reelBtnEl('rl-sw'+(who?' on':''),'',()=>{if(who)return set({by:'off'});if(REELS.narrator)return set({});open='pick';paint()});sw.setAttribute('role','switch');sw.setAttribute('aria-checked',String(!!who));sw.setAttribute('aria-label','Read it aloud');sw.append(sEl('i'));head.append(t,sw);box.append(head);
    const ops=sEl('div','rl-own'),tab=(k,w)=>{const b=reelBtnEl('rl-ghost'+(open===k?' on':''),w,()=>{open=open===k?'':k;paint()});b.setAttribute('aria-expanded',String(open===k));ops.append(b)};
    tab('pick',who?'Change the voice':'Pick a voice');tab('mine','My own voice');if((REELS.makers||[]).some(m=>m.makes.includes('voice')))tab('make','Have it read');box.append(ops);
    if(open==='pick')reelVoicePick(box,{now:who,line:r.reel.shots[0].say,set:v=>set(v)});
    if(open==='mine')reelRecord(box,r,()=>{open='';reelVoiceNew(P);paint();if(REELS.words)REELS.words()});
    if(open==='make')reelMakeForm(box,r,'voice',null,P);
    if(who&&who.by!=='take'&&who.voice&&!REEL_VLIST[who.by]&&reelSource(who.by).ok)reelVoiceList(who.by).then(()=>{if(box.isConnected&&!box.contains(document.activeElement)&&!P.reading){const m=box.querySelector('.rl-mus-h .mut');if(m&&!r.voice_old)m.textContent=reelVoiceIs(who)}}).catch(()=>{});
  };
  P.told=paint;paint();
}
/* another voice, or other words: what was read before is no longer what plays */
function reelVoiceNew(P){P.pause();P.voices=null;P.track=null;P.t=0;P.load().then(()=>{if(!P.dead&&P.lines)P.lines()}).catch(()=>{})}
/* a list of voices to hear and choose from. `extra`: choices that come first, for one line */
function reelVoicePick(host,o){
  const F=REELS.voices_from||[],box=sEl('div','rl-vp');let by=(o.now&&F.some(x=>x.by===o.now.by)?o.now.by:(F.find(x=>x.ok)||F[0]||{}).by);host.append(box);
  const paint=async()=>{
    box.textContent='';if(o.extra){const e=sEl('div','rl-tracks');o.extra.forEach(x=>e.append(reelBtnEl('rl-tr'+(x.on?' on':''),x.name,()=>o.set(x.v))));box.append(e)}
    const src=sEl('div','rl-tracks');F.forEach(x=>{const b=reelBtnEl('rl-tr'+(x.by===by?' on':'')+(x.ok?'':' dim'),x.name,()=>{by=x.by;paint()});src.append(b)});box.append(src);
    const S=reelSource(by);if(!S.ok){box.append(sEl('p','mut rl-note',S.why));const b=reelBtnEl('rl-main-b sm',S.component?'Get them':'Set it up',()=>S.component?reelGetVoices(b,paint):placeSettings('voice')());box.append(b);return}
    if(S.paid)box.append(sEl('p','mut rl-note','Your key pays for each word it reads. A line that was read once is kept.'));
    const list=sEl('div','rl-vl'),fil=sEl('div','rl-tracks');box.append(fil,list);list.append(sEl('p','mut rl-note','Getting the voices…'));let L;try{L=await reelVoiceList(by)}catch(e){list.textContent='';list.append(sEl('p','mut rl-note',String(e.message||e)));return}
    const rich=L.some(v=>v.accent),find=document.createElement('input');
    if(rich){['','woman','man'].forEach(w=>fil.append(reelBtnEl('rl-tr'+(REEL_VF.who===w?' on':''),{'':'Everyone',woman:'Women',man:'Men'}[w],()=>{REEL_VF.who=w;paint()})));const sel=document.createElement('select');sel.className='rl-sel';sel.setAttribute('aria-label','Accent or language');['',...new Set(L.map(v=>v.accent))].forEach(a=>{const p=document.createElement('option');p.value=a;p.textContent=a||'Any accent';p.selected=REEL_VF.accent===a;sel.append(p)});sel.onchange=()=>{REEL_VF.accent=sel.value;draw()};fil.append(sel)}
    else if(L.length>12){find.type='search';find.placeholder='Find a voice';find.setAttribute('aria-label','Find a voice');find.oninput=()=>draw();fil.append(find)}
    const draw=()=>{list.textContent='';const q=find.value.trim().toLowerCase(),V=L.filter(v=>rich?(!REEL_VF.who||v.who===REEL_VF.who)&&(!REEL_VF.accent||v.accent===REEL_VF.accent):!q||(v.name+' '+(v.lang||'')).toLowerCase().includes(q)).slice(0,60);
      V.forEach(v=>{const on=o.now&&o.now.by===by&&o.now.voice===v.id,row=sEl('div','rl-v'+(on?' on':'')),me={by,voice:v.id,name:v.called||v.name},hear=reelBtnEl('rl-v-p','',()=>reelHearOne(o.line,me,hear));hear.setAttribute('aria-label','Hear '+me.name);
        const use=reelBtnEl('rl-v-b','',async()=>{use.disabled=true;if(await o.set(me)){o.now=me}});use.setAttribute('aria-pressed',String(!!on));use.append(sEl('b','',me.name),sEl('span','mut',v.accent?v.accent+' '+v.who:v.lang||''));row.append(hear,use);list.append(row)});
      if(!V.length)list.append(sEl('p','mut rl-note','No voice like that here.'))};draw();
  };paint();
}
/* the natural voices are a download the person says yes to, with its size and licences in view */
async function reelGetVoices(b,done){
  let c={};try{c=((await apiJSON('/api/components')).components||[]).find(x=>x.id==='natural-voice')||{}}catch(e){}
  if(c.available===false)return toast(c.reason||'They can’t be installed on this computer.',{kind:'err',ms:9000});
  if(!await osDialog({title:'Get the natural voices?',message:(c.unlocks||'About 350 MB, free, and they speak on this computer.')+' Licence: '+(c.licence||'Apache-2.0')+'.',confirmText:'Get them'}))return;
  const was=b.textContent;b.disabled=true;b.textContent='Downloading 350 MB…';
  try{const d=await (await fetch('/api/components/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:'natural-voice'})})).json();if(!d.ok)throw new Error(d.message||d.error||'it was refused');
    REEL_VLIST={};REELS.voices={};const k=await apiJSON('/api/reels/kit');Object.assign(REELS,{voices_from:k.voices_from,narrator:k.narrator});if(typeof SPEECH!=='undefined')SPEECH.loaded=false;toast('The voices are here. Tap ▶ to hear one.',{kind:'ok'});if(done)done()}
  catch(e){b.disabled=false;b.textContent=was;toast('They weren’t added: '+(e.message||e),{kind:'err',ms:9000})}
}
/* ---------- one line in another voice ---------- */
function reelLineVoice(li,r,n,P){
  const was=li.querySelector('.rl-drawer');li.parentElement.querySelectorAll('.rl-drawer').forEach(x=>x.remove());if(was&&was.dataset.k==='voice')return;const d=sEl('div','rl-drawer'),s=r.reel.shots[n],who=reelWho(r);d.dataset.k='voice';li.append(d);
  const set=v=>reelSave(r,{shots:r.reel.shots.map((x,j)=>{if(j!==n)return x;const y={...x};delete y.voice;if(v)y.voice=v;return y})});
  reelVoicePick(d,{now:s.voice||null,line:s.say,set,extra:[{name:who?'The narrator':'Nobody',v:null,on:!s.voice},...(who?[{name:'Leave it silent',v:{by:'off'},on:!!s.voice&&s.voice.by==='off'}]:[])]});
}
/* ---------- the person's own voice ----------
   One line at a time, large. A tap on Next says where the line ended; the recording is cut there, at the nearest silence. */
function reelRecord(host,r,done){
  const box=sEl('div','rl-rec');host.append(box);const S=r.reel.shots,can=!!(navigator.mediaDevices&&navigator.mediaDevices.getUserMedia&&window.MediaRecorder);
  const keep=async(blob,cuts,name)=>{box.textContent='';box.append(sEl('p','mut rl-note','Cutting it to the lines…'));
    try{const K=await reelKit();REELS.ac=REELS.ac||new AudioContext();const b=await REELS.ac.decodeAudioData(await blob.arrayBuffer());if(b.duration<S.length*.4)throw new Error('it is too short for '+S.length+' lines');
      const file=await reelUpload(r,new Blob([K.wav(b)],{type:'audio/wav'}));if(!file)return start();if(await reelSave(r,{voice:{by:'take',take:file,name,...(cuts?{cuts}:{})}},true)){toast('Your voice is on it. Press play.',{kind:'ok'});done()}else start()}catch(e){toast('That recording couldn’t be used: '+(e.message||e),{kind:'err'});start()}};
  const start=()=>{
    box.textContent='';box.append(sEl('p','mut rl-note',can?'The lines come up one at a time. Read each aloud, then tap Next.':'The microphone only works in a browser on this computer, or over https. A recording you made elsewhere works too: all the lines in order, with a pause after each.'));
    const row=sEl('div','rl-own');if(can)row.append(reelBtnEl('rl-main-b sm','Start reading',go));const f=document.createElement('input');f.type='file';f.accept='audio/*';f.hidden=true;f.onchange=()=>{if(f.files[0])keep(f.files[0],null,'Your recording')};row.append(reelBtnEl('rl-ghost','Use a recording',()=>f.click()),f);box.append(row)};
  const go=async()=>{
    let st;try{st=await navigator.mediaDevices.getUserMedia({audio:{echoCancellation:true,noiseSuppression:true}})}catch(e){return toast('The microphone isn’t allowed here. Allow it in the browser, then try again.',{kind:'err'})}
    if(REELS.P)REELS.P.pause();const M=new MediaRecorder(st),parts=[],cuts=[];let i=0,t0=0,last=0,drop=false;const off=()=>st.getTracks().forEach(t=>t.stop());M.ondataavailable=e=>e.data.size&&parts.push(e.data);M.onstart=()=>{t0=performance.now()};
    M.onstop=()=>{off();document.removeEventListener('keydown',key,true);if(!drop&&box.isConnected)keep(new Blob(parts,{type:M.mimeType}),cuts,'Your voice')};
    box.textContent='';const n=sEl('small','mut'),w=sEl('p','rl-rec-l'),row=sEl('div','rl-own'),next=reelBtnEl('rl-main-b sm','Next',()=>{const now=performance.now();if(!t0||now-last<400)return;last=now;if(i===S.length-1)return M.stop();cuts.push(Math.round(now-t0)/1000);i++;show()}),again=reelBtnEl('rl-ghost','Stop',()=>{drop=true;M.stop();start()});
    const show=()=>{n.textContent=`● Recording · line ${i+1} of ${S.length}`;w.textContent=S[i].say;next.textContent=i===S.length-1?'Done':'Next'},key=e=>{if(!box.isConnected){drop=true;try{M.stop()}catch(x){}return}if((e.key===' '||e.key==='Enter')&&!/INPUT|TEXTAREA/.test((e.target||{}).tagName||'')){e.preventDefault();e.stopPropagation();next.click()}};
    row.append(next,again);box.append(n,w,row);show();document.addEventListener('keydown',key,true);M.start();next.focus()};
  start();
}
