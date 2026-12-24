// Records the live auction tool and builds the demo video. See README.md.
//   node apps/leiloes/media/make-video.mjs [--voice cadu|faber|jeff] [--listing ID]
// Writes a 16:9 and a 9:16 video.
import { execFile } from 'node:child_process';
import { link, mkdir, rm, stat, writeFile, readFile } from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { chromium } from '@playwright/test';
import * as art from './art.mjs';
import { streetName, strayNumber } from './address.mjs';
import { roundsOf } from './rules.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const SITE = process.env.VIDEO_SITE ?? 'https://jplepecki.tech/tools/leiloes/';
const OUT = process.env.VIDEO_DIR ?? path.join(os.homedir(), 'work/video');
const BUILD = path.join(OUT, 'build');
const PYTHON = process.env.VIDEO_PYTHON ?? path.join(OUT, '.venv/bin/python');
const VOICES = process.env.VIDEO_VOICES ?? path.join(OUT, 'voices');
const FPS = 30;
const GAP = 0.08; // between two cues
const LEAD = 0.08; // before a scene's first
const TAIL = 0.05; // after its last
const voiceArg = process.argv.includes('--voice') ? [process.argv[process.argv.indexOf('--voice') + 1]] : [];
const forced = process.argv.includes('--listing') ? process.argv[process.argv.indexOf('--listing') + 1] : null;
const run = promisify(execFile);
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const started = Date.now();
const log = (text) => console.log(`[${((Date.now() - started) / 1000).toFixed(0).padStart(3)}s] ${text}`);

await rm(BUILD, { recursive: true, force: true });
await mkdir(BUILD, { recursive: true });
const FFMPEG = (await run(PYTHON, ['-c', 'import imageio_ffmpeg as f; print(f.get_ffmpeg_exe())'])).stdout.trim();
const ffmpeg = (args) => run(FFMPEG, ['-hide_banner', '-loglevel', 'error', '-y', ...args], { maxBuffer: 1 << 26 });

// ---- the live data: fetched once, so every scene shows the same numbers ----

const response = await fetch(new URL('/data/leiloes/leiloes.json', SITE), { cache: 'no-store' });
if (!response.ok) throw new Error(`leiloes.json: HTTP ${response.status}`);
const body = await response.text();
const data = JSON.parse(body);
const byId = new Map(data.listings.map((l) => [l.id, l]));

const PHONE_VIEW = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true };
const BARRA = 'Barra da Tijuca';
/** The example listing is preferably in this price range; otherwise the dearest that meets the other rules. */
const PREFERRED = [4e6, 15e6];
const LATER = [36, 48]; // months the slider moves to
const DRAG = 0.8; // seconds the finger takes between two of them
const SETTLE = 0.35; // added to the pause for it: the drag starts while the sentence before is ending

const streets = Object.fromEntries(data.listings.map((l) => [l.id, streetName(l.address)]));
const matriculas = data.listings.map((l) => l.matricula).filter(Boolean);
const mask = (matricula) => `${matricula.slice(0, -3)}•••`;

/**
 * Runs in the page, on the recording only: the video does not point at one front door. An address keeps its street
 * and neighbourhood; the complement, condominium and CEP rows go; a matrícula number loses its last three digits.
 * The page redraws its cards, so every change is cleaned as it happens.
 */
function redact([streets, numbers]) {
  const known = new Set(numbers);
  const set = (element, text, gone = element) => {
    if (!element) return;
    if (!text) gone.remove();
    else if (element.firstChild.nodeValue !== text) element.firstChild.nodeValue = text;
  };
  const clean = () => {
    for (const card of document.querySelectorAll('[data-id]')) {
      const street = streets[card.dataset.id];
      set(card.querySelector('.lx-street'), street);
      for (const row of card.querySelectorAll('[data-section="property"] dl > div')) {
        const label = row.querySelector('dt')?.textContent ?? '';
        if (/^(complemento|condomínio|cep)/i.test(label)) row.remove();
        else if (/^endereço/i.test(label)) set(row.querySelector('dd'), street, row);
      }
    }
    for (const value of document.querySelectorAll('[data-section="docs"] *')) {
      const node = value.firstChild;
      if (node?.nodeType === 3 && known.has(node.nodeValue.trim())) node.nodeValue = `${node.nodeValue.trim().slice(0, -3)}•••`;
    }
  };
  addEventListener('DOMContentLoaded', () => {
    new MutationObserver(clean).observe(document.body, { childList: true, subtree: true, characterData: true });
    clean();
  });
}

/** Runs in the page before each frame: the first thing on screen that must not be recorded, or null. */
function forbidden() {
  const seen = (element, box) => element.checkVisibility({ opacityProperty: true, visibilityProperty: true })
    && box.width > 0 && box.bottom > 0 && box.right > 0 && box.top < innerHeight && box.left < innerWidth;
  for (const tip of document.querySelectorAll('[role="tooltip"]')) {
    if (seen(tip, tip.getBoundingClientRect())) return `a tooltip: "${tip.innerText}"`;
  }
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const element = node.parentElement;
    if (element.closest('script, style')) continue;
    range.selectNodeContents(node);
    if (!seen(element, range.getBoundingClientRect())) continue;
    const row = element.closest('[data-section="property"] dl > div');
    const address = !!element.closest('.lx-street') || (/^endereço/i.test(row?.querySelector('dt')?.textContent ?? '') && !!element.closest('dd') && !element.closest('.lx-from'));
    if (!address && element.closest('.lx-estimate')) continue; // the source of the price, not an address
    const stray = window.strayNumber(node.nodeValue, address)
      ?? node.nodeValue.match(/\b(?:apto?\.?|apartamento|bloco|lote|quadra)[ \t]*\d.*/i)?.[0];
    if (stray) return `a number in an address: "${stray}"`;
  }
  return null;
}

/** Every step names what it needs, so a change in the page says which step it broke. */
async function need(step, locator, state = 'visible') {
  try {
    await locator.waitFor({ state, timeout: 10000 });
  } catch {
    throw new Error(`the step "${step}" cannot be shown: ${locator} is not on the page`);
  }
  return locator;
}

/** `keep`: the listing whose photos stay sharp. */
async function open(browser, query, keep) {
  const context = await browser.newContext({ ...PHONE_VIEW, locale: 'pt-BR', timezoneId: 'America/Sao_Paulo', reducedMotion: 'reduce' });
  await context.addInitScript({ content: `window.strayNumber = ${strayNumber};` });
  await context.addInitScript(redact, [streets, matriculas]);
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  // Page timers (the slider's delay) advance with video time, not with the time a screenshot takes.
  await page.clock.install();
  await page.route('**/data/leiloes/leiloes.json', (route) => route.fulfill({ contentType: 'application/json', body }));
  await page.goto(SITE + query, { waitUntil: 'load' });
  await need('page load', page.locator('[data-list] [data-id]').first());
  if (keep) await page.addStyleTag({ content: `[data-id]:not([data-id="${keep}"]) img{filter:blur(2px)}` });
  // The floating explanation boxes stay shut: a tap or a resting pointer would otherwise open one over the card.
  await page.addStyleTag({ content: '.lx-tip{display:none!important}*,*::before,*::after{transition:none!important;animation:none!important;scroll-behavior:auto!important}' });
  await page.evaluate(() => document.fonts.ready);
  return page;
}

const countOf = async (page) => Number((await page.locator('[data-count] strong').innerText()).replace(/\D/g, ''));
const cardOf = (page, id) => page.locator(`[data-list] [data-id="${id}"]`);
const plain = (text) => text.replace(/\s+/g, ' ');
const digits = (text) => Number(text.replace(/\D/g, ''));

/** The list loads 30 at a time as it is scrolled. */
async function loadAll(page) {
  for (let before = -1, now = 0; now !== before && now < 600;) {
    before = now;
    await page.locator('[data-list] [data-id]').last().scrollIntoViewIfNeeded();
    await sleep(250);
    now = await page.locator('[data-list] [data-id]').count();
  }
}

const detailsButton = (card) => card.locator('button[aria-expanded][aria-controls]').first();
const summaryOf = (card, section) => card.locator(`[data-section="${section}"] > summary`);
async function openCard(card, sections = []) {
  await detailsButton(card).click();
  for (const name of sections) await (await need(`section ${name}`, summaryOf(card, name))).click();
}
/** Sets the months slider the way a finger does: the page's own input handler reacts. */
async function setMonths(page, months) {
  await page.locator('[data-hold]').evaluate((el, v) => {
    el.value = String(v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }, months);
  await page.clock.runFor(400);
}
const maximumOf = async (card) => digits(await (await need('maximum bid', card.locator('[data-row="result"] strong'), 'attached')).innerText());

/** A loaded photo inside the card: the step "show the photos" needs one. */
async function photoOf(card) {
  await card.scrollIntoViewIfNeeded();
  for (let i = 0; i < 60; i++) {
    const ok = await card.evaluate((el) => [...el.querySelectorAll('img')].some((img) => {
      img.loading = 'eager';
      return img.complete && img.naturalWidth > 200;
    }));
    if (ok) return true;
    await sleep(150);
  }
  return false;
}

// ---- read the numbers off the page, and pick the example listing by rule ----

/** As the page labels its first photo: from the listing's own page (2) beats Caixa's street picture (1) beats illustrative (0). */
const photoRank = (l) => (l.photos_illustrative?.includes(l.photos[0]) ? 0
  : /venda-imoveis\.caixa\.gov\.br/.test(l.photos[0]) ? 1 : 2);
const usable = (l) => ['apartamento', 'casa'].includes(l.kind) && ['judicial', 'extrajudicial'].includes(l.modality)
  && (l.area_private || l.area_total) && l.neighbourhood && l.appraisal && l.price
  && l.matricula && l.cartorio && l.photos?.length;

async function probe() {
  const browser = await chromium.launch();
  const page = await open(browser, '?p=tudo');
  // The page's own "updated at" time, in São Paulo, decides whether "every morning" is true.
  const stamp = await (await need('update time', page.locator('[data-updated]'))).innerText();
  const hour = stamp.match(/às (\d{1,2})[h:](\d{2})/)?.[1];
  if (hour === undefined) throw new Error(`no update time in "${stamp}"`);
  await (await need('Alto padrão Rio', page.locator('[data-preset="alto"]'))).click();
  const high = await countOf(page);
  // A listing forced with --listing brings its own neighbourhood.
  const wanted = forced && byId.get(forced);
  if (wanted && !roundsOf(wanted)) throw new Error(`--listing ${forced}: its bidding rounds are incomplete`);
  if (forced && !(wanted && usable(wanted))) throw new Error(`--listing ${forced}: not a flat or house with sale type, area, appraisal, matrícula, cartório and photo`);
  const chips = await page.$$eval('[data-hood]', (all) => all.map((e) => e.dataset.hood));
  // "Recreio" is the chip for "Recreio dos Bandeirantes".
  const inChip = (l, name) => l.neighbourhood === name || l.neighbourhood?.startsWith(`${name} `);
  const hood = wanted ? chips.find((name) => inChip(wanted, name)) : BARRA;
  if (!hood) throw new Error(`--listing ${forced}: no neighbourhood chip for ${wanted.neighbourhood}`);
  await (await need(`${hood} chip`, page.locator(`[data-hood="${hood}"]`))).click();
  const inHood = await countOf(page);
  const query = new URL(page.url()).search;
  await loadAll(page);
  const listed = await page.$$eval('[data-list] [data-id]', (cards) => cards.map((c) => ({
    id: c.dataset.id, sure: /confiança (alta|média)/.test(c.querySelector('[data-state]')?.textContent ?? ''),
  })));
  const fits = listed.filter((c) => c.sure).map((c) => byId.get(c.id))
    .filter((l) => l && usable(l) && inChip(l, hood) && (forced ? l.id === forced : l.occupancy !== 'ocupado'))
    .filter(roundsOf);
  const inRange = (l) => l.price >= PREFERRED[0] && l.price <= PREFERRED[1];
  fits.sort((a, b) => inRange(b) - inRange(a) || photoRank(b) - photoRank(a) || b.price - a.price);
  let l;
  for (const candidate of fits) if (await photoOf(cardOf(page, candidate.id))) { l = candidate; break; }
  if (!l) throw new Error(`no listing in ${hood} meets the rule today (estimate, appraisal, matrícula, cartório, photo, not occupied)`);

  const card = cardOf(page, l.id);
  const shows = async (value, what) => {
    if (!plain(await card.innerText()).includes(br(Math.round(value)))) throw new Error(`the card does not show the ${what}`);
  };
  await shows(l.price, 'minimum bid');
  await shows(l.appraisal, 'appraisal');
  for (const round of l.rounds ?? []) if (round.min) await shows(round.min, `minimum of round ${round.n}`);
  await openCard(card, ['auction', 'risks', 'return']);
  // What the narration says about the listing, against the words the page shows.
  const area = `${br(Math.round(l.area_private || l.area_total))} m²`;
  if (!plain(await card.locator('.lx-facts').innerText()).includes(area)) throw new Error(`the card does not show the area ${area}`);
  const sale = plain(await (await need('sale type', card.locator('[data-section="auction"] .lx-sale'))).innerText());
  const judged = /extrajudicial/i.test(sale) ? 'extrajudicial' : /\bjudicial\b/i.test(sale) ? 'judicial' : null;
  if (judged !== l.modality) throw new Error(`the page shows the sale as ${judged}, the data says ${l.modality}`);
  const stated = plain(await (await need('occupancy', card.locator('[data-section="risks"] dl > div').filter({ hasText: /^Ocupação/ }).locator('dd'))).innerText());
  const expected = { livre: /^desocupado/i, ocupado: /^ocupado/i }[l.occupancy] ?? /^não informado/i;
  if (!expected.test(stated)) throw new Error(`the page shows occupancy "${stated}", the data says ${l.occupancy ?? 'nothing'}`);
  const hurdle = card.locator('[data-row="hurdle"]');
  const label = plain(await (await need('monthly target', hurdle.locator('th'))).innerText());
  const total = plain(await hurdle.locator('td').innerText()).trim();
  const baseRate = label.match(/\d+(,\d+)?%/)?.[0] ?? (/\+/.test(label) ? null : total);
  if (!baseRate) throw new Error(`cannot read the base monthly target in "${label}"`);
  const months = Number(await page.locator('[data-hold]').inputValue());
  const maximum = [await maximumOf(card)];
  for (const m of LATER) {
    await setMonths(page, m);
    maximum.push(await maximumOf(card));
  }
  await browser.close();
  if (!maximum.every((m) => m > 0)) throw new Error(`${l.id}: no bid reaches the target at some period, and the script has no sentence for that`);
  return {
    high, hood, inHood, query, example: l.id, price: l.price, months: [months, ...LATER], maximum, baseRate, totalRate: total,
    inRange: inRange(l), fitting: fits.length, updated: data.updated, morning: Number(hour) < 12,
  };
}

// ---- the script ----

const UNITS = 'zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove'.split(' ');
const TENS = '_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa'.split(' ');
const HUNDREDS = '_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos'.split(' ');
function words(n) {
  if (n < 20) return UNITS[n];
  if (n < 100) return TENS[Math.floor(n / 10)] + (n % 10 ? ` e ${UNITS[n % 10]}` : '');
  if (n === 100) return 'cem';
  if (n < 1000) return HUNDREDS[Math.floor(n / 100)] + (n % 100 ? ` e ${words(n % 100)}` : '');
  if (n < 1e6) {
    const head = Math.floor(n / 1000);
    const rest = n % 1000;
    return (head === 1 ? 'mil' : `${words(head)} mil`) + (rest ? `${rest < 100 || rest % 100 === 0 ? ' e' : ''} ${words(rest)}` : '');
  }
  const head = Math.floor(n / 1e6);
  return `${words(head)} ${head === 1 ? 'milhão' : 'milhões'}${n % 1e6 ? ` ${words(n % 1e6)}` : ''}`;
}
const br = (n) => n.toLocaleString('pt-BR');

/** Money to the nearest thousand, with "cerca de" whenever that changed it. */
function reais(n) {
  const near = n >= 10000 ? Math.round(n / 1000) * 1000 : n;
  const hedge = near === n ? '' : 'cerca de ';
  const short = near >= 10000 && near < 1e6 ? `R$ ${br(near / 1000)} mil` : `R$ ${br(near)}`;
  const whole = near >= 1e6 && near % 1e6 === 0 ? ' de' : '';
  return { text: hedge + short, say: `${hedge}${words(near)}${whole} reais` };
}


const rate = (text) => {
  const [whole, part] = text.replace('%', '').split(',').map(Number);
  return `${words(whole)}${part === undefined ? '' : ` vírgula ${words(part)}`} por cento`;
};

function script(f) {
  const l = byId.get(f.example);
  const min = reais(l.price);
  const appraisal = reais(l.appraisal);
  const max = f.maximum.map(reais);
  const area = Math.round(l.area_private || l.area_total);
  const house = l.kind === 'casa';
  const thing = `${house ? 'uma casa' : 'um apartamento'} de ${br(area)} m²`;
  const spokenThing = `${house ? 'uma casa' : 'um apartamento'} de ${words(area)} metros quadrados`;
  const sale = l.modality === 'judicial' ? 'É um leilão judicial, ou seja, por ordem de um juiz.'
    : 'É um leilão extrajudicial, ou seja, sem juiz, a pedido do credor.';
  const court = l.modality === 'judicial' ? 'o valor fixado no processo' : 'o valor dado pelo vendedor';
  const occupancy = l.occupancy === 'livre' ? 'O anúncio informa que o imóvel está desocupado.'
    : l.occupancy === 'ocupado' ? 'O anúncio informa que o imóvel está ocupado.'
      : 'O anúncio não diz se está ocupado: é preciso confirmar.';
  const hood = `${/^(Barra|Gávea|Lagoa)/.test(f.hood) ? 'Na' : /^(Flamengo|Leblon|Recreio|Joá|Leme|Itanhangá)/.test(f.hood) ? 'No' : 'Em'} ${f.hood}`;
  const trend = (a, b) => (b < a ? 'cai para' : b > a ? 'sobe para' : 'fica em');
  // Said once, at the first period whose maximum does not reach the minimum.
  const first = f.maximum.findIndex((m) => m < l.price);
  // Rounds with different minimums are both said; the price on the card is one round's.
  const { rounds, staged, now } = roundsOf(l);
  const ordinal = ['primeira', 'segunda', 'terceira'];
  const ofNow = staged ? ` da ${now.n}ª data` : '';
  const sayOfNow = staged ? ` da ${ordinal[now.n - 1]} data` : '';
  const told = staged && rounds.map((r, i) => {
    const value = reais(r.min);
    const past = r.date.slice(0, 10) < f.updated.slice(0, 10);
    const [text, say] = [`Na ${r.n}ª`, `Na ${ordinal[r.n - 1]}`];
    return i === 0 ? { text: `${text} data, o mínimo ${past ? 'era' : 'é'} ${value.text}`, say: `${say} data, o mínimo ${past ? 'era' : 'é'} ${value.say}` }
      : { text: `n${text.slice(1)}, ${value.text}`, say: `n${say.slice(1)}, ${value.say}` };
  });
  const under = (i, spoken) => (i === first ? `, abaixo do lance mínimo${spoken ? sayOfNow : ofNow}` : '');
  // Already short at the first period: say so before anything else about it, so it cannot pass for a good deal.
  const short = first === 0;
  const cue = (id, text, say = text) => ({ id, text, say });
  // The listing's alerts raise the target.
  const alert = f.totalRate === f.baseRate ? { text: '', say: '' }
    : { text: `; com o alerta deste anúncio, ${f.totalRate}`, say: `; com o alerta deste anúncio, ${rate(f.totalRate)}` };
  const minimumLabel = staged ? `lance mínimo na ${now.n}ª data` : 'lance mínimo';
  Object.assign(f, { staged, minimumLabel });
  return [
    { id: 'problem', drawn: true, cues: [
      cue('p1', 'Antes de um lance, é preciso juntar anúncios, ler documentos e fazer contas.'),
      cue('p2', 'É a lição de casa de um intermediário.'),
    ] },
    { id: 'alto', kicker: 'Alto padrão Rio', cues: [
      cue('a1', `Esta ferramenta faz boa parte dessa lição ${f.morning ? 'toda manhã' : 'todo dia'}.`),
      cue('a2', `Alto padrão Rio: ${br(f.high)} apartamentos e casas.`, `Alto padrão Rio: ${words(f.high)} apartamentos e casas.`),
    ] },
    { id: 'barra', kicker: f.hood, cues: [
      cue('b1', `${hood}, são ${br(f.inHood)}.`, `${hood}, são ${words(f.inHood)}.`),
      staged ? cue('b2', `${house ? 'Esta casa' : 'Este apartamento'} tem ${br(area)} m². ${told.map((r) => r.text).join('; ')}.`,
        `${house ? 'Esta casa' : 'Este apartamento'} tem ${words(area)} metros quadrados. ${told.map((r) => r.say).join('; ')}.`)
        : cue('b2', `Este é ${thing}. Lance mínimo, o menor aceito: ${min.text}.`, `Este é ${spokenThing}. Lance mínimo, o menor aceito: ${min.say}.`),
    ] },
    { id: 'listing', kicker: 'O anúncio por dentro', cues: [
      cue('c1', sale),
      cue('c2', `Avaliação, ${court}: ${appraisal.text}.`, `Avaliação, ${court}: ${appraisal.say}.`),
      cue('c3', occupancy),
    ] },
    { id: 'months', kicker: 'Lance máximo', cues: [
      cue('s1', `O lance máximo é o teto para render ${f.baseRate} ao mês${alert.text}.`,
        `O lance máximo é o teto para render ${rate(f.baseRate)} ao mês${alert.say}.`),
      short ? cue('s3', `Atenção: em ${f.months[0]} meses, o teto é de ${max[0].text}${under(0)}. A conta não fecha.`,
        `Atenção: em ${words(f.months[0])} meses, o teto é de ${max[0].say}${under(0, true)}. A conta não fecha.`)
        : cue('s3', `Vendendo em ${f.months[0]} meses: ${max[0].text}.`, `Vendendo em ${words(f.months[0])} meses: ${max[0].say}.`),
      { ...cue('s4', `Em ${f.months[1]} meses, ${trend(f.maximum[0], f.maximum[1])} ${max[1].text}${under(1)}.`,
        `Em ${words(f.months[1])} meses, ${trend(f.maximum[0], f.maximum[1])} ${max[1].say}${under(1, true)}.`), arrives: f.months[1] },
      { ...cue('s5', `Em ${f.months[2]} meses, ${max[2].text}${under(2)}.`, `Em ${words(f.months[2])} meses, ${max[2].say}${under(2, true)}.`), arrives: f.months[2] },
    ] },
    { id: 'registry', kicker: 'Matrícula', cues: [
      cue('m1', 'A matrícula é o registro do imóvel no cartório. O número está aqui.'),
      cue('m2', 'O botão Pedir matrícula leva ao site oficial dos cartórios.'),
    ] },
    { id: 'close', drawn: true, cues: [
      cue('e1', 'Estimativas não são garantia.'),
      cue('e2', 'Leia o edital, que traz as regras do leilão, e a matrícula antes de dar um lance.'),
    ] },
  ];
}

// ---- capture: one frame per 1/30 s of video, whatever the screenshot costs ----

const ease = (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);

class Camera {
  constructor(page, dir, timed) {
    Object.assign(this, { page, dir, timed, n: 0, last: null, watch: null, states: [] });
  }
  get t() { return this.n / FPS; }
  file(n) { return path.join(this.dir, `${String(n).padStart(5, '0')}.jpg`); }
  async shot() {
    // Never record a half-loaded or broken photo.
    let missing;
    for (let i = 0; this.timed && i < 100; i++) {
      missing = await this.page.evaluate(() => [...document.images].find((img) => {
        const box = img.getBoundingClientRect();
        if (!img.checkVisibility() || !box.width || box.bottom < 0 || box.top > innerHeight || box.right < 0 || box.left > innerWidth) return false;
        img.loading = 'eager';
        return !(img.complete && img.naturalWidth > 0);
      })?.src);
      if (!missing) break;
      await sleep(100);
    }
    if (missing) throw new Error(`a photo did not load: ${missing}`);
    const bad = this.timed && await this.page.evaluate(forbidden);
    if (bad) throw new Error(`on screen at frame ${this.n}, ${bad}`);
    // Read and pictured while the page's clock stands still, so the two cannot differ.
    if (this.watch) this.states[this.n] = await this.watch();
    this.last = this.file(this.n);
    await this.page.screenshot({ path: this.last, type: 'jpeg', quality: 94, caret: 'hide' });
    this.n += 1;
    if (this.timed) await this.page.clock.runFor(1000 / FPS);
  }
  async repeat(count) {
    for (let i = 0; i < count; i++) {
      if (this.watch) this.states[this.n] = this.states[this.n - 1];
      await link(this.last, this.file(this.n++));
    }
    if (this.timed && count > 0) await this.page.clock.runFor((count * 1000) / FPS);
  }
  /** Stand still until the given second of the scene. */
  async until(second) {
    let left = Math.round(second * FPS) - this.n;
    while (left > 0) {
      await this.shot(); // twice a second is enough to notice the page changing on its own
      const same = Math.min(left - 1, 14);
      await this.repeat(same);
      left -= same + 1;
    }
  }
  /** A resting fingertip, for dragging; null lifts it. */
  async finger(x, y) {
    await this.page.evaluate(([px, py]) => {
      let el = document.getElementById('rec-tap');
      if (px === null) return el?.remove();
      el ??= document.body.appendChild(Object.assign(document.createElement('div'), { id: 'rec-tap' }));
      el.style.cssText = `position:fixed;z-index:2147483647;pointer-events:none;border-radius:50%;left:${px - 19}px;top:${py - 19}px;width:38px;height:38px;background:rgba(245,184,65,.7);border:3px solid rgba(20,24,23,.85);box-shadow:0 0 0 2px #fff`;
    }, [x, y ?? 0]);
  }
  async animate(seconds, step) {
    const frames = Math.max(1, Math.round(seconds * FPS));
    for (let i = 1; i <= frames; i++) {
      await step(i / frames);
      await this.shot();
    }
  }
  async scroll(to, seconds) {
    const from = await this.page.evaluate(() => scrollY);
    const end = await this.page.evaluate((y) => Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight)), to);
    await this.animate(seconds, (p) => this.page.evaluate((y) => scrollTo(0, y), from + (end - from) * ease(p)));
  }
  /** Draw a finger, check it is over the target, then really tap it. */
  async tap(target, { then } = {}) {
    // A chip out of sight in a sideways row is swiped into view first.
    const swipe = await target.evaluate((el) => {
      const row = el.parentElement;
      const [a, b] = [el.getBoundingClientRect(), row.getBoundingClientRect()];
      if (row.scrollWidth <= row.clientWidth || (a.left >= b.left && a.right <= b.right)) return null;
      return { from: row.scrollLeft, to: Math.max(0, row.scrollLeft + a.left - b.left - 40) };
    });
    if (swipe) await this.animate(0.6, (p) => target.evaluate((el, x) => { el.parentElement.scrollLeft = x; }, swipe.from + (swipe.to - swipe.from) * ease(p)));
    const box = await target.boundingBox();
    const x = box.x + box.width / 2;
    const y = box.y + box.height / 2;
    const hit = await target.evaluate((el, [px, py]) => el.contains(document.elementFromPoint(px, py)), [x, y]);
    if (!hit) throw new Error(`tap would miss: ${target} at ${x.toFixed(0)},${y.toFixed(0)}`);
    const dot = (size, fill, ring) => this.page.evaluate(([px, py, s, a, r]) => {
      let el = document.getElementById('rec-tap');
      if (!el) {
        el = document.body.appendChild(document.createElement('div'));
        el.id = 'rec-tap';
      }
      el.style.cssText = `position:fixed;z-index:2147483647;pointer-events:none;border-radius:50%;left:${px - s / 2}px;top:${py - s / 2}px;width:${s}px;height:${s}px;background:rgba(245,184,65,${a});border:3px solid rgba(20,24,23,${r});box-shadow:0 0 0 2px rgba(255,255,255,${r})`;
    }, [x, y, size, fill, ring]);
    await this.animate(0.4, (p) => dot(58 - 24 * ease(p), 0.6 * p, 0.8 * p));
    await dot(30, 0.85, 0.9);
    await this.shot();
    await this.repeat(2);
    await this.page.mouse.click(x, y);
    await then?.();
    await this.animate(0.45, (p) => dot(30 + 60 * ease(p), 0.6 * (1 - p), 0.8 * (1 - p)));
    await this.page.evaluate(() => document.getElementById('rec-tap').remove());
    await this.shot();
  }
}

/** Page offset that puts an element `gap` CSS pixels below the top of the screen. */
const offsetOf = (locator, gap = 12) => locator.evaluate((el, g) => el.getBoundingClientRect().top + scrollY - g, gap);
const jump = (page, y) => page.evaluate((top) => scrollTo(0, top), y);

async function openExample(page, id, sections) {
  const card = cardOf(page, id);
  await card.locator('.lx-actions button').first().click();
  for (const name of sections) await card.locator(`[data-section="${name}"] > summary`).click();
  return card;
}

const RING = '0 0 0 3px #f5b841';
/** Rings the thing being talked about; the previous ring goes. */
async function point(c, second, locator) {
  await c.until(second);
  await c.page.evaluate(() => document.querySelectorAll('[data-rec]').forEach((e) => { e.style.boxShadow = ''; delete e.dataset.rec; }));
  if (locator) {
    await (await need('highlight', locator)).evaluate((e, ring) => { e.style.boxShadow = ring; e.dataset.rec = '1'; }, RING);
  }
  await c.shot();
}
const toElement = async (c, locator, gap, seconds) => c.scroll(await offsetOf(await need('scroll', locator, 'attached'), gap), seconds);

const SCENES = {
  async alto(cam, at) {
    const c = await cam('?p=tudo');
    const { page } = c;
    await c.until(at[1] - 0.4);
    await c.tap(await need('Alto padrão Rio', page.locator('[data-preset="alto"]')));
    await c.until(at[1] + 1.4);
    await toElement(c, page.locator('[data-summary]'), 14, 1.6);
    await c.until(at.end);
  },

  async barra(cam, at, f) {
    const c = await cam('?p=alto', async (page) => jump(page, await offsetOf(page.locator('[data-summary]'), 14)));
    const { page } = c;
    await c.until(0.2);
    await c.scroll(0, 0.8);
    await c.tap(page.locator(`[data-hood="${f.hood}"]`));
    const card = cardOf(page, f.example);
    await need('example listing', card, 'attached');
    await c.until(at[1] - 0.6);
    await toElement(c, card, 12, 2.0);
    await point(c, at[1] + 3.0, f.staged ? card.locator('.lx-date') : card.getByText(br(Math.round(f.price))).first().locator('..'));
    await c.until(at.end);
  },

  async listing(cam, at, f) {
    const c = await cam(f.query, async (page) => jump(page, await offsetOf(cardOf(page, f.example), 12)));
    const card = cardOf(c.page, f.example);
    await point(c, at[0] + 0.2, card.locator('[data-tip]').first());
    await point(c, at[1] + 0.2, card.getByText(/^Avaliação/).first());
    await point(c, at[2] - 1.0, null);
    await c.tap(detailsButton(card));
    // The photos, then what is said about occupancy.
    const gallery = card.locator('[data-section="property"] img');
    await need('photos in the opened listing', gallery.first(), 'attached');
    await toElement(c, gallery.last(), 330, 0.9);
    await c.until(at[2] + 0.2);
    const risks = summaryOf(card, 'risks');
    await toElement(c, risks, 260, 0.8);
    await c.tap(risks);
    await point(c, c.t + 0.1, card.locator('[data-section="risks"] dl > div').filter({ hasText: /ocupa/i }).first());
    await c.until(Math.max(at.end, c.t + 0.9));
  },

  async months(cam, at, f) {
    // The tool's own link to a listing shows it on top of the list, close enough to the slider to see both.
    const c = await cam(`${f.query}#${f.example}`, async (page) => {
      const card = page.locator(`[data-pinned] [data-id="${f.example}"]`);
      await need('linked listing', card.locator('[data-row="hurdle"]'), 'attached');
      await jump(page, await offsetOf(card.locator('[data-row="hurdle"]'), 420));
    });
    const { page } = c;
    const card = page.locator(`[data-pinned] [data-id="${f.example}"]`);
    const box = card.locator('[data-state]').first();
    // From here on every frame records what the page says, and the caption is drawn from that.
    c.watch = async () => ({
      months: Number(await page.locator('[data-hold]').inputValue()),
      maximum: `R$ ${br(await maximumOf(card))}`,
      minimum: `R$ ${br(Math.round(f.price))}`,
      label: f.minimumLabel,
    });
    await point(c, at[0] + 0.5, card.locator('[data-row="hurdle"]'));
    await c.until(at[1] - 0.9);
    await point(c, c.t, null);
    // The card is redrawn at every month, so the ring round its maximum bid is a style, not a mark on one element.
    await page.addStyleTag({ content: `[data-pinned] [data-state]{box-shadow:${RING}}` });
    const slider = await need('months slider', page.locator('[data-hold]'), 'attached');
    await toElement(c, slider, 110, 0.9);
    const together = await box.evaluate((e) => e.getBoundingClientRect().bottom <= innerHeight - 8);
    const home = await page.evaluate(() => scrollY);
    // Drag from one value to the next, reading the card after each month.
    const drag = async (from, to, seconds) => {
      const bar = await slider.boundingBox();
      const { min, max } = await slider.evaluate((e) => ({ min: Number(e.min), max: Number(e.max) }));
      const x = (v) => bar.x + 10 + ((v - min) / (max - min)) * (bar.width - 20);
      const y = bar.y + bar.height / 2;
      if (!(await slider.evaluate((e, [px, py]) => e.contains(document.elementFromPoint(px, py)), [x(from), y]))) throw new Error('the months slider is covered');
      let previous = from;
      await c.finger(x(from), y);
      await c.animate(seconds, async (p) => {
        const value = Math.round(from + (to - from) * ease(p));
        if (value !== previous) {
          previous = value;
          await setMonths(page, value);
        }
        await c.finger(x(value), y);
      });
      await c.finger(null);
      await c.shot();
      // A taller card does not fit with the slider: show it after each change instead.
      if (!together) {
        await toElement(c, box, 300, 0.7);
        await c.until(c.t + 1.0);
        await c.scroll(home, 0.7);
      }
    };
    // Each drag ends as its sentence is due; the sentence and its caption start on the frame the value is reached.
    const cues = f.cues.months;
    for (const i of [1, 2]) {
      await c.until(at[i + 1] - DRAG - 0.15);
      const before = c.n;
      await drag(f.months[i - 1], f.months[i], DRAG);
      const arrived = c.states.findIndex((s, n) => n >= before && s.months === f.months[i]);
      at[i + 1] = arrived / FPS + 0.15;
    }
    await need('maximum bid beside the slider', box);
    at.end = Math.max(at.end, at[3] + cues[3].seconds + TAIL);
    await c.until(Math.max(at.end, c.t + 0.5));
  },

  async registry(cam, at, f) {
    const c = await cam(f.query, async (page) => {
      const card = cardOf(page, f.example);
      await openCard(card);
      await jump(page, await offsetOf(summaryOf(card, 'docs'), 500));
    });
    const card = cardOf(c.page, f.example);
    const summary = summaryOf(card, 'docs');
    await c.until(0.3);
    await c.tap(summary);
    await toElement(c, summary, 110, 0.9);
    const number = card.locator('[data-section="docs"]').getByText(mask(byId.get(f.example).matricula), { exact: true }).first();
    await point(c, at[0] + 2.6, number.locator('..'));
    await point(c, at[1] - 0.2, null);
    const order = await need('Pedir matrícula', card.locator('[data-order="ready"]').getByRole('link', { name: /pedir matrícula/i }));
    // The tap is real, but the page stays: the link is told not to open.
    await order.evaluate((a) => a.addEventListener('click', (event) => { event.preventDefault(); a.dataset.tapped = '1'; }));
    await c.until(at[1] + 0.8);
    await c.tap(order);
    if ((await order.getAttribute('data-tapped')) !== '1') throw new Error('the tap on "Pedir matrícula" did not reach it');
    await c.until(at.end);
  },
};

/** A scene drawn by us: moves for as long as it moves, then holds. */
async function animated(browser, format, html, camera, seconds) {
  const { width, height } = art.FORMATS[format];
  const context = await browser.newContext({ viewport: { width, height } });
  camera.page = await context.newPage();
  await camera.page.setContent(html);
  await camera.page.evaluate(() => document.fonts.ready);
  let previous = '';
  while (camera.n < Math.round(seconds * FPS)) {
    const state = await camera.page.evaluate((t) => { window.render(t); return document.body.innerHTML; }, camera.t);
    if (state === previous) await camera.repeat(1);
    else await camera.shot();
    previous = state;
  }
}

const framesOf = (scene, format) => path.join(BUILD, 'frames', scene.drawn ? `${scene.id}-${format}` : scene.id);

async function capture(scene, audio, facts) {
  // Where each cue starts inside the scene.
  const at = [];
  let t = LEAD;
  for (const cue of scene.cues) {
    if (cue.arrives) t += SETTLE;
    at.push(t);
    cue.seconds = audio.get(cue.id).seconds;
    t += cue.seconds + GAP;
  }
  at.end = t - GAP + TAIL;
  const browser = await chromium.launch();
  try {
    if (scene.drawn) {
      const seconds = scene.id === 'close' ? Math.max(at.end + 0.1, 6.5) : at.end + 0.1;
      for (const format of Object.keys(art.FORMATS)) {
        await mkdir(framesOf(scene, format), { recursive: true });
        const camera = new Camera(null, framesOf(scene, format), false);
        const html = scene.id === 'close' ? art.closeHtml(format, at[1]) : art.problemHtml(format, at);
        await animated(browser, format, html, camera, seconds);
        scene.frames = camera.n;
      }
    } else {
      await mkdir(framesOf(scene), { recursive: true });
      let camera;
      const cam = async (query, prepare) => {
        const page = await open(browser, query, facts.example);
        await prepare?.(page);
        return (camera = new Camera(page, framesOf(scene), true));
      };
      await SCENES[scene.id](cam, at, { ...facts, cues: { [scene.id]: scene.cues } });
      await camera.until(at.end);
      scene.frames = camera.n;
      scene.states = camera.watch ? camera.states : null;
    }
  } catch (error) {
    error.message = `scene "${scene.id}": ${error.message}`;
    throw error;
  } finally {
    await browser.close();
  }
  scene.cues.forEach((cue, i) => { cue.at = at[i]; });
  for (const [i, cue] of scene.cues.entries()) {
    if (i && scene.cues[i - 1].at + scene.cues[i - 1].seconds > cue.at) throw new Error(`scene "${scene.id}": "${cue.id}" starts before the sentence ahead of it ends`);
  }
  if (scene.id === 'months') {
    // The maximum bids the narration says must be the ones the slider was recorded showing.
    facts.maximum.forEach((maximum, i) => {
      const frame = Math.round((at[i + 1] - 0.15) * FPS);
      const shown = scene.states[frame];
      if (shown?.months !== facts.months[i] || shown.maximum !== `R$ ${br(maximum)}` || !scene.cues[i + 1].text.includes(reais(maximum).text)) {
        throw new Error(`the narration says ${br(maximum)} at ${facts.months[i]} months; the recorded page shows ${shown?.maximum} at ${shown?.months}`);
      }
    });
  }
  log(`captured ${scene.id}: ${(scene.frames / FPS).toFixed(1)} s`);
}

// ---- compose ----

async function still(browser, format, html, file, transparent = true) {
  const { width, height, phone } = art.FORMATS[format];
  const page = await browser.newPage({ viewport: { width, height } });
  await page.setContent(html);
  await page.evaluate(() => document.fonts.ready);
  // Text that spills out of its sheet would be cut, and a caption must not cover the phone: refuse to build.
  const bad = await page.evaluate(([w, h, box, beside]) => [...document.querySelectorAll('.paper')].some((p) => {
    const r = p.getBoundingClientRect();
    const spills = r.top < 0 || r.left < 0 || r.right > w || r.bottom > h || p.scrollHeight > p.clientHeight + 1 || p.scrollWidth > p.clientWidth + 1;
    return spills || (beside && r.right > box.x - 16 && r.bottom > box.y - 16);
  }), [width, height, phone, html.includes('data-beside')]);
  if (bad) throw new Error(`caption does not fit: ${file}`);
  const box = await page.evaluate(() => {
    const r = document.querySelector('.paper')?.getBoundingClientRect();
    return r && { x: Math.ceil(r.left) + 2, y: Math.ceil(r.top) + 2, w: Math.floor(r.width) - 6, h: Math.floor(r.height) - 6 };
  });
  await page.screenshot({ path: file, omitBackground: transparent });
  await page.close();
  return { file, box };
}

/** The sheets of one scene, each with the frames it is on screen. */
async function sheets(browser, scene, format) {
  const file = (name) => path.join(BUILD, `${scene.id}-${format}-${name}.png`);
  const out = { captions: [] };
  if (!scene.drawn) {
    out.under = (await still(browser, format, art.matHtml(), file('under'), false)).file;
    out.over = (await still(browser, format, art.bezelHtml(format), file('over'))).file;
  }
  if (scene.id === 'close') return out; // its own text is the caption
  const starts = scene.cues.map((cue, i) => (i === 0 && !scene.drawn ? 0 : Math.max(0, Math.round((cue.at - 0.15) * FPS))));
  const values = scene.states ?? [];
  const moved = values.flatMap((v, n) => (n && v.maximum + v.months !== values[n - 1].maximum + values[n - 1].months ? [n] : []));
  const changes = [...new Set([...starts, ...moved])].sort((a, b) => a - b);
  for (const [i, from] of changes.entries()) {
    const to = changes[i + 1] ?? scene.frames;
    const cue = scene.cues[Math.max(0, starts.findLastIndex((s) => s <= from))];
    const readout = values[from];
    const html = scene.drawn ? art.stripCaption(format, cue.text) : art.caption(format, { kicker: scene.kicker, text: cue.text, readout });
    const sheet = await still(browser, format, html, file(String(i)));
    out.captions.push({ from, to, file: sheet.file, box: sheet.box, months: readout?.months, maximum: readout?.maximum, text: cue.text });
  }
  return out;
}

const x264 = (crf) => ['-c:v', 'libx264', '-preset', 'medium', '-crf', String(crf), '-pix_fmt', 'yuv420p', '-color_range', 'tv', '-r', String(FPS), '-video_track_timescale', '15360'];

async function segment(scene, format, images, crf) {
  const inputs = [];
  const add = (args) => (inputs.push(args), inputs.length - 1);
  const frames = add(['-framerate', String(FPS), '-i', path.join(framesOf(scene, format), '%05d.jpg')]);
  // Stills are decoded once: overlay keeps showing a one-frame input, and the backdrop is looped in memory.
  const picture = (file) => add(['-framerate', String(FPS), '-i', file]);
  const filters = [];
  let last = 'base';
  if (images.under) {
    const box = art.FORMATS[format].phone;
    filters.push(`[${frames}]scale=${box.w}:${box.h}:flags=lanczos[s]`, `[${picture(images.under)}]loop=loop=-1:size=1,settb=1/${FPS},setpts=N[back]`,
      `[back][s]overlay=${box.x}:${box.y}[base]`, `[base][${picture(images.over)}]overlay=0:0[framed]`);
    last = 'framed';
  } else filters.push(`[${frames}]null[base]`);
  images.captions.forEach(({ file, from, to }, i) => {
    filters.push(`[${last}][${picture(file)}]overlay=0:0:enable='between(n,${from},${to - 1})'[v${i}]`);
    last = `v${i}`;
  });
  filters.push(`[${last}]scale=out_range=limited,format=yuv420p[out]`);
  const out = path.join(BUILD, `${scene.id}-${format}.mp4`);
  await ffmpeg([...inputs.flat(), '-filter_complex', filters.join(';'), '-map', '[out]', '-frames:v', String(scene.frames), ...x264(crf), out]);
  return out;
}

// ---- run ----

log('reading the live page');
const facts = await probe();
log(`facts ${JSON.stringify(facts)}`);
const scenes = script(facts);
await writeFile(path.join(BUILD, 'cues.json'), JSON.stringify(scenes.flatMap((s) => s.cues), null, 1));

log('narration: synthesising and checking three voices');
await run(PYTHON, [path.join(HERE, 'voice.py'), 'speak', BUILD, VOICES, ...voiceArg], { maxBuffer: 1 << 26 });
const voice = JSON.parse(await readFile(path.join(BUILD, 'voice.json')));
for (const [name, take] of Object.entries(voice.takes)) {
  log(`  ${name}: WER ${take.wer}% · ${take.wpm} wpm · ${take.lufs} LUFS · peak ${take.true_peak_db} dBTP · ${take.clipped_samples} clipped`);
}
log(`  using ${voice.best}`);
const audio = new Map(voice.takes[voice.best].files.map((a) => [a.id, a]));

log('capturing scenes in parallel');
await Promise.all(scenes.map((scene) => capture(scene, audio, facts)));

let offset = 0;
const timeline = [];
for (const scene of scenes) {
  for (const cue of scene.cues) timeline.push({ ...cue, start: offset + cue.at, file: audio.get(cue.id).file });
  offset += scene.frames / FPS;
}
if (offset < 60 || offset > 90) throw new Error(`the video would last ${offset.toFixed(1)} s, outside 60–90 s`);
await writeFile(path.join(BUILD, 'timeline.json'), JSON.stringify({ seconds: offset, cues: timeline }, null, 1));
await run(PYTHON, [path.join(HERE, 'voice.py'), 'mix', BUILD]);

const clock = (s) => `00:${String(Math.floor(s / 60)).padStart(2, '0')}:${(s % 60).toFixed(3).padStart(6, '0')}`;
const vtt = `WEBVTT\n\n${timeline.map((c, i) => {
  const next = timeline[i + 1];
  return `${clock(c.start)} --> ${clock(next ? Math.min(c.start + c.seconds + 0.4, next.start - 0.05) : offset)}\n${c.text.replace(/R\$ /g, 'R$\u00a0')}`;
}).join('\n\n')}\n`;

log('composing');
const browser = await chromium.launch();
const sizes = [];
const checked = {};
for (const format of Object.keys(art.FORMATS)) {
  const images = [];
  for (const scene of scenes) images.push(await sheets(browser, scene, format));
  const name = path.join(OUT, `leiloes-demo-${format}`);
  const final = `${name}.mp4`;
  let megabytes;
  // Raise the compression until the file is small enough to send.
  for (const crf of [23, 26, 29]) {
    const segments = await Promise.all(scenes.map((scene, i) => segment(scene, format, images[i], crf)));
    const list = path.join(BUILD, `segments-${format}.txt`);
    await writeFile(list, segments.map((s) => `file '${s}'`).join('\n'));
    const video = path.join(BUILD, `video-${format}.mp4`);
    await ffmpeg(['-f', 'concat', '-safe', '0', '-i', list, '-c', 'copy', video]);
    await ffmpeg(['-i', video, '-i', path.join(BUILD, 'narration.wav'), '-map', '0:v', '-map', '1:a', '-c:v', 'copy',
      '-c:a', 'aac', '-b:a', '128k', '-t', String(offset), '-movflags', '+faststart', final]);
    await ffmpeg(['-i', video, '-map', '0:v', '-c', 'copy', '-movflags', '+faststart', `${name}-sem-voz.mp4`]);
    megabytes = (await stat(final)).size / 1e6;
    if (megabytes < 25) break;
  }
  const months = scenes.findIndex((s) => s.id === 'months');
  checked[format] = {
    segment: path.join(BUILD, `months-${format}.mp4`), frames: framesOf(scenes[months], format), phone: art.FORMATS[format].phone,
    size: [art.FORMATS[format].width, art.FORMATS[format].height],
    sheets: images[months].captions,
  };
  if (megabytes >= 25) throw new Error(`${final} is ${megabytes.toFixed(1)} MB, over 25`);
  await writeFile(`${name}.vtt`, vtt);
  const poster = timeline.find((c) => c.id === 'c2');
  await ffmpeg(['-ss', String(poster.start + 0.3), '-i', final, '-frames:v', '1', '-q:v', '2', `${name}-poster.jpg`]);
  sizes.push(`${final} (${megabytes.toFixed(1)} MB)`);
}
await browser.close();

await writeFile(path.join(BUILD, 'slider.json'), JSON.stringify({ states: scenes.find((s) => s.id === 'months').states, formats: checked }));
log((await run(PYTHON, [path.join(HERE, 'check.py'), BUILD])).stdout.trim());

const sound = JSON.parse(await readFile(path.join(BUILD, 'mix.json')));
log(`done: ${offset.toFixed(1)} s · ${sound.lufs} LUFS, peak ${sound.true_peak_db} dBTP, ${sound.clipped_samples} clipped\n  ${sizes.join('\n  ')}`);
