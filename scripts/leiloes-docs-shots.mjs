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
// The same, seen from above: the real place at these coordinates belongs to somebody.
const ABOVE = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200"><rect width="320" height="200" fill="#9aab8f"/><path d="M0 150h320v26H0zM214 0h26v200h-26z" fill="#b9b7ae"/><g fill="#d8cdb8" stroke="#6f6a5e" stroke-width="2"><path d="M118 58h84v74h-84zM22 30h70v44H22zM22 92h70v44H22zM256 24h48v50h-48zM256 90h48v44h-48z"/></g></svg>`;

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
  rounds: [{ n: 1, date: first, min: 980000 }, { n: 2, date: second, min: 480000 }],
  price: 480000,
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
  // Only this one has a place; its aerial view is a drawing too.
  geo: { lat: -22.95, lon: -43.18, precision: 'numero', source: 'cnefe' },
  photos: ['https://example.invalid/foto.svg'],
  market: { ppm2: 12500, n: 140, level: 'bairro', source: 'Preço inventado', ref: '2026-11', basis: 'transaction', err: 14, err80: 30 },
  origin: { occupancy: 'edital', debts: 'edital', commission: 'edital', matricula: 'edital' },
  sources: [
    { name: 'Leiloeiro Exemplo', url: 'https://example.invalid/lote', price_1: 980000, price_2: 480000, date_1: first, date_2: second },
    { name: 'Agregador Exemplo', url: 'https://example.invalid/outro', price_2: 480000, date_2: second },
  ],
  first_seen: day(-20),
};
const data = JSON.stringify({
  updated: new Date().toISOString(),
  caixa_date: day(-1),
  sources: [{ name: 'Leiloeiro Exemplo', ok: true, count: 1 }],
  listings: [
    listing,
    { ...listing, id: 'exemplo00002', neighbourhood: 'Flamengo', area_private: 64, appraisal: 640000, price: 520000, rounds: [{ n: 1, date: second, min: 520000 }], price_round: 1, debts: {}, geo: undefined, photos: [] },
    { ...listing, id: 'exemplo00003', neighbourhood: 'Copacabana', area_private: 95, appraisal: 1100000, price: 1100000, rounds: [{ n: 1, date: second, min: 1100000 }], price_round: 1, geo: undefined, photos: [] },
  ],
});

const HIDE = 'body > header, body > footer { display: none !important }';
const browser = await chromium.launch();
const shots = {};
await mkdir(OUT, { recursive: true });

async function open(url, height, ready) {
  const context = await browser.newContext({ viewport: { width: 390, height }, deviceScaleFactor: 2, hasTouch: true, locale: 'pt-BR', reducedMotion: 'reduce' });
  // The hint for a first visit is not part of the screens explained here.
  await context.addInitScript(() => {
    localStorage.setItem('leiloes.v2.dica', 'true');
    // The invented properties are cheap, so the pictures use a range of their own.
    if (!location.search.includes('ajustes')) localStorage.setItem('leiloes.v2.perfil', '{"min":300000,"max":2000000}');
  });
  const page = await context.newPage();
  await page.route('**/data/leiloes/*.json', (route) => (route.request().url().endsWith('/leiloes.json')
    ? route.fulfill({ contentType: 'application/json', body: data }) : route.fulfill({ status: 404 })));
  await page.route('https://example.invalid/**', (route) =>
    route.request().url().endsWith('.svg') ? route.fulfill({ contentType: 'image/svg+xml', body: PHOTO }) : route.abort());
  await page.route(/\/exportImage\?|\/World_Imagery\//, (route) => route.fulfill({ contentType: 'image/svg+xml', body: ABOVE }));
  await page.goto(url);
  await page.locator(ready).first().waitFor();
  await page.evaluate(() => document.fonts.ready);
  // The site's skip link floats into pictures taller than the screen.
  await page.addStyleTag({ content: `.skip-link { display: none } ${HIDE}` });
  await page.waitForTimeout(300);
  return page;
}

/**
 * Saves a picture of `target` and where each numbered marker goes, in percent of the picture.
 * A marker is [key, selector inside the target, where on that element: 0 left to 1 right].
 */
async function shoot(name, page, target, markers, top = 0) {
  const node = page.locator(target);
  await page.waitForTimeout(200); // styles added after opening
  await node.evaluate((el) => el.scrollIntoView({ block: 'start' }));
  const box = await node.boundingBox();
  // `top` keeps only the first pixels of a long element.
  if (top) box.height = Math.min(box.height, top);
  // A picture is cut at the window, and markers are placed in percent of the whole: a cut one would misplace them all.
  const tall = page.viewportSize().height;
  if (box.y < 0 || box.y + box.height > tall) throw new Error(`${name}: ${Math.ceil(box.y + box.height)}px do not fit in a window of ${tall}px`);
  const png = await page.screenshot({ animations: 'disabled', clip: box });
  const points = [];
  for (const [key, selector, across = 1] of markers) {
    const el = node.locator(selector).first();
    const at = await el.boundingBox({ timeout: 5000 });
    if (!at) throw new Error(`${name}: nothing to mark for "${key}" (${selector})`);
    if (at.y < box.y || at.y + 2 > box.y + box.height) throw new Error(`${name}: "${key}" is outside the picture`);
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

let page = await open(PAGE, 700, '[data-hoje] .lx-row');
await page.addStyleTag({ content: '.lx { min-height: 700px !important; max-height: 700px; overflow: hidden }' });
await shoot('hoje', page, '.lx', [
  ['count', '[data-hoje] h1', 0.97],
  ['numbers', '.lx-stats', 0.98],
  ['row', '.lx-row__main', 0.9],
  ['verdict', '.lx-row .lx-verdict .lx-mark', 0],
  ['tabs', '[data-nav="resumo"]', 0.98],
]);
await page.context().close();

page = await open(`${PAGE}?p=alto`, 900, '[data-list] .lx-row');
await page.addStyleTag({ content: '.lx-tabs { display: none !important } .lx { min-height: 0 !important; padding-bottom: 16px !important }' });
await shoot('explorar', page, '.lx', [
  ['search', '.lx-search', 0.97],
  ['preset', '[data-open="presets"]', 0.92],
  ['sort', '[data-sort]', 0.95],
  ['filters', '[data-open="filters"]', 0.92],
]);
await page.context().close();

page = await open(`${PAGE}#${id}`, 1900, '.lx-detail');
await page.addStyleTag({ content: '.lx-detail__foot { position: static !important; margin-bottom: 0 !important } .lx { min-height: 0 !important; padding-bottom: 0 !important }' });
await shoot('detalhe', page, '.lx', [
  ['photo', '.lx-hero-photo .lx-photo__source', 0],
  ['min', '.lx-hero__cell strong', 1],
  ['max', '.lx-hero__max strong', 1.05],
  ['confidence', '.lx-hero__conf', 1],
  ['months', '.lx-hero__slider input', 0.98],
  ['tiles', '.lx-tile >> nth=1', 0.95],
  ['sections', '.lx-section > summary', 0.6],
  ['actions', '.lx-detail__foot .lx-btn', 0.96],
]);
await page.context().close();

page = await open(`${PAGE}?tela=ajustes`, 3200, '[data-settings] input');
await page.addStyleTag({ content: '.lx-tabs { display: none !important }' });
await shoot('ajustes', page, '.lx', [
  ['reno', '.lx-reno', 0.98],
  ['other', '[name="renovationPerM2"]', 0.97],
  ['default', '.lx-field small', 0.4],
], 760);
await page.context().close();

await writeFile(path.join(OUT, 'shots.json'), `${JSON.stringify(shots, null, 2)}\n`);
await browser.close();
server.close();
