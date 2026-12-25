/* ================= The ledger's check, explained, and put back where that can be proved =================
   agentos/ledgerfix.py decides everything (/api/audit/diagnose, /api/audit/repair): which kind of break it is,
   the row as it reads now, what it said when a copy kept on this machine proves it, and which repair fits. This
   sheet only shows that and asks for the typed word. Opened by the ledger's check and by a "The ledger's chain
   does not verify" alert in Settings, Permissions, Security. A row's words are whatever was written into it,
   possibly by an attacker, so everything is text. TUI: `bento audit --verify` and `--repair`. SUI: the same. */
var LEDGERFIX={busy:false};

async function ledgerFixOpen(who){
  who=who==='machine'?'machine':(who||'');
  const box=kStack(kText('Checking the ledger…')),sh=kSheet({title:who==='machine'?'The machine’s own ledger':'The ledger’s check'},box);
  let d;
  try{d=await apiJSON('/api/audit/diagnose'+(who?'?who='+encodeURIComponent(who):''))}
  catch(e){return box.replaceChildren(kNote('The ledger couldn’t be checked. '+(e.message||e),'err'),kBar({end:true},kBtn('Close',sh.close)))}
  lfPaint(box,d,who,sh.close);
}
function lfPaint(box,d,who,close){
  const title=d.ok?'The ledger is intact':d.kind==='restarted'?'The ledger was started again':
    d.kind==='altered'?'A row in the ledger was changed':d.kind==='deleted'?'Rows are missing from the ledger':'The ledger does not check out';
  const kids=[kNote(title,d.ok?'ok':'err'),d.words?kText(d.words):null];
  if(!d.ok&&d.row&&d.row.seq){
    if(d.changes&&d.changes.length){
      const say=v=>v==null||v===''?'(empty)':String(v);
      kids.push(kCard({sunk:true,title:'Row '+d.row.seq+': what changed'},d.changes.map(c=>kLines([c.label+' now: '+say(c.now),'It was recorded as: '+say(c.was)]))));
      if(d.source)kids.push(kText('Recorded copy: '+d.source.split('/').slice(-2).join('/')));
    }else{const r=d.row;
      kids.push(kCard({sunk:true,title:d.kind==='restarted'?'Its first row':'Row '+r.seq+' as it reads now'},
        kLines([['When',r.when],['Who',r.who],['Did',r.action],['On',r.resource],['Decision',r.effect],['Ended',r.outcome]].filter(x=>x[1]).map(([k,v])=>k+': '+v))))}
  }
  if(!d.repair){
    if(!d.ok&&d.why_not)kids.push(kText(d.why_not));
    kids.push(kBar({end:true},kBtn('Close',close)));
    return box.replaceChildren(...kids.filter(Boolean));
  }
  const ok=kBtn(d.repair==='row'?'Restore the row':'Check from row 1',null,{kind:'primary',disabled:true}),err=kStack();
  const inp=kInput({placeholder:'repair',label:'Type repair to go ahead',on:()=>{ok.disabled=!typed()||LEDGERFIX.busy},enter:()=>{if(!ok.disabled)ok.onclick()}}),typed=()=>inp.value.trim().toLowerCase()==='repair';
  inp.autocomplete='off';inp.spellcheck=false;
  ok.onclick=async()=>{
    if(LEDGERFIX.busy)return;LEDGERFIX.busy=true;ok.disabled=true;err.replaceChildren();
    try{
      const r=await apiJSON('/api/audit/repair',{method:'POST',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({who,how:d.repair,confirm:inp.value})});
      toast(r.ok?'✓ The ledger checks out again.':'Repaired, but: '+((r.now||{}).words||''),{kind:r.ok?'ok':'warn'});
      lfPaint(box,r.now||{ok:r.ok,words:r.did||''},who,close);
      if(typeof secCardPaint==='function')secCardPaint();
    }catch(e){err.replaceChildren(kNote(e.message||String(e),'err'))}
    finally{LEDGERFIX.busy=false;ok.disabled=!typed()}
  };
  kids.push(d.fix_words?kText(d.fix_words):null,kField('Type repair to go ahead',inp),err,kBar({end:true},kBtn('Cancel',close),ok));
  box.replaceChildren(...kids.filter(Boolean));inp.focus();
}
