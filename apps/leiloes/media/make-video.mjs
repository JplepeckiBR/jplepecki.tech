// Records the live auction tool and builds the demo video. See README.md.
//   node apps/leiloes/media/make-video.mjs [--voice cadu|faber|jeff] [--listing ID] [--appraised YEAR] [--cover X,Y,W,H] [--early DAYS]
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
import { levelWith, roundsOf, longestThatFits } from './rules.mjs';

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
// Read by a person in the notice: the year of an appraisal that will be updated before the auction.
const appraised = process.argv.includes('--appraised') ? Number(process.argv[process.argv.indexOf('--appraised') + 1]) : null;
if (appraised !== null && !(appraised > 2000 && appraised < 2100)) throw new Error('--appraised needs a year');
if (appraised && !forced) throw new Error('--appraised is about one listing: give --listing too');
// Seen by a person in the example's first photo: the part that shows a house or flat number, in fractions of the picture.
// From the notice: in the first DAYS days, only an offer at the full appraisal closes a direct sale.
const EARLY = process.argv.includes('--early') ? Number(process.argv[process.argv.indexOf('--early') + 1]) : null;
if (EARLY !== null && !(Number.isInteger(EARLY) && EARLY > 0 && forced)) throw new Error('--early needs whole days, read in the notice of the --listing');
const cover = process.argv.includes('--cover') ? process.argv[process.argv.indexOf('--cover') + 1].split(',').map(Number) : null;
if (cover && !(cover.length === 4 && cover.every((n) => n >= 0 && n <= 1))) throw new Error('--cover needs X,Y,W,H between 0 and 1');
if (cover && !forced) throw new Error('--cover is about one photo: give --listing too');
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

const PHONE_VIEW = { viewport: { width: 390, height: 700 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true };
const LATER = [36, 48]; // months the slider moves to when the listing fits; when it does not, see probe()
const DRAG = 0.8; // seconds the finger takes between two of them
const SETTLE = 0.35; // added to the pause for it: the drag starts while the sentence before is ending

const streets = Object.fromEntries(data.listings.map((l) => [l.id, streetName(l.address)]));
const matriculas = data.listings.map((l) => l.matricula).filter(Boolean);
const mask = (matricula) => `${matricula.slice(0, -3)}•••`;

/**
 * Runs in the page, on the recording only: the video does not point at one front door. An address keeps its street
 * and neighbourhood; the complement, condominium, CEP and court case rows go; a matrícula number loses its last three
 * digits. The page redraws itself, so every change is cleaned as it happens.
 */
function redact([streets, numbers]) {
  const known = new Set(numbers);
  const set = (element, text, gone = element) => {
    if (!element) return;
    if (!text) gone.remove();
    else if (element.firstChild.nodeValue !== text) element.firstChild.nodeValue = text;
  };
  const clean = () => {
    for (const screen of document.querySelectorAll('.lx-detail[data-id]')) {
      const street = streets[screen.dataset.id];
      // Under the title: the address or the building's name when there is one, then the facts ("Apartamento · 60 m²").
      const lines = screen.querySelectorAll('.lx-detail__title .lx-meta');
      if (lines.length > 1) set(lines[0], street);
      for (const row of screen.querySelectorAll('[data-section="property"] dl > div, [data-section="auction"] dl > div')) {
        const label = row.querySelector('dt')?.textContent ?? '';
        if (/^(complemento|condomínio|cep|processo)$/i.test(label)) row.remove();
        else if (/^endereço/i.test(label)) set(row.querySelector('dd'), street, row);
      }
    }
    for (const value of document.querySelectorAll('[data-section="auction"] *')) {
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
    const label = element.closest('[data-section] dl > div')?.querySelector('dt')?.textContent ?? '';
    const title = element.closest('.lx-detail__title .lx-meta');
    const address = (!!title && !/^(?:apartamento|casa)\b.*m²/i.test(title.textContent))
      || (/^endereço/i.test(label) && !!element.closest('dd') && !element.closest('.lx-from'));
    if (/^processo$/i.test(label)) return `a court case: "${element.textContent}"`;
    if (!address && element.closest('[data-section="return"]')) continue; // the source of the price, not an address
    const stray = window.strayNumber(node.nodeValue, address)
      ?? node.nodeValue.match(/\b(?:apto?\.?|apartamento|bloco|lote|quadra)[ \t]*\d.*/i)?.[0];
    if (stray) return `a number in an address: "${stray}"`;
  }
  return null;
}

/** The example's first photo with the covered part blurred, as the recorded page receives it. */
async function coveredPhoto(url) {
  const [from, to] = [path.join(BUILD, 'photo'), path.join(BUILD, 'photo-covered.jpg')];
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`the example's photo: HTTP ${answer.status}`);
  await writeFile(from, Buffer.from(await answer.arrayBuffer()));
  const [x, y, w, h] = cover;
  await ffmpeg(['-i', from, '-filter_complex', `[0]split[a][b];[b]crop=iw*${w}:ih*${h}:iw*${x}:ih*${y},gblur=sigma=14[c];[a][c]overlay=W*${x}:H*${y}`, '-frames:v', '1', '-q:v', '2', to]);
  return readFile(to);
}
const covered = cover && { url: byId.get(forced)?.photos?.[0], body: await coveredPhoto(byId.get(forced)?.photos?.[0]) };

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
  if (covered) await page.route(covered.url, (route) => route.fulfill({ contentType: 'image/jpeg', body: covered.body }));
  // The first visit's "how to read a row" note would push everything down.
  await context.addInitScript(() => localStorage.setItem('leiloes.v2.dica', 'true'));
  await page.goto(SITE + query, { waitUntil: 'load' });
  await need('page load', page.locator('[data-list] > li[data-id], [data-hoje] .lx-row, .lx-detail[data-id]').filter({ visible: true }).first());
  if (keep) await page.addStyleTag({ content: `[data-id]:not([data-id="${keep}"]) img{filter:blur(2px)}` });
  // The floating explanation boxes stay shut: a tap or a resting pointer would otherwise open one over the card.
  await page.addStyleTag({ content: '.lx-tip{display:none!important}*,*::before,*::after{transition:none!important;animation:none!important;scroll-behavior:auto!important}' });
  await page.evaluate(() => document.fonts.ready);
  return page;
}

const screenOf = (page, id) => page.locator(`.lx-detail[data-id="${id}"]`);
const plain = (text) => text.replace(/\s+/g, ' ');

const summaryOf = (screen, section) => screen.locator(`[data-section="${section}"] > summary`);
const sliderOf = (screen) => screen.locator('.lx-hero__slider input');
/** Sets the months slider the way a finger does: the page's own input handler reacts. */
async function setMonths(page, slider, months) {
  await slider.evaluate((el, v) => {
    el.value = String(v);
    el.dispatchEvent(new Event('input', { bubbles: true }));
  }, months);
  await page.clock.runFor(400);
}
/** The maximum bid: as the page writes it ("R$ 393 mil"), and to the real behind it. */
async function maximumOf(screen) {
  const box = await need('maximum bid', screen.locator('[data-max]'), 'attached');
  const [exact, text] = await box.evaluate((el) => [Number(el.dataset.max), el.textContent]);
  return { exact, text: plain(text) };
}

/** A loaded photo inside the card: the step "show the photos" needs one. */
async function photoOf(card) {
  await card.scrollIntoViewIfNeeded();
  for (let i = 0; i < 60; i++) {
    const ok = await card.evaluate((el) => [...el.querySelectorAll('img')].some((img) => {
      img.loading = 'eager';
      return img.classList.contains('is-in') && img.naturalWidth > 200; // the page shows a photo only from then on
    }));
    if (ok) return true;
    await sleep(150);
  }
  return false;
}

// ---- read the numbers off the page, and pick the example listing by rule ----

/** What the narration has words for. Its warnings are told; one it cannot explain rules the listing out. */
const ALERTS = {
  penhora_parcial: 'Atenção: a penhora, bloqueio da Justiça, só atinge parte. Confirme o que está à venda.',
  fracao: 'Atenção: está à venda só uma parte do imóvel.',
  direitos: 'Atenção: vendem-se direitos, não a propriedade.',
  acao_judicial: 'Atenção: há uma ação judicial sobre o imóvel.',
  recurso_pendente: 'Atenção: há recurso pendente, e a venda pode ser desfeita.',
  outro_leilao: 'Atenção: o imóvel também foi a leilão em outro processo.',
};
/** How the page's own tag for each of them starts. */
const ALARM_TAG = { penhora_parcial: /^A penhora/, fracao: /parte|fração/i, direitos: /direitos/i, acao_judicial: /ação/i, recurso_pendente: /recurso/i, outro_leilao: /outro/i };
const TOLD_BY_THE_PAGE = ['preco_divergente', 'data_divergente', 'area_divergente', 'avaliacao_atualizada', 'sujeito_aprovacao'];
const usable = (l) => ['apartamento', 'casa'].includes(l.kind) && ['judicial', 'extrajudicial'].includes(l.modality)
  && (l.area_private || l.area_total) && l.neighbourhood && l.appraisal && l.price
  && (!l.sale || ['leilao', 'venda_direta'].includes(l.sale)) && (l.flags ?? []).every((f) => ALERTS[f] || TOLD_BY_THE_PAGE.includes(f))
  && l.matricula && l.cartorio && l.photos?.length && roundsOf(l);
const HOJE = '[data-hoje]';
const cardOf = (page, id) => page.locator(`${HOJE} .lx-list > li[data-id="${id}"]`);

async function probe() {
  const browser = await chromium.launch();
  const page = await open(browser, '');
  const hour = new Intl.DateTimeFormat('en-GB', { timeZone: 'America/Sao_Paulo', hour: '2-digit', hourCycle: 'h23' }).format(new Date(data.updated));
  const headline = plain(await (await need('the headline of Hoje', page.locator(`${HOJE} h1`))).innerText());
  const none = /nenhum imóvel do seu perfil cabe/i.test(headline);
  const fitting = none ? 0 : Number(headline.match(/há (\d+) imóve/i)?.[1]);
  if (!Number.isInteger(fitting)) throw new Error(`cannot read how many fit in "${headline}"`);
  // "Seu perfil: R$ 4,0 mi a R$ 15,0 mi, 15 bairros de alto padrão. mudar"
  const line = plain(await (await need('the profile', page.locator('[data-profile-line]'))).innerText());
  const [, from, to, hoods] = line.match(/R\$ ([\d,]+) mi a R\$ ([\d,]+) mi, (\d+) bairros de alto padrão/) ?? [];
  if (!hoods) throw new Error(`cannot read the profile in "${line}"`);
  const profile = { from: Number(from.replace(',', '.')), to: Number(to.replace(',', '.')), hoods: Number(hoods) };
  const followed = Number(await page.locator(`${HOJE} .lx-stat strong`).first().innerText());
  const unpriced = Number(await page.locator('[data-unpriced]').getAttribute('data-unpriced', { timeout: 1000 }).catch(() => 0));
  const cards = await page.$$eval(`${HOJE} .lx-list > li[data-id]`, (rows) => rows.map((row) => row.dataset.id));
  let l;
  for (const id of forced ? [forced] : cards) {
    const candidate = byId.get(id);
    if (!cards.includes(id) || !candidate || !usable(candidate) || !(forced || /^(Barra da Tijuca|Leblon)$/.test(candidate.neighbourhood))) continue;
    if (await photoOf(cardOf(page, id))) { l = candidate; break; }
  }
  if (!l) throw new Error(`${forced ?? 'no listing in Barra or Leblon'}: not on a card of Hoje (${cards.join(', ')}) with area, appraisal, matrícula, cartório, a photo and only warnings the script can explain`);
  const hood = l.neighbourhood;

  await cardOf(page, l.id).locator('a').click();
  const screen = await need('the property screen', screenOf(page, l.id));
  for (const section of ['return', 'auction']) await (await need(`section ${section}`, summaryOf(screen, section))).click();
  await (await need('how the maximum bid is worked out', screen.locator('.lx-math > summary'))).click();
  // What the narration says about the listing, against the words the page shows.
  const auction = plain(await screen.locator('[data-section="auction"]').innerText());
  const shows = (value, what) => {
    if (!auction.includes(`R$ ${br(Math.round(value))}`)) throw new Error(`the page does not show the ${what}`);
  };
  shows(l.appraisal, 'appraisal');
  shows(l.price, 'minimum bid');
  for (const round of l.rounds ?? []) if (round.min) shows(round.min, `minimum of round ${round.n}`);
  const area = `${br(Math.round(l.area_private || l.area_total))} m²`;
  if (!plain(await screen.locator('.lx-detail__title').innerText()).includes(area)) throw new Error(`the page does not show the area ${area}`);
  const sale = plain(await (await need('sale type', screen.locator('.lx-detail__line'))).innerText());
  const direct = l.sale === 'venda_direta';
  if (direct !== /^venda direta/i.test(sale)) throw new Error(`the page shows the sale as "${sale}", the data says ${l.sale}`);
  const judged = direct ? l.modality : /extrajudicial/i.test(sale) ? 'extrajudicial' : /\bjudicial\b/i.test(sale) ? 'judicial' : null;
  if (judged !== l.modality) throw new Error(`the page shows the sale as ${judged}, the data says ${l.modality}`);
  const stated = plain(await (await need('occupancy', occupancyOf(screen, l))).innerText());
  const expected = { livre: /^desocupado/i, ocupado: /^ocupado/i }[l.occupancy] ?? /ocupação não informada/i;
  if (!expected.test(stated)) throw new Error(`the page shows occupancy "${stated}", the data says ${l.occupancy ?? 'nothing'}`);
  const hurdle = screen.locator('[data-row="hurdle"]');
  const label = plain(await (await need('monthly target', hurdle.locator('th'))).innerText());
  const total = plain(await hurdle.locator('td').innerText()).trim();
  const baseRate = label.match(/\d+(,\d+)?%/)?.[0] ?? (/\+/.test(label) ? null : total);
  if (!baseRate) throw new Error(`cannot read the base monthly target in "${label}"`);
  // "Meta ao mês: 1,1% + 2 alertas × 0,2%"
  const alerts = Number(label.match(/(\d+) alertas?/)?.[1] ?? 0);
  if (!!alerts !== (baseRate !== total)) throw new Error(`cannot read how many alerts raise the target in "${label}"`);
  // What the maximum rests on: the resale value and the renovation the page assumes.
  const amount = async (row) => Number(plain(await (await need(`"${row}" in the calculation`, screen.locator(`.lx-math [data-row="${row}"] td`))).innerText()).replace(/\D/g, ''));
  const resale = await amount('market');
  const renovation = await amount('renovation');
  const slider = await need('months slider', sliderOf(screen));
  const months = Number(await slider.inputValue());
  const maximum = [(await maximumOf(screen)).exact];
  let later = LATER;
  let fitsUntil = null;
  let never = false; // no period on the slider makes the price fit
  if (levelWith(maximum[0], l.price)) later = [12, LATER[0]]; // one step each way from the minimum, the worse one last
  else if (maximum[0] < l.price) {
    const range = await slider.evaluate((e) => ({ min: Number(e.min), max: Number(e.max), step: Number(e.step) || 1 }));
    const all = [];
    for (let m = range.min; m <= range.max; m += range.step) {
      await setMonths(page, slider, m);
      all.push([m, (await maximumOf(screen)).exact]);
    }
    fitsUntil = longestThatFits(all, l.price);
    if (fitsUntil) later = [LATER[0], fitsUntil];
    else if (all.every(([, value]) => value < l.price)) [never, later] = [true, [12, LATER[0]]]; // the best case, then a worse one
  }
  for (const m of later) {
    await setMonths(page, slider, m);
    maximum.push((await maximumOf(screen)).exact);
  }
  const confidence = plain(await (await need('confidence', screen.locator('.lx-hero__conf'))).innerText()).match(/^Confiança (alta|média|baixa)/)?.[1];
  if (!confidence) throw new Error('cannot read how sure the estimate is');
  await browser.close();
  if (!maximum.every((m) => m > 0)) throw new Error(`${l.id}: no bid reaches the target at some period, and the script has no sentence for that`);
  return {
    profile, followed, fitting, unpriced, resale, renovation, confidence, hood, example: l.id, price: l.price, months: [months, ...later], fitsUntil, never, maximum, baseRate, totalRate: total, alerts, direct,
    updated: data.updated, morning: Number(hour) < 12,
  };
}

/** Where the page says it: a tag under the title when it is known, a warning among the costs when it is not. */
const occupancyOf = (screen, l) => (l.occupancy ? screen.locator('.lx-tags li') : screen.locator('[data-section="return"] .lx-flags li'))
  .filter({ hasText: /ocupa/i }).first();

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
  return `${words(head)} ${head === 1 ? 'milhão' : 'milhões'}${n % 1e6 ? `${joined(n % 1e6)} ${words(n % 1e6)}` : ''}`;
}
/** "quatro milhões e quinhentos mil", but "dois milhões quinhentos e dez mil". */
const joined = (rest) => { const last = rest % 1000 || rest / 1000; return (rest < 1000 || rest % 1000 === 0) && (last < 100 || last % 100 === 0) ? ' e' : ''; };
const br = (n) => n.toLocaleString('pt-BR');

/** Money as the page shortens it (to the thousand, or to ten thousand over a million), with "cerca de" when that changed it. */
function reais(n) {
  const step = n >= 999500 ? 10000 : n >= 10000 ? 1000 : 1;
  const near = Math.round(n / step) * step;
  const hedge = near === n ? '' : 'cerca de ';
  const short = near >= 1e6 ? `R$ ${br(near / 1e6)} ${near < 2e6 ? 'milhão' : 'milhões'}` : near >= 10000 ? `R$ ${br(near / 1000)} mil` : `R$ ${br(near)}`;
  const whole = near >= 1e6 && near % 1e6 === 0 ? ' de' : '';
  return { text: hedge + short, say: `${hedge}${words(near)}${whole} reais` };
}

const bare = (n) => { const { text, say } = reais(n); return { text: text.replace('cerca de ', ''), say: say.replace('cerca de ', '') }; };

const rate = (text) => {
  const [whole, part] = text.replace('%', '').split(',').map(Number);
  return `${words(whole)}${part === undefined ? '' : ` vírgula ${words(part)}`} por cento`;
};

function script(f) {
  const l = byId.get(f.example);
  const min = reais(l.price);
  const appraisal = reais(l.appraisal);
  // The card says "estimado" and "≈" beside these, and the sentence before them says they are an estimate.
  const max = f.maximum.map(bare);
  const nearest = f.resale >= 1e6 ? Math.round(f.resale / 1e5) * 1e5 : f.resale; // an estimate this loose needs no more figures
  const resale = nearest === f.resale ? reais(f.resale) : { text: `cerca de ${bare(nearest).text}`, say: `cerca de ${bare(nearest).say}` };
  const area = Math.round(l.area_private || l.area_total);
  const house = l.kind === 'casa';
  const sale = f.direct ? `Venda direta${l.modality === 'judicial' ? ' autorizada pela Justiça' : ''}: não é leilão, é por proposta.`
    : l.modality === 'judicial' ? 'É um leilão judicial: por ordem de um juiz.'
    : 'É um leilão extrajudicial: sem juiz, a pedido do credor.';
  const court = l.modality === 'judicial' ? 'Avaliação no processo' : 'Avaliação do vendedor';
  const occupancy = l.occupancy === 'livre' ? 'O anúncio diz que está desocupado.'
    : l.occupancy === 'ocupado' ? 'O anúncio diz que está ocupado.'
      // More months to sell, for getting someone out, is what lowers the maximum bid.
      : `O anúncio não diz se está ocupado.${f.maximum[1] < f.maximum[0] ? ' Se houver alguém morando, o lance máximo cai.' : ''}`;
  const place = `${/^(Barra|Gávea|Lagoa)/.test(f.hood) ? 'na' : /^(Flamengo|Leblon|Recreio|Joá|Leme|Itanhangá)/.test(f.hood) ? 'no' : 'em'} ${f.hood}`;
  const trend = (a, b) => (b < a ? 'cai para' : b > a ? 'sobe para' : 'fica em');
  // Said once, at the first period whose maximum does not reach the minimum.
  const first = f.maximum.findIndex((m) => m < l.price && !levelWith(m, l.price));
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
  const under = (i, spoken) => (i === first ? `, abaixo do ${f.direct ? 'preço' : `lance mínimo${spoken ? sayOfNow : ofNow}`}` : '');
  // Already short at the first period: say so before anything else about it, so it cannot pass for a good deal.
  const short = first === 0;
  const level = levelWith(f.maximum[0], l.price);
  const cue = (id, text, say = text) => ({ id, text, say });
  // The listing's alerts raise the target.
  const alert = f.totalRate === f.baseRate ? { text: '', say: '' }
    : { text: `; pelos riscos deste imóvel, ${f.totalRate}`, say: `; pelos riscos deste imóvel, ${rate(f.totalRate)}` };
  const floor = f.direct ? 'preço' : 'mínimo';
  const minimumLabel = f.direct ? 'preço mínimo' : staged ? `lance mínimo na ${now.n}ª data` : 'lance mínimo';
  const alarm = (l.flags ?? []).map((flag) => ALERTS[flag]).find(Boolean);
  const n = (count, one, many) => (count === 1 ? one : many);
  const { from, to, hoods } = f.profile;
  const range = (write) => `de R$ ${write(from)} a ${write(to)} milhões`;
  if (!Number.isInteger(from) || !Number.isInteger(to)) throw new Error('the script says the profile in whole millions');
  const left = f.unpriced ? ` ${n(f.unpriced, 'Um ficou', `${br(f.unpriced)} ficaram`)} sem estimativa.` : '';
  const sayLeft = f.unpriced ? ` ${n(f.unpriced, 'Um ficou', `${words(f.unpriced)} ficaram`)} sem estimativa.` : '';
  Object.assign(f, { staged, minimumLabel });
  return [
    { id: 'problem', drawn: true, cues: [
      cue('p1', 'Antes de um lance, é preciso juntar anúncios, ler documentos e fazer contas.'),
    ] },
    { id: 'hoje', kicker: 'Hoje', cues: [
      cue('h1', `Esta ferramenta faz boa parte disso ${f.morning ? 'toda manhã' : 'todo dia'}.`),
      cue('h2', `Este perfil: ${range(br)}, em ${hoods} bairros de alto padrão.`, `Este perfil: de ${words(from)} a ${words(to)} milhões de reais, em ${words(hoods)} bairros de alto padrão.`),
      cue('h3', `${n(f.followed, 'Um imóvel aberto', `${br(f.followed)} imóveis abertos`)}. ${f.fitting ? `${br(f.fitting)} ${n(f.fitting, 'cabe', 'cabem')} no lance máximo.` : 'Hoje, nenhum cabe no lance máximo, o teto da conta.'}${left}`,
        `${n(f.followed, 'Um imóvel aberto', `${words(f.followed)} imóveis abertos`)}. ${f.fitting ? `${words(f.fitting)} ${n(f.fitting, 'cabe', 'cabem')} no lance máximo.` : 'Hoje, nenhum cabe no lance máximo, o teto da conta.'}${sayLeft}`),
    ] },
    { id: 'example', kicker: f.hood, cues: [
      cue('b1', `${f.fitting ? 'Entre os melhores' : 'Entre os mais próximos'} está ${house ? 'esta casa' : 'este apartamento'} ${place}.`),
      staged ? cue('b2', `São ${br(area)} m². ${told.map((r) => r.text).join('; ')}.`, `São ${words(area)} metros quadrados. ${told.map((r) => r.say).join('; ')}.`)
        : cue('b2', `${f.direct ? 'Preço mínimo' : 'Lance mínimo, o menor aceito'}: ${min.text}.`, `${f.direct ? 'Preço mínimo' : 'Lance mínimo, o menor aceito'}: ${min.say}.`),
    ] },
    { id: 'listing', kicker: 'O anúncio por dentro', cues: [
      cue('c1', sale),
      appraised ? cue('c2', `Avaliação de ${appraised}: ${appraisal.text}. Ela será atualizada, e o mínimo pode subir.`,
        `Avaliação de ${words(appraised)}: ${appraisal.say}. Ela será atualizada, e o mínimo pode subir.`)
        : EARLY ? cue('c2', `Nos primeiros ${EARLY} dias, só fecha pela avaliação: ${appraisal.text}.`, `Nos primeiros ${words(EARLY)} dias, só fecha pela avaliação: ${appraisal.say}.`)
        : cue('c2', `${court}: ${appraisal.text}.`, `${court}: ${appraisal.say}.`),
      cue('c3', occupancy),
      ...(alarm ? [cue('c4', alarm)] : []),
    ] },
    { id: 'months', kicker: f.direct ? 'O máximo a pagar' : 'Lance máximo', cues: [
      cue('s1', `${f.direct ? 'O máximo' : 'O lance máximo'} é o teto para render ${f.baseRate} ao mês${alert.text}.`,
        `${f.direct ? 'O máximo' : 'O lance máximo'} é o teto para render ${rate(f.baseRate)} ao mês${alert.say}.`),
      cue('s2', `${f.confidence === 'baixa' ? 'Confiança baixa' : 'É uma estimativa'}: supõe ${f.renovation ? 'reforma e revenda' : 'revenda'} por ${resale.text}.`,
        `${f.confidence === 'baixa' ? 'Confiança baixa' : 'É uma estimativa'}: supõe ${f.renovation ? 'reforma e revenda' : 'revenda'} por ${resale.say}.`),
      level ? cue('s3', `Vendendo em ${f.months[0]} meses: ${max[0].text}, praticamente o mínimo. Não há folga para disputar.`,
        `Vendendo em ${words(f.months[0])} meses: ${max[0].say}, praticamente o mínimo. Não há folga para disputar.`)
        : short ? cue('s3', `Vendendo em ${f.months[0]} meses, o teto é de ${max[0].text}, abaixo do ${floor}.`,
        `Vendendo em ${words(f.months[0])} meses, o teto é de ${max[0].say}, abaixo do ${floor}.`)
        : cue('s3', `Vendendo em ${f.months[0]} meses: ${max[0].text}.`, `Vendendo em ${words(f.months[0])} meses: ${max[0].say}.`),
      level ? { ...cue('s4', `Se vender em ${f.months[1]} meses, ${trend(f.maximum[0], f.maximum[1])} ${max[1].text}.`,
        `Se vender em ${words(f.months[1])} meses, ${trend(f.maximum[0], f.maximum[1])} ${max[1].say}.`), arrives: f.months[1] }
        : { ...cue('s4', `Em ${f.months[1]} meses, ${trend(f.maximum[0], f.maximum[1])} ${max[1].text}${under(1)}.`,
        `Em ${words(f.months[1])} meses, ${trend(f.maximum[0], f.maximum[1])} ${max[1].say}${under(1, true)}.`), arrives: f.months[1] },
      level ? { ...cue('s5', `Se levar ${f.months[2]} meses, ${trend(f.maximum[1], f.maximum[2])} ${max[2].text}${first === 2 ? ', abaixo do mínimo' : ''}.`,
        `Se levar ${words(f.months[2])} meses, ${trend(f.maximum[1], f.maximum[2])} ${max[2].say}${first === 2 ? ', abaixo do mínimo' : ''}.`), arrives: f.months[2] }
        : f.fitsUntil ? { ...cue('s5', `A conta só fecha vendendo em até ${f.fitsUntil} meses: ${max[2].text}.`,
        `A conta só fecha vendendo em até ${words(f.fitsUntil)} meses: ${max[2].say}.`), arrives: f.fitsUntil }
        : f.never ? { ...cue('s5', `Em ${f.months[2]} meses, ${trend(f.maximum[1], f.maximum[2])} ${max[2].text}. Nenhum prazo fecha a conta.`,
        `Em ${words(f.months[2])} meses, ${trend(f.maximum[1], f.maximum[2])} ${max[2].say}. Nenhum prazo fecha a conta.`), arrives: f.months[2] }
        : { ...cue('s5', `Em ${f.months[2]} meses, ${max[2].text}${under(2)}.`, `Em ${words(f.months[2])} meses, ${max[2].say}${under(2, true)}.`), arrives: f.months[2] },
    ] },
    { id: 'registry', kicker: 'Matrícula', cues: [
      cue('m1', 'A matrícula é o registro do imóvel no cartório.'),
      cue('m2', 'O botão leva ao site oficial dos cartórios.'),
    ] },
    { id: 'close', drawn: true, cues: [
      cue('e1', 'Estimativas não são garantia.'),
      cue('e2', art.LAST_WORDS),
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
        return !(img.classList.contains('is-in') && img.naturalWidth > 0);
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
      // An open sheet covers everything outside it, whatever its z-index.
      const host = document.querySelector('dialog[open]') ?? document.body;
      if (el?.parentElement !== host) {
        el?.remove();
        el = host.appendChild(document.createElement('div'));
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
    await this.page.evaluate(() => document.getElementById('rec-tap')?.remove());
    await this.shot();
  }
}

/** Page offset that puts an element `gap` CSS pixels below the top of the screen. */
const offsetOf = (locator, gap = 12) => locator.evaluate((el, g) => el.getBoundingClientRect().top + scrollY - g, gap);
const jump = (page, y) => page.evaluate((top) => scrollTo(0, top), y);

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
  // The day's page: the profile, how many are open and whether any fits.
  async hoje(cam, at) {
    const c = await cam('');
    const box = c.page.locator(HOJE);
    await point(c, at[1] + 0.1, box.locator('[data-profile-line]'));
    await point(c, at[2] + 0.1, box.locator('.lx-stat').first());
    await point(c, at[2] + 1.6, box.locator('h1'));
    await c.until(at.end);
  },

  async example(cam, at, f) {
    const c = await cam('');
    const card = await need('the example on Hoje', cardOf(c.page, f.example));
    await toElement(c, c.page.locator(`${HOJE} .lx-head`), 40, 0.9);
    await point(c, at[0] + 1.2, card);
    await point(c, at[1] - 0.9, null);
    await c.tap(card.locator('a'));
    const screen = await need('the property screen', screenOf(c.page, f.example));
    await c.until(at[1] + 1.3);
    const cell = screen.locator('.lx-hero__cell').first();
    await toElement(c, cell, 430, 0.7);
    await point(c, at[1] + 2.2, f.staged ? screen.locator('.lx-hero__rounds') : cell);
    await c.until(at.end);
  },

  async listing(cam, at, f) {
    const c = await cam(`#${f.example}`);
    const screen = screenOf(c.page, f.example);
    await point(c, at[0] + 0.2, screen.locator('.lx-detail__line'));
    await point(c, at[1] - 0.4, null);
    const tile = screen.locator('.lx-tile').filter({ hasText: /^Avaliação/ });
    await toElement(c, tile, 420, 0.6);
    await point(c, at[1] + 0.4, tile);
    const occupancy = occupancyOf(screen, byId.get(f.example));
    await point(c, at[2] - 0.7, null);
    if (byId.get(f.example).occupancy) await c.scroll(0, 0.7);
    else {
      const summary = summaryOf(screen, 'return');
      await toElement(c, summary, 480, 0.5);
      await c.tap(summary);
      await toElement(c, occupancy, 420, 0.9);
    }
    await point(c, c.t + 0.1, occupancy);
    if (at.length > 3) { // the warning, among the tags under the title
      await point(c, at[3] - 0.8, null);
      await c.scroll(0, 0.6);
      await point(c, at[3] + 0.2, screen.locator('.lx-tags li').filter({ hasText: ALARM_TAG[(byId.get(f.example).flags ?? []).find((flag) => ALERTS[flag])] }).first());
    }
    await c.until(Math.max(at.end, c.t + 1.2));
  },

  async months(cam, at, f) {
    const c = await cam(`#${f.example}`, async (page) => jump(page, await offsetOf(screenOf(page, f.example).locator('.lx-hero'), 90)));
    const { page } = c;
    const screen = screenOf(page, f.example);
    // From here on every frame records what the page says, and the caption is drawn from that.
    c.watch = async () => {
      const { exact, text } = await maximumOf(screen);
      return { months: Number(await sliderOf(screen).inputValue()), maximum: text, exact, minimum: `R$ ${br(Math.round(f.price))}`, label: f.minimumLabel, what: f.direct ? 'máximo estimado' : 'lance máximo estimado', level: levelWith(exact, f.price), short: exact < f.price };
    };
    await point(c, at[0] + 0.5, screen.locator('.lx-hero p').filter({ hasText: /^Para render/ }));
    const cues = f.cues.months;
    const told = cues.length - f.months.length; // the first sentence that gives a period and its maximum
    await point(c, at[1] + 0.3, screen.locator('.lx-hero p').filter({ hasText: /^Confiança/ }));
    await c.until(at[told] - 0.5);
    await point(c, c.t, null);
    // The figures are redrawn at every month, so the ring round the maximum bid is a style, not a mark on one element.
    await page.addStyleTag({ content: `.lx-hero__max{box-shadow:${RING};border-radius:4px}` });
    const slider = await need('months slider', sliderOf(screen));
    await need('maximum bid beside the slider', screen.locator('[data-max]'));
    // Drag from one value to the next, reading the page after each month.
    const drag = async (from, to, seconds) => {
      const bar = await slider.boundingBox();
      const { min, max } = await slider.evaluate((e) => ({ min: Number(e.min), max: Number(e.max) }));
      const x = (v) => bar.x + 8 + ((v - min) / (max - min)) * (bar.width - 16);
      const y = async () => { const b = await slider.boundingBox(); return b.y + b.height / 2; };
      const start = await y();
      if (!(await slider.evaluate((e, [px, py]) => e.contains(document.elementFromPoint(px, py)), [x(from), start]))) throw new Error('the months slider is covered');
      let previous = from;
      await c.finger(x(from), start);
      await c.animate(seconds, async (p) => {
        const value = Math.round(from + (to - from) * ease(p));
        if (value !== previous) {
          previous = value;
          await setMonths(page, slider, value);
        }
        await c.finger(x(value), await y());
      });
      await c.finger(null);
      await c.shot();
    };
    // Each drag ends as its sentence is due; the sentence and its caption start on the frame the value is reached.
    for (const i of [1, 2]) {
      await c.until(at[told + i] - DRAG - 0.15);
      const before = c.n;
      await drag(f.months[i - 1], f.months[i], DRAG);
      const arrived = c.states.findIndex((s, n) => n >= before && s.months === f.months[i]);
      at[told + i] = arrived / FPS + 0.15;
    }
    at.end = Math.max(at.end, at.at(-1) + cues.at(-1).seconds + TAIL);
    await c.until(Math.max(at.end, c.t + 0.5));
  },

  async registry(cam, at, f) {
    const c = await cam(`#${f.example}`, async (page) => {
      const slider = sliderOf(screenOf(page, f.example));
      await setMonths(page, slider, f.months.at(-1)); // as the scene before left it
      await jump(page, await offsetOf(screenOf(page, f.example).locator('.lx-hero'), 90));
    });
    const screen = screenOf(c.page, f.example);
    await c.until(0.3);
    await c.tap(await need('Pedir matrícula', screen.locator('[data-registry]')));
    const number = screen.locator('[data-section="auction"]').getByText(mask(byId.get(f.example).matricula), { exact: true }).first();
    await point(c, at[0] + 1.4, number.locator('..'));
    await point(c, at[1] - 0.2, null);
    const order = await need('the link to the registry offices', screen.locator('[data-order="ready"]').getByRole('link', { name: /pedir matrícula/i }));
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

/** "R$ 2,30 mi" on the page and "cerca de R$ 2,3 milhões" in the caption are one figure. */
const agrees = (page, said) => {
  const figure = (text) => { const m = /R\$ ([\d.,]+)(?: (mi))?/.exec(text); return `${Number(m[1].replace(/\./g, '').replace(',', '.'))} ${/ mi(?!l\b)/.test(text) ? 'mi' : / mil\b/.test(text) ? 'mil' : ''}`; };
  return figure(page) === figure(said);
};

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
    const told = scene.cues.length - facts.maximum.length;
    facts.maximum.forEach((maximum, i) => {
      const frame = Math.round((at[told + i] - 0.15) * FPS);
      const shown = scene.states[frame];
      if (shown?.months !== facts.months[i] || shown.exact !== maximum || !agrees(shown.maximum, reais(maximum).text) || !scene.cues[told + i].text.includes(bare(maximum).text)) {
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
    const moving = readout && readout.months !== (cue.arrives ?? values[0].months);
    const html = scene.drawn ? art.stripCaption(format, cue.text) : art.caption(format, { kicker: scene.kicker, text: cue.text, readout, moving });
    const sheet = await still(browser, format, html, file(String(i)));
    out.captions.push({ from, to, file: sheet.file, box: sheet.box, months: readout?.months, maximum: readout?.maximum, text: moving ? '' : cue.text }); // a hidden sentence is not on screen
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
  const poster = timeline.find((c) => c.id === 'b2');
  await ffmpeg(['-ss', String(poster.start + poster.seconds - 1), '-i', final, '-frames:v', '1', '-q:v', '2', `${name}-poster.jpg`]);
  sizes.push(`${final} (${megabytes.toFixed(1)} MB)`);
}
await browser.close();

await writeFile(path.join(BUILD, 'slider.json'), JSON.stringify({ states: scenes.find((s) => s.id === 'months').states, formats: checked }));
log((await run(PYTHON, [path.join(HERE, 'check.py'), BUILD])).stdout.trim());

const sound = JSON.parse(await readFile(path.join(BUILD, 'mix.json')));
log(`done: ${offset.toFixed(1)} s · ${sound.lufs} LUFS, peak ${sound.true_peak_db} dBTP, ${sound.clipped_samples} clipped\n  ${sizes.join('\n  ')}`);
