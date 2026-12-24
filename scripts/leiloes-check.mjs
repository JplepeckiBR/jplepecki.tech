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
    address: '<img src=x onerror="window.pwned=1">', edital_url: 'javascript:alert(1)', registry_url: 'https://example.invalid/m.pdf',
    photos: ['https://example.invalid/broken.jpg'], origin: { area_private: 'matricula' },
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

const browser = await chromium.launch();
const problems = [];

async function visit({ width = 390, url = PAGE, status = 200, ready = '.lx-card', listings = open } = {}) {
  const context = await browser.newContext({ viewport: { width, height: 844 }, hasTouch: width < 700 });
  const page = await context.newPage();
  page.on('pageerror', (error) => problems.push(error.message));
  await page.route('**/data/leiloes/*.json', (route) => route.fulfill(status !== 200 ? { status } : {
    contentType: 'application/json',
    body: data(route.request().url().includes('passados') ? [flat('gggggggggggg', { rounds: [{ n: 1, date: '2020-05-05', min: 1500000 }] })] : listings),
  }));
  await page.route('https://example.invalid/**', (route) => route.abort());
  await page.goto(url);
  await page.locator(ready).first().waitFor();
  return page;
}

const cards = (page) => page.locator('[data-list] > .lx-card');
const count = async (page) => Number((await page.locator('[data-count] strong').innerText()).match(/[\d.,]+/)[0].replace(/[.,]/g, ''));

async function openSections(card) {
  for (const name of ['property', 'auction', 'return', 'risks', 'docs', 'sources']) {
    const section = card.locator(`.lx-section[data-section="${name}"]`);
    if ((await section.getAttribute('open')) === null) await section.locator('> summary').click();
  }
}

async function healthy(page, label) {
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

async function step(name, run) {
  try {
    await run();
    console.log(`ok   ${name}`);
  } catch (error) {
    problems.push(`${name}: ${error.message}`);
    console.log(`FAIL ${name}`);
  }
}

for (const width of [320, 390, 768, 1440]) {
  await step(`fits at ${width}px, closed, open and in both languages`, async () => {
    const page = await visit({ width, url: `${PAGE}?p=tudo` });
    await healthy(page, 'list');
    const first = page.locator('.lx-card[data-id="aaaaaaaaaaaa"]');
    await first.locator('.lx-actions button').first().click();
    await openSections(first);
    await healthy(page, 'open card');
    for (const name of ['filters', 'settings', 'glossary', 'legend']) {
      await page.locator(`[data-open="${name}"]`).click();
      await healthy(page, name);
      await page.keyboard.press('Escape');
    }
    await page.locator('[data-lang="en"]').click();
    await healthy(page, 'english');
    await page.context().close();
  });
}

await step('the default view is a preset, and everything else is one tap away', async () => {
  const page = await visit();
  assert.equal(await page.locator('[data-preset="alto"]').getAttribute('aria-pressed'), 'true');
  await page.locator('[data-preset="top"]').click();
  assert.equal(await page.locator('[data-sort]').inputValue(), 'ajustado');
  await page.locator('[data-preset="alto"]').click();
  assert.equal(await page.locator('[data-preset="alto"]').getAttribute('aria-pressed'), 'true');
  assert.equal(await count(page), 3, 'no minimum price: the cheap flat is in');
  assert.equal(await page.locator('[data-sort]').inputValue(), 'preco_desc');
  assert.equal(await cards(page).last().getAttribute('data-id'), 'cccccccccccc', 'dearest first');
  assert.equal(await page.locator('[data-all]').innerText(), 'Ver todos os 75 imóveis do estado');
  await page.locator('[data-all]').click();
  assert.equal(await count(page), 75);
  assert.equal(await cards(page).count() >= 30, true);
  await page.context().close();
});

await step('presets, neighbourhood chips and the address bar', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  await page.locator('[data-preset="terrenos"]').click();
  assert.equal(await count(page), 1);
  assert.match(page.url(), /\?p=terrenos$/);
  await page.locator('[data-preset="luxo"]').click();
  assert.equal(await count(page), 1);
  await page.locator('[data-preset="tudo"]').click();
  await page.locator('[data-hood="Ipanema"]').click();
  assert.equal(await count(page), 1);
  await page.locator('[data-hood="Recreio"]').click();
  assert.equal(await count(page), 2);
  const shared = await visit({ url: page.url() });
  assert.equal(await count(shared), 2);
  await page.goto(PAGE);
  await cards(page).first().waitFor();
  assert.equal(await count(page), 2, 'the last search is remembered');
  await page.context().close();
  await shared.context().close();
});

await step('links made before "how it is sold" still filter', async () => {
  const page = await visit({ url: `${PAGE}?v=venda_direta` });
  assert.equal(await count(page), 1);
  await page.locator('[data-open="filters"]').click();
  assert.equal(await page.locator('[name="hows"][value="direta"]').isChecked(), true);
  await page.context().close();
});

await step('return presets leave low confidence out and say so', async () => {
  const page = await visit({ url: `${PAGE}?p=retorno2` });
  assert.equal(await count(page), 1);
  await page.locator('[data-missing="baixa"]').click();
  assert.equal(await count(page), 2);
  await page.context().close();
});

await step('the flip search leaves out the occupied and keeps those that do not say, with a warning', async () => {
  const listings = [['free00000000', 'livre'], ['silent000000', undefined], ['taken0000000', 'ocupado']]
    .map(([id, occupancy]) => flat(id, { occupancy, area_private: 140, market: market(60) }));
  const page = await visit({ url: `${PAGE}?p=flip`, listings });
  assert.equal(await count(page), 2);
  assert.equal(await page.locator('.lx-card[data-id="taken0000000"]').count(), 0);
  assert.match(await page.locator('[data-unknown]').innerText(), /Ocupação não informada: confirme antes/);
  const silent = page.locator('.lx-card[data-id="silent000000"]');
  assert.deepEqual(await silent.locator('.lx-reason--check').allInnerTexts(), ['Ocupação: confirmar', 'Dívidas: confirmar']);
  assert.match(await page.locator('.lx-card[data-id="free00000000"] .lx-reasons').innerText(), /Desocupado/);
  await page.goto(`${PAGE}?p=alto`);
  await cards(page).first().waitFor();
  assert.equal(await page.locator('.lx-reason').count(), 0, 'reasons only on the two short lists');
  await page.goto(`${PAGE}?p=flip`);
  await cards(page).first().waitFor();
  await healthy(page, 'flip');
  await page.context().close();
});

await step('a new place search replaces the previous one', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  await page.route('https://viacep.com.br/**', (route) => route.fulfill({ contentType: 'application/json', body: JSON.stringify({ uf: 'RJ', bairro: 'Leblon', localidade: 'Rio de Janeiro' }) }));
  await page.locator('[data-q]').fill('22440-000');
  await page.waitForFunction(() => new URLSearchParams(location.search).get('b') === 'Leblon');
  await page.locator('[data-q]').fill('ipanema');
  await page.waitForFunction(() => location.search.includes('q=ipanema') && !new URLSearchParams(location.search).has('b'));
  assert.equal(await count(page), 1);
  await page.locator('[data-q]').fill('');
  await page.locator('[data-hood="Leblon"]').click();
  assert.equal(await count(page), 2);
  await page.context().close();
});

await step('Caixa gaps are said with a link, a city is not repeated, and a warning is said once', async () => {
  const listings = [flat('caixa0000000', {
    neighbourhood: undefined, rounds: [{ n: 1, min: 500000 }], sale: 'venda_online', flags: ['direitos'], area_private: 80, market: market(60),
    sources: [{ name: 'Caixa', url: 'https://example.invalid/caixa' }],
  })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const card = cards(page).first();
  assert.match(await card.innerText(), /A lista da Caixa não informa ocupação nem data/);
  assert.equal(await card.locator('.lx-caixa a').getAttribute('href'), 'https://example.invalid/caixa');
  assert.equal((await card.locator('.lx-card__head').innerText()).match(/Rio de Janeiro/g).length, 1);
  await card.locator('.lx-actions button').first().click();
  await openSections(card);
  assert.equal((await card.locator('.lx-flags').innerText()).match(/direitos/g).length, 1);
  await page.context().close();
});

await step('search, filters, listings without a value and saving a search', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  await page.locator('[data-q]').fill('niteroi');
  await page.waitForFunction(() => location.search.includes('q=niteroi'));
  assert.equal(await count(page), 1);
  await page.locator('[data-preset="tudo"]').click();
  await page.locator('[data-open="filters"]').click();
  await page.locator('[name="areaMin"]').fill('100');
  await page.waitForFunction(() => location.search.includes('amin=100'));
  await page.locator('[data-dialog="filters"] .lx-dialog__foot [data-close]').click();
  assert.equal(await count(page), 3);
  await page.locator('[data-missing="area"]').click();
  assert.equal(await count(page), 75);
  await page.locator('[data-save-search]').click();
  await page.locator('.lx-savesearch input').fill('Grandes');
  await page.locator('.lx-savesearch button').click();
  assert.equal(await page.getByRole('button', { name: '★ Grandes' }).getAttribute('aria-pressed'), 'true');
  await page.context().close();
});

await step('no results comes with a way out', async () => {
  const page = await visit({ url: `${PAGE}?t=casa&pmin=1000`, ready: '[data-empty] h2' });
  await page.locator('[data-hint]').first().click();
  await cards(page).first().waitFor();
  await page.context().close();
});

await step('sorting and more results', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  await page.locator('[data-sort]').selectOption('preco');
  assert.match(await cards(page).first().innerText(), /R\$\s?90\.000/);
  for (let i = 0; i < 4; i += 1) {
    await page.evaluate(() => scrollTo(0, document.body.scrollHeight));
    await page.waitForTimeout(150);
  }
  assert.equal(await cards(page).count(), 75);
  await page.context().close();
});

await step('an opened listing: sections, safe links, text stays text, settings apply at once', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  const card = page.locator('.lx-card[data-id="aaaaaaaaaaaa"]');
  await card.locator('.lx-card__main h2').click();
  assert.equal(await card.locator('.lx-section').count(), 6);
  await openSections(card);
  assert.equal(await page.evaluate(() => window.pwned), undefined);
  assert.equal(await card.locator('a[href^="javascript"]').count(), 0);
  assert.equal(await card.locator('a[target="_blank"]:not([rel="noopener nofollow"])').count(), 0);
  assert.match(await card.innerText(), /matrícula/);
  assert.match(await card.innerText(), /não informado: verificar no edital/);
  assert.match(await card.locator('.lx-photo').first().innerText(), /sem foto/);
  assert.equal(await card.locator('.lx-photo__source, .lx-gallery img').count(), 0); // a photo that fails leaves no label behind
  const before = await card.locator('.lx-return strong').innerText();
  await card.getByRole('button', { name: 'Mudar premissas' }).click();
  await page.locator('[data-settings] [name="renovationPerM2"]').fill('9000');
  await page.waitForFunction((old) => document.querySelector('.lx-card[data-id="aaaaaaaaaaaa"] .lx-return strong').textContent !== old, before);
  await page.locator('[data-reset]').click();
  assert.equal(await card.locator('.lx-return strong').innerText(), before);
  await page.context().close();
});

await step('saving a listing and the saved filter', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  await page.locator('.lx-card[data-id="bbbbbbbbbbbb"]').getByRole('button', { name: /Salvar/ }).click();
  await page.goto(`${PAGE}?s=1`);
  await cards(page).first().waitFor();
  assert.equal(await count(page), 1);
  await page.context().close();
});

await step('language toggle and glossary', async () => {
  const page = await visit({ url: `${PAGE}?p=alto` });
  await page.locator('[data-lang="en"]').click();
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  assert.match(await page.locator('h1').innerText(), /Property auctions/);
  await page.locator('.lx-card .lx-return .lx-term').first().click();
  assert.match(await page.locator('#lx-tip').innerText(), /Retorno estimado/i);
  await page.keyboard.press('Escape');
  assert.equal(await page.locator('#lx-tip').isVisible(), false);
  await page.locator('.lx-card .lx-return .lx-term').first().blur();
  await page.locator('.lx-card .lx-return .lx-term').first().focus();
  await page.locator('#lx-tip').waitFor();
  await page.reload();
  await cards(page).first().waitFor();
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  await page.context().close();
});

await step('finished auctions move to the past view', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo` });
  assert.equal(await page.locator('.lx-card[data-id="ffffffffffff"]').count(), 0);
  await page.locator('[data-view="past"]').click();
  await page.locator('.lx-card[data-id="gggggggggggg"]').waitFor();
  assert.equal(await count(page), 2);
  await page.context().close();
});

await step('a shared link opens its listing, whatever the filters say', async () => {
  const page = await visit({ url: `${PAGE}?p=terrenos#aaaaaaaaaaaa`, ready: '[data-pinned] .lx-card' });
  assert.equal(await page.locator('[data-pinned] .lx-card.is-open').count(), 1);
  const gone = await visit({ url: `${PAGE}#zzzzzzzzzzzz`, ready: '.lx-pinned__head' });
  await page.context().close();
  await gone.context().close();
});

await step('no data file: a kind message and a retry', async () => {
  const page = await visit({ status: 404, ready: '[data-empty] button' });
  assert.match(await page.locator('[data-empty]').innerText(), /ainda não foram publicados/);
  await healthy(page, 'missing file');
  await page.context().close();
});

const amount = (text) => Number(text.replace(/[^\d,]/g, '').replace(',', '.'));
const one = (extra = {}) => flat('aaaaaaaaaaaa', { area_private: 140, market: market(60), occupancy: 'livre', ...extra });
const byId = (page, id = 'aaaaaaaaaaaa') => page.locator(`.lx-card[data-id="${id}"]`);
const openSection = async (card, name) => {
  await card.locator('.lx-actions button').first().click();
  await card.locator(`[data-section="${name}"] > summary`).click();
};

await step('the closed card draws how it is sold and never writes it', async () => {
  const listings = [one(), flat('bbbbbbbbbbbb', { modality: 'judicial', seller: undefined }), flat('cccccccccccc', { sale: 'venda_online', seller: 'Caixa', rounds: undefined })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const names = await page.locator('.lx-card__how').evaluateAll((all) => all.map((b) => b.getAttribute('aria-label')));
  assert.deepEqual([...names].sort(), ['Leilão extrajudicial', 'Leilão judicial · Justiça', 'Venda Online (Caixa)']);
  for (const text of await page.locator('.lx-card__head').allInnerTexts()) assert.doesNotMatch(text, /judicial|leilão|licitação|venda (online|direta)/i);
  const box = await byId(page).locator('.lx-card__how').boundingBox();
  assert.ok(box.width >= 44 && box.height >= 44);
  await byId(page).locator('.lx-card__how').tap();
  assert.match(await page.locator('#lx-tip').innerText(), /Leilão extrajudicial[\s\S]*sem juiz/);
  assert.equal(await page.locator('.lx-card.is-open').count(), 0, 'the icon does not open the card');
  await page.context().close();
});

await step('every card says whose appraisal it is, or that there is none', async () => {
  const listings = [one(), flat('bbbbbbbbbbbb', { modality: 'judicial' }), flat('cccccccccccc', { appraisal: undefined }), flat('dddddddddddd', { appraisal: 1000000 })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const line = (id) => byId(page, id).locator('.lx-appraisal').innerText();
  assert.match(await line('aaaaaaaaaaaa'), /Avaliação do vendedor, não de mercado: R\$\s?3\.000\.000\s+50% abaixo da avaliação/);
  assert.match(await line('bbbbbbbbbbbb'), /Avaliação do processo, não de mercado: R\$/);
  assert.equal(await line('cccccccccccc'), 'Avaliação não informada');
  assert.match(await line('dddddddddddd'), /50% acima da avaliação/);
  assert.equal(await page.locator('.lx-appraisal').count(), await cards(page).count());
  await page.context().close();
});

await step('the maximum bid says room or no deal with words, and a weak one is never green', async () => {
  const listings = [one(), one({ price: 2900000, rounds: undefined }), one({ market: market(3) })]
    .map((l, i) => ({ ...l, id: ['room00000000', 'over00000000', 'weak00000000'][i] }));
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const max = (id) => byId(page, id).locator('.lx-maxbid');
  assert.match(await max('room00000000').getAttribute('class'), /--room/);
  assert.match(await max('room00000000').innerText(), /▲ folga de R\$/);
  assert.match(await max('over00000000').getAttribute('class'), /--over/);
  assert.match(await max('over00000000').innerText(), /▼ acima do máximo/);
  assert.match(await max('weak00000000').getAttribute('class'), /--low/);
  assert.match(await max('weak00000000').innerText(), /confiança baixa/);
  await healthy(page, 'states');
  await page.context().close();
});

await step('the icon row filters, adds up with other filters, and stays in step with the dialog and the address', async () => {
  const listings = [one(), flat('bbbbbbbbbbbb', { modality: 'judicial' }), flat('cccccccccccc', { sale: 'venda_online', seller: 'Caixa', rounds: undefined, neighbourhood: 'Ipanema' })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const toggle = (value) => page.locator(`[data-toggle][data-value="${value}"]`);
  await toggle('judicial').click();
  assert.equal(await count(page), 1);
  await toggle('online').click();
  assert.equal(await count(page), 2);
  await toggle('caixa').click();
  assert.equal(await count(page), 1);
  assert.match(decodeURIComponent(page.url()), /como=judicial\|online&quem=caixa/);
  assert.equal(await toggle('caixa').getAttribute('aria-pressed'), 'true');
  await page.locator('[data-open="filters"]').click();
  assert.equal(await page.locator('[name="hows"][value="online"]').isChecked(), true);
  await page.locator('[name="hows"][value="online"]').uncheck();
  await page.waitForFunction(() => document.querySelector('[data-toggle][data-value="online"]').getAttribute('aria-pressed') === 'false');
  await page.context().close();
});

await step('months until sale move the maximum bid, and take over from a search that fixes them', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo`, listings: [one()] });
  const bid = () => byId(page).locator('.lx-maxbid strong').innerText();
  const before = amount(await bid());
  await page.locator('[data-hold]').fill('48');
  await page.waitForFunction(() => document.querySelector('.lx-return').textContent.includes('48 meses'));
  assert.ok(amount(await bid()) < before);
  assert.equal(await page.locator('[data-hold-out]').innerText(), '48 meses');
  await page.locator('[data-preset="retorno2"]').click();
  assert.equal(await page.locator('[data-hold]').inputValue(), '24');
  assert.match(await page.locator('[data-hold-note]').innerText(), /fixa 24 meses/);
  await page.locator('[data-hold]').fill('12');
  await page.waitForFunction(() => !/[?&](h=|p=retorno2)/.test(location.search));
  assert.equal(await page.locator('[data-hold-note]').isVisible(), false);
  assert.match(await byId(page).locator('.lx-return').innerText(), /12 meses/);
  await page.context().close();
});

await step('the maximum bid can be redone by hand, line by line', async () => {
  const listings = [one({ occupancy: undefined, price: 1234567, rounds: undefined })];
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const card = byId(page);
  const shown = amount(await card.locator('.lx-maxbid strong').innerText());
  await openSection(card, 'return');
  const cell = async (row) => amount(await card.locator(`.lx-bd [data-row="${row}"] td`).innerText());
  const v = {};
  for (const row of ['market', 'selling', 'saleNet', 'hurdle', 'months', 'factor', 'present', 'debts', 'renovation', 'holding', 'left', 'divisor']) v[row] = await cell(row);
  assert.equal(v.saleNet, v.market - v.selling);
  assert.equal(v.factor, Number(((1 + v.hurdle / 100) ** v.months).toFixed(4)));
  assert.equal(v.present, Math.round(v.saleNet / v.factor));
  assert.equal(v.left, v.present - v.debts - v.renovation - v.holding);
  const result = amount(await card.locator('.lx-max__result strong').innerText());
  assert.equal(result, Math.round(v.left / v.divisor));
  assert.equal(result, shown);
  await healthy(page, 'breakdown');
  await page.context().close();
});

await step('the matrícula number and cartório can be copied', async () => {
  const page = await visit({ url: `${PAGE}?p=tudo`, listings: [one({ matricula: '1234', cartorio: '5º RGI' })] });
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  const card = byId(page);
  await openSection(card, 'docs');
  await card.getByRole('button', { name: 'Copiar Cartório' }).click();
  await page.locator('[data-toast]', { hasText: 'Copiado' }).waitFor();
  assert.equal(await page.evaluate(() => navigator.clipboard.readText()), '5º RGI');
  await page.context().close();
});

await step('ordering the matrícula: a button when the listing says which, otherwise what is missing and where to look', async () => {
  const listings = [
    one({ matricula: '1234', cartorio: '5º RGI' }),
    one({ matricula: '1234', cartorio: '7º RGI', city: 'Niterói' }),
    one({ edital_url: 'https://example.invalid/edital.pdf', cartorio: '5º RGI' }),
    one(),
  ].map((l, i) => ({ ...l, id: ['ready0000000', 'niteroi00000', 'edital000000', 'bare00000000'][i] }));
  const page = await visit({ url: `${PAGE}?p=tudo`, listings });
  const docs = async (id) => {
    await openSection(byId(page, id), 'docs');
    return byId(page, id).locator('[data-section="docs"]');
  };
  const ready = await docs('ready0000000');
  assert.match(await ready.getByRole('link', { name: /Pedir matrícula/ }).getAttribute('href'), /^https:\/\/ridigital\.org\.br\/VisualizarMatricula/);
  const text = await ready.innerText();
  for (const part of [/cerca de R\$\s?52\./, /R\$\s?194/, /Preço de 2026, pode mudar em janeiro/, /ter conta lá/, /não é certidão/]) assert.match(text, part);
  assert.match(await (await docs('niteroi00000')).innerText(), /R\$\s?51 a R\$\s?52[\s\S]*R\$\s?189 a R\$\s?194/);
  const noNumber = await docs('edital000000');
  assert.equal(await noNumber.getByRole('link', { name: /Pedir matrícula/ }).count(), 0);
  assert.match(await noNumber.innerText(), /não informa o número da matrícula\./);
  assert.equal(await noNumber.getByRole('link', { name: /edital/i }).count(), 1);
  const bare = await docs('bare00000000');
  assert.match(await bare.innerText(), /nem o cartório/);
  assert.equal(await bare.getByRole('link', { name: /Procurar no anúncio/ }).getAttribute('href'), 'https://example.invalid/aaaaaaaaaaaa');
  await healthy(page, 'matrícula');
  await page.context().close();
});

await step('on a phone the two short lists are in sight and the first card is near the top', async () => {
  const listings = Array.from({ length: 8 }, (_, i) => one()).map((l, i) => ({ ...l, id: `home0000000${i}` }));
  const page = await visit({ listings });
  for (const id of ['top', 'flip']) {
    const box = await page.locator(`[data-preset="${id}"]`).boundingBox();
    assert.ok(box.x >= 0 && box.x + box.width <= 390 && box.height >= 44, id);
  }
  const top = await cards(page).first().evaluate((el) => el.getBoundingClientRect().top + scrollY);
  assert.ok(top <= 1.25 * 844, `first card at ${top}`);
  assert.equal(await page.locator('.lx-pill').count(), 0, 'a ready-made search does not repeat itself in pills');
  assert.equal(await page.locator('.skip-link').evaluate((el) => el.getBoundingClientRect().bottom < 0), true, 'the skip link waits for the keyboard');
  await page.context().close();
});

await browser.close();
server.close();
if (problems.length) {
  console.error(`\n${problems.join('\n\n')}`);
  process.exit(1);
}
console.log('\nall checks passed');
