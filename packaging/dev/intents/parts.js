// The proof for parts.py: node parts.js BASE OUT '{"goal","mission","app","project","ads"}'
const { chromium } = require('playwright');
const [base, out, seenJson] = process.argv.slice(2);
const S = JSON.parse(seenJson);
const SIZES = [['desk', { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 }],
  ['phone', { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true }]];
(async () => {
  const b = await chromium.launch();
  const errs = [];
  for (const [name, kw] of SIZES) {
    const shot = async (n, open, wait) => {
      // a page of its own for each, so no earlier window is behind it
      const p = await (await b.newContext(kw)).newPage();
      p.on('pageerror', e => errs.push(`${name} ${n}: ${e.message}`));
      await p.goto(base + '/');
      await p.waitForFunction(() => typeof openApp === 'function', null, { timeout: 30000 });
      await p.waitForTimeout(2500);
      await p.evaluate(() => { try { obClose() } catch (e) {} });
      try { await p.evaluate(open, S); } catch (e) { errs.push(`${name} ${n}: ${e.message}`); }
      await p.waitForTimeout(wait || 5000);
      await p.evaluate(() => document.querySelectorAll('#toasts .toast').forEach(t => t.remove()));
      await p.screenshot({ path: `${out}/parts-${n}-${name}.png` });
      await p.context().close();
    };
    await shot('1-goal', s => goalOpen(s.goal));
    await shot('2-mission-history', s => { openApp('jobs'); jobSetTab('history'); });
    await shot('3-app', s => { if (s.app) openApp('ua_' + s.app); else openApp('studio'); }, 7000);
    await shot('4-app-studio', s => { openApp('studio'); if (s.app) setTimeout(() => studioSelect(s.app), 1500); }, 7000);
    await shot('5-project', s => { openApp('projects'); if (s.project) setTimeout(() => projOpen(s.project), 1200); }, 7000);
    await shot('6-service-chat', s => { openApp('chat'); setTimeout(() => openConv(s.ads), 1200); }, 6000);
    await shot('7-ledger', s => openApp('audit'));
    await shot('8-home', s => {}, 6000);
  }
  await b.close();
  console.log('page errors:', errs.length ? errs : 'none');
})();
