// node --test apps/leiloes/media/media.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { STRINGS } from '../../../src/lib/leiloes/i18n.ts';
import { strayNumber, streetName } from './address.mjs';
import { escape } from './art.mjs';
import { farEnough, levelWith, roundsOf, longestThatFits } from './rules.mjs';

test('the price source line is not an address, at any level', () => {
  for (const lang of ['pt', 'en']) {
    for (const level of ['predio', 'rua', 'faixa', 'bairro', 'cidade', 'regiao']) {
      // As detail.ts joins it.
      const line = `${STRINGS[lang].refPerM2.replace('{v}', 'R$ 6.354')} ${STRINGS[lang][`level_${level}`]} · ${STRINGS[lang].comparables.replace('{n}', '8')} · 2026-10 · `;
      assert.equal(strayNumber(line), null, line);
    }
  }
  assert.equal(strayNumber('3 imóveis à venda no mesmo endereço: a mediana da rua pode não representar este prédio.'), null);
});

test('a number after a street name is still found', () => {
  for (const text of ['Rua Ernani Vasconcelos, nº 115', 'Rua Dina Sfat, 50', 'RUA X N. 855', 'Estrada dos 3 Rios, 200']) assert.ok(strayNumber(text), text);
  assert.ok(strayNumber('AVENIDA DAS AMERICAS 1917', true));
});

test('numbers that are part of a street name stay', () => {
  for (const [address, street] of [
    ['Estrada dos 3 Rios, nº 200, apto 1', 'Estrada dos 3 Rios'],
    ['Estrada dos 3 Rios 200', 'Estrada dos 3 Rios'],
    ['Rua 24 de Maio, 30', 'Rua 24 de Maio'],
    ['Rua 10, 25', 'Rua 10'],
  ]) {
    assert.equal(streetName(address), street);
    assert.equal(strayNumber(street, true), null, street);
  }
});

test('a listing with incomplete rounds is passed over for the next one', () => {
  const round = (n, min, date = '2027-02-22 12:00') => ({ n, min, date });
  const incomplete = [
    { id: 'no minimum', price: 350, price_round: 2, rounds: [round(1, undefined), round(2, 350)] },
    { id: 'no date', price: 350, price_round: 2, rounds: [round(1, 700, null), round(2, 350)] },
    { id: 'no current round', price: 350, rounds: [round(1, 700), round(2, 350)] },
  ];
  const good = { id: 'good', price: 350, price_round: 2, rounds: [round(1, 700), round(2, 350)] };
  assert.equal([...incomplete, good].find((l) => roundsOf(l)).id, 'good');
  assert.equal(roundsOf(good).now.n, 2);
  assert.equal(roundsOf({ price: 100 }).staged, false);
});

test('an example has to outlast the video by three weeks', () => {
  const at = (...dates) => ({ rounds: dates.map((date, i) => ({ n: i + 1, date })) });
  assert.equal(farEnough(at('2027-02-22 11:00', '2027-02-23 11:00'), '2026-12-24T03:31+00:00'), true);
  assert.equal(farEnough(at('2027-01-07 08:00', '2027-02-06 08:00'), '2026-12-24T03:31+00:00'), false);
  assert.equal(farEnough({}, '2026-12-24T03:31+00:00'), false);
});

test('an amount stays on one line', () => {
  assert.equal(escape('de R$ 700 mil. Ela'), 'de R$\u00a0700\u00a0mil. Ela');
  assert.equal(escape('R$ 2,43 milhões; na 2ª, R$ 1.000 agora'), 'R$\u00a02,43\u00a0milhões; na 2ª, R$\u00a01.000 agora');
});

test('the longest time to sell that still fits', () => {
  assert.equal(longestThatFits([[6, 700], [12, 600], [18, 555], [24, 541]], 555), 18);
  assert.equal(longestThatFits([[6, 500], [12, 400]], 555), null); // never fits
  assert.equal(longestThatFits([[6, 700], [12, 600]], 555), null); // always fits
  assert.equal(longestThatFits([[6, 700], [12, 500], [18, 600]], 555), null); // not "up to" any month
});

test('a maximum a few reais off the minimum is told as the same, not as below it', () => {
  assert.equal(levelWith(554906, 555000), true);
  assert.equal(levelWith(555400, 555000), true);
  assert.equal(levelWith(541000, 555000), false);
  assert.equal(levelWith(585000, 555000), false);
});
