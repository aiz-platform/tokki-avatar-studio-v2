// The 점검 tab's groups, and an outline problem's card (its pose, the poses with it).
// usage: node tests/viewer_check_outline.js <viewer url>
const puppeteer = require('../tools/node_modules/puppeteer-core');
const openTab = require('./open_tab');

(async () => {
  const [url] = process.argv.slice(2);
  const browser = await puppeteer.launch(require('../tools/chrome_path'));
  const errors = [];
  try {
    const page = await browser.newPage();
    page.on('pageerror', (e) => errors.push(e.message));
    await page.goto(url, { waitUntil: 'networkidle0' });
    await openTab(page, 'check');
    await page.waitForFunction(() => document.querySelectorAll('.check-issue').length > 0, { timeout: 30000 });
    const shown = await page.evaluate(() => {
      const groups = [...document.querySelectorAll('.check-group')].map((b) => b.value);
      const menu = document.getElementById('btn-check-menu'), menuAll = menu.textContent;
      menu.click();
      const first = document.querySelector('.check-group'); first.click(); const menuSome = menu.textContent; first.click();
      const card = [...document.querySelectorAll('.check-issue')].find((c) => c.dataset.id.startsWith('outline'));
      const where = card.querySelectorAll('.where');
      const size = document.getElementById('check-size');
      return { changed: document.querySelector('.check-changed')?.textContent, sizes: [...size.options].map((o) => o.value), groups, menu: [menuAll, menuSome, menu.textContent], cards: document.querySelectorAll('.check-issue').length,
               summary: document.querySelector('#check-sum').textContent,
               tags: card.querySelector('.tags').textContent, where: where[0]?.textContent,
               also: card.querySelector('.where.also')?.textContent || '', measure: card.querySelector('.measure').textContent };
    });
    const diff = await page.evaluate(async () => {
      const pick = document.querySelector('.check-group[value="diff"]'), before = document.getElementById('check-before'), was = before.hidden;
      pick.click();
      for (let k = 0; k < 100 && !before.options.length; k++) await new Promise((r) => setTimeout(r, 100));
      const out = { before: [was, before.hidden], commits: before.options.length, menu: document.getElementById('btn-check-menu').textContent, note: document.querySelector('p.check-before')?.textContent,
                    card: [...document.querySelectorAll('.check-issue')].find((c) => c.dataset.id.startsWith('diff')).textContent };
      pick.click();
      return out;
    });
    // 확인된 그림: its card's button keeps the picture; 모두 기준으로 저장 shows with its group picked
    const base = await page.evaluate(async () => {
      const mine = () => [...document.querySelectorAll('.check-issue')].filter((c) => c.dataset.id.startsWith('same'));
      [...document.querySelectorAll('#check-sum button')].find((b) => b.textContent.includes('레퍼런스와 비교')).click();
      const out = { dismiss: !!mine()[0].querySelector('.dismiss'), all: !document.querySelector('#btn-check-base-all').hidden };
      mine()[0].querySelector('.keep-base').click();
      for (let k = 0; k < 100 && mine().length; k++) await new Promise((r) => setTimeout(r, 100));
      return { ...out, left: mine().length };
    });
    process.stdout.write(JSON.stringify({ ...shown, diff, base, errors }));
  } finally {
    await browser.close();
  }
})();
