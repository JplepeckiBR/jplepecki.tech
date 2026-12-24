// State, loading, the four screens and the property screen.
import { DEFAULTS, HOLD_RANGE, RENOVATIONS, estimate } from '../../../lib/leiloes/estimate';
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import {
  EMPTY, activeCount, applyFilters, filters, hoodKey, hoodName, norm, toItem,
  type Context, type Filters, type Item, type Missing, type Result, type Sort,
} from '../../../lib/leiloes/filter';
import { GLOSSARY } from '../../../lib/leiloes/glossary';
import { t, type Key } from '../../../lib/leiloes/i18n';
import {
  CHIP_HOODS, DEFAULT_PRESET, HIGH_END_HOODS, PRESETS, PRESET_IDS, fromQuery, presetOf, signature, toQuery, BUDGET, profileSearch, type Budget } from '../../../lib/leiloes/presets';
import { changeText, recap, recapLead, recapText, headline, vacantNote, type ChangesFile, type Period } from '../../../lib/leiloes/recap';
import type { DataFile, Estimate, Listing, Settings } from '../../../lib/leiloes/types';
import { detail, placeName } from './detail';
import { h, initTooltip, read, translate, write } from './dom';
import { phaseText } from '../../../lib/leiloes/rounds';
import { nextNote, row, type RowContext } from './rows';

const PAGE = 40;
const DATA = '/data/leiloes/';
const STORE = {
  search: 'leiloes.v2.busca', lang: 'leiloes.v2.idioma', settings: 'leiloes.v2.premissas', budget: 'leiloes.v2.perfil',
  saved: 'leiloes.v2.salvos', mine: 'leiloes.v2.buscas', hint: 'leiloes.v2.dica',
};
const SCREENS = ['hoje', 'explorar', 'resumo', 'ajustes'] as const;
type Screen = (typeof SCREENS)[number];

const root = document.querySelector<HTMLElement>('[data-lx]')!;
const $ = <T extends Element = HTMLElement>(selector: string) => root.querySelector<T>(selector)!;
const dialog = (name: string) => $<HTMLDialogElement>(`[data-dialog="${name}"]`);
const form = $<HTMLFormElement>('[data-form]');
const search = $<HTMLInputElement>('[data-q]');

// ---- state ----

let lang: Lang = read<Lang>(STORE.lang, 'pt') === 'en' ? 'en' : 'pt';
let current: Filters = fromQuery(location.search)
  ?? fromQuery(`?${read(STORE.search, '')}`)
  ?? filters(PRESETS[DEFAULT_PRESET]);
let past = new URLSearchParams(location.search).get('ver') === 'passados';
let screen: Screen = 'hoje';
let settings: Settings = loadSettings();
let budget: Budget = loadBudget();
let period: Period = 'dia';
let mine = read<{ name: string; query: string }[]>(STORE.mine, []);
const saved = new Set<string>(read<string[]>(STORE.saved, []));

let meta: DataFile | null = null;
let history_: ChangesFile | null = null;
let openItems: Item[] = [];
let pastItems: Item[] | null = null;
let pastLoading: Promise<void> | null = null;
let failure: 'missingFile' | 'loadError' | null = null;
let result: Result = { matches: [], missing: {} };
let shown = PAGE;
/** The property on screen, and how to repaint it. */
let openId = '';
/** The address whose fixed period the person has overruled with the slider. Outlives a reload. */
let released = keepReleased();
function keepReleased(value?: string): string {
  try {
    if (value !== undefined) sessionStorage.setItem('leiloes.v2.prazo', value);
    return sessionStorage.getItem('leiloes.v2.prazo') ?? '';
  } catch {
    return value ?? '';
  }
}
const release = (search: string) => { released = search; keepReleased(search); };
let openDetail: ReturnType<typeof detail> | null = null;
const sectionsOpen = new Set<string>();
const scrolls = new Map<string, number>();
const cache = new Map<string, Estimate | null>();

function loadSettings(): Settings {
  const stored = read<Partial<Settings>>(STORE.settings, {});
  const out = { ...DEFAULTS };
  for (const key of Object.keys(DEFAULTS) as (keyof Settings)[]) {
    const value = stored[key];
    if (typeof value === 'number' && Number.isFinite(value) && value >= 0) out[key] = value;
  }
  return out;
}
function loadBudget(): Budget {
  const { min, max } = read<Partial<Budget>>(STORE.budget, {});
  const good = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v) && v >= 0;
  return good(min) && good(max) && min <= max ? { min, max } : { ...BUDGET };
}
const customised = () => (Object.keys(DEFAULTS) as (keyof Settings)[]).some((key) => settings[key] !== DEFAULTS[key]);

const ctx: Context = {
  estimate(item, horizon) {
    const key = `${item.listing.id}|${item.listing.price}|${horizon}`;
    let found = cache.get(key);
    if (found === undefined) {
      try {
        found = estimate(item.listing, horizon === null ? settings : { ...settings, holdMonths: horizon });
      } catch {
        found = null; // one malformed record must not take the list down
      }
      cache.set(key, found);
    }
    return found;
  },
  isSaved: (item) => saved.has(item.listing.id),
};

// ---- data ----

async function fetchFile<T>(name: string, valid: (data: T) => boolean): Promise<T | 'missing' | 'error'> {
  try {
    const response = await fetch(DATA + name, { cache: 'no-cache' });
    if (response.status === 404) return 'missing';
    if (!response.ok) return 'error';
    const data = (await response.json()) as T;
    return data && valid(data) ? data : 'error';
  } catch {
    return 'error';
  }
}
const listings = (name: string) => fetchFile<DataFile>(name, (d) => Array.isArray(d.listings));

const toItems = (list: Listing[]) => {
  const now = fmt.nowSaoPaulo();
  return list.filter((l) => l && typeof l.id === 'string' && l.kind).map((l) => toItem({ ...l, sources: l.sources ?? [] }, now));
};

async function load() {
  failure = null;
  render();
  // What changed is an extra: the page works the same without it.
  const changes = fetchFile<ChangesFile>('mudancas.json', (d) => Array.isArray(d.changes));
  const data = await listings('leiloes.json');
  if (typeof data === 'string') failure = data === 'missing' ? 'missingFile' : 'loadError';
  else {
    meta = data;
    openItems = toItems(data.listings);
  }
  if (past) await loadPast();
  await route();
  const found = await changes;
  if (typeof found !== 'string') {
    history_ = found;
    if (screen === 'resumo') renderRecap();
  }
}

/** Finished auctions are a second file, fetched only when someone asks. */
function loadPast(): Promise<void> {
  pastLoading ??= listings('leiloes-passados.json').then((data) => {
    if (data === 'error') pastLoading = null;
    const listed = typeof data === 'string' ? [] : toItems(data.listings).map((item) => ({ ...item, past: true }));
    // A stale open file still holds auctions that have since ended.
    const byId = new Map([...listed, ...openItems.filter((i) => i.past)].map((i) => [i.listing.id, i]));
    pastItems = [...byId.values()];
  });
  return pastLoading;
}

const pool = () => (past ? (pastItems ?? []) : openItems.filter((i) => !i.past));
const itemById = (id: string) => openItems.find((i) => i.listing.id === id) ?? pastItems?.find((i) => i.listing.id === id);

// ---- where we are: the address says it, so Back and shared links work ----

function screenOf(params: URLSearchParams): Screen {
  const named = params.get('tela') as Screen;
  if (SCREENS.includes(named)) return named;
  return fromQuery(location.search) || params.get('ver') ? 'explorar' : 'hoje';
}

function address(to: Screen = screen): string {
  if (to === 'hoje') return location.pathname;
  if (to !== 'explorar') return `${location.pathname}?tela=${to}`;
  return `${location.pathname}?${toQuery(current)}${past ? '&ver=passados' : ''}`;
}

const place = () => (openId ? `#${openId}` : screen);

function go(to: Screen) {
  scrolls.set(place(), scrollY);
  if (to === screen && !openId) scrolls.set(to, 0);
  history.pushState({ lx: true }, '', address(to));
  void route();
}

function openListing(id: string) {
  scrolls.set(place(), scrollY);
  scrolls.delete(`#${id}`);
  history.pushState({ lx: true }, '', `${location.pathname}${location.search}#${encodeURIComponent(id)}`);
  void route();
}

function closeListing() {
  if (history.state?.lx) return history.back();
  history.replaceState(null, '', address());
  void route();
}

/** Draws what the address asks for. */
async function route() {
  const before = place();
  const params = new URLSearchParams(location.search);
  const next = screenOf(params);
  if (next === 'explorar') {
    const asked = fromQuery(location.search);
    if (asked) {
      current = released === location.search ? filters({ ...asked, horizon: null }) : asked;
      if (released === location.search) history.replaceState(history.state, '', `${address('explorar')}${location.hash}`);
    }
    past = params.get('ver') === 'passados';
    if (past && !pastItems && meta) void loadPast().then(render);
  }
  screen = next;
  let id = '';
  try { id = decodeURIComponent(location.hash.slice(1)); } catch { /* not one of ours */ }
  if (!/^[\w-]{4,64}$/.test(id)) id = '';
  if (id && meta && !itemById(id)) await loadPast();
  if (id && meta && !itemById(id)) {
    toast(t(lang, 'linkedGone'));
    history.replaceState(null, '', address());
    id = '';
  }
  openId = meta ? id : '';
  openDetail = null;
  render();
  fillForm();
  if (place() !== before) {
    // The site scrolls smoothly; a change of screen must not.
    scrollTo({ top: scrolls.get(place()) ?? 0, behavior: 'instant' });
    root.querySelector<HTMLElement>(openId ? '.lx-detail h1' : `[data-screen="${screen}"] h1`)?.focus({ preventScroll: true });
  }
}
history.scrollRestoration = 'manual';
window.addEventListener('popstate', () => {
  root.querySelectorAll('dialog[open]').forEach((d) => (d as HTMLDialogElement).close());
  void route();
});

// ---- drawing ----

const rowContext = (horizon: number | null): RowContext => ({
  lang, estimate: (item) => ctx.estimate(item, horizon), isSaved: (id) => saved.has(id), onOpen: openListing,
});
const rows = (items: Item[], horizon: number | null = null, note?: (item: Item) => string | undefined) =>
  items.map((item) => row(item, rowContext(horizon), note?.(item)));

function render() {
  root.toggleAttribute('data-open-listing', !!openId);
  root.querySelectorAll<HTMLElement>('[data-screen]').forEach((s) => { s.hidden = !!openId || s.dataset.screen !== screen; });
  root.querySelectorAll<HTMLElement>('[data-nav]').forEach((b) => { b.dataset.nav === screen ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'); });
  $('[data-custom]').hidden = !customised() || screen === 'ajustes';
  renderMeta();
  $('[data-detail]').hidden = !openId;
  if (openId) return renderDetail();
  $('[data-detail]').replaceChildren();
  if (screen === 'hoje') renderToday();
  else if (screen === 'explorar') renderExplore();
  else if (screen === 'resumo') renderRecap();
  else renderAbout();
}

function renderMeta() {
  const stale = $('[data-stale]');
  const age = meta ? Math.floor(fmt.daysSince(meta.updated)) : 0;
  stale.hidden = age < 3;
  if (age >= 3) stale.textContent = t(lang, 'stale', { days: age });
  const failed = $('[data-failure]');
  failed.hidden = !failure || screen === 'ajustes';
  if (failure) failed.replaceChildren(h('p', {}, t(lang, failure)), h('button', { type: 'button', class: 'lx-btn', click: () => void load() }, t(lang, 'retry')));
}

const dataDay = () => {
  const date = new Date(meta?.updated ?? '');
  return Number.isNaN(date.getTime()) ? fmt.nowSaoPaulo().slice(0, 10) : fmt.nowSaoPaulo(date).slice(0, 10);
};
const makeRecap = (p: Period) => recap(openItems, history_, ctx, dataDay(), fmt.nowSaoPaulo(), p, budget);

function renderToday() {
  const line = $('[data-today]');
  const now = fmt.nowSaoPaulo();
  const day = fmt.dayLong(now, lang);
  const updated = meta && dataDay();
  line.textContent = !meta ? t(lang, failure ? 'nav_hoje' : 'loading')
    : `${day[0].toUpperCase()}${day.slice(1)} · ${t(lang, 'updatedShort', { date: updated === now.slice(0, 10) ? fmt.stamp(meta.updated, lang).split(/ às |, /)[1] : fmt.dayShort(updated!, lang) })}`;
  const box = $('[data-hoje]');
  if (!meta) return box.replaceChildren();
  const r = makeRecap('dia');
  const hour = Number(now.slice(11, 13));
  const hello = t(lang, hour < 12 ? 'hello' : hour < 18 ? 'helloNoon' : 'helloNight');
  const n = r.best.length;
  // With nothing that fits, the closest ones are still worth a look, under their own name.
  const top = (n ? r.best : r.closest).slice(0, 3);
  const search = profileSearch(budget);
  const tile = (value: number, label: string, click: () => void) =>
    h('button', { type: 'button', class: 'lx-stat', click }, h('strong', {}, fmt.number(value, lang)), h('span', {}, label));
  const next = r.soonest;
  box.replaceChildren(
    h('h1', { tabindex: '-1' }, ...(n
      ? [`${hello} ${t(lang, 'today_before')} `, h('span', { class: r.bestClear ? 'lx-good' : 'lx-if' }, n === 1 ? t(lang, 'today_n_one') : t(lang, 'today_n', { n })), ` ${t(lang, n === 1 ? 'today_after_one' : 'today_after')}`]
      : [`${hello} ${t(lang, r.followed ? 'today_none' : 'today_empty')}`])),
    ...(n ? [h('p', { class: 'lx-lead', 'data-vacant': r.bestVacant }, [vacantNote(r.bestVacant, n, lang), t(lang, 'firstPass')].filter(Boolean).join(' '))] : []),
    profileLine(),
    h('div', { class: 'lx-stats' },
      tile(r.followed, t(lang, 'tile_alto'), () => choose(search)),
      r.freshAll && r.fresh ? tile(r.freshAll, t(lang, 'tile_new'), () => go('resumo')) : tile(openItems.filter((i) => !i.past).length, t(lang, 'tile_open'), () => choose(PRESETS.tudo)),
      tile(r.next.length, t(lang, 'tile_next'), () => { period = 'dia'; go('resumo'); })),
    ...(top.length ? [
      h('div', { class: 'lx-head' }, h('h2', {}, t(lang, n ? 'bestToday' : 'nearToday')),
        h('button', { type: 'button', class: 'lx-link', 'data-all': true, click: () => choose(n ? { ...search, room: true } : search) }, t(lang, 'seeAllShort'))),
      h('ul', { class: 'lx-list lx-list--cards' }, ...rows(top)),
    ] : []),
    ...(r.unpriced ? [h('p', { class: 'lx-meta', 'data-unpriced': r.unpriced }, t(lang, r.unpriced === 1 ? 'unpriced_one' : 'unpriced', { n: r.unpriced }))] : []),
    ...(r.statewide > n ? [h('button', { type: 'button', class: 'lx-link', 'data-statewide': r.statewide, click: () => choose(PRESETS.top) },
      t(lang, r.statewide === 1 ? 'statewide_one' : 'statewide', { n: fmt.number(r.statewide, lang) }))] : []),
    ...(read(STORE.hint, false) ? [] : [hint()]),
    ...(next ? [h('a', { class: 'lx-next', href: `#${next.listing.id}`, click: (event) => { event.preventDefault(); openListing(next.listing.id); } },
      h('span', {}, t(lang, 'nextAuction')),
      h('strong', {}, [headline(next, lang), next.phase ? phaseText(next.phase, lang, true) : fmt.dayShort(next.next, lang, true), next.listing.occupancy === 'ocupado' && t(lang, 'occ_ocupado').toLowerCase()].filter(Boolean).join(' · ')))] : []),
  );
}

/** What Hoje and Resumo are looking at, and where to change it. */
const profileLine = () => h('button', { type: 'button', class: 'lx-profile', 'data-profile-line': true, click: () => go('ajustes') },
  `${t(lang, 'profile_line', { min: fmt.short(budget.min, lang), max: fmt.short(budget.max, lang) })} `, h('u', {}, t(lang, 'profile_change')));

/** Shown once, until dismissed. */
function hint(): HTMLElement {
  const mark = (kind: string, key: Key) => h('li', {}, h('span', { class: `lx-mark lx-mark--${kind}`, 'aria-hidden': 'true' }), t(lang, key));
  const node = h('aside', { class: 'lx-hint', 'data-hint-box': true, 'aria-label': t(lang, 'hint_title') },
    h('strong', {}, t(lang, 'hint_title')), h('p', {}, t(lang, 'hint_text')),
    h('ul', {}, mark('room', 'hint_room'), mark('vacant', 'hint_vacant'), mark('tight', 'hint_tight'), mark('near', 'hint_near'), mark('over', 'hint_over'), mark('room lx-mark--weak', 'hint_weak')),
    h('button', { type: 'button', class: 'lx-btn', click: () => { write(STORE.hint, true); node.remove(); } }, t(lang, 'gotIt')));
  return node;
}

function renderRecap() {
  const box = $('[data-resumo]');
  if (!meta) return box.replaceChildren(h('h1', { tabindex: '-1' }, t(lang, 'nav_resumo')), ...(failure ? [] : [h('p', {}, t(lang, 'loading'))]));
  const r = makeRecap(period);
  const part = (name: string, items: Item[], none: string, note?: (item: Item) => string | undefined) => h('section', { class: 'lx-part', 'data-part': name },
    h('h2', {}, t(lang, name === 'closest' ? 'nearToday' : `recap_${name}` as Key)),
    items.length ? h('ul', { class: 'lx-list' }, ...rows(items.slice(0, 5), null, note)) : h('p', { class: 'lx-meta' }, none),
    items.length > 5 && h('p', { class: 'lx-meta' }, t(lang, 'recap_more', { n: fmt.number(items.length - 5, lang) })));
  const change = new Map(r.changes.map((c) => [c.item, changeText(c.change, lang)]));
  const seg = (value: Period, key: Key) => h('button', { type: 'button', 'data-period': value, 'aria-pressed': String(period === value), click: () => { period = value; renderRecap(); } }, t(lang, key));
  box.replaceChildren(
    h('p', { class: 'lx-meta' }, fmt.dayLong(dataDay(), lang)),
    h('h1', { tabindex: '-1' }, t(lang, period === 'dia' ? 'recap_h1Day' : 'recap_h1Week')),
    h('div', { class: 'lx-seg', role: 'group', 'aria-label': t(lang, 'recap_period') }, seg('dia', 'recap_day'), seg('semana', 'recap_week')),
    h('p', { class: 'lx-lead' }, recapLead(r, lang)),
    ...(r.best.length ? [h('p', { class: 'lx-lead' }, t(lang, 'firstPass'))] : []),
    profileLine(),
    r.best.length ? part('best', r.best, '') : part('closest', r.closest.slice(0, 3), t(lang, r.followed ? 'recap_nonePriced' : 'recap_noneBest')),
    part('new', r.fresh ?? [], t(lang, r.fresh ? 'recap_noneNew' : 'recap_noHistory')),
    part('changes', r.changes.map((c) => c.item), t(lang, history_ && history_.since < dataDay() ? 'recap_noneChanges' : 'recap_noHistory'), (item) => change.get(item)),
    part('next', r.next, t(lang, 'recap_noneNext'), (item) => nextNote(item, lang)),
    h('button', { type: 'button', class: 'lx-btn lx-btn--solid', 'data-copy-recap': true, click: () => void copy(recapText(r, ctx, lang, `${location.origin}${location.pathname}`)) }, t(lang, 'recap_copy')),
  );
}

function renderDetail() {
  const item = itemById(openId);
  if (!item) return;
  const horizon = screen === 'explorar' ? current.horizon : null;
  const context = {
    lang, settings, estimate: item.past ? null : ctx.estimate(item, horizon), months: horizon ?? settings.holdMonths, saved: saved.has(openId), sections: sectionsOpen,
    onBack: closeListing,
    onSave: () => {
      saved.has(openId) ? saved.delete(openId) : saved.add(openId);
      write(STORE.saved, [...saved]);
      toast(t(lang, saved.has(openId) ? 'saved' : 'unsaved'));
      return saved.has(openId);
    },
    onShare: () => void share(item),
    onSettings: () => go('ajustes'),
    onMonths: setHold,
    onCopy: (text, done) => void copy(text, done),
  };
  if (openDetail) return openDetail.update(context);
  openDetail = detail(item, context);
  $('[data-detail]').replaceChildren(openDetail.node);
}

function renderAbout() {
  const sources = Array.isArray(meta?.sources) ? meta.sources : [];
  const details = $<HTMLDetailsElement>('[data-sources]');
  details.hidden = !sources.length;
  if (!meta || !sources.length) return;
  const date = fmt.stamp(meta.updated, lang);
  const caixa = fmt.day(meta.caixa_date, lang);
  $('[data-updated]').textContent = [
    date && t(lang, 'updated', { date }), t(lang, 'sourcesOk', { ok: sources.filter((s) => s.ok).length, total: sources.length }), caixa && t(lang, 'caixaDate', { date: caixa }),
  ].filter(Boolean).join(' · ');
  details.querySelector('[data-read]')!.replaceChildren(...sources.map((s) =>
    h('li', {}, h('strong', {}, s.name), `: ${s.ok ? t(lang, 'sourceOk', { count: fmt.number(s.count ?? 0, lang) }) : t(lang, 'sourceFail')}`, s.note && h('span', {}, ` (${s.note})`))));
}

async function share(item: Item) {
  const l = item.listing;
  const url = `${location.origin}/tools/leiloes/#${encodeURIComponent(l.id)}`;
  const text = t(lang, 'shareText', {
    what: `${t(lang, `kind_${l.kind}` as Key)} · ${placeName(l, lang)}`,
    price: l.price ? fmt.money(l.price, lang) : t(lang, 'noPrice'),
  });
  try {
    if (navigator.share) await navigator.share({ text, url });
    else {
      await navigator.clipboard.writeText(url);
      toast(t(lang, 'linkCopied'));
    }
  } catch (error) {
    if ((error as Error).name !== 'AbortError') prompt(t(lang, 'linkManual'), url);
  }
}

async function copy(text: string, done?: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast(done ?? t(lang, 'copied'));
  } catch {
    if (done) toast(text); // a page is opening: no box in its way
    else prompt(t(lang, 'copy'), text);
  }
}

let toastTimer = 0;
function toast(message: string) {
  const node = $('[data-toast]');
  node.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => { node.textContent = ''; }, 2500);
}

// ---- explore ----

/** Every filter in force, each with the way to take it off. */
function pills(f: Filters): { label: string; without: Partial<Filters> }[] {
  const out: { label: string; without: Partial<Filters> }[] = [];
  const add = (label: string, without: Partial<Filters>) => out.push({ label, without });
  const money = (v: number) => fmt.money(v, lang);
  if (sameSet(f.hoods, HIGH_END_HOODS)) add(t(lang, 'pill_highEnd'), { hoods: [] });
  else f.hoods.forEach((name) => add(name, { hoods: f.hoods.filter((x) => x !== name) }));
  f.cities.forEach((name) => add(name, { cities: f.cities.filter((x) => x !== name) }));
  if (f.q) add(`“${f.q}”`, { q: '' });
  if (f.kinds.length) add(f.kinds.map((k) => t(lang, `kind_${k}`)).join(', '), { kinds: [] });
  if (f.priceMin !== null) add(t(lang, 'pill_priceMin', { v: money(f.priceMin) }), { priceMin: null });
  if (f.priceMax !== null) add(t(lang, 'pill_priceMax', { v: money(f.priceMax) }), { priceMax: null });
  if (f.areaMin !== null) add(t(lang, 'pill_areaMin', { v: f.areaMin }), { areaMin: null });
  if (f.areaMax !== null) add(t(lang, 'pill_areaMax', { v: f.areaMax }), { areaMax: null });
  if (f.bedrooms !== null) add(t(lang, 'pill_bedrooms', { v: f.bedrooms }), { bedrooms: null });
  if (f.hows.length) add(f.hows.map((v) => t(lang, `how_${v}`)).join(', '), { hows: [] });
  if (f.whos.length) add(f.whos.map((v) => t(lang, `who_${v}`)).join(', '), { whos: [] });
  if (f.room) add(t(lang, 'pill_room'), { room: false });
  if (f.marginMin !== null) add(t(lang, 'pill_margin', { v: f.marginMin }), { marginMin: null });
  if (f.occupancy.length) add(sameSet(f.occupancy, ['livre', 'desconhecido']) ? t(lang, 'pill_notOccupied') : f.occupancy.map((o) => t(lang, `occ_${o}`)).join(', '), { occupancy: [] });
  if (f.from) add(t(lang, 'pill_from', { v: fmt.day(f.from, lang) }), { from: '' });
  if (f.to) add(t(lang, 'pill_to', { v: fmt.day(f.to, lang) }), { to: '' });
  if (f.saved) add(t(lang, 'pill_saved'), { saved: false });
  if (f.discountMin !== null) add(t(lang, 'pill_discount', { v: f.discountMin }), { discountMin: null });
  if (f.returnMin !== null) add(f.returnMin === 0 ? t(lang, 'pill_breakEven') : t(lang, 'pill_return', { v: f.returnMin }), { returnMin: null, horizon: null });
  if (f.horizon !== null) add(t(lang, 'pill_horizon', { v: f.horizon }), { horizon: null });
  if (f.luxury) add(t(lang, 'pill_luxury'), { luxury: false });
  if (f.fewDebts) add(t(lang, 'pill_fewDebts'), { fewDebts: false });
  if (f.quick) add(t(lang, 'pill_quick'), { quick: false });
  return out;
}

const sameSet = (a: string[], b: string[]) => a.length === b.length && a.every((x) => b.includes(x));
/** The search lets through listings that state neither occupancy nor debts. */
const unknownAllowed = (f: Filters) => f.fewDebts && sameSet(f.occupancy, ['livre', 'desconhecido']);
const ownSearch = () => mine.find((m) => { const f = fromQuery(`?${m.query}`); return f && signature(f) === signature(current); });

function renderExplore() {
  result = applyFilters(pool(), current, ctx, past);
  const preset = presetOf(current);
  const own = ownSearch();
  $('[data-preset-name]').textContent = preset ? t(lang, `preset_${preset}`) : own?.name ?? t(lang, 'myList');
  $<HTMLSelectElement>('[data-sort]').value = current.sort;
  const count = activeCount(current);
  $('[data-badge]').textContent = count ? t(lang, 'filtersN', { n: count }) : t(lang, 'filters');
  if (document.activeElement !== search) search.value = current.q;
  renderFilterControls();
  renderNotes(!!preset, !!own);
  renderList();
  renderEmpty();
}

function renderNotes(isPreset: boolean, isOwn: boolean) {
  const n = result.matches.length;
  const line = $('[data-count]');
  line.hidden = !meta;
  line.replaceChildren(h('strong', {}, n === 1 ? t(lang, 'count_one') : t(lang, 'count', { n: fmt.number(n, lang) })), past ? ` · ${t(lang, 'view_past').toLowerCase()}` : '');
  const out: Node[] = [];
  // A ready-made search is already named: its filters would only say it again.
  const active = isPreset ? [] : pills(current);
  const pill = (label: string, click: () => void, attrs: Record<string, string> = {}) => h('button', { type: 'button', class: 'lx-pill', click, ...attrs }, label);
  if (active.length) out.push(h('div', { class: 'lx-pills' }, ...active.map((p) => pill(`${p.label} ×`, () => change(p.without), { 'aria-label': t(lang, 'removeFilter', { what: p.label }) }))));
  // A search that lets the silent ones through has to say so.
  if (unknownAllowed(current)) out.push(h('p', { class: 'lx-meta', 'data-unknown': true }, t(lang, 'flipUnknown')));
  const notes: Node[] = [];
  for (const [key, held] of Object.entries(result.missing) as [Missing, number][]) {
    notes.push(h('button', {
      type: 'button', class: 'lx-note', 'data-missing': key,
      click: () => change(key === 'baixa' ? { includeLow: true } : { show: [...current.show, key] }),
    }, `${t(lang, `miss_${key}`, { n: fmt.number(held, lang) })}: `, h('u', {}, t(lang, key === 'baixa' ? 'include' : 'show'))));
  }
  for (const key of current.show) notes.push(pill(`${t(lang, `showing_${key}`)} ×`, () => change({ show: current.show.filter((k) => k !== key) })));
  if (current.includeLow && (current.returnMin !== null || current.room || current.marginMin !== null)) notes.push(pill(`${t(lang, 'showing_baixa')} ×`, () => change({ includeLow: false })));
  if (!isPreset && !isOwn && meta) notes.push(h('button', { type: 'button', class: 'lx-note', 'data-save-search': true, click: (event) => saveSearch(event.currentTarget as HTMLElement) }, h('u', {}, t(lang, 'saveSearch'))));
  if (notes.length) out.push(h('div', { class: 'lx-notes' }, ...notes));
  $('[data-notes]').replaceChildren(...out);
}

function saveSearch(button: HTMLElement) {
  const name = h('input', { type: 'text', maxlength: 40, required: true, 'aria-label': t(lang, 'searchName'), placeholder: t(lang, 'searchName') });
  button.replaceWith(h('form', {
    class: 'lx-savesearch',
    submit: (event) => {
      event.preventDefault();
      if (!name.value.trim()) return;
      mine = [...mine.filter((m) => m.name !== name.value.trim()), { name: name.value.trim(), query: toQuery(current) }].slice(-12);
      write(STORE.mine, mine);
      render();
    },
  }, name, h('button', { type: 'submit', class: 'lx-btn lx-btn--solid' }, t(lang, 'save'))));
  name.focus();
}

function renderList() {
  $('[data-list]').replaceChildren(...rows(result.matches.slice(0, shown), current.horizon));
  $('[data-more]').hidden = shown >= result.matches.length;
}

function renderEmpty() {
  const box = $('[data-empty]');
  box.hidden = true;
  const say = (...children: (Node | string)[]) => {
    box.replaceChildren(...children);
    box.hidden = false;
  };
  if (failure) return;
  if (!meta || (past && !pastItems)) return say(h('p', {}, t(lang, 'loading')));
  if (result.matches.length) return;
  const all = pool();
  if (!all.length) return say(h('p', {}, t(lang, past ? 'emptyPast' : 'emptyFile')));
  // Which single filter, taken off, would bring the most back?
  const hints = pills(current)
    .map((p) => ({ ...p, n: applyFilters(all, filters({ ...current, ...p.without }), ctx, past).matches.length }))
    .filter((p) => p.n > 0).sort((a, b) => b.n - a.n).slice(0, 3);
  say(
    h('h2', {}, t(lang, 'none')),
    ...(current.saved && !saved.size ? [h('p', {}, t(lang, 'noneSaved'))] : []),
    ...(hints.length ? [h('p', {}, t(lang, 'noneHint'))] : []),
    ...hints.map((p) => h('button', { type: 'button', class: 'lx-btn', 'data-hint': true, click: () => change(p.without) },
      t(lang, 'noneLoosen', { what: p.label, n: fmt.number(p.n, lang) }))),
    h('button', { type: 'button', class: 'lx-btn', click: () => choose(PRESETS.tudo) }, t(lang, past ? 'seeAllPast' : 'seeAll', { n: fmt.number(all.length, lang) })),
  );
}

function renderPresets() {
  const active = presetOf(current);
  const pick = (f: Filters) => { dialog('presets').close(); choose(f); };
  $('[data-presets]').replaceChildren(
    ...PRESET_IDS.map((id) => h('button', { type: 'button', class: 'lx-option', 'data-preset': id, 'aria-pressed': String(active === id), click: () => pick(PRESETS[id]) },
      h('strong', {}, t(lang, `preset_${id}`)), h('span', {}, t(lang, `about_${id}`)))),
    ...mine.map((m) => {
      const f = fromQuery(`?${m.query}`) ?? filters();
      return h('div', { class: 'lx-own' },
        h('button', { type: 'button', class: 'lx-option', 'aria-pressed': String(signature(f) === signature(current)), click: () => pick(f) }, h('strong', {}, `★ ${m.name}`)),
        h('button', {
          type: 'button', class: 'lx-btn', 'aria-label': t(lang, 'removeSearch', { name: m.name }),
          click: () => { mine = mine.filter((x) => x !== m); write(STORE.mine, mine); render(); renderPresets(); },
        }, '×'));
    }));
}

function renderFilterControls() {
  // With the whole high-end list on, no chip reads as picked: the first tap narrows to that place.
  const bundle = sameSet(current.hoods, HIGH_END_HOODS);
  const picked = new Set(bundle ? [] : current.hoods.map(hoodKey));
  const extra = bundle ? [] : current.hoods.filter((name) => !CHIP_HOODS.some((c) => hoodKey(c) === hoodKey(name)));
  const chip = (label: string, pressed: boolean, click: () => void, attrs: Record<string, string> = {}) =>
    h('button', { type: 'button', class: 'lx-chip', 'aria-pressed': String(pressed), click, ...attrs }, label);
  const box = $('[data-hoods]');
  const focused = box.contains(document.activeElement) ? document.activeElement!.textContent : null;
  box.replaceChildren(
    ...[...extra, ...current.cities].map((name) => chip(name, true, () =>
      change({ hoods: current.hoods.filter((x) => x !== name), cities: current.cities.filter((x) => x !== name) }))),
    ...CHIP_HOODS.map((name) => chip(name, picked.has(hoodKey(name)), () => toggleHood(name), { 'data-hood': name })));
  if (focused !== null) [...box.querySelectorAll('button')].find((b) => b.textContent === focused)?.focus({ preventScroll: true });

  root.querySelectorAll<HTMLElement>('[data-toggle]').forEach((b) => {
    const list = current[b.dataset.toggle as 'hows' | 'whos'] as string[];
    b.setAttribute('aria-pressed', String(list.includes(b.dataset.value!)));
  });
  showHold(current.horizon ?? settings.holdMonths);
  const note = $('[data-hold-note]');
  note.hidden = current.horizon === null;
  note.textContent = current.horizon === null ? '' : t(lang, 'horizonFixed', { n: current.horizon });
  $('[data-see]').textContent = t(lang, 'see', { n: fmt.number(result.matches.length, lang) });
  root.querySelectorAll<HTMLElement>('[data-view]').forEach((b) => b.setAttribute('aria-pressed', String((b.dataset.view === 'past') === past)));
}

// ---- changes ----

function change(partial: Partial<Filters>, sync = true) {
  release('');
  current = filters({ ...current, ...partial });
  shown = PAGE;
  write(STORE.search, toQuery(current));
  // Narrowing a search replaces the address; arriving at the search from another screen adds a step to go back from.
  if (screen === 'explorar' && !openId) history.replaceState(history.state, '', address());
  render();
  if (sync) fillForm();
}

function choose(preset: Filters) {
  search.value = '';
  hideSuggestions();
  if (screen === 'explorar' && !openId) return change(preset);
  current = filters(preset);
  past = false;
  release('');
  shown = PAGE;
  write(STORE.search, toQuery(current));
  scrolls.set('explorar', 0);
  go('explorar');
}

function toggleHood(name: string) {
  const bundle = sameSet(current.hoods, HIGH_END_HOODS);
  const has = !bundle && current.hoods.some((x) => hoodKey(x) === hoodKey(name));
  const rest = bundle ? [] : current.hoods.filter((x) => hoodKey(x) !== hoodKey(name));
  search.value = '';
  change({ hoods: has ? rest : [...rest, name], q: '' });
}

// ---- search box: free text, neighbourhood and city suggestions, CEP ----

function hideSuggestions() {
  $('[data-suggest]').hidden = true;
}

function suggest(text: string) {
  const list = $('[data-suggest]');
  const q = norm(text);
  if (q.length < 2 || /^\d/.test(q)) return void (list.hidden = true);
  const found = new Map<string, { name: string; city: boolean; n: number }>();
  for (const item of pool()) {
    for (const [name, city] of [[hoodName(item.listing.neighbourhood, item.listing.city), false], [item.listing.city, true]] as const) {
      if (!name || !norm(name).includes(q)) continue;
      const key = `${city}|${hoodKey(name)}`;
      const entry = found.get(key) ?? { name, city, n: 0 };
      entry.n += 1;
      found.set(key, entry);
    }
  }
  const best = [...found.values()].sort((a, b) => b.n - a.n).slice(0, 6);
  list.hidden = !best.length;
  list.replaceChildren(...best.map((s) => h('li', {}, h('button', {
    type: 'button',
    click: () => {
      search.value = '';
      hideSuggestions();
      change(s.city ? { cities: [s.name], hoods: [], q: '' } : { hoods: [s.name], cities: [], q: '' });
    },
  }, h('span', {}, s.name), h('span', { class: 'lx-meta' }, `${t(lang, s.city ? 'city' : 'neighbourhood')} · ${fmt.number(s.n, lang)}`)))));
}

async function cepLookup(digits: string) {
  toast(t(lang, 'cepLooking'));
  try {
    const found = await (await fetch(`https://viacep.com.br/ws/${digits}/json/`)).json();
    if (norm(search.value).replace(/\D/g, '') !== digits) return;
    if (found.erro) return toast(t(lang, 'cepNotFound'));
    if (found.uf !== 'RJ') return toast(t(lang, 'cepOutside'));
    search.value = '';
    const name = String(found.bairro || '').replace(/\s*\(.*?\)/g, '');
    if (name) change({ hoods: [hoodName(name, found.localidade)], cities: [], q: '' });
    else change({ cities: [String(found.localidade)], hoods: [], q: '' });
    toast([name, found.localidade].filter(Boolean).join(', '));
  } catch {
    toast(t(lang, 'cepFailed'));
  }
}

let typing = 0;
search.addEventListener('input', () => {
  clearTimeout(typing);
  typing = window.setTimeout(() => {
    const text = search.value.trim();
    const digits = /^\d{5}-?\d{3}$/.test(text) ? text.replace('-', '') : '';
    suggest(text);
    // A new place search replaces the previous place.
    change(text ? { q: digits || text, hoods: [], cities: [] } : { q: '' });
    if (digits) void cepLookup(digits);
  }, 220);
});
search.addEventListener('keydown', (event) => {
  if (event.key === 'Escape') hideSuggestions();
  if (event.key === 'Enter') {
    hideSuggestions();
    search.blur();
  }
});
document.addEventListener('click', (event) => {
  if (!(event.target as Element).closest('.lx-search')) hideSuggestions();
});

// ---- filter form ----

const LIST_FIELDS = ['kinds', 'occupancy'] as const;
const NUMBER_FIELDS = ['priceMin', 'priceMax', 'areaMin', 'areaMax', 'bedrooms', 'discountMin', 'returnMin', 'marginMin'] as const;
const BOOL_FIELDS = ['saved', 'room', 'luxury', 'fewDebts', 'quick', 'includeLow'] as const;
const SCALE: Partial<Record<string, number>> = { priceMin: 1000, priceMax: 1000 };
const control = (name: string) => form.elements.namedItem(name) as HTMLInputElement;

/** "1.500", "1500" and "1,5" as people type them in Brazil; in English the two marks swap. */
function parse(text: string): number | null {
  const bare = text.replace(/\s/g, '');
  const clean = lang === 'en' ? bare.replace(/,(?=\d{3}\b)/g, '').replace(',', '.') : bare.replace(/\.(?=\d{3}\b)/g, '').replace(',', '.');
  const value = Number(clean);
  return clean && Number.isFinite(value) && value >= 0 ? value : null;
}

function fillForm() {
  for (const name of LIST_FIELDS) {
    form.querySelectorAll<HTMLInputElement>(`input[name="${name}"]`).forEach((box) => { box.checked = (current[name] as string[]).includes(box.value); });
  }
  for (const name of NUMBER_FIELDS) {
    const value = current[name];
    const input = control(name);
    if (input !== document.activeElement) input.value = value === null ? '' : shownNumber(value / (SCALE[name] ?? 1));
  }
  for (const name of BOOL_FIELDS) control(name).checked = current[name];
  control('from').value = current.from;
  control('to').value = current.to;
}

function readForm() {
  const partial: Record<string, unknown> = {};
  for (const name of LIST_FIELDS) partial[name] = [...form.querySelectorAll<HTMLInputElement>(`input[name="${name}"]:checked`)].map((b) => b.value);
  for (const name of NUMBER_FIELDS) {
    const value = parse(control(name).value);
    partial[name] = value === null ? null : value * (SCALE[name] ?? 1);
  }
  for (const name of BOOL_FIELDS) partial[name] = control(name).checked;
  partial.from = control('from').value;
  partial.to = control('to').value;
  if (partial.returnMin === null) partial.horizon = null;
  change(partial as Partial<Filters>, false);
}

let formTimer = 0;
form.addEventListener('input', () => {
  clearTimeout(formTimer);
  formTimer = window.setTimeout(readForm, 250);
});
form.addEventListener('submit', (event) => event.preventDefault());
$('[data-clear]').addEventListener('click', () => {
  search.value = '';
  change({ ...EMPTY, sort: current.sort });
});

// ---- assumptions ----

const holdSlider = $<HTMLInputElement>('[data-hold]');
const monthsText = (n: number) => t(lang, 'months', { n });

function showHold(n: number) {
  const value = Math.min(HOLD_RANGE[1], Math.max(HOLD_RANGE[0], Math.round(n)));
  if (document.activeElement !== holdSlider) holdSlider.value = String(value);
  $('[data-hold-out]').textContent = monthsText(Number(holdSlider.value));
}

/** Months until sale, from any slider. A search that fixed its own period gives way to the person's. */
let holdTimer = 0;
function setHold(n: number) {
  clearTimeout(holdTimer);
  holdTimer = window.setTimeout(() => {
    const fixed = current.horizon !== null;
    applySettings({ ...settings, holdMonths: n }, !fixed);
    if (!fixed) return;
    const search = location.search;
    change({ horizon: null });
    // From inside a property the list's own address, one step back, still fixes the period: remember not to obey it.
    if (openId) release(search);
  }, 80);
}
holdSlider.addEventListener('input', () => {
  $('[data-hold-out]').textContent = monthsText(Number(holdSlider.value));
  setHold(Number(holdSlider.value));
});
root.querySelectorAll<HTMLElement>('[data-toggle]').forEach((b) => b.addEventListener('click', () => {
  const field = b.dataset.toggle as 'hows' | 'whos';
  const list = current[field] as string[];
  const value = b.dataset.value!;
  change({ [field]: list.includes(value) ? list.filter((v) => v !== value) : [...list, value] } as Partial<Filters>);
}));

/** Renovation comes first, with its own buttons; then what moves the maximum bid most. */
const SETTING_ORDER: Exclude<keyof Settings, 'renovationPerM2'>[] = [
  'holdMonths', 'hurdleMonth', 'flagPremiumMonth', 'askingDiscount', 'sellingCost', 'commission', 'itbi', 'registry',
  'evictionMonths', 'unknownDebts', 'annualIptu', 'condoPerM2Month',
];
const shownNumber = (value: number) => String(value).replace('.', lang === 'pt' ? ',' : '.');
/** Typed values wait a moment before they count. A button pressed meanwhile cancels them; leaving, or changing the language, counts them first. */
const typed = new Map<string, { timer: number; save: () => void }>();
function later(key: string, save: () => void) {
  cancelTyped(key);
  typed.set(key, { save, timer: window.setTimeout(() => { typed.delete(key); save(); }, 300) });
}
function cancelTyped(...keys: string[]) {
  for (const key of keys.length ? keys : [...typed.keys()]) { clearTimeout(typed.get(key)?.timer); typed.delete(key); }
}
function countTyped() {
  const waiting = [...typed.values()];
  cancelTyped();
  waiting.forEach(({ save }) => save());
}
addEventListener('pagehide', countTyped);

function settingInput(key: keyof Settings, after?: () => void): HTMLInputElement {
  const value = settings[key];
  const input = h('input', { name: key, inputmode: 'decimal', autocomplete: 'off', placeholder: key === 'itbi' ? t(lang, 'automatic') : shownNumber(DEFAULTS[key]!) });
  input.value = value === null ? '' : shownNumber(value);
  input.addEventListener('input', () => later(key, () => {
    applySettings({ ...settings, [key]: parse(input.value) ?? DEFAULTS[key] });
    after?.();
  }));
  return input;
}

function renderSettings() {
  const field = (key: keyof Settings, input: HTMLElement, label: (Node | string)[]) => h('label', { class: 'lx-field' },
    h('span', {}, ...label), input, h('small', {}, t(lang, 'set_default', { v: DEFAULTS[key] === null ? t(lang, 'automatic') : shownNumber(DEFAULTS[key]!) })));

  const presets = RENOVATIONS.map((value) => h('button', { type: 'button', class: 'lx-option', 'data-reno': value, click: () => {
    cancelTyped('renovationPerM2');
    applySettings({ ...settings, renovationPerM2: value });
    other.value = shownNumber(value);
    paint();
  } }, h('strong', {}, t(lang, `reno_${value}`)), h('span', {}, `${fmt.money(value, lang)}/m²`)));
  const paint = () => presets.forEach((b) => b.setAttribute('aria-pressed', String(Number(b.dataset.reno) === settings.renovationPerM2)));
  const other = settingInput('renovationPerM2', paint);
  paint();

  $('[data-settings]').replaceChildren(
    h('fieldset', {}, h('legend', {}, t(lang, 'reno_title')), h('div', { class: 'lx-reno' }, ...presets), h('p', { class: 'lx-meta' }, t(lang, 'reno_3000_note'))),
    field('renovationPerM2', other, [t(lang, 'reno_other')]),
    ...SETTING_ORDER.map((key) => {
      if (key !== 'holdMonths') return field(key, settingInput(key), [t(lang, `set_${key}`)]);
      const input = h('input', { type: 'range', name: key, min: HOLD_RANGE[0], max: HOLD_RANGE[1], step: 1, 'aria-label': t(lang, 'set_holdMonths') });
      input.value = String(settings.holdMonths);
      const out = h('output', {}, monthsText(settings.holdMonths));
      input.addEventListener('input', () => { out.textContent = monthsText(Number(input.value)); setHold(Number(input.value)); });
      return field(key, input, [`${t(lang, 'set_holdMonths')}: `, out]);
    }));
}

/** The range of the profile, typed in millions. An empty or unreadable end goes back to what it was before the typing; swapped ends are put in order. */
function renderBudget() {
  const MILLION = 1_000_000;
  const input = (key: keyof Budget) => h('input', { name: `budget_${key}`, inputmode: 'decimal', autocomplete: 'off', placeholder: shownNumber(BUDGET[key] / MILLION) });
  const [min, max] = [input('min'), input('max')];
  let held = budget;
  const show = () => { held = budget; min.value = shownNumber(budget.min / MILLION); max.value = shownNumber(budget.max / MILLION); };
  const save = () => {
    const value = (node: HTMLInputElement, key: keyof Budget) => { const v = parse(node.value); return v === null ? held[key] : Math.round(v * MILLION); };
    const [low, high] = [value(min, 'min'), value(max, 'max')].sort((a, b) => a - b);
    applyBudget({ min: low, max: high });
  };
  show();
  const field = (node: HTMLElement, key: 'min' | 'max') => h('label', { class: 'lx-field' }, h('span', {}, t(lang, `profile_${key}`)), node,
    h('small', {}, t(lang, 'set_default', { v: shownNumber(BUDGET[key] / MILLION) })));
  for (const node of [min, max]) node.addEventListener('input', () => later('budget', save));
  // Once the person is done with both, the fields show what is in force.
  const done = (event: FocusEvent) => {
    if ([min, max].includes(event.relatedTarget as HTMLInputElement)) return;
    if (typed.has('budget')) { cancelTyped('budget'); save(); }
    show();
  };
  for (const node of [min, max]) node.addEventListener('blur', done);
  $('[data-profile]').replaceChildren(field(min, 'min'), field(max, 'max'));
}

function applyBudget(next: Budget) {
  budget = next;
  write(STORE.budget, budget);
  render();
}

function applySettings(next: Settings, draw = true) {
  settings = next;
  cache.clear();
  write(STORE.settings, Object.fromEntries(Object.entries(next).filter(([k, v]) => v !== DEFAULTS[k as keyof Settings])));
  if (draw) render();
}

for (const name of ['settings', 'profile']) $(`[data-${name}]`).addEventListener('submit', (event) => event.preventDefault());
$('[data-reset]').addEventListener('click', () => {
  clearTimeout(holdTimer);
  cancelTyped();
  budget = { ...BUDGET };
  write(STORE.budget, {});
  applySettings({ ...DEFAULTS });
  renderSettings();
  renderBudget();
  toast(t(lang, 'resetDone'));
});
$('[data-custom]').addEventListener('click', () => go('ajustes'));

// ---- dialogs, language, the rest ----

function openDialog(name: string) {
  if (name === 'filters') fillForm();
  if (name === 'presets') renderPresets();
  dialog(name).showModal();
}

function renderGlossary() {
  const other: Lang = lang === 'pt' ? 'en' : 'pt';
  $('[data-glossary]').replaceChildren(...[...GLOSSARY].sort((a, b) => a[lang].localeCompare(b[lang], 'pt-BR')).flatMap((g) => [
    h('dt', {}, g[lang], h('span', { lang: other === 'pt' ? 'pt-BR' : 'en' }, g[other])),
    h('dd', {}, lang === 'pt' ? g.defPt : g.defEn),
  ]));
}

function applyLang() {
  document.documentElement.lang = lang === 'pt' ? 'pt-BR' : 'en';
  document.title = `${t(lang, 'docTitle')} — João Pedro Lepecki`;
  translate(root, lang);
  const skip = document.querySelector('.skip-link');
  if (skip) skip.textContent = t(lang, 'skip');
  root.querySelectorAll<HTMLElement>('[data-lang]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.lang === lang)));
  renderGlossary();
  renderSettings();
  renderBudget();
}

root.querySelectorAll<HTMLElement>('[data-nav]').forEach((b) => b.addEventListener('click', () => go(b.dataset.nav as Screen)));
root.querySelectorAll<HTMLElement>('[data-open]').forEach((b) => b.addEventListener('click', () => openDialog(b.dataset.open!)));
root.querySelectorAll('dialog').forEach((d) => {
  d.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => d.close()));
  // A tap on the dimmed area outside closes it.
  d.addEventListener('click', (event) => { if (event.target === d) d.close(); });
});
root.querySelectorAll<HTMLElement>('[data-lang]').forEach((b) => b.addEventListener('click', () => {
  countTyped();
  lang = b.dataset.lang as Lang;
  write(STORE.lang, lang);
  applyLang();
  render();
}));
root.querySelectorAll<HTMLElement>('[data-view]').forEach((b) => b.addEventListener('click', async () => {
  past = b.dataset.view === 'past';
  change({});
  if (past) {
    await loadPast();
    render();
  }
}));
$<HTMLSelectElement>('[data-sort]').addEventListener('change', (event) => change({ sort: (event.target as HTMLSelectElement).value as Sort }));

function showMore() {
  $('[data-list]').append(...rows(result.matches.slice(shown, shown + PAGE), current.horizon));
  shown += PAGE;
  $('[data-more]').hidden = shown >= result.matches.length;
}
const more = $('[data-more]');
more.addEventListener('click', showMore);
new IntersectionObserver((entries) => { if (entries[0].isIntersecting && !more.hidden) showMore(); }, { rootMargin: '400px' }).observe(more);

initTooltip(() => lang);
applyLang();
void load();
