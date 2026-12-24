// Drives the built auction tool like a person would. Run after `npm run build`: node scripts/leiloes-check.mjs
// It serves dist/ itself and answers every data request with its own small fixture.
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from '@playwright/test';

const DIST = path.resolve('dist');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2', '.json': 'application/json' };

const server = createServer(async (request, response) => {
  let file = path.join(DIST, decodeURIComponent(new URL(request.url, 'http://x').pathname));
  if (!file.startsWith(DIST)) return response.writeHead(403).end();
  if (file.endsWith('/') || !path.extname(file)) file = path.join(file, 'index.html');
  try {
    const body = await readFile(file);
    response.writeHead(200, { 'content-type': TYPES[path.extname(file)] ?? 'application/octet-stream' }).end(body);
  } catch {
    response.writeHead(404).end();
  }
});
await new Promise((done) => server.listen(0, '127.0.0.1', done));
const PAGE = `http://127.0.0.1:${server.address().port}/tools/leiloes/`;

const source = (id) => [{ name: 'Fonte A', url: `https://example.invalid/${id}`, price_1: 1500000, date_1: '2099-01-10 11:00' }];
const market = (n) => ({ ppm2: 30000, n, level: 'bairro', source: 'Fonte de preço', ref: '2026-11', basis: 'asking', err: n < 10 ? 30 : 12, err80: n < 10 ? 50 : 26 });
const flat = (id, extra) => ({
  id, kind: 'apartamento', city: 'Rio de Janeiro', neighbourhood: 'Leblon', price: 1500000, appraisal: 3000000, sale: 'leilao', modality: 'extrajudicial',
  rounds: [{ n: 1, date: '2099-01-10 11:00', min: 1500000 }], sources: source(id), ...extra,
});
const open = [
  flat('aaaaaaaaaaaa', {
    area_private: 140, bedrooms: 3, occupancy: 'livre', market: market(60), matricula: '1234', furnished: true,
    bathrooms: 2, parking: 1, floor: '4º pavimento', built: 1972, storeys: 12, condo_fee: 2145,
    address: '<img src=x onerror="window.pwned=1">', edital_url: 'javascript:alert(1)', registry_url: 'https://example.invalid/m.pdf',
    photos: ['https://example.invalid/broken.jpg'], origin: { area_private: 'matricula', built: 'predio' },
  }),
  flat('bbbbbbbbbbbb', { area_private: 140, market: market(3), neighbourhood: 'Ipanema' }),
  flat('cccccccccccc', { price: 400000, rounds: [{ n: 1, date: '2099-02-01', min: 400000 }] }),
  flat('dddddddddddd', { kind: 'terreno', neighbourhood: 'Recreio dos Bandeirantes', area_land: 600, price: 300000, rounds: undefined, sale: 'venda_direta' }),
  flat('eeeeeeeeeeee', { neighbourhood: 'Centro', city: 'Niterói', price: undefined, appraisal: undefined, rounds: undefined }),
  flat('ffffffffffff', { rounds: [{ n: 1, date: '2020-01-01', min: 1500000 }] }), // over, though the file still lists it
  // Enough to need a second batch.
  ...Array.from({ length: 70 }, (_, i) => flat(`x${String(i).padStart(11, '0')}`, { neighbourhood: 'Bangu', price: 90000 + i, rounds: [{ n: 1, date: '2099-03-01', min: 90000 + i }] })),
];
const data = (listings) => JSON.stringify({ updated: new Date().toISOString(), caixa_date: '2026-12-21', sources: [{ name: 'Fonte A', ok: true, count: listings.length }, { name: 'Fonte B', ok: false, count: 0 }], listings });

// Stands in for every picture that loads: a plain 16:10 street plan.
const STUB = { contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="400"><rect width="640" height="400" fill="#7d8a72"/><path d="M0 120h640M260 0v400" stroke="#cfc9bb" stroke-width="36"/></svg>' };
const CITY = 'pgeo3.rio.rj.gov.br';
const ESRI = 'services.arcgisonline.com';

const browser = await chromium.launch();
const problems = [];

async function visit({ width = 390, url = PAGE, status = 200, ready = '[data-list] > li', listings = open, changes, hint = false, budget = { min: 0, max: 1e9 }, down = [], waitUntil = 'load', prepare } = {}) {
  const context = await browser.newContext({ viewport: { width, height: 844 }, hasTouch: width < 700 });
  context.setDefaultTimeout(10000);
  const page = await context.newPage();
  page.on('pageerror', (error) => problems.push(error.message));
  if (!hint) await context.addInitScript(() => localStorage.setItem('leiloes.v2.dica', 'true'));
  // The fixtures are cheap: without a wide range the profile would leave them all out.
  if (budget) await context.addInitScript((b) => { if (!localStorage.getItem('leiloes.v2.perfil')) localStorage.setItem('leiloes.v2.perfil', JSON.stringify(b)); }, budget);
  await page.route('**/data/leiloes/*.json', (route) => route.request().url().includes('mudancas') ? route.fulfill(changes ? { contentType: 'application/json', body: JSON.stringify(changes) } : { status: 404 }) : route.fulfill(status !== 200 ? { status } : {
    contentType: 'application/json',
    body: data(route.request().url().includes('passados') ? [flat('gggggggggggg', { rounds: [{ n: 1, date: '2020-05-05', min: 1500000 }] })] : listings),
  }));
  await page.route('https://example.invalid/**', (route) => route.abort());
  for (const host of [CITY, ESRI, 'fotos.invalid']) await page.route(`https://${host}/**`, (route) => (down.includes(host) ? route.abort() : route.fulfill(STUB)));
  await prepare?.(page);
  await page.goto(url, { waitUntil });
  await page.locator(ready).first().waitFor();
  return page;
}

const EXPLORE = `${PAGE}?tela=explorar`;
const HOME = { ready: '[data-hoje] h1' };
const cards = (page) => page.locator('[data-list] > li');
const row = (page, id = 'aaaaaaaaaaaa') => page.locator(`[data-list] > li[data-id="${id}"]`);
const count = async (page) => Number((await page.locator('[data-count] strong').innerText()).match(/[\d.,]+/)[0].replace(/[.,]/g, ''));
const detail = (page) => page.locator('.lx-detail');
const section = (page, name) => page.locator(`.lx-section[data-section="${name}"]`);

/** Opens a part of the property and waits for what is in it. */
async function unfold(page, name) {
  if ((await section(page, name).getAttribute('open')) === null) await section(page, name).locator('> summary').click();
  await section(page, name).locator('.lx-section__body > *').first().waitFor();
}

/** Opens a property straight from its address. */
const property = async (listing, more = {}) => {
  const page = await visit({ url: `${PAGE}#${listing.id}`, listings: [listing], ready: '.lx-detail', ...more });
  return page;
};
async function openSections(page) {
  for (const name of ['return', 'auction', 'property', 'type']) {
    if (await section(page, name).count()) await unfold(page, name);
  }
}
async function pick(page, preset) {
  await page.locator('[data-open="presets"]').click();
  await page.locator(`[data-dialog="presets"] [data-preset="${preset}"]`).click();
}
const go = (page, screen) => page.locator(`[data-nav="${screen}"]`).click();
async function setting(page, name, value) {
  await go(page, 'ajustes');
  await page.locator(`[data-settings] [name="${name}"]`).fill(String(value));
  await page.waitForTimeout(400);
}

async function healthy(page, label) {
  const stuck = await page.evaluate(() => [...document.querySelectorAll('.lx-row')].filter((row) => {
    const deal = row.querySelector('.lx-row__deal');
    return deal?.offsetParent && [...deal.children].some((e) => e.getBoundingClientRect().left < deal.getBoundingClientRect().left - 1);
  }).map((row) => row.innerText));
  assert.deepEqual(stuck, [], 'a verdict runs over the text beside it');
  const report = await page.evaluate(() => {
    const width = document.documentElement.clientWidth;
    const scroller = (el) => { for (let n = el.parentElement; n; n = n.parentElement) if (/auto|scroll|hidden/.test(getComputedStyle(n).overflowX) && n !== document.body && n !== document.documentElement) return true; return false; };
    const wide = [...document.querySelectorAll('body *')].filter((el) => { const r = el.getBoundingClientRect(); return r.width && r.right > width + 1 && !scroller(el); }).map((el) => el.className || el.tagName);
    const visible = (el) => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden';
    const small = [...document.querySelectorAll('.lx button:not(.lx-term), .lx summary, .lx select, .lx input:not([type=checkbox]), .lx a.lx-btn, .lx a.lx-link, .lx .lx-check')]
      .filter(visible).filter((el) => { const r = el.getBoundingClientRect(); return r.height < 43.5 || r.width < 43.5; }).map((el) => `${el.tagName} ${el.textContent.trim().slice(0, 30)}`);
    const tiny = [...document.querySelectorAll('.lx input:not([type=checkbox]), .lx select')].filter((el) => parseFloat(getComputedStyle(el).fontSize) < 16).length;
    return { wide: [...new Set(wide)], scroll: document.documentElement.scrollWidth - width, text: document.body.innerText.match(/\b(undefined|NaN|null|Infinity)\b|\[object|\{\w+\}/g), small: [...new Set(small)], tiny };
  });
  assert.deepEqual(report, { wide: [], scroll: 0, text: null, small: [], tiny: 0 }, label);
}

// Steps share nothing but the server, so a few run at a time.
const steps = [];
const step = (name, run) => steps.push({ name, run });
async function work() {
  for (let next = steps.shift(); next; next = steps.shift()) {
    try {
      await next.run();
      console.log(`ok   ${next.name}`);
    } catch (error) {
      problems.push(`${next.name}: ${error.message}`);
      console.log(`FAIL ${next.name}`);
    }
  }
}

for (const width of [320, 390, 768, 1440]) {
  step(`every screen fits at ${width}px, in both languages`, async () => {
    const changes = { since: '2026-12-23', changes: [{ id: 'aaaaaaaaaaaa', date: new Date().toISOString().slice(0, 10), kind: 'preco', from: 1800000, to: 1500000 }] };
    const page = await visit({ width, ...HOME, hint: true, changes });
    for (const lang of ['pt', 'en']) {
      await go(page, 'ajustes');
      await page.locator(`[data-lang="${lang}"]`).click();
      await healthy(page, `ajustes ${lang}`);
      for (const name of ['legend', 'glossary']) {
        await page.locator(`[data-open="${name}"]`).click();
        await healthy(page, name);
        await page.keyboard.press('Escape');
      }
      await go(page, 'hoje');
      await healthy(page, `hoje ${lang}`);
      await go(page, 'resumo');
      await healthy(page, `resumo ${lang}`);
      await page.locator('[data-period="semana"]').click();
      await healthy(page, `semana ${lang}`);
      await go(page, 'explorar');
      await pick(page, 'tudo');
      await healthy(page, `explorar ${lang}`);
      for (const name of ['filters', 'presets']) {
        await page.locator(`[data-open="${name}"]`).first().click();
        await healthy(page, name);
        await page.keyboard.press('Escape');
      }
      await page.locator('[data-sort]').selectOption('preco_desc');
      await row(page).locator('a').click();
      await healthy(page, `detail ${lang}`);
      await openSections(page);
      await healthy(page, `open detail ${lang}`);
      await page.goBack();
    }
    await page.context().close();
  });
}

step('Hoje: how many fit, the best of them, the next auction, and a hint shown once', async () => {
  const page = await visit({ ...HOME, hint: true });
  assert.match(await page.locator('[data-hoje] h1').innerText(), /Hoje há 1 imóvel que cabe no seu lance máximo/);
  assert.deepEqual(await page.locator('[data-hoje] .lx-list > li').evaluateAll((all) => all.map((li) => li.dataset.id)), ['aaaaaaaaaaaa']);
  assert.match(await page.locator('[data-hoje]').innerText(), /só a primeira conta/);
  assert.equal(await page.locator('.lx-stat').count(), 3);
  assert.match(await page.locator('.lx-next').innerText(), /Próximo leilão[\s\S]*Leblon[\s\S]*10 jan, 11h/);
  await page.locator('.lx-hint button').click();
  assert.equal(await page.locator('.lx-hint').count(), 0);
  await page.reload();
  await page.locator('[data-hoje] h1').waitFor();
  assert.equal(await page.locator('.lx-hint').count(), 0, 'dismissed for good');
  await page.locator('[data-hoje] [data-all]').click();
  await cards(page).first().waitFor();
  assert.equal(await count(page), 1);
  await page.context().close();
});

step('Hoje without a deal says so and shows the closest ones', async () => {
  const page = await visit({ ...HOME, listings: [one({ price: 2900000, rounds: undefined })] });
  assert.match(await page.locator('[data-hoje]').innerText(), /nenhum imóvel do seu perfil cabe[\s\S]*Mais perto de caber/);
  await page.context().close();
});

step('the profile: Hoje keeps to the default range, and Ajustes changes it live and for good', async () => {
  const dear = one({ price: 5000000, rounds: [{ n: 1, date: '2099-01-10 11:00', min: 5000000 }] });
  const cheap = flat('cheap0000000', { area_private: 140, market: market(60), occupancy: 'livre' });
  const page = await visit({ ...HOME, budget: null, listings: [dear, cheap] });
  const ids = () => page.locator('[data-hoje] .lx-list > li').evaluateAll((all) => all.map((li) => li.dataset.id));
  assert.match(await page.locator('[data-hoje]').innerText(), /R\$\s?4,0 mi a R\$\s?15,0 mi/);
  assert.deepEqual(await ids(), ['aaaaaaaaaaaa'], 'the cheap one that fits is outside the range');
  assert.equal(await page.locator('[data-statewide]').getAttribute('data-statewide'), '1');
  await page.locator('[data-profile-line]').click();
  await page.locator('[name="budget_max"]').fill('1');
  await page.locator('[name="budget_min"]').fill('3,5');
  await page.waitForFunction(() => /"min":1000000,"max":3500000/.test(localStorage.getItem('leiloes.v2.perfil')));
  await page.locator('[name="budget_min"]').blur();
  assert.deepEqual([await page.locator('[name="budget_min"]').inputValue(), await page.locator('[name="budget_max"]').inputValue()], ['1', '3,5'], 'the fields show what is in force');
  const range = () => page.evaluate(() => JSON.parse(localStorage.getItem('leiloes.v2.perfil')));
  for (const wrong of ['', 'abc', '-3']) {
    await page.locator('[name="budget_min"]').fill(wrong);
    await page.locator('[name="budget_min"]').blur();
    assert.deepEqual(await range(), { min: 1000000, max: 3500000 }, `"${wrong}" keeps the last value`);
    assert.equal(await page.locator('[name="budget_min"]').inputValue(), '1');
  }
  await page.locator('[name="budget_max"]').fill('3');
  await page.waitForFunction(() => /"max":3000000/.test(localStorage.getItem('leiloes.v2.perfil')));
  await page.locator('[name="budget_max"]').fill('');
  await page.locator('[name="budget_max"]').blur();
  assert.deepEqual(await range(), { min: 1000000, max: 3500000 }, 'a half-deleted number is not the last value');
  await page.evaluate(() => { const el = document.querySelector('[name="budget_max"]'); el.value = '3,250'; el.dispatchEvent(new Event('input', { bubbles: true })); document.querySelector('[data-lang="en"]').click(); });
  assert.deepEqual(await range(), { min: 1000000, max: 3250000 }, 'read in the language it was typed in');
  assert.equal(await page.locator('[name="budget_max"]').inputValue(), '3.25');
  await page.evaluate(() => { const el = document.querySelector('[name="registry"]'); el.value = '1.125'; el.dispatchEvent(new Event('input', { bubbles: true })); document.querySelector('[data-lang="pt"]').click(); });
  assert.equal(await page.locator('[name="registry"]').inputValue(), '1,125', 'the other settings too');
  await page.locator('[data-nav="hoje"]').click();
  assert.deepEqual(await ids(), ['cheap0000000'], 'swapped ends are put in order');
  await page.locator('[data-hoje] [data-all]').click();
  await cards(page).first().waitFor();
  assert.equal(await count(page), 1, 'see all keeps the range');
  await page.locator('[data-nav="ajustes"]').click();
  await page.locator('[data-reset]').click();
  assert.equal(await page.locator('[name="budget_min"]').inputValue(), '4');
  await page.locator('[data-nav="hoje"]').click();
  assert.deepEqual(await ids(), ['aaaaaaaaaaaa']);
  await page.context().close();
  const blind = await visit({ ...HOME, budget: null, listings: [one({ price: 14000000, rounds: undefined }), flat('blind0000000', { price: 6000000, rounds: undefined })] });
  assert.equal(await blind.locator('[data-hoje] .lx-list > li').count(), 1, 'nothing to rank the other by');
  assert.equal(await blind.locator('[data-unpriced]').getAttribute('data-unpriced'), '1');
  await blind.context().close();
  const empty = await visit({ ...HOME, budget: null, listings: [cheap] });
  assert.match(await empty.locator('[data-hoje] h1').innerText(), /não há nenhum imóvel aberto no seu perfil/);
  await healthy(empty, 'Hoje with an empty profile');
  await empty.context().close();
});

step('Explorar opens on the high-end search, best first, and any other is two taps away', async () => {
  const page = await visit({ url: EXPLORE });
  assert.equal(await count(page), 3, 'no minimum price: the cheap flat is in');
  assert.equal(await page.locator('[data-sort]').inputValue(), 'ajustado');
  assert.equal(await cards(page).first().getAttribute('data-id'), 'aaaaaaaaaaaa');
  await pick(page, 'tudo');
  assert.equal(await count(page), 75);
  assert.ok((await cards(page).count()) >= 30);
  await page.locator('[data-open="presets"]').click();
  assert.equal(await page.locator('[data-dialog="presets"] [data-preset="tudo"]').getAttribute('aria-pressed'), 'true');
  await page.context().close();
});

step('presets, neighbourhood chips and the address bar', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  await pick(page, 'terrenos');
  assert.equal(await count(page), 1);
  assert.match(page.url(), /\?p=terrenos$/);
  await pick(page, 'luxo');
  assert.equal(await count(page), 1);
  await page.locator('[data-q]').press('Enter');
  await pick(page, 'tudo');
  await page.locator('[data-open="filters"]').click();
  await page.locator('[data-hood="Ipanema"]').click();
  assert.match(await page.locator('[data-see]').innerText(), /Ver 1$/);
  await page.locator('[data-hood="Recreio"]').click();
  await page.locator('[data-see]').click();
  assert.equal(await count(page), 2);
  const shared = await visit({ url: page.url() });
  assert.equal(await count(shared), 2);
  await page.goto(EXPLORE);
  await cards(page).first().waitFor();
  assert.equal(await count(page), 2, 'the last search is remembered');
  await page.context().close();
  await shared.context().close();
});

step('links made before "how it is sold" still filter', async () => {
  const page = await visit({ url: `${PAGE}?v=venda_direta` });
  assert.equal(await count(page), 1);
  await page.locator('[data-open="filters"]').click();
  assert.equal(await page.locator('[data-toggle="hows"][data-value="direta"]').getAttribute('aria-pressed'), 'true');
  await page.context().close();
});

step('return presets leave low confidence out and say so', async () => {
  const page = await visit({ url: `${PAGE}?p=retorno2` });
  assert.equal(await count(page), 1);
  await page.locator('[data-missing="baixa"]').click();
  assert.equal(await count(page), 2);
  await page.context().close();
});

step('the flip search leaves out the occupied and keeps those that do not say, with a warning', async () => {
  const listings = [['free00000000', 'livre'], ['silent000000', undefined], ['taken0000000', 'ocupado']]
    .map(([id, occupancy]) => flat(id, { occupancy, area_private: 140, market: market(60) }));
  const page = await visit({ url: `${PAGE}?p=flip`, listings });
  assert.equal(await count(page), 2);
  assert.equal(await row(page, 'taken0000000').count(), 0);
  assert.match(await page.locator('[data-unknown]').innerText(), /Ocupação não informada: confirme antes/);
  await healthy(page, 'flip');
  await row(page, 'silent000000').locator('a').click();
  await unfold(page, 'return');
  assert.match(await section(page, 'return').innerText(), /não diz quem paga IPTU[\s\S]*Ocupação não informada/);
  await page.context().close();
});

step('a new place search replaces the previous one', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  await page.route('https://viacep.com.br/**', (route) => route.fulfill({ contentType: 'application/json', body: JSON.stringify({ uf: 'RJ', bairro: 'Leblon', localidade: 'Rio de Janeiro' }) }));
  await page.locator('[data-q]').fill('22440-000');
  await page.waitForFunction(() => new URLSearchParams(location.search).get('b') === 'Leblon');
  await page.locator('[data-q]').fill('ipanema');
  await page.waitForFunction(() => location.search.includes('q=ipanema') && !new URLSearchParams(location.search).has('b'));
  assert.equal(await count(page), 1);
  await page.locator('[data-q]').fill('');
  await page.locator('[data-open="filters"]').click();
  await page.locator('[data-hood="Leblon"]').click();
  await page.locator('[data-see]').click();
  assert.equal(await count(page), 2);
  await page.context().close();
});

step('Caixa gaps are said with a link, a city is not repeated, and a warning is said once', async () => {
  const page = await property(flat('caixa0000000', {
    neighbourhood: undefined, rounds: [{ n: 1, min: 500000 }], sale: 'venda_online', flags: ['direitos'], area_private: 80, market: market(60),
    sources: [{ name: 'Caixa', url: 'https://example.invalid/caixa' }],
  }));
  assert.equal((await page.locator('.lx-detail__title').innerText()).match(/Rio de Janeiro/g).length, 1);
  await openSections(page);
  assert.match(await section(page, 'auction').innerText(), /A lista da Caixa não informa ocupação nem data/);
  assert.equal(await page.locator('.lx-caixa a').getAttribute('href'), 'https://example.invalid/caixa');
  assert.equal((await page.locator('.lx-flags').innerText()).match(/direitos/g).length, 1);
  await page.context().close();
});

step('search, filters, listings without a value and saving a search', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  await page.locator('[data-q]').fill('niteroi');
  await page.waitForFunction(() => location.search.includes('q=niteroi'));
  assert.equal(await count(page), 1);
  await page.locator('[data-q]').press('Enter');
  await pick(page, 'tudo');
  await page.locator('[data-open="filters"]').click();
  await page.locator('[name="areaMin"]').fill('100');
  await page.waitForFunction(() => location.search.includes('amin=100'));
  await page.locator('[data-see]').click();
  assert.equal(await count(page), 3);
  assert.match(await page.locator('[data-badge]').innerText(), /Filtros · 1/);
  await page.locator('[data-missing="area"]').click();
  assert.equal(await count(page), 75);
  await page.locator('[data-save-search]').click();
  await page.locator('.lx-savesearch input').fill('Grandes');
  await page.locator('.lx-savesearch button').click();
  assert.equal(await page.locator('[data-preset-name]').innerText(), 'Grandes');
  await page.locator('[data-open="presets"]').click();
  assert.equal(await page.getByRole('button', { name: '★ Grandes' }).getAttribute('aria-pressed'), 'true');
  await page.context().close();
});

step('no results comes with a way out', async () => {
  const page = await visit({ url: `${PAGE}?t=casa&pmin=1000`, ready: '[data-empty] h2' });
  await page.locator('[data-hint]').first().click();
  await cards(page).first().waitFor();
  await page.context().close();
});

step('sorting and more results', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  await page.locator('[data-sort]').selectOption('preco');
  assert.match(await cards(page).first().innerText(), /R\$\s?90 mil/);
  for (let i = 0; i < 4; i += 1) {
    await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
    await page.waitForTimeout(150);
  }
  assert.equal(await cards(page).count(), 75);
  await page.context().close();
});

step('Back from a property returns to the same place in the list', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  await page.locator('[data-sort]').selectOption('preco');
  await page.evaluate(() => scrollTo(0, 1500));
  await page.waitForTimeout(100);
  const from = await page.evaluate(() => scrollY);
  await cards(page).nth(20).locator('a').evaluate((a) => a.click());
  await detail(page).waitFor();
  assert.equal(await page.evaluate(() => scrollY), 0);
  await page.goBack();
  await cards(page).first().waitFor();
  await page.waitForTimeout(100);
  assert.equal(await page.evaluate(() => scrollY), from);
  await cards(page).nth(20).locator('a').evaluate((a) => a.click());
  await detail(page).getByRole('button', { name: 'Voltar' }).click();
  await cards(page).first().waitFor();
  assert.match(page.url(), /ord=preco/);
  await page.context().close();
});

step('a property: safe links, text stays text, nothing empty is listed, settings apply at once', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  await row(page).locator('a').click();
  assert.equal(await page.locator('.lx-section').count(), 4);
  await openSections(page);
  assert.equal(await page.evaluate(() => window.pwned), undefined);
  assert.equal(await page.locator('.lx a[href^="javascript"]').count(), 0);
  assert.equal(await detail(page).locator('a[target="_blank"]:not([rel="noopener nofollow"])').count(), 0);
  const text = await detail(page).innerText();
  assert.match(text, /3\squartos · 2\sbanheiros · 1\svaga/);
  assert.match(text, /Ano de construção\s+1972\s*do prédio/i);
  assert.match(text, /4º pavimento[\s\S]*R\$\s2\.145 por mês/);
  assert.match(text, /matrícula/);
  assert.doesNotMatch(text, /não informad[oa](?! *:?.*(IPTU|Ocupação))\s*$/m, 'no line only to say there is nothing');
  assert.match(await page.locator('.lx-hero-photo').innerText(), /sem imagem/);
  assert.equal(await page.locator('.lx-photo__source').count(), 0); // a photo that fails leaves no label behind
  const max = async () => Number(await page.locator('[data-max]').getAttribute('data-max'));
  const before = await max();
  await detail(page).getByRole('button', { name: 'Mudar as configurações' }).click();
  assert.equal(await page.locator('[data-reno="2000"]').getAttribute('aria-pressed'), 'true');
  await page.locator('[data-reno="1000"]').click();
  assert.equal(await page.locator('[data-settings] [name="renovationPerM2"]').inputValue(), '1000');
  await page.goBack();
  await detail(page).waitFor();
  assert.ok((await max()) > before);
  assert.match(await page.locator('[data-reno-used]').innerText(), /simples, R\$\s1\.000 por m²/);
  assert.equal(await page.locator('[data-custom]').isVisible(), true);
  await page.locator('[data-custom]').click();
  await page.locator('[data-reset]').click();
  assert.equal(await page.locator('[data-custom]').isVisible(), false);
  await page.goBack();
  assert.equal(await max(), before);
  await page.context().close();
});

step('every setting shows its default, is kept, and moves the lists', async () => {
  const page = await visit({ ...HOME });
  await setting(page, 'renovationPerM2', '9000');
  assert.equal(await page.locator('[data-reno][aria-pressed="true"]').count(), 0);
  await go(page, 'hoje');
  assert.match(await page.locator('[data-hoje] h1').innerText(), /nenhum imóvel/);
  assert.equal(await page.locator('[data-custom]').isVisible(), true);
  await page.reload();
  await page.locator('[data-hoje] h1').waitFor();
  assert.match(await page.locator('[data-hoje] h1').innerText(), /nenhum imóvel/);
  await go(page, 'ajustes');
  assert.equal(await page.locator('[data-settings] .lx-field').count(), 13);
  assert.equal(await page.locator('[data-settings] .lx-field small').filter({ hasText: /^padrão \S/ }).count(), 13);
  assert.deepEqual(await page.locator('[data-reno]').evaluateAll((all) => all.map((b) => b.dataset.reno)), ['1000', '2000', '3000']);
  await page.context().close();
});

step('saving a property and the saved filter', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo#bbbbbbbbbbbb`, ready: '.lx-detail' });
  await detail(page).getByRole('button', { name: 'Salvar' }).click();
  assert.equal(await detail(page).getByRole('button', { name: 'Salvo' }).getAttribute('aria-pressed'), 'true');
  await page.goto(`${PAGE}?s=1`);
  await cards(page).first().waitFor();
  assert.equal(await count(page), 1);
  assert.equal(await cards(page).first().locator('.lx-star').count(), 1);
  await page.context().close();
});

step('language toggle and glossary', async () => {
  const page = await visit({ url: `${PAGE}?tela=ajustes`, ready: '[data-settings] input' });
  await page.locator('[data-lang="en"]').click();
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  assert.equal(await page.locator('[data-screen="ajustes"] h1').innerText(), 'Settings');
  await page.goto(`${PAGE}#aaaaaaaaaaaa`);
  await detail(page).waitFor();
  const word = page.locator('.lx-hero .lx-term').first();
  await word.click();
  assert.match(await page.locator('#lx-tip').innerText(), /Lance máximo/i);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#lx-tip').isVisible(), false);
  await word.blur();
  await word.focus();
  await page.locator('#lx-tip').waitFor();
  await page.reload();
  await detail(page).waitFor();
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  await page.context().close();
});

step('finished auctions move to the past view', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  assert.equal(await row(page, 'ffffffffffff').count(), 0);
  await page.locator('[data-open="filters"]').click();
  await page.locator('[data-view="past"]').click();
  await page.locator('[data-see]').click();
  await row(page, 'gggggggggggg').waitFor();
  assert.equal(await count(page), 2);
  await row(page, 'gggggggggggg').locator('a').click();
  assert.match(await page.locator('.lx-detail__line').innerText(), /encerrad/i);
  assert.equal(await page.locator('.lx-verdict, [data-max], .lx-section[data-section="return"]').count(), 0, 'no bid advice on what is over');
  assert.equal(await page.locator('.lx-hero__slider').isVisible(), false);
  await page.context().close();
});

step('a shared link opens its property, and one that is gone says so', async () => {
  const page = await visit({ url: `${PAGE}?p=terrenos#aaaaaaaaaaaa`, ready: '.lx-detail' });
  assert.match(await page.locator('.lx-detail h1').innerText(), /Leblon/);
  await detail(page).getByRole('button', { name: 'Voltar' }).click();
  await cards(page).first().waitFor();
  assert.equal(await count(page), 1);
  const gone = await visit({ url: `${PAGE}#zzzzzzzzzzzz`, ...HOME });
  await gone.locator('[data-toast]:not(:empty)').waitFor();
  await page.context().close();
  await gone.context().close();
});

step('no data file: a kind message and a retry', async () => {
  const page = await visit({ status: 404, ready: '[data-failure] button' });
  assert.match(await page.locator('[data-failure]').innerText(), /ainda não foram publicados/);
  for (const screen of ['hoje', 'explorar', 'resumo', 'ajustes']) {
    await go(page, screen);
    await healthy(page, `missing file, ${screen}`);
  }
  await page.context().close();
});

const amount = (text) => Number(text.replace(/[^\d,]/g, '').replace(',', '.'));
function one(extra = {}) { return flat('aaaaaaaaaaaa', { area_private: 140, market: market(60), occupancy: 'livre', ...extra }); }

step('a property says how it is sold in words, with its icon', async () => {
  for (const [extra, words] of [[{}, /Leilão extrajudicial · 10 jan, 11h/], [{ modality: 'judicial' }, /Leilão judicial/], [{ sale: 'venda_online', seller: 'Caixa', rounds: undefined }, /Venda Online/i]]) {
    const page = await property(one(extra));
    assert.match(await page.locator('.lx-detail__line').innerText(), words);
    assert.equal(await page.locator('.lx-detail__icon svg').count() >= 1, true);
    await unfold(page, 'type');
    assert.ok((await section(page, 'type').innerText()).length > 200);
    await page.context().close();
  }
});

step('a property says whose appraisal it is, and nothing when there is none', async () => {
  for (const [extra, words] of [[{}, /Avaliação do vendedor[\s\S]*R\$\s?3,0 mi[\s\S]*50% abaixo/], [{ modality: 'judicial' }, /Avaliação do processo/], [{ appraisal: 1000000 }, /50% acima/]]) {
    const page = await property(one(extra));
    assert.match(await page.locator('.lx-tiles').innerText(), words);
    await page.context().close();
  }
  const page = await property(one({ appraisal: undefined }));
  assert.doesNotMatch(await page.locator('.lx-tiles').innerText(), /Avaliação/);
  await page.context().close();
  const guess = await property(one({ market: market(3) }));
  assert.match(await guess.locator('.lx-tile--weak').innerText(), /≈[\s\S]*incerto/);
  await guess.context().close();
});

step('unknown occupancy: a listing that fits only if vacant is not green, and says the occupied maximum', async () => {
  const at = (price, extra) => property(one({ price, rounds: [{ n: 1, date: '2099-01-10 11:00', min: price }], ...extra }));
  const figure = async (page, name) => Number(await page.locator(`[data-${name}]`).getAttribute(`data-${name}`));
  const mark = (page) => page.locator('.lx-hero .lx-verdict').getAttribute('data-state');
  const cheap = await at(1000000, { occupancy: undefined });
  const [max, occupied] = [await figure(cheap, 'max'), await figure(cheap, 'occupied')];
  assert.ok(occupied > 1000000 && occupied < max);
  assert.equal(await mark(cheap), 'room', 'fits even if occupied');
  const between = Math.round((max + occupied) / 2);
  const unknown = await at(between, { occupancy: undefined });
  assert.equal(await mark(unknown), 'vacant');
  assert.match(await unknown.locator('.lx-hero').innerText(), /cabe se vazio[\s\S]*não diz se está ocupado\. Se estiver: até R\$/);
  await unfold(unknown, 'return');
  assert.match(await section(unknown, 'return').textContent(), /só se o imóvel estiver vazio/);
  const vacant = await at(between);
  assert.equal(await mark(vacant), 'room');
  assert.equal(await vacant.locator('[data-occupied]').count(), 0, 'stated vacant');
  assert.match(await unknown.locator('[data-check]').innerText(), /Confira antes[\s\S]*Se está ocupado/);
  assert.doesNotMatch(await vacant.locator('[data-check]').innerText(), /Se está ocupado/);
  const thin = await at(Math.round((await figure(vacant, 'max')) * 0.98));
  assert.equal(await mark(thin), 'tight', 'less room than the value is usually off by');
  const price = Math.round((await figure(vacant, 'max')) * 0.98);
  const home = await visit({ ...HOME, listings: [one({ price, rounds: [{ n: 1, date: '2099-01-10 11:00', min: price }] })] });
  assert.equal(await home.locator('[data-hoje] h1 .lx-if').count(), 1, 'no green count when nothing fits with room to spare');
  await home.context().close();
  const over = await at(max * 2);
  assert.equal(await over.locator('[data-check]').isVisible(), false, 'nothing to check on what does not fit');
  await Promise.all([thin, over].map((page) => page.context().close()));
  await Promise.all([cheap, unknown, vacant].map((page) => page.context().close()));
});

step('a direct sale in phases: today\'s price, the cheaper one to come, and a verdict for each', async () => {
  const sale = (over = {}) => one({ sale: 'venda_direta', occupancy: 'livre', price: 3900000, price_round: 1, rounds: [{ n: 1, date: '2099-01-07 08:00', min: 3900000 }, { n: 2, date: '2099-02-07 08:00', min: 1500000 }], ...over });
  const page = await property(sale());
  const hero = await page.locator('.lx-hero').innerText();
  assert.match(hero, /Preço hoje/i);
  assert.match(hero, /R\$\s3,90 mi/);
  assert.match(hero, /Cai para R\$\s1,50 mi depois de 7 jan, 8h\. Cabe na 2ª fase \(folga/);
  assert.equal(await page.locator('.lx-hero .lx-verdict').getAttribute('data-state'), 'over', 'judged by the price of today');
  assert.equal(await page.locator('[data-later]').getAttribute('data-later'), 'room');
  await openSections(page);
  const all = (await page.locator('.lx-rows').allTextContents()).join(' ');
  assert.match(all, /1ª fase.*até 07\/01\/2099.*2ª fase.*até 07\/02\/2099/s);
  await healthy(page, 'a sale in phases');
  await page.context().close();
  const tags = async (listing) => { const p = await property(listing); await openSections(p); const text = await p.locator('.lx-detail').innerText(); await p.context().close(); return text; };
  for (const more of [{}, { area_private: undefined }]) { // with an estimate and without one
    const text = await tags(sale({ flags: ['data_divergente'], ...more }));
    assert.equal(text.match(/datas das fases: confira no edital/g)?.length, 2, 'at the top and among the warnings of the return');
    assert.doesNotMatch(text, /vale a mais próxima/);
  }
  assert.match(await tags(one({ flags: ['data_divergente'] })), /vale a mais próxima/, 'an auction keeps its text');
  const soon = await property(sale({ rounds: [{ n: 1, start: '2099-01-02', date: '2099-01-07', min: 3900000 }, { n: 2, min: 1500000 }] }));
  assert.match(await soon.locator('.lx-hero').innerText(), /Abre em 2 jan\. Cai para R\$\s1,50 mi depois de 7 jan/);
  await soon.context().close();
  const home = await visit({ ...HOME, listings: [sale()] });
  assert.match(await home.locator('[data-hoje] h1').innerText(), /nenhum/, 'the later price does not count as fitting today');
  assert.match(await home.locator('[data-hoje] .lx-row__sub').first().innerText(), /cai para R\$\s1,5\smi depois de 7\sjan/);
  await healthy(home, 'a row of a sale in phases');
  await home.context().close();
});

step('a row without a price fits the narrowest phone', async () => {
  const page = await visit({ ...HOME, width: 320, url: `${PAGE}?tela=explorar&p=tudo`, ready: '[data-list] .lx-row', listings: [flat('nopricenopri', { price: undefined, rounds: undefined })] });
  assert.match(await page.locator('[data-list] .lx-row').innerText(), /ver no anúncio[\s\S]*sem estimativa/);
  await healthy(page, 'a row without a price at 320 px');
  await page.context().close();
});

step('a chip matches its own city only, and the namesake is still found by its full name', async () => {
  const page = await visit({ url: `${PAGE}?p=alto`, listings: [flat('flamengorio0', { neighbourhood: 'Flamengo' }), flat('flamengomar0', { neighbourhood: 'Flamengo', city: 'Maricá' })] });
  const ids = () => page.locator('[data-list] > li').evaluateAll((n) => n.map((e) => e.dataset.id));
  assert.deepEqual(await ids(), ['flamengorio0']);
  await page.locator('[data-q]').fill('flamengo');
  await page.locator('[data-suggest] button', { hasText: 'Flamengo, Maricá' }).click();
  await page.waitForFunction(() => document.querySelector('[data-list] > li')?.dataset.id === 'flamengomar0');
  assert.deepEqual(await ids(), ['flamengomar0']);
  await page.context().close();
});

step('legal warnings: in words, lower the maximum when they should, and a new one does not break the page', async () => {
  const read = async (flags) => {
    const page = await property(one({ flags }));
    const max = Number(await page.locator('[data-max]').getAttribute('data-max'));
    const tags = (await page.locator('.lx-tags').allInnerTexts()).join(' ');
    await page.context().close();
    return { max, tags };
  };
  const [plain, elsewhere, partSeized, appeal, clause, claim, update, unknown] = await Promise.all([[], ['outro_leilao'], ['penhora_parcial'], ['recurso_pendente'], ['inalienabilidade'], ['posse_disputada'], ['avaliacao_atualizada'], ['ainda_nao_existe']].map(read));
  for (const [found, words] of [[elsewhere, /Outra vara já levou/], [partSeized, /penhora atinge só uma parte/], [appeal, /recurso pendente/], [clause, /inalienabilidade/], [claim, /diz ter a posse/]]) {
    assert.match(found.tags, words);
    assert.ok(found.max < plain.max);
  }
  assert.match(update.tags, /lance mínimo pode mudar/);
  assert.equal(update.max, plain.max);
  assert.deepEqual(unknown, plain);
  const home = await visit({ ...HOME, listings: [one({ price: 2900000, rounds: undefined, flags: ['fracao', 'recurso_pendente'] })] });
  assert.equal(await home.locator('[data-hoje] [data-doubt]').innerText(), 'atenção: fração à venda, recurso pendente +1', 'the third is the weak estimate');
  await healthy(home, 'a row with warnings');
  await home.context().close();
});

step('one verdict a row, in words, and an uncertain one is never green', async () => {
  const ids = ['room00000000', 'near00000000', 'over00000000', 'weak00000000', 'none00000000', 'tight0000000'];
  const fits = await property(one({ rounds: undefined }));
  const max = Number(await fits.locator('[data-max]').getAttribute('data-max'));
  await fits.context().close();
  const listings = [one(), one({ price: Math.round(max * 1.05), rounds: undefined }), one({ price: 2900000, rounds: undefined }), one({ market: market(3) }), one({ market: undefined }), one({ price: Math.round(max * 0.96), rounds: undefined })]
    .map((l, i) => ({ ...l, id: ids[i] }));
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  await healthy(page, 'every verdict in a row');
  const expected = [['room', /^folga R\$\s?\d/, 'room'], ['near', /^R\$\s?[\d,.]+\s(mil|mi) acima$/, 'near'], ['over', /^R\$\s?[\d,.]+\s(mil|mi) acima$/, 'over'], ['room', /^incerto: folga/, 'weak'], ['none', /^sem estimativa$/, 'none'], ['tight', /^folga\scurta:\s+R\$\s?\d/, 'tight']];
  for (const [i, [state, words, look]] of expected.entries()) {
    const v = row(page, ids[i]).locator('.lx-verdict');
    assert.equal(await v.count(), 1);
    assert.equal(await v.getAttribute('data-state'), state);
    assert.match(await v.innerText(), words);
    assert.match(await v.getAttribute('class'), new RegExp(`lx-verdict--${look}$`));
  }
  await row(page, ids[4]).locator('a').click();
  assert.match(await page.locator('.lx-hero__none').innerText(), /não há como estimar/);
  assert.equal(await page.locator('.lx-hero__slider').isVisible(), false);
  await page.context().close();
});

step('the icon toggles filter, add up with other filters, and stay in step with the address', async () => {
  const listings = [one(), flat('bbbbbbbbbbbb', { modality: 'judicial' }), flat('cccccccccccc', { sale: 'venda_online', seller: 'Caixa', rounds: undefined, neighbourhood: 'Ipanema' })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const toggle = (value) => page.locator(`[data-toggle][data-value="${value}"]`);
  await page.locator('[data-open="filters"]').click();
  await toggle('judicial').click();
  assert.equal(await count(page), 1);
  await toggle('online').click();
  assert.equal(await count(page), 2);
  await toggle('caixa').click();
  assert.equal(await count(page), 1);
  assert.match(decodeURIComponent(page.url()), /como=judicial\|online&quem=caixa/);
  assert.equal(await toggle('caixa').getAttribute('aria-pressed'), 'true');
  await page.locator('[data-kinds], [name="kinds"][value="apartamento"]').first().check();
  await page.waitForFunction(() => location.search.includes('t=apartamento'));
  assert.equal(await toggle('caixa').getAttribute('aria-pressed'), 'true', 'the form keeps the toggles');
  await toggle('online').click();
  assert.equal(await count(page), 0);
  await page.context().close();
});

step('months until sale move the maximum bid while dragging, and take over from a search that fixes them', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo`, listings: [one()] });
  await row(page).locator('a').click();
  const max = async () => Number(await page.locator('[data-max]').getAttribute('data-max'));
  const before = await max();
  const slider = page.locator('.lx-hero__slider input');
  await slider.fill('48');
  await page.waitForFunction((old) => Number(document.querySelector('[data-max]').dataset.max) < old, before);
  assert.match(await page.locator('.lx-tiles').innerText(), /em 48 meses/);
  assert.match(await page.locator('.lx-hero__slider').innerText(), /48 meses/);
  assert.equal(await slider.evaluate((el) => el.isConnected), true, 'the slider is not redrawn under the finger');
  await page.goBack();
  await pick(page, 'retorno2');
  await page.locator('[data-open="filters"]').click();
  assert.equal(await page.locator('[data-hold]').inputValue(), '24');
  assert.match(await page.locator('[data-hold-note]').innerText(), /fixa 24 meses/);
  await page.locator('[data-hold]').fill('12');
  await page.waitForFunction(() => !/[?&](h=|p=retorno2)/.test(location.search));
  assert.equal(await page.locator('[data-hold-note]').isVisible(), false);
  assert.equal(await page.locator('[data-hold-out]').innerText(), '12 meses');
  await page.context().close();
});

step('the slider moved inside a property still holds after going back to a search that fixed the period', async () => {
  const page = await visit({ url: `${PAGE}?p=retorno2`, listings: [one()] });
  await row(page).locator('a').click();
  await page.locator('.lx-hero__slider input').fill('36');
  await page.waitForFunction(() => /em 36 meses/.test(document.querySelector('.lx-tiles').textContent));
  const inside = await page.locator('.lx-hero .lx-verdict').innerText();
  await page.reload();
  await detail(page).waitFor();
  assert.equal(await page.locator('.lx-hero__slider input').inputValue(), '36', 'also after a reload');
  await page.goBack();
  await row(page).waitFor();
  assert.equal(await row(page).locator('.lx-verdict').innerText(), inside);
  await row(page).locator('a').click();
  assert.equal(await page.locator('.lx-hero__slider input').inputValue(), '36');
  await page.context().close();
});

step('typed settings: English decimals, and a restore that is not undone by what was being typed', async () => {
  const page = await visit({ url: `${PAGE}?tela=ajustes`, ready: '[data-settings] input' });
  const stored = () => page.evaluate(() => JSON.parse(localStorage.getItem('leiloes.v2.premissas') ?? '{}'));
  await page.locator('[data-lang="en"]').click();
  await page.locator('[name="registry"]').fill('1.125');
  await page.waitForTimeout(400);
  assert.deepEqual(await stored(), { registry: 1.125 });
  await page.locator('[name="registry"]').fill('3');
  await page.locator('[data-reset]').click();
  await page.waitForTimeout(400);
  assert.deepEqual(await stored(), {});
  assert.ok(await page.getByRole('slider').getAttribute('aria-label'));
  await page.context().close();
});

step('the maximum bid can be redone by hand, line by line', async () => {
  const page = await property(one({ occupancy: undefined, price: 1234567, rounds: undefined }));
  const shown = Number(await page.locator('[data-max]').getAttribute('data-max'));
  await unfold(page, 'return');
  await page.locator('.lx-math > summary').click();
  const cell = async (name) => amount(await page.locator(`.lx-bd [data-row="${name}"] td`).innerText());
  const v = {};
  for (const name of ['market', 'selling', 'saleNet', 'hurdle', 'months', 'factor', 'present', 'debts', 'renovation', 'holding', 'left', 'divisor']) v[name] = await cell(name);
  assert.equal(v.saleNet, v.market - v.selling);
  assert.equal(v.factor, Number(((1 + v.hurdle / 100) ** v.months).toFixed(4)));
  assert.equal(v.present, Math.round(v.saleNet / v.factor));
  assert.equal(v.left, v.present - v.debts - v.renovation - v.holding);
  const result = amount(await page.locator('.lx-max__result strong').innerText());
  assert.equal(result, Math.round(v.left / v.divisor));
  assert.equal(result, shown);
  await healthy(page, 'breakdown');
  await page.context().close();
});

step('both dates are told apart: the price shown is the second one’s', async () => {
  const page = await property(one({ price: 900000, price_round: 2, rounds: [{ n: 1, date: '2099-01-10 11:00', min: 1500000 }, { n: 2, date: '2099-01-24 11:00', min: 900000 }] }));
  assert.match(await page.locator('.lx-hero').innerText(), /R\$\s?900 mil[\s\S]*Na 2ª data, 24 jan, 11h\. Na 1ª data, 10 jan, 11h: R\$\s?1,50 mi/);
  await page.context().close();
});

step('the matrícula: the button leads to it, and the number and cartório can be copied', async () => {
  const page = await property(one({ matricula: '1234', cartorio: '5º RGI', edital_url: 'https://example.invalid/edital.pdf' }));
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  assert.equal(await page.getByRole('link', { name: 'Abrir edital' }).getAttribute('href'), 'https://example.invalid/edital.pdf');
  // One tap opens the portal, with what it asks for already copied.
  await page.context().route('https://ridigital.org.br/**', (route) => route.fulfill({ contentType: 'text/html', body: 'portal' }));
  const [opened] = await Promise.all([page.waitForEvent('popup'), page.locator('[data-registry="portal"]').click()]);
  assert.match(opened.url(), /^https:\/\/ridigital\.org\.br\/VisualizarMatricula/);
  await opened.close();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), 'Matrícula 1234, 5º RGI, Rio de Janeiro');
  await section(page, 'auction').locator('summary').first().click();
  await page.getByRole('button', { name: 'Copiar Cartório' }).click();
  await page.locator('[data-toast]', { hasText: 'Copiado' }).waitFor();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), '5º RGI');
  await page.context().close();
});

step('ordering the matrícula: a button when the listing says which, otherwise what is missing and where to look', async () => {
  const docs = async (extra) => {
    const page = await property(one(extra));
    const missing = page.locator('[data-registry="missing"]');
    if (await missing.count()) await missing.click();
    else await section(page, 'auction').locator('summary').first().click();
    await section(page, 'auction').locator('[data-order]').first().waitFor();
    return section(page, 'auction');
  };
  const ready = await docs({ matricula: '1234', cartorio: '5º RGI' });
  assert.match(await ready.getByRole('link', { name: /Pedir matrícula/ }).getAttribute('href'), /^https:\/\/ridigital\.org\.br\/VisualizarMatricula/);
  const text = await ready.innerText();
  for (const part of [/cerca de R\$\s?52\./, /R\$\s?194/, /Preço de 2026, pode mudar em janeiro/, /ter conta lá/, /não é certidão/]) assert.match(text, part);
  assert.match(await (await docs({ matricula: '1234', cartorio: '7º RGI', city: 'Niterói' })).innerText(), /R\$\s?51 a R\$\s?52[\s\S]*R\$\s?189 a R\$\s?194/);
  const noNumber = await docs({ edital_url: 'https://example.invalid/edital.pdf', cartorio: '5º RGI' });
  assert.equal(await noNumber.getByRole('link', { name: /Pedir matrícula/ }).count(), 0);
  assert.match(await noNumber.innerText(), /não informa o número da matrícula\./);
  assert.equal(await noNumber.getByRole('link', { name: /edital/i }).count(), 1);
  const bare = await docs({});
  assert.match(await bare.innerText(), /nem o cartório/);
  assert.equal(await bare.getByRole('link', { name: /Procurar no anúncio/ }).getAttribute('href'), 'https://example.invalid/aaaaaaaaaaaa');
  await healthy(bare.page(), 'matrícula');
  await bare.page().context().close();
});

step('Fontes não lidas: every source that refuses us is named, with a safe link', async () => {
  const page = await visit({ url: `${PAGE}?tela=ajustes`, ready: '[data-settings] input' });
  const box = page.locator('[data-unread]');
  await box.locator('summary').click();
  const links = await box.locator('a').evaluateAll((all) => all.map((a) => [a.href, a.rel, a.target]));
  assert.ok(links.length > 30);
  for (const [href, rel, target] of links) assert.ok(/^https:\/\//.test(href) && rel.includes('noopener') && target === '_blank', href);
  assert.match(await box.innerText(), /não aceitam leitura automática/);
  await healthy(page, 'unread sources');
  await page.context().close();
});

step('the matrícula, free first: the copy, its age, the burdens the notice cites, and the paid order behind it', async () => {
  const day = (n) => new Date(Date.now() - 3 * 3600e3 - n * 864e5).toISOString().slice(0, 10);
  const docs = async (extra) => {
    const page = await property(one({ matricula: '1234', cartorio: '5º RGI', edital_url: 'https://example.invalid/edital.pdf', registry_url: 'https://example.invalid/m.pdf', ...extra }));
    await section(page, 'auction').locator('summary').first().click();
    await section(page, 'auction').locator('[data-order="free"]').waitFor();
    return { page, box: section(page, 'auction') };
  };
  const old = await docs({ registry_issued: day(90), registry_acts: [{ act: 'R-5', kind: 'hipoteca' }, { act: 'AV-16', kind: 'indisponibilidade' }, { act: '<b>', kind: 'penhora' }, { act: 'R-1', kind: 'constructor' }] });
  assert.equal(await old.page.locator('[data-registry="free"]').getAttribute('href'), 'https://example.invalid/m.pdf');
  assert.match(await old.box.locator('[data-order="free"]').innerText(), /grátis[\s\S]*publicada por quem vende\. Emitida em .*, há 90 dias\.[\s\S]*mais de 30 dias/);
  assert.match(await old.box.locator('[data-acts]').innerText(), /R-5 hipoteca · AV-16 indisponibilidade\s[\s\S]*não garante/);
  assert.equal(await old.box.locator('[data-order="ready"]').isVisible(), false);
  await old.box.getByText('Pedir uma atual (paga)').click();
  assert.equal(await old.box.locator('[data-order="ready"]').isVisible(), true);
  await healthy(old.page, 'free matrícula');
  await old.page.context().close();
  const fresh = await docs({ registry_url: 'https://example.invalid/edital.pdf#page=7', registry_issued: day(10) });
  assert.match(await fresh.box.locator('[data-order="free"]').innerText(), /anexada ao edital\. Emitida em .*, há 10 dias\./);
  assert.equal(await fresh.box.locator('[data-old]').count(), 0);
  await fresh.page.context().close();
  const undated = await docs({});
  assert.match(await undated.box.locator('[data-order="free"]').innerText(), /Não lemos a data/);
  await undated.page.context().close();
});

step('Resumo: what is new, what changed, what comes next, and the same as a message', async () => {
  const today = new Date(Date.now() - 3 * 3600e3).toISOString().slice(0, 10);
  const ago = (n) => new Date(Date.parse(today) - n * 864e5).toISOString().slice(0, 10);
  const soon = `${ago(-2)} 11:00`;
  const listings = [
    one({ id: 'new000000000', first_seen: today }), one({ id: 'week00000000', first_seen: ago(3) }),
    one({ id: 'drop00000000', first_seen: '2026-12-23' }), one({ id: 'soon00000000', first_seen: '2026-12-23', rounds: [{ n: 1, date: soon, min: 1500000 }] }),
  ];
  const changes = { since: '2026-12-23', changes: [{ id: 'drop00000000', date: today, kind: 'preco', from: 1800000, to: 1500000 }] };
  const page = await visit({ url: `${PAGE}?tela=resumo`, listings, changes, ready: '[data-part="best"] li' });
  const ids = (part) => page.locator(`[data-part="${part}"] li`).evaluateAll((all) => all.map((li) => li.dataset.id));
  const recent = today > '2026-12-26'; // the data starts on 2026-12-23
  if (recent) assert.deepEqual(await ids('new'), ['new000000000']);
  assert.deepEqual(await ids('next'), ['soon00000000']);
  await page.locator('[data-part="changes"] li').waitFor();
  assert.match(await page.locator('[data-part="changes"]').innerText(), /caiu de R\$\s?1,8 mi para R\$\s?1,5 mi/);
  await page.locator('[data-period="semana"]').click();
  if (recent) assert.deepEqual((await ids('new')).sort(), ['new000000000', 'week00000000']);
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.locator('[data-copy-recap]').click();
  await page.locator('[data-toast]', { hasText: 'Copiado' }).waitFor();
  const message = await page.evaluate(() => navigator.clipboard.readText());
  assert.match(message, /^\*Leilões no Rio, semana até/);
  assert.match(message, /\/tools\/leiloes\/#soon00000000/);
  assert.doesNotMatch(message, /undefined|NaN|null|\{/);
  await page.context().close();
});

step('on a phone the deals are in sight, the tabs stay put, and nothing hides behind them', async () => {
  const listings = Array.from({ length: 8 }, (_, i) => ({ ...one(), id: `home0000000${i}` }));
  const page = await visit({ listings, ...HOME });
  const first = await page.locator('[data-hoje] .lx-row').first().boundingBox();
  assert.ok(first.y + first.height <= 844 - 64, `first deal ends at ${first.y + first.height}`);
  await go(page, 'explorar');
  await cards(page).first().waitFor();
  const top = await cards(page).first().boundingBox();
  assert.ok(top.y <= 320, `first row at ${top.y}`);
  assert.equal(await page.locator('.lx-pill').count(), 0, 'a ready-made search does not repeat itself in pills');
  await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
  await page.waitForTimeout(100);
  const [last, tabs] = [await page.locator('.site-footer').boundingBox(), await page.locator('.lx-tabs').boundingBox()];
  assert.ok(Math.abs(tabs.y + tabs.height - 844) < 1);
  assert.ok(last.y + last.height <= 844 + 1 && last.height > 64, 'the footer can be read');
  const from = await page.locator('.lx-pictures-from').boundingBox();
  assert.ok(from.y + from.height <= tabs.y, 'the credit of the pictures can be read');
  await cards(page).first().locator('a').first().click();
  await page.locator('.lx-hero-photo').waitFor();
  assert.ok(!(await page.locator('.lx-pictures-from').isVisible()), 'a property has its own credits, and no line under its fixed bar');
  assert.equal(await page.locator('.skip-link').evaluate((el) => el.getBoundingClientRect().bottom < 0), true, 'the skip link waits for the keyboard');
  await page.context().close();
});

const at = (precision = 'numero', source = 'cadastro') => ({ geo: { lat: -22.984, lon: -43.223, precision, source } });
const broken = ['https://example.invalid/a.jpg', 'https://example.invalid/b.jpg'];

step('when every photo fails the address is shown from above, credited, and Esri stands in for the city', async () => {
  for (const [down, host, credit] of [[[], CITY, /Imagem: Prefeitura do Rio \/ IPP, 2025/], [[CITY], ESRI, /Imagem: Esri, Vantor, Earthstar Geographics e comunidade GIS/]]) {
    for (const width of [320, 1440]) {
      const listings = [one({ photos: broken, ...at('numero', 'nominatim') })];
      const page = await visit({ width, url: `${PAGE}?p=tudo`, listings, down });
      const thumb = row(page).locator('.lx-thumb');
      await thumb.locator(`img[src*="${host}"].is-in`).waitFor();
      assert.equal(await thumb.locator('.lx-photo__source').innerText(), 'aérea');
      assert.ok(await thumb.locator('.lx-photo__source').evaluate((el) => parseFloat(getComputedStyle(el).fontSize)) >= 9);
      assert.equal(await thumb.locator('.lx-ring').count(), 1);
      assert.equal(await thumb.locator('.lx-photo__source').evaluate((el) => el.scrollWidth <= el.clientWidth), true, 'the label is whole');
      await row(page).locator('a').click();
      const hero = page.locator('.lx-hero-photo');
      await hero.locator(`img[src*="${host}"].is-in`).waitFor();
      assert.equal(await hero.locator('.lx-photo__source').innerText(), 'vista aérea');
      assert.equal(await hero.locator('img').count(), 1);
      assert.equal(await hero.locator('.lx-ring').count(), 1);
      const written = await page.locator('.lx-credit').innerText();
      assert.match(written, credit);
      assert.match(written, /Vista aérea do endereço/);
      assert.match(written, /Posição: © OpenStreetMap contributors/);
      await healthy(page, `aerial ${width}`);
      await page.context().close();
    }
  }
  const near = await property(one(at('proximo')));
  await near.locator('.lx-hero-photo img.is-in').waitFor();
  assert.equal(await near.locator('.lx-ring').count(), 0, 'no door is marked when the position is approximate');
  assert.match(await near.locator('.lx-credit').innerText(), /posição é aproximada/);
  await near.context().close();
});

step('no photo and no aerial view: a pin and the place, never a grey box', async () => {
  for (const [extra, down] of [[{}, []], [at('bairro'), []], [at(), [CITY, ESRI]]]) {
    const listings = [one({ photos: broken, address: 'Rua Um, 10', ...extra })];
    const page = await visit({ url: `${PAGE}?p=tudo`, listings, down });
    const thumb = row(page).locator('.lx-thumb');
    await row(page).locator('.lx-thumb--pin svg').waitFor();
    assert.equal((await thumb.innerText()).trim(), 'Leblon');
    assert.equal(await thumb.locator('img, .lx-photo__source').count(), 0);
    await row(page).locator('a').click();
    const none = page.locator('.lx-hero-photo__none');
    await none.locator('svg').waitFor();
    assert.match(await none.innerText(), /Ainda sem imagem deste imóvel[\s\S]*ver no mapa/);
    assert.equal(await page.locator('.lx-credit').isVisible(), false);
    await healthy(page, 'pin');
    await page.context().close();
  }
});

step('Street View from the door, marked when approximate, and the map search without a position', async () => {
  for (const [precision, approximate] of [['numero', false], ['proximo', true], ['rua', true]]) {
    const page = await property(one({ address: 'Rua Um, 10', ...at(precision) }));
    const button = page.getByRole('link', { name: 'Ver no Street View' });
    assert.equal(await button.getAttribute('href'), 'https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=-22.984,-43.223');
    assert.equal(await page.locator('.lx-street', { hasText: 'posição aproximada' }).count(), approximate ? 1 : 0);
    await healthy(page, `street view ${precision}`);
    await page.context().close();
  }
  for (const extra of [{}, at('bairro')]) {
    const page = await property(one({ address: 'Rua Um, 10', ...extra }));
    assert.equal(await page.getByRole('link', { name: 'Ver no Street View' }).count(), 0);
    await unfold(page, 'property');
    assert.match(await section(page, 'property').getByRole('link', { name: 'ver no mapa' }).getAttribute('href'), /maps\/search/);
    await page.context().close();
  }
});

step('a stage the page does not know is only a photo, and a street photo is credited', async () => {
  for (const [stage, label, credit] of [['ainda_nao_existe', 'foto', ''], ['predio', 'prédio', ''], ['rua', 'rua', 'Foto da rua: Mapillary, CC BY-SA 4.0, reduzida']]) {
    const url = 'https://fotos.invalid/mapillary-987.jpg';
    const page = await visit({ url: `${PAGE}?p=tudo`, listings: [one({ photos: [url], photo_sources: { [url]: stage } })] });
    await row(page).locator('.lx-photo__source').waitFor();
    assert.equal(await row(page).locator('.lx-photo__source').innerText(), label);
    await row(page).locator('a').click();
    assert.equal(await page.locator('.lx-hero-photo .lx-photo__source').innerText(), label);
    await page.locator('.lx-hero-photo img.is-in').waitFor();
    assert.equal((await page.locator('.lx-credit').textContent()), credit);
    if (credit) {
      assert.deepEqual(await page.locator('.lx-credit a[target="_blank"][rel="noopener nofollow"]').evaluateAll((all) => all.map((a) => a.href)),
        ['https://www.mapillary.com/app/?pKey=987', 'https://creativecommons.org/licenses/by-sa/4.0/']);
    }
    await page.context().close();
  }
});

step('when Esri has nothing that fine, a wider view is the last try', async () => {
  const page = await property(one({ city: 'Niterói', ...at('numero') }), {
    prepare: (p) => p.route(`https://${ESRI}/**`, (route) => (route.request().url().includes('size=400,250') ? route.fulfill({ status: 500 }) : route.fallback())),
  });
  await page.locator('.lx-hero-photo img[src*="size=640,400"].is-in').waitFor();
  assert.equal(await page.locator('.lx-hero-photo .lx-ring').count(), 1);
  assert.match(await page.locator('.lx-credit').innerText(), /Imagem: Esri/);
  await page.context().close();
});

step('a picture that fails late leaves the reader on the one in view', async () => {
  const photos = ['a', 'b', 'c'].map((name) => `https://late.invalid/${name}.jpg`);
  for (const [view, seen] of [[2, 'c'], [1, 'c']]) {
    let held;
    const page = await property(one({ photos }), {
      prepare: (p) => p.route('https://late.invalid/**', (route) => { if (route.request().url().endsWith('b.jpg')) held = route; else return route.fulfill(STUB); }),
    });
    const strip = page.locator('.lx-swipe');
    await strip.evaluate((el, i) => { el.scrollLeft = i * el.clientWidth; }, view);
    await strip.locator('a').nth(view).focus();
    while (!held) await page.waitForTimeout(50);
    await held.abort();
    await page.waitForFunction(() => document.querySelectorAll('.lx-swipe > a').length === 2);
    await page.waitForTimeout(200);
    const now = await strip.evaluate((el) => {
      const slide = el.children[Math.round(el.scrollLeft / el.clientWidth)];
      return { seen: slide.getAttribute('href').slice(-5, -4), focused: document.activeElement === slide };
    });
    assert.deepEqual(now, { seen, focused: true }, `in view: ${view}`);
    await strip.locator('img.is-in').nth(1).waitFor();
    assert.deepEqual(await strip.locator('.lx-photo__source').allInnerTexts(), ['1 de 2 · anúncio', '2 de 2 · anúncio']);
    await page.context().close();
  }
});

step('a picture that never answers: no pin and no label while waiting, and the next aerial view after 12 s', async () => {
  const listings = Array.from({ length: 30 }, (_, i) => ({ ...one(at()), id: `hung000000${String(i).padStart(2, '0')}` }));
  const page = await visit({
    url: `${PAGE}?p=tudo`, listings,
    prepare: async (p) => {
      // Counts the 12 s clocks that are running.
      await p.addInitScript(() => {
        const [set, clear] = [window.setTimeout.bind(window), window.clearTimeout.bind(window)];
        window.clocks = new Set();
        window.setTimeout = (run, ms, ...rest) => {
          const id = set((...args) => { window.clocks.delete(id); run(...args); }, ms, ...rest);
          if (ms === 12000) window.clocks.add(id);
          return id;
        };
        window.clearTimeout = (id) => { window.clocks.delete(id); clear(id); };
      });
      await p.route(`https://${CITY}/**`, () => {});
    },
  });
  const first = cards(page).first().locator('.lx-thumb');
  const last = cards(page).last().locator('.lx-thumb');
  await first.locator('.lx-wait').waitFor();
  assert.equal(await first.locator('.lx-pin, .lx-photo__source, .lx-ring').count(), 0);
  await first.locator(`img[src*="${ESRI}"].is-in`).waitFor({ timeout: 20000 });
  assert.equal(await first.locator('.lx-photo__source').innerText(), 'aérea');
  assert.equal(await first.locator('.lx-pin, .lx-wait').count(), 0);
  assert.match(await last.locator('img').getAttribute('src'), new RegExp(CITY), 'off screen, the clock has not started');
  await cards(page).nth(10).locator('a').click();
  const hero = page.locator('.lx-hero-photo');
  await hero.locator('.lx-wait').waitFor();
  assert.equal(await hero.locator('.lx-photo__source').isVisible(), false);
  await page.waitForFunction(() => window.clocks.size === 1); // the hero's: the hidden list's have stopped
  await page.goBack();
  await cards(page).first().waitFor();
  await go(page, 'ajustes');
  await page.waitForFunction(() => window.clocks.size === 0);
  await page.context().close();
});

step('a photo on its way is not a missing one; another stands in for a slow one, which takes over when it arrives', async () => {
  const held = [];
  const photos = Array.from({ length: 6 }, (_, i) => `https://fotos.invalid/${i}.jpg`);
  const page = await visit({
    ...HOME, listings: [flat('aaaaaaaaaaaa', { ...at(), area_private: 140, market: market(60), photos })],
    prepare: async (p) => {
      await p.addInitScript(() => {
        const set = window.setTimeout.bind(window);
        window.setTimeout = (run, ms, ...rest) => set(run, ms === 12000 ? 800 : ms, ...rest);
      });
      await p.route('https://fotos.invalid/**', (route) => { held.push(route); });
    },
  });
  const thumb = page.locator('[data-hoje] .lx-thumb').first();
  await thumb.locator(`img[src*="${CITY}"].is-in`).waitFor();
  assert.equal(await thumb.locator('.lx-wait').count(), 1, 'the photo is still waited for');
  assert.equal(await thumb.locator('.lx-pin').count(), 0);
  for (let tries = 0; held.length < 2; tries += 1) {
    assert.ok(tries < 160, 'the next photo was never asked for');
    await page.waitForTimeout(50);
  }
  await Promise.all(held.splice(0).map((route) => route.fulfill(STUB)));
  await thumb.locator('img[src*="fotos.invalid/0"].is-in').waitFor();
  assert.deepEqual(await thumb.locator('.lx-photo__source').allInnerTexts(), ['anúncio', 'aérea']);
  assert.equal(await thumb.locator('img').count(), 2);
  assert.equal(await thumb.locator('.lx-wait').count(), 0);
  await page.context().close();
});

/** Every request for a photo waits in `held`, by the photo's name, and the 12 s clocks run 15 times faster. */
const slowPhotos = (held, aerials) => async (p) => {
  await p.addInitScript(() => {
    const set = window.setTimeout.bind(window);
    window.setTimeout = (run, ms, ...rest) => set(run, ms === 12000 ? 800 : ms, ...rest);
  });
  await p.route('https://fotos.invalid/**', (route) => { held.set(route.request().url().at(-5), route); });
  if (aerials) await p.route(`https://${CITY}/**`, (route) => { aerials.push(route); });
};
const until = async (held, name) => {
  for (let tries = 0; !held.has(name); tries += 1) {
    assert.ok(tries < 400, `photo ${name} was never asked for`);
    await new Promise((done) => setTimeout(done, 20));
  }
  return held.get(name);
};

step('a slide that never answers keeps its place, says its count, and is never stood in for by another picture', async () => {
  const held = new Map();
  const page = await property(one({ ...at(), photos: ['https://fotos.invalid/a.jpg', 'https://fotos.invalid/b.jpg', 'https://fotos.invalid/c.jpg'] }), { waitUntil: 'domcontentloaded', prepare: slowPhotos(held) });
  const slides = page.locator('.lx-swipe > a');
  await (await until(held, 'a')).fulfill(STUB);
  await slides.nth(0).locator('> img.is-in').waitFor();
  assert.equal(await slides.count(), 4);
  await page.locator('.lx-swipe').evaluate((strip) => { strip.scrollLeft = strip.clientWidth; });
  await slides.nth(1).locator('.lx-photo__source').waitFor();
  assert.equal(await slides.nth(1).locator('.lx-photo__source').innerText(), '2 de 4 · anúncio');
  assert.equal(await slides.nth(1).locator('img').count(), 1);
  await (await until(held, 'b')).abort(); // it fails after all
  await page.waitForFunction(() => document.querySelectorAll('.lx-swipe > a').length === 3);
  await (await until(held, 'c')).fulfill(STUB);
  await slides.nth(1).locator('> img.is-in').waitFor();
  assert.equal(await slides.nth(1).locator('.lx-photo__source').innerText(), '2 de 3 · anúncio');
  assert.equal(await page.locator(`.lx-swipe img[src*="${CITY}"]`).count(), 1, 'the aerial view once');
  await page.context().close();
});

step('a stand-in that arrives after the photo it stood in for is dropped', async () => {
  const held = new Map();
  const page = await visit({ url: `${PAGE}?p=tudo`, waitUntil: 'domcontentloaded', listings: [one({ photos: ['a', 'b', 'c'].map((n) => `https://fotos.invalid/${n}.jpg`) })], prepare: slowPhotos(held) });
  const thumb = cards(page).first().locator('.lx-thumb');
  await (await until(held, 'b')).fulfill(STUB);
  const [a, c] = [await until(held, 'a'), await until(held, 'c')];
  await a.fulfill(STUB);
  await thumb.locator('img[src$="a.jpg"].is-in').waitFor();
  await c.fulfill(STUB);
  await page.waitForTimeout(300);
  assert.deepEqual(await thumb.locator('img').evaluateAll((all) => all.map((img) => img.src.slice(-5))), ['a.jpg', 'b.jpg']);
  assert.equal(await thumb.locator('.lx-photo__source').count(), 2);
  await page.context().close();
});

step('when the first photo hangs and the aerial views fail, the next photo is shown', async () => {
  const held = new Map();
  const page = await visit({ url: `${PAGE}?p=tudo`, down: [CITY, ESRI], waitUntil: 'domcontentloaded', listings: [one({ ...at(), photos: ['https://fotos.invalid/a.jpg', 'https://fotos.invalid/b.jpg'] })], prepare: slowPhotos(held) });
  const thumb = cards(page).first().locator('.lx-thumb');
  await (await until(held, 'b')).fulfill(STUB);
  await thumb.locator('img[src$="b.jpg"].is-in').waitFor();
  assert.equal(await thumb.locator('.lx-pin').count(), 0);
  await (await until(held, 'a')).fulfill(STUB);
  await thumb.locator('img[src$="a.jpg"].is-in').waitFor();
  assert.equal(await thumb.locator('img.is-in').count(), 2);
  await page.context().close();
});

step('with no aerial view, a slow photo is waited for beside the next one, and the pin comes only when all fail', async () => {
  for (const [first, last] of [['abort', 'abort'], ['fulfill', 'abort'], ['abort', 'fulfill']]) {
    const held = new Map();
    const page = await visit({ url: `${PAGE}?p=tudo`, listings: [{ ...one({ photos: ['https://fotos.invalid/a.jpg', 'https://fotos.invalid/b.jpg'] }), geo: undefined }], prepare: slowPhotos(held) });
    const thumb = cards(page).first().locator('.lx-thumb');
    const [a, b] = [await until(held, 'a'), await until(held, 'b')]; // b is asked while a is on its way
    await page.waitForTimeout(1500);
    assert.equal(await thumb.locator('.lx-pin').count(), 0);
    await b[last](last === 'fulfill' ? STUB : undefined);
    if (last === 'abort') {
      await page.waitForTimeout(200);
      assert.equal(await thumb.locator('.lx-pin').count(), 0, 'the first may still arrive');
    }
    await a[first](first === 'fulfill' ? STUB : undefined);
    if (first === last) await thumb.locator('.lx-pin').waitFor();
    else {
      await thumb.locator('img.is-in').waitFor();
      await page.waitForTimeout(200);
      assert.deepEqual(await thumb.locator('.lx-photo__source').allInnerTexts(), ['anúncio']);
      assert.equal(await thumb.locator('.lx-pin').count(), 0);
    }
    await page.context().close();
  }
});

const AD = 'https://fotos.invalid/ad.jpg';
const STREET = 'https://fotos.invalid/mapillary-5.jpg';
const fromStreet = (stage = 'rua', date = '2023-05') => ({ photo_sources: { [STREET]: stage }, photo_dates: { [STREET]: date } });
/** Every label of the card, and how its pictures sit. */
const twoUp = (thumb) => thumb.evaluate((box) => ({
  labels: [...box.querySelectorAll('.lx-photo__source')].map((el) => el.textContent),
  whole: [...box.querySelectorAll('.lx-photo__source')].every((el) => el.scrollWidth <= el.clientWidth),
  widths: [...box.children].map((el) => Math.round(el.getBoundingClientRect().width)),
  tops: new Set([...box.children].map((el) => el.getBoundingClientRect().top)).size,
  box: Math.round(box.getBoundingClientRect().width),
}));

step('the card shows the ad and the street side by side, whole at 390 and 320 px, and nothing moves as they arrive', async () => {
  for (const width of [320, 390, 1440]) {
    const held = [];
    const page = await visit({
      width, url: `${PAGE}?p=tudo`, waitUntil: 'domcontentloaded', listings: [one({ photos: [AD, STREET], ...at(), ...fromStreet('rua_proxima') })],
      prepare: (p) => p.route('https://fotos.invalid/**', (route) => { held.push(route); }),
    });
    const thumb = row(page).locator('.lx-thumb');
    await thumb.locator('.lx-wait').first().waitFor();
    const before = await row(page).boundingBox();
    while (held.length < 2) await page.waitForTimeout(50);
    await Promise.all(held.map((route) => route.fulfill(STUB)));
    await thumb.locator('img.is-in').nth(1).waitFor();
    assert.deepEqual(await row(page).boundingBox(), before, 'no layout shift');
    const seen = await twoUp(thumb);
    assert.deepEqual(seen.labels, ['anúncio', 'rua próx. · mai 2023'], `${width}`);
    assert.ok(seen.whole, `labels whole at ${width}`);
    assert.equal(seen.tops, 1);
    assert.ok(seen.widths.length === 2 && seen.widths.every((w) => w >= 110), `${width}: ${seen.widths}`);
    assert.equal(await thumb.locator('.lx-ring').count(), 0, 'the aerial view is not on this card');
    await healthy(page, `two-up ${width}`);
    await page.context().close();
  }
});

step('with no ad photo, street and aerial view; on the property the aerial view comes last, each with its source', async () => {
  for (const [stage, short, long] of [['rua', 'rua', 'rua'], ['rua_proxima', 'rua próx.', 'Rua (próximo)']]) {
    const listings = [one({ photos: [STREET], ...at(), ...fromStreet(stage) })];
    const page = await visit({ width: 320, url: `${PAGE}?p=tudo`, listings });
    const thumb = row(page).locator('.lx-thumb');
    await thumb.locator('img.is-in').nth(1).waitFor();
    const seen = await twoUp(thumb);
    assert.deepEqual(seen.labels, [`${short} · mai 2023`, 'aérea']);
    assert.ok(seen.whole);
    assert.equal(await thumb.locator('.lx-ring').count(), 1);
    await row(page).locator('a').click();
    await page.locator('.lx-swipe > a').first().locator('> img.is-in').waitFor();
    assert.deepEqual(await page.locator('.lx-swipe .lx-photo__source').allTextContents().then((all) => all[0]), `1 de 2 · ${long} · mai 2023`);
    await page.locator('.lx-swipe').evaluate((strip) => { strip.scrollLeft = strip.clientWidth; });
    await page.locator('.lx-swipe > a').nth(1).locator('> img.is-in').waitFor();
    assert.equal(await page.locator('.lx-swipe .lx-photo__source').nth(1).innerText(), '2 de 2 · vista aérea');
    const written = await page.locator('.lx-credit').innerText();
    assert.match(written, /Vista aérea do endereço[\s\S]*Imagem: Prefeitura do Rio[\s\S]*Foto da rua, mai 2023: Mapillary, CC BY-SA 4\.0/);
    assert.equal(/pode não mostrar este imóvel/.test(written), stage === 'rua_proxima');
    assert.equal(await page.getByRole('link', { name: 'Ver no Street View' }).count(), 1);
    await healthy(page, `street and aerial ${stage}`);
    await page.context().close();
  }
});

step('every picture is on the property screen; an example one gives way on the card, and a date that is not a month is left out', async () => {
  const listings = [one({ photos: [AD, STREET], photos_illustrative: [AD], ...at(), ...fromStreet('rua', '2023-05-01') })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const thumb = row(page).locator('.lx-thumb');
  await thumb.locator('img.is-in').nth(1).waitFor();
  assert.deepEqual((await twoUp(thumb)).labels, ['rua', 'aérea']);
  await row(page).locator('a').click();
  await page.locator('.lx-swipe > a > img.is-in').first().waitFor();
  assert.equal(await page.locator('.lx-swipe > a').count(), 3);
  assert.deepEqual(await page.locator('.lx-swipe > a').evaluateAll((all) => all.map((a) => new URL(a.href).hostname)), ['fotos.invalid', 'fotos.invalid', CITY]);
  await page.context().close();
});

step('one possible picture fills the whole card', async () => {
  for (const [extra, label] of [[{ photos: [AD] }, 'anúncio'], [{ ...at() }, 'aérea'], [{ photos: broken.slice(0, 1), ...at('bairro') }, null], [{ photos: [AD, 'https://example.invalid/b.jpg'] }, 'anúncio']]) {
    const page = await visit({ url: `${PAGE}?p=tudo`, listings: [one(extra)] });
    const thumb = row(page).locator('.lx-thumb');
    if (!label) await row(page).locator('.lx-thumb--pin').waitFor();
    else {
      await thumb.locator('img.is-in').waitFor();
      await page.waitForFunction(() => document.querySelectorAll('.lx-thumb__cell').length === 1);
      const seen = await twoUp(thumb);
      assert.deepEqual(seen.labels, [label]);
      assert.deepEqual(seen.widths, [seen.box]);
    }
    await healthy(page, 'one picture');
    await page.context().close();
  }
});

await Promise.all(Array.from({ length: 5 }, work));
await browser.close();
server.close();
if (problems.length) {
  console.error(`\n${problems.join('\n\n')}`);
  process.exit(1);
}
console.log('\nall checks passed');
