/* ================= Settings → Permissions → Other AI apps ======================================
   Asked for as "make sure any tool made has an MCP to it like goal, projects, companies, mission,
   agents": Claude Desktop, Cursor or a CLI in your own terminal reads your parts of Bento, and asks
   before it changes one (agentos/bentomcp.py). A key is made here, shown once and gone; the list says
   what each app reaches and when it last called.
   Built from the kit (00l-kit.js), text nodes only: an app's name is typed by a person.
   GUI: this. TUI: `bento mcp key NAME`, `bento mcp keys`, `bento mcp drop NAME`. SUI: this page. */
var AIAPPS={d:null,made:null,form:null};
async function aiAppsPaint(){
  const box=$('#s-aiapps');if(!box)return;
  try{AIAPPS.d=await apiJSON('/api/mcp/clients')}catch(e){box.replaceChildren(kRoot(kNote(String(e.message||e),'err')));return}
  aiAppsDraw();
}
function aiAppsDraw(){
  const box=$('#s-aiapps'),d=AIAPPS.d;if(!box||!d)return;
  const f=AIAPPS.form||(AIAPPS.form={name:'',parts:d.parts.map(p=>p.id),changes:true,days:0});
  const out=kStack();
  if(d.clients.length)out.append(kList(d.clients.map(c=>kRow({lead:kMark('k_puzzle','#2563eb','sm'),title:c.name,
    sub:(c.changes?'Reads, and asks before changing: ':'Reads: ')+c.parts.join(', ')+'. '+(c.last_at?'Last used '+aiAgo(c.last_at):'Not used yet')
      +(c.expires_at?', ends '+new Date(c.expires_at*1000).toLocaleDateString():'')+'.',
    meta:[kBtn('Disconnect',()=>aiAppsDrop(c),{size:'sm'})]}))));
  if(AIAPPS.made)out.append(aiAppsMade(AIAPPS.made));
  else{
    const go=kBtn('Make its key',aiAppsMake,{kind:'primary'}),i=kInput({placeholder:'Claude Desktop',value:f.name,max:40,label:'Which app is it?',on:v=>{f.name=v},enter:aiAppsMake});
    out.append(kCard({title:d.clients.length?'Connect another':'Connect one',sub:'It gets a key for the parts you tick, and nothing else here.'},
      kField('Which app is it?',i),
      kGrid(170,...d.parts.map(p=>{const c=kCheck(p.title,f.parts.includes(p.id),on=>{f.parts=on?[...f.parts,p.id]:f.parts.filter(x=>x!==p.id)});c.title=p.what;return c})),
      kCheck('It may ask to change them. You say yes to each change on a card.',f.changes,v=>{f.changes=v}),
      kField('Ends',kSelect([{value:'0',label:'When I disconnect it'},{value:'7',label:'In a week'},{value:'30',label:'In a month'},{value:'365',label:'In a year'}],String(f.days),v=>{f.days=+v})),
      kBar({},go)));
  }
  box.replaceChildren(kRoot(out));
}
function aiAgo(ts){const s=Date.now()/1000-ts;return s<120?'just now':s<7200?Math.round(s/60)+' minutes ago':s<172800?Math.round(s/3600)+' hours ago':Math.round(s/86400)+' days ago'}
function aiAppsMade(m){
  const c=kCard({mark:{icon:'check',tint:'#16a34a'},title:m.client.name+' has a key',sub:'Copy it now. Bento keeps only a fingerprint of it, so it can\'t be shown again.'});
  if(m.plain)c.append(kNote('This address is plain http, so the key can be read on the way. Use it on your own network or over Tailscale.','warn'));
  let pick=m.pick||m.setup[0].id;
  const s=m.setup.find(x=>x.id===pick),code=kCode(s.text);
  c.append(kField('Where are you adding it?',kSelect(m.setup.map(x=>({value:x.id,label:x.title})),pick,v=>{m.pick=v;aiAppsDraw()})),kText(s.how),code,
    kBar({},kBtn('Copy it',()=>chatClip(s.text),{kind:'primary'}),kBtn('Copy only the key',()=>chatClip(m.key)),kBtn('Done',()=>{AIAPPS.made=null;AIAPPS.form=null;aiAppsDraw()},{kind:'quiet'})));
  return c;
}
async function aiAppsMake(){
  const f=AIAPPS.form;if(!f.name.trim()){toast('Say which app this is for');return}
  if(!f.parts.length){toast('Tick at least one part');return}
  try{AIAPPS.made=await apiJSON('/api/mcp/clients',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(f)})}
  catch(e){toast(String(e.message||e),{kind:'err'});return}
  AIAPPS.form=null;aiAppsPaint();
}
async function aiAppsDrop(c){
  if(!await osConfirm('Disconnect '+c.name+'?','Its key stops working now. What it made here stays.'))return;
  try{await apiJSON('/api/mcp/clients/'+encodeURIComponent(c.id),{method:'DELETE'});toast('✓ '+c.name+' is disconnected')}catch(e){toast(String(e.message||e),{kind:'err'})}
  aiAppsPaint();
}
