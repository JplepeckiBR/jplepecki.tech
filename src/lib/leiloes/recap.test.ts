import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULTS, estimate } from './estimate.ts';
import { toItem, type Context, type Item } from './filter.ts';
import { dayLong, dayShort, daysAfter, short } from './format.ts';
import { recap, recapText, type ChangesFile } from './recap.ts';
import { verdict, verdictText } from './verdict.ts';
import type { Listing } from './types';

const NOW = '2027-01-10 08:00';
const make = (id: string, over: Partial<Listing> = {}): Item => toItem({
  id, kind: 'apartamento', sources: [], city: 'Rio de Janeiro', neighbourhood: 'Leblon', area_private: 100, price: 600_000, sale: 'leilao',
  occupancy: 'livre', debts: { iptu: 'vendedor', condo: 'vendedor' }, first_seen: '2026-12-23',
  rounds: [{ n: 1, date: '2027-03-01 11:00', min: 600_000 }],
  market: { ppm2: 20_000, n: 50, level: 'predio', source: 'x', ref: '2026-10', basis: 'transaction', err: 11, err80: 25 }, ...over,
}, NOW);
const ctx: Context = { estimate: (i) => estimate(i.listing, DEFAULTS), isSaved: () => false };

test('one verdict: fits, close, above, or nothing to say', () => {
  const at = (price: number, over: Partial<Listing> = {}) => { const l = make('a', { price, rounds: undefined, ...over }).listing; return verdict(l, estimate(l, DEFAULTS)); };
  const max = estimate(make('a').listing, DEFAULTS)!.maxBid;
  assert.equal(at(max - 50_000).mark, 'room');
  assert.equal(at(max * 1.05).mark, 'near');
  assert.equal(at(max * 1.3).mark, 'over');
  assert.equal(at(100, { market: undefined }).mark, 'none');
  const weak = at(max / 2, { flags: ['area_divergente'] });
  assert.equal(weak.weak, true);
  assert.match(verdictText(weak, 'pt'), /^folga R\$ \d+ mil \(incerto\)$/);
});

test('short money never says 1.000 mil', () => {
  assert.deepEqual([2_000_000, 640_400, 999_600, 9_800, 1_250_000].map((v) => short(v, 'pt').replace(/\s/g, ' ')),
    ['R$ 2,0 mi', 'R$ 640 mil', 'R$ 1,0 mi', 'R$ 9.800', 'R$ 1,3 mi']);
  assert.equal(short(2_340_000, 'pt', 2), 'R$ 2,34 mi');
});

test('days', () => {
  assert.equal(dayShort('2027-02-23 11:00', 'pt', true), '23 fev, 11h');
  assert.equal(dayShort('2027-02-03 09:30', 'pt', true), '3 fev, 9h30');
  assert.equal(dayShort('2027-02-23', 'en', true), '23 Feb');
  assert.equal(dayShort('?', 'pt'), '');
  assert.equal(daysAfter('2026-12-30', 3), '2027-01-02');
  assert.equal(dayLong('2026-12-23', 'pt'), 'quarta, 23 de dezembro');
});

test('the recap: new, changed, next, best', () => {
  const items = [
    make('old'), make('today', { first_seen: '2027-01-10' }), make('week', { first_seen: '2027-01-05' }),
    make('soon', { rounds: [{ n: 1, date: '2027-01-12 10:00', min: 5_000_000 }], price: 5_000_000 }),
    make('elsewhere', { neighbourhood: 'Bangu', first_seen: '2027-01-10' }),
  ];
  const file: ChangesFile = { since: '2026-12-24', changes: [
    { id: 'old', date: '2027-01-10', kind: 'preco', from: 900_000, to: 600_000 }, { id: 'week', date: '2027-01-04', kind: 'segunda' },
    { id: 'old', date: '2027-01-06', kind: 'rodada' }, { id: 'gone', date: '2027-01-10', kind: 'preco', from: 2, to: 1 }] };
  const ids = (list: Item[] | null) => list!.map((i) => i.listing.id).sort();
  const day = recap(items, file, ctx, '2027-01-10', NOW, 'dia');
  assert.deepEqual(ids(day.fresh), ['today']);
  assert.equal(day.freshAll, 2);
  assert.deepEqual(day.changes.map((c) => [c.item.listing.id, c.change.kind]), [['old', 'preco']]);
  assert.deepEqual(ids(day.next), ['soon']);
  assert.ok(ids(day.best).includes('elsewhere') && !ids(day.best).includes('soon'));
  const week = recap(items, file, ctx, '2027-01-10', NOW, 'semana');
  assert.deepEqual(ids(week.fresh), ['today', 'week']);
  assert.equal(week.changes.length, 2, 'one line a listing, the latest change');
  // The first day of the data has nothing to be compared with.
  assert.equal(recap(items, null, ctx, '2026-12-23', '2026-12-23 09:00', 'dia').fresh, null);

  const text = recapText(day, ctx, 'pt', 'https://x.test/');
  assert.match(text, /^\*Leilões no Rio, resumo de 10 jan\*/);
  assert.match(text, /caiu de R\$\s900 mil para R\$\s600 mil/);
  assert.match(text, /https:\/\/x\.test\/#soon/);
  assert.doesNotMatch(text, /undefined|null|NaN|\{/);
});
