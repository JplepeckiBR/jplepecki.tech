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
}

export function timing(l: Listing, now: string): Timing {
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
