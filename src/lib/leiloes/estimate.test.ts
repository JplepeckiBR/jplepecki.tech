import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULTS, estimate, itbiRate, RED_FLAGS } from './estimate.ts';
import type { Listing } from './types';

const base: Listing = {
  id: 'x',
  kind: 'apartamento',
  sources: [],
  city: 'Rio de Janeiro',
  neighbourhood: 'Botafogo',
  area_private: 80,
  price: 500_000,
  appraisal: 900_000,
  sale: 'leilao',
  occupancy: 'livre',
  debts: { iptu: 'vendedor', condo: 'vendedor' },
  market: { ppm2: 12_000, n: 100, level: 'bairro', source: 'teste', ref: '2026-11', basis: 'asking' },
};
const run = (over: Partial<Listing> = {}, s = DEFAULTS) => estimate({ ...base, ...over }, s)!;
const cost = (e: ReturnType<typeof run>, key: string) => e.costs.find((c) => c.key === key)!.amount;

test('market value and costs', () => {
  const e = run();
  assert.equal(e.marketValue, 12_000 * 80 * 0.9);
  assert.equal(cost(e, 'commission'), 25_000);
  assert.equal(cost(e, 'itbi'), 500_000 * (itbiRate('Rio de Janeiro').rate / 100));
  assert.equal(cost(e, 'registry'), 5_000);
  assert.equal(cost(e, 'debts'), 0);
  assert.equal(cost(e, 'renovation'), 96_000);
  assert.equal(cost(e, 'holding'), 24 * ((864_000 * 0.005) / 12 + 12 * 80));
  assert.equal(cost(e, 'selling'), 864_000 * 0.06);
  assert.equal(e.profit, e.marketValue - e.totalCost);
  assert.equal(e.returnPct, (e.profit / (e.totalCost - cost(e, 'selling'))) * 100);
  assert.ok(Math.abs((1 + e.returnMonthPct / 100) ** 24 - 1 - e.returnPct / 100) < 1e-9);
  assert.ok(Math.abs(e.hurdlePct - (1.011 ** 24 - 1) * 100) < 0.006);
  assert.equal(e.confidence, 'alta');
  assert.deepEqual(e.redFlags, []);
});

test('at the maximum bid, sale net / total invested equals (1+h)^X', () => {
  for (const over of [
    {},
    { occupancy: 'ocupado' as const, debts: {} },
    { share: 50, debts: { iptu: 'comprador' as const, iptu_amount: 8_000 } },
    { kind: 'casa' as const, occupancy: undefined, debts: undefined },
  ]) {
    const e = run(over);
    const p = e.maxBidParts;
    assert.ok(e.maxBid > 0);
    // Total invested at that bid: the fixed costs stay as they are, the fees follow the bid.
    const invested = e.maxBid * p.divisor + p.fixedCosts;
    assert.ok(Math.abs(p.saleNet / invested - (1 + p.hurdleMonthPct / 100) ** p.months) < 1e-4); // rounded to whole reais
    assert.equal(e.room, e.maxBid - base.price!);
    assert.ok(Number.isInteger(e.maxBid));
  }
  const at = run({ price: run().maxBid });
  assert.ok(Math.abs(at.returnPct - at.hurdlePct) < 0.02);
  assert.ok(Math.abs(at.excessMonthPct) < 1e-3);
  assert.ok(run({ price: run().maxBid + 1000 }).returnPct < at.hurdlePct);
});

test('the parts add up to the maximum bid, line by line, with the printed roundings', () => {
  const e = run({ occupancy: 'ocupado', debts: undefined });
  const p = e.maxBidParts;
  assert.equal(p.saleNet, Math.round(e.marketValue) - Math.round(e.marketValue * 0.06));
  assert.deepEqual([p.baseMonths, p.evictionMonths, p.months], [24, 12, 36]);
  assert.equal(p.flagCount, 2);
  assert.ok(Math.abs(p.hurdleMonthPct - (1.1 + 2 * 0.2)) < 1e-9);
  assert.equal(p.factor, Number(((1 + p.hurdleMonthPct / 100) ** 36).toFixed(4)));
  assert.equal(p.presentValue, Math.round(p.saleNet / p.factor));
  // 5% of the minimum bid: a fixed amount, not a share of the maximum.
  assert.equal(p.debts, 25_000);
  assert.equal(p.fixedCosts, p.debts + p.renovation + p.holding);
  assert.equal(p.divisor, 1 + (p.commissionPct + p.itbiPct + p.registryPct) / 100);
  assert.equal(e.maxBid, Math.round((p.presentValue - p.fixedCosts) / p.divisor));
  assert.equal(e.excessMonthPct, e.returnMonthPct - p.hurdleMonthPct);
  assert.deepEqual([p.assumed.debts, p.assumed.commission, p.assumed.itbi], [true, true, false]);
});

test('an invalid holding period is pulled back into the slider', () => {
  const months = (holdMonths: number) => run({}, { ...DEFAULTS, holdMonths }).holdMonths;
  assert.deepEqual([months(0), months(500), months(NaN), months(36)], [6, 60, 24, 36]);
});

test('no bid beats an impossible hurdle', () => {
  const e = run({}, { ...DEFAULTS, hurdleMonth: 30 });
  assert.equal(e.maxBid, 0);
  assert.equal(e.room, -500_000);
});

test('unknown inputs give no estimate', () => {
  for (const over of [{ market: undefined }, { price: undefined }, { area_private: undefined }])
    assert.equal(estimate({ ...base, ...over }, DEFAULTS), null);
});

test('transaction prices get no asking discount', () => {
  assert.equal(run({ market: { ...base.market!, basis: 'transaction' } }).marketValue, 960_000);
});

test('direct sales have no auctioneer commission unless stated', () => {
  assert.equal(cost(run({ sale: 'venda_online' }), 'commission'), 0);
  assert.equal(cost(run({ sale: 'venda_direta', commission: 5 }), 'commission'), 25_000);
  assert.equal(cost(run({ sale: 'licitacao_aberta' }), 'commission'), 25_000);
});

test('occupied: longer hold, flag and premium', () => {
  const e = run({ occupancy: 'ocupado' });
  assert.equal(e.holdMonths, 36);
  assert.deepEqual(e.redFlags, [RED_FLAGS.occupied]);
  assert.ok(Math.abs(e.hurdlePct - (1.013 ** 36 - 1) * 100) < 0.006);
});

test('debts: stated amount or reserve; houses outside a condo have no condo fee', () => {
  assert.equal(cost(run({ debts: undefined }), 'debts'), 25_000);
  assert.equal(cost(run({ debts: { iptu: 'comprador', iptu_amount: 3_000, condo: 'vendedor' } }), 'debts'), 3_000);
  const house = run({ kind: 'casa', debts: undefined });
  assert.equal(cost(house, 'debts'), 12_500);
  assert.equal(cost(house, 'holding'), 24 * ((864_000 * 0.005) / 12));
});

test('land uses the land area and has no renovation', () => {
  const e = run({ kind: 'terreno', area_private: undefined, area_land: 300, appraisal: undefined });
  assert.equal(e.marketValue, 12_000 * 300 * 0.9);
  assert.equal(cost(e, 'renovation'), 0);
});

test('partial share scales the value and raises a flag', () => {
  const e = run({ share: 50 });
  assert.equal(e.marketValue, 432_000);
  assert.ok(e.redFlags.includes(RED_FLAGS.share));
});

test('confidence drops with weak data', () => {
  const m = base.market!;
  assert.equal(run({ market: { ...m, n: undefined } }).confidence, 'media');
  assert.equal(run({ market: { ...m, level: 'cidade' } }).confidence, 'media');
  assert.equal(run({ market: { ...m, n: 7 } }).confidence, 'baixa');
  assert.equal(run({ kind: 'terreno', area_land: 80 }).confidence, 'media');
  assert.equal(run({ area_private: undefined, area_total: 80 }).confidence, 'baixa');
  const wild = run({ price: 100_000 });
  assert.equal(wild.confidence, 'baixa');
  assert.match(wild.confidenceReasons[0], /200%/);
});

test('rights, possession or a share are never more than low confidence', () => {
  for (const over of [{ flags: ['direitos' as const] }, { flags: ['uso_e_posse' as const] }, { flags: ['fracao' as const] }, { share: 50 }])
    assert.equal(run(over).confidence, 'baixa');
});

test('a value far above the appraisal is capped and lowers confidence', () => {
  // The median says 864 000.
  const at = (times: number) => run({ appraisal: 864_000 / times });
  assert.equal(at(1.15).confidence, 'alta');
  assert.equal(at(1.15).marketValue, 864_000);
  assert.equal(at(1.25).confidence, 'alta');
  assert.ok(Math.abs(at(1.25).marketValue - (1.2 * 864_000) / 1.25) < 1e-6);
  assert.match(at(1.25).confidenceReasons.at(-1)!, /no máximo 1,2 vez/);
  assert.equal(at(1.4).confidence, 'media');
  assert.equal(at(1.7).confidence, 'baixa');
  assert.equal(run({ appraisal: 2_000_000 }).confidence, 'media');
  assert.equal(run({ appraisal: undefined }).confidence, 'media');
  const cityOnly = { ...base.market!, level: 'cidade' as const };
  assert.equal(run({ appraisal: undefined, market: cityOnly }).confidence, 'baixa');
});

test('unusual size, land from a city figure and crowded addresses are low confidence', () => {
  const with_ = (extra: object) => ({ market: { ...base.market!, ...extra } });
  assert.equal(run(with_({ area: 70 })).confidence, 'alta');
  assert.equal(run(with_({ area: 200 })).confidence, 'baixa');
  assert.equal(run(with_({ area: 30 })).confidence, 'baixa');
  assert.equal(run(with_({ units: 19 })).confidence, 'baixa');
  assert.equal(run(with_({ units: 5 })).confidence, 'media');
  assert.equal(run({ kind: 'terreno', area_land: 80, ...with_({ level: 'cidade' }) }).confidence, 'baixa');
});

test('ITBI rate by city; unchecked cities are marked as assumed', () => {
  assert.equal(cost(run({ city: 'Niterói' }), 'itbi'), 10_000);
  const other = run({ city: 'Vassouras' });
  assert.equal(cost(other, 'itbi'), 15_000);
  assert.equal(other.costs.find((c) => c.key === 'itbi')!.assumed, true);
  assert.equal(run().costs.find((c) => c.key === 'itbi')!.assumed, false);
});

test('Caixa caps the condominium debt the buyer pays at 10% of the appraisal', () => {
  const debts = { iptu: 'vendedor' as const, condo: 'parcial' as const, condo_amount: 200_000 };
  assert.equal(cost(run({ seller: 'Caixa', debts }), 'debts'), 90_000);
});

test('a street or size-band figure is at least as good as a neighbourhood one', () => {
  const market = { ppm2: 12_000, n: 9, source: 'teste', ref: '2026-11', basis: 'transaction' as const };
  const at = (level: 'rua' | 'faixa' | 'bairro', extra = {}) =>
    estimate({ ...base, appraisal: 1_000_000, price: 800_000, market: { ...market, level, ...extra } }, DEFAULTS)!;
  assert.equal(at('bairro').confidence, 'baixa'); // 9 comparables
  for (const level of ['rua', 'faixa'] as const) assert.equal(at(level).confidence, 'alta');
  assert.match(at('rua').confidenceReasons[0], /na rua/);
  const wide = at('rua', { p25: 8_000, p75: 15_000 });
  assert.equal(wide.confidence, 'media');
  assert.match(wide.confidenceReasons[0], /Preços muito diferentes/);
  assert.equal(at('rua', { p25: 10_000, p75: 15_000 }).confidence, 'alta');
});

test('a narrow figure far above the neighbourhood needs an appraisal, and a dominated group is never alta', () => {
  const market = { ppm2: 30_000, ppm2_hood: 18_000, n: 20, level: 'rua' as const, source: 'teste', ref: '2026-11', basis: 'transaction' as const };
  const bare = estimate({ ...base, appraisal: undefined, price: 1_500_000, market }, DEFAULTS)!;
  assert.equal(bare.confidence, 'baixa');
  assert.ok(bare.confidenceReasons.some((r) => r.includes('vezes a mediana do bairro')));
  const near = estimate({ ...base, appraisal: undefined, price: 1_500_000, market: { ...market, ppm2_hood: 25_000 } }, DEFAULTS)!;
  assert.equal(near.confidence, 'media');
  const sound = { ...base, appraisal: 2_400_000, price: 1_500_000, market };
  assert.equal(estimate(sound, DEFAULTS)!.confidence, 'alta');
  assert.equal(estimate({ ...sound, market: { ...market, dominated: true } }, DEFAULTS)!.confidence, 'media');
});
