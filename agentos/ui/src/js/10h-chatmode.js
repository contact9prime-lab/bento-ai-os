/* The chat's mode: how much this chat asks its person (policy.CHAT_MODES, docs/design/blocks.md).
   Ask, Auto or Don't ask, or the account's own (Settings → Permissions → Chat mode). The header's
   select reads and writes /api/conversations/{cid}/mode; a chat not started yet keeps the pick in
   CHATMODE.pending and gives it to the conversation as soon as it exists. Each change is a ledger
   row on the server. A mission has no mode. TUI: `bento chat mode`. */
var CHATMODE=CHATMODE||{pending:'',account:'auto'};
var CHATMODE_WORDS={ask:'Ask',auto:'Auto',dont:"Don't ask"};
var CHATMODE_OF={paranoid:'ask',balanced:'auto',full:'dont'};
function chatModeAccount(autonomy){
  CHATMODE.account=CHATMODE_OF[autonomy]||'auto';
  const sel=document.getElementById('modesel');if(!sel)return;
  const o=sel.querySelector('option[value=""]');if(o)o.textContent='Account ('+CHATMODE_WORDS[CHATMODE.account]+')';
}
async function chatModeLoad(cid){
  const sel=document.getElementById('modesel');if(!sel||!cid)return;
  if(CHATMODE.pending){const p=CHATMODE.pending;CHATMODE.pending='';await chatModePut(cid,p);return}
  try{
    const d=await (await fetch('/api/conversations/'+encodeURIComponent(cid)+'/mode')).json();
    if(cid!==currentConv)return;
    chatModeAccount(Object.keys(CHATMODE_OF).find(k=>CHATMODE_OF[k]===d.account)||'balanced');
    sel.value=d.from==='chat'?d.mode:'';
    sel.title=d.from==='chat'?'This chat: '+CHATMODE_WORDS[d.mode]:'This chat uses your account\'s mode: '+CHATMODE_WORDS[d.mode];
  }catch(e){}
}
async function chatModePut(cid,mode){
  const r=await fetch('/api/conversations/'+encodeURIComponent(cid)+'/mode',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)return toast(d.error||'could not change the mode',{kind:'err'});
  toast(mode?'This chat: '+CHATMODE_WORDS[mode]:'This chat uses your account\'s mode');
  chatModeLoad(cid);
}
function chatModeSet(mode){
  if(!currentConv){CHATMODE.pending=mode;
    return toast(mode?'This chat will be '+CHATMODE_WORDS[mode]+' once it starts':'This chat will use your account\'s mode')}
  chatModePut(currentConv,mode);
}
