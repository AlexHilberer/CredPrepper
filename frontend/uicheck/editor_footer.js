// The question editor's sticky footer at phone widths: the user button must not cover Cancel, Save or Save & verify.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

const covered = () => {
  const button = document.querySelector('.user-button').getBoundingClientRect();
  return [...document.querySelectorAll('.editor-footer button, .editor-footer a')]
    .filter(el => {
      const box = el.getBoundingClientRect();
      const x =
        Math.max(box.left, button.left) + (Math.min(box.right, button.right) - Math.max(box.left, button.left)) / 2;
      const y =
        Math.max(box.top, button.top) + (Math.min(box.bottom, button.bottom) - Math.max(box.top, button.top)) / 2;
      const overlaps =
        Math.min(box.right, button.right) > Math.max(box.left, button.left) &&
        Math.min(box.bottom, button.bottom) > Math.max(box.top, button.top);
      const top = document.elementFromPoint(x, y);
      return box.width > 0 && overlaps && top && top.closest('.user-menu');
    })
    .map(el => (el.textContent || '').trim());
};

(async () => {
  const browser = await chromium.launch();
  for (const width of [320, 360, 390, 412]) {
    const context = await browser.newContext({ viewport: { width, height: 800 }, isMobile: true, hasTouch: true });
    const page = await context.newPage();
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await page.goto(base + '/microsoft/az-900/questions?size=10');
    await page.waitForSelector('article.question-card');
    const href = await page.evaluate(() => document.querySelector('a[href$="/edit"]').href);
    for (const [name, url] of [
      ['edit', href],
      ['review edit', href + '?review=1'],
      ['new', base + '/microsoft/az-900/new'],
    ]) {
      await page.goto(url);
      await page.waitForSelector('#editor-stem');
      await page.waitForTimeout(500);
      for (const height of [800, 420]) {
        await page.setViewportSize({ width, height });
        await page.waitForTimeout(200);
        const hidden = await page.evaluate(covered);
        check(
          `${width}x${height}: the user button leaves the ${name} footer free`,
          hidden.length === 0,
          JSON.stringify(hidden),
        );
      }
    }
    await context.close();
  }
  await browser.close();
  process.exit(results.every(Boolean) ? 0 : 1);
})();
