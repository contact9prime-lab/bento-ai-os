/* ================= Token Analytics: what your AIs cost and did, on the kit =================
   Every call to an AI is counted where it is made (usage.meter), in the account that made it: tokens in and
   out, and dollars, the provider's own figure kept apart from our estimate. The page opens with the money (or
   the tokens, when nothing costs any), then a bar for each day, then each AI's part of it. The title, the bars
   and the parts are the same days, so they add up. An admin also sees every account, chooses which AIs are
   shared and sets each account's daily limit; a limit is saved as it is made.

   GUI and SUI: this. Phone: one column. TUI: `bento usage llms|share|quota`. The agent answers through
   `usage_report`. */
var USAGE={days:7,by:'',d:null};
function usageFmt(n){n=+n||0;return n>=1e6?(n/1e6).toFixed(n>=1e7?1:2).replace(/\.?0+$/,'')+'M':n>=1e4?Math.round(n/1e3)+'k':Math.round(n).toLocaleString()}
function usageUsd(v){v=+v||0;return v===0?'$0':v<.01?'less than $0.01':'$'+v.toLocaleString(undefined,{minimumFractionDigits:2,maximumFractionDigits:2})}
function usageTokens(n){return usageFmt(n)+(+n===1?' token':' tokens')}
function usageMoneyWords(l){
  if(l.usd_exact&&l.usd_estimated)return usageUsd(l.usd_exact)+' as the provider said, '+usageUsd(l.usd_estimated)+' estimated from its prices';
  if(l.usd_estimated)return 'Estimated from its prices';
  if(l.usd_exact)return 'As the provider said';
  return l.unpriced?'No price is known for it, so only tokens are counted':'It costs nothing to use';
}
function usageSet(o){Object.assign(USAGE,o);refreshApp('tokens')}

async function renderTokens(body){
  const keep=kKeep(body);
  if(!body.querySelector('[data-usage]'))body.replaceChildren(kRoot(kPage({},kText('Adding it up\u2026'))));
  let d;
  try{d=await apiJSON('/api/usage/llms?days='+USAGE.days+'&everyone=1')}
  catch(e){return body.replaceChildren(kRoot(kPage({},kEmpty({icon:'zap',title:'Usage couldn\u2019t be read',body:e.message||'',action:kBtn('Try again',()=>refreshApp('tokens'))}))))}
  USAGE.d=d;
  const llms=d.llms||[],sum=llms.reduce((a,l)=>({t:a.t+l.total,in:a.in+l.in,out:a.out+l.out,usd:a.usd+l.usd,est:a.est+l.usd_estimated,calls:a.calls+l.calls}),{t:0,in:0,out:0,usd:0,est:0,calls:0});
  const when={1:'today',7:'in the last 7 days',30:'in the last 30 days'}[USAGE.days],money=sum.usd>0;
  const est=!money||!sum.est?'':sum.est>=sum.usd*.995?' The money is estimated from their prices.':' Some of the money is estimated from their prices.';
  const head=kHead({title:(!sum.calls?(d.admin&&(d.everyone||[]).length>1?'You\u2019ve used nothing':'Nothing used'):money?usageUsd(sum.usd).replace(/^l/,'L'):usageTokens(sum.t))+' '+when+'.',
    sub:sum.calls?(money?usageTokens(sum.t)+' over ':'')+kCount(sum.calls,'call','calls')+' to '+(llms.length===1?llms[0].name:kSpell(llms.length)+' AIs')+'.'+est:'Every call to an AI is counted here as it happens.'});
  const range=kSeg([{value:1,label:'Today'},{value:7,label:'7 days'},{value:30,label:'30 days'}],USAGE.days,v=>usageSet({days:v}));
  const page=kPage({},head,range,usageDays(d,money),llms.length?usageParts(llms,sum,money):null,d.admin?usageEveryone(d):null,d.admin?usageLimits(d):null);
  const r=kRoot(page);r.dataset.usage=USAGE.days;body.replaceChildren(r);if(keep)keep(body);
}

/* ---- day by day ---- */
function usageDays(d,money){
  // a day alone says little: today is shown at the end of the two weeks it stands in
  const all=d.daily||[],days=all.slice(-(USAGE.days===1?14:USAGE.days)),spent=days.some(x=>x.usd>0),by=USAGE.by&&(USAGE.by!=='usd'||spent)?USAGE.by:spent?'usd':'t';
  if(!days.some(x=>x.calls||x.in+x.out))return null;
  const at=x=>new Date(x.day+'T12:00:00'),last=days.length-1;
  const items=days.map((x,i)=>({n:by==='usd'?x.usd:x.in+x.out,label:i===last?'Today':at(x).toLocaleDateString(undefined,days.length>7?{day:'numeric',month:'short'}:{weekday:'short'}),
    words:(i===last?'Today':at(x).toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'}))+': '+(x.calls||x.in+x.out?(x.usd?usageUsd(x.usd)+', ':'')+usageTokens(x.in+x.out)+(x.calls?' in '+kCount(x.calls,'call','calls'):''):'nothing used')}));
  const top=Math.max(...items.map(x=>x.n)),cents=by==='usd'&&top<20;
  const chart=kBars(items,{fmt:by==='usd'?v=>v>=100?'$'+Math.round(v):'$'+(+v.toFixed(2)).toLocaleString(undefined,{minimumFractionDigits:cents?2:0}):usageFmt,say:'Point at a day to read it, or tap it.'});
  return kSec({title:'Day by day',actions:spent?[kSeg([{value:'usd',label:'Money'},{value:'t',label:'Tokens'}],by,v=>usageSet({by:v}))]:null},kCard({},chart));
}

/* ---- each AI's part ---- */
function usageParts(llms,sum,money){
  return kSec({title:'What each AI used'},kGrid(300,llms.map(l=>{
    const names=[...new Set(l.models.map(m=>m.model.split('/').slice(1).join('/')||m.model))],q=l.quota,lim=[];
    if(q&&q.tokens)lim.push(kMeter(1-q.left_tokens/q.tokens,'Today\u2019s limit: '+usageFmt(q.left_tokens)+' of '+usageTokens(q.tokens)+' left'));
    if(q&&q.usd)lim.push(kMeter(1-q.left_usd/q.usd,'Today\u2019s limit: '+usageUsd(q.left_usd)+' of '+usageUsd(q.usd)+' left'));
    const c=kCard({title:l.name,sub:kCount(l.calls,'call','calls')+', '+usageTokens(l.total),side:kEl('span','k-card-t',l.usd?usageUsd(l.usd):usageFmt(l.total))},
      kMeter(money?l.usd/sum.usd:l.total/(sum.t||1),money?'Its part of the money':'Its part of the tokens'),...lim,
      kFold('More',{},kLines([usageTokens(l.in)+' read, '+usageTokens(l.out)+' written',usageMoneyWords(l)+'.',...(names.length>1||names[0]!=='default'?l.models.map(m=>(m.model.split('/').slice(1).join('/')||m.model)+': '+kCount(m.calls,'call','calls')):[])])));
    c.dataset.llm=l.llm;return c})));
}

/* ---- everyone, and what they may use ---- */
function usageEveryone(d){
  const ev=(d.everyone||[]);if(ev.length<2)return null;
  const tot=a=>a.llms.reduce((s,l)=>({t:s.t+l.total,u:s.u+l.usd}),{t:0,u:0}),rows=ev.map(a=>({a,s:tot(a)})).sort((x,y)=>y.s.u-x.s.u||y.s.t-x.s.t);
  const l=kList(rows.map(({a,s})=>kRow({lead:kMark('user','#6d5bd0','sm'),title:a.name,
    sub:a.llms.length?a.llms.map(x=>x.name+' '+(x.usd?usageUsd(x.usd):usageTokens(x.total))).join(', '):'Nothing used',
    meta:a.llms.length?[kEl('span','k-card-t',s.u?usageUsd(s.u):usageTokens(s.t)),s.u?kChip(usageTokens(s.t)):null].filter(Boolean):[]})));
  l.dataset.everyone='';
  return kSec({title:'Everyone',sub:'Each account\u2019s own use, over the same days.'},l);
}
/* The AIs worth a tick: switched on, or already not shared. One switched off shares nothing. */
function usageShareable(d){
  const off=((d.sharing||{}).off)||[];
  return (d.providers||[]).filter(p=>p.on||off.includes(p.id));
}
function usageLimits(d){
  const sh=d.sharing||{},off=sh.off||[],accs=d.accounts||[],can=usageShareable(d),quota=sh.quota||{},rows=[];
  const who=id=>id==='*'?'Everyone':(accs.find(a=>a.id===id)||{}).name||'An account that is gone',ai=id=>(can.find(p=>p.id===id)||(d.providers||[]).find(p=>p.id===id)||{}).name||id;
  Object.entries(quota).forEach(([u,per])=>Object.entries(per||{}).forEach(([llm,lim])=>rows.push({who:u,llm,tokens:lim.tokens||0,usd:lim.usd||0})));
  const save=r=>usageSave(off,r),limits=rows.length?kList(rows.map((r,i)=>kRow({title:who(r.who)+', '+ai(r.llm),
      sub:[r.tokens?usageTokens(r.tokens):'',r.usd?usageUsd(r.usd):''].filter(Boolean).join(' or ')+' a day',
      meta:[kBtn('Change',()=>usageLimitSheet(d,rows,i),{size:'sm'}),kBtn('Remove',()=>save(rows.filter((x,k)=>k!==i)),{size:'sm',kind:'quiet'})]})))
    :kText('No limits. Every account may use every shared AI as much as it likes.');
  const share=can.length?kCard({title:'Shared with every account',sub:'Untick one to keep it for admins.'},kGrid(200,can.map(p=>{const c=kCheck(p.name,!off.includes(p.id),on=>usageSave(on?off.filter(x=>x!==p.id):[...off,p.id],rows));c.dataset.share=p.id;return c}))):null;
  const box=[limits,share];
  const add=kBtn('Add a limit',()=>usageLimitSheet(d,rows,-1),{icon:'plus',disabled:!can.length,title:can.length?'':'Switch on an AI service in Settings first'});
  let s;
  // with one person on the machine there is nobody to limit: it stays, folded away
  if(accs.length<2&&!rows.length)s=kFold('Sharing with other accounts',{},kText('When other people have accounts here, you choose which AIs they may use and how much of each in a day.'),share,limits,kBar({},add));
  else s=kSec({title:'Daily limits',sub:'A limit for everyone counts for each account without its own, and never for an admin. A day ends at midnight here.',actions:[add]},...box);
  s.dataset.limits='';return s;
}
function usageLimitSheet(d,rows,i){
  const can=usageShareable(d),r=i<0?{who:'*',llm:(can[0]||{}).id||'',tokens:'',usd:''}:{...rows[i]};
  const ais=can.map(p=>({value:p.id,label:p.name}));if(r.llm&&!can.some(p=>p.id===r.llm))ais.push({value:r.llm,label:r.llm});
  const go=async()=>{
    r.tokens=Math.max(0,Math.round(+r.tokens||0));r.usd=Math.max(0,+r.usd||0);
    if(!r.tokens&&!r.usd)return toast('Say how many tokens, or how much money, a day.',{kind:'warn'});
    // one limit for each account and AI: the new one takes the place of the old
    if(await usageSave(((d.sharing||{}).off)||[],[...rows.filter((x,k)=>k!==i&&!(x.who===r.who&&x.llm===r.llm)),r]))sh.close();
  };
  const num=(k,label)=>{const f=kInput({type:'number',value:r[k]||'',placeholder:'No limit',label,on:v=>{r[k]=v}});f.min='0';f.step=k==='usd'?'0.5':'1000';return f};
  const sh=kSheet({title:i<0?'Add a daily limit':'Change this limit',sub:'Fill in one of the two, or both. The first one reached stops it for the day.',actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),kBtn('Save',go,{kind:'primary'})]},
    kField('Who',kSelect([{value:'*',label:'Everyone'}].concat((d.accounts||[]).map(a=>({value:a.id,label:a.name}))),r.who,v=>{r.who=v})),
    kField('Which AI',kSelect(ais,r.llm,v=>{r.llm=v})),
    kField('Tokens a day',num('tokens','Tokens a day')),kField('Dollars a day',num('usd','Dollars a day')));
}
async function usageSave(off,rows){
  const quota={};
  rows.forEach(r=>{if(!r.llm||!(r.tokens||r.usd))return;(quota[r.who]=quota[r.who]||{})[r.llm]={...(r.tokens?{tokens:r.tokens}:{}),...(r.usd?{usd:r.usd}:{})}});
  let j;try{j=await apiJSON('/api/usage/sharing',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({off,quota})})}
  catch(e){toast(e.message||'That couldn\u2019t be saved.',{kind:'err'});refreshApp('tokens');return false}
  toast((j.dropped||[]).length?'Saved. Left out: '+j.dropped.join(', '):'\u2713 Saved');refreshApp('tokens');return true;
}
