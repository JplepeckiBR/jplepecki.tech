// Return estimate for one auction lot. Plain TypeScript, no dependencies, runs in the browser.
// The model is explained, in Portuguese, in apps/leiloes/docs/estimate.md.
import type { CostLine, Confidence, Estimate, Kind, Listing, MaxBidParts, Settings } from './types';
import taxes from './taxes.json' with { type: 'json' };

export const DEFAULTS: Settings = {
  askingDiscount: 10,
  commission: 5,
  itbi: null,
  registry: taxes.registry_pct,
  renovationPerM2: 1200,
  unknownDebts: 5,
  annualIptu: 0.5,
  condoPerM2Month: 12,
  sellingCost: 6,
  holdMonths: 24,
  hurdleMonth: 1.1,
  flagPremiumMonth: 0.2,
  evictionMonths: 12,
};

export const RED_FLAGS = {
  occupancyUnknown: 'Ocupação não informada',
  occupied: 'Imóvel ocupado',
  debts: 'Dívidas por conta do comprador ou não informadas',
  dispute: 'Há ação judicial sobre o imóvel',
  share: 'Só uma fração do imóvel está à venda',
  rights: 'Vende-se posse ou direitos, não a propriedade',
  areaMismatch: 'As fontes divergem sobre a área',
  priceMismatch: 'As fontes divergem sobre o preço',
} as const;

const CITY_RATES: Record<string, { rate: number; verified: boolean }> = taxes.cities;

/** ITBI percentage of a city, and whether it was checked against an official page. */
export function itbiRate(city?: string): { rate: number; verified: boolean } {
  return (city ? CITY_RATES[city] : undefined) ?? taxes.default;
}

/** The area the price per m² is multiplied by, and whether it is the right kind of area. */
export function areaUsed(l: Listing): { m2: number; exact: boolean } | null {
  if (l.kind === 'terreno' || l.kind === 'rural') {
    const m2 = l.area_land || l.area_total || l.area_private;
    return m2 ? { m2, exact: true } : null;
  }
  if (l.area_private) return { m2: l.area_private, exact: true };
  return l.area_total ? { m2: l.area_total, exact: false } : null;
}

/** The slider of the holding period. Anything else is pulled back into it. */
export const HOLD_RANGE = [6, 60] as const;
const months = (v: number, fallback: number, min: number, max: number) =>
  Number.isFinite(v) ? Math.min(max, Math.max(min, v)) : fallback;

/** Whether condominium fees apply. */
export const paysCondo = (l: Listing) =>
  l.kind === 'apartamento' || l.kind === 'comercial' || l.kind === 'garagem' || !!l.condo;

const HAS_BUILDING: Kind[] = ['apartamento', 'casa', 'comercial', 'outro'];
/** The reference value used never exceeds the appraisal times this. See docs/estimate.md. */
export const APPRAISAL_CAP = 1.2;

// Caixa's online and direct sales have no auctioneer; its licitação aberta charges 5% like an auction.
const NO_AUCTIONEER = ['venda_online', 'venda_direta'];

export function estimate(listing: Listing, settings: Settings): Estimate | null {
  const s = settings;
  const { market, price: bid, kind } = listing;
  const area = areaUsed(listing);
  if (!market?.ppm2 || !bid || bid <= 0 || !area) return null;

  const share = (listing.share ?? 100) / 100;
  const discount = market.basis === 'transaction' ? 0 : s.askingDiscount / 100;
  // What the reference median says, and the cautious value the estimate uses.
  const reference = market.ppm2 * area.m2 * (1 - discount) * share;
  const marketValue = listing.appraisal ? Math.min(reference, APPRAISAL_CAP * listing.appraisal) : reference;

  const occupied = listing.occupancy === 'ocupado';
  const baseMonths = months(s.holdMonths, DEFAULTS.holdMonths, ...HOLD_RANGE);
  const evictionMonths = occupied ? months(s.evictionMonths, DEFAULTS.evictionMonths, 0, HOLD_RANGE[1]) : 0;
  const holdMonths = baseMonths + evictionMonths;
  const condoApplies = paysCondo(listing);

  // Each cost is a part that grows with the bid (rate) plus a fixed part.
  const lines: { key: CostLine['key']; rate: number; fixed: number; assumed: boolean }[] = [];
  const add = (key: CostLine['key'], rate: number, fixed: number, assumed: boolean) =>
    lines.push({ key, rate, fixed, assumed });

  add('bid', 1, 0, false);

  const stated = listing.commission;
  const noAuctioneer = !!listing.sale && NO_AUCTIONEER.includes(listing.sale);
  add('commission', (stated ?? (noAuctioneer ? 0 : s.commission)) / 100, 0, stated === undefined);

  add('itbi', (s.itbi ?? itbiRate(listing.city).rate) / 100, 0, s.itbi !== null || !itbiRate(listing.city).verified);
  add('registry', s.registry / 100, 0, true);

  // IPTU and condominium arrears. Each one without a stated amount takes half of the reserve.
  // The reserve is a share of the current minimum bid, a fixed amount, so the maximum bid can be checked by hand.
  const debts = listing.debts ?? {};
  let debtFixed = 0;
  let debtAssumed = false;
  let debtRisk = false;
  for (const k of condoApplies ? (['iptu', 'condo'] as const) : (['iptu'] as const)) {
    const payer = debts[k];
    if (payer === 'vendedor') continue;
    debtRisk = true;
    let amount = debts[`${k}_amount`];
    // Caixa's partial rule for condominium fees: the buyer pays at most 10% of the appraisal.
    if (amount !== undefined && k === 'condo' && payer === 'parcial' && listing.appraisal && /caixa/i.test(listing.seller ?? ''))
      amount = Math.min(amount, listing.appraisal / 10);
    if (amount !== undefined) {
      debtFixed += amount * share;
      debtAssumed ||= payer !== 'comprador';
    } else {
      debtFixed += (bid * s.unknownDebts) / 200;
      debtAssumed = true;
    }
  }
  add('debts', 0, debtFixed, debtAssumed);

  const renovation = HAS_BUILDING.includes(kind) ? s.renovationPerM2 * area.m2 * share : 0;
  add('renovation', 0, renovation, true);

  const iptu = (marketValue * s.annualIptu) / 100 / 12;
  const condo = condoApplies && kind !== 'garagem' ? s.condoPerM2Month * area.m2 * share : 0;
  const holding = (iptu + condo) * holdMonths;
  add('holding', 0, holding, true);

  const selling = (marketValue * s.sellingCost) / 100;
  add('selling', 0, selling, true);

  const costs: CostLine[] = lines.map((c) => ({ key: c.key, amount: c.rate * bid + c.fixed, assumed: c.assumed }));
  const totalCost = costs.reduce((sum, c) => sum + c.amount, 0);
  const profit = marketValue - totalCost;
  // Cash put in: everything but the selling cost, which comes out of the sale.
  const invested = totalCost - selling;
  const ratio = profit / invested;
  const returnMonthPct = ratio <= -1 ? -100 : (Math.pow(1 + ratio, 1 / holdMonths) - 1) * 100;

  const flags = new Set(listing.flags ?? []);
  const redFlags: string[] = [];
  if (!listing.occupancy) redFlags.push(RED_FLAGS.occupancyUnknown);
  if (occupied) redFlags.push(RED_FLAGS.occupied);
  if (debtRisk) redFlags.push(RED_FLAGS.debts);
  if (flags.has('acao_judicial')) redFlags.push(RED_FLAGS.dispute);
  if (share < 1 || flags.has('fracao')) redFlags.push(RED_FLAGS.share);
  if (flags.has('uso_e_posse') || flags.has('direitos')) redFlags.push(RED_FLAGS.rights);
  if (flags.has('area_divergente')) redFlags.push(RED_FLAGS.areaMismatch);
  if (flags.has('preco_divergente')) redFlags.push(RED_FLAGS.priceMismatch);

  // maximum bid = (saleNet / (1 + h)^X − fixed costs) / (1 + commission + ITBI + registry).
  // It comes from the market value, so it is only as good as it is: a low confidence value gives a low confidence bid.
  const hurdleMonthPct = s.hurdleMonth + redFlags.length * s.flagPremiumMonth;
  // Rounded the way the page prints them (factor to 4 decimals, money to whole reais), so that
  // anyone can redo the sum on a calculator and reach the same number.
  const factor = Math.round(Math.pow(1 + hurdleMonthPct / 100, holdMonths) * 1e4) / 1e4;
  const saleNet = Math.round(marketValue) - Math.round(selling);
  const line = (key: CostLine['key']) => lines.find((c) => c.key === key)!;
  const fixedCosts = Math.round(debtFixed) + Math.round(renovation) + Math.round(holding);
  const divisor = 1 + line('commission').rate + line('itbi').rate + line('registry').rate;
  const presentValue = Math.round(saleNet / factor);
  const maxBid = Math.max(0, Math.round((presentValue - fixedCosts) / divisor));

  const maxBidParts: MaxBidParts = {
    sellingPct: s.sellingCost,
    saleNet,
    months: holdMonths,
    baseMonths,
    evictionMonths,
    baseHurdleMonthPct: s.hurdleMonth,
    flagCount: redFlags.length,
    premiumMonthPct: s.flagPremiumMonth,
    hurdleMonthPct,
    factor,
    presentValue,
    debts: Math.round(debtFixed),
    renovation: Math.round(renovation),
    holding: Math.round(holding),
    fixedCosts,
    commissionPct: line('commission').rate * 100,
    itbiPct: line('itbi').rate * 100,
    registryPct: line('registry').rate * 100,
    divisor,
    assumed: {
      sale: true,
      months: true,
      hurdle: true,
      debts: debtAssumed,
      renovation: line('renovation').assumed,
      holding: true,
      commission: line('commission').assumed,
      itbi: line('itbi').assumed,
      registry: true,
    },
  };

  return {
    marketValue,
    costs,
    totalCost,
    profit,
    returnPct: ratio * 100,
    returnMonthPct,
    holdMonths,
    hurdlePct: (factor - 1) * 100,
    excessMonthPct: returnMonthPct - hurdleMonthPct,
    maxBid,
    maxBidParts,
    room: maxBid - bid,
    redFlags,
    ...judge(listing, area, reference, ratio),
  };
}

// From this (p75 − p25) / median on, the backtest's error is about twice the typical one (docs/market.md).
export const WIDE_SPREAD = 0.5;

// With no appraisal to check it, a narrow figure this many times the neighbourhood's median is not trusted.
export const FAR_ABOVE_HOOD = 1.5;

const reais = (v: number) => `R$ ${Math.round(v).toLocaleString('pt-BR')}`;

const COMPARABLES: Partial<Record<NonNullable<Listing['market']>['level'], string>> = {
  predio: 'no prédio',
  rua: 'na rua',
  faixa: 'no bairro e de tamanho parecido',
};

function judge(l: Listing, area: { m2: number; exact: boolean }, reference: number, ratio: number) {
  // Set by market.py: `area` is the typical size in the reference sample (absent for some sources), `units` how
  // many lots share this street number (only when there are many).
  const m = l.market! as NonNullable<Listing['market']> & { area?: number; units?: number };
  const low: string[] = [];
  const mid: string[] = [];
  const flags = new Set(l.flags ?? []);
  // A street or size-band figure is one of the neighbourhood, only narrower. It is published from 8 sales on, and
  // the backtest's error does not fall with more of them, so the thresholds on the count do not apply to it.
  const narrow = m.level === 'predio' || m.level === 'rua' || m.level === 'faixa';
  const local = narrow || m.level === 'bairro';
  const median = m.level === 'rua' ? 'a mediana da rua' : 'a mediana do bairro';

  if (flags.has('uso_e_posse') || flags.has('direitos'))
    low.push('Vende-se posse ou direitos, não a propriedade: o preço de imóveis comuns não vale para isto.');
  if ((l.share ?? 100) < 100 || flags.has('fracao'))
    low.push('Só uma fração do imóvel está à venda: fração vale menos que a parte proporcional.');
  if (ratio > 2) low.push('Retorno acima de 200%: quase sempre é dado errado. Confira a área e o preço.');

  if (m.units)
    (m.units >= 10 ? low : mid).push(
      m.level === 'predio'
        ? `${m.units} imóveis à venda no mesmo endereço: tantos de uma vez podem não alcançar o preço das vendas anteriores.`
        : `${m.units} imóveis à venda no mesmo endereço: ${median} pode não representar este prédio.`,
    );

  let capped = '';
  if (!l.appraisal) {
    (local ? mid : low).push('Sem avaliação para conferir o valor estimado.');
    const times = m.ppm2_hood ? m.ppm2 / m.ppm2_hood : 0;
    if (times > FAR_ABOVE_HOOD)
      low.push(
        `Sem avaliação, e o preço de referência é ${times.toLocaleString('pt-BR', { maximumFractionDigits: 1 })} vezes a mediana do bairro.`,
      );
  } else {
    const times = reference / l.appraisal;
    const shown = times.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
    if (times > APPRAISAL_CAP)
      capped =
        `Pela mediana valeria ${reais(reference)}, ${shown} vezes a avaliação. ` +
        `A conta usa no máximo 1,2 vez a avaliação: ${reais(APPRAISAL_CAP * l.appraisal)}.`;
    if (times > 1.6) low.push(capped);
    else if (times > 1.3) mid.push(capped);
    else if (times < 1 / 3) low.push('A mediana dá menos de um terço da avaliação: confira os dados.');
    else if (times < 0.7) mid.push(`A mediana fica bem abaixo da avaliação (${shown} vez).`);
  }

  if (m.area && (area.m2 > 2 * m.area || area.m2 < m.area / 2))
    low.push(`Área de ${Math.round(area.m2)} m², muito diferente da típica da amostra (${m.area} m²).`);
  if (flags.has('area_divergente')) low.push('As fontes divergem sobre a área.');

  if (!area.exact) {
    if (l.kind === 'apartamento' || l.kind === 'comercial')
      low.push('Área privativa não informada: a conta usa a área total, que inclui partes comuns.');
    else mid.push('Área privativa não informada: a conta usa a área total.');
  }

  if (l.kind === 'terreno' && !local) low.push('Terreno avaliado pela mediana da cidade inteira.');
  else if (m.level === 'regiao') low.push('Preço de referência de uma região ampla, não do bairro.');
  else if (m.level === 'cidade') mid.push('Preço de referência da cidade inteira, não do bairro.');

  if (l.kind === 'terreno') mid.push('Preço de terreno varia muito de um lote para outro.');
  if (l.kind === 'comercial') mid.push('Preço de salas e lojas varia muito conforme o ponto.');

  // Measured on registered sales only.
  if (m.basis === 'transaction' && m.p25 && m.p75 && (m.p75 - m.p25) / m.ppm2 > WIDE_SPREAD)
    mid.push(`Preços muito diferentes entre si: metade das vendas vai de ${reais(m.p25)} a ${reais(m.p75)} por m².`);

  if (m.dominated) mid.push('Um só prédio tem mais da metade das vendas usadas na referência.');

  if (m.n === undefined) mid.push('A fonte não informa quantos imóveis entraram na média.');
  else if (narrow) {
    // Enough by construction.
  } else if (m.n < 10) low.push(`Só ${m.n} imóveis comparáveis.`);
  else if (m.n < 30) mid.push(`Poucos imóveis comparáveis (${m.n}).`);

  const confidence: Confidence = low.length ? 'baixa' : mid.length ? 'media' : 'alta';
  const confidenceReasons =
    confidence === 'alta'
      ? [`${m.n} imóveis comparáveis do mesmo tipo ${COMPARABLES[m.level] ?? 'no bairro'}, área conhecida e valor compatível com a avaliação.`]
      : [...low, ...mid];
  // A capped value is always said, even when the gap is too small to lower the confidence.
  if (capped && !confidenceReasons.includes(capped)) confidenceReasons.push(capped);
  return { confidence, confidenceReasons };
}
