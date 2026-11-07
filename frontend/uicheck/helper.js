// Browser check of the question assistant (the model's answers are stubbed): paste, apply, undo, chat memory, sessions, import dialog, phone.
const { chromium } = require('playwright');
const fs = require('fs');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const until = async fn => {
  for (let i = 0; i < 40; i += 1) {
    if (await fn().catch(() => false)) return true;
    await sleep(250);
  }
  return false;
};

(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 1400, height: 1500 } });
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
  const areaId = (await api('GET', '/api/exams/az-900/')).json.areas.find(item => item.id !== 'none').id;

  const turns = [];
  const answers = [
    {
      reply: 'I made a multiple choice question.',
      question: {
        type: 'multiple_choice',
        stem: 'Which service stores blobs?',
        explanation: '',
        answer_text: '',
        payload: {
          choices: [
            { label: 'A', text: 'Blob Storage' },
            { label: 'B', text: 'Queue Storage' },
          ],
          answers: ['A'],
        },
        area_id: areaId,
      },
      tokens: 100,
    },
    {
      reply: 'Changed the answer to B.',
      question: {
        type: 'multiple_choice',
        stem: 'Which service stores blobs?',
        explanation: 'Queues hold messages.',
        answer_text: '',
        payload: {
          choices: [
            { label: 'A', text: 'Blob Storage' },
            { label: 'B', text: 'Queue Storage' },
          ],
          answers: ['B'],
        },
        area_id: areaId,
      },
      tokens: 80,
    },
    { reply: 'Looks fine to me.', question: null, tokens: 50 },
  ];
  await page.route('**/api/exams/*/helper/turn/', async route => {
    turns.push(route.request().postDataJSON());
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(answers[Math.min(turns.length - 1, answers.length - 1)]),
    });
  });

  const pasteImage = target =>
    page.evaluate(async selector => {
      const canvas = document.createElement('canvas');
      canvas.width = 40;
      canvas.height = 20;
      canvas.getContext('2d').fillRect(0, 0, 40, 20);
      const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
      const data = new DataTransfer();
      data.items.add(new File([blob], 'shot.png', { type: 'image/png' }));
      const element = selector ? document.querySelector(selector) : document.body;
      element.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }));
    }, target);
  const stem = () => page.locator('textarea').first().inputValue();

  // ---- paste onto the page: becomes the question
  await page.goto(`${base}/microsoft/az-900/new`);
  await page.getByRole('tab', { name: 'Preview' }).waitFor();
  await pasteImage(null);
  check(
    'a pasted picture opens the Assistant tab',
    await until(() => page.getByRole('tab', { name: 'Assistant', selected: true }).isVisible()),
  );
  check(
    'the assistant answers and the form is filled in',
    await until(async () => (await stem()) === 'Which service stores blobs?'),
  );
  check(
    'the picture was sent as an upload link and the draft with it',
    turns.length === 1 && /^\/api\/uploads\/questions\//.test(turns[0].images[0]) && turns[0].history.length === 0,
  );
  check(
    'the chat shows the picture and the reply',
    (await page.locator('.helper-message.is-user img').count()) === 1 &&
      (await page.getByText('I made a multiple choice question.').isVisible()),
  );
  await page.screenshot({ path: 'helper-editor.png' });

  // ---- undo
  await page.getByRole('button', { name: 'Undo' }).click();
  check('Undo puts the draft back', await until(async () => (await stem()) === ''));

  // ---- a follow-up keeps the conversation
  await page.getByLabel('Message to the assistant').fill('the answer is B and add an explanation');
  await page.getByRole('button', { name: 'Send' }).click();
  check(
    'the follow-up reaches the model with the earlier turns',
    await until(
      async () =>
        turns.length === 2 &&
        turns[1].history.length === 2 &&
        turns[1].message.includes('answer is B') &&
        turns[1].draft.type === 'multiple_choice',
    ),
  );
  check('the change is applied', await until(async () => await page.getByText('Changed the answer to B.').isVisible()));
  await page.getByLabel('Message to the assistant').fill('is this ok?');
  await page.getByRole('button', { name: 'Send' }).click();
  check(
    'a reply without a change leaves the form alone',
    (await until(() => page.getByText('Looks fine to me.').isVisible())) &&
      (await page
        .locator('.helper-message', { hasText: 'Looks fine to me.' })
        .getByText('Question updated')
        .count()) === 0,
  );

  // ---- reload keeps the chat, a new visit starts fresh
  await page.reload();
  await page.getByRole('tab', { name: 'Preview' }).waitFor();
  await page.getByRole('tab', { name: 'Assistant' }).click();
  check(
    'after a reload the conversation is still there',
    await until(() => page.getByText('Changed the answer to B.').isVisible()),
  );
  await page.goto(`${base}/microsoft/az-900`);
  await page.goto(`${base}/microsoft/az-900/new`);
  await page.getByRole('tab', { name: 'Assistant' }).click();
  check(
    'a new visit to the add page starts a fresh conversation',
    (await page.locator('.helper-message').count()) === 0 && (await page.locator('.helper-empty').isVisible()),
  );

  // ---- the text fields keep their own paste
  const before = turns.length;
  await page.getByRole('tab', { name: 'Preview' }).click();
  await pasteImage('textarea');
  check(
    'a picture pasted into the question text is inserted there, not sent to the assistant',
    (await until(async () => (await page.locator('.markdown-picture img[src^="/api/uploads/"]').count()) > 0)) &&
      turns.length === before,
  );

  // ---- a phone
  await page.setViewportSize({ width: 390, height: 844 });
  await page.waitForTimeout(400);
  await page.getByRole('button', { name: 'Assistant' }).click();
  check('on a phone the Assistant chip opens the panel', await page.locator('.helper-panel').isVisible());
  await page.screenshot({ path: 'helper-phone.png' });
  await page.setViewportSize({ width: 1400, height: 1500 });

  // ---- the import review dialog
  const zip = fs.readFileSync('/public/certprepper-questions-example.zip');
  for (const job of (await api('GET', '/api/imports/')).json ?? [])
    if (job.filename === 'example.zip') await api('DELETE', `/api/imports/${job.id}/`);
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
    await page.goto(`${base}/import/${job.id}?filter=clean`);
    await page.locator('article.import-item').first().waitFor();
    await page.locator('article.import-item').first().getByRole('button', { name: 'Edit' }).click();
    await page.getByRole('dialog').getByText('Assistant', { exact: true }).waitFor();
    check(
      'the import review dialog has the assistant',
      await page.getByRole('dialog').locator('.helper-panel').isVisible(),
    );
    const dialogTurns = turns.length;
    await page.getByRole('dialog').getByLabel('Message to the assistant').fill('shorten the text');
    await page.getByRole('dialog').getByRole('button', { name: 'Send' }).click();
    check(
      "a message from the dialog reaches the model for the import's exam",
      await until(async () => turns.length === dialogTurns + 1),
    );
    check('the dialog was not submitted by Send', await page.getByRole('dialog').isVisible());
    await page.screenshot({ path: 'helper-dialog.png' });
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
