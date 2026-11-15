// The import review's edit dialog: it must scroll, stay inside the window and show the assistant, for an import with an exam and for one that creates a new exam.
const { base, check, finish, run, open, makeApi, importJob, sleep } = require('./lib');

run(async () => {
  const { browser, context, page } = await open({ width: 1280, height: 700 });
  const { api } = makeApi(context);
  for (const job of (await api('GET', '/api/imports/')).json ?? [])
    if (job.filename === 'example.zip') await api('DELETE', `/api/imports/${job.id}/`);

  async function openDialog(jobId) {
    await page.goto(`${base}/import/${jobId}?filter=clean`);
    await page.locator('article.import-item').first().waitFor();
    await page.locator('article.import-item').first().getByRole('button', { name: 'Edit' }).click();
    await page.getByRole('dialog').waitFor();
    await sleep(400);
  }

  async function checkDialog(label) {
    const geometry = await page.evaluate(() => {
      const dialog = document.querySelector('[role=dialog]');
      const body = dialog.querySelector('.dialog-body');
      const footer = dialog.querySelector('.dialog-footer');
      const box = dialog.getBoundingClientRect();
      return {
        top: Math.round(box.top),
        bottom: Math.round(box.bottom),
        viewport: window.innerHeight,
        scrolls:
          body.scrollHeight > body.clientHeight + 1 && ['auto', 'scroll'].includes(getComputedStyle(body).overflowY),
        footerVisible: footer.getBoundingClientRect().bottom <= window.innerHeight + 1,
      };
    });
    check(
      `${label}: the dialog stays inside the window`,
      geometry.top >= 0 && geometry.bottom <= geometry.viewport + 1,
      JSON.stringify(geometry),
    );
    check(
      `${label}: its content scrolls and the buttons stay visible`,
      geometry.scrolls && geometry.footerVisible,
      JSON.stringify(geometry),
    );
    const body = page.getByRole('dialog').locator('.dialog-body');
    await body.evaluate(element => element.scrollTo({ top: element.scrollHeight }));
    check(
      `${label}: the assistant can be reached by scrolling`,
      await page.getByRole('dialog').locator('.helper-panel').isVisible(),
    );
    await page.getByRole('dialog').locator('.helper-panel').scrollIntoViewIfNeeded();
    await page.screenshot({ path: `import-dialog-${label.replace(/\W+/g, '-')}.png` });
  }

  const jobs = [];
  try {
    const { id: existing } = await importJob(api, context, { exam: 'dp-700' });
    jobs.push(existing);
    await openDialog(existing);
    await checkDialog('an import with an exam');
    await page.keyboard.press('Escape');

    const { id: fresh } = await importJob(api, context, {
      new_exam: {
        provider: 'microsoft',
        code: 'UICHECK-NEW',
        title: 'UI check exam',
        areas: [
          'Implement and manage an analytics solution',
          'Ingest and transform data',
          'Monitor and optimize an analytics solution',
        ],
      },
    });
    jobs.push(fresh);
    await openDialog(fresh);
    await checkDialog('an import with a new exam');
    const turns = [];
    await page.route('**/helper/turn/', async route => {
      turns.push(route.request());
      await route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({ reply: 'Done.', question: null, tokens: 1 }),
      });
    });
    await page.getByRole('dialog').getByLabel('Message to the assistant').fill('check the answer');
    await page.getByRole('dialog').getByRole('button', { name: 'Send' }).click();
    await sleep(800);
    check(
      'the assistant answers for an import that creates a new exam',
      turns.length === 1 && turns[0].url().endsWith('/api/helper/turn/'),
      turns[0]?.url(),
    );
    const body = turns[0]?.postDataJSON();
    check(
      "the new exam's areas travel with the message",
      Array.isArray(body?.areas) && body.areas.length === 3,
      JSON.stringify(body?.areas),
    );
  } finally {
    for (const id of jobs) await api('DELETE', `/api/imports/${id}/`);
  }
  await finish(browser);
});
