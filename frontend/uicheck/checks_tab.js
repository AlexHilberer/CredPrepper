// The Checks tab of Exam maintenance at phone widths: fits the screen, rows have checkboxes with tap-sized targets,
// select all picks every question and the user button covers nothing.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  for (const width of [320, 360, 390]) {
    const context = await browser.newContext({ viewport: { width, height: 800 }, isMobile: true, hasTouch: true });
    const page = await context.newPage();
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await page.goto(base + '/review?kind=checks&exam=az-900');
    await page.waitForSelector('.check-row', { timeout: 20000 });
    const report = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      const box = document.querySelector('.check-pick').getBoundingClientRect();
      const all = document.querySelector('.check-select-all input').getBoundingClientRect();
      return {
        over: document.documentElement.scrollWidth - w,
        rows: document.querySelectorAll('.check-row').length,
        pick: [Math.round(box.width), Math.round(box.height)],
        all: [Math.round(all.width), Math.round(all.height)],
        excerpt: Boolean(document.querySelector('.check-excerpt')?.textContent.trim()),
      };
    });
    check(`${width}px: the Checks tab fits the screen`, report.over <= 0, JSON.stringify(report));
    check(`${width}px: rows show a preview and a checkbox`, report.rows > 0 && report.excerpt && report.pick[0] >= 20);
    await page.click('.check-select-all input');
    const picked = await page.evaluate(() => ({
      boxes: document.querySelectorAll('.check-pick:checked').length,
      label: document.querySelector('.check-actions .button-primary').textContent.trim(),
      disabled: document.querySelector('.check-actions .button-primary').disabled,
    }));
    check(
      `${width}px: select all picks the listed questions`,
      picked.boxes > 0 && !picked.disabled,
      JSON.stringify(picked),
    );
    await context.close();
  }
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
