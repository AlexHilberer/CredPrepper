// Browser check of the PDF export UIs: the exam's Export PDF dialog and the Admin PDFs tab fit at 320 and 1280 px. Run: see frontend/uicheck/README.md.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};
const fits = page => page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth);

(async () => {
  const browser = await chromium.launch();
  for (const width of [320, 1280]) {
    const context = await browser.newContext({ viewport: { width, height: 800 }, hasTouch: width < 400 });
    const page = await context.newPage();
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });

    await page.goto(`${base}/microsoft/az-900`);
    await page.getByRole('button', { name: 'Export PDF' }).click();
    const dialog = page.locator('.dialog');
    await dialog.waitFor();
    await dialog
      .locator('.export-count', { hasText: /Up to date|Outdated|Building|Not built|not been built|Failed/ })
      .waitFor();
    const box = await dialog.boundingBox();
    check(
      `${width}px: the export dialog fits the screen`,
      box.x >= 0 && box.x + box.width <= width && (await fits(page)),
    );
    check(
      `${width}px: the dialog shows a download action`,
      (await dialog.locator('.dialog-footer .button-primary').count()) > 0,
    );
    await page.screenshot({ path: `exports-dialog-${width}.png` });
    await page.keyboard.press('Escape');

    await page.goto(`${base}/admin?tab=pdfs`);
    const first = page.locator('details.catalog-provider').first();
    await first.waitFor();
    await first.locator('summary').click();
    await first.locator('tbody tr').first().waitFor();
    const rows = await first.locator('tbody tr').count();
    check(`${width}px: the admin PDFs tab fits and lists variant rows`, rows > 0 && (await fits(page)), `${rows} rows`);
    if (width < 400) {
      const small = await first
        .getByRole('button', { name: /Rebuild|Build/ })
        .evaluateAll(
          buttons => buttons.filter(button => button.offsetParent && button.getBoundingClientRect().height < 40).length,
        );
      check('320px touch: the admin build buttons are at least 40px tall', small === 0, `${small} too small`);
    }
    await page.screenshot({ path: `exports-admin-${width}.png` });
    await context.close();
  }
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(1);
});
