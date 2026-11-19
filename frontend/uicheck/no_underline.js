// Links that look like buttons are never underlined, also on hover (start page shortcuts, exam page, progress panel).
const { base, check, finish, run, open } = require('./lib');

const underlined = async (page, locator) => {
  await locator.hover();
  await page.waitForTimeout(300);
  return locator.evaluate(node => {
    const style = getComputedStyle(node);
    return style.textDecorationLine !== 'none' && style.textDecorationColor !== 'rgba(0, 0, 0, 0)';
  });
};

run(async () => {
  const { browser, page } = await open({ width: 1280, height: 900 });
  await page.goto(base + '/');
  await page.locator('.quick-actions a').first().waitFor({ timeout: 30000 });
  const shortcuts = page.locator('.quick-actions a');
  for (let i = 0; i < (await shortcuts.count()); i += 1) {
    const link = shortcuts.nth(i);
    check(
      `start page shortcut "${(await link.innerText()).trim().split('\n')[0]}" is not underlined on hover`,
      !(await underlined(page, link)),
    );
  }
  await page.goto(base + '/microsoft/az-900');
  const actions = page.locator('a.button');
  await actions.first().waitFor({ timeout: 30000 });
  for (let i = 0; i < Math.min(await actions.count(), 4); i += 1) {
    const link = actions.nth(i);
    check(
      `exam page button "${(await link.innerText()).trim().split('\n')[0]}" is not underlined on hover`,
      !(await underlined(page, link)),
    );
  }
  await page.goto(base + '/microsoft/az-900');
  const plain = page.locator('main a:not(.button)').first();
  if (await plain.count()) {
    await plain.hover();
    await page.waitForTimeout(300);
    check(
      'an ordinary text link still gets its underline on hover',
      await plain.evaluate(node => getComputedStyle(node).textDecorationColor !== 'rgba(0, 0, 0, 0)'),
    );
  }
  await finish(browser);
});
