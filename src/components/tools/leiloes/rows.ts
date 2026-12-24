// A listing as one line of a list: photo, place, price and a single verdict.
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import type { Item } from '../../../lib/leiloes/filter';
import { COUNT_ICONS, counts } from '../../../lib/leiloes/facts';
import { t } from '../../../lib/leiloes/i18n';
import { aerialUrls, fitsPin, photoNote, photoSource, spot, thumbLabel } from '../../../lib/leiloes/photos';
import { headline } from '../../../lib/leiloes/recap';
import { dateOf, phaseText } from '../../../lib/leiloes/rounds';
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

export function pin(): SVGElement {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.6, 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) svg.setAttribute(k, String(v));
  for (const d of ['M12 22s-7-7.2-7-12.5a7 7 0 0 1 14 0C19 14.8 12 22 12 22z', 'M14.5 9.5a2.5 2.5 0 1 1-5 0 2.5 2.5 0 0 1 5 0z']) {
    const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', d);
    svg.append(path);
  }
  return svg;
}

/** The ring that marks the door on an aerial view centred on it. */
export const ring = (url: string, l: Listing) => photoSource(url, l) === 'aerea' && spot(l)!.precision === 'numero' && h('span', { class: 'lx-ring', 'aria-hidden': 'true' });

/** How long a picture gets on the screen before something else is shown. */
const LIMIT = 12_000;

/** Stands behind a picture on its way. Not the pin: that one says there is no picture. */
export const waiting = () => h('span', { class: 'lx-wait', 'aria-hidden': 'true' });

/**
 * An image that answers once: loaded or failed. After LIMIT in view it fails too or, with `slow`, says so once and goes on
 * loading. Leaving the screen, or the page, stops the clock.
 */
export function picture(attrs: Record<string, string | number>, loaded: () => void, failed: () => void, slow?: () => void): HTMLImageElement {
  let over = false;
  let clock = 0;
  const settle = (then: () => void) => {
    if (over) return;
    over = true;
    clearTimeout(clock);
    watch.disconnect();
    then();
  };
  const img: HTMLImageElement = h('img', { ...attrs, decoding: 'async', referrerpolicy: 'no-referrer', load: () => settle(() => { img.classList.add('is-in'); loaded(); }), error: () => settle(failed) });
  const late = () => {
    if (!slow) return settle(() => { img.removeAttribute('src'); failed(); });
    watch.disconnect();
    slow();
  };
  const watch = new IntersectionObserver((entries) => {
    clearTimeout(clock);
    const { isIntersecting, intersectionRatio } = entries[entries.length - 1];
    // A slide that only touches the edge of the strip counts as intersecting, with nothing of it in view;
    // the second threshold tells when it really comes in.
    if (isIntersecting && intersectionRatio > 0) clock = window.setTimeout(late, LIMIT);
  }, { rootMargin: '200px', threshold: [0, 0.01] });
  watch.observe(img);
  return img;
}

/** Puts the first of `urls` that loads in `box`, where `alt` describes it. */
export function firstOf(box: HTMLElement, [src, ...others]: string[], alt: string, loaded: (src: string) => void, none: () => void): void {
  if (!src) return none();
  const img = picture({ src, alt, loading: 'lazy' }, () => loaded(src), () => { img.remove(); firstOf(box, others, alt, loaded, none); });
  box.append(img);
}

/**
 * The first photo that loads, with its source written on it. The aerial view comes after every photo, or stands in for one
 * that is slow until it arrives; with no aerial view, the next photo is tried beside it. A pin only when all have failed.
 */
export function thumb(l: Listing, lang: Lang): HTMLElement {
  const name = l.neighbourhood || l.city;
  const back = h('span', { class: 'lx-thumb__back' }, waiting());
  const box = h('span', { class: 'lx-thumb' }, back);
  const label = (src: string) => h('span', { class: 'lx-photo__source', title: photoNote(src, l, lang) }, thumbLabel(photoSource(src, l), lang));
  const views = aerialUrls(l);
  let pending = 0;
  let placed = false;
  let asked = false;
  let noAerial = false;
  const giveUp = () => {
    if (placed || pending || !noAerial) return;
    box.classList.add('lx-thumb--pin');
    back.replaceChildren(h('span', { class: 'lx-pin', 'aria-hidden': 'true' }, pin(), !!name && fitsPin(name) && h('span', {}, name)));
  };
  const aerial = () => {
    if (asked) return giveUp();
    asked = true;
    firstOf(back, views, '', (src) => {
      back.querySelector('.lx-wait')?.remove();
      back.append(...[ring(src, l), label(src)].filter((node) => !!node));
    }, () => { noAerial = true; giveUp(); });
  };
  const show = ([src, ...others]: string[]) => {
    if (!src) return aerial();
    let next = () => show(others);
    pending += 1;
    const img = picture({ src, alt: '', loading: 'lazy' }, () => {
      pending -= 1;
      if (placed) return img.remove();
      placed = true;
      back.remove();
      box.append(label(src));
    }, () => { pending -= 1; img.remove(); next(); }, () => {
      if (views.length) return aerial();
      next = giveUp;
      show(others);
    });
    box.append(img);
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

/** The same for prices and dates inside a longer text, which itself may wrap. */
const solidDates = (text: string) => text.replace(/(R\$|\d) (?=\S)/g, '$1\u00a0');

function when(item: Item, lang: Lang): string {
  if (item.past) return item.last ? t(lang, 'ended', { date: fmt.dayShort(item.last, lang) }) : t(lang, 'view_past');
  if (item.phase) return solidDates(phaseText(item.phase, lang));
  // The day of the price shown, which may be the second date's; the property screen has both.
  const { date, round } = dateOf(item);
  return date || !round ? solid(fmt.dayShort(date, lang)) : t(lang, 'roundNoDay', { n: round });
}

/** The very next date of a listing, for lists about what comes soon. */
export function nextNote(item: Item, lang: Lang): string {
  const occupied = item.listing.occupancy === 'ocupado' && t(lang, 'occ_ocupado').toLowerCase();
  if (item.phase) return [solidDates(phaseText(item.phase, lang)), occupied].filter(Boolean).join(' · ');
  const rounds = (item.listing.rounds ?? []).filter((r) => r.date);
  const round = rounds.find((r) => r.date === item.next);
  return [rounds.length > 1 && round && t(lang, 'roundShort', { n: round.n }), solid(fmt.dayShort(item.next, lang, true)),
    occupied].filter(Boolean).join(' · ');
}

/** Bedrooms, bathrooms and parking spaces as icons with numbers; false when none is known. */
export function countsNode(l: Listing, lang: Lang): HTMLElement | false {
  const known = counts(l, lang);
  return known.length > 0 && h('span', { class: 'lx-counts', role: 'img', 'aria-label': known.map((c) => c.label).join(', ') }, ...known.map(({ key, n }) => {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    for (const [k, v] of Object.entries({ viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 1.7, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' })) svg.setAttribute(k, String(v));
    for (const d of COUNT_ICONS[key]) {
      const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.setAttribute('d', d);
      svg.append(path);
    }
    return h('span', { 'data-count-of': key }, svg, n);
  }));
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
      h('span', { class: 'lx-row__sub' }, note ?? [l.kind !== 'apartamento' && t(lang, `kind_${l.kind}`), how !== t(lang, `kind_${l.kind}`) && how, when(item, lang), l.occupancy === 'ocupado' && t(lang, 'occ_ocupado').toLowerCase()].filter(Boolean).join(' · ')),
      countsNode(l, lang)),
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
