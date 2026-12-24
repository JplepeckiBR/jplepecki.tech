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

test('how it is sold and who sells: OR within, AND between', () => {
  const list = [
    listing('court', { sale: 'leilao', modality: 'judicial' }),
    listing('bank', { sale: 'leilao', modality: 'extrajudicial', seller: 'Banco Bradesco' }),
    listing('caixa', { sale: 'venda_online', modality: 'extrajudicial', seller: 'Caixa' }),
    listing('silent', { sale: 'leilao' }),
  ].map((l) => toItem(l, now));
  const run = (f: Parameters<typeof filters>[0]) => applyFilters(list, filters(f), ctx).matches.map((i) => i.listing.id).sort();
  assert.deepEqual(run({ hows: ['judicial', 'online'] }), ['caixa', 'court']);
  assert.deepEqual(run({ whos: ['banco', 'caixa'] }), ['bank', 'caixa']);
  assert.deepEqual(run({ hows: ['online', 'judicial'], whos: ['caixa'] }), ['caixa']);
});

test('old links with the sale and the modality still work', () => {
  const hows = (query: string) => fromParams(new URLSearchParams(query)).hows;
  assert.deepEqual(hows('v=leilao'), ['judicial', 'extrajudicial', 'desconhecido']);
  assert.deepEqual(hows('v=venda_online|venda_direta|licitacao_aberta'), ['online', 'direta', 'licitacao']);
  assert.deepEqual(hows('m=judicial'), ['judicial']);
  assert.deepEqual(hows('v=leilao&m=judicial'), ['judicial']);
  assert.deepEqual(hows('v=venda_online&m=judicial'), ['online']);
  assert.deepEqual(hows('v=zzz&m=zzz'), []);
  assert.deepEqual(hows('como=online&v=leilao'), ['online']);
});

test('room and margin need a solid estimate', () => {
  const values: Record<string, [number, number, Estimate['confidence']]> = { a: [100, 1000, 'alta'], b: [100, 2000, 'baixa'], c: [-1, 1000, 'media'] };
  const list = ['a', 'b', 'c', 'd'].map((id) => toItem(listing(id, { price: 600 }), now));
  const solid: Context = {
    estimate: (i) => {
      const v = values[i.listing.id];
      return v ? ({ room: v[0], marketValue: v[1], confidence: v[2] } as Estimate) : null;
    },
    isSaved: () => false,
  };
  const run = (f: Parameters<typeof filters>[0]) => {
    const r = applyFilters(list, filters(f), solid);
    return [r.matches.map((i) => i.listing.id).sort(), r.missing] as const;
  };
  assert.deepEqual(run({ room: true }), [['a'], { baixa: 1, retorno: 1 }]);
  assert.deepEqual(run({ marginMin: 40 }), [['a', 'c'], { baixa: 1, retorno: 1 }]);
  assert.deepEqual(run({ marginMin: 50 })[0], []);
  assert.deepEqual(run({ room: true, includeLow: true })[0], ['a', 'b']);
  const f = filters({ hows: ['online'], whos: ['caixa'], room: true, marginMin: 30, sort: 'ajustado' });
  assert.deepEqual(fromParams(toParams(f)), f);
  assert.equal(activeCount(f), 4);
});

test('sorting by return against risk puts weak estimates last', () => {
  const values: Record<string, [number, Estimate['confidence']]> = { a: [0.1, 'alta'], b: [3, 'baixa'], c: [0.5, 'media'] };
  const sorting: Context = {
    estimate: (i) => ({ excessMonthPct: values[i.listing.id][0], returnPct: 0, confidence: values[i.listing.id][1] }) as Estimate,
    isSaved: () => false,
  };
  assert.deepEqual(applyFilters([...items], filters({ sort: 'ajustado' }), sorting).matches.map((i) => i.listing.id), ['c', 'a', 'b']);
});
