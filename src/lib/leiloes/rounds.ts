// Which date goes with which price. An auction usually has two dates, the second one cheaper. No DOM here.
import type { Item } from './filter.ts';
import { dayShort, short, type Lang, type Phase } from './format.ts';
import { t } from './i18n.ts';

export interface PriceDate {
  /** Absent when that round has no day set yet. */
  date?: string;
  /** Its number, when the auction has more than one round. */
  round?: number;
}

/** The date of the price shown: the listing's price is often the second round's. */
export function dateOf(item: Item): PriceDate {
  if (item.phase) return { date: item.next };
  const { rounds = [], price, price_round } = item.listing;
  const several = rounds.length > 1;
  const own = rounds.find((r) => r.n === price_round) ?? (price ? rounds.find((r) => r.min === price) : undefined);
  if (own && several && !own.date) return { round: own.n };
  if (own?.date && own.date >= (item.next ?? '')) return { date: own.date, round: several ? own.n : undefined };
  const next = rounds.find((r) => r.date && r.date === item.next);
  return { date: item.next, round: several ? next?.n : undefined };
}

/** The same property as it goes to its very next date: that round's minimum instead of a later, cheaper one. */
export function atNext(item: Item): Item {
  if (item.phase) return item; // its price is already the one on that day
  const l = item.listing;
  const next = l.rounds?.find((r) => r.date && r.date === item.next);
  if (!next || (l.rounds?.length ?? 0) < 2 || dateOf(item).round === next.n) return item;
  return { ...item, listing: { ...l, price: next.min, price_round: next.n } };
}

/** What comes next in a direct sale in phases, in a few words: it opens, gets cheaper, or ends. '' when nothing is known. */
export function phaseText({ opens, until, later }: Phase, lang: Lang, hour = false): string {
  if (opens) return t(lang, 'phaseOpens', { date: dayShort(opens, lang, hour) });
  if (later) return t(lang, later.from ? 'phaseDrops' : later.after ? 'phaseDropsAfter' : 'phaseDropsNoDay', { v: short(later.min, lang), date: dayShort(later.from ?? later.after, lang, hour) });
  return until ? t(lang, 'phaseUntil', { date: dayShort(until, lang, hour) }) : '';
}
