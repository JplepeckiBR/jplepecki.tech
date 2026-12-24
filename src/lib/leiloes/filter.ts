// The filters, the sort and the shareable URL. No DOM here.
import type { Estimate, Kind, Listing } from './types';
import { HOWS, WHOS, howSold, whoSells, type How, type Who } from './classify.ts';
import { discount, mainArea, timing, type Timing } from './format.ts';

export type Occupancy = 'livre' | 'ocupado' | 'desconhecido';
export type Sort = 'data' | 'ajustado' | 'retorno' | 'desconto' | 'preco' | 'preco_desc';
/** Why a listing that otherwise matches is held back. */
export type Missing = 'preco' | 'area' | 'quartos' | 'data' | 'ocupacao' | 'desconto' | 'retorno' | 'baixa';

export interface Filters {
  hoods: string[];
  cities: string[];
  q: string;
  kinds: Kind[];
  priceMin: number | null;
  priceMax: number | null;
  areaMin: number | null;
  areaMax: number | null;
  bedrooms: number | null;
  hows: How[];
  whos: Who[];
  occupancy: Occupancy[];
  from: string;
  to: string;
  saved: boolean;
  discountMin: number | null;
  returnMin: number | null;
  /** Only listings whose minimum is not above the maximum bid. */
  room: boolean;
  /** Margin to market value, (marketValue − price) / marketValue, in %. */
  marginMin: number | null;
  /** Months of holding used for the return, when a preset fixes it. */
  horizon: number | null;
  luxury: boolean;
  fewDebts: boolean;
  /** Bank sale or extrajudicial auction. */
  quick: boolean;
  includeLow: boolean;
  show: Missing[];
  sort: Sort;
}

export const EMPTY: Readonly<Filters> = Object.freeze({
  hoods: [], cities: [], q: '', kinds: [], priceMin: null, priceMax: null, areaMin: null, areaMax: null,
  bedrooms: null, hows: [], whos: [], occupancy: [], from: '', to: '', saved: false, discountMin: null,
  returnMin: null, room: false, marginMin: null, horizon: null, luxury: false, fewDebts: false, quick: false, includeLow: false, show: [], sort: 'data',
});

export function filters(partial: Partial<Filters> = {}): Filters {
  const out = { ...EMPTY, ...partial } as unknown as Record<string, unknown>;
  for (const [key, value] of Object.entries(out)) if (Array.isArray(value)) out[key] = [...value];
  return out as unknown as Filters;
}

export const norm = (s: string | undefined) =>
  (s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().trim();

const ALIASES: Record<string, string> = {
  'recreio dos bandeirantes': 'recreio',
  barra: 'barra da tijuca',
};

export function hoodKey(name: string | undefined): string {
  const key = norm(name).replace(/\s*\(.*?\)/g, '').replace(/\s+/g, ' ');
  return ALIASES[key] ?? key;
}

const RIO = 'rio de janeiro';
/** The well-known neighbourhoods and their city: elsewhere the same name is another place. */
export const HOME_CITY: Readonly<Record<string, string>> = {
  'barra da tijuca': RIO, recreio: RIO, joa: RIO, 'sao conrado': RIO, itanhanga: RIO, leblon: RIO, ipanema: RIO, lagoa: RIO, gavea: RIO,
  'jardim botanico': RIO, copacabana: RIO, leme: RIO, urca: RIO, botafogo: RIO, flamengo: RIO, tijuca: RIO, icarai: 'niteroi',
};

/** The neighbourhood as a search names it: "Flamengo", but "Flamengo, Maricá" for the one that is not in Rio. */
export function hoodName(name: string | undefined, city: string | undefined): string {
  const home = HOME_CITY[hoodKey(name)];
  return home && city && norm(city) !== home ? `${name}, ${city}` : name ?? '';
}

export interface Item extends Timing {
  hood: string;
  city: string;
  how: How;
  who: Who;
  hay: string;
  area?: number;
  discount?: number;
}

export function toItem(raw: Listing, now: string): Item {
  const t = timing(raw, now);
  const l = t.listing;
  return {
    ...t,
    hood: hoodKey(hoodName(l.neighbourhood, l.city)),
    city: norm(l.city),
    how: howSold(l),
    who: whoSells(l),
    hay: norm([l.neighbourhood, l.city, l.address, l.condo, l.cep, l.cep?.replace(/\D/g, ''), l.matricula, l.case_number,
      l.seller, l.auctioneer, ...(l.sources ?? []).map((s) => s.name)].filter(Boolean).join(' | ')),
    area: mainArea(l),
    discount: discount(l),
  };
}

export interface Context {
  estimate(item: Item, horizon: number | null): Estimate | null;
  isSaved(item: Item): boolean;
}

export interface Result {
  matches: Item[];
  missing: Partial<Record<Missing, number>>;
}

interface Sets { hoods: Set<string>; cities: Set<string>; q: string[] }

/** false: does not match. Otherwise what holds it back (null: a match). */
function check(item: Item, f: Filters, ctx: Context, sets: Sets): false | Missing | null {
  const l = item.listing;
  // Neighbourhood and city chips add up: "Leblon" plus "Niterói" shows both.
  if ((sets.hoods.size || sets.cities.size) && !sets.hoods.has(item.hood) && !sets.cities.has(item.city)) return false;
  if (!sets.q.every((word) => item.hay.includes(word))) return false;
  if (f.kinds.length && !f.kinds.includes(l.kind)) return false;
  if (f.hows.length && !f.hows.includes(item.how)) return false;
  if (f.whos.length && !f.whos.includes(item.who)) return false;
  if (f.saved && !ctx.isSaved(item)) return false;
  if (f.luxury && !(l.furnished || l.luxury)) return false;
  if (f.quick && !(l.modality === 'extrajudicial' || (l.sale && l.sale !== 'leilao'))) return false;
  if (f.fewDebts && (l.debts?.iptu === 'comprador' || l.debts?.condo === 'comprador' || (l.flags?.length ?? 0) > 0)) return false;

  let held: Missing | null = null;
  // Returns false only when the value is known and out of range.
  const need = (key: Missing, value: number | string | undefined, ok: () => boolean): boolean => {
    if (value !== undefined && value !== '') return ok();
    if (!f.show.includes(key)) held ??= key;
    return true;
  };

  if (f.priceMin !== null || f.priceMax !== null) {
    if (!need('preco', l.price, () => (f.priceMin === null || l.price! >= f.priceMin) && (f.priceMax === null || l.price! <= f.priceMax))) return false;
  }
  if (f.areaMin !== null || f.areaMax !== null) {
    if (!need('area', item.area, () => (f.areaMin === null || item.area! >= f.areaMin) && (f.areaMax === null || item.area! <= f.areaMax))) return false;
  }
  if (f.bedrooms !== null && !need('quartos', l.bedrooms, () => l.bedrooms! >= f.bedrooms!)) return false;
  if (f.from || f.to) {
    const date = (item.next ?? (item.past ? item.last : undefined))?.slice(0, 10);
    if (!need('data', date, () => (!f.from || date! >= f.from) && (!f.to || date! <= f.to))) return false;
  }
  if (f.occupancy.length) {
    const value: Occupancy = l.occupancy ?? 'desconhecido';
    if (!f.occupancy.includes(value)) {
      if (value !== 'desconhecido') return false;
      if (!f.show.includes('ocupacao')) held ??= 'ocupacao';
    }
  }
  if (f.discountMin !== null && !need('desconto', item.discount, () => item.discount! >= f.discountMin!)) return false;
  if (f.returnMin !== null) {
    const est = ctx.estimate(item, f.horizon);
    if (!need('retorno', est?.returnPct, () => est!.returnPct >= f.returnMin!)) return false;
  }
  if (f.room || f.marginMin !== null) {
    const est = ctx.estimate(item, f.horizon);
    if (f.room && !need('retorno', est?.room, () => est!.room >= 0)) return false;
    const margin = est ? ((est.marketValue - l.price!) / est.marketValue) * 100 : undefined;
    if (f.marginMin !== null && !need('retorno', margin, () => margin! >= f.marginMin!)) return false;
  }
  // A weak estimate must not fill a list that is about what the estimate says.
  if ((f.returnMin !== null || f.room || f.marginMin !== null) && !f.includeLow) {
    if (ctx.estimate(item, f.horizon)?.confidence === 'baixa') held ??= 'baixa';
  }
  return held;
}

export function applyFilters(items: Item[], f: Filters, ctx: Context, past = false): Result {
  const sets: Sets = {
    hoods: new Set(f.hoods.map(hoodKey)),
    cities: new Set(f.cities.map(norm)),
    q: norm(f.q).split(/\s+/).filter(Boolean),
  };
  const matches: Item[] = [];
  const missing: Result['missing'] = {};
  for (const item of items) {
    const held = check(item, f, ctx, sets);
    if (held === false) continue;
    if (held) missing[held] = (missing[held] ?? 0) + 1;
    else matches.push(item);
  }
  return { matches: sortItems(matches, f, ctx, past), missing };
}

export function sortItems(items: Item[], f: Filters, ctx: Context, past = false): Item[] {
  const key = new Map<Item, [number, number | string]>();
  for (const item of items) {
    let group = 0;
    let value: number | string = 0;
    if (f.sort === 'data') {
      const date = past ? item.last : item.next;
      group = date ? 0 : 1;
      value = date ?? '';
    } else if (f.sort === 'retorno' || f.sort === 'ajustado') {
      // Solid estimates first, weak ones after them, then listings without one.
      const est = ctx.estimate(item, f.horizon);
      group = !est ? 2 : est.confidence === 'baixa' ? 1 : 0;
      value = est ? -(f.sort === 'ajustado' ? est.excessMonthPct : est.returnPct) : 0;
    } else if (f.sort === 'desconto') {
      group = item.discount === undefined ? 1 : 0;
      value = -(item.discount ?? 0);
    } else {
      const price = item.listing.price;
      group = price === undefined ? 1 : 0;
      value = (f.sort === 'preco' ? 1 : -1) * (price ?? 0);
    }
    key.set(item, [group, value]);
  }
  // Finished auctions read newest first.
  const direction = past && f.sort === 'data' ? -1 : 1;
  return items.sort((a, b) => {
    const [ga, va] = key.get(a)!;
    const [gb, vb] = key.get(b)!;
    if (ga !== gb) return ga - gb;
    const d = typeof va === 'number' ? va - (vb as number) : va < vb ? -1 : va > vb ? 1 : 0;
    return d * direction;
  });
}

/** How many filters are on, for the badge on the "Filtros" button. */
export function activeCount(f: Filters): number {
  return [
    f.hoods.length || f.cities.length, f.q, f.kinds.length, f.priceMin !== null || f.priceMax !== null,
    f.areaMin !== null || f.areaMax !== null, f.bedrooms !== null, f.hows.length, f.whos.length, f.room, f.marginMin !== null,
    f.occupancy.length, f.from || f.to, f.saved, f.discountMin !== null, f.returnMin !== null, f.luxury,
    f.fewDebts, f.quick,
  ].filter(Boolean).length;
}

const LISTS = { b: 'hoods', c: 'cities', t: 'kinds', como: 'hows', quem: 'whos', o: 'occupancy', sem: 'show' } as const;
const NUMBERS = { pmin: 'priceMin', pmax: 'priceMax', amin: 'areaMin', amax: 'areaMax', qt: 'bedrooms', d: 'discountMin', r: 'returnMin', mm: 'marginMin', h: 'horizon' } as const;
const BOOLEANS = { s: 'saved', luxo: 'luxury', pd: 'fewDebts', rap: 'quick', baixa: 'includeLow', cabe: 'room' } as const;
const TEXTS = { q: 'q', de: 'from', ate: 'to' } as const;
const ALLOWED: Record<string, readonly string[]> = {
  t: ['apartamento', 'casa', 'terreno', 'comercial', 'rural', 'garagem', 'outro'],
  como: HOWS,
  quem: WHOS,
  o: ['livre', 'ocupado', 'desconhecido'],
  sem: ['preco', 'area', 'quartos', 'data', 'ocupacao', 'desconto', 'retorno', 'baixa'],
};
const SORTS: Sort[] = ['data', 'ajustado', 'retorno', 'desconto', 'preco', 'preco_desc'];

export function toParams(f: Filters): URLSearchParams {
  const p = new URLSearchParams();
  const get = f as unknown as Record<string, unknown>;
  for (const [key, field] of Object.entries(LISTS)) if ((get[field] as string[]).length) p.set(key, (get[field] as string[]).join('|'));
  for (const [key, field] of Object.entries(NUMBERS)) if (get[field] !== null) p.set(key, String(get[field]));
  for (const [key, field] of Object.entries(BOOLEANS)) if (get[field]) p.set(key, '1');
  for (const [key, field] of Object.entries(TEXTS)) if (get[field]) p.set(key, get[field] as string);
  if (f.sort !== EMPTY.sort) p.set('ord', f.sort);
  return p;
}

// Links and saved searches made before "como" say the sale (v) and the modality (m).
const OLD_SALES: Record<string, How[]> = {
  leilao: ['judicial', 'extrajudicial', 'desconhecido'],
  licitacao_aberta: ['licitacao'],
  venda_online: ['online'],
  venda_direta: ['direta'],
};
const OLD_MODALITIES: Record<string, How[]> = { judicial: ['judicial'], extrajudicial: ['extrajudicial'] };
export const OLD_KEYS = ['v', 'm'];

function oldHows(p: URLSearchParams): How[] {
  const read = (key: string, map: Record<string, How[]>) =>
    (p.get(key) ?? '').split('|').flatMap((v) => (Object.hasOwn(map, v) ? map[v] : []));
  const sales = read('v', OLD_SALES);
  const modalities = read('m', OLD_MODALITIES);
  if (!sales.length || !modalities.length) return [...new Set([...sales, ...modalities])];
  const both = sales.filter((how) => modalities.includes(how));
  // Nothing in common would read as "no filter": keep the form of sale, which the person also asked for.
  return [...new Set(both.length ? both : sales)];
}

export function fromParams(p: URLSearchParams): Filters {
  const out = filters() as unknown as Record<string, unknown>;
  for (const [key, field] of Object.entries(LISTS)) {
    const values = (p.get(key) ?? '').split('|').filter(Boolean).slice(0, 60);
    out[field] = ALLOWED[key] ? values.filter((v) => ALLOWED[key].includes(v)) : values;
  }
  for (const [key, field] of Object.entries(NUMBERS)) {
    const value = Number(p.get(key) || NaN);
    out[field] = Number.isFinite(value) && value >= 0 ? value : null;
  }
  for (const [key, field] of Object.entries(BOOLEANS)) out[field] = p.get(key) === '1';
  for (const [key, field] of Object.entries(TEXTS)) out[field] = (p.get(key) ?? '').slice(0, 80);
  for (const field of ['from', 'to']) if (!/^\d{4}-\d{2}-\d{2}$/.test(out[field] as string)) out[field] = '';
  if (!(out.hows as How[]).length) out.hows = oldHows(p);
  const sort = p.get('ord') as Sort;
  out.sort = SORTS.includes(sort) ? sort : EMPTY.sort;
  return out as unknown as Filters;
}

export const PARAM_KEYS = ['p', 'ord', ...OLD_KEYS, ...Object.keys(LISTS), ...Object.keys(NUMBERS), ...Object.keys(BOOLEANS), ...Object.keys(TEXTS)];
