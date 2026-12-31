/* An incognito chat (incognito.py): it answers on the question alone and learns nothing. Chosen before the first message, because a
   chat that has begun was already answered by somebody who knew you: pressing it there starts a new one. It stands with the brain and
   the mode, so a phone has it behind ⋯. Faces: GUI and SUI here; `/incognito` on Telegram and WhatsApp; TUI: `/incognito` in `bento chat`. */
var INCOG={next:false,here:false,list:{}};
var INCOG_WORDS='Incognito: it ignores what it knows about you, and learns nothing from this chat.';
var INCOG_ASK='Incognito. Ask anything';
function incogOn(){return currentConv?INCOG.here:INCOG.next}
/* a chat was opened, or none is: which kind it is */
function incogHere(on){INCOG.here=!!on;if(currentConv)INCOG.next=false;incogPaint()}
function incogPaint(){
  const on=incogOn(),b=document.getElementById('incogbtn'),w=document.querySelector('.chatwrap');
  if(w)w.classList.toggle('incog',on);
  if(b){b.setAttribute('aria-pressed',on);b.title=on?INCOG_WORDS:'A chat that ignores what Bento knows about you, and learns nothing'}
  if(typeof input!=='undefined'&&input&&!running)input.placeholder=on?INCOG_ASK:PLACEHOLDER_IDLE;
  const h=document.getElementById('welcome');if(!h||currentConv)return;
  h.classList.toggle('incog',on);
  const say=h.querySelector('p');if(say)say.textContent=on?'I know nothing about you in this chat, and I\u2019ll remember nothing from it. Ask me anything.':'What do you want to get done?';
}
function incogToggle(){
  if(!currentConv){INCOG.next=!INCOG.next;incogPaint();if(input)input.focus();return}
  const want=!INCOG.here;INCOG.next=want;newChat();INCOG.next=want;incogPaint();
  toast(want?'A new incognito chat. The one before is kept.':'A new chat that knows you again.');if(input)input.focus();
}
/* taken by the first message of a chat */
function incogTake(){const on=!currentConv&&INCOG.next;if(on){INCOG.next=false;INCOG.here=true}return on}
