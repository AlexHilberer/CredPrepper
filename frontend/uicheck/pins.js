// Pinning an exam: the pin button on the exam page, the pinned section and the shortcuts on the start page, at several widths.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  for (const [width, theme] of [
    [320, 'light'],
    [390, 'dark'],
    [1280, 'light'],
    [1280, 'dark'],
  ]) {
    const context = await browser.newContext({
      viewport: { width, height: width > 600 ? 900 : 844 },
      isMobile: width < 600,
      hasTouch: width < 600,
      colorScheme: theme,
    });
    const page = await context.newPage();
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await page.goto(base + '/microsoft/az-900');
    await page.waitForSelector('button:has-text("Pin exam")');
    await page.click('button:has-text("Pin exam")');
    await page.waitForSelector('button:has-text("Unpin exam")');
    check(`${width}px ${theme}: the exam page pins the exam`, true);
    await page.goto(base + '/');
    await page.waitForSelector('.pinned-card');
    const home = await page.evaluate(() => {
      const w = document.documentElement.clientWidth;
      const actions = [...document.querySelectorAll('.quick-actions .button')].map(el => el.textContent.trim());
      const small = [...document.querySelectorAll('.quick-actions .button, .pin-toggle')].filter(
        el => el.getBoundingClientRect().height < 40,
      ).length;
      const card = document.querySelector('.pinned-card .card').getBoundingClientRect();
      const pin = document.querySelector('.pin-toggle').getBoundingClientRect();
      return {
        over: document.documentElement.scrollWidth - w,
        actions,
        small,
        pinned: document.querySelectorAll('.pinned-card').length,
        pinInsideCard: pin.right <= card.right + 8 && pin.left >= card.left,
      };
    });
    check(
      `${width}px ${theme}: the start page fits and shows the pinned exam and the shortcuts`,
      home.over <= 0 &&
        home.pinned === 1 &&
        home.actions.some(a => a.startsWith('Import questions')) &&
        home.actions.some(a => a.startsWith('My flags')) &&
        home.small === 0 &&
        home.pinInsideCard,
      JSON.stringify(home),
    );
    await page.screenshot({ path: `/work/home-${width}-${theme}.png` });
    await page.click('.pin-toggle');
    await page.waitForSelector('.pinned-card', { state: 'detached', timeout: 15000 });
    check(`${width}px ${theme}: unpinning removes it from the start page`, true);
    await context.close();
  }
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
