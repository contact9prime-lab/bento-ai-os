/* ================= The ledger's check, explained, and put back where that can be proved =================
   agentos/ledgerfix.py decides everything (/api/audit/diagnose, /api/audit/repair): which kind of break
   it is, the row as it reads now, what it said when a copy kept on this machine proves it, and which
   repair fits. This page only shows that and asks for the typed word. Opened by the Ledger's Verify and
   by a "The ledger's chain does not verify" alert in Settings → Permissions → Security.
   Everything is text nodes: a row's words are whatever was written into it, possibly by an attacker.
   TUI: `bento audit --verify` and `bento audit --repair`. SUI: the same page. */
var LEDGERFIX={busy:false};

function lfEl(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=String(text);return e}

function lfRow(r,title){
  const box=lfEl('div','lf-row');
  box.appendChild(lfEl('div','lf-h',title));
  [['When',r.when],['Who',r.who],['Did',r.action],['On',r.resource],['Decision',r.effect],['Ended',r.outcome]]
    .forEach(([k,v])=>{if(!v)return;const l=lfEl('div','lf-kv');l.appendChild(lfEl('span','mut',k));l.appendChild(lfEl('span','',v));box.appendChild(l)});
  return box;
}

async function ledgerFixOpen(who){
  who=who==='machine'?'machine':(who||'');
  const scr=lfEl('div','dlg-scrim'),dlg=lfEl('div','dlg lf-dlg');
  dlg.setAttribute('role','dialog');dlg.setAttribute('aria-modal','true');
  scr.appendChild(dlg);document.body.appendChild(scr);
  const close=()=>scr.remove();
  scr.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
  scr.addEventListener('click',e=>{if(e.target===scr)close()});
  dlg.appendChild(lfEl('div','dlg-t','Checking the ledger…'));
  let d;
  try{d=await apiJSON('/api/audit/diagnose'+(who?'?who='+encodeURIComponent(who):''))}
  catch(e){dlg.replaceChildren(lfEl('div','dlg-t','Could not check the ledger'),lfEl('div','dlg-m',e.message||String(e)),
    lfButtons([['Close',close]]));return}
  lfPaint(dlg,d,who,close);
}

function lfButtons(list){
  const b=lfEl('div','dlg-b');
  list.forEach(([label,fn,cls])=>{const x=lfEl('button',cls||'dlg-cancel',label);x.onclick=fn;b.appendChild(x)});
  return b;
}

function lfPaint(dlg,d,who,close){
  const kids=[];
  const title=d.ok?'The ledger is intact':d.kind==='restarted'?'The ledger was started again':
    d.kind==='altered'?'A row in the ledger was changed':d.kind==='deleted'?'Rows are missing from the ledger':'The ledger does not check out';
  kids.push(lfEl('div','dlg-t',title));
  if(who==='machine')kids.push(lfEl('div','lf-who mut','The machine’s own ledger'));
  kids.push(lfEl('div','dlg-m lf-words',d.words||''));
  if(!d.ok&&d.row&&d.row.seq){
    if(d.changes&&d.changes.length){
      const t=lfEl('div','lf-diff');
      t.appendChild(lfEl('div','lf-h','Row '+d.row.seq+': what changed'));
      const head=lfEl('div','lf-d lf-dh');['','Now','Recorded'].forEach(x=>head.appendChild(lfEl('span','',x)));t.appendChild(head);
      d.changes.forEach(c=>{const l=lfEl('div','lf-d');l.appendChild(lfEl('span','mut',c.label));
        l.appendChild(lfEl('span','lf-now',c.now==null||c.now===''?'(empty)':c.now));
        l.appendChild(lfEl('span','lf-was',c.was==null||c.was===''?'(empty)':c.was));t.appendChild(l)});
      kids.push(t);
      if(d.source)kids.push(lfEl('div','lf-src mut','Recorded copy: '+d.source.split('/').slice(-2).join('/')));
    }else kids.push(lfRow(d.row,d.kind==='restarted'?'Its first row':'Row '+d.row.seq+' as it reads now'));
  }
  if(d.repair){
    kids.push(lfEl('div','lf-fix',d.fix_words||''));
    const inp=lfEl('input','dlg-in');inp.placeholder='Type repair to go ahead';inp.autocomplete='off';inp.spellcheck=false;
    const msg=lfEl('div','lf-err');
    const ok=lfEl('button','dlg-ok',d.repair==='row'?'Restore the row':'Check from row 1');ok.disabled=true;
    inp.oninput=()=>{ok.disabled=inp.value.trim().toLowerCase()!=='repair'||LEDGERFIX.busy};
    ok.onclick=async()=>{
      if(LEDGERFIX.busy)return;LEDGERFIX.busy=true;ok.disabled=true;msg.textContent='';
      try{
        const r=await apiJSON('/api/audit/repair',{method:'POST',headers:{'Content-Type':'application/json'},
          body:JSON.stringify({who,how:d.repair,confirm:inp.value})});
        toast(r.ok?'✓ The ledger checks out again.':'Repaired, but: '+((r.now||{}).words||''),{kind:r.ok?'ok':'warn'});
        lfPaint(dlg,r.now||{ok:r.ok,words:r.did||''},who,close);
        if(typeof secCardPaint==='function')secCardPaint();
      }catch(e){msg.textContent=e.message||String(e)}
      finally{LEDGERFIX.busy=false;ok.disabled=inp.value.trim().toLowerCase()!=='repair'}
    };
    inp.addEventListener('keydown',e=>{if(e.key==='Enter'&&!ok.disabled)ok.onclick()});
    kids.push(inp,msg,lfButtons([['Cancel',close]]));
    kids[kids.length-1].appendChild(ok);
    dlg.replaceChildren(...kids);inp.focus();return;
  }
  if(!d.ok&&d.why_not)kids.push(lfEl('div','lf-fix',d.why_not));
  kids.push(lfButtons([['Close',close,'dlg-ok']]));
  dlg.replaceChildren(...kids);
}
