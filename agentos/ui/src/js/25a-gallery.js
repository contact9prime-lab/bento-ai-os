/* ================= gallery — everything the agent made or was handed =================
   Note the `var`, not `let`: the bundle is one concatenated script and anything
   earlier in filename order that calls into this file would hit the temporal dead
   zone. Function declarations hoist across the whole bundle; module state does not. */
var galKind='';
var galQ='';
var galSel=null;
var galCap=null;

function galDur(s){s=Math.round(s);return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')}

async function galDelete(id){
  if(!await osConfirm('Delete this asset?','Its file is removed from disk too.',
                      {confirmText:'Delete',danger:true}))return;
  await fetch('/api/assets/'+id,{method:'DELETE'});
  galSel=null;toast('deleted');refreshApp('gallery');
}

/* Upload: a raw-body PUT, not multipart. A 200 MB video should never be
   base64-inflated into a JSON body, and multipart would mean a new dependency. */
function galPick(){
  const inp=document.createElement('input');
  inp.type='file';inp.multiple=true;
  inp.onchange=async()=>{
    for(const f of inp.files){
      try{
        const sp=(typeof activeSpace==='function'&&activeSpace())?activeSpace():'';
        const r=await fetch('/api/assets/raw?name='+encodeURIComponent(f.name),{
          method:'PUT',
          headers:Object.assign({'Content-Type':f.type||'application/octet-stream'},
                                sp?{'X-AgentOS-Space':sp}:{}),
          body:f});
        if(!r.ok){const e=await r.json().catch(()=>({}));toast(e.error||('upload failed: '+f.name))}
      }catch(err){toast('upload failed: '+f.name)}
    }
    refreshApp('gallery');
  };
  inp.click();
}
