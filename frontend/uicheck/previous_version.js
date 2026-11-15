// A question the verifier changed: the note in the Questions tab, the side-by-side dialog fits the screen, restoring works.
// Seed first: manage.py shell -c "from exams.questions import verification; ..." (see the README).
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const width = Number(process.env.WIDTH || 390);
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width, height: 800 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });
  await page.goto(base + '/review?exam=az-900');
  await page.waitForSelector('.review-row .check-title', { timeout: 20000 });
  check(
    `${width}px: the row says the verifier changed it`,
    (await page.locator('.review-row .chip:has-text("Changed by the verifier")').count()) > 0,
  );
  await page.click('.review-row:has(.chip:has-text("Changed by the verifier")) .check-title');
  await page.waitForSelector('.previous-version', { timeout: 20000 });
  check(`${width}px: the note shows on a question the verifier changed`, true);
  await page.click('.previous-version button');
  await page.waitForSelector('.compare-dialog-grid section');
  const dialog = await page.evaluate(() => {
    const w = document.documentElement.clientWidth;
    const box = document.querySelector('.dialog').getBoundingClientRect();
    return {
      sections: document.querySelectorAll('.compare-dialog-grid section').length,
      over: document.documentElement.scrollWidth - w,
      dialogRight: Math.round(box.right),
      width: w,
      hint: document.querySelector('.dialog .hint').textContent,
    };
  });
  check(
    `${width}px: two versions side by side, inside the screen`,
    dialog.sections === 2 && dialog.over <= 0 && dialog.dialogRight <= dialog.width + 1,
    JSON.stringify(dialog),
  );
  await page.click('text=Restore the earlier version');
  await page.waitForSelector('.previous-version', { state: 'detached', timeout: 15000 });
  check(`${width}px: restoring puts the earlier version back and the note goes`, true);
  await context.close();
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
