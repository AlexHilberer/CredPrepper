// Continue on the landing page opens the practice page at the first unanswered question and drops `focus` from the URL.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const api = '/api/exams/az-900/progress/';
let ok = true;
const check = (name, pass, extra = '') => {
  ok = ok && pass;
  console.log(`${pass ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 390, height: 800 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  const send = async (method, body) => {
    const token = (await context.cookies()).find(cookie => cookie.name === 'csrftoken')?.value ?? '';
    const response = await page.request.fetch(base + api, {
      method,
      headers: { 'X-CSRFToken': token, 'X-Requested-With': 'CertPrepper', 'Content-Type': 'application/json' },
      data: body ? JSON.stringify(body) : undefined,
    });
    if (!response.ok()) throw new Error(`${method} ${api} ${response.status()}`);
  };
  try {
    await page.goto(base + '/login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    await send('DELETE');
    for (const number of [1, 2, 3]) await send('PUT', { number, correct: 1, total: 1 });
    await page.goto(base + '/microsoft/az-900');
    await page.waitForSelector('.progress-panel');
    await page.locator('.progress-panel').getByRole('link', { name: 'Continue' }).click();
    await page.waitForSelector('#question-4');
    await page.waitForFunction(() => !location.search.includes('focus='));
    await page.waitForTimeout(1500);
    const box = await page.evaluate(() => {
      const r = document.getElementById('question-4').getBoundingClientRect();
      const bar = document.querySelector('.runner-controls').getBoundingClientRect();
      return { top: r.top, bottom: r.bottom, height: innerHeight, barBottom: bar.bottom, margin: getComputedStyle(document.getElementById('question-4')).scrollMarginTop };
    });
    check('question 4 is in the window', box.top >= 0 && box.top < box.height && box.bottom > 0, JSON.stringify(box));
    check('focus is gone from the URL', !page.url().includes('focus='), page.url());
  } finally {
    await send('DELETE').catch(() => {});
    await browser.close();
  }
  console.log(ok ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(ok ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
