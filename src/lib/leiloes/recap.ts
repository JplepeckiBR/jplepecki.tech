// The daily and weekly recap: what changed, what comes next, what fits. The same content as text to send. No DOM here.
import { applyFilters, sortItems, type Context, type Item } from './filter.ts';
import { filters } from './filter.ts';
import { dayShort, daysAfter, money, number, short, type Lang } from './format.ts';
import { t } from './i18n.ts';
import { BUDGET, PRESETS, profileSearch, type Budget } from './presets.ts';
import { atNext, dateOf, phaseText } from './rounds.ts';
import { doubts, fits, verdict, verdictText } from './verdict.ts';

/** Written by the pipeline: screener/history.py. */
export interface Change {
  id: string;
  /** Day it was noticed. */
  date: string;
  /** 'preco': the minimum fell. 'segunda': the first date passed unsold. 'rodada': a new date was set. */
  kind: 'preco' | 'segunda' | 'rodada';
  from?: number;
  to?: number;
}
export interface ChangesFile { since: string; changes: Change[] }

export type Period = 'dia' | 'semana';

export interface Recap {
  period: Period;
  /** The day of the data. */
  today: string;
  /** null: the data does not go back that far yet, so nobody can say what is new. */
  fresh: Item[] | null;
  /** New in the whole state, inside the profile or not. */
  freshAll: number;
  changes: { item: Item; change: Change }[];
  /** Profile listings with a date in the next 7 days, soonest first, at that date's minimum. */
  next: Item[];
  /** How many of `next` fit at that date's own minimum, medium or high confidence. */
  nextFit: number;
  /** Of `nextFit` and `best`, the ones that fit only if nobody lives there. */
  nextVacant: number;
  bestVacant: number;
  /** At least one of `best` fits with room to spare, whoever lives there. */
  bestClear: boolean;
  /** The first of them to go to auction, however far. */
  soonest?: Item;
  /** Within the profile: the minimum fits under the maximum bid, medium or high confidence. Stated occupied ones last. */
  best: Item[];
  /** Within the profile, when `best` is empty: those with an estimate, the smallest excess over the maximum bid first. */
  closest: Item[];
  /** In the profile, but with no estimate to judge them by. */
  unpriced: number;
  /** How many fit in the whole state, inside the profile or not. */
  statewide: number;
  /** Open listings in the profile. */
  followed: number;
}

/** First day of the data: everything carries it, so it does not mean "new". */
const START = '2026-12-23';

export function recap(items: Item[], file: ChangesFile | null, ctx: Context, dataDay: string, now: string, period: Period, budget: Budget = BUDGET): Recap {
  const open = items.filter((i) => !i.past);
  const by = filters({ sort: 'ajustado' });
  const profile = profileSearch(budget);
  const mine = new Set(applyFilters([...open], profile, ctx).matches);
  const from = period === 'dia' ? dataDay : daysAfter(dataDay, -6);
  const isNew = (i: Item) => !!i.listing.first_seen && i.listing.first_seen > START && i.listing.first_seen >= from;
  const allNew = open.filter(isNew);

  const at = new Map(open.map((i) => [i.listing.id, i]));
  const seen = new Set<string>();
  const changes = (file?.changes ?? [])
    // The first day only sets the starting point: its differences include corrections of our own.
    .filter((c) => c.date >= from && c.date > file!.since)
    .reverse() // of two on the same day, the later run's
    .sort((a, b) => (a.date < b.date ? 1 : a.date > b.date ? -1 : 0))
    .flatMap((change) => {
      const item = at.get(change.id);
      if (!item || !mine.has(item) || seen.has(change.id)) return [];
      seen.add(change.id);
      return [{ item, change }];
    });

  const until = daysAfter(now.slice(0, 10), 7);
  const judge = (i: Item) => verdict(i.listing, ctx.estimate(i, null));
  const vacantOnly = (list: Item[]) => list.filter((i) => judge(i).mark === 'vacant').length;
  const dated = [...mine].filter((i) => i.next).sort((a, b) => (a.next! < b.next! ? -1 : 1));
  const next = dated.filter((i) => i.next!.slice(0, 10) <= until).map(atNext);
  const nextFits = next.filter((i) => fits(judge(i)) && !judge(i).weak);
  // The sort is stable: vacant, then not stated, then occupied, each group with the best return for the risk first.
  const lived = (i: Item) => (i.listing.occupancy === 'livre' ? 0 : i.listing.occupancy ? 2 : 1);
  const best = applyFilters([...open], { ...profile, room: true }, ctx).matches.sort((a, b) => lived(a) - lived(b));
  const statewide = applyFilters([...open], PRESETS.top, ctx).matches.length;
  // Distance first, then who lives there. A rough value that seems to fit comes after the ones known to be over.
  const gap = (i: Item) => { const { room } = ctx.estimate(i, null)!; return (room >= 0 ? 1e6 : 0) - room / i.listing.price!; };
  const priced = [...mine].filter((i) => ctx.estimate(i, null));
  const closest = best.length ? [] : priced.sort((a, b) => gap(a) - gap(b) || lived(a) - lived(b));
  return {
    period,
    today: dataDay,
    fresh: dataDay > START ? sortItems(allNew.filter((i) => mine.has(i)), by, ctx) : null,
    freshAll: allNew.length,
    changes,
    next,
    nextFit: nextFits.length,
    nextVacant: vacantOnly(nextFits),
    bestVacant: vacantOnly(best),
    bestClear: best.some((i) => judge(i).mark === 'room'),
    soonest: dated[0],
    best,
    closest,
    unpriced: mine.size - priced.length,
    statewide,
    followed: mine.size,
  };
}

/** "Recreio · 176 m²" */
export const headline = (item: Item, lang: Lang): string =>
  [shortPlace(item.listing.neighbourhood) || item.listing.city || t(lang, `kind_${item.listing.kind}`), item.area && `${number(item.area, lang)}\u00a0m²`].filter(Boolean).join(' · ');

/** Neighbourhood names as people say them. */
export const shortPlace = (name: string | undefined): string | undefined =>
  name?.replace(/^Recreio dos Bandeirantes$/i, 'Recreio').replace(/^Barra da Tijuca$/i, 'Barra');

/** Both prices, with as many digits as it takes to tell them apart. */
function prices(from: number, to: number, lang: Lang): { from: string; to: string } {
  for (const digits of [1, 2]) {
    const [a, b] = [short(from, lang, digits), short(to, lang, digits)];
    if (a !== b) return { from: a, to: b };
  }
  return { from: money(from, lang), to: money(to, lang) };
}

export function changeText(change: Change, lang: Lang): string {
  if (change.kind === 'preco' && change.from && change.to) return t(lang, 'change_preco', { ...prices(change.from, change.to, lang) });
  return t(lang, change.kind === 'segunda' ? 'change_segunda' : 'change_rodada');
}

/** The recap as a message: plain text, short lines, one link a listing. */
export function recapText(r: Recap, ctx: Context, lang: Lang, page: string): string {
  const day = (item: Item) => {
    if (item.phase) return phaseText(item.phase, lang);
    const { date, round } = dateOf(item);
    return date || !round ? dayShort(date, lang) : t(lang, 'roundNoDay', { n: round });
  };
  const line = (item: Item, extra?: string) => {
    const l = item.listing;
    const doubt = doubts(l, ctx.estimate(item, null), lang).text;
    const parts = [headline(item, lang), l.price && short(l.price, lang), extra ?? verdictText(verdict(l, ctx.estimate(item, null)), lang), day(item), doubt];
    return `• ${parts.filter(Boolean).join(' · ')}\n${page}#${l.id}`;
  };
  const block = (title: string, lines: string[]) => (lines.length ? [`*${title}*`, ...lines, ''] : []);
  return [
    `*${t(lang, r.period === 'dia' ? 'recap_titleDay' : 'recap_titleWeek', { date: dayShort(r.today, lang) })}*`,
    recapLead(r, lang), '',
    ...block(t(lang, 'recap_best'), r.best.slice(0, 5).map((i) => line(i))),
    ...block(t(lang, 'nearToday'), r.closest.slice(0, 3).map((i) => line(i))),
    ...block(t(lang, 'recap_new'), (r.fresh ?? []).slice(0, 5).map((i) => line(i))),
    ...block(t(lang, 'recap_changes'), r.changes.slice(0, 5).map(({ item, change }) => line(item, changeText(change, lang)))),
    ...block(t(lang, 'recap_next'), r.next.slice(0, 5).map((i) => line(i))),
    t(lang, 'recap_foot'),
  ].join('\n').trim();
}

/** "3 deles só se estiverem vazios": how much of a count hangs on nobody living there. '' when none does. */
export function vacantNote(vacant: number, total: number, lang: Lang): string {
  if (!vacant) return '';
  if (vacant === total) return t(lang, total === 1 ? 'vacant_only' : 'vacant_all');
  return t(lang, vacant === 1 ? 'vacant_some_one' : 'vacant_some', { n: number(vacant, lang) });
}

/** One or two sentences, the way a person would say it. */
export function recapLead(r: Recap, lang: Lang): string {
  const n = (count: number, key: string) => t(lang, (count === 1 ? `${key}_one` : key) as Parameters<typeof t>[1], { n: number(count, lang) });
  return [
    r.best.length ? n(r.best.length, 'lead_best') : t(lang, 'lead_bestNone'),
    r.unpriced > 0 && n(r.unpriced, 'unpriced'),
    vacantNote(r.bestVacant, r.best.length, lang),
    r.fresh && (r.fresh.length ? n(r.fresh.length, r.period === 'dia' ? 'lead_newDay' : 'lead_newWeek') : t(lang, r.period === 'dia' ? 'lead_newDayNone' : 'lead_newWeekNone')),
    r.changes.length > 0 && n(r.changes.length, 'lead_changes'),
    r.next.length ? n(r.next.length, 'lead_next') : t(lang, 'lead_nextNone'),
    r.next.length > 0 && (r.nextFit ? n(r.nextFit, 'lead_nextFit') : t(lang, 'lead_nextFitNone')),
    vacantNote(r.nextVacant, r.nextFit, lang),
  ].filter(Boolean).join(' ');
}
