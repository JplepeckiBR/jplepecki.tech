import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULTS, estimate } from './estimate.ts';
import { toItem, type Context, type Item } from './filter.ts';
import { dayLong, dayShort, daysAfter, short } from './format.ts';
import { changeText, recap, recapText, vacantNote, type ChangesFile } from './recap.ts';
import { atNext, dateOf } from './rounds.ts';
import { doubts, verdict, verdictText } from './verdict.ts';
import type { Listing } from './types';

const NOW = '2027-01-10 08:00';
const ANY = { min: 0, max: 1e9 };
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
  assert.equal(at(max * 0.8).mark, 'room');
  const thin = at(max * 0.95);
  assert.equal(thin.mark, 'tight', 'less than the 11% the value is usually off by');
  assert.match(verdictText(thin, 'pt'), /^folga\scurta: R\$/);
  assert.equal(at(max * 1.05).mark, 'near');
  assert.equal(at(max * 1.3).mark, 'over');
  assert.equal(at(100, { market: undefined }).mark, 'none');
  const weak = at(max / 2, { flags: ['area_divergente'] });
  assert.equal(weak.weak, true);
  assert.match(verdictText(weak, 'pt'), /^incerto: folga R\$\s\d+\smil$/);
});

test('short money never says 1.000 mil', () => {
  assert.deepEqual([2_000_000, 640_400, 999_600, 9_800, 1_250_000].map((v) => short(v, 'pt').replace(/\s/g, ' ')),
    ['R$ 2,0 mi', 'R$ 640 mil', 'R$ 1,0 mi', 'R$ 9,8 mil', 'R$ 1,3 mi']);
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
  const day = recap(items, file, ctx, '2027-01-10', NOW, 'dia', ANY);
  assert.deepEqual(ids(day.fresh), ['today']);
  assert.equal(day.freshAll, 2);
  assert.deepEqual(day.changes.map((c) => [c.item.listing.id, c.change.kind]), [['old', 'preco']]);
  assert.deepEqual(ids(day.next), ['soon']);
  assert.ok(ids(day.best).includes('old') && !ids(day.best).includes('soon') && !ids(day.best).includes('elsewhere'));
  assert.equal(day.statewide, day.best.length + 1, 'one more, in a neighbourhood outside the profile');
  const week = recap(items, file, ctx, '2027-01-10', NOW, 'semana', ANY);
  assert.deepEqual(ids(week.fresh), ['today', 'week']);
  assert.equal(week.changes.length, 2, 'one line a listing, the latest change');
  assert.equal(recap(items, { ...file, since: '2027-01-10' }, ctx, '2027-01-10', NOW, 'semana', ANY).changes.length, 0, 'the day it started');
  // The first day of the data has nothing to be compared with.
  assert.equal(recap(items, null, ctx, '2026-12-23', '2026-12-23 09:00', 'dia', ANY).fresh, null);

  const text = recapText(day, ctx, 'pt', 'https://x.test/');
  assert.match(text, /^\*Leilões no Rio, resumo de 10 jan\*/);
  assert.match(text, /caiu de R\$\s900 mil para R\$\s600 mil/);
  assert.match(text, /https:\/\/x\.test\/#soon/);
  assert.doesNotMatch(text, /undefined|null|NaN|\{/);
});

test('a price always goes with its own date', () => {
  const two = [{ n: 1, date: '2027-01-12 10:00', min: 900_000 }, { n: 2, date: '2027-01-30 10:00', min: 600_000 }];
  const item = make('two', { price_round: 2, rounds: two });
  assert.deepEqual(dateOf(item), { date: '2027-01-30 10:00', round: 2 });
  assert.deepEqual(dateOf(make('two', { rounds: two })), { date: '2027-01-30 10:00', round: 2 }, 'told by the price alone');
  assert.deepEqual(dateOf(make('two', { price_round: 2, rounds: [two[0], { n: 2, min: 600_000 }] })), { round: 2 }, 'no day yet');
  assert.equal(atNext(item).listing.price, 900_000);
  assert.equal(atNext(make('one')).listing.price, 600_000);

  const r = recap([item], null, ctx, '2027-01-10', NOW, 'dia', ANY);
  const text = recapText(r, ctx, 'pt', '').replace(/\u00a0/g, ' ');
  assert.match(text, /Melhores pela conta\*\n• Leblon · 100 m² · R\$ 600 mil · .*30 jan/);
  assert.match(text, /próximos 7 dias\*\n• Leblon · 100 m² · R\$ 900 mil · .*12 jan/);
});

test('a drop shows two different prices, and the later of two on one day', () => {
  const file: ChangesFile = { since: '2026-12-24', changes: [
    { id: 'aaaa', date: '2027-01-10', kind: 'preco', from: 2_000_000, to: 1_140_000 }, { id: 'aaaa', date: '2027-01-10', kind: 'preco', from: 1_140_000, to: 1_060_000 }] };
  const [{ change }] = recap([make('aaaa')], file, ctx, '2027-01-10', NOW, 'dia', ANY).changes;
  assert.equal(changeText(change, 'pt').replace(/\u00a0/g, ' '), 'caiu de R$ 1,14 mi para R$ 1,06 mi');
});

test('fits only if vacant: said when the listing does not say and occupied would not fit', () => {
  const at = (price: number, occupancy?: 'livre' | 'ocupado') => { const l = make('a', { price, occupancy, rounds: undefined }).listing; const est = estimate(l, DEFAULTS)!; return { est, v: verdict(l, est) }; };
  const occupied = at(600_000, 'ocupado').est.maxBid;
  const { est, v } = at(600_000);
  assert.ok(occupied < est.maxBid);
  assert.equal(est.maxBidOccupied, occupied, 'the same sum as for one stated occupied');
  const between = Math.round((occupied + est.maxBid) / 2);
  assert.deepEqual([at(between).v.mark, at(between, 'livre').v.mark, at(occupied - 20_000).v.mark, v.mark], ['vacant', 'room', 'room', occupied < 600_000 ? 'vacant' : 'room']);
  assert.equal(verdictText(at(between).v, 'pt'), 'cabe se vazio');
  assert.equal(at(between, 'livre').est.maxBidOccupied, undefined);

  const price = between;
  const r = recap([make('v', { price, occupancy: undefined, rounds: [{ n: 1, date: '2027-01-12 11:00', min: price }] })], null, ctx, '2027-01-10', NOW, 'dia', ANY);
  assert.deepEqual([r.best.length, r.bestVacant, r.nextFit, r.nextVacant], [1, 1, 1, 1]);
  assert.match(recapText(r, ctx, 'pt', ''), /cabe se vazio/);
  assert.deepEqual([vacantNote(0, 3, 'pt'), vacantNote(1, 3, 'pt').slice(0, 7), vacantNote(3, 3, 'pt').slice(0, 5)], ['', '1 deles', 'Todos']);
});

test('the recap keeps to the profile: range, place and kind; vacant first; the closest when nothing fits', () => {
  const M = 1_000_000;
  const value = { ppm2: 50_000, n: 50, level: 'predio', source: 'x', ref: '2026-10', basis: 'transaction', err: 11, err80: 25 } as const;
  const at = (id: string, price: number, over: Partial<Listing> = {}) => make(id, { price, area_private: 200, market: value, rounds: undefined, ...over });
  const run = (items: Item[], budget?: { min: number; max: number }) => recap(items, null, ctx, '2027-01-10', NOW, 'dia', budget);
  const all = [at('silent', 4.1 * M, { occupancy: undefined }), at('vacant', 5 * M), at('cheap', 3.5 * M), at('far', 5 * M, { neighbourhood: 'Bangu' }), at('room', 5 * M, { kind: 'comercial' }), at('dear', 14 * M), at('over', 16 * M)];
  const r = run(all);
  assert.deepEqual(r.best.map((i) => i.listing.id), ['vacant', 'silent'], 'vacant first, though the other leaves more');
  assert.equal(r.followed, 3);
  assert.deepEqual([r.statewide, r.unpriced], [5, 0]);
  assert.deepEqual(r.closest, []);
  assert.deepEqual(run(all, { min: 0, max: 3.8 * M }).best.map((i) => i.listing.id), ['cheap']);

  const none = run([at('dear', 14 * M), at('rough', 5 * M, { flags: ['area_divergente'] }), at('blind', 6 * M, { market: undefined }), at('less', 11 * M)]);
  assert.deepEqual([none.best.length, none.closest.map((i) => i.listing.id)], [0, ['less', 'dear', 'rough']]);
  assert.equal(none.unpriced, 1, 'the one with no estimate is counted, not ranked');
  assert.match(recapText(none, ctx, 'pt', ''), /Nenhum imóvel do seu perfil[\s\S]*1 do perfil não tem estimativa[\s\S]*Mais perto de caber[\s\S]*#less/);
});

test('a line of a list names its worst warnings, and a weak value where the verdict does not', () => {
  const say = (over: Partial<Listing>, lang: 'pt' | 'en' = 'pt') => { const l = make('a', { rounds: undefined, ...over }).listing; return doubts(l, estimate(l, DEFAULTS), lang).text; };
  assert.equal(say({}), '');
  assert.equal(say({ flags: ['data_divergente', 'fracao'] }), 'atenção: fração à venda, datas divergem');
  assert.equal(say({ flags: ['recurso_pendente', 'outro_leilao', 'fracao', 'direitos'] }), 'atenção: leilão em outra vara, fração à venda +2');
  assert.equal(say({ flags: ['ainda_nao_existe' as never] }), '');
  assert.equal(say({ flags: ['area_divergente'], price: 5_000_000 }), 'atenção: áreas divergem, estimativa fraca');
  assert.equal(say({ flags: ['area_divergente'] }), 'atenção: áreas divergem', 'fits: the verdict says uncertain');
  const weak = make('w', { rounds: undefined, price: 5_000_000, market: { ppm2: 20_000, n: 3, level: 'bairro', source: 'x', ref: '2026-10', basis: 'asking', err: 30, err80: 50 } }).listing;
  assert.deepEqual(doubts(weak, estimate(weak, DEFAULTS), 'pt'), { text: 'estimativa fraca', serious: false }, 'common, so no alarm');
  assert.equal(say({ flags: ['fracao'] }, 'en'), 'attention: a share on sale');
});
