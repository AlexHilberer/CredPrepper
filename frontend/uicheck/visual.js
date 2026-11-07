// Screenshots of about 20 screens at desktop and phone width, for before/after comparison of refactors (see compare_screens.py).
const { chromium } = require('playwright');
const fs = require('fs');
const base = 'http://localhost:5173';
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const FREEZE =
  '*, *::before, *::after { animation: none !important; transition: none !important; caret-color: transparent !important; } time { visibility: hidden !important; }';

(async () => {
  const browser = await chromium.launch();
  const shots = [];
  for (const [label, viewport] of [
    ['desktop', { width: 1280, height: 900 }],
    ['phone', { width: 390, height: 844 }],
  ]) {
    const context = await browser.newContext({
      viewport,
      isMobile: label === 'phone',
      hasTouch: label === 'phone',
      colorScheme: process.env.THEME === 'dark' ? 'dark' : 'light',
    });
    const page = await context.newPage();
    const shoot = async name => {
      await page.addStyleTag({ content: FREEZE });
      await sleep(500);
      await page.screenshot({
        path: `${String(shots.length + 1).padStart(2, '0')}-${name}-${label}.png`,
        fullPage: false,
      });
      shots.push(name);
    };
    await page.goto(base + '/login');
    await page.waitForSelector('input[autocomplete=username]');
    await shoot('login');
    await page.fill('input[autocomplete=username]', process.env.U);
    await page.fill('input[type=password]', process.env.P);
    await page.click('button[type=submit]');
    await page.waitForSelector('.user-button', { timeout: 20000 });
    const go = async (path, name, ready, after) => {
      await page.goto(base + path);
      if (ready) await page.waitForSelector(ready, { timeout: 20000 }).catch(() => {});
      await sleep(900);
      if (after) await after();
      await shoot(name);
    };
    await go('/', 'home', '.exam-search');
    await go('/microsoft', 'provider', '.card-grid, .level-accordion, article');
    await go('/microsoft/az-900', 'landing', 'h1');
    await go('/microsoft/az-900/questions?size=5', 'practice', 'article.question-card');
    await go('/microsoft/az-900/questions?size=5', 'practice-settings', 'article.question-card', async () => {
      await page.getByRole('button', { name: /Practice settings/ }).click();
      await sleep(300);
    });
    await go('/microsoft/az-900/exam', 'exam-setup', '.exam-setup');
    await go('/microsoft/az-900/new', 'editor-preview', '.editor-page');
    await go('/microsoft/az-900/new', 'editor-assistant', '.editor-page', async () => {
      await (
        (await page.getByRole('tab', { name: 'Assistant' }).count())
          ? page.getByRole('tab', { name: 'Assistant' })
          : page.getByRole('button', { name: 'Assistant' })
      ).click();
      await sleep(300);
    });
    await go('/review?kind=unverified', 'review-verify', '.review-item, .message');
    await go('/review?kind=problems', 'review-problems', '.review-item, .message');
    await go('/review?kind=flags', 'review-flags', '.message, .review-item, .exam-panel');
    await go('/review?kind=cases', 'review-cases', '.panels-manager');
    await go('/review?kind=questions&exam=az-900', 'review-questions', '.question-browser');
    await go('/review?kind=areas&exam=az-900', 'review-areas', '.areas-tab');
    await go('/import', 'imports', '.import-column');
    await go('/flags', 'my-flags', 'h1');
    await go('/settings', 'settings', 'h1');
    await go('/admin', 'admin-overview', '.kpi-grid');
    await go('/admin?tab=catalog', 'admin-catalog', 'h2');
    await go('/admin?tab=users', 'admin-users', 'h2');
    await go('/admin?tab=pdfs', 'admin-pdfs', 'h2');
    await context.close();
  }
  await browser.close();
  console.log(`${shots.length} screenshots`);
})().catch(error => {
  console.error('ERROR', error);
  process.exit(2);
});
