// The pictures for run.py: node shots.js BASE OUT GOAL_ID TERMINAL.html...
const { chromium } = require('playwright');
const [base, out, gid, ...pages] = process.argv.slice(2);
const SIZES = [['desk', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 }],
  ['phone', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }]];
const clear = async p => {
  await p.evaluate(() => { try { obClose() } catch (e) {}
    document.querySelectorAll('.win').forEach(w => { try { closeWin(w.id) } catch (e) {} });
    document.querySelectorAll('#toasts .toast').forEach(t => t.remove()) });
  await p.waitForTimeout(700);
};
const snap = async (p, name, wait) => {
  await p.waitForTimeout(wait || 2500);
  await p.evaluate(() => document.querySelectorAll('#toasts .toast').forEach(t => t.remove()));
  await p.screenshot({ path: `${out}/${name}.png` });
};
(async () => {
  const b = await chromium.launch();
  const errs = [];
  for (const [name, kw] of SIZES) {
    const c = await b.newContext(kw);
    const p = await c.newPage();
    p.on('pageerror', e => errs.push(`${name}: ${e.message}`));
    await p.goto(base + '/');
    await p.waitForFunction(() => typeof openApp === 'function', null, { timeout: 30000 });
    await p.waitForTimeout(3000);
    await clear(p);
    await snap(p, `intent-e2e-1-home-${name}`, 6000);
    await p.evaluate(id => goalOpen(id), gid);
    await snap(p, `intent-e2e-2-goal-${name}`, 4000);
    await clear(p);
    await p.evaluate(() => openApp('office'));
    await snap(p, `intent-e2e-3-company-${name}`, 7000);
    await clear(p);
    await p.evaluate(() => openApp('jobs'));
    await snap(p, `intent-e2e-4-missions-${name}`, 3500);
    await clear(p);
    await p.evaluate(() => placeSettings('companies')());
    await snap(p, `intent-e2e-5-rules-${name}`, 3500);
    await clear(p);
    await p.evaluate(() => openApp('audit'));
    await snap(p, `intent-e2e-6-ledger-${name}`, 3500);
    await c.close();
  }
  for (let i = 0; i < pages.length; i++) {
    const t = await b.newPage({ viewport: { width: 1092, height: 800 }, deviceScaleFactor: 2 });
    await t.goto('file://' + pages[i]);
    await t.screenshot({ path: `${out}/intent-e2e-terminal-${i + 1}.png`, fullPage: true });
  }
  await b.close();
  console.log('page errors:', errs.length ? errs : 'none');
})();
