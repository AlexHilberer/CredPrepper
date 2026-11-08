// Browser check of the picture crop inside the import review's edit dialog (needs AUTH_MODE=local, TEST_USER_* and
// a PDF import in review whose candidates hold staged pictures, set with WIDTH for phones).
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const job = process.env.JOB || 'c0ffee0123456789';
const ok = [];
const check = (name, passed, extra = '') => {
  ok.push(passed);
  console.log(`${passed ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

(async () => {
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: 1400, height: 1100 } })).newPage();
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });
  await page.goto(`${base}/import/${job}`);
  await page.waitForSelector('article.import-item', { timeout: 20000 });
  const withPicture = page.locator('article.import-item', { has: page.locator('img[src^="/api/imports/"]') }).first();
  check('a candidate shows its picture', (await withPicture.count()) === 1);
  await withPicture.getByRole('button', { name: 'Edit' }).click();
  await page.waitForSelector('.markdown-picture img');
  const before = await page.locator('.markdown-picture img').first().getAttribute('src');
  check('the edit dialog shows the picture in place of its link', before.startsWith('/api/imports/'), before);
  await page.getByRole('button', { name: 'Crop picture' }).first().click();
  await page.waitForSelector('.crop-stage img');
  await page.waitForFunction(() => document.querySelector('.crop-stage img').naturalWidth > 0);
  const shown = await page.evaluate(() => document.querySelector('.crop-stage img').src);
  check('the cropper opens the roomier picture', !shown.endsWith(before.split('/').pop()), shown.split('/').pop());
  check(
    'the figure itself is the selection and Apply waits for a change',
    (await page.locator('.crop-box').count()) === 1 &&
      (await page.locator('.crop-inline').getByRole('button', { name: 'Apply' }).isDisabled()),
  );
  const handle = await page.locator('.crop-handle-e').boundingBox();
  await page.mouse.move(handle.x + handle.width / 2, handle.y + handle.height / 2);
  await page.mouse.down();
  await page.mouse.move(handle.x - 60, handle.y + handle.height / 2, { steps: 6 });
  await page.mouse.up();
  await page.locator('.crop-inline').getByRole('button', { name: 'Apply' }).click();
  await page.waitForSelector('.crop-inline', { state: 'detached', timeout: 15000 });
  const after = await page.locator('.markdown-picture img').first().getAttribute('src');
  check('Apply swaps the picture for a permanent upload', after.startsWith('/api/uploads/questions/'), after);
  await page.getByRole('button', { name: 'Crop picture' }).first().click();
  await page.waitForSelector('.crop-stage img');
  await page.waitForFunction(() => document.querySelector('.crop-stage img').naturalWidth > 0);
  const again = await page.evaluate(() => document.querySelector('.crop-stage img').src);
  check('cropping again still opens the roomier picture', again.includes('/api/uploads/questions/'), again);
  await browser.close();
  console.log(ok.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(ok.every(Boolean) ? 0 : 1);
})();
