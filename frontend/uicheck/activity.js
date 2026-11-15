// Admin > Activity at phone widths: no sideways overflow, filter controls are tall enough, toggling a kind changes the list.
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
    const context = await browser.newContext({ viewport: { width, height: 844 }, isMobile: true, hasTouch: true });
    const page = await context.newPage();
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await page.goto(base + '/admin?tab=activity');
    await page.locator('.activity-list li').first().waitFor();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    check(`${width}px: no sideways overflow`, overflow <= 0, `${overflow}px`);
    const heights = await page
      .locator('.activity-chip, .activity-filter-actions .button')
      .evaluateAll(items => items.map(item => item.getBoundingClientRect().height));
    check(
      `${width}px: every filter control is at least 40px tall`,
      heights.length >= 7 && Math.min(...heights) >= 40,
      `min ${Math.min(...heights)}`,
    );
    if (width === 390) {
      const before = await page.locator('.activity-list li').allInnerTexts();
      await page.getByLabel('PDF builds').check();
      await page.waitForTimeout(1500);
      const after = await page.locator('.activity-list li').allInnerTexts();
      check(
        'toggling PDF builds changes the list',
        before.join('|') !== after.join('|'),
        `${before.length} -> ${after.length}`,
      );
      await page.getByLabel('PDF builds').uncheck();
      await page.waitForTimeout(1500);
    }
    await page.screenshot({ path: `${process.env.SHOT_DIR || '.'}/activity-${width}.png`, fullPage: true });
    await context.close();
  }
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
