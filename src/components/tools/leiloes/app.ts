// State, loading and the controls of the auction tool.
import { DEFAULTS, HOLD_RANGE, estimate } from '../../../lib/leiloes/estimate';
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import {
  EMPTY, activeCount, applyFilters, filters, hoodKey, norm, toItem,
  type Context, type Filters, type Item, type Missing, type Result, type Sort,
} from '../../../lib/leiloes/filter';
import { GLOSSARY, byId } from '../../../lib/leiloes/glossary';
import { t, type Key } from '../../../lib/leiloes/i18n';
import {
  CHIP_HOODS, DEFAULT_PRESET, HIGH_END_HOODS, PRESETS, PRESET_IDS, fromQuery, presetOf, signature, toQuery, type PresetId,
} from '../../../lib/leiloes/presets';
import type { DataFile, Estimate, Listing, Settings } from '../../../lib/leiloes/types';
import { card, placeName } from './card';
import { h, initTooltip, read, translate, write } from './dom';

const PAGE = 30;
const LEAD: PresetId[] = ['top', 'flip'];
const DATA = '/data/leiloes/';
const STORE = {
  search: 'leiloes.v2.busca', lang: 'leiloes.v2.idioma', settings: 'leiloes.v2.premissas',
  saved: 'leiloes.v2.salvos', mine: 'leiloes.v2.buscas',
};

const root = document.querySelector<HTMLElement>('[data-lx]')!;
const $ = <T extends Element = HTMLElement>(selector: string) => root.querySelector<T>(selector)!;
const dialog = (name: string) => $<HTMLDialogElement>(`[data-dialog="${name}"]`);
const form = $<HTMLFormElement>('[data-form]');
const search = $<HTMLInputElement>('[data-q]');

// ---- state ----

const params = new URLSearchParams(location.search);
let lang: Lang = read<Lang>(STORE.lang, 'pt') === 'en' ? 'en' : 'pt';
let current: Filters = fromQuery(location.search)
  ?? fromQuery(`?${read(STORE.search, '')}`)
  ?? filters(PRESETS[DEFAULT_PRESET]);
let past = params.get('ver') === 'passados';
let settings: Settings = loadSettings();
let mine = read<{ name: string; query: string }[]>(STORE.mine, []);
const saved = new Set<string>(read<string[]>(STORE.saved, []));

let meta: DataFile | null = null;
let openItems: Item[] = [];
let pastItems: Item[] | null = null;
let pastLoading: Promise<void> | null = null;
let failure: 'missingFile' | 'loadError' | null = null;
let result: Result = { matches: [], missing: {} };
let shown = PAGE;
let pinned = '';
let pinnedGone = false;
const opened = new Set<string>();
const sectionsOpen = new Map<string, Set<string>>();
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

async function fetchFile(name: string): Promise<DataFile | 'missing' | 'error'> {
  try {
    const response = await fetch(DATA + name, { cache: 'no-cache' });
    if (response.status === 404) return 'missing';
    if (!response.ok) return 'error';
    const data = (await response.json()) as DataFile;
    return Array.isArray(data?.listings) ? data : 'error';
  } catch {
    return 'error';
  }
}

const toItems = (listings: Listing[]) => {
  const now = fmt.nowSaoPaulo();
  return listings.filter((l) => l && typeof l.id === 'string' && l.kind).map((l) => toItem({ ...l, sources: l.sources ?? [] }, now));
};

async function load() {
  failure = null;
  render();
  const data = await fetchFile('leiloes.json');
  if (typeof data === 'string') failure = data === 'missing' ? 'missingFile' : 'loadError';
  else {
    meta = data;
    openItems = toItems(data.listings);
  }
  if (past) await loadPast();
  render();
  await followHash();
}

/** Finished auctions are a second file, fetched only when someone asks. */
function loadPast(): Promise<void> {
  pastLoading ??= fetchFile('leiloes-passados.json').then((data) => {
    if (data === 'error') pastLoading = null;
    const listed = typeof data === 'string' ? [] : toItems(data.listings).map((item) => ({ ...item, past: true }));
    // A stale open file still holds auctions that have since ended.
    const byId = new Map([...listed, ...openItems.filter((i) => i.past)].map((i) => [i.listing.id, i]));
    pastItems = [...byId.values()];
  });
  return pastLoading;
}

const pool = () => (past ? (pastItems ?? []) : openItems.filter((i) => !i.past));

async function followHash() {
  const id = decodeURIComponent(location.hash.slice(1));
  if (!/^[\w-]{4,64}$/.test(id) || !meta) return;
  let found = openItems.find((i) => i.listing.id === id);
  if (!found) {
    await loadPast();
    found = pastItems?.find((i) => i.listing.id === id);
  }
  pinned = found ? id : '';
  pinnedGone = !found;
  if (found) {
    opened.add(id);
    sectionsOpen.set(id, new Set(['property', 'return']));
  }
  render();
  if (found) $('[data-pinned]').scrollIntoView();
}

// ---- rendering ----

function itemById(id: string): Item | undefined {
  return openItems.find((i) => i.listing.id === id) ?? pastItems?.find((i) => i.listing.id === id);
}

function buildCard(item: Item): HTMLLIElement {
  const id = item.listing.id;
  let sections = sectionsOpen.get(id);
  if (!sections) sectionsOpen.set(id, (sections = new Set(['property'])));
  return card(item, {
    lang,
    settings,
    estimate: ctx.estimate(item, current.horizon),
    horizon: current.horizon,
    preset: presetOf(current),
    warnUnknown: unknownAllowed(current),
    saved: saved.has(id),
    open: opened.has(id),
    sections,
    onToggle: (open) => { open ? opened.add(id) : opened.delete(id); },
    onSave: () => {
      saved.has(id) ? saved.delete(id) : saved.add(id);
      write(STORE.saved, [...saved]);
      return saved.has(id);
    },
    onShare: () => void share(item),
    onSettings: () => openDialog('settings'),
    onCopy: (text) => void copy(text),
  });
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

async function copy(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    toast(t(lang, 'copied'));
  } catch {
    prompt(t(lang, 'copy'), text);
  }
}

let toastTimer = 0;
function toast(message: string) {
  const node = $('[data-toast]');
  node.textContent = message;
  clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => { node.textContent = ''; }, 2500);
}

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

const unknownAllowed = (f: Filters) => f.fewDebts && sameSet(f.occupancy, ['livre', 'desconhecido']);

const sameSet = (a: string[], b: string[]) => a.length === b.length && a.every((x) => b.includes(x));

function renderSummary() {
  const box = $('[data-summary]');
  box.hidden = !meta;
  if (!meta) return;
  const n = result.matches.length;
  const total = pool().length;
  const count = n === 1 ? t(lang, 'count_one') : t(lang, 'count', { n: fmt.number(n, lang) });
  $('[data-count]').replaceChildren(
    h('strong', {}, count),
    ...(n < total ? [` ${t(lang, 'ofTotal', { n: fmt.number(total, lang) })}`] : []),
  );

  const about = $('[data-about]');
  const preset = presetOf(current);
  const own = mine.find((m) => { const f = fromQuery(`?${m.query}`); return f && signature(f) === signature(current); });
  const parts: Node[] = [
    aboutBlock(h('p', { class: `lx-about${aboutOpen ? ' is-open' : ''}`, id: 'lx-about' }, preset ? t(lang, `about_${preset}`) : own ? own.name : t(lang, 'about_custom'),
      current.horizon !== null && ` ${t(lang, 'horizonNote', { n: current.horizon })}`,
      (current.sort === 'retorno' || current.sort === 'ajustado') && ` ${t(lang, 'retorno_note')}`)),
  ];

  // A search that lets the silent ones through has to say so.
  if (unknownAllowed(current)) parts.push(h('p', { class: 'lx-warn', 'data-unknown': true }, t(lang, 'flipUnknown')));

  // A ready-made search is already named and explained: its pills would only say it again.
  const active = preset ? [] : pills(current);
  if (active.length) {
    parts.push(h('div', { class: 'lx-pills' }, ...active.map((p) =>
      h('button', { type: 'button', class: 'lx-pill', 'aria-label': t(lang, 'removeFilter', { what: p.label }), click: () => change(p.without) }, `${p.label} ×`))));
  }

  const notes: Node[] = [];
  for (const [key, held] of Object.entries(result.missing) as [Missing, number][]) {
    notes.push(h('button', {
      type: 'button', class: 'lx-note', 'data-missing': key,
      click: () => change(key === 'baixa' ? { includeLow: true } : { show: [...current.show, key] }),
    }, `${t(lang, `miss_${key}`, { n: fmt.number(held, lang) })}: `, h('u', {}, t(lang, key === 'baixa' ? 'include' : 'show'))));
  }
  for (const key of current.show) {
    notes.push(h('button', { type: 'button', class: 'lx-note', click: () => change({ show: current.show.filter((k) => k !== key) }) }, `${t(lang, `showing_${key}`)} ×`));
  }
  if (current.includeLow && (current.returnMin !== null || current.room || current.marginMin !== null)) {
    notes.push(h('button', { type: 'button', class: 'lx-note', click: () => change({ includeLow: false }) }, `${t(lang, 'showing_baixa')} ×`));
  }
  if (notes.length) parts.push(h('div', { class: 'lx-notes' }, ...notes));

  const all = $<HTMLButtonElement>('[data-all]');
  all.hidden = n >= total;
  all.textContent = t(lang, past ? 'seeAllPast' : 'seeAll', { n: fmt.number(total, lang) });

  const actions: Node[] = [];
  if (!preset && !own) {
    const name = h('input', { type: 'text', maxlength: 40, required: true, 'aria-label': t(lang, 'searchName'), placeholder: t(lang, 'searchName') });
    const holder = h('form', {
      class: 'lx-savesearch', hidden: true,
      submit: (event) => {
        event.preventDefault();
        if (!name.value.trim()) return;
        mine = [...mine.filter((m) => m.name !== name.value.trim()), { name: name.value.trim(), query: toQuery(current) }].slice(-12);
        write(STORE.mine, mine);
        render();
      },
    }, name, h('button', { type: 'submit', class: 'lx-btn lx-btn--solid' }, t(lang, 'save')));
    actions.push(h('button', { type: 'button', class: 'lx-btn', 'data-save-search': true, click: () => { holder.hidden = false; name.focus(); } }, t(lang, 'saveSearch')), holder);
  }
  if (actions.length) parts.push(h('div', { class: 'lx-summary__actions' }, ...actions));
  about.replaceChildren(...parts);
  clampAbout();
}

/** The explanation takes two lines until asked for more. */
let aboutOpen = false;
function aboutBlock(text: HTMLElement): HTMLElement {
  const more = h('button', { type: 'button', class: 'lx-link lx-more-about', 'aria-controls': text.id, 'aria-expanded': String(aboutOpen) },
    t(lang, aboutOpen ? 'about_less' : 'about_more'));
  more.addEventListener('click', () => {
    aboutOpen = !aboutOpen;
    text.classList.toggle('is-open', aboutOpen);
    more.setAttribute('aria-expanded', String(aboutOpen));
    more.textContent = t(lang, aboutOpen ? 'about_less' : 'about_more');
  });
  return h('div', { class: 'lx-about-row' }, text, more);
}

/** No "mais" when two lines already hold it all. */
function clampAbout() {
  const text = root.querySelector<HTMLElement>('.lx-about');
  const more = root.querySelector<HTMLElement>('.lx-more-about');
  if (text && more) more.hidden = !aboutOpen && text.scrollHeight <= text.clientHeight + 1;
}
window.addEventListener('resize', clampAbout);
void document.fonts.ready.then(clampAbout);

function renderEmpty() {
  const box = $('[data-empty]');
  box.hidden = true;
  const say = (...children: (Node | string)[]) => {
    box.replaceChildren(...children);
    box.hidden = false;
  };
  if (failure) {
    return say(h('p', {}, t(lang, failure)), h('button', { type: 'button', class: 'lx-btn', click: () => void load() }, t(lang, 'retry')));
  }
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

function renderList() {
  const list = $('[data-list]');
  list.replaceChildren(...result.matches.filter((i) => i.listing.id !== pinned).slice(0, shown).map(buildCard));
  $('[data-more]').hidden = shown >= result.matches.length;

  const holder = $('[data-pinned]');
  const item = pinned ? itemById(pinned) : undefined;
  const clear = () => {
    pinned = '';
    pinnedGone = false;
    history.replaceState(null, '', location.pathname + location.search);
    render();
  };
  if (!item && !pinnedGone) return holder.replaceChildren();
  holder.replaceChildren(
    h('div', { class: 'lx-pinned__head' }, h('span', {}, t(lang, item ? 'linked' : 'linkedGone')),
      h('button', { type: 'button', class: 'lx-btn', click: clear }, t(lang, 'close'))),
    ...(item ? [h('ul', { class: 'lx-list' }, buildCard(item))] : []),
  );
}

function renderControls() {
  const preset = presetOf(current);
  const chip = (label: string, pressed: boolean, click: () => void, attrs: Record<string, string> = {}) =>
    h('button', { type: 'button', class: 'lx-chip', 'aria-pressed': String(pressed), click, ...attrs }, label);

  const presetChip = (id: PresetId) => chip(t(lang, `preset_${id}`), preset === id, () => choose(PRESETS[id]), { 'data-preset': id });
  // The two short lists never scroll out of sight: they have a row of their own.
  keepScroll($('[data-lead]'), LEAD.map(presetChip));
  keepScroll($('[data-presets]'), [
    ...PRESET_IDS.filter((id) => !LEAD.includes(id)).map(presetChip),
    ...mine.map((m) => {
      const f = fromQuery(`?${m.query}`) ?? filters();
      return h('span', { class: 'lx-own' },
        chip(`★ ${m.name}`, signature(f) === signature(current), () => choose(f)),
        h('button', {
          type: 'button', class: 'lx-chip', 'aria-label': t(lang, 'removeSearch', { name: m.name }),
          click: () => { mine = mine.filter((x) => x !== m); write(STORE.mine, mine); render(); },
        }, '×'));
    }),
  ]);

  // With the whole high-end list on, no chip reads as picked: the first tap narrows to that place.
  const bundle = sameSet(current.hoods, HIGH_END_HOODS);
  const picked = new Set(bundle ? [] : current.hoods.map(hoodKey));
  const extra = bundle ? [] : current.hoods.filter((name) => !CHIP_HOODS.some((c) => hoodKey(c) === hoodKey(name)));
  keepScroll($('[data-hoods]'), [
    ...[...extra, ...current.cities].map((name) => chip(name, true, () =>
      change({ hoods: current.hoods.filter((x) => x !== name), cities: current.cities.filter((x) => x !== name) }))),
    ...CHIP_HOODS.map((name) => chip(name, picked.has(hoodKey(name)), () => toggleHood(name), { 'data-hood': name })),
  ]);

  const badge = $('[data-badge]');
  const count = activeCount(current);
  badge.hidden = !count;
  badge.textContent = count ? String(count) : '';
  badge.setAttribute('aria-label', t(lang, 'filtersActive', { n: count }));
  $<HTMLSelectElement>('[data-sort]').value = current.sort;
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
  if (document.activeElement !== search) search.value = current.q;
}

/** Rebuilding a row of chips must not throw it back to the start, or lose the focused chip. */
function keepScroll(strip: HTMLElement, children: Node[]) {
  const left = strip.scrollLeft;
  const focused = strip.contains(document.activeElement) ? document.activeElement!.textContent : null;
  strip.replaceChildren(...children);
  strip.scrollLeft = left;
  // Keep the picked chip in sight without moving the page.
  const on = strip.querySelector<HTMLElement>('[aria-pressed="true"]');
  if (on && (on.offsetLeft < strip.scrollLeft || on.offsetLeft + on.offsetWidth > strip.scrollLeft + strip.clientWidth)) {
    strip.scrollLeft = on.offsetLeft - 12;
  }
  markScroll(strip);
  if (focused !== null) [...strip.querySelectorAll('button')].find((b) => b.textContent === focused)?.focus({ preventScroll: true });
}

function markScroll(strip: HTMLElement) {
  const box = strip.parentElement!;
  box.toggleAttribute('data-left', strip.scrollLeft > 4);
  box.toggleAttribute('data-right', strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 4);
}

function renderMeta() {
  const line = $('[data-updated]');
  const stale = $('[data-stale]');
  stale.hidden = true;
  if (failure) return void (line.textContent = t(lang, failure));
  if (!meta) return void (line.textContent = t(lang, 'loading'));
  const sources = Array.isArray(meta.sources) ? meta.sources : [];
  const date = fmt.stamp(meta.updated, lang);
  const caixa = fmt.day(meta.caixa_date, lang);
  line.textContent = [
    date && t(lang, 'updated', { date }),
    sources.length && t(lang, 'sourcesOk', { ok: sources.filter((s) => s.ok).length, total: sources.length }),
    caixa && t(lang, 'caixaDate', { date: caixa }),
  ].filter(Boolean).join(' · ');
  const age = Math.floor(fmt.daysSince(meta.updated));
  if (age >= 3) {
    stale.textContent = t(lang, 'stale', { days: age });
    stale.hidden = false;
  }
  const details = $<HTMLDetailsElement>('[data-sources]');
  details.hidden = !sources.length;
  details.querySelector('ul')!.replaceChildren(...sources.map((s) =>
    h('li', {}, h('strong', {}, s.name), `: ${s.ok ? t(lang, 'sourceOk', { count: fmt.number(s.count ?? 0, lang) }) : t(lang, 'sourceFail')}`, s.note && h('span', {}, ` (${s.note})`))));
}

function compute() {
  result = applyFilters(pool(), current, ctx, past);
}

function render() {
  compute();
  renderMeta();
  renderControls();
  renderSummary();
  renderList();
  renderEmpty();
}

// ---- changes ----

function remember() {
  const query = toQuery(current);
  write(STORE.search, query);
  history.replaceState(null, '', `${location.pathname}?${query}${past ? '&ver=passados' : ''}${location.hash}`);
}

function change(partial: Partial<Filters>, sync = true) {
  current = filters({ ...current, ...partial });
  shown = PAGE;
  remember();
  render();
  if (sync) fillForm();
}

function choose(preset: Filters) {
  search.value = '';
  hideSuggestions();
  change(preset);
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
    for (const [name, city] of [[item.listing.neighbourhood, false], [item.listing.city, true]] as const) {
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
    if (name) change({ hoods: [name], cities: [], q: '' });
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

const LIST_FIELDS = ['kinds', 'hows', 'whos', 'occupancy'] as const;
const NUMBER_FIELDS = ['priceMin', 'priceMax', 'areaMin', 'areaMax', 'bedrooms', 'discountMin', 'returnMin', 'marginMin'] as const;
const BOOL_FIELDS = ['saved', 'room', 'luxury', 'fewDebts', 'quick', 'includeLow'] as const;
const SCALE: Partial<Record<string, number>> = { priceMin: 1000, priceMax: 1000 };
const control = (name: string) => form.elements.namedItem(name) as HTMLInputElement;

/** "1.500", "1500" and "1,5" as people type them in Brazil. */
function parse(text: string): number | null {
  const clean = text.replace(/\s/g, '').replace(/\.(?=\d{3}\b)/g, '').replace(',', '.');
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
    if (input !== document.activeElement) input.value = value === null ? '' : String(value / (SCALE[name] ?? 1)).replace('.', ',');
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

/** Months until sale, from either slider. A search that fixed its own period gives way to the person's. */
let holdTimer = 0;
function setHold(n: number) {
  clearTimeout(holdTimer);
  holdTimer = window.setTimeout(() => {
    const fixed = current.horizon !== null;
    applySettings({ ...settings, holdMonths: n }, !fixed);
    if (fixed) change({ horizon: null });
  }, 150);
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

/** The four that move the maximum bid most come first. */
const SETTING_ORDER: (keyof Settings)[] = [
  'holdMonths', 'hurdleMonth', 'flagPremiumMonth', 'renovationPerM2', 'condoPerM2Month', 'annualIptu',
  'evictionMonths', 'askingDiscount', 'sellingCost', 'commission', 'itbi', 'registry', 'unknownDebts',
];

function holdField(): HTMLElement {
  const input = h('input', { type: 'range', name: 'holdMonths', min: HOLD_RANGE[0], max: HOLD_RANGE[1], step: 1 });
  input.value = String(current.horizon ?? settings.holdMonths);
  const out = h('output', {}, monthsText(Number(input.value)));
  input.addEventListener('input', () => {
    out.textContent = monthsText(Number(input.value));
    setHold(Number(input.value));
  });
  return h('label', { class: 'lx-field' }, h('span', {}, `${t(lang, 'set_holdMonths')}: `, out), input);
}

function renderSettings() {
  $('[data-settings]').replaceChildren(...SETTING_ORDER.map((key) => {
    if (key === 'holdMonths') return holdField();
    const value = settings[key];
    const input = h('input', {
      name: key, inputmode: 'decimal', autocomplete: 'off',
      placeholder: key === 'itbi' ? t(lang, 'automatic') : String(DEFAULTS[key]).replace('.', ','),
    });
    input.value = value === null ? '' : String(value).replace('.', lang === 'pt' ? ',' : '.');
    let timer = 0;
    input.addEventListener('input', () => {
      clearTimeout(timer);
      timer = window.setTimeout(() => {
        const next = parse(input.value);
        applySettings({ ...settings, [key]: next ?? DEFAULTS[key] });
      }, 300);
    });
    return h('label', { class: 'lx-field' }, t(lang, `set_${key}`), input);
  }));
}

function applySettings(next: Settings, draw = true) {
  settings = next;
  cache.clear();
  write(STORE.settings, Object.fromEntries(Object.entries(next).filter(([k, v]) => v !== DEFAULTS[k as keyof Settings])));
  if (draw) render();
}

dialog('settings').querySelector('form')!.addEventListener('submit', (event) => event.preventDefault());
$('[data-reset]').addEventListener('click', () => {
  applySettings({ ...DEFAULTS });
  renderSettings();
});

// ---- dialogs, language, the rest ----

function openDialog(name: string) {
  if (name === 'filters') fillForm();
  if (name === 'settings') renderSettings();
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
  form.querySelectorAll<HTMLElement>('[data-term]').forEach((el) => { el.textContent = byId.get(el.dataset.term!)![lang]; });
  renderGlossary();
}

root.querySelectorAll<HTMLElement>('[data-open]').forEach((b) => b.addEventListener('click', () => openDialog(b.dataset.open!)));
root.querySelectorAll('dialog').forEach((d) => {
  d.querySelectorAll('[data-close]').forEach((b) => b.addEventListener('click', () => d.close()));
  // A tap on the dimmed area outside closes it.
  d.addEventListener('click', (event) => { if (event.target === d) d.close(); });
});
root.querySelectorAll<HTMLElement>('[data-lang]').forEach((b) => b.addEventListener('click', () => {
  lang = b.dataset.lang as Lang;
  write(STORE.lang, lang);
  applyLang();
  render();
}));
root.querySelectorAll<HTMLElement>('[data-view]').forEach((b) => b.addEventListener('click', async () => {
  past = b.dataset.view === 'past';
  shown = PAGE;
  remember();
  render();
  if (past) {
    await loadPast();
    render();
  }
}));
$('[data-all]').addEventListener('click', () => choose(PRESETS.tudo));
$<HTMLSelectElement>('[data-sort]').addEventListener('change', (event) => change({ sort: (event.target as HTMLSelectElement).value as Sort }));

function showMore() {
  const next = result.matches.filter((i) => i.listing.id !== pinned).slice(shown, shown + PAGE);
  shown += PAGE;
  $('[data-list]').append(...next.map(buildCard));
  $('[data-more]').hidden = shown >= result.matches.length;
}
const more = $('[data-more]');
more.addEventListener('click', showMore);
new IntersectionObserver((entries) => { if (entries[0].isIntersecting && !more.hidden) showMore(); }, { rootMargin: '400px' }).observe(more);
window.addEventListener('hashchange', () => void followHash());

root.querySelectorAll<HTMLElement>('.lx-strip').forEach((strip) => {
  strip.addEventListener('scroll', () => markScroll(strip), { passive: true });
  new ResizeObserver(() => markScroll(strip)).observe(strip);
});
initTooltip(() => lang);
applyLang();
void load();
