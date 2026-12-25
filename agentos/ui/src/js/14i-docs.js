/* ================= Docs: the manual, on the kit =================
   Two views. The front page is one question ("What would you like to know?") over every guide with one line
   about it, in the order somebody would want them (agentos/manual.py reads both from docs/README.md). A guide
   opens set to be read, with the list of its parts beside it.

   It showed the raw HTML of the front page and, on a phone, a list of guides beside a strip of text one word
   wide. Everything is text nodes now (kDoc), so whatever a file holds is words.

   Faces. GUI and SUI: this window. Phone: the same page in one column. TUI: tab 8 and `bento docs`.
   `var`: 16-mcp opens a server's own manual by setting docsCur before this file has run. */
var docsCur=(typeof docsCur==='string'&&docsCur)||'',DOCS_ASK=(typeof DOCS_ASK==='string'&&DOCS_ASK)||null;
var DOCSV={list:null,q:'',came:''};

async function renderDocs(body){
  const keep=kKeep(body);
  if(!DOCSV.list){
    body.replaceChildren(kRoot(kPage({},kText('Opening the manual…'))));
    try{DOCSV.list=(await apiJSON('/api/docs')).docs}catch(e){return body.replaceChildren(kRoot(kPage({},kEmpty({icon:'k_book',title:'The manual couldn’t be opened',body:String(e.message||e),action:kBtn('Try again',()=>refreshApp('docs'))}))))}
  }
  if(!DOCSV.list.length)return body.replaceChildren(kRoot(kPage({},kEmpty({icon:'k_book',title:'No manual here',body:'This install came without its guides.'}))));
  if(docsCur)return docsGuide(body);
  body.replaceChildren(docsFront());if(keep)keep(body);
}
function docsGo(file){docsCur=file||'';refreshApp('docs')}

/* ---- the front page ---- */
function docsFront(){
  const list=kStack(),ans=kStack(),find=kSearch('How do I send my Brief to my phone?',DOCSV.q,v=>{DOCSV.q=v;paint()}),i=find.querySelector('input');
  const ask=()=>{const q=i.value.trim();if(q){kUsed(i);docsAsk(q,ans,'')}else i.focus()};
  i.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();ask()}});
  const row=d=>kRow({title:d.short,sub:d.about,on:()=>docsGo(d.file)});
  const paint=()=>{
    const w=DOCSV.q.trim().toLowerCase().split(/\s+/).filter(x=>x.length>1),all=DOCSV.list.filter(d=>d.group);
    // words somebody types as a question are for the agent: the list only narrows when it finds something
    const hit=w.length?all.filter(d=>w.every(x=>(d.title+' '+d.short+' '+d.about+' '+d.file).toLowerCase().includes(x))):[];
    if(hit.length)return list.replaceChildren(kSec({title:kCount(hit.length,'guide','guides')},kList(hit.map(row))));
    const groups=[...new Set(all.map(d=>d.group))],more=['More','How it is designed','Other languages'];
    const main=groups.filter(g=>!more.includes(g)).map(g=>kSec({title:g},kGrid(300,all.filter(d=>d.group===g).map(d=>kCard({title:d.short,body:d.about,on:()=>docsGo(d.file)})))));
    const rest=groups.filter(g=>more.includes(g)).map(g=>kFold(g,{},kList(all.filter(d=>d.group===g).map(d=>kRow({title:d.lang?d.title.replace(/^README — /,''):d.short,sub:d.about,on:()=>docsGo(d.file)})))));
    list.replaceChildren(...main,...rest);
  };
  paint();
  const r=kRoot(kPage({},kHead({title:'What would you like to know?',sub:agentName()+' answers from the manual and says which page it read.'}),
    kBar({fill:true},find,kBtn('Ask',ask,{kind:'primary'})),ans,list));
  r.dataset.docs='front';return r;
}

/* ---- one guide ---- */
async function docsGuide(body){
  const file=docsCur,old=body.querySelector('[data-docs]');
  if(!old||old.dataset.docs!==file)body.replaceChildren(kRoot(kPage({},kText('Opening it…'))));
  let d;try{d=await apiJSON('/api/docs/'+file.split('/').map(encodeURIComponent).join('/'))}catch(e){d=null}
  if(docsCur!==file)return;
  const back=kBtn('All guides',()=>docsGo(''),{kind:'quiet',icon:'arrowLeft',size:'sm'}),me=DOCSV.list.find(x=>x.file===file);
  if(!d){DOCSV.list=null;return body.replaceChildren(kRoot(kPage({},kBar({},back),kEmpty({icon:'k_book',title:'That page isn’t here',body:file}))))}
  const doc=kDoc(d.content,{on:a=>docsLink(file,a),pic:a=>docsPic(file,a)}),parts=kDocParts(doc),ans=kStack();
  const q=kInput({placeholder:'Ask about this page',label:'Ask about this page'}),ask=()=>{const t=q.value.trim();if(t){kUsed(q);q.value='';docsAsk(t,ans,file)}};
  q.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();ask()}});
  const same=me?DOCSV.list.filter(x=>x.group===me.group&&x.file!==file).slice(0,4):[];
  const main=kStack(doc,same.length?kSec({title:'Next to this one'},kGrid(240,same.map(x=>kCard({title:x.short,body:x.about,on:()=>docsGo(x.file)})))):null);
  main.append(kSec({title:'Not what you were looking for?',sub:agentName()+' has read the whole manual.'},kBar({fill:true},q,kBtn('Ask',ask)),ans));
  const r=kRoot(kPage({},kBar({},back),parts?kAside(main,parts,260):main));
  r.dataset.docs=file;body.replaceChildren(r);
}
/* an address inside a guide, from where that guide is: "../users.md#locks", "screenshots/a.png" */
function docsAt(from,addr){
  const out=from.split('/').slice(0,-1);
  for(const s of addr.split('#')[0].split('/')){if(s==='..')out.pop();else if(s&&s!=='.')out.push(s)}
  return out.join('/');
}
function docsLink(from,addr){
  const to=addr.startsWith('#')?from:docsAt(from,addr);
  if(to===from){const w=addr.slice(1).replace(/-/g,' '),h=[...document.querySelectorAll('[data-docs] h2,[data-docs] h3')].find(x=>x.textContent.toLowerCase().replace(/[^\w ]/g,'').startsWith(w));if(h)h.scrollIntoView({block:'start'});return}
  if(DOCSV.list.some(d=>d.file===to))return docsGo(to);
  toast('That file isn’t part of the manual on this machine.',{kind:'info'});
}
function docsPic(from,addr){return /^https?:/i.test(addr)||!/\.(png|jpe?g|gif|webp)$/i.test(addr)?'':'/api/docs/'+docsAt(from,addr)}

/* Ask the manual. An AGENT turn with search_docs and never a one-shot over the five closest passages: a real
   question ("why did my flow stop delegating?") is answered from two or three pages no single search returns
   together, and the agent can look again with better words. It names the page, so the answer can be checked. */
function docsAsk(text,box,file){
  const feed=kEl('div','k-stack'),card=kCard({title:text},feed);
  box.replaceChildren(card);
  const sink=miniFeed(feed,{scrollEl:feed,showThinking:false});
  agentTurn({text,cid:DOCS_ASK,origin:'copilot:docs',title:'✦ Docs',
    context:['You are answering a question about Bento itself, from inside its Docs app.',
      file?`The user is reading ${file}.`:'The user is on the front page of the manual.',
      'ALWAYS call search_docs first and answer from what it returns — this build\'s',
      'behaviour is what the manual says, not what a similar project does. Search again',
      'with different words if the first pass misses. Name the page you used (e.g.',
      '"see security.md"). If the manual genuinely does not cover it, say so plainly',
      'rather than filling the gap from memory. Two or three sentences unless asked for more.'
    ].join('\n'),
    sink,onCid:id=>{DOCS_ASK=id}});
}
