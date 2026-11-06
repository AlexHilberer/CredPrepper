// The practice page at several phone widths: lists what sticks out of the screen and saves a screenshot per width.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  for (const width of [320, 360, 375, 390, 412]) {
    const context = await browser.newContext({ viewport: { width, height: 800 }, isMobile: true, hasTouch: true });
    const page = await context.newPage();
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await page.goto(base + '/microsoft/az-900/questions?size=10');
    await page.waitForSelector('article.question-card');
    await page.waitForTimeout(500);
    const report = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      const out = [...document.querySelectorAll('body *')]
        .filter(el => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && (r.right > w + 1 || r.left < -1);
        })
        .slice(0, 6)
        .map(
          el =>
            `${el.tagName.toLowerCase()}.${String(el.className).split(' ')[0]} ${Math.round(el.getBoundingClientRect().left)}..${Math.round(el.getBoundingClientRect().right)}`,
        );
      return { scroll: document.documentElement.scrollWidth, client: w, out };
    });
    check(
      `${width}px: the practice page fits the screen`,
      report.scroll <= report.client + 1 && report.out.length === 0,
      JSON.stringify(report),
    );
    await page.getByRole('button', { name: /Practice settings/ }).click();
    await page.waitForTimeout(300);
    const panel = await page.locator('.practice-options-panel').boundingBox();
    const inside = await page.evaluate(() =>
      [...document.querySelectorAll('.practice-options-panel *')]
        .filter(el => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && r.right > document.documentElement.clientWidth + 1;
        })
        .map(el => el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0])
        .slice(0, 5),
    );
    check(
      `${width}px: the practice settings fit the screen`,
      panel.x >= 0 && panel.x + panel.width <= width && inside.length === 0,
      JSON.stringify(panel),
    );
    const chip = await page.locator('.user-menu').boundingBox();
    check(`${width}px: the user button is at the bottom left`, chip.x < 40 && chip.y > 800 - 90, JSON.stringify(chip));
    await page.screenshot({ path: `p${width}.png` });
    await page.keyboard.press('Escape');
    await page.screenshot({ path: `w${width}.png` });
    await context.close();
  }
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
