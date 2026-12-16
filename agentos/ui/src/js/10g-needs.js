/* ================= which service do you use: buttons under the question =================
   Asked for as "find the list of MCP and ask: do you have these accounts, Kite, INDmoney or
   Dhan, because you are in India". The lead searches for the services (find_services:
   Bento's checked list, the public registry, npm and GitHub) and asks in words; when its
   reply named them, the server says which (`needs` on the message and as a `needs` event)
   and the chat draws one button for each.

   A button only types the answer and sends it, as the person would have: the lead then
   connects that service through install_mcp_server, which asks on a card. So nothing here
   connects anything, and a phone or a terminal, which have no buttons, lose nothing.

   Chat only. An agent panel and the prompt bar show the same question in words. */

function needsRow(d,cid){
  const row=document.createElement('div');
  row.className='needs-row';row.dataset.cid=cid||'';
  const lab=document.createElement('span');lab.className='needs-lab';
  lab.textContent='I have an account with';row.appendChild(lab);
  (d.options||[]).forEach(o=>{
    const b=document.createElement('button');b.className='endbtn needs-opt';b.type='button';
    b.textContent=o.name;
    const none=o.kind==='none'||(!o.kind&&!o.catalog);
    b.title=(o.note?o.note+'. ':'')+(o.catalog?'One step to connect; you sign in to it yourself.'
      :none?'No connector was found for it. Bento will look again and ask before connecting anything.'
      :'Bento will say what it found and ask before connecting it.');
    b.onclick=()=>needsPick(cid,none?'I have an account with '+o.name+'. Find its connector.'
      :'I have an account with '+o.name+'. Connect it.');
    row.appendChild(b);
  });
  const none=document.createElement('button');none.className='endbtn needs-opt needs-none';none.type='button';
  none.textContent='None of these';
  none.onclick=()=>needsPick(cid,"I don't have an account with any of these.");
  row.appendChild(none);
  return row;
}
/* The answer goes into the chat it was asked in, through the ordinary send. */
function needsPick(cid,text){
  if(typeof currentConv==='undefined'||currentConv!==cid||typeof input==='undefined'||!input)return;
  if(typeof running!=='undefined'&&running){toast('It is still answering. Try again in a moment.');return}
  document.querySelectorAll('.needs-row').forEach(r=>r.remove());
  input.value=text;send();
}
function needsPut(msgEl,d,cid){
  if(!msgEl||!d||!(d.options||[]).length)return;
  msgEl.querySelectorAll('.needs-row').forEach(r=>r.remove());
  msgEl.appendChild(needsRow(d,cid));
}
/* Live: the reply that asked is the one being drawn. */
function needsLive(ev,cid,inChat){
  if(!inChat||typeof feed==='undefined'||!feed)return;
  const msgs=feed.querySelectorAll('.msg.assistant');
  needsPut(msgs[msgs.length-1],ev,cid);
  if(typeof scrollDown==='function')scrollDown();
}
/* A reopened chat: only when the question is still the last thing said. */
function needsRestore(cid,messages){
  if(typeof feed==='undefined'||!feed||!messages||!messages.length)return;
  const last=messages[messages.length-1];
  if(!last||last.role!=='assistant'||!last.meta||!last.meta.needs)return;
  const msgs=feed.querySelectorAll('.msg.assistant');
  needsPut(msgs[msgs.length-1],last.meta.needs,cid);
}
