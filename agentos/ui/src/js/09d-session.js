/* ================= How long a sign-in lasts, seen from the page =================
   The server decides (remote.policy): days, minutes with nothing done, and whether the cookie must
   stay on the browser and network it was signed in on. The page does two things only:

   - It tells the idle clock when the person really does something (a key, a tap, a click), at most
     once a minute, through /api/session/alive. A page that sits open only polls with GETs, and
     those never count, so a desktop left open in another room still signs itself out.
   - When its socket drops and the server says the session is gone, it goes to the sign-in page
     with the server's own sentence, instead of reconnecting forever.

   A minute before the idle limit it says so once, in a toast. Nothing here can extend a session
   beyond what the server allows: the server keeps its own clock.
   GUI: this. TUI: the terminal signs in per session and has no idle clock of its own; the server's
   still ends a cookie it holds. SUI: the same page. State is `var`: 09-websocket.js calls in. */
var SESSIONP={idle:0,last:0,sent:0,warned:false,timer:0,known:false};

async function sessionPolicyLoad(){
  try{const d=await apiJSON('/api/session/policy');
    SESSIONP.idle=(d.effective&&d.effective.idle)|0;SESSIONP.known=!!d.signed_in;SESSIONP.policy=d}
  catch(e){SESSIONP.idle=0}
  sessionIdleArm();
}
function sessionSeen(){
  SESSIONP.last=Date.now();SESSIONP.warned=false;
  if(!SESSIONP.idle||!SESSIONP.known)return;
  if(Date.now()-SESSIONP.sent<60000)return;
  SESSIONP.sent=Date.now();
  fetch('/api/session/alive',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'}).catch(()=>{});
}
function sessionIdleArm(){
  clearInterval(SESSIONP.timer);SESSIONP.timer=0;
  if(!SESSIONP.idle||!SESSIONP.known)return;
  SESSIONP.last=SESSIONP.last||Date.now();
  SESSIONP.timer=setInterval(()=>{
    const left=SESSIONP.idle*60000-(Date.now()-SESSIONP.last);
    if(left<=60000&&left>0&&!SESSIONP.warned){
      SESSIONP.warned=true;
      toast('You’ll be signed out in a minute unless you do something here.',{kind:'warn',ms:15000});
    }
    if(left<=0)sessionGoneCheck();
  },15000);
}
/* the socket dropped: is it the server, or is it this sign-in? */
async function sessionGoneCheck(){
  let r=null;
  try{r=await fetch('/api/session/policy',{cache:'no-store'})}catch(e){return false}
  if(r.status!==401)return false;
  let why='';try{why=((await r.json())||{}).error||''}catch(e){}
  if(why==='sign in required')why='';
  location.replace('/login'+(why?'?why='+encodeURIComponent(why):''));
  return true;
}
['keydown','pointerdown','wheel','touchstart'].forEach(t=>document.addEventListener(t,sessionSeen,{passive:true,capture:true}));
setTimeout(sessionPolicyLoad,1500);
