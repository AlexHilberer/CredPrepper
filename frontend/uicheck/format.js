// Browser check of the formatting buttons above question text fields (needs AUTH_MODE=local and TEST_USER_*).
const { chromium } = require('playwright');
const base = 'http://localhost:5173';
const ok = [];
const check = (name, passed, extra = '') => {
  ok.push(passed);
  console.log(`${passed ? 'PASS' : 'FAIL'}  ${name}${extra ? '  ' + extra : ''}`);
};

async function run(browser, width) {
  const context = await browser.newContext({ viewport: { width, height: 900 } });
  const page = await context.newPage();
  await page.goto(base + '/login');
  await page.fill('input[autocomplete=username]', process.env.U);
  await page.fill('input[type=password]', process.env.P);
  await page.click('button[type=submit]');
  await page.waitForSelector('.user-button', { timeout: 20000 });
  await page.goto(base + '/microsoft/az-900/new');
  await page.waitForSelector('#editor-stem');
  const stem = page.locator('#editor-stem');

  await stem.fill('make this bold');
  await stem.evaluate(element => element.setSelectionRange(5, 9));
  await page.locator('.editor-main').getByRole('button', { name: 'Bold' }).first().click();
  check(
    `${width}px: Bold wraps the selected word`,
    (await stem.inputValue()) === 'make **this** bold',
    await stem.inputValue(),
  );
  check(
    `${width}px: the word stays selected afterwards`,
    (await stem.evaluate(element => element.value.slice(element.selectionStart, element.selectionEnd))) === 'this',
  );

  await stem.fill('one\ntwo');
  await stem.evaluate(element => element.setSelectionRange(0, 7));
  await page.locator('.editor-main').getByRole('button', { name: 'Bulleted list' }).first().click();
  check(`${width}px: Bulleted list prefixes each line`, (await stem.inputValue()) === '- one\n- two');
  await page.locator('.editor-main').getByRole('button', { name: 'Bulleted list' }).first().click();
  check(`${width}px: a second click turns it off`, (await stem.inputValue()) === 'one\ntwo');

  const bar = await page.locator('.editor-main .markdown-toolbar').first().boundingBox();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
  check(`${width}px: the toolbar fits the screen`, !overflow, `toolbar ${Math.round(bar.width)}px`);
  await context.close();
}

(async () => {
  const browser = await chromium.launch();
  await run(browser, 1400);
  await run(browser, 320);
  await browser.close();
  console.log(ok.every(Boolean) ? 'ALL PASSED' : 'SOME FAILED');
  process.exit(ok.every(Boolean) ? 0 : 1);
})();
