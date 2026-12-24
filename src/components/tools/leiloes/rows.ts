// A listing as one line of a list: photo, place, price and a single verdict.
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import type { Item } from '../../../lib/leiloes/filter';
import { t } from '../../../lib/leiloes/i18n';
import { PHOTO_LABEL, PHOTO_NOTE, photoSource } from '../../../lib/leiloes/photos';
import { headline } from '../../../lib/leiloes/recap';
import { dateOf } from '../../../lib/leiloes/rounds';
import type { Estimate, Listing } from '../../../lib/leiloes/types';
import { doubts, fits, verdict, verdictText, type Verdict } from '../../../lib/leiloes/verdict';
import { h } from './dom';

export interface RowContext {
  lang: Lang;
  estimate(item: Item): Estimate | null;
  isSaved(id: string): boolean;
  onOpen(id: string): void;
}

export const safePhotos = (l: Listing): string[] => [...new Set((l.photos ?? []).flatMap((u) => fmt.safeUrl(u) ?? []))].slice(0, 8);

/** The first picture that loads, with its source written on it. */
export function thumb(l: Listing, lang: Lang): HTMLElement {
  const box = h('span', { class: 'lx-thumb' });
  const show = ([src, ...others]: string[]) => {
    if (!src) return void box.replaceChildren(h('span', {}, t(lang, 'noPhoto')));
    const source = photoSource(src, l);
    box.replaceChildren(
      h('img', { src, alt: '', loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer', error: () => show(others) }),
      h('span', { class: 'lx-photo__source', title: PHOTO_NOTE[source][lang] }, PHOTO_LABEL[source][lang]));
  };
  show(safePhotos(l));
  return box;
}

export function verdictNode(v: Verdict, lang: Lang): HTMLElement {
  return h('span', { class: `lx-verdict lx-verdict--${v.weak && fits(v) ? 'weak' : v.mark}`, 'data-state': v.mark, 'data-weak': v.weak },
    h('span', { class: `lx-mark lx-mark--${v.mark}${v.weak ? ' lx-mark--weak' : ''}`, 'aria-hidden': 'true' }), verdictText(v, lang));
}

/** "23 fev" never splits between lines. */
const solid = (text: string) => text.replace(/ /g, '\u00a0');

function when(item: Item, lang: Lang): string {
  if (item.past) return item.last ? t(lang, 'ended', { date: fmt.dayShort(item.last, lang) }) : t(lang, 'view_past');
  // The day of the price shown, which may be the second date's; the property screen has both.
  const { date, round } = dateOf(item);
  return date || !round ? solid(fmt.dayShort(date, lang)) : t(lang, 'roundNoDay', { n: round });
}

/** The very next date of a listing, for lists about what comes soon. */
export function nextNote(item: Item, lang: Lang): string {
  const rounds = (item.listing.rounds ?? []).filter((r) => r.date);
  const round = rounds.find((r) => r.date === item.next);
  return [rounds.length > 1 && round && t(lang, 'roundShort', { n: round.n }), solid(fmt.dayShort(item.next, lang, true)),
    item.listing.occupancy === 'ocupado' && t(lang, 'occ_ocupado').toLowerCase()].filter(Boolean).join(' · ');
}

/** `note` replaces the line under the place, where a list has something of its own to say. */
export function row(item: Item, c: RowContext, note?: string): HTMLLIElement {
  const l = item.listing;
  const { lang } = c;
  const est = item.past ? null : c.estimate(item);
  const doubt = item.past ? null : doubts(l, est, lang);
  const how = item.how === 'desconhecido' ? t(lang, `kind_${l.kind}`) : t(lang, `cap_${item.how}`);
  const link = h('a', { class: 'lx-row', href: `#${encodeURIComponent(l.id)}` },
    thumb(l, lang),
    h('span', { class: 'lx-row__main' },
      h('strong', {}, headline(item, lang), c.isSaved(l.id) && h('span', { class: 'lx-star', role: 'img', 'aria-label': t(lang, 'saved') }, ' ★')),
      h('span', { class: 'lx-row__sub' }, note ?? [l.kind !== 'apartamento' && t(lang, `kind_${l.kind}`), how !== t(lang, `kind_${l.kind}`) && how, when(item, lang), l.occupancy === 'ocupado' && t(lang, 'occ_ocupado').toLowerCase()].filter(Boolean).join(' · '))),
    h('span', { class: 'lx-row__deal' },
      h('strong', {}, l.price ? fmt.short(l.price, lang) : t(lang, 'noPrice')),
      !item.past && verdictNode(verdict(l, est), lang)),
    !!doubt?.text && h('span', { class: `lx-row__doubt${doubt.serious ? ' lx-row__doubt--serious' : ''}`, 'data-doubt': true }, doubt.text));
  link.addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey || event.button) return;
    event.preventDefault();
    c.onOpen(l.id);
  });
  return h('li', { 'data-id': l.id }, link);
}
