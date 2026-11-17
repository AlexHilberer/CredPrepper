// The "?" tips on a phone: a small "?" with a 40px tap area, the popover opens on tap, stays on screen and closes on Escape and outside taps.
const { base, check, finish, run, open } = require('./lib');

run(async () => {
  const { browser, page } = await open({ width: 320, height: 640, mobile: true });
  for (const path of ['/review', '/review?preset=problems', '/admin?tab=users', '/import']) {
    await page.goto(base + path);
    await page.locator('.help-tip-button').first().waitFor({ timeout: 30000 });
    const buttons = page.locator('.help-tip-button');
    for (let i = 0; i < Math.min(await buttons.count(), 4); i += 1) {
      const button = buttons.nth(i);
      await button.scrollIntoViewIfNeeded();
      const size = await button.boundingBox();
      await button.tap();
      const text = button.locator('xpath=following-sibling::*[@role="tooltip"]');
      const box = await text.boundingBox();
      const name = `${path} tip ${i + 1}`;
      const reach = await button.evaluate(
        (node, [dx, dy]) => {
          const rect = node.getBoundingClientRect();
          return document.elementFromPoint(rect.left + rect.width / 2 + dx, rect.top + rect.height / 2 + dy) === node;
        },
        [12, 12],
      );
      check(`${name}: small "?", 40px tap area, opens`, size.width <= 22 && reach && !!box);
      check(`${name}: stays inside the screen`, !!box && box.x >= 0 && box.x + box.width <= 320, JSON.stringify(box));
      await page.keyboard.press('Escape');
      check(`${name}: Escape closes`, !(await text.isVisible()));
      await button.tap();
      await page.mouse.click(2, 300);
      check(`${name}: an outside tap closes`, !(await text.isVisible()));
    }
  }
  await page.goto(base + '/review?preset=problems');
  await page.locator('.review-row').first().waitFor({ timeout: 30000 });
  await page.screenshot({ path: 'help_tips.png' });
  await finish(browser);
});
