import test from 'node:test';
import assert from 'node:assert/strict';
import { activeCount, applyFilters, filters, fromParams, toItem, toParams, type Context } from './filter.ts';
import type { Estimate, Listing } from './types';

const now = '2026-12-23 10:00';
const listing = (id: string, extra: Partial<Listing>): Listing => ({ id, kind: 'apartamento', sources: [], ...extra });
const items = [
  listing('a', { neighbourhood: 'Recreio dos Bandeirantes', city: 'Rio de Janeiro', price: 600, area_private: 80, occupancy: 'livre' }),
  listing('b', { neighbourhood: 'Leblon', city: 'Rio de Janeiro', price: 900 }),
  listing('c', { neighbourhood: 'Icaraí', city: 'Niterói', area_private: 120, cep: '24220-000', occupancy: 'ocupado' }),
].map((l) => toItem(l, now));

const estimates: Record<string, [number, Estimate['confidence']]> = { a: [40, 'alta'], b: [90, 'baixa'] };
const ctx: Context = {
  estimate: (i) => {
    const e = estimates[i.listing.id];
    return e ? ({ returnPct: e[0], confidence: e[1] } as Estimate) : null;
  },
  isSaved: (i) => i.listing.id === 'b',
};
const ids = (f: Parameters<typeof filters>[0]) => applyFilters(items, filters(f), ctx).matches.map((i) => i.listing.id).sort();

test('neighbourhoods, cities and free text', () => {
  assert.deepEqual(ids({ hoods: ['Recreio'] }), ['a']);
  assert.deepEqual(ids({ hoods: ['Leblon'], cities: ['Niterói'] }), ['b', 'c']);
  assert.deepEqual(ids({ q: '24220' }), ['c']);
  assert.deepEqual(ids({ q: 'niteroi icarai' }), ['c']);
  assert.deepEqual(ids({ saved: true }), ['b']);
});

test('listings without the value are counted, and shown on request', () => {
  const r = applyFilters(items, filters({ areaMin: 50 }), ctx);
  assert.equal(r.matches.length, 2);
  assert.deepEqual(r.missing, { area: 1 });
  assert.deepEqual(ids({ areaMin: 50, show: ['area'] }), ['a', 'b', 'c']);
  assert.deepEqual(applyFilters(items, filters({ priceMax: 700 }), ctx).missing, { preco: 1 });
  assert.deepEqual(applyFilters(items, filters({ occupancy: ['livre'] }), ctx).missing, { ocupacao: 1 });
});

test('return filters leave weak estimates out unless asked', () => {
  const r = applyFilters(items, filters({ returnMin: 30 }), ctx);
  assert.deepEqual(r.matches.map((i) => i.listing.id), ['a']);
  assert.deepEqual(r.missing, { baixa: 1, retorno: 1 });
  assert.deepEqual(ids({ returnMin: 30, includeLow: true }), ['a', 'b']);
});

test('sorting by return puts weak and missing estimates last', () => {
  assert.deepEqual(applyFilters(items, filters({ sort: 'retorno' }), ctx).matches.map((i) => i.listing.id), ['a', 'b', 'c']);
  assert.deepEqual(applyFilters(items, filters({ sort: 'preco_desc' }), ctx).matches.map((i) => i.listing.id), ['b', 'a', 'c']);
});

test('the URL round-trips and ignores junk', () => {
  const f = filters({ hoods: ['Joá', 'Leblon'], priceMin: 1000, saved: true, q: 'rua x', from: '2027-01-01', sort: 'retorno', show: ['area'] });
  assert.deepEqual(fromParams(toParams(f)), f);
  const junk = fromParams(new URLSearchParams('t=nave|casa&pmin=abc&ord=zzz&de=ontem'));
  assert.deepEqual(junk, filters({ kinds: ['casa'] }));
  assert.equal(activeCount(f), 5);
});
