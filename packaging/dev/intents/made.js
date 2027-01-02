// The page's walk for made.py: node made.js BASE OUT "the sentence"
const { chromium } = require('playwright');
const [base, out, said] = process.argv.slice(2);
(async () => {
  const b = await chromium.launch();
  const p = await (await b.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 })).newPage();
  const errs = []; p.on('pageerror', e => errs.push(e.message));
  let n = 0;
  const snap = async (name, wait) => { await p.waitForTimeout(wait || 800);
    await p.evaluate(() => document.querySelectorAll('#toasts .toast').forEach(t => t.remove()));
    await p.screenshot({ path: `${out}/intent-made-${++n}-${name}.png` }); };
  await p.goto(base + '/');
  await p.waitForFunction(() => typeof openApp === 'function', null, { timeout: 40000 });
  await p.waitForTimeout(3000);
  await p.evaluate(() => { OB.open = 'outcome'; OB.all = true; openApp('setup'); });
  await p.waitForSelector('#ob-outcome textarea, #ob-outcome input', { timeout: 30000 });
  const box = p.locator('#ob-outcome textarea, #ob-outcome input').first();
  await box.click(); await box.pressSequentially(said, { delay: 8 });
  await p.waitForTimeout(900);
  await p.locator('#ob-outcome button.k-card', { hasText: 'Run a company' }).click();
  await p.locator('#ob-outcome .k-bar button', { hasText: /^Start$/ }).click();
  const t0 = Date.now();
  await snap('working', 1200);
  await p.waitForSelector('#ob-outcome button:has-text("Make the plan"), #ob-outcome button:has-text("Set it up")', { timeout: 200000 });
  const t1 = Date.now();
  if (await p.locator('#ob-outcome button', { hasText: 'Make the plan' }).count()) {
    await snap('questions');
    console.log('asked:', JSON.stringify(await p.locator('#ob-outcome .k-sec .k-stack > .k-text.strong, #ob-outcome .k-sec b').allTextContents()));
    await p.locator('#ob-outcome button', { hasText: 'Make the plan' }).click();
    await snap('drafting', 1500);
  }
  await p.waitForSelector('#ob-outcome button:has-text("Set it up")', { timeout: 420000 });
  const t2 = Date.now();
  await snap('card', 1200);
  const sc = await p.evaluateHandle(() => { let e = document.querySelector('#ob-outcome');
    while (e && !(e.scrollHeight > e.clientHeight + 40 && /auto|scroll/.test(getComputedStyle(e).overflowY))) e = e.parentElement; return e; });
  const h = await sc.evaluate(e => e ? [e.scrollHeight, e.clientHeight] : [0, 0]);
  for (let y = Math.round(h[1] * .8), i = 0; y < h[0] - h[1] + 40 && i < 6; y += Math.round(h[1] * .8), i++) {
    await sc.evaluate((e, y) => { e.scrollTop = y; }, y); await snap('card', 500); }
  await p.locator('#ob-outcome button', { hasText: 'Set it up' }).click();
  await p.waitForFunction(() => !document.querySelector('#ob-wiz') || !document.querySelector('#ob-outcome'), null, { timeout: 60000 }).catch(() => {});
  await snap('made', 7000);
  const made = await p.evaluate(async () => { const j = async u => (await fetch(u)).json();
    const f = await j('/api/flows'), g = await j('/api/goals'), gr = await j('/api/grants'), c = await j('/api/companies');
    const fl = f.flows || f, gs = gr.grants || gr;
    return { company: (c.companies || []).map(x => x.name), missions: fl.length, on: fl.filter(x => x.enabled).map(x => x.name),
      goals: (g.goals || []).map(x => x.title), grants: gs.filter(x => x.source === 'definition').map(x => x.source_ref).filter((v, i, a) => a.indexOf(v) === i) }; });
  console.log(JSON.stringify({ check_s: Math.round((t1 - t0) / 1000), draft_s: Math.round((t2 - t1) / 1000), errs, made }));
  await b.close();
})();
