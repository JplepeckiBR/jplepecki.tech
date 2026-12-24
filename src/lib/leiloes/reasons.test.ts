import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULTS, estimate } from './estimate.ts';
import { toItem } from './filter.ts';
import { STRINGS } from './i18n.ts';
import { MAX_REASONS, reasonText, reasons } from './reasons.ts';
import type { Listing } from './types';

const base: Listing = {
  id: 'x', kind: 'apartamento', sources: [], city: 'Rio de Janeiro', neighbourhood: 'Botafogo', area_private: 80,
  price: 300_000, appraisal: 900_000, sale: 'venda_online', seller: 'Caixa',
  market: { ppm2: 12_000, n: 100, level: 'bairro', source: 'teste', ref: '2026-11', basis: 'asking', err: 12, err80: 26 },
};
const run = (over: Partial<Listing> = {}, preset: Parameters<typeof reasons>[2] = 'top') => {
  const l = { ...base, ...over };
  return reasons(toItem(l, '2026-12-23 10:00'), estimate(l, DEFAULTS), preset);
};
const keys = (over: Partial<Listing> = {}, preset?: Parameters<typeof reasons>[2]) => run(over, preset).map((r) => r.key);

test('a listing that states nothing gets checks, never praise, for occupancy and debts', () => {
  const list = run();
  assert.deepEqual(list.map((r) => r.key), ['why_room', 'why_margin', 'why_occupancy', 'why_debts', 'why_comps']);
  assert.equal(list.length, MAX_REASONS);
  for (const key of ['why_occupancy', 'why_debts']) assert.equal(list.find((r) => r.key === key)!.tone, 'check');
  assert.equal(list[1].params!.v, 65);
});

test('stated facts are good news', () => {
  const list = run({ occupancy: 'livre', debts: { iptu: 'vendedor', condo: 'vendedor' } }, 'flip');
  assert.deepEqual(list.map((r) => r.key), ['why_margin', 'why_room', 'why_vacant', 'why_noDebts', 'why_caixa']);
  assert.ok(list.every((r) => r.tone === 'good'));
});

test('debts and occupancy the buyer is left with are checks', () => {
  assert.ok(keys({ occupancy: 'ocupado' }).includes('why_occupied'));
  assert.ok(keys({ debts: { iptu: 'vendedor', condo: 'comprador' } }).includes('why_buyerDebts'));
  assert.ok(keys({ debts: { iptu: 'vendedor', condo: 'parcial' } }).includes('why_partDebts'));
  assert.ok(keys({ debts: { iptu: 'vendedor' } }).includes('why_debts'));
  // A house outside a condominium has no condominium fee to ask about.
  assert.ok(keys({ kind: 'casa', debts: { iptu: 'vendedor' } }).includes('why_noDebts'));
});

test('a weak or missing estimate claims nothing about money', () => {
  const weak = keys({ flags: ['direitos'] });
  assert.deepEqual(weak, ['why_confLow', 'why_occupancy', 'why_debts', 'why_caixa']);
  assert.deepEqual(keys({ market: undefined }), ['why_occupancy', 'why_debts', 'why_caixa']);
});

test('chips are short and money is formatted', () => {
  for (const lang of ['pt', 'en'] as const) {
    for (const [key, value] of Object.entries(STRINGS[lang])) {
      if (key.startsWith('why_')) assert.ok(value.replace('{money}', 'R$ 999.999').replace(/\{\w\}/, '999').length <= 30, value);
    }
    assert.match(reasonText(run()[0], lang), /R\$\s?[\d.,]+/);
  }
});
