// The practice page at several phone widths: lists what sticks out of the screen and saves a screenshot per width.
const { base, check, finish, run, open, overflow } = require('./lib');

run(async () => {
  for (const width of [320, 360, 375, 390, 412]) {
    const { browser, page } = await open({ width, height: 800, mobile: true });
    await page.goto(base + '/microsoft/az-900/questions?size=10');
    await page.waitForSelector('article.question-card');
    await page.waitForTimeout(500);
    const report = await overflow(page);
    check(
      `${width}px: the practice page fits the screen`,
      report.over <= 1 && report.wide.length === 0,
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
    await browser.close();
  }
  await finish();
});
