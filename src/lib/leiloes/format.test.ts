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

test('a direct sale in phases is judged by the phase on now, not by the cheaper one to come', () => {
  const sale: Listing = { ...base, sale: 'venda_direta', price: 490, price_round: 2, rounds: [
    { n: 1, start: '2027-01-02', date: '2027-01-07 08:00', min: 980 }, { n: 2, date: '2027-02-07 08:00', min: 490 }] };
  const at = (now: string, l = sale) => { const { listing, next, past, phase } = timing(l, now); return { price: listing.price, round: listing.price_round, next, past, phase }; };
  const later = { n: 2, min: 490, from: '2027-01-07 08:00' };
  assert.deepEqual(at('2026-12-24 10:00'), { price: 980, round: 1, next: '2027-01-02', past: false, phase: { n: 1, opens: '2027-01-02', until: '2027-01-07 08:00', later } });
  assert.deepEqual(at('2027-01-02 00:01'), { price: 980, round: 1, next: '2027-01-07 08:00', past: false, phase: { n: 1, opens: undefined, until: '2027-01-07 08:00', later } });
  assert.deepEqual(at('2027-01-07 08:01'), { price: 490, round: 2, next: '2027-02-07 08:00', past: false, phase: { n: 2, opens: undefined, until: '2027-02-07 08:00', later: undefined } });
  assert.equal(at('2027-03-01 00:00').phase, undefined);
  // An auction still shows its cheaper date.
  assert.equal(at('2027-01-03 00:00', { ...sale, sale: 'leilao' }).price, 490);
});

test('phases: whole-day ends, equal prices, no dates', () => {
  const phase = (...rounds: NonNullable<Listing['rounds']>) => timing({ ...base, sale: 'venda_direta', rounds }, '2027-01-03 10:00').phase;
  assert.equal(phase({ n: 1, date: '2027-01-07', min: 9 }, { n: 2, min: 5 })!.later!.from, '2027-01-08');
  assert.equal(phase({ n: 1, date: '2027-01-07 23:59', min: 9 }, { n: 2, min: 5 })!.later!.from, '2027-01-08');
  assert.equal(phase({ n: 1, date: '2027-01-07', min: 9 }, { n: 2, start: '2027-01-10', min: 5 })!.later!.from, '2027-01-10');
  assert.equal(phase({ n: 1, min: 9 }, { n: 2, min: 5 })!.later!.from, undefined);
  assert.deepEqual(phase({ n: 1, date: '2027-01-07', min: 9 }, { n: 2, date: '2027-02-07', min: 9 }), { n: 1, opens: undefined, until: '2027-02-07', later: undefined });
  assert.equal(phase({ n: 1, date: '2027-01-07', min: 9 }), undefined);
});
