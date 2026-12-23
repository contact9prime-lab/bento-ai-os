/* ================= Pop-ups: one column, and room made for it =================
   Asked for as "look at toasts and pop ups for experience, they overlap or stick around, they need
   to just be intuitive". There were four things that each placed themselves in a corner: the toasts,
   a floating approval card, the card Bento leaves (an idea, an update) and the bubble that says who
   is working. Two at once sat on each other, and on a phone they sat on the ask box.

   Now they stand in one column (#pops): what needs an answer on top, then a card, then toasts, then
   the bubble. The column stands clear of what you're using: the dock, the ask box, a phone's tabs,
   Chat's message box, measured where they are (popsFit), not guessed.

   What a toast does (toast() in 00-core.js):
   - it stays as long as it takes to read, longer with a button, and waits while you point at it or
     while the page is in the background;
   - the same words said again are one toast with a count, and a new word about the same thing
     (`key`) takes the old one's place;
   - at most three; one with a button is the last to go;
   - one that waits for you (`ms` of a minute or more) tucks into a small pill after a few seconds,
     so it never sits on your work, and goes when what it's about is settled (`until`).

   GUI, SUI and the phone: this. TUI: its own line at the bottom. */
var POPS=POPS||{t:0};

function popsHost(){
  let h=document.getElementById('pops');
  if(!h){h=document.createElement('div');h.id='pops';document.body.appendChild(h);
    addEventListener('resize',()=>popsFit())}
  return h;
}
function popsAdd(el){const h=popsHost();if(el.parentNode!==h)h.appendChild(el);popsFit();popsWatch();return el}
/* something of ours is up: keep the column clear of what moves under it, and stop when it's empty */
function popsWatch(){
  if(POPS.t)return;
  POPS.t=setInterval(()=>{
    const h=document.getElementById('pops');
    if(!h||!popsShown(h)){clearInterval(POPS.t);POPS.t=0;return}
    if(!document.hidden)popsFit();
  },700);
}
function popsShown(h){
  return [...h.children].some(c=>c.id==='toasts'?c.childElementCount:c.id==='aibubble'?c.classList.contains('on'):c.id!=='pops-more');
}
/* What is in the way at the bottom of the column, on screen now. Only things that hug the bottom
   count: a window that reaches down there is what the column stands on. */
var POPS_CLEAR=['#taskbar','#omnibar','#ptabs','#kiosk-hud','.win.active #combox','.win.active .cp-in','.win.active .ide-foot'];
function popsFit(){
  const h=document.getElementById('pops');if(!h)return;
  const W=innerWidth,H=innerHeight,phone=document.body.classList.contains('dev-mobile')||document.body.classList.contains('phone');
  // a scene that keeps its conversation in a column on the right: stand beside it
  let right=14;
  const col=document.querySelector('#home .hm-col');
  if(!phone&&!document.body.classList.contains('has-win')&&!document.body.classList.contains('deck-full'))
    [col,document.getElementById('omnicards'),document.getElementById('omnibar'),document.getElementById('devchat')].forEach(e=>{const r=popsBox(e);
      if(r&&r.left>W*.5&&r.width<W*.45)right=Math.max(right,W-r.left+16)});
  // Home in the middle of the screen: keep to the room beside it
  let wide=440;const cr=popsBox(document.querySelector('#home .hm-goal'));
  if(cr&&!phone&&!document.body.classList.contains('has-win')&&cr.right<W-right-280)wide=Math.min(440,W-right-cr.right-16);
  h.style.setProperty('--pop-w',wide+'px');
  const L=phone?0:W-right-wide,R=W-right;
  let up=14;
  POPS_CLEAR.forEach(s=>document.querySelectorAll(s).forEach(e=>{
    const r=popsBox(e);if(!r||r.right<L||r.left>R)return;
    if(r.bottom<H-140||r.top<H*.45)return;
    up=Math.max(up,H-r.top+10)}));
  h.style.setProperty('--pop-r',right+'px');h.style.setProperty('--pop-b',Math.min(up,H*.5)+'px');
  // several questions waiting: one at a time, and it says how many come after
  const asks=h.querySelectorAll('.ap-float').length;
  let more=document.getElementById('pops-more');
  if(asks>1){if(!more){more=document.createElement('div');more.id='pops-more';h.appendChild(more)}
    more.textContent=(asks-1)+(asks===2?' more question after this one':' more questions after this one')}
  else if(more)more.remove();
}
function popsBox(e){
  if(!e||!e.isConnected)return null;
  const r=e.getBoundingClientRect();if(r.width<2||r.height<2)return null;
  const s=getComputedStyle(e);if(s.visibility==='hidden'||s.display==='none'||+s.opacity<.05)return null;
  return r;
}
/* a toast about something that is settled now: take it away wherever it was answered */
function toastDone(key){document.querySelectorAll('#toasts .toast').forEach(t=>{if(t.dataset.key===key&&t._leave)t._leave()})}
