// Admin > Users with a maintainer who has many exams with long titles, at phone widths: the page fits and the exam list
// opens inside the screen. Seed first: a user `uicheck-many` with role maintainer and several long-titled maintained_exams.
const { chromium } = require('playwright');
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};
(async () => {
  const b = await chromium.launch();
  for (const w of [320, 360, 390]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 844 }, isMobile: true, hasTouch: true });
    const page = await ctx.newPage();
    await page.goto('http://localhost:5173/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await page.goto('http://localhost:5173/admin?tab=users');
    await page.waitForTimeout(2500);
    const r = await page.evaluate(() => {
      const W = document.documentElement.clientWidth;
      const wide = [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && (r.right > W + 1 || r.left < -1); }).slice(0, 6).map(e => e.tagName + '.' + String(e.className).split(' ')[0] + ' ' + Math.round(e.getBoundingClientRect().left) + '..' + Math.round(e.getBoundingClientRect().right));
      return { over: document.documentElement.scrollWidth - W, wide, rows: document.querySelectorAll('.exam-picker').length };
    });
    check(`${w}px: the users table fits the screen`, r.over <= 0 && r.rows > 0, JSON.stringify(r));
    const btn = page.locator('.exam-picker .filter-button').last();
    if (await btn.count()) {
      await btn.click(); await page.waitForTimeout(400);
      const o = await page.evaluate(() => { const p = document.querySelector('.exam-picker-panel'); const b = p ? p.getBoundingClientRect() : null; return { over: document.documentElement.scrollWidth - document.documentElement.clientWidth, panel: b && [Math.round(b.left), Math.round(b.right), Math.round(b.top), Math.round(b.bottom)] , W: document.documentElement.clientWidth }; });
      check(`${w}px: the exam list opens inside the screen`, o.over <= 0 && o.panel[0] >= 0 && o.panel[1] <= o.W && o.panel[3] <= 844, JSON.stringify(o));
    }
    await ctx.close();
  }
  await b.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
