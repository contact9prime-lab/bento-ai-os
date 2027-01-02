// Setup's first question, in the page: node onboard.js BASE OUT NAME(desk|phone)
const { chromium } = require('playwright');
const [base, out, name] = process.argv.slice(2);
const KW = name === 'phone'
  ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }
  : { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 };
// SAID: the sentence. KIND: when nothing ready fits it, the kind of work picked from the question. TAG: the pictures' prefix.
const SAID = process.env.SAID || "I'm a freelance marketer and I want more clients";
const KIND = process.env.KIND || '', TAG = process.env.TAG || 'intent-onboard';
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext(KW)).newPage();
  const errs = [];
  p.on('pageerror', e => errs.push(e.message));
  const snap = async (n, wait) => { await p.waitForTimeout(wait || 900);
    await p.evaluate(() => document.querySelectorAll('#toasts .toast').forEach(t => t.remove()));
    await p.screenshot({ path: `${out}/${TAG}-${n}-${name}.png` }); };
  await p.goto(base + '/');
  // a new machine asks who you are first, then for its brain (this home has one), then what you came for
  await p.waitForSelector('#ob-wiz input', { timeout: 40000 });
  const ins = p.locator('#ob-wiz input:visible');
  await ins.nth(0).fill('Sam'); await ins.nth(1).fill('a long pass phrase 42');
  await snap('0-account', 600);
  await p.locator('#ob-wiz button', { hasText: 'Continue' }).first().click();
  // the recovery code is shown once: tick that it's saved, then go on
  const tick = p.locator('input[type=checkbox]:visible').first();
  await tick.waitFor({ timeout: 20000 });
  await snap('0b-recovery', 400);
  await tick.check();
  await p.locator('button:visible', { hasText: 'Continue' }).last().click();
  for (let i = 0; i < 6 && !(await p.locator('#ob-outcome textarea, #ob-outcome input').count()); i++) {
    await p.waitForTimeout(2500);
    if (await p.locator('#ob-outcome textarea, #ob-outcome input').count()) break;
    console.error('at:', await p.evaluate(() => OB.open), await p.locator('#ob-wiz button:visible').allTextContents());
    const next = p.locator('#ob-wiz button:visible', { hasText: /^(Continue|Keep it|Use it|Next|Done)/ }).first();
    if (await next.count() && await next.isEnabled()) await next.click();
  }
  await p.waitForSelector('#ob-outcome textarea, #ob-outcome input', { timeout: 40000 });
  await snap('1-ask', 1500);
  const box = p.locator('#ob-outcome textarea, #ob-outcome input').first();
  await box.click(); await box.pressSequentially(SAID, { delay: 12 });
  if (KIND) {                                  // nothing fits: say it's a company, and setup asks which kind of work
    await p.waitForTimeout(900);
    await p.locator('#ob-outcome button.k-card', { hasText: 'Run a company' }).click();
    await snap('2-company');
    await p.locator('#ob-outcome .k-bar button', { hasText: /^Start$/ }).click();
    await p.waitForSelector('#ob-outcome button.k-card >> text=' + KIND, { timeout: 15000 });
    await snap('2b-which-kind', 800);
    await p.locator('#ob-outcome button.k-card', { hasText: KIND }).click();
  } else {
    await p.waitForSelector('#ob-outcome .k-note.ok', { timeout: 15000 });
    await snap('2-fits');
    await p.locator('#ob-outcome .k-bar button', { hasText: /^Start$/ }).click();
  }
  await p.waitForSelector('#ob-outcome .k-card.on', { timeout: 15000 });
  await snap('3-card', 1500);
  if (process.env.SITE) await p.locator('#ob-outcome label', { hasText: /^A website for/ }).first().click();
  const heard = await p.locator('#ob-outcome .k-grid button.k-card.on').allTextContents();
  // the rest of the card, a screen at a time
  const scroller = await p.evaluateHandle(() => { let e = document.querySelector('#ob-outcome');
    while (e && !(e.scrollHeight > e.clientHeight + 40 && /auto|scroll/.test(getComputedStyle(e).overflowY))) e = e.parentElement; return e; });
  const h = await scroller.evaluate(e => e ? [e.scrollHeight, e.clientHeight] : [0, 0]);
  let n = 4;
  for (let y = Math.round(h[1] * .8); y < h[0] - h[1] + 40 && n < 9; y += Math.round(h[1] * .8)) {
    await scroller.evaluate((e, y) => { e.scrollTop = y; }, y); await snap(`${n}-card`, 500); n++; }
  await scroller.evaluate(e => { if (e) e.scrollTop = e.scrollHeight; });
  await snap(`${n}-yes`, 500); n++;
  const sizes = await p.locator('#ob-outcome button:visible').evaluateAll(bs => bs.map(x => { const r = x.getBoundingClientRect(); return [x.textContent.trim().slice(0, 24), Math.round(r.width), Math.round(r.height)]; }));
  await p.locator('#ob-outcome button', { hasText: 'Set it up' }).click();
  await p.waitForFunction(() => !document.querySelector('#ob-wiz'), null, { timeout: 30000 });
  await snap(`${n}-made`, 6000);
  const theme = await p.evaluate(() => document.documentElement.dataset.theme || document.body.dataset.theme || localStorage.getItem('theme') || '');
  const made = await p.evaluate(async () => { const j = async u => (await fetch(u)).json();
    const f = await j('/api/flows'), g = await j('/api/goals'), gr = await j('/api/grants');
    const fl = f.flows || f, gs = gr.grants || gr;
    return { missions: fl.length, on: fl.filter(x => x.enabled).length, goals: (g.goals || []).map(x => x.title),
      onNames: fl.filter(x => x.enabled).map(x => x.name + ':' + (x.job || '') + ':' + (x.builtin || '')), grantRefs: [...new Set(gs.filter(x => ['user', 'definition'].includes(x.source)).map(x => x.source + ' ' + (x.source_ref || '')))],
      grants: gs.filter(x => ['user', 'definition'].includes(x.source)).length }; });
  console.log(JSON.stringify({ name, errs, heard, theme, made, small: sizes.filter(s => s[2] < (name === 'phone' ? 44 : 28)) }));
  await b.close();
})();
