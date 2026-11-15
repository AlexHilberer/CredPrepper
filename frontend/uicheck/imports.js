// Browser check of the import screens: the upload card and its wording, the leave warning, no
// parallel uploads, and the layout of the list and the details step. Run: see frontend/uicheck/README.md.
const fs = require('fs');
const { base, check, finish, run, open, makeApi, importJob, overflow, sleep } = require('./lib');

run(async () => {
  const { browser, context, page } = await open({ width: 1280, height: 1000 });
  const { api } = makeApi(context);
  const sweep = async () => {
    for (const job of (await api('GET', '/api/imports/')).json ?? [])
      if (/^uicheck-/.test(job.filename ?? '') || job.filename === 'example.zip')
        await api('DELETE', `/api/imports/${job.id}/`);
  };
  await sweep();

  // ---- the upload card
  await page.goto(base + '/import');
  await page.waitForSelector('.dropzone');
  const column = await page.locator('.import-column').boundingBox();
  check(
    'the page is one centered column',
    Math.abs(column.x - (1280 - column.x - column.width)) < 2,
    `left ${Math.round(column.x)}, right ${Math.round(1280 - column.x - column.width)}`,
  );
  await page.route('**/api/imports/*/pieces/*/', async route => {
    await sleep(700);
    await route.continue();
  });
  const big = Buffer.concat([Buffer.from('%PDF-1.4\n'), Buffer.alloc(24 * 2 ** 20, 1)]);
  fs.writeFileSync('/tmp/uicheck-big.pdf', big);
  await page.locator('.dropzone input').setInputFiles('/tmp/uicheck-big.pdf');
  const card = page.getByRole('region', { name: 'Upload in progress' });
  await card.waitFor({ timeout: 10000 });
  check(
    'a progress card replaces the drop zone',
    (await card.isVisible()) && (await page.locator('.dropzone').count()) === 0,
  );
  check(
    'it names the file and shows megabytes sent',
    (await card.innerText()).includes('uicheck-big.pdf') &&
      /\d+(\.\d)? of \d+(\.\d)? MB sent/.test(await card.innerText()),
  );
  check(
    'it says to keep the tab open',
    (await card.innerText()).includes('Keep this browser tab open until the upload has finished'),
  );
  await page.waitForTimeout(1500);
  check('the banner never says to leave the page', (await page.getByText('leave this page').count()) === 0);
  const guard = await page.evaluate(() => {
    const event = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  });
  check('closing or reloading the tab is guarded while uploading', guard);
  await page.screenshot({ path: process.env.SHOT_DIR + '/upload.png' });
  const percentBefore = Number((await card.locator('.upload-card-percent').innerText()).replace('%', ''));
  await page.evaluate(() => {
    const data = new DataTransfer();
    data.items.add(new File(['x'], 'uicheck-second.json'));
    document.querySelector('.upload-card').dispatchEvent(new DragEvent('drop', { dataTransfer: data, bubbles: true }));
  });
  await sleep(500);
  check(
    'a second drop during the upload is ignored',
    (await page.getByRole('region', { name: 'Upload in progress' }).count()) === 1 &&
      (await card.innerText()).includes('uicheck-big.pdf'),
  );
  await page.waitForURL(/\/import\/[0-9a-f]+/, { timeout: 60000 });
  check('after the upload the job page opens', true, percentBefore + '% at the check');
  await page.waitForSelector('.import-steps');
  const afterGuard = await page.evaluate(() => {
    const event = new Event('beforeunload', { cancelable: true });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  });
  check('the guard is gone afterwards', !afterGuard);
  await page.unroute('**/api/imports/*/pieces/*/');
  await sweep();

  // ---- the details step
  const job = await importJob(api, context);
  await page.goto(`${base}/import/${job.id}`);
  await page.waitForSelector('.import-details');
  const steps = await page.locator('.import-steps li').allInnerTexts();
  check(
    'the stepper shows the four steps with Details current',
    steps.length === 4 && (await page.locator('.import-steps li.is-current').innerText()).includes('Details'),
    JSON.stringify(steps),
  );
  await page.waitForFunction(() => document.querySelectorAll('.import-details select option').length > 5);
  const allOptions = await page.locator('.import-details select option').count();
  await page.getByLabel('Search exams').fill('fabric data engineer');
  await page.waitForTimeout(300);
  const found = await page.locator('.import-details select option').allInnerTexts();
  check(
    'searching exams by words narrows the list',
    found.length > 1 &&
      found.length < allOptions &&
      found.every((text, index) => index === 0 || /fabric|data engineer/i.test(text)),
    `${allOptions} -> ${found.length}: ${found.slice(1, 3).join(' | ')}`,
  );
  await page.getByLabel('Search exams').fill('zzzzqqqq');
  await page.waitForTimeout(300);
  check(
    'no match says so',
    (await page.locator('.import-details select option').first().innerText()) === 'No exam matches',
  );
  await page.getByLabel('Search exams').fill('');
  await page.locator('label', { hasText: 'A new exam' }).first().click();
  const provider = await page.getByText('Provider', { exact: true }).boundingBox();
  const providerSelect = await page.locator('.form-grid select').first().boundingBox();
  check('labels sit above their controls', provider.y < providerSelect.y);
  const code = await page.getByText('Exam code', { exact: true }).boundingBox();
  check('provider and code share a row on a wide screen', Math.abs(provider.y - code.y) < 4);
  const form = await page.locator('.import-details').boundingBox();
  check(
    'the details step uses the same centered column',
    Math.abs(form.x - column.x) < 2 && Math.abs(form.width - column.width) < 2,
    `${Math.round(form.x)} / ${Math.round(form.width)}`,
  );
  await page.setViewportSize({ width: 390, height: 900 });
  await page.waitForTimeout(300);
  const provider2 = await page.getByText('Provider', { exact: true }).boundingBox();
  const code2 = await page.getByText('Exam code', { exact: true }).boundingBox();
  check('on a phone the fields stack in one column', code2.y > provider2.y + 20);
  check('nothing overflows sideways on a phone', (await overflow(page)).over <= 0);
  await api('DELETE', `/api/imports/${job.id}/`);
  await sweep();
  await finish(browser);
});
