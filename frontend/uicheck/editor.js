// Browser check of the real screens against the dev stack (needs AUTH_MODE=local and TEST_USER_*
// from .env). Run: see frontend/uicheck/README.md.
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const results = [];
const check = (name, ok, extra = '') => {
  results.push(ok);
  console.log(`${ok ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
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
  await page.goto(base + '/microsoft/az-900/new');
  await page.waitForSelector('#editor-stem');

  check(
    'the Preview tab is selected first',
    (await page.getByRole('tab', { name: 'Preview' }).getAttribute('aria-selected')) === 'true',
  );
  check('there is a Compare tab', await page.getByRole('tab', { name: /^Compare/ }).isVisible());
  check('"See an example" is gone', (await page.getByText('See an example').count()) === 0);
  check(
    'the type is called Custom, not Hotspot',
    (await page.locator('label', { hasText: 'Custom' }).first().isVisible()) &&
      (await page.getByText('Hotspot').count()) === 0,
  );
  check(
    'no Write/Preview tabs in the editor text fields',
    (await page.locator('.editor-main .markdown-toolbar button', { hasText: /^(Write|Preview)$/ }).count()) === 0,
  );
  const areaBox = await page.locator('#editor-area').boundingBox();
  const stemBox = await page.locator('#editor-stem').boundingBox();
  check(
    'Area is above the question text, which uses the full width',
    areaBox.y < stemBox.y && stemBox.width > 600,
    `stem width ${Math.round(stemBox.width)}`,
  );
  check(
    'the context section has its new title and no click to open it',
    (await page.getByRole('heading', { name: 'Attach case study or scenario' }).isVisible()) &&
      (await page
        .getByRole('radio', { name: 'None' })
        .isVisible()
        .catch(() => true)),
  );
  check('the explanation field is open without a click', await page.locator('#editor-explanation').isVisible());

  const help = page.getByRole('button', { name: 'Help: Question' });
  await help.hover();
  check(
    'hovering the ? shows the explanation',
    await page.getByRole('tooltip').filter({ hasText: 'Markdown' }).first().isVisible(),
  );
  await page.mouse.move(5, 5);
  await help.focus();
  await page.keyboard.press('Enter');
  check(
    'tapping the ? opens it and Escape closes it',
    await page.getByRole('tooltip').filter({ hasText: 'Markdown' }).first().isVisible(),
  );
  await page.keyboard.press('Escape');
  await page.mouse.move(5, 5);
  check(
    'Escape closed the tooltip',
    !(await page.getByRole('tooltip').filter({ hasText: 'Markdown' }).first().isVisible()),
  );

  const titles = async () => page.locator('details.editor-example summary').allInnerTexts();
  const layout = name => page.locator('label', { hasText: name }).first().click();
  await page.locator('.type-switcher label', { hasText: 'Dropdown' }).first().click();
  check(
    'dropdown: only the example of the chosen layout is there (rows first)',
    JSON.stringify(await titles()) === JSON.stringify(['Example: One dropdown per row']),
    JSON.stringify(await titles()),
  );
  await layout('Inside code');
  check(
    'dropdown: choosing "Inside code" shows only the code example',
    JSON.stringify(await titles()) === JSON.stringify(['Example: Dropdowns inside code']),
    JSON.stringify(await titles()),
  );
  const closedBox = await page.locator('details.editor-example').boundingBox();
  check(
    'the closed accordion is compact but not cramped',
    closedBox.height >= 32 && closedBox.height <= 46,
    `height ${Math.round(closedBox.height)}`,
  );
  await page.locator('details.editor-example summary').click();
  check(
    'opening an example shows it as a question card',
    await page.locator('details.editor-example[open] .question-card').isVisible(),
  );
  await page.locator('details.editor-example[open]').getByRole('button', { name: 'Use this example' }).click();
  check(
    '"Use this example" fills the form',
    (await page.locator('#editor-template').inputValue()).includes('numbers = [3, 1, 2]'),
  );
  await layout('Inside text');
  check(
    'dropdown: "Inside text" shows only the text example',
    JSON.stringify(await titles()) === JSON.stringify(['Example: Dropdowns inside text']),
    JSON.stringify(await titles()),
  );
  await page.locator('.type-switcher label', { hasText: 'Drag & drop' }).first().click();
  check(
    'drag and drop: one layout example at first',
    JSON.stringify(await titles()) === JSON.stringify(['Example: One target per row']),
    JSON.stringify(await titles()),
  );
  await page.locator('label', { hasText: 'Items can be used more than once' }).first().click();
  check(
    'drag and drop: the reuse example appears with the switch',
    (await titles()).some(title => title.includes('used more than once')),
  );
  await page.locator('label', { hasText: 'Items can be used more than once' }).first().click();
  const layoutY = (await page.getByRole('radio', { name: 'One per row' }).first().boundingBox())?.y;
  const itemsY = (await page.locator('.editor-label', { hasText: 'Items' }).first().boundingBox())?.y;
  check(
    'the layout picker is above the items',
    layoutY !== undefined && layoutY < itemsY,
    `${Math.round(layoutY)} < ${Math.round(itemsY)}`,
  );
  await page.locator('#editor-slot-0-label').fill('Step 1');
  check(
    'drag and drop: naming the target "Step 1" shows the ordering example',
    (await titles()).some(title => title.includes('Put steps in order')),
    JSON.stringify(await titles()),
  );
  await page.locator('.type-switcher label', { hasText: 'Custom' }).first().click();
  check('Custom has its own example', (await titles()).length === 1);
  await page.screenshot({ path: process.env.SHOT ?? '/work/editor.png', fullPage: false });
  await browser.close();
  console.log(results.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(results.every(Boolean) ? 0 : 1);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
