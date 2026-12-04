/* What the registry's check found in an app, fixed in App Studio.

   Asked for with a screenshot of the Store's publish report ("The app scan has notes", "AI security
   review: Has concerns"): "we should get an option to fix these and see these in App Studio itself".
   The report's findings become rows in the Studio's Problems tab under "From the registry check", each
   with its line and Fix it, and Fix all of these asks the builder for all of them in one change. Then
   the person checks it again from the Store, which reads the new version.

   The findings are read from the report the Store already has (registryhub.report, `regFindings`);
   nothing is asked again. Kept per app in this browser's memory: it is the check you are acting on,
   and the next check replaces it. GUI and SUI (the same page); the terminal has `bento registry push`,
   which prints the same report. State lives on STUDIO (26-studio.js). */

/* A report's findings in the Problems tab's own shape: {severity, message, line, fix, from}. */
function regFindings(rep){
  rep = rep || {};
  const out = [];
  const sec = rep.security || {};
  (rep.blocking || []).forEach(b => out.push({severity: 'broken', message: b.what, line: b.line || 0,
    fix: 'It can’t be published with this in it.', from: 'scan'}));
  (rep.warnings || []).forEach(w => out.push({severity: 'contract', message: w.what + (w.excerpt ? ' (' + w.excerpt + ')' : ''),
    line: w.line || 0, fix: 'Personal details: remove them, or keep them if they are meant to be shared.', from: 'scan'}));
  (sec.findings || []).forEach(f => out.push({severity: 'polish', message: f.note, line: f.line || 0, fix: '', from: 'scan'}));
  ((sec.ai || {}).findings || []).forEach(f => out.push({severity: f.severity === 'high' ? 'broken' : 'contract',
    message: f.note, line: f.line || 0, fix: '', from: 'AI review' + ((sec.ai || {}).model ? ' (' + sec.ai.model + ')' : '')}));
  return out.filter(f => f.message);
}

/* The Store's button: App Studio opens on the app with the findings in Problems. */
function regFixInStudio(aid, rep){
  const found = regFindings(rep);
  if(!aid || !found.length) return;
  STUDIO.regProbs = STUDIO.regProbs || {};
  STUDIO.regProbs[aid] = {at: Date.now(), items: found};
  STUDIO.sel = aid; STUDIO.tab = 'problems';
  if(typeof studioPane === 'function') STUDIO.pane = 'panel';
  openApp('studio'); refreshApp('studio');
}

/* The Problems tab's section for them, after the checker's own rows. */
function studioRegProbsHTML(){
  const got = STUDIO.sel && STUDIO.regProbs && STUDIO.regProbs[STUDIO.sel];
  if(!got || !got.items.length) return '';
  const when = new Date(got.at).toLocaleTimeString([], {hour: '2-digit', minute: '2-digit'});
  return `<div class="ide-regh"><b>From the registry check</b><span class="mut">at ${esc(when)}. Check it again in the Store after fixing.</span>
      <span class="sp"></span><button class="pact" onclick="studioRegFixAll()">Fix all of these</button>
      <button class="endbtn" onclick="studioRegClear()" title="Hide these until the next check">Clear</button></div>` +
    got.items.map((p, i) => { const s = STUDIO_SEV[p.severity] || STUDIO_SEV.polish;
      return `<div class="ide-prob ${s[0]}${p.line ? ' go' : ''}" ${p.line ? `onclick="studioGoto(${+p.line})" title="Go to line ${+p.line}"` : ''}>
        <span class="ic" title="${esc(s[2])}">${s[1]}</span>
        <span class="grow"><span>${esc(p.message)}</span><span class="sub">${esc([p.from, p.fix].filter(Boolean).join(' · '))}</span></span>
        <span class="ln mut">${p.line ? 'line ' + (+p.line || 0) : 'file'}</span>
        <button class="endbtn" onclick="event.stopPropagation();studioRegFix(${i})" title="Ask the builder to fix this">Fix it</button>
      </div>` }).join('');
}

function studioRegCount(){
  const got = STUDIO.sel && STUDIO.regProbs && STUDIO.regProbs[STUDIO.sel];
  return got ? got.items.length : 0;
}

function studioRegAsk(items){
  return 'Fix ' + (items.length === 1 ? 'this finding' : 'these findings') + ' from the Bento Registry’s check before I publish it. ' +
    'Keep everything else the same, and keep what each part does:\n' +
    items.map(p => '- ' + (p.line ? 'line ' + p.line + ': ' : '') + p.message + (p.fix ? ' (' + p.fix + ')' : '')).join('\n');
}

function studioRegFix(i){
  const got = STUDIO.regProbs && STUDIO.regProbs[STUDIO.sel]; const p = got && got.items[i]; if(!p) return;
  studioTab('builder');
  const inp = $('#st-prompt'); if(!inp) return;
  inp.value = studioRegAsk([p]); inp.focus();
}

function studioRegFixAll(){
  const got = STUDIO.regProbs && STUDIO.regProbs[STUDIO.sel]; if(!got || !got.items.length) return;
  studioTab('builder');
  const inp = $('#st-prompt'); if(!inp) return;
  inp.value = studioRegAsk(got.items);
  studioBuild();
}

function studioRegClear(){
  if(STUDIO.regProbs) delete STUDIO.regProbs[STUDIO.sel];
  studioProblemsPaint();
}
