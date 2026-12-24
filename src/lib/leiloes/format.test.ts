import test from 'node:test';
import assert from 'node:assert/strict';
import { day, discount, isOver, mainArea, nowSaoPaulo, safeUrl, timing } from './format.ts';
import type { Listing } from './types';

const base: Listing = { id: 'a', kind: 'apartamento', sources: [] };

test('now is São Paulo time', () => {
  assert.equal(nowSaoPaulo(new Date('2026-12-23T02:30:00Z')), '2026-12-22 23:30');
});

test('a date without time lasts the whole day', () => {
  assert.equal(isOver('2026-12-23', '2026-12-23 23:59'), false);
  assert.equal(isOver('2026-12-22', '2026-12-23 00:00'), true);
  assert.equal(isOver('2026-12-23 11:00', '2026-12-23 11:01'), true);
});

test('dates and links', () => {
  assert.equal(day('2027-01-07 11:00', 'pt'), '07/01/2027 às 11h');
  assert.equal(day(undefined, 'pt'), '');
  assert.equal(day('amanhã', 'pt'), '');
  assert.equal(safeUrl('javascript:alert(1)'), undefined);
  assert.equal(safeUrl('https://a.b/c'), 'https://a.b/c');
});

test('area and discount never invent a zero', () => {
  assert.equal(mainArea(base), undefined);
  assert.equal(mainArea({ ...base, kind: 'terreno', area_land: 300, area_total: 10 }), 300);
  assert.equal(discount(base), undefined);
  assert.equal(discount({ ...base, price: 50, appraisal: 100 }), 50);
  assert.equal(discount({ ...base, price: 150, appraisal: 100 }), 0);
});

test('a stale file moves finished rounds on, and finished auctions out', () => {
  const l: Listing = { ...base, price: 80, price_round: 1, rounds: [{ n: 1, date: '2026-12-01', min: 80 }, { n: 2, date: '2027-01-10', min: 90 }] };
  const t = timing(l, '2026-12-23 10:00');
  assert.equal(t.listing.price, 90);
  assert.equal(t.listing.price_round, 2);
  assert.equal(t.next, '2027-01-10');
  assert.equal(t.past, false);
  assert.equal(timing(l, '2027-02-01 00:00').past, true);
  assert.equal(timing({ ...base, price: 10, sale: 'venda_direta' }, '2027-02-01 00:00').past, false);
});
