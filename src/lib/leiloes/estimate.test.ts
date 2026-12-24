import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULTS, estimate, itbiRate, noEstimate, RED_FLAGS } from './estimate.ts';
import type { Listing } from './types';

const base: Listing = {
  id: 'x',
  kind: 'apartamento',
  sources: [],
  city: 'Rio de Janeiro',
  neighbourhood: 'Botafogo',
  area_private: 80,
  price: 500_000,
  sale: 'leilao',
  occupancy: 'livre',
  debts: { iptu: 'vendedor', condo: 'vendedor' },
  market: { ppm2: 12_000, n: 100, level: 'bairro', source: 'teste', ref: '2026-11', basis: 'asking', err: 12, err80: 26 },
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
  assert.equal(cost(e, 'renovation'), 160_000);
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

const priced = (extra: object) => ({ market: { ...base.market!, ...extra } });

test('confidence is the measured error', () => {
  const at = (err: number) => run(priced({ err, err80: 2 * err })).confidence;
  assert.deepEqual([13, 14, 22, 23, 35].map(at), ['alta', 'media', 'media', 'baixa', 'baixa']);
  assert.equal(estimate({ ...base, ...priced({ err: 36, err80: 60 }) }, DEFAULTS), null);
  assert.equal(noEstimate({ ...base, ...priced({ err: 36, err80: 60 }) }, DEFAULTS), 'weak');
  // Files published before the errors existed still work, and never read as high.
  for (const level of ['predio', 'rua', 'faixa', 'bairro', 'cidade'] as const)
    assert.ok(run(priced({ level, err: undefined, err80: undefined })).marketValue > 0);
  const wild = run({ price: 50_000 });
  assert.equal(wild.confidence, 'baixa');
  assert.match(wild.confidenceReasons[0], /200%/);
});

test('rights, possession or a share are never more than low confidence', () => {
  for (const over of [{ flags: ['direitos' as const] }, { flags: ['uso_e_posse' as const] }, { flags: ['fracao' as const] }, { share: 50 }])
    assert.equal(run(over).confidence, 'baixa');
});

test('the appraisal and the sales meet in between, by weight', () => {
  const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1, `${a} != ${b}`);
  // The reference says 864 000.
  near(run({ appraisal: 1_000_000 }).marketValue, Math.sqrt(864_000 * 1_000_000));
  near(run({ appraisal: 1_000_000, ...priced({ level: 'predio' }) }).marketValue, 864_000 ** 0.7 * 1_000_000 ** 0.3);
  assert.equal(run().valuation.appraisalWeight, 0);
  const { valuation: v, marketValue } = run({ appraisal: 1_000_000 });
  assert.ok(v.low < marketValue && marketValue < v.high);
});

test('an appraisal that agrees narrows the error, one far away widens it, a contradiction gives no number', () => {
  const at = (times: number, err = 23) => estimate({ ...base, appraisal: 864_000 / times, ...priced({ err, err80: 43 }) }, DEFAULTS);
  assert.equal(at(1)!.valuation.err, 20);
  assert.equal(at(1)!.confidence, 'media');
  assert.equal(at(1.5, 12)!.confidence, 'baixa');
  assert.equal(at(1.5, 12)!.valuation.err, 26);
  assert.equal(at(1.9, 12)!.valuation.err, 30);
  assert.equal(at(2.5), null);
  assert.equal(noEstimate({ ...base, appraisal: 100_000 }, DEFAULTS), 'conflict');
  // With the building's own sales, agreement was not tested, so it is not claimed.
  assert.equal(run({ appraisal: 864_000, ...priced({ level: 'predio' }) }).valuation.err, 12);
});

test('what the measured error does not see only lowers the label', () => {
  assert.equal(run(priced({ area: 21 })).confidence, 'alta');
  assert.equal(run(priced({ area: 19 })).confidence, 'baixa');
  assert.equal(run(priced({ units: 19 })).confidence, 'baixa');
  assert.equal(run(priced({ units: 19, level: 'predio' })).confidence, 'media');
  assert.equal(run(priced({ units: 5 })).confidence, 'media');
  assert.equal(run({ area_private: undefined, area_total: 80 }).confidence, 'alta');
  assert.equal(run({ area_private: undefined, area_total: 80, city: 'Niterói' }).confidence, 'media');
  assert.equal(run({ flags: ['area_divergente'] }).confidence, 'baixa');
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
  assert.equal(cost(run({ seller: 'Caixa', appraisal: 900_000, debts }), 'debts'), 90_000);
});

test('a partial seizure lowers the maximum bid but not the value: the whole property may be on sale', () => {
  const [plain, part] = [run({}), run({ flags: ['penhora_parcial'] })];
  assert.equal(part.marketValue, plain.marketValue);
  assert.equal(part.confidence, plain.confidence);
  assert.ok(part.maxBid! < plain.maxBid!);
  assert.ok(part.redFlags.includes(RED_FLAGS.partSeized) && !part.redFlags.includes(RED_FLAGS.share));
});

test('a minimum the seller may refuse is information: the maximum bid stays', () => {
  const flagged = run({ flags: ['sujeito_aprovacao'], price_suggested: 2 * base.price! });
  assert.equal(flagged.maxBid, run().maxBid);
  assert.deepEqual(flagged.redFlags, run().redFlags);
});
