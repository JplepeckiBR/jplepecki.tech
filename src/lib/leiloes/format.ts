// Plain formatting and date rules. No DOM here, so node --test can run it.
import type { Listing } from './types';

export type Lang = 'pt' | 'en';

const locale = (lang: Lang) => (lang === 'pt' ? 'pt-BR' : 'en-GB');
const cache = new Map<string, Intl.NumberFormat>();

function nf(lang: Lang, options: Intl.NumberFormatOptions): Intl.NumberFormat {
  const key = lang + JSON.stringify(options);
  let found = cache.get(key);
  if (!found) cache.set(key, (found = new Intl.NumberFormat(locale(lang), options)));
  return found;
}

export const number = (value: number, lang: Lang, digits = 0) =>
  nf(lang, { maximumFractionDigits: digits }).format(value);

export const money = (value: number, lang: Lang) =>
  nf(lang, { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 }).format(value);

/** "R$ 2,0 mi", "R$ 640 mil": what a glance needs. Under a thousand, the full amount. */
export function short(value: number, lang: Lang, digits = 1): string {
  const size = Math.abs(value);
  const fixed = (v: number, d: number) => nf(lang, { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  if (size >= 999_500) return `R$ ${fixed(value / 1e6, digits)} ${lang === 'pt' ? 'mi' : 'm'}`;
  if (size >= 1000) return `R$ ${fixed(value / 1e3, size >= 9950 || size % 1000 === 0 ? 0 : 1)} ${lang === 'pt' ? 'mil' : 'k'}`;
  return money(value, lang);
}

export const percent = (value: number, lang: Lang, digits = 0) => `${number(value, lang, digits)}%`;

export const area = (value: number, lang: Lang) => `${number(value, lang)} m²`;

/** "Now" in São Paulo as "YYYY-MM-DD HH:MM", the same shape the data uses, so strings compare. */
export function nowSaoPaulo(date = new Date()): string {
  const parts = Object.fromEntries(
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'America/Sao_Paulo',
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      hourCycle: 'h23',
    })
      .formatToParts(date)
      .map((part) => [part.type, part.value]),
  );
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}`;
}

const DATE = /^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2}))?/;

/** A date without a time lasts until the end of that day. */
export function isOver(date: string, now: string): boolean {
  return date.length <= 10 ? date < now.slice(0, 10) : date.replace('T', ' ') < now;
}

/** "07/01/2027 às 11h" / "07/01/2027, 11:00". Returns '' for anything that is not a date. */
export function day(date: string | undefined, lang: Lang): string {
  const m = date ? DATE.exec(date) : null;
  if (!m) return '';
  const [, y, mo, d, h, min] = m;
  const base = `${d}/${mo}/${y}`;
  if (!h) return base;
  if (lang === 'en') return `${base}, ${h}:${min}`;
  return `${base} às ${h}h${min === '00' ? '' : min}`;
}

const MONTHS: Record<Lang, string[]> = {
  pt: ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
};

/** "23 fev", or "23 fev, 11h" with `hour`. */
export function dayShort(date: string | undefined, lang: Lang, hour = false): string {
  const m = date ? DATE.exec(date) : null;
  if (!m) return '';
  const [, , mo, d, h, min] = m;
  const base = `${Number(d)} ${MONTHS[lang][Number(mo) - 1]}`;
  if (!hour || !h || `${h}:${min}` === '00:00') return base;
  return `${base}, ${lang === 'en' ? `${h}:${min}` : `${Number(h)}h${min === '00' ? '' : min}`}`;
}

/** "quarta, 23 de dezembro" */
export function dayLong(date: string, lang: Lang): string {
  return new Intl.DateTimeFormat(locale(lang), { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' })
    .format(new Date(`${date.slice(0, 10)}T12:00:00Z`)).replace('-feira', '');
}

/** YYYY-MM-DD, that many days later. */
export function daysAfter(date: string, days: number): string {
  return new Date(Date.parse(`${date.slice(0, 10)}T12:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10);
}

/** The ISO instant of `updated`, shown in São Paulo time. */
export function stamp(iso: string | undefined, lang: Lang): string {
  const date = new Date(iso ?? '');
  if (Number.isNaN(date.getTime())) return '';
  return day(nowSaoPaulo(date), lang);
}

export function daysSince(iso: string, now = new Date()): number {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? 0 : (now.getTime() - date.getTime()) / 86_400_000;
}

export const safeUrl = (url: unknown): string | undefined =>
  typeof url === 'string' && /^https?:\/\/[^\s]+$/i.test(url) ? url : undefined;

/** The area a buyer compares: private built area, or the plot for land. */
export function mainArea(l: Listing): number | undefined {
  const value = l.kind === 'terreno' ? (l.area_land ?? l.area_total ?? l.area_private) : (l.area_private ?? l.area_total);
  return value && value > 0 ? value : undefined;
}

/** Percent below the appraisal, when both are known. */
export function discount(l: Listing): number | undefined {
  if (!l.price || !l.appraisal) return undefined;
  return Math.max(0, (1 - l.price / l.appraisal) * 100);
}

export interface Timing {
  /** The listing with price and price_round as they stand now, even if the file is stale. */
  listing: Listing;
  next?: string;
  last?: string;
  past: boolean;
  /** Only for a direct sale in phases. */
  phase?: Phase;
}

/** A direct sale in phases has one price at a time, unlike an auction, where one can wait for the cheaper date. */
export interface Phase {
  n: number;
  /** When it opens, if it has not yet. */
  opens?: string;
  /** The last moment of this price, following phases at the same price included. Absent when no end is published. */
  until?: string;
  /** The next cheaper phase: `from` its published opening, else `after` the end of what comes before it, else neither. */
  later?: { n: number; min: number; from?: string; after?: string };
}

/** The latest of some ends; undefined when one is not published. A date without a time lasts the whole day. */
const latest = (rounds: { date?: string }[]): string | undefined => {
  const at = (d: string) => (d.length <= 10 ? `${d} 23:59` : d.replace('T', ' '));
  return rounds.every((r) => r.date) ? rounds.map((r) => r.date!).sort((a, b) => (at(a) < at(b) ? -1 : 1)).at(-1) : undefined;
};

/** The phase on now, or the first to open; `min` is absent when it publishes no price. Undefined when the sale has no phases, or all are over. */
function phaseAt(l: Listing, now: string): { phase: Phase; min?: number } | undefined {
  if (l.sale !== 'venda_direta' || (l.rounds?.length ?? 0) < 2) return undefined;
  const all = [...l.rounds!].sort((a, b) => a.n - b.n);
  const going = all.map((r) => !r.date || !isOver(r.date, now));
  const opened = (start: string) => (start.length <= 10 ? start <= now.slice(0, 10) : start.replace('T', ' ') <= now);
  // A phase that has opened is on, even if the one before it has not ended.
  const started = all.findLastIndex((r, i) => going[i] && !!r.start && opened(r.start));
  const at = started >= 0 ? started : going.indexOf(true);
  if (at < 0) return undefined;
  const { n, start } = all[at];
  const min = all[at].min || (l.price_round === n ? l.price : undefined);
  let end = at;
  while (min && all[end + 1]?.min === min) end++;
  const drop = min ? all.findIndex((r, i) => i > at && !!r.min && r.min < min) : -1;
  return {
    min,
    phase: {
      n,
      opens: start && !opened(start) ? start : undefined,
      until: latest(all.slice(at, end + 1)),
      later: drop > 0 ? { n: all[drop].n, min: all[drop].min!, from: all[drop].start, after: all[drop].start ? undefined : latest(all.slice(at, drop)) } : undefined,
    },
  };
}

export function timing(l: Listing, now: string): Timing {
  const phased = phaseAt(l, now);
  if (phased) {
    const { phase, min } = phased;
    return { listing: { ...l, price: min, price_round: phase.n }, next: phase.opens ?? phase.until, last: phase.until, past: false, phase };
  }
  const rounds = l.rounds ?? [];
  const dates = rounds.flatMap((r) => (r.date ? [r.date] : [])).sort();
  const open = rounds.filter((r) => !r.date || !isOver(r.date, now));
  const next = dates.find((d) => !isOver(d, now));
  // A direct sale stays on offer after its auction rounds; it ends only when its source drops it.
  const past = dates.length > 0 && !next && l.sale !== 'venda_direta' && !rounds.some((r) => !r.date && r.min);
  let listing = l;
  // A round ended after the file was written: the old minimum no longer applies.
  if (!past && open.length < rounds.length) {
    const best = open.filter((r) => r.min).sort((a, b) => (a.min as number) - (b.min as number))[0];
    if (best) listing = { ...l, price: best.min, price_round: best.n };
  }
  return { listing, next, last: dates.at(-1), past };
}
