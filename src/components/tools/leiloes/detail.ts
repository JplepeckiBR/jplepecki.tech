// One property, whole screen: what to pay at most, then everything else one tap away.
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import { norm, type Item } from '../../../lib/leiloes/filter';
import { estimate, HOLD_RANGE, noEstimate, renovationLevel } from '../../../lib/leiloes/estimate';
import { counts, facts } from '../../../lib/leiloes/facts';
import { flagText, reason, STRINGS, t, type Key } from '../../../lib/leiloes/i18n';
import { iconNode } from '../../../lib/leiloes/icons';
import {
  APPROXIMATE, PHOTO_LABEL, SEE_MAP, SEE_STREET, aerialUrls, approximate, credits, mapUrl, photoNote, photoSource, spot, streetViewUrl,
} from '../../../lib/leiloes/photos';
import {
  CERTIFICATE_COST, CERTIFICATE_URL, MAP_URL, PRICES_URL, RIO_COVERAGE_URL, TIMES, VIEW_COST, FRESH_DAYS, freeCopy, orderText, registryRequest,
} from '../../../lib/leiloes/registry';
import { dateOf, phaseText } from '../../../lib/leiloes/rounds';
import { POINTS, POINT_LABELS, WHO_TYPES, saleType } from '../../../lib/leiloes/saletypes';
import type { Estimate, Listing, Settings } from '../../../lib/leiloes/types';
import { fits, verdict, verdictText } from '../../../lib/leiloes/verdict';
import { h, term } from './dom';
import { firstOf, picture, pin, ring, safePhotos, verdictNode, waiting } from './rows';

export interface DetailContext {
  lang: Lang;
  settings: Settings;
  estimate: Estimate | null;
  /** Months until sale now in force, before any added for eviction. */
  months: number;
  saved: boolean;
  sections: Set<string>;
  onBack(): void;
  onSave(): boolean;
  onShare(): void;
  onSettings(): void;
  onMonths(n: number): void;
  /** `done` replaces the usual "copied". */
  onCopy(text: string, done?: string): void;
}

const CC_BY: Record<Lang, string> = {
  pt: 'https://creativecommons.org/licenses/by/4.0/deed.pt-br', en: 'https://creativecommons.org/licenses/by/4.0/deed.en',
};

const signed = (value: number, lang: Lang) => `${value > 0 ? '+' : ''}${fmt.percent(value, lang, Math.abs(value) < 10 ? 1 : 0)}`;

/** "Recreio dos Bandeirantes", or what else places it. */
export const placeName = (l: Listing, lang: Lang) => l.neighbourhood || l.city || t(lang, `kind_${l.kind}`);

/** Whose appraisal it is: the court's in a judicial sale, otherwise the seller's. */
/** How the calculation words a minimum that fits, when it does not simply fit. */
const FITS: Partial<Record<string, Key>> = { vacant: 'maxBidVacant', tight: 'maxBidTight', weak: 'maxBidWeak' };
const appraisalKey = (item: Item): Key => (item.listing.modality === 'judicial' ? 'appraisalCourt' : 'appraisalSeller');

const ICONS = {
  back: 'M15 5l-7 7 7 7',
  save: 'M6 3h12v18l-6-4-6 4z',
  share: 'M12 15V3M7.5 7.5L12 3l4.5 4.5M5 12v8h14v-8',
};
function round(icon: keyof typeof ICONS, label: string, click: () => void): HTMLButtonElement {
  const button = h('button', { type: 'button', class: 'lx-round', 'aria-label': label, click });
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  for (const [k, v] of Object.entries({ width: 18, height: 18, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', 'stroke-width': 2.2, 'aria-hidden': 'true' })) svg.setAttribute(k, String(v));
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', ICONS[icon]);
  svg.append(path);
  button.append(svg);
  return button;
}

/** The pictures, one a swipe, each saying where it comes from; then the aerial view; then a pin and the street on a map. */
function photos(l: Listing, lang: Lang): HTMLElement[] {
  const box = h('div', { class: 'lx-hero-photo' });
  const credit = h('p', { class: 'lx-credit' });
  let found = safePhotos(l);
  let aerial = aerialUrls(l);
  const current = () => (found.length ? found : aerial.slice(0, 1));
  /** Slow photos that the aerial view stands in for, until they arrive: what is shown there. */
  const standIns = new Map<string, string>();
  const caption = () => {
    credit.replaceChildren(...credits([...new Set([...current(), ...standIns.values()])], l, lang).map((line) => h('span', {}, ...line.map((part) => (typeof part === 'string' ? part
      : h('a', { href: part.href, target: '_blank', rel: 'noopener nofollow' }, part.text))))));
    credit.hidden = !credit.childElementCount;
  };
  /** What depends on how many pictures there are. */
  const number = (strip: HTMLElement) => {
    const n = strip.children.length;
    if (n > 1) strip.setAttribute('tabindex', '0');
    else if (document.activeElement !== strip) strip.removeAttribute('tabindex');
    strip.setAttribute('aria-label', t(lang, 'photoOf', { n: `1–${n}` }));
    [...strip.children].forEach((slide, i) => {
      const url = slide.getAttribute('href')!;
      const source = photoSource(url, l);
      slide.querySelector<HTMLImageElement>(':scope > img')!.alt = source === 'aerea' ? photoNote(url, l, lang) : t(lang, 'photoOf', { n: i + 1 });
      slide.querySelector(':scope > .lx-photo__source')!.textContent = n > 1 ? t(lang, 'photoCount', { i: i + 1, n, source: PHOTO_LABEL[source][lang] }) : PHOTO_LABEL[source][lang];
    });
  };
  const slide = (url: string, i: number) => {
    const under = h('span', { class: 'lx-under' }, waiting());
    const aerialPhoto = photoSource(url, l) === 'aerea';
    const label = h('span', { class: 'lx-photo__source', title: photoNote(url, l, lang), hidden: true });
    const link: HTMLAnchorElement = h('a', { href: url, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, under,
      picture({ src: url, loading: i ? 'lazy' : 'eager' }, () => {
        under.remove();
        if (standIns.delete(url)) caption();
        label.hidden = false;
        const mark = ring(url, l);
        if (mark) link.insertBefore(mark, label);
      }, () => drop(url, link), aerialPhoto ? undefined : () => standIn(url, under)),
      label);
    return link;
  };
  const standIn = (url: string, under: HTMLElement) => {
    const [first] = aerialUrls(l);
    firstOf(under, aerialUrls(l), first ? photoNote(first, l, lang) : '', (src) => {
      if (!under.isConnected) return; // the photo arrived, or failed, first
      under.querySelector('.lx-wait')?.remove();
      under.append(...[ring(src, l), h('span', { class: 'lx-photo__source' }, PHOTO_LABEL.aerea[lang])].filter((node) => !!node));
      standIns.set(url, src);
      caption();
    }, () => {}); // the photo may still arrive
  };
  /** Takes out a picture that failed, leaving the reader on the one in view. */
  const drop = (url: string, failed: HTMLElement) => {
    const strip = box.firstElementChild as HTMLElement;
    if (failed.parentElement !== strip) return;
    standIns.delete(url);
    found = found.filter((u) => u !== url);
    aerial = aerial.filter((u) => u !== url);
    const focused = strip.contains(document.activeElement);
    if (strip.children.length === 1) {
      paint();
      if (focused) box.querySelector('a')?.focus({ preventScroll: true });
      return;
    }
    let at = Math.round(strip.scrollLeft / (strip.clientWidth || 1));
    const held = failed.contains(document.activeElement);
    if ([...strip.children].indexOf(failed) < at) at -= 1;
    failed.remove();
    at = Math.min(at, strip.children.length - 1);
    number(strip);
    caption();
    strip.scrollLeft = at * strip.clientWidth;
    if (held) (strip.children[at] as HTMLElement).focus({ preventScroll: true });
  };
  const paint = () => {
    const urls = current();
    caption();
    if (!urls.length) {
      const map = mapUrl(l);
      box.replaceChildren(h('div', { class: 'lx-hero-photo__none' }, pin(), h('p', {}, t(lang, 'noPhoto')),
        map && h('a', { href: map, target: '_blank', rel: 'noopener nofollow' }, SEE_MAP[lang])));
      return;
    }
    const strip = h('div', { class: 'lx-swipe', role: 'group' }, ...urls.map(slide));
    number(strip);
    box.replaceChildren(strip);
  };
  paint();
  return [box, credit];
}

/** Street View at the door, when the position is good enough for it. */
function street(l: Listing, lang: Lang): HTMLElement | false {
  const at = spot(l);
  return !!at && h('p', { class: 'lx-links lx-street' },
    h('a', { class: 'lx-btn', href: streetViewUrl(l), target: '_blank', rel: 'noopener nofollow' }, SEE_STREET[lang]),
    approximate(at) && h('span', { class: 'lx-meta' }, APPROXIMATE[lang]));
}

type Value = Node | string | undefined | false;

/** A definition list that skips whatever is not stated. */
function rows(l: Listing, lang: Lang, list: [string, Value, (Node | string)?][]): HTMLElement | false {
  const out = h('dl', { class: 'lx-rows' });
  for (const [field, value, label] of list) {
    if (value === undefined || value === false || value === '') continue;
    const from = l.origin?.[field];
    out.append(h('div', {},
      h('dt', {}, label ?? t(lang, field as Key)),
      h('dd', {}, value,
        from && h('span', { class: 'lx-from', title: from === 'predio' ? t(lang, 'provenanceBuilding') : t(lang, 'provenance', { from: t(lang, `from_${from}`) }) }, t(lang, `from_${from}`))),
    ));
  }
  return out.childElementCount > 0 && out;
}

const link = (url: unknown, label: string): HTMLAnchorElement | false => {
  const href = fmt.safeUrl(url);
  return !!href && h('a', { class: 'lx-btn', href, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, `${label} ↗`);
};

function property(item: Item, c: DetailContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const m2 = (v?: number) => (v ? fmt.area(v, lang) : undefined);
  const num = (v?: number) => (v === undefined ? undefined : fmt.number(v, lang));
  const map = mapUrl(l);
  const sources = [...new Set(safePhotos(l).map((u) => photoNote(u, l, lang)))].join(' ');
  return [
    rows(l, lang, [
      ['address', l.address], ['complement', l.complement], ['condo', l.condo], ['neighbourhood', l.neighbourhood],
      ['city', l.city], ['cep', l.cep],
      ['area_private', m2(l.area_private), term('area_privativa', lang)],
      ['area_total', m2(l.area_total), term('area_total', lang)],
      ['area_land', m2(l.area_land)],
      ['bedrooms', num(l.bedrooms), t(lang, 'f_bedrooms')], ['suites', num(l.suites)], ['parking', num(l.parking)],
      ...facts(l, lang),
      ['share', l.share !== undefined && l.share < 100 && fmt.percent(l.share, lang, 2), term('fracao', lang, t(lang, 'shareSold'))],
      ['occupancy', l.occupancy && t(lang, `occ_${l.occupancy}`), term('desocupacao', lang, t(lang, 'occupancy'))],
      ['furnished', l.furnished && t(lang, 'yes')], ['luxury', l.luxury && t(lang, 'yes')],
    ]),
    map && h('p', { class: 'lx-links' }, h('a', { class: 'lx-btn', href: map, target: '_blank', rel: 'noopener nofollow' }, SEE_MAP[lang])),
    sources && h('p', { class: 'lx-meta' }, sources),
  ];
}

/** What this way of selling means for a buyer. */
function type(item: Item, c: DetailContext): Value[] {
  const { lang } = c;
  const kind = saleType(item.how, item.who);
  return [
    h('p', {}, kind.summary[lang]),
    h('dl', { class: 'lx-points' }, ...POINTS.map((point) => h('div', {}, h('dt', {}, POINT_LABELS[point][lang]), h('dd', {}, kind[point][lang])))),
    kind.sources.length > 0 && h('p', { class: 'lx-meta' }, `${t(lang, 'buyerSources')}: `,
      ...kind.sources.flatMap((s) => [h('a', { href: s.url, target: '_blank', rel: 'noopener nofollow', lang: 'pt-BR' }, `${s.label} ↗`), ' '])),
  ];
}

/** A flag in words. In a sale in phases the date shown is not always the earliest, so the text does not say which one holds. */
const warning = (flag: string, item: Item, lang: Lang): string => {
  if (flag === 'sujeito_aprovacao') {
    const { price_suggested: value, price } = item.listing;
    const above = value && price && value > price ? t(lang, 'suggestedValue', { v: fmt.money(value, lang) }) : '';
    return [flagText(flag, lang), above].filter(Boolean).join(' ');
  }
  if (flag !== 'data_divergente') return flagText(flag, lang);
  // "The earliest one counts" only makes sense next to a date.
  return item.phase ? t(lang, 'phaseDatesDiffer') : item.next ? flagText(flag, lang) : t(lang, 'datesDifferNone');
};

/** When a phase of a direct sale is on: "de 05/01/2027 até 07/01/2027". */
function span({ start, date }: { start?: string; date?: string }, lang: Lang): string {
  if (start && date) return t(lang, 'phaseSpan', { a: fmt.day(start, lang), b: fmt.day(date, lang) });
  if (start) return t(lang, 'phaseOpens', { date: fmt.day(start, lang) });
  return date ? t(lang, 'phaseUntil', { date: fmt.day(date, lang) }) : '';
}

function auction(item: Item, c: DetailContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const money = (v?: number) => (v ? fmt.money(v, lang) : undefined);
  const yesNo = (v?: boolean) => (v === undefined ? undefined : t(lang, v ? 'yes' : 'no'));
  const copyable = (value: string | undefined, name: string) => !!value && h('span', { class: 'lx-copy' },
    h('span', {}, value),
    h('button', { type: 'button', class: 'lx-btn', 'aria-label': t(lang, 'copyWhat', { what: name }), click: () => c.onCopy(value) }, t(lang, 'copy')));
  const caixa = caixaNote(item, lang);
  return [
    rows(l, lang, [
      ...(l.rounds ?? []).map((r): [string, Value, string] => [
        'rounds', [item.phase ? span(r, lang) : fmt.day(r.date, lang), money(r.min)].filter(Boolean).join(' · '),
        item.phase ? t(lang, 'phase', { n: r.n }) : l.sale && l.sale !== 'leilao' ? t(lang, `sale_${l.sale}`) : t(lang, 'round', { n: r.n }),
      ]),
      ['appraisal', money(l.appraisal), term('avaliacao', lang, t(lang, appraisalKey(item)))],
      ['who', item.who !== 'desconhecido' && WHO_TYPES[item.who].name[lang], t(lang, 'f_who')],
      ['seller', l.seller], ['auctioneer', l.auctioneer],
      ['commission', l.commission !== undefined && fmt.percent(l.commission, lang, 2), term('comissao', lang)],
      ['financing', yesNo(l.financing)], ['fgts', yesNo(l.fgts), term('fgts', lang, t(lang, 'fgts'))],
      ['case_number', l.case_number, t(lang, 'caseNumber')],
    ]),
    caixa,
    h('h3', { id: 'lx-matricula' }, term('matricula', lang, t(lang, 'docsTitle'))),
    rows(l, lang, [
      ['matricula', copyable(l.matricula, t(lang, 'matricula'))],
      ['cartorio', copyable(l.cartorio, t(lang, 'cartorio')), term('cartorio', lang, t(lang, 'cartorio'))],
    ]),
    ...matricula(l, c),
    h('h3', {}, t(lang, 'sourcesTitle')),
    h('ul', { class: 'lx-sources' }, ...(l.sources ?? []).map((s) => {
      const prices = [1, 2].map((n) => {
        const price = n === 1 ? s.price_1 : s.price_2;
        const text = [fmt.day(n === 1 ? s.date_1 : s.date_2, lang), price ? fmt.money(price, lang) : ''].filter(Boolean).join(' · ');
        return text && h('span', {}, `${t(lang, item.phase ? 'phase' : 'roundShort', { n })}: ${text}`);
      });
      return h('li', {}, h('strong', {}, s.name), ...prices, link(s.url, t(lang, 'listingLink')));
    })),
    l.first_seen && h('p', { class: 'lx-meta' }, `${t(lang, 'firstSeen')}: ${fmt.day(l.first_seen, lang)}`),
  ];
}

/** Caixa's list is most of the data and leaves these out: say so, with where to look. */
function caixaNote(item: Item, lang: Lang): HTMLElement | false {
  const l = item.listing;
  const url = fmt.safeUrl(l.sources?.find((s) => s.name === 'Caixa')?.url);
  if (!url || item.past) return false;
  const noDate = !item.next;
  const key = l.occupancy ? (noDate ? 'caixaDateMissing' : null) : noDate ? 'caixaBoth' : 'caixaOccupancy';
  return !!key && h('p', { class: 'lx-caixa' }, t(lang, key),
    h('a', { class: 'lx-link', href: url, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, `${t(lang, 'caixaCheck')} ↗`));
}

const COST_TERMS: Partial<Record<string, string>> = { commission: 'comissao', itbi: 'itbi', registry: 'registro' };

/** The maximum bid, one operation a line, with the numbers the estimate used: it can be redone on a calculator. */
function breakdown(item: Item, c: DetailContext, est: Estimate): HTMLElement {
  const { lang } = c;
  const p = est.maxBidParts;
  const money = (v: number) => (v < 0 ? `− ${fmt.money(-v, lang)}` : fmt.money(v, lang));
  const pct = (v: number) => fmt.percent(v, lang, 4);
  const factor = p.factor.toLocaleString(lang === 'pt' ? 'pt-BR' : 'en-GB', { minimumFractionDigits: 4, maximumFractionDigits: 4 });
  const tag = () => h('span', { class: 'lx-from' }, t(lang, 'assumed'));
  const row = (key: string, label: (Node | string)[], value: string, assumed = false, total = false) =>
    h('tr', { 'data-row': key, class: [assumed ? 'is-assumed' : '', total ? 'is-total' : ''].join(' ').trim() },
      h('th', { scope: 'row' }, ...label, assumed ? tag() : ''),
      h('td', {}, value));
  const rate = { base: pct(p.baseHurdleMonthPct), n: p.flagCount, premium: pct(p.premiumMonthPct) };
  const market = Math.round(est.marketValue);

  return h('div', { class: `lx-max${est.confidence === 'baixa' ? ' lx-max--low' : ''}` },
    h('h4', {}, term('lance_maximo', lang, t(lang, 'bd_title'))),
    est.confidence === 'baixa' && h('p', { class: 'lx-max__low' }, t(lang, 'bd_low')),
    h('table', { class: 'lx-costs lx-bd' }, h('tbody', {},
      row('market', [t(lang, 'bd_market')], money(market), p.assumed.sale),
      row('selling', [t(lang, 'bd_selling', { v: pct(p.sellingPct) })], `− ${money(market - p.saleNet)}`, p.assumed.sale),
      row('saleNet', [t(lang, 'bd_saleNet')], money(p.saleNet), false, true),
      row('hurdle', [p.flagCount === 0 ? t(lang, 'hurdle') : t(lang, p.flagCount === 1 ? 'bd_hurdle_one' : 'bd_hurdle', rate)], pct(p.hurdleMonthPct), p.assumed.hurdle),
      row('months', [p.evictionMonths ? t(lang, 'bd_monthsOccupied', { base: p.baseMonths, extra: p.evictionMonths }) : t(lang, 'bd_months')], String(p.months), p.assumed.months),
      row('factor', [t(lang, 'bd_factor', { h: pct(p.hurdleMonthPct), x: p.months })], factor),
      row('present', [t(lang, 'bd_present', { f: factor })], money(p.presentValue), false, true),
      row('debts', [t(lang, 'bd_debts')], `− ${money(p.debts)}`, p.assumed.debts && p.debts > 0),
      row('renovation', [t(lang, 'bd_renovation')], `− ${money(p.renovation)}`, p.assumed.renovation && p.renovation > 0),
      row('holding', [t(lang, 'bd_holding', { x: p.months })], `− ${money(p.holding)}`, p.assumed.holding),
      row('left', [t(lang, 'bd_left')], money(p.presentValue - p.fixedCosts), false, true),
      row('commission', [t(lang, 'bd_commission')], pct(p.commissionPct), p.assumed.commission),
      row('itbi', [t(lang, 'bd_itbi')], pct(p.itbiPct), p.assumed.itbi),
      row('registry', [t(lang, 'bd_registry')], pct(p.registryPct), p.assumed.registry),
      row('divisor', [t(lang, 'bd_divisor')], fmt.number(p.divisor, lang, 4), false, true),
    )),
    h('p', { class: 'lx-max__result', 'data-row': 'result' },
      h('span', {}, t(lang, 'bd_result')),
      h('strong', {}, est.maxBid > 0 ? `≈ ${money(est.maxBid)}` : t(lang, 'maxBidNone'))),
    est.maxBid > 0 && !!item.listing.price && h('p', {}, t(lang, item.listing.price > est.maxBid ? 'maxBidBelow' : FITS[verdict(item.listing, est).weak ? 'weak' : verdict(item.listing, est).mark] ?? 'maxBidAbove')),
  );
}

function returns(item: Item, c: DetailContext): Value[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const change = h('button', { type: 'button', class: 'lx-btn', click: c.onSettings }, t(lang, 'changeAssumptions'));
  if (!est) return [h('p', {}, t(lang, `noEstimate_${noEstimate(l, c.settings) ?? 'market'}`)), ...debts(item, c), change];
  const money = (v: number) => fmt.money(v, lang);
  const m = l.market!;
  const reference = [
    `${t(lang, 'refPerM2', { v: money(m.ppm2) })} ${t(lang, `level_${m.level}`)}`,
    m.n !== undefined && t(lang, 'comparables', { n: fmt.number(m.n, lang) }),
    m.basis && t(lang, `basis_${m.basis}`),
    m.ref && t(lang, 'refMonth', { v: m.ref }),
  ].filter(Boolean).join(' · ');
  const source = fmt.safeUrl(m.url);
  const times = (v?: number) => v && signed((v - 1) * 100, lang);
  const parts = m.ppm2_hood && [
    t(lang, 'valueParts', { hood: money(m.ppm2_hood) }),
    m.x_street && t(lang, 'partStreet', { v: times(m.x_street)! }),
    m.x_building && t(lang, 'partBuilding', { v: times(m.x_building)! }),
    m.hood && t(lang, 'pricedIn', { hood: m.hood }),
  ].filter(Boolean).join(' · ');

  const table = h('table', { class: 'lx-costs' },
    h('tbody', {}, ...est.costs.filter((line) => line.amount > 0).map((line) => h('tr', { class: line.assumed ? 'is-assumed' : '' },
      h('th', { scope: 'row' },
        COST_TERMS[line.key] ? term(COST_TERMS[line.key]!, lang, t(lang, `cost_${line.key}`)) : t(lang, `cost_${line.key}`),
        line.assumed && h('span', { class: 'lx-from' }, t(lang, 'assumed'))),
      h('td', {}, `${line.assumed ? '≈ ' : ''}${money(line.amount)}`),
    ))),
    h('tfoot', {}, h('tr', {}, h('th', { scope: 'row' }, t(lang, 'totalCost')), h('td', {}, `≈ ${money(est.totalCost)}`))),
  );

  return [
    h('h3', {}, t(lang, 'worth')),
    rows({ ...l, origin: {} }, lang, [
      ['marketValue', `≈ ${money(est.marketValue)}`],
      ['valueRange', `${fmt.short(est.valuation.low, lang, 2)} – ${fmt.short(est.valuation.high, lang, 2)}`],
    ]),
    h('ul', { class: 'lx-why' }, ...est.confidenceReasons.map((r) => h('li', {}, reason(r, lang)))),
    h('p', { class: 'lx-meta' }, `${t(lang, 'reference')}: ${reference} · `,
      parts && `${parts} · `,
      source ? h('a', { href: source, target: '_blank', rel: 'noopener nofollow' }, `${m.source} ↗`) : m.source,
      // CC BY asks for the licence and for a note that the figure was changed.
      /CC BY 4\.0/.test(m.source) && h('span', {}, ' · ',
        h('a', { href: CC_BY[lang], target: '_blank', rel: 'noopener nofollow' }, lang === 'pt' ? 'licença ↗' : 'licence ↗'),
        lang === 'pt' ? ' · valor ajustado por nós' : ' · figure adjusted by us')),
    h('h3', {}, t(lang, 'atMinBid')),
    table,
    rows({ ...l, origin: {} }, lang, [
      ['profit', `≈ ${money(est.profit)}`],
      ['returnTotal', `≈ ${signed(est.returnPct, lang)}`],
      ['returnMonth', `≈ ${signed(est.returnMonthPct, lang)}`],
      ['hurdle', fmt.percent(est.hurdlePct, lang)],
    ]),
    ...debts(item, c),
    h('details', { class: 'lx-math' }, h('summary', {}, t(lang, 'maxBidMath')), breakdown(item, c, est)),
    change,
  ];
}

/** Who pays the old debts, and every warning that raised the required return. */
function debts(item: Item, c: DetailContext): Value[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const d = l.debts ?? {};
  const debt = (payer?: string, amount?: number) =>
    [payer && t(lang, `payer_${payer}` as Key), amount !== undefined && fmt.money(amount, lang)].filter(Boolean).join(' · ') || undefined;
  const iptu = debt(d.iptu, d.iptu_amount);
  const condo = debt(d.condo, d.condo_amount);
  // The estimate words every listing flag already; adding the flag labels would say each twice.
  const warnings = est ? est.redFlags.map((w) => reason(w, lang)) : (l.flags ?? []).map((f) => warning(f, item, lang)).filter(Boolean);
  // These do not lower the maximum bid, so the estimate does not list them.
  if (est) for (const f of ['data_divergente', 'avaliacao_atualizada', 'sujeito_aprovacao'] as const) if (l.flags?.includes(f)) warnings.push(warning(f, item, lang));
  return [
    h('h3', {}, term('onus', lang, t(lang, 'debtsTitle'))),
    iptu || condo
      ? rows(l, lang, [['debts', iptu, term('iptu', lang, t(lang, 'iptu'))], ['debts', condo, term('condominio', lang, t(lang, 'condoDebt'))]])
      : h('p', {}, t(lang, 'debtsUnknown')),
    warnings.length > 0 && h('h3', {}, t(lang, 'flags')),
    warnings.length > 0 && h('ul', { class: 'lx-flags' }, ...warnings.map((w) => h('li', {}, w))),
  ];
}

const outside = (href: string, cls: string, label: string) =>
  h('a', { class: cls, href, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, `${label} ↗`);

/** The portal's page, opened with what it asks for already on the clipboard. */
function portal(l: Listing, c: DetailContext, cls: string, label: Key): HTMLElement {
  const link = outside(registryRequest(l).url, cls, t(c.lang, label));
  link.addEventListener('click', () => c.onCopy(orderText(l), t(c.lang, 'reg_copied', { v: orderText(l) })));
  return link;
}

/** Free first: the copy the seller publishes and its age, the burdens the notice cites, then the paid order. */
function matricula(l: Listing, c: DetailContext): Value[] {
  const { lang } = c;
  const copy = freeCopy(l, fmt.nowSaoPaulo().slice(0, 10));
  const acts = (l.registry_acts ?? []).filter((a) => /^(R|AV)-\d+$/.test(a.act) && Object.hasOwn(STRINGS.pt, `act_${a.kind}`));
  const burdens = acts.length > 0 && h('div', { class: 'lx-order', 'data-acts': acts.length },
    h('p', {}, h('strong', {}, `${t(lang, 'reg_acts')}: `), acts.map((a) => `${a.act} ${t(lang, `act_${a.kind}` as Key)}`).join(' · ')),
    h('p', { class: 'lx-meta' }, t(lang, 'reg_actsNote')));
  if (!copy) return [order(l, c), burdens];
  const date = copy.issued && fmt.day(copy.issued, lang);
  return [
    h('div', { class: 'lx-order', 'data-order': 'free' },
      outside(copy.url, 'lx-btn lx-btn--solid', t(lang, 'reg_free')),
      h('p', {}, t(lang, copy.inEdital ? 'reg_freeEdital' : 'reg_freeFile'), ' ',
        date ? t(lang, copy.days! > 1 ? 'reg_issued' : 'reg_issuedToday', { date, n: copy.days! }) : t(lang, 'reg_noDate')),
      copy.old && h('p', { class: 'lx-order__warn', 'data-old': copy.days! }, t(lang, 'reg_old', { n: FRESH_DAYS }))),
    burdens,
    h('details', { class: 'lx-math' }, h('summary', {}, t(lang, 'reg_new')), order(l, c)),
  ];
}

/** Ordering the matrícula: the button when the listing says which one, otherwise what is missing and where to look. */
function order(l: Listing, c: DetailContext): HTMLElement {
  const { lang } = c;
  const { missing } = registryRequest(l);
  if (missing.length) {
    const edital = fmt.safeUrl(l.edital_url);
    const listing = edital ?? (l.sources ?? []).map((s) => fmt.safeUrl(s.url)).find(Boolean);
    return h('div', { class: 'lx-order', 'data-order': 'missing' },
      h('p', {}, t(lang, missing.length > 1 ? 'reg_noBoth' : missing[0] === 'matricula' ? 'reg_noNumber' : 'reg_noOffice')),
      h('p', { class: 'lx-links' },
        !!listing && outside(listing, 'lx-btn', t(lang, edital ? 'reg_lookEdital' : 'reg_lookListing')),
        missing.includes('cartorio') && outside(l.city === 'Rio de Janeiro' ? RIO_COVERAGE_URL : MAP_URL, 'lx-btn', t(lang, 'reg_findOffice'))),
    );
  }
  const money = (v: number) => fmt.money(v, lang);
  // The Rio city price holds only there; elsewhere the offices differ.
  const cost = l.city === 'Rio de Janeiro'
    ? t(lang, 'reg_costRio', { view: money(VIEW_COST.rio), cert: money(CERTIFICATE_COST.rio) })
    : t(lang, 'reg_costRange', { viewMin: money(VIEW_COST.min), viewMax: money(VIEW_COST.max), certMin: money(CERTIFICATE_COST.min), certMax: money(CERTIFICATE_COST.max) });
  return h('div', { class: 'lx-order', 'data-order': 'ready' },
    portal(l, c, 'lx-btn lx-btn--solid', 'reg_order'),
    h('p', {}, cost, ' ', h('span', {}, t(lang, 'reg_priceYear', { year: VIEW_COST.checked.slice(0, 4) })), ' ',
      h('a', { href: PRICES_URL, target: '_blank', rel: 'noopener nofollow' }, `${t(lang, 'reg_prices')} ↗`)),
    h('p', {}, t(lang, 'reg_time', {
      hours: TIMES.viewAvailableHours.value, cert: TIMES.certificateBusinessHours.value, old: TIMES.certificateOldRecordBusinessDays.value,
    })),
    h('p', {}, t(lang, 'reg_site')),
    h('p', { class: 'lx-order__warn' }, t(lang, 'reg_notCert', { days: TIMES.viewLagBusinessDays.value })),
    h('p', { class: 'lx-links' }, outside(CERTIFICATE_URL, 'lx-btn', t(lang, 'reg_certificate'))),
  );
}

// ---- the screen ----

const SECTIONS = { return: returns, auction, property, type } as const;

/** A direct sale in phases: until when today's price holds, the cheaper one to come, and whether that one would fit. */
function phases(item: Item, c: DetailContext): HTMLElement {
  const { lang } = c;
  const { opens, until, later } = item.phase!;
  const date = (d: string) => fmt.dayShort(d, lang, true);
  const l = later && { ...item.listing, price: later.min, price_round: later.n };
  const est = l && c.estimate && estimate(l, { ...c.settings, holdMonths: c.months });
  const v = l && est ? verdict(l, est) : undefined;
  return h('p', { class: 'lx-hero__rounds', 'data-phase': item.phase!.n }, [
    opens && t(lang, 'heroOpens', { date: date(opens) }),
    until && !later && t(lang, 'heroUntil', { date: date(until) }),
    later && t(lang, later.from ? 'heroDrops' : later.after ? 'heroDropsAfter' : 'heroDropsNoDay', { v: fmt.short(later.min, lang, 2), date: date(later.from ?? later.after ?? '') }),
  ].filter(Boolean).join(' '),
  !!v && h('span', { 'data-later': v.mark }, ` ${t(lang, !fits(v) ? 'laterNot' : v.mark === 'room' && !v.weak ? 'laterFits' : 'laterMaybe', { n: later!.n, v: verdictText(v, lang) })}`));
}

/** Which renovation the maximum bid pays for. */
function renovationUsed({ lang, settings }: DetailContext): string {
  const level = renovationLevel(settings.renovationPerM2);
  const name = t(lang, level ? `reno_${level}` : 'reno_own');
  return t(lang, 'reno_used', { level: name.toLowerCase(), v: fmt.money(settings.renovationPerM2, lang) });
}

/** The dark block: the minimum (a fact) beside the most it is worth paying (an estimate). */
function hero(item: Item, c: DetailContext): Node[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const { date, round: n } = dateOf(item);
  const direct = !!l.sale && l.sale !== 'leilao';
  const first = n !== undefined && !item.past && (l.rounds ?? []).find((r) => r.n < n && r.date && r.date >= (item.next ?? '') && r.min && r.min !== l.price);
  const price = h('div', { class: 'lx-hero__cell' },
    h('span', {}, t(lang, item.phase && !item.phase.opens ? 'priceToday' : direct ? 'priceLong' : 'minBidLong')),
    h('strong', {}, l.price ? fmt.short(l.price, lang, 2) : t(lang, 'noPrice')));
  if (item.past) {
    return [h('div', { class: 'lx-hero__grid' }, price), h('p', { class: 'lx-hero__none' }, `${item.last ? t(lang, 'ended', { date: fmt.dayShort(item.last, lang) }) : t(lang, 'view_past')}. ${t(lang, 'pastNote')}`)];
  }
  const rounds = item.phase ? phases(item, c) : n !== undefined && h('p', { class: 'lx-hero__rounds' }, date ? t(lang, 'roundNote', { n, date: fmt.dayShort(date, lang, true) }) : t(lang, 'roundNoteNoDay', { n }),
    !!first && ` ${t(lang, 'roundOther', { n: first.n, date: fmt.dayShort(first.date, lang, true), price: fmt.short(first.min!, lang, 2) })}`);
  if (!est || !l.price) {
    return [h('div', { class: 'lx-hero__grid' }, price), ...(rounds ? [rounds] : []),
      h('p', { class: 'lx-hero__none' }, t(lang, `noEstimate_${noEstimate(l, c.settings) ?? 'market'}`))];
  }
  const v = verdict(l, est);
  const p = est.maxBidParts;
  return [
    h('div', { class: 'lx-hero__grid' }, price,
      h('div', { class: `lx-hero__cell lx-hero__max lx-hero__max--${v.weak ? 'weak' : v.mark}` },
        h('span', {}, term('lance_maximo', lang, t(lang, 'payAtMost'))),
        h('strong', { 'data-max': Math.round(est.maxBid) }, est.maxBid > 0 ? fmt.short(est.maxBid, lang, 2) : t(lang, 'maxBidZero')))),
    verdictNode(v, lang),
    ...(rounds ? [rounds] : []),
    h('p', {}, t(lang, 'heroGoal', { h: fmt.percent(p.hurdleMonthPct, lang, 2), n: p.months }), p.evictionMonths > 0 && ` ${t(lang, 'heroEvict', { n: p.evictionMonths })}`),
    ...(est.maxBidOccupied !== undefined ? [h('p', { 'data-occupied': Math.round(est.maxBidOccupied) },
      est.maxBidOccupied > 0 ? t(lang, 'heroOccupied', { v: fmt.short(est.maxBidOccupied, lang, 2) }) : t(lang, 'heroOccupiedZero'))] : []),
    ...(p.renovation > 0 ? [h('p', { 'data-reno-used': c.settings.renovationPerM2 }, renovationUsed(c))] : []),
    h('p', { class: 'lx-hero__conf' }, t(lang, `heroConf_${est.confidence}`, { e: est.valuation.err })),
  ];
}

function tiles(item: Item, c: DetailContext): HTMLElement[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const tile = (label: string, value: string, note?: string, weak = false) => h('div', { class: `lx-tile${weak ? ' lx-tile--weak' : ''}` }, h('span', {}, label), h('strong', {}, value), note && h('span', {}, note));
  const gap = l.appraisal && l.price ? (1 - l.price / l.appraisal) * 100 : 0;
  return [
    ...(l.appraisal ? [tile(t(lang, appraisalKey(item)), fmt.short(l.appraisal, lang),
      Math.abs(gap) >= 0.5 ? t(lang, gap > 0 ? 'below' : 'above', { v: fmt.percent(Math.abs(gap), lang) }).replace(/ da avaliação| appraisal/, '') : undefined)] : []),
    ...(est ? [tile(t(lang, 'returnTile'), `${est.confidence === 'baixa' ? '≈ ' : ''}${signed(est.returnPct, lang)}`,
      `${est.confidence === 'baixa' ? `${t(lang, 'uncertain')}, ` : ''}${t(lang, 'inMonths', { n: est.holdMonths })}`, est.confidence === 'baixa')] : []),
  ];
}

/** What a buyer still has to look up, for a listing that passes the sum. */
function checkFirst(item: Item, c: DetailContext): HTMLElement[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  if (item.past || !fits(verdict(l, est))) return [];
  const direct = !!l.sale && l.sale !== 'leilao';
  const points = [
    ...(l.occupancy ? [] : ['check_occupancy'] as const), 'check_appeals', 'check_share', 'check_clause', 'check_debts',
    ...(!direct && item.how === 'judicial' && !l.flags?.includes('avaliacao_atualizada') ? ['check_appraisal'] as const : []),
  ] as const;
  return [h('h2', {}, t(lang, 'check_title')), h('p', {}, t(lang, 'check_text')), h('ul', {}, ...points.map((key) => h('li', {}, t(lang, key))))];
}

/** The screen, and how to repaint what the assumptions change without losing the slider under the finger. */
export function detail(item: Item, first: DetailContext): { node: HTMLElement; update(c: DetailContext): void } {
  let c = first;
  const l = item.listing;
  const { lang } = c;
  const { date, round: n } = dateOf(item);
  const kind = saleType(item.how, item.who);
  const icon = h('span', { class: 'lx-detail__icon' }, iconNode(item.how, item.who, '').firstChild as Node);
  const line = [
    item.how === 'desconhecido' ? t(lang, `kind_${l.kind}`) : kind.name[lang],
    item.past ? item.last && t(lang, 'ended', { date: fmt.dayShort(item.last, lang) })
      : item.phase ? phaseText(item.phase, lang, true)
      : date && [n !== undefined && t(lang, 'roundShort', { n }), fmt.dayShort(date, lang, true)].filter(Boolean).join(' '),
  ].filter(Boolean).join(' · ');
  const summary = [
    (l.neighbourhood || l.city) && t(lang, `kind_${l.kind}`), item.area && fmt.area(item.area, lang),
    ...counts(l, lang).map((c) => c.label.replace(/ /g, '\u00a0')),
    l.neighbourhood && norm(l.city) !== norm(l.neighbourhood) && l.city,
  ].filter(Boolean).join(' · ');
  const alerts = [l.occupancy === 'ocupado' && t(lang, 'occ_ocupado'), l.occupancy === 'livre' && t(lang, 'occ_livre'), ...[...new Set(l.flags)].map((f) => warning(f, item, lang))].filter((x): x is string => !!x);

  const save = round('save', t(lang, 'save'), () => paintSave(c.onSave()));
  const paintSave = (on: boolean) => {
    save.setAttribute('aria-pressed', String(on));
    save.setAttribute('aria-label', t(lang, on ? 'saved' : 'save'));
  };
  paintSave(c.saved);

  const numbers = h('div', { class: 'lx-hero__numbers' });
  const slider = h('input', { type: 'range', min: HOLD_RANGE[0], max: HOLD_RANGE[1], step: 1, 'aria-label': t(lang, 'holdLabel') });
  const months = h('output', {});
  const paintMonths = () => { months.textContent = t(lang, 'months', { n: slider.value }); };
  slider.value = String(c.months);
  slider.addEventListener('input', () => { paintMonths(); c.onMonths(Number(slider.value)); });
  const control = h('label', { class: 'lx-hero__slider' }, h('span', {}, `${t(lang, 'sellIn')} `, months), slider);
  const facts2 = h('div', { class: 'lx-tiles' });
  const check = h('section', { class: 'lx-before', 'data-check': true });

  const edital = fmt.safeUrl(l.edital_url);
  const listing = (l.sources ?? []).map((s) => fmt.safeUrl(s.url)).find(Boolean);
  const main = edital ?? listing;

  const sections = (Object.keys(SECTIONS) as (keyof typeof SECTIONS)[]).filter((name) => (name !== 'type' || item.how !== 'desconhecido') && !(name === 'return' && item.past)).map((name) => {
    const body = h('div', { class: 'lx-section__body' });
    const node = h('details', { class: 'lx-section', 'data-section': name },
      h('summary', {}, name === 'type' ? t(lang, 'row_type', { type: kind.name[lang].replace(/^[A-ZÀ-Ú](?=[a-zà-ú])/, (x) => (lang === 'pt' ? x.toLowerCase() : x)) }) : t(lang, `row_${name}`)), body);
    const paint = () => { if (node.open) body.replaceChildren(...SECTIONS[name](item, c).filter((v): v is Node | string => !!v)); };
    node.addEventListener('toggle', () => { node.open ? c.sections.add(name) : c.sections.delete(name); if (!body.childElementCount) paint(); });
    if (c.sections.has(name)) { node.open = true; paint(); }
    return { name, node, paint };
  });
  const goToRegistry = () => {
    const section = sections.find((s) => s.name === 'auction')!;
    section.node.open = true;
    section.paint();
    section.node.querySelector('#lx-matricula')?.scrollIntoView({ block: 'start' });
  };

  // One tap: the free copy, else the portal with the number and the office copied, else where to find them.
  const registryButton = () => {
    const copy = freeCopy(l, fmt.nowSaoPaulo().slice(0, 10));
    const button = copy ? outside(copy.url, 'lx-btn lx-btn--solid', t(lang, 'reg_freeShort'))
      : registryRequest(l).missing.length ? h('button', { type: 'button', class: 'lx-btn lx-btn--solid', click: goToRegistry }, t(lang, 'reg_order'))
        : portal(l, c, 'lx-btn lx-btn--solid', 'reg_order');
    button.dataset.registry = copy ? 'free' : button.tagName === 'A' ? 'portal' : 'missing';
    return button;
  };

  const paint = () => {
    numbers.replaceChildren(...hero(item, c));
    control.hidden = !c.estimate;
    facts2.replaceChildren(...tiles(item, c));
    facts2.hidden = !facts2.childElementCount;
    check.replaceChildren(...checkFirst(item, c));
    check.hidden = !check.childElementCount;
    if (document.activeElement !== slider) slider.value = String(c.months);
    paintMonths();
  };
  paint();

  const node = h('div', { class: 'lx-detail', 'data-id': l.id },
    h('div', { class: 'lx-detail__photo' }, ...photos(l, lang),
      h('div', { class: 'lx-detail__buttons' }, round('back', t(lang, 'back'), () => c.onBack()), h('span', {}), save, round('share', t(lang, 'share'), () => c.onShare()))),
    h('div', { class: 'lx-detail__title' },
      h('p', { class: 'lx-detail__line' }, icon, h('span', {}, line)),
      h('h1', { tabindex: '-1' }, placeName(l, lang)),
      (l.condo || l.address) && h('p', { class: 'lx-meta' }, l.condo || l.address),
      !!summary && h('p', { class: 'lx-meta' }, summary),
      street(l, lang),
      alerts.length > 0 && h('ul', { class: 'lx-tags' }, ...alerts.map((a) => h('li', {}, a)))),
    h('section', { class: 'lx-hero' }, numbers, control),
    facts2,
    check,
    h('div', { class: 'lx-sections' }, ...sections.map((s) => s.node)),
    h('div', { class: 'lx-detail__foot' },
      !!main && h('a', { class: 'lx-btn', href: main, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, t(lang, edital ? 'openEdital' : 'openListing')),
      registryButton()),
  );
  return {
    node,
    update(next) {
      c = next;
      paint();
      sections.forEach((s) => s.paint());
    },
  };
}
