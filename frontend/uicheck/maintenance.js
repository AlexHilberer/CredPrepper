// Browser check of the Questions tab in Exam maintenance (needs AUTH_MODE=local and TEST_USER_* from .env).
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

const until = async fn => {
  for (let i = 0; i < 40; i += 1) {
    if (await fn().catch(() => false)) return true;
    await new Promise(resolve => setTimeout(resolve, 250));
  }
  return false;
};
const only = text => async () =>
  (await page.locator('.review-item').count()) === 1 &&
  (await page.locator('.review-item').first().innerText()).includes(text);
let page;

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 1600 } });
  page = await context.newPage();
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });
  const csrf = async () => (await context.cookies()).find(cookie => cookie.name === 'csrftoken')?.value ?? '';
  const api = async (method, path, data) => {
    const response = await context.request.fetch(base + path, {
      method,
      headers: { 'X-CSRFToken': await csrf(), 'X-Requested-With': 'CertPrepper', 'Content-Type': 'application/json' },
      data: data ? JSON.stringify(data) : undefined,
    });
    return { status: response.status(), json: await response.json().catch(() => null) };
  };
  const slug = 'az-900';
  const area = (await api('GET', `/api/exams/${slug}/`)).json.areas.find(item => item.id !== 'none');
  const made = [];
  for (const word of ['zyxwalpha', 'zyxwbeta']) {
    made.push(
      (
        await api('POST', `/api/exams/${slug}/questions/`, {
          type: 'answer_reveal',
          stem: `UICHECK ${word} question about nothing`,
          answer_text: 'x',
          explanation: '',
          area_id: area.id,
        })
      ).json,
    );
  }
  try {
    await page.goto(`${base}/review?kind=questions`);
    await page.getByRole('tab', { name: /^Questions/ }).waitFor();
    check(
      'the Questions tab asks for an exam first',
      await until(() => page.getByText('Choose an exam to see its questions.').isVisible()),
    );
    await page.getByLabel('Search exams for questions').fill('az-900');
    await page.locator('select').first().selectOption(slug);
    await page.getByLabel('Search the question text or number').fill('ZYXWALPHA');
    check('searching a word finds exactly that question', await until(only('zyxwalpha')));
    check('the search is in the address', page.url().includes('q=ZYXWALPHA'));
    await page.getByLabel('Search the question text or number').fill(`#${made[1].number}`);
    check('a number finds its question', await until(only('zyxwbeta')));
    await page.getByLabel('Search the question text or number').fill('zyxwnothing');
    check('no match says so', await until(() => page.getByText('No question matches.').isVisible()));
    await page.getByLabel('Search the question text or number').fill('');
    check(
      'without text the exam is listed with a count',
      await until(async () => /\d+ questions/.test(await page.locator('.hint[role=status]').innerText())),
    );
    await page.screenshot({ path: 'maintenance.png' });
    await page.goto(`${base}/review?kind=areas`);
    await page.getByLabel('Search exams for areas').fill('az-900');
    await page.locator('select').first().selectOption(slug);
    await page.getByRole('button', { name: '+ Add area' }).click();
    await page
      .getByLabel(/^Area \d+ name$/)
      .last()
      .fill('UICHECK area');
    check('the Areas tab shows Remove for an admin', (await page.getByRole('button', { name: 'Remove' }).count()) > 0);
    await page.getByRole('button', { name: 'Save areas' }).click();
    check(
      'a new area is saved',
      await until(async () =>
        (await api('GET', `/api/exams/${slug}/areas/`)).json.areas.some(item => item.name === 'UICHECK area'),
      ),
    );
    await page.screenshot({ path: 'areas.png' });
  } finally {
    for (const question of made) await api('DELETE', `/api/questions/${question.id}/`);
    const areas = (await api('GET', `/api/exams/${slug}/areas/`)).json.areas.filter(
      item => item.name !== 'UICHECK area',
    );
    await api('PUT', `/api/exams/${slug}/areas/`, { areas: areas.map(({ id, name }) => ({ id, name })) });
  }
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
