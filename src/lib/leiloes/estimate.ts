// Return estimate for one auction lot. Plain TypeScript, no dependencies, runs in the browser.
// The model is explained, in Portuguese, in apps/leiloes/docs/estimate.md.
import type { CostLine, Confidence, Estimate, Kind, Listing, MaxBidParts, Settings } from './types';
import taxes from './taxes.json' with { type: 'json' };

export const DEFAULTS: Settings = {
  askingDiscount: 10,
  commission: 5,
  itbi: null,
  registry: taxes.registry_pct,
  renovationPerM2: 2000,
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
  elsewhere: 'Outra vara já levou este imóvel a leilão: confira o resultado',
  appeal: 'Há recurso pendente no processo',
  clause: 'A matrícula tem cláusula de inalienabilidade, sem baixa encontrada',
  frozen: 'Há indisponibilidade na matrícula, e a baixa fica por conta de quem compra',
  possession: 'Outra pessoa diz ter a posse do imóvel',
  share: 'Só uma fração do imóvel está à venda',
  partSeized: 'A penhora atinge só uma parte: confira o que está à venda',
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

/** The renovation levels offered in Ajustes, in R$ per m². Given by the buyer the page is made for (24 Dec 2026). */
export const RENOVATIONS = [1000, 2000, 3000] as const;
export const renovationLevel = (perM2: number) => RENOVATIONS.find((v) => v === perM2) ?? null;

/** The slider of the holding period. Anything else is pulled back into it. */
export const HOLD_RANGE = [6, 60] as const;
const months = (v: number, fallback: number, min: number, max: number) =>
  Number.isFinite(v) ? Math.min(max, Math.max(min, v)) : fallback;

/** Whether condominium fees apply. */
export const paysCondo = (l: Listing) =>
  l.kind === 'apartamento' || l.kind === 'comercial' || l.kind === 'garagem' || !!l.condo;

const HAS_BUILDING: Kind[] = ['apartamento', 'casa', 'comercial', 'outro'];

/**
 * The seller's or court's appraisal looked at the property itself; the price model looked at registered sales.
 * The value is a weighted (geometric) mean of the two. Caixa's appraisals alone missed by less than the mean in the
 * one test there was, but on mass housing; no other appraiser could be tested well, so an appraisal gets half at most.
 * Weights, limits and errors were measured: apps/leiloes/docs/market-value.md.
 */
export const APPRAISAL_WEIGHT = { ownBuilding: 0.3, other: 0.5 };
/** How far apart the two are, |ln(sales ÷ appraisal)|: agreeing, apart, far apart, and past any use. */
const GAP = { agree: 0.35, apart: 0.5, conflict: 0.8 };
/** Median error, in %, up to which the confidence is high, medium and low. Above the last there is no estimate. */
export const ERROR_LIMITS = { alta: 13, media: 22, baixa: 35 };

/** Data published before the errors were measured. */
const OLD_ERRORS: Record<NonNullable<Listing['market']>['level'], [number, number]> = {
  predio: [13, 27], rua: [19, 37], faixa: [23, 43], bairro: [26, 54], cidade: [30, 50], regiao: [40, 60],
};

export interface Valuation {
  value: number;
  /** What the sales alone say, asking discount and share included. */
  reference: number;
  /** 0 when the listing states no appraisal. */
  appraisalWeight: number;
  gap: number;
  /** Median error, and the error 4 in 5 stay within, in %. */
  err: number;
  err80: number;
}

/** What the property is worth, or why nobody should be told a number. */
export function valuation(l: Listing, s: Settings): Valuation | 'area' | 'market' | 'conflict' | 'weak' {
  const area = areaUsed(l);
  const m = l.market;
  if (!area) return 'area';
  if (!m?.ppm2) return 'market';
  const discount = m.basis === 'transaction' ? 0 : s.askingDiscount / 100;
  const reference = m.ppm2 * area.m2 * (1 - discount) * ((l.share ?? 100) / 100);
  const [usual, usual80] = OLD_ERRORS[m.level] ?? OLD_ERRORS.regiao;
  let err = m.err ?? usual;
  let err80 = m.err80 ?? usual80;
  let value = reference;
  let appraisalWeight = 0;
  let gap = 0;
  if (l.appraisal) {
    gap = Math.abs(Math.log(reference / l.appraisal));
    if (gap > GAP.conflict) return 'conflict';
    const own = m.level === 'predio';
    appraisalWeight = own ? APPRAISAL_WEIGHT.ownBuilding : APPRAISAL_WEIGHT.other;
    value = Math.exp((1 - appraisalWeight) * Math.log(reference) + appraisalWeight * Math.log(l.appraisal));
    if (gap <= GAP.agree) {
      if (!own) [err, err80] = [err * 0.86, err80 * 0.75];
    } else if (gap <= GAP.apart) [err, err80] = [Math.max(err, 26), Math.max(err80, 40)];
    else [err, err80] = [Math.max(err, 30), Math.max(err80, 45)];
  }
  if (err > ERROR_LIMITS.baixa) return 'weak';
  return { value, reference, appraisalWeight, gap, err: Math.round(err), err80: Math.round(err80) };
}

/** Why a listing has no estimate, or null when it has one. */
export function noEstimate(l: Listing, s: Settings): 'price' | 'area' | 'market' | 'conflict' | 'weak' | null {
  const v = valuation(l, s);
  if (typeof v === 'string') return v;
  return l.price && l.price > 0 ? null : 'price';
}

// Caixa's online and direct sales have no auctioneer; its licitação aberta charges 5% like an auction.
const NO_AUCTIONEER = ['venda_online', 'venda_direta'];

export function estimate(listing: Listing, settings: Settings): Estimate | null {
  const est = work(listing, settings);
  // Most listings do not say whether anyone lives there, and an occupied one is worth much less to a buyer.
  if (est && !listing.occupancy && est.room >= 0) est.maxBidOccupied = work({ ...listing, occupancy: 'ocupado' }, settings)?.maxBid;
  return est;
}

function work(listing: Listing, settings: Settings): Estimate | null {
  const s = settings;
  const { price: bid, kind } = listing;
  const area = areaUsed(listing);
  const valued = valuation(listing, s);
  if (typeof valued === 'string' || !bid || bid <= 0 || !area) return null;

  const share = (listing.share ?? 100) / 100;
  const marketValue = valued.value;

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
  if (flags.has('outro_leilao')) redFlags.push(RED_FLAGS.elsewhere);
  if (flags.has('recurso_pendente')) redFlags.push(RED_FLAGS.appeal);
  if (flags.has('inalienabilidade')) redFlags.push(RED_FLAGS.clause);
  if (flags.has('indisponibilidade')) redFlags.push(RED_FLAGS.frozen);
  if (flags.has('posse_disputada')) redFlags.push(RED_FLAGS.possession);
  if (share < 1 || flags.has('fracao')) redFlags.push(RED_FLAGS.share);
  // Not a partial sale: with several owners the whole property may be sold over one owner's share. The value is not scaled.
  if (flags.has('penhora_parcial')) redFlags.push(RED_FLAGS.partSeized);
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
    valuation: {
      ...valued,
      // An error of e% is measured on the price paid, so the price paid is between these two.
      low: marketValue / (1 + valued.err80 / 100),
      high: marketValue / (1 - valued.err80 / 100),
    },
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
    ...judge(listing, area, valued, ratio),
  };
}

const reais = (v: number) => `R$ ${Math.round(v).toLocaleString('pt-BR')}`;
const RANK: Confidence[] = ['baixa', 'media', 'alta'];

/** Every text here has its English in i18n.ts (REASONS). */
function judge(l: Listing, area: { m2: number; exact: boolean }, v: Valuation, ratio: number) {
  const m = l.market!;
  const flags = new Set(l.flags ?? []);
  let confidence: Confidence = v.err <= ERROR_LIMITS.alta ? 'alta' : v.err <= ERROR_LIMITS.media ? 'media' : 'baixa';
  const why: string[] = [];
  /** Something the measured error does not see: it can only lower the label. */
  const cap = (most: Confidence, text: string) => {
    if (RANK.indexOf(most) < RANK.indexOf(confidence)) confidence = most;
    why.push(text);
  };

  if (flags.has('uso_e_posse') || flags.has('direitos'))
    cap('baixa', 'Vende-se posse ou direitos, não a propriedade: o preço de imóveis comuns não vale para isto.');
  if ((l.share ?? 100) < 100 || flags.has('fracao'))
    cap('baixa', 'Só uma fração do imóvel está à venda: fração vale menos que a parte proporcional.');
  if (ratio > 2) cap('baixa', 'Retorno acima de 200%: quase sempre é dado errado. Confira a área e o preço.');
  if (flags.has('area_divergente')) cap('baixa', 'As fontes divergem sobre a área.');
  if (m.units)
    cap(m.units >= 10 && m.level !== 'predio' ? 'baixa' : 'media',
      `${m.units} imóveis à venda no mesmo endereço: tantos de uma vez podem não alcançar o preço das vendas anteriores.`);
  if (m.area && (area.m2 > 4 * m.area || area.m2 < m.area / 4))
    cap('baixa', `Área de ${Math.round(area.m2)} m², muito diferente da típica do bairro (${m.area} m²).`);
  // In the capital the registry's area and the advertised one are the same number for the same flat (docs/market-value.md).
  if (!area.exact && l.city !== 'Rio de Janeiro') cap('media', 'Área privativa não informada: a conta usa a área total.');

  const measured = m.basis === 'transaction';
  why.push(measured
    ? `Em testes com vendas reais, metade das estimativas como esta errou até ${v.err}%, e 4 em cada 5, até ${v.err80}%.`
    : `Aqui não há registro público de vendas para testar. Pela comparação com avaliações de bancos, conte com erro de ${v.err}% ou mais.`);
  if (m.n !== undefined)
    why.push(m.level === 'predio' ? `Vendas registradas neste prédio: ${m.n}.`
      : m.level === 'rua' ? `Nenhum preço deste prédio; vendas registradas na rua: ${m.n}.`
        : m.level === 'cidade' || m.level === 'regiao' ? `Sem preço do bairro; imóveis na amostra da cidade: ${m.n}.`
          : `Poucas vendas nesta rua ou nenhuma; imóveis na amostra do bairro: ${m.n}.`);
  if (!l.appraisal) why.push('Sem avaliação para conferir o valor estimado.');
  else {
    const text = `${measured ? 'As vendas' : 'Os anúncios'} apontam ${reais(v.reference)} e a avaliação diz ${reais(l.appraisal)}`;
    why.push(v.gap > GAP.agree ? `${text}: estão longe uma da outra, e por isso a confiança cai.` : `${text}: o valor usado fica entre as duas.`);
  }
  return { confidence, confidenceReasons: why };
}
