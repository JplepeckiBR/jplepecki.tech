// One listing: the key facts, and the full record when opened.
import * as fmt from '../../../lib/leiloes/format';
import type { Lang } from '../../../lib/leiloes/format';
import { norm, type Item } from '../../../lib/leiloes/filter';
import { reason, t, type Key } from '../../../lib/leiloes/i18n';
import type { Estimate, Listing, Settings } from '../../../lib/leiloes/types';
import { h, term } from './dom';

export interface CardContext {
  lang: Lang;
  settings: Settings;
  estimate: Estimate | null;
  /** The months the return was computed over, when the search fixes it. */
  horizon: number | null;
  /** The search lets through listings that state neither occupancy nor debts. */
  warnUnknown: boolean;
  saved: boolean;
  open: boolean;
  sections: Set<string>;
  onToggle(open: boolean): void;
  onSave(): boolean;
  onShare(): void;
  onSettings(): void;
}

const SECTIONS = ['property', 'auction', 'return', 'risks', 'docs', 'sources'] as const;

const signed = (value: number, lang: Lang) => `${value > 0 ? '+' : ''}${fmt.percent(value, lang, Math.abs(value) < 10 ? 1 : 0)}`;

function noEstimateKey(item: Item): 'area' | 'price' | 'market' {
  return !item.area ? 'area' : !item.listing.price ? 'price' : 'market';
}

/** "Recreio dos Bandeirantes", or what else places it. */
export const placeName = (l: Listing, lang: Lang) => l.neighbourhood || l.city || t(lang, 'neighbourhoodUnknown');

function photo(url: string | undefined, alt: string, lang: Lang): HTMLElement {
  const box = h('div', { class: 'lx-photo' });
  const fallback = () => box.replaceChildren(h('span', {}, t(lang, 'noPhoto')));
  const src = fmt.safeUrl(url);
  if (!src) fallback();
  else box.append(h('img', { src, alt, loading: 'lazy', decoding: 'async', referrerpolicy: 'no-referrer', error: fallback }));
  return box;
}

function returnBox(item: Item, c: CardContext): HTMLElement {
  const { lang, estimate: est } = c;
  if (!est) return h('p', { class: 'lx-return lx-return--none' }, t(lang, `noEst_${noEstimateKey(item)}`));
  return h('p', { class: `lx-return lx-return--${est.confidence}` },
    h('span', { class: 'lx-return__label' }, term('retorno', lang, t(lang, 'returnLabel')), ` · ${t(lang, 'estimate')}`),
    h('strong', {}, `≈ ${signed(est.returnPct, lang)}`),
    h('span', {}, t(lang, 'inMonths', { n: est.holdMonths })),
    h('span', { class: 'lx-conf' }, t(lang, `conf_${est.confidence}`)),
  );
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
    return upcoming.map((r) => `${t(lang, 'round', { n: r.n })}: ${[fmt.day(r.date, lang), r.min ? fmt.money(r.min, lang) : ''].filter(Boolean).join(' · ')}`).join('\n');
  }
  const round = l.rounds?.find((r) => r.date === item.next);
  return `${round ? t(lang, 'round', { n: round.n }) : t(lang, 'sale_leilao')}: ${date}`;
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
    l.sale && t(lang, `sale_${l.sale}`),
  ].filter(Boolean).join(' · ');

  const toggle = h('button', { type: 'button', class: 'lx-btn lx-btn--solid', 'aria-expanded': 'false', 'aria-controls': bodyId });
  const save = h('button', { type: 'button', class: 'lx-btn', 'aria-pressed': 'false' });
  const paintSave = (saved: boolean) => {
    save.textContent = saved ? `★ ${t(lang, 'saved')}` : `☆ ${t(lang, 'save')}`;
    save.setAttribute('aria-pressed', String(saved));
  };
  paintSave(c.saved);
  save.addEventListener('click', () => paintSave(c.onSave()));

  const head = h('div', { class: 'lx-card__head' },
    photo(l.photos?.[0], '', lang),
    h('div', { class: 'lx-card__main' },
      h('p', { class: 'lx-kicker' }, [kind, norm(l.city) !== norm(placeName(l, lang)) && l.city].filter(Boolean).join(' · ')),
      h('h2', {}, placeName(l, lang)),
      (l.condo || l.address) && h('p', { class: 'lx-street' }, l.condo || l.address),
      facts && h('p', { class: 'lx-facts' }, facts),
      h('p', { class: 'lx-price' },
        h('strong', {}, l.price ? fmt.money(l.price, lang) : t(lang, 'noPrice')),
        item.discount !== undefined && item.discount >= 0.5 &&
          h('span', { class: 'lx-off' }, t(lang, 'below', { v: fmt.percent(item.discount, lang) })),
      ),
      h('p', { class: 'lx-date' }, dateLine(item, lang)),
      l.occupancy && h('p', { class: `lx-occ lx-occ--${l.occupancy}` }, t(lang, `occ_${l.occupancy}`)),
      c.warnUnknown && !l.occupancy && h('p', { class: 'lx-check-first' }, t(lang, 'unknownOccupancy')),
      c.warnUnknown && !l.debts?.iptu && !l.debts?.condo && h('p', { class: 'lx-check-first' }, t(lang, 'unknownDebts')),
    ),
    returnBox(item, c),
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
  const more = [...new Set(l.photos ?? [])].slice(1, 6);
  return [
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
    more.length > 0 && h('div', { class: 'lx-gallery' }, ...more.map((url, i) => photo(url, t(lang, 'photoOf', { n: i + 2 }), lang))),
  ];
}

function auction(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const money = (v?: number) => (v ? fmt.money(v, lang) : undefined);
  const yesNo = (v?: boolean) => (v === undefined ? undefined : t(lang, v ? 'yes' : 'no'));
  return [
    rows(l, lang, [
      ['sale', l.sale && t(lang, `sale_${l.sale}`), t(lang, 'saleType')],
      ['modality', l.modality && term(l.modality, lang, t(lang, `modality_${l.modality}`)), t(lang, 'modality')],
      ['appraisal', money(l.appraisal), term('avaliacao', lang)],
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

function returns(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang, estimate: est } = c;
  const change = h('button', { type: 'button', class: 'lx-btn', click: c.onSettings }, t(lang, 'changeAssumptions'));
  if (!est) return [h('p', {}, t(lang, `noEstimate_${noEstimateKey(item)}`)), change];
  const money = (v: number) => fmt.money(v, lang);
  const m = l.market!;
  const reference = [
    `${t(lang, 'refPerM2', { v: money(m.ppm2) })} ${t(lang, `level_${m.level}`)}`,
    m.n !== undefined && t(lang, 'comparables', { n: fmt.number(m.n, lang) }),
    m.basis && t(lang, `basis_${m.basis}`),
    m.ref && t(lang, 'refMonth', { v: m.ref }),
  ].filter(Boolean).join(' · ');
  const source = fmt.safeUrl(m.url);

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
        ['reference', h('span', { class: 'lx-long' }, `${reference} · `,
          source ? h('a', { href: source, target: '_blank', rel: 'noopener nofollow' }, `${m.source} ↗`) : m.source)],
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
      h('div', { class: 'lx-max' },
        term('lance_maximo', lang, t(lang, 'maxBid')),
        h('strong', {}, est.maxBid > 0 ? `≈ ${money(est.maxBid)}` : t(lang, 'maxBidNone')),
        est.maxBid > 0 && !!l.price && h('span', {}, t(lang, l.price <= est.maxBid ? 'maxBidAbove' : 'maxBidBelow')),
      ),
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

function docs(item: Item, c: CardContext): Value[] {
  const l = item.listing;
  const { lang } = c;
  const links = [link(l.edital_url, t(lang, 'editalLink')), link(l.registry_url, t(lang, 'registryLink'))];
  const list = rows(l, lang, [['matricula', l.matricula, term('matricula', lang)], ['cartorio', l.cartorio, term('cartorio', lang, t(lang, 'cartorio'))]]);
  return [list, links.some(Boolean) && h('p', { class: 'lx-links' }, ...links), !list && !links.some(Boolean) && h('p', {}, t(lang, 'noDocs'))];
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
