// Layout check of the import review: matches and source pages beside the question, and the compare
// dialog (injects a match and pages into the answer).
const { chromium } = require('playwright');
const fs = require('fs');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const PNG = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
  'base64',
);

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1280, height: 1400 } });
  const page = await context.newPage();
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
  for (const job of (await api('GET', '/api/imports/')).json ?? [])
    if (job.filename === 'example.zip') await api('DELETE', `/api/imports/${job.id}/`);
  const zip = fs.readFileSync('/public/certprepper-questions-example.zip');
  const upload = await context.request.fetch(base + '/api/imports/', {
    method: 'POST',
    headers: { 'X-CSRFToken': await csrf(), 'X-Requested-With': 'CertPrepper' },
    multipart: { file: { name: 'example.zip', mimeType: 'application/zip', buffer: zip } },
  });
  const job = await upload.json();
  await api('POST', `/api/imports/${job.id}/start/`, { exam: 'dp-700' });
  let status = '';
  for (let attempt = 0; attempt < 60 && status !== 'review'; attempt += 1) {
    await sleep(1000);
    status = (await api('GET', `/api/imports/${job.id}/`)).json.status;
  }
  try {
    const existing = (await api('GET', '/api/exams/az-900/questions/?page_size=1')).json.results[0];
    await page.route(/\/api\/imports\/[^/]+\/items\/\?/, async route => {
      const response = await route.fetch();
      const data = await response.json();
      data.results[0] = { ...data.results[0], matches: [{ score: 0.95, question: existing }], pages: [3, 4] };
      await route.fulfill({ response, json: data });
    });
    await page.route(/\/api\/imports\/[^/]+\/pages\//, route => route.fulfill({ body: PNG, contentType: 'image/png' }));
    await page.goto(`${base}/import/${job.id}?filter=clean`);
    const card = page.locator('article.import-item').first();
    await card.waitFor();
    const question = await card.locator('.import-item-body > :first-child').boundingBox();
    const side = await card.locator('.import-side').boundingBox();
    check(
      'matches and pages sit to the right of the question',
      side.x > question.x + question.width - 2 && Math.abs(side.y - question.y) < 40,
      `question x ${Math.round(question.x)} w ${Math.round(question.width)}, side x ${Math.round(side.x)} w ${Math.round(side.width)}`,
    );
    check(
      'the side shows the closest question and the source pages',
      (await card.getByText('Closest existing questions (1)').isVisible()) &&
        (await card.getByText(/Source pages \(pp\. 3–4\)/).isVisible()),
    );
    await page.screenshot({ path: 'review_side.png' });
    await card.getByRole('button', { name: 'View' }).click();
    const dialog = page.getByRole('dialog');
    await dialog.waitFor();
    const [left, right] = await Promise.all([
      dialog.getByLabel('From the import').boundingBox(),
      dialog.getByLabel('Existing question').boundingBox(),
    ]);
    check(
      'the compare dialog shows both questions next to each other',
      right.x > left.x + left.width - 2 && Math.abs(right.y - left.y) < 5,
      `left x ${Math.round(left.x)}, right x ${Math.round(right.x)}`,
    );
    await page.screenshot({ path: 'review_compare.png' });
    await page.keyboard.press('Escape');
    await page.setViewportSize({ width: 390, height: 1400 });
    await sleep(400);
    const narrowQuestion = await card.locator('.import-item-body > :first-child').boundingBox();
    const narrowSide = await card.locator('.import-side').boundingBox();
    check(
      'on a phone the side column goes below the question',
      narrowSide.y > narrowQuestion.y + narrowQuestion.height - 2,
    );
    // the pages a PDF question was read from, beside it in the Questions tab
    await page.setViewportSize({ width: 1280, height: 1400 });
    await page.route(/\/api\/questions\/browse\//, async route => {
      const response = await route.fetch();
      const data = await response.json();
      if (data.results?.length)
        data.results[0] = {
          ...data.results[0],
          question: {
            ...data.results[0].question,
            source_pages: [
              { page: 7, url: '/api/uploads/sources/x/p0007.jpg' },
              { page: 8, url: '/api/uploads/sources/x/p0008.jpg' },
            ],
            source_file: 'dump.pdf',
          },
        };
      await route.fulfill({ response, json: data });
    });
    await page.route(/\/api\/uploads\/sources\//, route => route.fulfill({ body: PNG, contentType: 'image/png' }));
    await page.goto(`${base}/review`);
    const reviewItem = page.locator('.review-row').first();
    await reviewItem.locator('.check-title').click();
    await reviewItem.locator('.import-side').waitFor();
    const q = await reviewItem.locator('.import-item-body > :first-child').boundingBox();
    const side2 = await reviewItem.locator('.import-side').boundingBox();
    check(
      'Needs review shows the source pages to the right of the question',
      side2.x > q.x + q.width - 2 &&
        Math.abs(side2.y - q.y) < 40 &&
        (await reviewItem.getByText(/Source pages \(pp\. 7–8\) · dump\.pdf/).isVisible()),
      `question x ${Math.round(q.x)} y ${Math.round(q.y)} w ${Math.round(q.width)}, side x ${Math.round(side2.x)} y ${Math.round(side2.y)}`,
    );
    await page.screenshot({ path: 'verify_source.png' });
  } finally {
    await api('DELETE', `/api/imports/${job.id}/`);
  }
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
