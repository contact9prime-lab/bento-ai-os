/* ================= the first run: three questions, one screen each =================
   Who you are, something to think with, and what you came for. Then the one step that does
   it, and Bento is at work. Measured on the setup this replaces (packaging/dev/first-run):
   eleven steps on a rail, a finished page that asked you to add another person, and a first
   answer that called itself "much like a chat website".

   It is the same arc as the Setup app (14b): the same steps, probed by the server, and the
   same panes for the brain and for what gets made. Only the frame is different: no rail, no
   list of what's left, no "you will end up with". Everything setup no longer asks is offered
   on Home when it is useful (nextup.py), and is in the Setup app.

   On the kit. GUI, SUI and a phone: this. TUI: `bento setup` walks the same three. */
var OB1={me:{name:'',user:'',mine:false}};
var OB1_LABELS=['You','Its brain','What you came for'];

/* The first run's frame, or false when this is the Setup app or somebody asked for every step. */
function obFirst(){
  const S=OB.state;
  return !!(S&&(!S.complete||OB.solo)&&!OB.all&&OB.host&&OB.host.id==='ob-wiz');
}
function obFirstAt(id){return id==='account'?0:id==='model'?1:2}

function obFirstRender(){
  const S=OB.state,s=obStep(OB.open)||S.steps[0],at=obFirstAt(s.id);
  const pane=kEl('div','ob-pane ob1-pane');pane.id='ob-pane';
  const labels=OB1_LABELS.slice();if(['crew','screen','voice'].includes(s.id))labels[2]='This screen';
  const top=kInline(kStepper(labels,at,i=>{
    const id=['account','model','outcome'][i];if(obStep(id)){OB.open=id;obRender()}}));
  top.classList.add('ob1-top');
  const out=S.needs_account?null:kBtn(OB.solo?'Close':innerWidth<560?'Later':'Finish later',()=>{markSetupComplete();OB.done()},{kind:'quiet',size:'sm'});
  const bar=kEl('div','ob1-bar');bar.append(top);if(out)bar.append(kInline(out));
  OB.host.replaceChildren(bar,pane);
  OB.host.classList.add('ob1');
  obPane(pane,s);
}

/* What stands under the question on the first run: only what somebody may need right now. */
function obFirstFoot(s){
  if(s.id==='account')return '<button class="wiz-back" id="ob-restore">Moving from another machine? Restore a backup</button>';
  if(['goal','project','app','company'].includes(s.id))return '<button class="wiz-back" id="ob1-back">Something else instead</button>';
  if(s.optional&&!['model','outcome'].includes(s.id))return '<button class="wiz-back" id="ob-skip">Skip this</button>';
  return '';
}

/* The account: a name, a password. The username is worked out from the name and shown, because
   it is what they type on their phone; tapping it changes it. */
function obAcctSlug(name){
  return String(name||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z0-9]+/g,'.').replace(/^\.+|\.+$/g,'').split('.')[0].slice(0,30);
}
function obAcctFirst(box){
  const st=OB1.me;let pw='';
  const line=kEl('div');
  const user=kInput({value:st.user,label:'Username',max:31,placeholder:'ada',on:v=>{st.user=v.trim().toLowerCase();st.mine=true}});
  user.autocapitalize='none';user.spellcheck=false;
  const userField=kField('Username',user,'Small letters and numbers. It is what you type to sign in.');
  userField.hidden=true;
  const says=()=>{
    if(!st.mine)st.user=obAcctSlug(st.name);
    const ok=st.user.length>1;
    userField.hidden=!(st.mine||(st.name.trim()&&!ok));
    if(!st.mine)user.value=ok?st.user:'';
    line.replaceChildren(...(ok&&!st.mine?[kLinks('You sign in as ',[kInLink(st.user,()=>{st.mine=true;says();user.focus()},'Change it')])]:[]));
  };
  const name=kInput({value:st.name,label:'Your name',max:60,placeholder:'Ada',on:v=>{st.name=v;says()}});
  name.id='ob-u-disp';name.autocomplete='name';
  const pass=kInput({label:'Password',max:200,placeholder:'At least 8 characters',on:v=>{pw=v}});
  pass.type='password';pass.id='ob-u-pass';pass.autocomplete='new-password';
  const go=kBtn('Continue',async()=>{
    if(!st.name.trim()||st.user.length<2){says();(st.name.trim()?user:name).focus();return obMsg('What should Bento call you?','warn')}
    if(pw.length<8){pass.focus();return obMsg('Pick a password of at least 8 characters.','warn')}
    go.disabled=true;obMsg('Making your account…');
    let d;
    try{d=await apiJSON('/api/users',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({name:st.user,display:st.name.trim(),password:pw,role:'admin'})})}
    catch(e){go.disabled=false;if(/user ?name|name/i.test(e.message)){st.mine=true;says()}return obMsg(e.message,'warn')}
    obMsg('');
    connectAgain();          // the page's live connection is this person's from here on
    if(d.recovery_code&&typeof sealShowCode==='function')await sealShowCode(d.recovery_code,
      'Your saved passwords and website sign-ins are locked with your password. If you forget it, this code is the only way back in.');
    if(typeof usersBoot==='function')usersBoot();
    obRefresh(true);
  },{kind:'primary'});
  go.id='ob-u-go';
  [name,pass,user].forEach(i=>i.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();go.click()}}));
  box.replaceChildren(kInline(kField('Your name',name),line,userField,kField('Password',pass),kBar({},go)));
  says();setTimeout(()=>name.focus({preventScroll:true}),260);
}

/* The app somebody asked for in setup is started here and now: setup steps aside, Home shows it
   being made, and it opens by itself when it's ready (homeMade, 01j-home.js). It is asked for in Chat,
   which makes a small app in one pass. App Studio's four stages were used first, and measured with
   Claude Code the first thing somebody ever sees Bento make took about four times as long. */
function obBuildNow(text){
  if(!text)return false;
  if(!ws||ws.readyState!==1)return false;
  try{sessionStorage.setItem('home.open','app')}catch(e){}
  obDoneNow();
  const ask=/\b(app|tool|tracker|timer|calculator|planner)\b/i.test(text)&&/^\s*(make|build|create)\b/i.test(text)?text:'Make me a small app: '+text;
  ws.send(JSON.stringify({type:'chat',text:ask,conversation_id:null,images:[],model:'',surface:'gui',origin:'user',title:text}));
  return true;
}
/* What they typed is a plain request: setup ends and it is asked in Chat, so nobody types it twice. */
function obAskFirst(text){if(obFirst())obDoneNow();else obClose();setTimeout(()=>homeSay(null,text),250)}
/* Setup is over: written down, and the desktop underneath is Home. */
function obDoneNow(){
  markSetupComplete().then(()=>{if(OB.state)OB.state.complete=true;if(typeof homeLoad==='function')homeLoad(true)});
  obClose();
}
/* After a step on the first run: on to what's left, or out to Home when nothing is. */
function obFirstNext(){
  const S=OB.state;
  if(OB.owed&&obStep('model')&&obStep('model').status==='done'){obDoneNow();return obAskOwed()}
  if(S.next&&!(OB.solo&&!['account','model','outcome'].includes(S.next))){OB.open=S.next;return obRender()}
  obDoneNow();
}
/* A question asked before there was anything to answer it. It was never saved, so it is kept here and
   asked again in its own chat the moment there is a brain, rather than typed twice. */
function obAskOwed(){
  const q=OB.owed;OB.owed=null;
  if(q&&q.text)setTimeout(()=>homeSay(q.cid,q.text),300);
}
/* "Give it a brain", from an error, Home or the empty chat: that one question, not the list of every
   setting setup knows about, which is where it used to land. */
function obBrainAsk(){return obShow({step:'model',solo:true})}
