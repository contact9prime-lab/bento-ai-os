/* ================= the pages of a document, a deck or a sheet Bento made =================
   Asked for as "we really need to ace the game of outputs". A file an answer made was a name and a
   Download button: nobody saw what they got until they had left Bento, and on a phone often not even
   then. Now its first pages are under the answer and Open shows all of them, here, on any screen.

   The page is laid out by the server from what the file was made from (agentos/maker), the same
   layout the file has, and drawn in a frame that runs no script (sandbox, and the response's own CSP).
   A file somebody changed since has no pages here: it opens in its own app, as before.

   GUI and SUI: this page. A phone: the same view, full screen. TUI: `bento make show FILE` opens the
   PDF's words; there is no picture in a terminal. */
var MADEVIEW_W={deck:1280,document:794,sheet:900};

function madePagesURL(path,strip,v){return '/api/files/pages?path='+encodeURIComponent(path)+(strip?'&strip=1':'')+(v?'&v='+encodeURIComponent(v):'')}
function madeFrame(path,kind,strip,v){
  const f=document.createElement('iframe');f.setAttribute('sandbox','');f.src=madePagesURL(path,strip,v);
  f.title=(strip?'The first pages of ':'The pages of ')+path.split('/').pop();f.className='mpv-frame';
  return f;
}
/* The small picture in the card: the first slides in a row, or the top of the first page. */
function madePeek(it){
  const b=document.createElement('button');b.type='button';b.className='mpv-peek mpv-'+it.made;
  b.setAttribute('aria-label','Show '+(it.name||'it'));
  const f=madeFrame(it.path,it.made,true,it.mtime);f.tabIndex=-1;f.loading='lazy';f.setAttribute('aria-hidden','true');
  b.append(f);b.onclick=()=>madeView(it.path);
  const fit=()=>{const w=b.clientWidth,h=b.clientHeight;if(!w||!h)return;
    if(it.paper){const s=Math.min((h-24)/it.paper[1],(w-24)/it.paper[0]);      // a page is shown whole, as paper
      f.style.width=it.paper[0]+'px';f.style.height=it.paper[1]+'px';f.style.transform='scale('+s+')';
      f.style.left=(w-it.paper[0]*s)/2+'px';f.style.top=(h-it.paper[1]*s)/2+'px';return}
    const n=MADEVIEW_W[it.made]||794,s=it.made==='deck'?h/720:Math.min(1,Math.min(w,it.made==='sheet'?640:440)/n);
    f.style.width=(it.made==='deck'?Math.ceil(w/s):n)+'px';f.style.height=Math.ceil(h/s)+'px';
    f.style.transform='scale('+s+')';f.style.left=(it.made==='deck'?0:Math.max(0,(w-n*s)/2))+'px'};
  new ResizeObserver(fit).observe(b);
  return b;
}
function madeViewClose(){const o=document.getElementById('madeview');if(!o)return;o.remove();document.removeEventListener('keydown',madeViewKey,true)}
function madeViewKey(e){if(e.key==='Escape'){e.stopPropagation();madeViewClose()}}
/* All its pages. False when Bento has none for this file, so the caller opens it the usual way. */
async function madeView(path){
  let d;try{const r=await fetch(madePagesURL(path)+'&info=1');if(!r.ok)return false;d=await r.json()}catch(e){return false}
  madeViewClose();
  const name=path.split('/').pop(),o=document.createElement('div');o.id='madeview';o.setAttribute('role','dialog');
  o.setAttribute('aria-modal','true');o.setAttribute('aria-label',name);
  const box=document.createElement('div');box.className='mpv-box';
  const top=document.createElement('div');top.className='mpv-top';
  const n=document.createElement('b');n.textContent=name;n.title=path;
  const act=(t,cls,fn,label)=>{const b=document.createElement('button');b.type='button';b.className=cls;b.textContent=t;b.onclick=fn;if(label)b.setAttribute('aria-label',label);return b};
  top.append(n,act('Ask for a change','endbtn',()=>madeChange(name)));
  if(!(typeof remoteClient==='function'&&remoteClient()))top.append(act('Open in its app','endbtn',()=>{madeViewClose();fileOpenHost(path)}));
  top.append(act('Download','pact',()=>fileDownload(path)),act('✕','endbtn mpv-x',madeViewClose,'Close'));
  const room=document.createElement('div');room.className='mpv-room';
  const f=madeFrame(path,d.kind,false,Date.now());room.append(f);box.append(top,room);o.append(box);
  const fit=()=>{const w=room.clientWidth,h=room.clientHeight;
    if(d.paper){const s=Math.min((w-24)/d.paper[0],(h-24)/d.paper[1]);
      f.style.width=d.paper[0]+'px';f.style.height=d.paper[1]+'px';f.style.transform='scale('+s+')';
      f.style.left=(w-d.paper[0]*s)/2+'px';f.style.top=(h-d.paper[1]*s)/2+'px';return}
    // a slide is a fixed size and is scaled to the room; a page and a sheet lay themselves out in it
    const s=d.kind==='deck'?w/MADEVIEW_W.deck:1;
    f.style.width=(w/s)+'px';f.style.height=(h/s)+'px';f.style.transform=s===1?'':'scale('+s+')'};
  o.onclick=e=>{if(e.target===o)madeViewClose()};
  document.body.append(o);document.addEventListener('keydown',madeViewKey,true);
  new ResizeObserver(fit).observe(room);fit();
  o.querySelector('.mpv-x').focus();
  return true;
}
/* The composer, started for you: the agent reads how the file was made and makes it again. */
function madeChange(name){
  madeViewClose();
  if(!document.querySelector('#feed'))openApp('chat');
  setTimeout(()=>{if(typeof input==='undefined'||!input)return;
    if(!input.value.trim())input.value='In '+name+', change ';
    input.dispatchEvent(new Event('input'));input.focus();input.setSelectionRange(input.value.length,input.value.length)},60);
}
