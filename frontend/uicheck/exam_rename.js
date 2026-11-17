// Admin > Catalog: rename an exam (code and title) from its row, see the errors for a taken code, rename back; at 320 and 1280 px.
const { base, check, finish, run, open, overflow, until } = require('./lib');

const appears = locator =>
  locator.waitFor({ timeout: 10000 }).then(
    () => true,
    () => false,
  );

run(async () => {
  for (const width of [320, 1280]) {
    const { browser, page } = await open({ width, height: 800, touch: width < 400 });
    await page.goto(`${base}/admin?tab=catalog`);
    await page.getByLabel('Search providers and exams').fill('az-900');
    const row = page.locator('tr', { has: page.getByRole('link', { name: 'AZ-900', exact: true }) }).first();
    await row.waitFor({ timeout: 30000 });
    const original = (await row.locator('.catalog-title').innerText()).trim();
    check(
      `${width}px: the row has a Rename button`,
      (await row.getByRole('button', { name: 'Rename AZ-900' }).count()) === 1,
    );
    check(`${width}px: the catalog does not overflow sideways`, (await overflow(page)).over <= 0);

    await row.getByRole('button', { name: 'Rename AZ-900' }).click();
    const dialog = page.getByRole('dialog');
    await dialog.waitFor();
    check(
      `${width}px: Save is off until something changes`,
      await dialog.getByRole('button', { name: 'Save' }).isDisabled(),
    );
    await dialog.getByLabel('Code').fill('AZ-104');
    await dialog.getByRole('button', { name: 'Save' }).click();
    check(
      `${width}px: a code another exam has is refused with the reason`,
      await appears(dialog.getByText(/already exists|still holds the code/)),
    );

    await dialog.getByLabel('Code').fill('AZ-900');
    await dialog.getByLabel('Title').fill(`${original} (renamed)`);
    await dialog.getByRole('button', { name: 'Save' }).click();
    await dialog.waitFor({ state: 'detached' });
    check(
      `${width}px: the new title shows in the row`,
      await until(async () => (await row.locator('.catalog-title').innerText()).includes('(renamed)')),
    );
    check(
      `${width}px: the page address stays`,
      (await row.getByRole('link', { name: 'AZ-900', exact: true }).getAttribute('href')).endsWith('/az-900'),
    );

    await row.getByRole('button', { name: 'Rename AZ-900' }).click();
    await dialog.getByLabel('Title').fill(original);
    await dialog.getByRole('button', { name: 'Save' }).click();
    await dialog.waitFor({ state: 'detached' });
    check(
      `${width}px: renamed back`,
      await until(async () => (await row.locator('.catalog-title').innerText()).trim() === original),
    );
    await page.screenshot({ path: `exam_rename_${width}.png` });
    await browser.close();
  }
  await finish(null);
});
