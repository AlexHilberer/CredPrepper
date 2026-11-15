// Visits the main screens at phone width: reports sideways overflow and the widest offender, saves
// a screenshot of each (needs AUTH_MODE=local).
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

const PAGES = [
  ['home', '/'],
  ['exams', '/microsoft'],
  ['landing', '/microsoft/az-900'],
  ['runner', '/microsoft/az-900/questions?page_size=5'],
  ['exam-mode', '/microsoft/az-900/exam'],
  ['review', '/review'],
  ['review-questions', '/review?preset=all'],
  ['review-problems', '/review?preset=problems'],
  ['review-retired', '/review?preset=retired'],
  ['imports', '/import'],
  ['settings', '/settings'],
  ['admin', '/admin'],
  ['admin-catalog', '/admin?tab=catalog'],
  ['flags', '/flags'],
  ['editor', '/microsoft/az-900/new'],
];

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: Number(process.env.WIDTH || 390), height: 844 },
    deviceScaleFactor: 1,
    isMobile: true,
    hasTouch: true,
  });
  const page = await context.newPage();
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });
  for (const [name, path] of PAGES) {
    await page.goto(base + path);
    await page.waitForTimeout(1800);
    const report = await page.evaluate(() => {
      const width = document.documentElement.clientWidth;
      const wide = [...document.querySelectorAll('body *')]
        .filter(el => {
          const r = el.getBoundingClientRect();
          return r.width > 0 && (r.right > width + 1 || r.left < -1);
        })
        .slice(0, 4)
        .map(el => {
          const box = el.getBoundingClientRect();
          return `${el.tagName.toLowerCase()}.${String(el.className).split(' ')[0]} ${Math.round(box.left)}..${Math.round(box.right)}`;
        });
      return { over: document.documentElement.scrollWidth - width, wide, title: document.title };
    });
    check(
      `${name} fits the screen`,
      report.over <= 1,
      report.over > 1 ? `${report.over}px too wide: ${report.wide.join(' | ')}` : '',
    );
    await page.screenshot({ path: `m-${name}.png`, fullPage: false });
  }
  await page.goto(base + '/');
  await page
    .getByRole('button', { name: /tester|T$/ })
    .first()
    .click()
    .catch(() => page.locator('.user-button').click());
  const panel = await page.locator('.user-menu-panel').boundingBox();
  check(
    'the user menu opens inside the screen',
    panel && panel.x >= 0 && panel.x + panel.width <= Number(process.env.WIDTH || 390) && panel.y >= 0,
    JSON.stringify(panel),
  );
  await page.screenshot({ path: 'm-user-menu.png' });
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
