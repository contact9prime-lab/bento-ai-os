/* What went wrong in this page goes to the server's diary (Logs, kind "page").
   A browser keeps its console to itself: a Town that came up dark in Safari on a Mac left
   nothing anybody could read. A handful per load, each message once, and never the text of
   a chat or a page: only what broke, where, and which browser and scene. */
var PAGE_REPORT={sent:{},n:0,max:8};
function pageBrowser(){
  const u=navigator.userAgent||'';let m;
  if((m=u.match(/Edg\/(\d+)/)))return 'Edge '+m[1];
  if((m=u.match(/Firefox\/(\d+)/)))return 'Firefox '+m[1];
  if((m=u.match(/Chrome\/(\d+)/)))return 'Chrome '+m[1];
  if((m=u.match(/Version\/([\d.]+).*Safari/)))return 'Safari '+m[1];
  return u.slice(0,80);
}
function pageReport(what,message,where){
  try{
    message=String(message||'').slice(0,600);if(!message)return;
    const key=what+'|'+message;
    if(PAGE_REPORT.sent[key]||PAGE_REPORT.n>=PAGE_REPORT.max)return;
    PAGE_REPORT.sent[key]=1;PAGE_REPORT.n++;
    let scene='';try{scene=typeof immersiveSceneNow==='function'?immersiveSceneNow():''}catch(e){}
    fetch('/api/page/report',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({what,message,where:String(where||'').slice(0,300),browser:pageBrowser(),scene,
        page:innerWidth+'x'+innerHeight+'@'+(devicePixelRatio||1)})}).catch(()=>{});
  }catch(e){}
}
if(typeof window!=='undefined'&&window.addEventListener){
  window.addEventListener('error',e=>{
    // a picture or a script that didn't load is an element's error, not the page's
    if(!e||!e.message)return;
    const f=String(e.filename||'').replace(location.origin,'');
    pageReport('error',e.message,f?(f+':'+(e.lineno||0)+':'+(e.colno||0)):'');
  });
  window.addEventListener('unhandledrejection',e=>{
    const r=e&&e.reason;if(!r)return;
    const msg=r&&r.message?r.message:String(r);
    // a fetch the server refused or a connection that dropped is said where it happened
    if(/Failed to fetch|NetworkError|Load failed|AbortError|aborted/i.test(msg))return;
    pageReport('promise',msg,r&&r.stack?String(r.stack).split('\n').slice(0,2).join(' | '):'');
  });
}
