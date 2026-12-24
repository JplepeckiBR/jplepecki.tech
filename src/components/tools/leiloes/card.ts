// One listing: the key facts, and the full record when opened.
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import { norm, type Item } from '../../../lib/leiloes/filter';
import { noEstimate } from '../../../lib/leiloes/estimate';
import { reason, t, type Key } from '../../../lib/leiloes/i18n';
import { iconNode } from '../../../lib/leiloes/icons';
import { PHOTO_LABEL, PHOTO_NOTE, SEE_MAP, mapUrl, photoSource } from '../../../lib/leiloes/photos';
import type { PresetId } from '../../../lib/leiloes/presets';
import { reasonText, reasons } from '../../../lib/leiloes/reasons';
import {
  CERTIFICATE_COST, CERTIFICATE_URL, MAP_URL, PRICES_URL, RIO_COVERAGE_URL, TIMES, VIEW_COST, registryRequest,
} from '../../../lib/leiloes/registry';
import { POINTS, POINT_LABELS, WHO_TYPES, iconLabel, saleType } from '../../../lib/leiloes/saletypes';
import type { Estimate, Listing, Settings } from '../../../lib/leiloes/types';
import { h, term } from './dom';

export interface CardContext {
  lang: Lang;
  settings: Settings;
  estimate: Estimate | null;
  /** The months the return was computed over, when the search fixes it. */
  horizon: number | null;
  /** The built-in search in force, if any: two of them explain each card. */
  preset: PresetId | null;
  /** The search lets through listings that state neither occupancy nor debts. */
  warnUnknown: boolean;
  saved: boolean;
  open: boolean;
  sections: Set<string>;
  onToggle(open: boolean): void;
  onSave(): boolean;
  onShare(): void;
  onSettings(): void;
  onCopy(text: string): void;
}

const CC_BY: Record<Lang, string> = {
  pt: 'https://creativecommons.org/licenses/by/4.0/deed.pt-br', en: 'https://creativecommons.org/licenses/by/4.0/deed.en',
};
const SECTIONS = ['property', 'auction', 'return', 'risks', 'docs', 'sources'] as const;

const signed = (value: number, lang: Lang) => `${value > 0 ? '+' : ''}${fmt.percent(value, lang, Math.abs(value) < 10 ? 1 : 0)}`;

/** "Recreio dos Bandeirantes", or what else places it. */
export const placeName = (l: Listing, lang: Lang) => l.neighbourhood || l.city || t(lang, 'neighbourhoodUnknown');

/** The first of these pictures that loads, with its source written on it; if none does, a link to the street. */
function photo(urls: string[], alt: string, l: Listing, lang: Lang): HTMLElement {
  const box = h('div', { class: 'lx-photo' });
  const show = (left: string[]) => {
    const [src, ...others] = left;
    if (src) {
      const source = photoSource(src, l);
      box.replaceChildren(
        h('img', { src, alt, loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer', error: () => show(others) }),
        h('span', { class: 'lx-photo__source', title: PHOTO_NOTE[source][lang] }, PHOTO_LABEL[source][lang]));
      return;
    }
    const map = mapUrl(l);
    box.replaceChildren(h('span', {}, t(lang, 'noPhoto'),
      map && h('a', { href: map, target: '_blank', rel: 'noopener nofollow' }, SEE_MAP[lang])));
  };
  show(urls.flatMap((u) => fmt.safeUrl(u) ?? []));
  return box;
}

/** Every picture, larger, each opening the original, and what kind of pictures they are. */
function gallery(l: Listing, lang: Lang): HTMLElement | false {
  const urls = [...new Set((l.photos ?? []).flatMap((u) => fmt.safeUrl(u) ?? []))].slice(0, 6);
  if (!urls.length) return false;
  const box = h('div', {});
  const pictures = urls.map((url, i) => {
    const source = photoSource(url, l);
    const link = h('a', { href: url, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' });
    const failed = () => {
      link.remove();
      if (!box.querySelector('.lx-gallery img')) box.remove();
    };
    link.append(h('span', { class: 'lx-photo__source' }, PHOTO_LABEL[source][lang]), h('img', { src: url, alt: t(lang, 'photoOf', { n: i + 1 }), loading: 'lazy', decoding: 'async',
      referrerpolicy: 'no-referrer', error: failed }));
    return link;
  });
  const map = mapUrl(l);
  box.append(
    h('div', { class: `lx-gallery${urls.length === 1 ? ' lx-gallery--one' : ''}` }, ...pictures),
    h('p', { class: 'lx-gallery__note' }, [...new Set(urls.map((u) => PHOTO_NOTE[photoSource(u, l)][lang]))].join(' '), ' ',
      map && h('a', { href: map, target: '_blank', rel: 'noopener nofollow' }, SEE_MAP[lang])));
  return box;
}

/** Whose appraisal it is: the court's in a judicial sale, otherwise the seller's. */
const appraisalKey = (item: Item): Key => (item.listing.modality === 'judicial' ? 'appraisalCourt' : 'appraisalSeller');

function appraisalLine(item: Item, lang: Lang): HTMLElement {
  const { appraisal, price } = item.listing;
  if (!appraisal) return h('p', { class: 'lx-appraisal lx-appraisal--none' }, t(lang, 'appraisalMissing'));
  const gap = price ? (1 - price / appraisal) * 100 : undefined;
  const size = gap === undefined ? '' : fmt.percent(Math.abs(gap), lang, Math.abs(gap) < 10 ? 1 : 0);
  return h('p', { class: 'lx-appraisal' },
    h('span', {}, `${t(lang, appraisalKey(item))}, ${t(lang, 'notMarket')}: ${fmt.money(appraisal, lang)}`),
    gap !== undefined && (Math.abs(gap) < 0.5 ? h('span', {}, t(lang, 'atAppraisal'))
      : h('span', { class: gap > 0 ? 'lx-off' : 'lx-over' }, t(lang, gap > 0 ? 'below' : 'above', { v: size }))),
  );
}

/** The minimum (a fact) beside the maximum bid (an estimate). Colour never says it alone: a sign and words do. */
function bids(item: Item, c: CardContext): HTMLElement {
  const { lang, estimate: est } = c;
  const price = item.listing.price;
  const minimum = h('p', { class: 'lx-min' },
    h('span', { class: 'lx-bids__label' }, t(lang, 'minBid')),
    h('strong', {}, price ? fmt.money(price, lang) : t(lang, 'noPrice')));
  if (!est || !price) {
    return h('div', { class: 'lx-bids' }, minimum,
      h('p', { class: 'lx-maxbid lx-maxbid--none' }, t(lang, `noEst_${noEstimate(item.listing, c.settings) ?? 'market'}`)));
  }
  const fits = est.maxBid >= price;
  const low = est.confidence === 'baixa';
  const room = fmt.money(Math.max(0, est.maxBid - price), lang);
  return h('div', { class: 'lx-bids' }, minimum,
    h('p', { class: `lx-maxbid lx-maxbid--${low ? 'low' : fits ? 'room' : 'over'}`, 'data-state': fits ? 'room' : 'over' },
      h('span', { class: 'lx-bids__label' }, term('lance_maximo', lang, t(lang, 'maxBid'))),
      h('strong', {}, est.maxBid > 0 ? `≈ ${fmt.money(est.maxBid, lang)}` : t(lang, 'maxBidZero')),
      h('span', { class: 'lx-cue' }, fits ? t(lang, 'cueRoom', { v: room }) : t(lang, 'cueOver')),
      h('span', { class: 'lx-conf' }, t(lang, `conf_${est.confidence}`)),
    ));
}

function returnLine(c: CardContext): HTMLElement | false {
  const { lang, estimate: est } = c;
  return !!est && h('p', { class: `lx-return lx-return--${est.confidence}` },
    term('retorno', lang, t(lang, 'returnLabel')), ` (${t(lang, 'estimate')}) `,
    h('strong', {}, `≈ ${signed(est.returnPct, lang)}`),
    ` ${t(lang, 'inMonths', { n: est.holdMonths })}`,
  );
}

/** Why the listing is on a short list. What the card already says (room, confidence) is not said twice. */
function chips(item: Item, c: CardContext): HTMLElement | false {
  if (c.preset !== 'top' && c.preset !== 'flip') return false;
  const said: Key[] = ['why_room', 'why_confLow', 'why_confMid'];
  return h('ul', { class: 'lx-reasons' }, ...reasons(item, c.estimate, c.preset)
    .filter((r) => !said.includes(r.key))
    .map((r) => h('li', { class: `lx-reason lx-reason--${r.tone}` }, reasonText(r, c.lang))));
}

/** The two icons: the words are one tap or hover away, never on the closed card. */
function saleIcon(item: Item, lang: Lang): HTMLElement {
  const label = iconLabel(item.how, item.who, lang);
  const button = iconNode(item.how, item.who, label);
  // The floating box replaces the browser's own tooltip.
  button.removeAttribute('title');
  button.dataset.tip = label;
  button.dataset.tipText = saleType(item.how, item.who).summary[lang];
  button.classList.add('lx-card__how');
  return button;
}

function dateLine(item: Item, lang: Lang): string {
  const l = item.listing;
  if (item.past) return item.last ? t(lang, 'ended', { date: fmt.day(item.last, lang) }) : t(lang, 'view_past');
  const date = fmt.day(item.next, lang);
  if (!date) return t(lang, 'noDate');
  if (l.sale && l.sale !== 'leilao') return t(lang, 'until', { date });
  const upcoming = (l.rounds ?? []).filter((r) => r.date && r.date >= (item.next as string));
  // The headline is the lowest price, often the later round's, so each round shows its own.
  if (upcoming.length > 1 && upcoming.some((r) => r.min)) {
    return upcoming.map((r) => `${t(lang, 'roundShort', { n: r.n })}: ${[fmt.day(r.date, lang), r.min ? fmt.money(r.min, lang) : ''].filter(Boolean).join(' · ')}`).join('\n');
  }
  const round = l.rounds?.find((r) => r.date === item.next);
  return `${round ? t(lang, 'roundShort', { n: round.n }) : t(lang, 'dateShort')}: ${date}`;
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

export function card(item: Item, c: CardContext): HTMLLIElement {
  const l = item.listing;
  const { lang } = c;
  const kind = t(lang, `kind_${l.kind}` as Key);
  const bodyId = `lx-body-${l.id}`;
  const facts = [
    item.area && fmt.area(item.area, lang),
    l.bedrooms && (l.bedrooms === 1 ? t(lang, 'bedrooms_one') : t(lang, 'bedrooms', { n: l.bedrooms })),
  ].filter(Boolean).join(' · ');

  const toggle = h('button', { type: 'button', class: 'lx-btn lx-btn--solid', 'aria-expanded': 'false', 'aria-controls': bodyId });
  const save = h('button', { type: 'button', class: 'lx-btn', 'aria-pressed': 'false' });
  const paintSave = (saved: boolean) => {
    save.textContent = saved ? `★ ${t(lang, 'saved')}` : `☆ ${t(lang, 'save')}`;
    save.setAttribute('aria-pressed', String(saved));
  };
  paintSave(c.saved);
  save.addEventListener('click', () => paintSave(c.onSave()));

  const why = chips(item, c);
  const head = h('div', { class: 'lx-card__head' },
    photo(l.photos ?? [], '', l, lang),
    h('div', { class: 'lx-card__main' },
      saleIcon(item, lang),
      h('p', { class: 'lx-kicker' }, [kind, norm(l.city) !== norm(placeName(l, lang)) && l.city].filter(Boolean).join(' · ')),
      h('h2', {}, placeName(l, lang)),
      (l.condo || l.address) && h('p', { class: 'lx-street' }, l.condo || l.address),
      facts && h('p', { class: 'lx-facts' }, facts),
    ),
    h('div', { class: 'lx-deal' }, bids(item, c), appraisalLine(item, lang), returnLine(c)),
    h('div', { class: 'lx-status' },
      h('p', { class: 'lx-date' }, dateLine(item, lang)),
      // With chips, they say occupancy and debts; without them, these lines do.
      why || (l.occupancy && h('p', { class: `lx-occ lx-occ--${l.occupancy}` }, t(lang, `occ_${l.occupancy}`))),
      !why && c.warnUnknown && !l.occupancy && h('p', { class: 'lx-check-first' }, t(lang, 'unknownOccupancy')),
      !why && c.warnUnknown && !l.debts?.iptu && !l.debts?.condo && h('p', { class: 'lx-check-first' }, t(lang, 'unknownDebts')),
    ),
  );

  const body = h('div', { class: 'lx-card__body', id: bodyId, hidden: true });
  const node = h('li', { class: 'lx-sheet lx-card', 'data-id': l.id }, head,
    caixaNote(item, lang),
    h('div', { class: 'lx-actions' }, toggle, save,
      h('button', { type: 'button', class: 'lx-btn', click: c.onShare }, t(lang, 'share'))),
    body,
  );

  const setOpen = (open: boolean) => {
    if (open && !body.childElementCount) body.append(...sections(item, c));
    body.hidden = !open;
    node.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.textContent = open ? `${t(lang, 'hide')} ▴` : `${t(lang, 'details')} ▾`;
  };
  setOpen(c.open);
  const flip = () => {
    const open = body.hidden;
    setOpen(open);
    c.onToggle(open);
  };
  toggle.addEventListener('click', flip);
  // The whole card face opens it too; its own buttons and words keep their jobs.
  head.addEventListener('click', (event) => {
    if (!(event.target as Element).closest('button, a') && !String(getSelection())) flip();
  });
  return node;
}

// ---- the opened record ----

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
        from && h('span', { class: 'lx-from', title: t(lang, 'provenance', { from: t(lang, `from_${from}`) }) }, t(lang, `from_${from}`))),
    ));
  }
  return out.childElementCount > 0 && out;
}

const link = (url: unknown, label: string): HTMLAnchorElement | false => {
  const href = fmt.safeUrl(url);
  return !!href && h('a', { class: 'lx-btn', href, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, `${label} ↗`);
};

function property(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const m2 = (v?: number) => (v ? fmt.area(v, lang) : undefined);
  const num = (v?: number) => (v === undefined ? undefined : fmt.number(v, lang));
  return [
    gallery(l, lang),
    rows(l, lang, [
      ['address', l.address], ['complement', l.complement], ['condo', l.condo], ['neighbourhood', l.neighbourhood],
      ['city', l.city], ['cep', l.cep],
      ['area_private', m2(l.area_private), term('area_privativa', lang)],
      ['area_total', m2(l.area_total), term('area_total', lang)],
      ['area_land', m2(l.area_land)],
      ['bedrooms', num(l.bedrooms), t(lang, 'f_bedrooms')], ['suites', num(l.suites)], ['parking', num(l.parking)],
      ['share', l.share !== undefined && l.share < 100 && fmt.percent(l.share, lang, 2), term('fracao', lang, t(lang, 'shareSold'))],
      ['furnished', l.furnished && t(lang, 'yes')], ['luxury', l.luxury && t(lang, 'yes')],
    ]),
  ];
}

/** How this is sold, what that means for a buyer, and who sells. */
function saleBlock(item: Item, lang: Lang): HTMLElement {
  const type = saleType(item.how, item.who);
  return h('div', { class: 'lx-sale' },
    h('p', { class: 'lx-sale__name' }, iconNodeStatic(item), h('strong', {}, type.name[lang])),
    h('p', {}, type.summary[lang]),
    h('details', { class: 'lx-buyer' },
      h('summary', {}, t(lang, 'buyerMeaning')),
      h('dl', {}, ...POINTS.map((point) => h('div', {}, h('dt', {}, POINT_LABELS[point][lang]), h('dd', {}, type[point][lang])))),
      type.sources.length > 0 && h('p', { class: 'lx-buyer__sources' }, `${t(lang, 'buyerSources')}: `,
        ...type.sources.flatMap((s) => [h('a', { href: s.url, target: '_blank', rel: 'noopener nofollow', lang: 'pt-BR' }, `${s.label} ↗`), ' '])),
    ),
  );
}

/** The same drawing as on the card, without being a second button. */
function iconNodeStatic(item: Item): Node {
  const svg = iconNode(item.how, item.who, '').firstChild as Node;
  return h('span', { class: 'lx-sale__icon' }, svg);
}

function auction(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const money = (v?: number) => (v ? fmt.money(v, lang) : undefined);
  const yesNo = (v?: boolean) => (v === undefined ? undefined : t(lang, v ? 'yes' : 'no'));
  return [
    saleBlock(item, lang),
    rows(l, lang, [
      ['who', WHO_TYPES[item.who].name[lang], t(lang, 'f_who')],
      ['appraisal', money(l.appraisal) ?? h('span', { class: 'lx-muted' }, t(lang, 'appraisalMissing')), term('avaliacao', lang, t(lang, appraisalKey(item)))],
      ...(l.rounds ?? []).map((r): [string, Value, string] => [
        'rounds', [fmt.day(r.date, lang), money(r.min)].filter(Boolean).join(' · '),
        l.sale && l.sale !== 'leilao' ? t(lang, `sale_${l.sale}`) : t(lang, 'round', { n: r.n }),
      ]),
      ['price', money(l.price), term('lance_minimo', lang, l.sale && l.sale !== 'leilao' ? t(lang, 'price') : t(lang, 'currentPrice'))],
      ['seller', l.seller], ['auctioneer', l.auctioneer],
      ['commission', l.commission !== undefined && fmt.percent(l.commission, lang, 2), term('comissao', lang)],
      ['financing', yesNo(l.financing)], ['fgts', yesNo(l.fgts), term('fgts', lang, t(lang, 'fgts'))],
      ['case_number', l.case_number, t(lang, 'caseNumber')],
    ]),
    l.rounds && l.rounds.length > 1 && h('p', { class: 'lx-terms' }, term('pracas', lang), ' ', term('edital', lang)),
  ];
}

const COST_TERMS: Partial<Record<string, string>> = { commission: 'comissao', itbi: 'itbi', registry: 'registro' };

/** The maximum bid, one operation a line, with the numbers the estimate used: it can be redone on a calculator. */
function breakdown(item: Item, c: CardContext, est: Estimate): HTMLElement {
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
    est.maxBid > 0 && !!item.listing.price && h('p', {}, t(lang, item.listing.price <= est.maxBid ? 'maxBidAbove' : 'maxBidBelow')),
  );
}

function returns(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const change = h('button', { type: 'button', class: 'lx-btn', click: c.onSettings }, t(lang, 'changeAssumptions'));
  if (!est) return [h('p', {}, t(lang, `noEstimate_${noEstimate(l, c.settings) ?? 'market'}`)), change];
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
    h('div', { class: `lx-estimate lx-estimate--${est.confidence}` },
      h('p', { class: 'lx-estimate__tag' }, `${t(lang, 'estimate')} · `, term('confianca', lang, t(lang, `conf_${est.confidence}`))),
      rows({ ...l, origin: {} }, lang, [
        ['marketValue', `≈ ${money(est.marketValue)}`],
        ['valueRange', `${money(est.valuation.low)} – ${money(est.valuation.high)}`],
        ['reference', h('span', { class: 'lx-long' }, `${reference} · `,
          parts && `${parts} · `,
          source ? h('a', { href: source, target: '_blank', rel: 'noopener nofollow' }, `${m.source} ↗`) : m.source,
          // CC BY asks for the licence and for a note that the figure was changed.
          /CC BY 4\.0/.test(m.source) && h('span', {}, ' · ',
            h('a', { href: CC_BY[lang], target: '_blank', rel: 'noopener nofollow' }, lang === 'pt' ? 'licença ↗' : 'licence ↗'),
            lang === 'pt' ? ' · valor ajustado por nós' : ' · figure adjusted by us'))],
      ]),
      h('h4', {}, t(lang, 'atMinBid')),
      table,
      rows({ ...l, origin: {} }, lang, [
        ['profit', `≈ ${money(est.profit)}`],
        ['returnTotal', `≈ ${signed(est.returnPct, lang)}`],
        ['returnMonth', `≈ ${signed(est.returnMonthPct, lang)}`],
        ['holdMonths', t(lang, 'months', { n: est.holdMonths })],
        ['hurdle', fmt.percent(est.hurdlePct, lang)],
      ]),
      breakdown(item, c, est),
      h('h4', {}, t(lang, 'whyConfidence')),
      h('ul', {}, ...est.confidenceReasons.map((r) => h('li', {}, reason(r, lang)))),
    ),
    change,
  ];
}

function risks(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const d = l.debts ?? {};
  const debt = (payer?: string, amount?: number) =>
    [payer && t(lang, `payer_${payer}` as Key), amount !== undefined && fmt.money(amount, lang)].filter(Boolean).join(' · ') || undefined;
  const iptu = debt(d.iptu, d.iptu_amount);
  const condo = debt(d.condo, d.condo_amount);
  const unknown = () => h('span', { class: 'lx-unknown' }, t(lang, 'checkEdital'));
  // The estimate words every listing flag already; adding the flag labels would say each twice.
  const warnings = est ? est.redFlags.map((w) => reason(w, lang)) : (l.flags ?? []).map((f) => t(lang, `flag_${f}` as Key));
  // It does not change the return, so the estimate does not list it.
  if (est && (l.flags as string[] | undefined)?.includes('data_divergente')) warnings.push(t(lang, 'flag_data_divergente'));
  // Words to look up, not facts: only those that can apply to this listing, under their own heading.
  const words = [
    l.modality === 'extrajudicial' && 'alienacao',
    l.flags?.includes('direitos') && 'direitos',
    l.flags?.includes('uso_e_posse') && 'uso_posse',
    'desocupacao',
    'onus',
  ].filter((id): id is string => !!id);
  return [
    rows(l, lang, [
      ['occupancy', l.occupancy ? t(lang, `occ_${l.occupancy}`) : unknown(), term('desocupacao', lang, t(lang, 'occupancy'))],
      ['debts', !iptu && !condo && unknown(), term('onus', lang, t(lang, 'debts'))],
      ['debts', iptu, term('iptu', lang, t(lang, 'iptu'))],
      ['debts', condo, term('condominio', lang, t(lang, 'condoDebt'))],
    ]),
    warnings.length > 0 && h('h4', {}, t(lang, 'flags')),
    warnings.length > 0 && h('ul', { class: 'lx-flags' }, ...warnings.map((w) => h('li', {}, w))),
    h('h4', {}, t(lang, 'usefulTerms')),
    h('p', { class: 'lx-terms' }, ...words.flatMap((id) => [term(id, lang), ' '])),
  ];
}

const outside = (href: string, cls: string, label: string) =>
  h('a', { class: cls, href, target: '_blank', rel: 'noopener nofollow', referrerpolicy: 'no-referrer' }, `${label} ↗`);

/** Ordering the matrícula: the button when the listing says which one, otherwise what is missing and where to look. */
function order(l: Listing, lang: Lang): HTMLElement {
  const { url, missing } = registryRequest(l);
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
    outside(url, 'lx-btn lx-btn--solid', t(lang, 'reg_order')),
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

function docs(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const copyable = (value: string | undefined, name: string) => value !== undefined && value !== '' && h('span', { class: 'lx-copy' },
    h('span', {}, value),
    h('button', { type: 'button', class: 'lx-btn', 'aria-label': t(lang, 'copyWhat', { what: name }), click: () => c.onCopy(value) }, t(lang, 'copy')));
  const list = rows(l, lang, [
    ['matricula', copyable(l.matricula, t(lang, 'matricula')), term('matricula', lang)],
    ['cartorio', copyable(l.cartorio, t(lang, 'cartorio')), term('cartorio', lang, t(lang, 'cartorio'))],
  ]);
  // With something missing, the edital link is already in the sentence that says so.
  const complete = !registryRequest(l).missing.length;
  const links = [complete && link(l.edital_url, t(lang, 'editalLink')), link(l.registry_url, t(lang, 'registryLink'))];
  return [list, order(l, lang), links.some(Boolean) && h('p', { class: 'lx-links' }, ...links)];
}

function sources(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  return [
    h('ul', { class: 'lx-sources' }, ...(l.sources ?? []).map((s) => {
      const prices = [1, 2].map((n) => {
        const price = n === 1 ? s.price_1 : s.price_2;
        const date = fmt.day(n === 1 ? s.date_1 : s.date_2, lang);
        const text = [date, price ? fmt.money(price, lang) : ''].filter(Boolean).join(' · ');
        return text && h('span', {}, `${n}: ${text}`);
      });
      return h('li', {}, h('strong', {}, s.name), ...prices, link(s.url, t(lang, 'listingLink')));
    })),
    rows(l, lang, [['first_seen', fmt.day(l.first_seen, lang), t(lang, 'firstSeen')]]),
  ];
}

const RENDER = { property, auction, return: returns, risks, docs, sources };

function sections(item: Item, c: CardContext): HTMLElement[] {
  return SECTIONS.map((name) => {
    const node = h('details', { class: 'lx-section', 'data-section': name, open: c.sections.has(name) },
      h('summary', {}, h('h3', {}, t(c.lang, `sec_${name}`))),
      ...RENDER[name](item, c).filter((v): v is Node | string => !!v));
    node.addEventListener('toggle', () => { node.open ? c.sections.add(name) : c.sections.delete(name); });
    return node;
  });
}
