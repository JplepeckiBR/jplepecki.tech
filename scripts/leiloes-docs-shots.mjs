// Takes the screenshots of /tools/leiloes/como-funciona/ from the built tool, using invented listings only.
// Run after `npm run build`: node scripts/leiloes-docs-shots.mjs  (then build again).
// Writes the images and the marker positions to src/assets/leiloes-docs/. The legends are in the page.
import { createServer } from 'node:http';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { chromium } from '@playwright/test';
import sharp from 'sharp';

const DIST = path.resolve('dist');
const OUT = path.resolve('src/assets/leiloes-docs');
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };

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

// A drawing instead of a photo of anybody's home.
const PHOTO = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200"><rect width="200" height="200" fill="#cfd9d6"/><rect y="150" width="200" height="50" fill="#8fa596"/><rect x="42" y="50" width="116" height="112" fill="#e9e3d4" stroke="#55524a" stroke-width="3"/><g fill="#6d8791"><path d="M58 66h24v22H58zM118 66h24v22h-24zM58 102h24v22H58zM118 102h24v22h-24z"/></g><rect x="90" y="124" width="20" height="38" fill="#7a5c42"/></svg>`;

const id = 'exemplo00001';
// Dates move with the day of the run: the first round is over, the second is a month ahead.
const day = (offset) => new Date(Date.now() + offset * 864e5).toISOString().slice(0, 10);
const [first, second] = [`${day(-14)} 11:00`, `${day(30)} 11:00`];
const listing = {
  id,
  kind: 'apartamento',
  address: 'Rua Exemplo das Acácias, 100',
  neighbourhood: 'Botafogo',
  city: 'Rio de Janeiro',
  cep: '22250-000',
  area_private: 82,
  area_total: 101,
  bedrooms: 2,
  parking: 1,
  appraisal: 980000,
  rounds: [{ n: 1, date: first, min: 980000 }, { n: 2, date: second, min: 590000 }],
  price: 590000,
  price_round: 2,
  sale: 'leilao',
  modality: 'judicial',
  auctioneer: 'Leiloeiro Exemplo',
  occupancy: 'livre',
  debts: { iptu: 'vendedor', condo: 'comprador', condo_amount: 14000 },
  commission: 5,
  matricula: '000.000',
  cartorio: 'Cartório de exemplo',
  edital_url: 'https://example.invalid/edital.pdf',
  photos: ['https://example.invalid/foto.svg'],
  market: { ppm2: 12500, n: 140, level: 'bairro', source: 'Preço inventado', ref: '2026-11', basis: 'transaction' },
  origin: { occupancy: 'edital', debts: 'edital', commission: 'edital', matricula: 'edital' },
  sources: [
    { name: 'Leiloeiro Exemplo', url: 'https://example.invalid/lote', price_1: 980000, price_2: 590000, date_1: first, date_2: second },
    { name: 'Agregador Exemplo', url: 'https://example.invalid/outro', price_2: 590000, date_2: second },
  ],
  first_seen: day(-20),
};
const data = JSON.stringify({
  updated: new Date().toISOString(),
  caixa_date: day(-1),
  sources: [{ name: 'Leiloeiro Exemplo', ok: true, count: 1 }],
  listings: [listing],
});

const browser = await chromium.launch();
const shots = {};
await mkdir(OUT, { recursive: true });

async function open(url, height) {
  const context = await browser.newContext({ viewport: { width: 390, height }, deviceScaleFactor: 2, hasTouch: true, locale: 'pt-BR', reducedMotion: 'reduce' });
  const page = await context.newPage();
  await page.route('**/data/leiloes/*.json', (route) => route.fulfill({ contentType: 'application/json', body: data }));
  await page.route('https://example.invalid/**', (route) =>
    route.request().url().endsWith('.svg') ? route.fulfill({ contentType: 'image/svg+xml', body: PHOTO }) : route.abort());
  await page.goto(url);
  await page.locator('.lx-card').first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  // The site's skip link floats into pictures taller than the screen.
  await page.addStyleTag({ content: '.skip-link { display: none }' });
  return page;
}

/**
 * Saves a picture of `target` and where each numbered marker goes, in percent of the picture.
 * A marker is [key, selector inside the target, where on that element: 0 left to 1 right].
 */
async function shoot(name, page, target, markers) {
  const node = page.locator(target);
  await node.scrollIntoViewIfNeeded();
  const png = await node.screenshot({ animations: 'disabled' });
  const box = await node.boundingBox();
  const points = [];
  for (const [key, selector, across = 1] of markers) {
    const el = node.locator(selector).first();
    const at = await el.boundingBox({ timeout: 5000 });
    if (!at) throw new Error(`${name}: nothing to mark for "${key}" (${selector})`);
    const clamp = (v, size) => Math.min(Math.max(v, 13), size - 13);
    points.push({
      key,
      x: +((clamp(at.x - box.x + at.width * across, box.width) / box.width) * 100).toFixed(2),
      y: +((clamp(at.y - box.y + 2, box.height) / box.height) * 100).toFixed(2),
    });
  }
  const { width, height } = await sharp(png).webp({ quality: 78 }).toFile(path.join(OUT, `${name}.webp`));
  shots[name] = { width, height, markers: points };
  console.log(`${name}: ${width}×${height}, ${points.length} markers`);
}

const card = `.lx-card[data-id="${id}"]`;

let page = await open(`${PAGE}?p=tudo`, 844);
await shoot('busca', page, '[data-controls]', [
  ['presets', '[data-presets]', 0.99],
  ['search', '.lx-search', 0.99],
  ['hoods', '[data-hoods]', 0.99],
  ['how', '.lx-toggles', 0.99],
  ['hold', '.lx-hold', 0.6],
  ['filters', '[data-open="filters"]', 0.96],
  ['sort', '[data-sort]', 0.8],
]);
await shoot('cartao', page, card, [
  ['place', '.lx-card__main h2', 1.3],
  ['icon', '.lx-card__how', 0.1],
  ['facts', '.lx-facts', 0.7],
  ['bids', '.lx-maxbid', 0.95],
  ['appraisal', '.lx-appraisal', 0.99],
  ['return', '.lx-return', 0.85],
  ['date', '.lx-date', 0.98],
  ['occupancy', '.lx-occ', 1.2],
  ['open', '.lx-actions > :first-child', 0.94],
]);
await page.context().close();

page = await open(`${PAGE}?p=tudo`, 844);
await page.locator(`${card} .lx-actions button`).first().click();
await page.locator(`${card} .lx-section[data-section="property"] > summary`).click(); // closed, to keep it short
await page.locator(`${card} .lx-section[data-section="return"] > summary`).click();
await shoot('detalhe', page, `${card} .lx-card__body`, [
  ['sections', '.lx-section[data-section="property"] > summary', 0.45],
  ['market', '.lx-estimate .lx-rows', 0.62],
  ['costs', '.lx-costs', 0.62],
  ['profit', '.lx-estimate > .lx-rows >> nth=1', 0.62],
  ['max', '.lx-max', 0.9],
  ['why', '.lx-estimate > h4 >> nth=1', 0.8],
]);
await page.context().close();

page = await open(`${PAGE}?p=tudo`, 1740);
await page.locator('[data-open="filters"]').click();
await shoot('filtros', page, '[data-dialog="filters"]', [
  ['kind', 'fieldset >> nth=0', 0.5],
  ['numbers', 'fieldset >> nth=1', 0.5],
  ['sale', 'fieldset >> nth=3', 0.7],
  ['occupancy', 'fieldset >> nth=5', 0.7],
  ['min', '[name="discountMin"]', 0.96],
  ['apply', '[data-see]', 0.96],
]);
await page.context().close();

await writeFile(path.join(OUT, 'shots.json'), `${JSON.stringify(shots, null, 2)}\n`);
await browser.close();
server.close();
