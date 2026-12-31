/* ================= The Stage beside the chat ===================================================================
   Asked for as "when I am clicking on the chat X-ray, that should load the X-ray and Stage on the right, and it should have an option
   to open it in its own app, which should be the case on mobile". Pressing X-ray under an answer opened another window over the chat
   it was about.

   So an X-ray, a story and a scene that arrives while you are in a chat stand in the column on its right, where a file it names
   is already shown (10i chatPreview), with the answer still beside them. One press opens it in the Stage. There is ONE Stage
   (STAGE, stageBody): beside the chat or in its window, never both, so the window says where it went and brings it back.

   A phone and a narrow window have no room for two things: there it opens in the Stage, as before. TUI: `bento stage xray`. */
var SBESIDE={wrap:null,el:null,cid:''};
function stageIsBeside(){return !!(SBESIDE.el&&SBESIDE.el.isConnected)}
/* the chat there is room beside: the one `from` is in, or the one in front */
function stageBesideRoom(from){
  const wrap=from&&from.closest?from.closest('.chatwrap'):typeof feed!=='undefined'&&feed&&feed.isConnected&&(WM.wins.get('chat')||{el:document.createElement('i')}).el.classList.contains('active')?feed.closest('.chatwrap'):null;
  return wrap&&wrap.isConnected&&wrap.clientWidth>=CHAT_PREVIEW_MIN&&!document.body.classList.contains('dev-mobile')&&!document.body.classList.contains('phone')?wrap:null;
}
/* make the place for it. False when there is no room: the caller opens the Stage instead */
function stageBeside(from){
  if(stageIsBeside()){stageBesideTop();return true}
  const wrap=stageBesideRoom(from);if(!wrap)return false;
  const old=wrap.querySelector('.cprev');if(old)old.remove();
  const p=sEl('aside','cprev stage');p.setAttribute('aria-label','The Stage, beside the chat');
  const top=sEl('div','cprev-top'),body=sEl('div','stage-body cprev-stage');p.append(top,body);
  wrap.append(p);wrap.classList.add('previewing');
  Object.assign(SBESIDE,{wrap,el:body,cid:typeof currentConv!=='undefined'?currentConv:''});
  stageBesideTop();
  const w=WM.wins.get('stage');if(w)stageAway(w);
  return true;
}
function stageBesideTop(){
  const p=SBESIDE.el&&SBESIDE.el.parentElement;if(!p)return;
  const top=p.querySelector('.cprev-top'),x=!!(STAGE.cur&&STAGE.cur.xray),n=sEl('b','',STAGE.cur&&STAGE.cur.paths?'The ways this chat took':x?'X-ray of this answer':'On the Stage');n.title=(STAGE.cur&&STAGE.cur.question)||'';
  const open=sEl('button','endbtn','Open in the Stage');open.type='button';open.title='In a window of its own';open.onclick=stageBesideOut;
  const shut=sEl('button','endbtn','\u00d7');shut.type='button';shut.title='Close';shut.setAttribute('aria-label','Close');shut.onclick=()=>stageBesideClose();
  top.replaceChildren(n,open,shut);
}
/* its own window, with exactly what was showing */
function stageBesideOut(){
  stageBesideClose(true);STAGE.held=Date.now()+15000;
  const w=WM.wins.get('stage');if(w){focusWin(w);stagePaint()}else openApp('stage');
}
function stageBesideClose(moving){
  const {wrap,el}=SBESIDE;if(!el)return;
  Object.assign(SBESIDE,{wrap:null,el:null,cid:''});
  if(!moving)stageQuiet();else{if(typeof bigStop==='function')bigStop();if(typeof storyDrop==='function')storyDrop()}
  if(el.parentElement)el.parentElement.remove();if(wrap)wrap.classList.remove('previewing');
  if(!moving&&WM.wins.get('stage'))stagePaint();
}
/* the window while the Stage is beside the chat: where it is, and the way back */
function stageAway(w){
  const b=w.el.querySelector('.wbody');if(!b)return;
  if(typeof bigStop==='function')bigStop();if(typeof reelStop==='function')reelStop();if(typeof storyDrop==='function')storyDrop();
  const e=sEl('div','st-empty'),go=sEl('button','pact','Show it here');go.type='button';go.onclick=stageBesideOut;
  e.append(sEl('div','st-empty-h','It\u2019s beside your chat now'),go);b.replaceChildren(e);
}
