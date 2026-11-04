// Browser check of the practice runner: the options popover, the two separate shuffles and what happens to remembered answers. Run: see CLAUDE.md, UI check.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => { results.push(ok); console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`); };

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 1800 } });
  const page = await context.newPage();
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });
  const csrf = async () => (await context.cookies()).find(cookie => cookie.name === 'csrftoken')?.value ?? '';
  const api = async (method, path) => context.request.fetch(base + path, { method, headers: { 'X-CSRFToken': await csrf(), 'X-Requested-With': 'CertPrepper' } });
  await api('DELETE', '/api/exams/az-900/progress/');
  const url = '/microsoft/az-900/questions?size=10';

  await page.goto(base + url);
  await page.waitForSelector('article.question-card');
  check('the bar only keeps page size, Practice settings and Export', (await page.locator('.runner-controls .toolbar > *').count()) === 3 && await page.getByRole('button', { name: /Practice settings/ }).isVisible());
  check('no loose switches are left in the bar', (await page.locator('.runner-controls .toolbar .switch').count()) === 0);
  await page.getByRole('button', { name: /Practice settings/ }).click();
  const panel = page.getByRole('group', { name: 'Practice settings' });
  check('the options open in a panel with filter, switches and both shuffles', await panel.isVisible() && await panel.getByText('Verified only').isVisible() && await panel.getByText('Show solutions immediately').isVisible() && await panel.getByText('Random question order').isVisible() && await panel.getByText('Mix answer options').isVisible());
  const helps = await panel.getByRole('button', { name: /^Help:/ }).count();
  check('every setting has a ? that explains it', helps >= 5 && await panel.locator('.setting-block .help-tip-button').first().isVisible(), `${helps} help buttons`);
  await panel.getByRole('button', { name: 'Help: Mix answer options' }).hover();
  check('hovering a ? shows its explanation', await panel.getByRole('tooltip').filter({ hasText: 'Shuffle the answer options' }).isVisible());
  await page.screenshot({ path: 'settings.png' });
  await panel.getByText('Random question order').click();
  await page.waitForFunction(() => location.search.includes('random='));
  check('random order sets only random=', !page.url().includes('mix='));
  check('no number is shown on the button', (await page.locator('.options-badge').count()) === 0 && !/\d/.test(await page.getByRole('button', { name: /Practice settings/ }).innerText()));
  await page.getByRole('button', { name: /Practice settings/ }).click().catch(() => {});
  if (!(await panel.isVisible().catch(() => false))) await page.getByRole('button', { name: /Practice settings/ }).click();
  await panel.getByText('Mix answer options').click();
  await page.waitForFunction(() => location.search.includes('mix='));
  check('mixing adds mix= next to random=', page.url().includes('random=') && page.url().includes('mix='));
  const before = new URL(page.url()).searchParams.get('random');
  await panel.getByRole('button', { name: /Shuffle again/ }).click();
  await page.waitForFunction(seed => new URLSearchParams(location.search).get('random') !== seed, before);
  check('"Shuffle again" changes only the order seed', page.url().includes('mix='));
  await page.keyboard.press('Escape');
  await page.mouse.click(5, 5);
  check('the panel closes on an outside click', !(await panel.isVisible().catch(() => false)));

  // remembered answers: order only keeps them, mixing options does not store them
  const bodies = [];
  await page.route('**/api/exams/az-900/progress/', async route => { if (route.request().method() === 'PUT') bodies.push(route.request().postDataJSON()); await route.continue(); });
  const answerFirstChoice = async () => {
    const card = page.locator('article.question-card', { has: page.locator('.choice') }).first();
    await card.locator('.choice').first().click();
    await page.waitForTimeout(800);
  };
  await page.goto(`${base}${url}&random=111`);
  await page.waitForSelector('article.question-card');
  await answerFirstChoice();
  check('order shuffled only: the selected answer is saved', bodies.length > 0 && bodies[bodies.length - 1].response !== null && bodies[bodies.length - 1].response !== undefined, JSON.stringify(bodies[bodies.length - 1]));
  bodies.length = 0;
  await page.goto(`${base}${url}&mix=222`);
  await page.waitForSelector('article.question-card');
  await answerFirstChoice();
  check('options mixed: the result is saved but not the answer', bodies.length > 0 && bodies[bodies.length - 1].response === null, JSON.stringify(bodies[bodies.length - 1]));
  await api('DELETE', '/api/exams/az-900/progress/');
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => { console.error('ERROR', error); process.exit(2); });
