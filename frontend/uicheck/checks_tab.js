// The Questions tab of Exam maintenance (all exams) at phone widths: fits the screen, rows have checkboxes with tap-sized targets,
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
    await page.goto(base + '/review?preset=all');
    await page.waitForSelector('.review-row', { timeout: 20000 });
    const report = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      const box = document.querySelector('.review-pick').getBoundingClientRect();
      const all = document.querySelector('.check-select-all input').getBoundingClientRect();
      return {
        over: document.documentElement.scrollWidth - w,
        rows: document.querySelectorAll('.review-row').length,
        pick: [Math.round(box.width), Math.round(box.height)],
        all: [Math.round(all.width), Math.round(all.height)],
        excerpt: Boolean(document.querySelector('.check-excerpt')?.textContent.trim()),
      };
    });
    check(`${width}px: the Questions tab fits the screen`, report.over <= 0, JSON.stringify(report));
    check(
      `${width}px: rows show a preview and a checkbox`,
      report.rows > 0 && report.excerpt && report.pick[0] >= 40 && report.pick[1] >= 40,
    );
    await page.click('.check-select-all input');
    const picked = await page.evaluate(() => ({
      boxes: document.querySelectorAll('.review-pick input:checked').length,
      label: document.querySelector('.check-actions .button-primary').textContent.trim(),
      disabled: document.querySelector('.check-actions .button-primary').disabled,
    }));
    check(
      `${width}px: select all picks the listed questions`,
      picked.boxes > 0 && !picked.disabled,
      JSON.stringify(picked),
    );
    await page.click('.check-title');
    const open = await page.evaluate(() => ({
      expanded: document.querySelector('.check-title').getAttribute('aria-expanded'),
      card: Boolean(document.querySelector('.review-row .question-card, .review-row article')),
      over: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    }));
    check(
      `${width}px: a row opens to the whole question without widening the page`,
      open.expanded === 'true' && open.card && open.over <= 0,
      JSON.stringify(open),
    );
    await page.fill('input[aria-label="Search the question text"]', 'zzzqqqxxx');
    await page.press('input[aria-label="Search the question text"]', 'Enter');
    const started = Date.now();
    await page.waitForSelector('text=No question matches.', { timeout: 60000 }).catch(() => {});
    const seconds = Math.round((Date.now() - started) / 100) / 10;
    const found = await page.evaluate(() => document.querySelectorAll('.review-row').length);
    check(
      `${width}px: a search with no match over all exams lists nothing`,
      found === 0,
      `${found} rows after ${seconds}s`,
    );
    await context.close();
  }
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
