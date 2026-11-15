// Visits the main screens at phone width: reports sideways overflow and the widest offender, saves
// a screenshot of each (needs AUTH_MODE=local).
const { base, check, finish, run, open, overflow } = require('./lib');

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

run(async () => {
  const { browser, page } = await open({ width: Number(process.env.WIDTH || 390), height: 844, mobile: true });
  for (const [name, path] of PAGES) {
    await page.goto(base + path);
    await page.waitForTimeout(1800);
    const report = await overflow(page);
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
  await finish(browser);
});
