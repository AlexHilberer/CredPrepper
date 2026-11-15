// Touch devices at 360px: the exam bar stays in view, the settings sheet fits, tap targets are at least 40px tall.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  const shot = name => page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/touch_${name}.png` });
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });

  await page.goto(base + '/microsoft/az-900/questions?size=10');
  await page.waitForSelector('article.question-card');
  const heights = await page.$$eval('article.question-card .card-action', els =>
    els.map(el => el.getBoundingClientRect().height),
  );
  check(
    'card-action buttons are at least 40px tall',
    heights.length > 0 && Math.min(...heights) >= 39.5,
    `min ${Math.min(...heights)} of ${heights.length}`,
  );
  await page.getByRole('button', { name: /Practice settings/ }).click();
  await page.waitForTimeout(300);
  const filterButton = page.locator('.practice-options-panel .filter-button').first();
  if (await filterButton.count()) await filterButton.click();
  await page.waitForTimeout(300);
  const sheet = await page.evaluate(() => {
    const panel = document.querySelector('.practice-options-panel');
    const list = panel.querySelector('.filter-panel');
    const p = panel.getBoundingClientRect();
    const l = list?.getBoundingClientRect();
    return {
      fits: panel.scrollWidth <= panel.clientWidth + 1,
      listInside: !l || (l.left >= p.left - 1 && l.right <= p.right + 1),
      hasList: !!list,
    };
  });
  check('settings sheet has no horizontal scroll', sheet.fits, JSON.stringify(sheet));
  check('the filter list sits inside the sheet', sheet.hasList && sheet.listInside, JSON.stringify(sheet));
  await shot('settings');

  await page.goto(base + '/microsoft/az-900/exam');
  await page.getByRole('button', { name: /Start exam/ }).click();
  await page.waitForSelector('.exam-bar');
  await page.mouse.move(180, 400);
  await page.evaluate(() => window.scrollBy(0, 600));
  await page.waitForTimeout(300);
  const bar = await page.evaluate(() => {
    const r = document.querySelector('.exam-bar').getBoundingClientRect();
    const a = document.querySelector('.app-bar').getBoundingClientRect();
    return { top: r.top, bottom: r.bottom, appBottom: a.bottom, scrolled: window.scrollY };
  });
  check(
    'exam bar stays visible below the app bar after scrolling',
    bar.scrolled > 100 && bar.top >= bar.appBottom - 1 && bar.top < 200,
    JSON.stringify(bar),
  );
  await shot('exam');
  await page.getByRole('button', { name: 'Abandon' }).click();
  const closes = await page.$$eval('.dialog-header .row-remove', els =>
    els.map(el => [el.offsetWidth, el.offsetHeight]),
  );
  check(
    'dialog close button is at least 40x40',
    closes.length > 0 && closes.every(([w, h]) => w >= 40 && h >= 40),
    JSON.stringify(closes),
  );
  await page.getByRole('button', { name: 'Abandon' }).last().click();

  await page.goto(base + '/review?preset=all');
  await page.waitForSelector('.review-row');
  const small = await page.evaluate(() =>
    [...document.querySelectorAll('.review-pick, .browse-filters > button, .browse-presets label, .review-verify')]
      .map(el => [
        el.className || el.tagName,
        Math.round(el.getBoundingClientRect().height),
        Math.round(el.getBoundingClientRect().width),
      ])
      .filter(([, h, w]) => h < 40 || w < 40),
  );
  check(
    'Questions tab: presets, filters, row checkbox and Verify are at least 40px',
    small.length === 0,
    JSON.stringify(small),
  );

  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
