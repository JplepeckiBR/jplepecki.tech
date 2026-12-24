import test from 'node:test';
import assert from 'node:assert/strict';
import { COUNT_ICONS, counts, facts, floorText } from './facts.ts';
import type { Listing } from './types';

const flat = (over: Partial<Listing>) => ({ id: 'x', kind: 'apartamento', sources: [], ...over }) as Listing;
const plain = (s: string) => s.replace(/\u00a0/g, ' ');

test('a card counts only what is known', () => {
  assert.deepEqual(counts(flat({}), 'pt'), []);
  assert.deepEqual(counts(flat({ bedrooms: 0, parking: 2 }), 'pt').map((c) => c.label), ['2 vagas']);
  assert.deepEqual(counts(flat({ parking: 1, bathrooms: 1, bedrooms: 3 }), 'pt').map((c) => c.label), ['3 quartos', '1 banheiro', '1 vaga']);
  assert.deepEqual(counts(flat({ parking: 1, bathrooms: 2, bedrooms: 1 }), 'en').map((c) => c.label), ['1 bedroom', '2 bathrooms', '1 parking space']);
  for (const paths of Object.values(COUNT_ICONS)) assert.ok(paths.length);
});

test('the property screen says each known fact with its unit, and nothing else', () => {
  assert.deepEqual(facts(flat({}), 'pt'), []);
  const all = flat({ bathrooms: 2, floor: '4º pavimento', storeys: 12, built: 1972, apparent_age: 40, condo_fee: 2145, iptu: 3796 });
  assert.deepEqual(facts(all, 'pt').map(([, v, label]) => `${label}: ${plain(v)}`), [
    'Banheiros: 2', 'Andar: 4º pavimento', 'Andares do prédio: 12', 'Ano de construção: 1972', 'Idade aparente: 40 anos',
    'Taxa de condomínio: R$ 2.145 por mês', 'IPTU: R$ 3.796 por ano',
  ]);
  assert.deepEqual(facts(all, 'en').map(([, v]) => plain(v)), ['2', 'level 4', '12', '1972', '40 years', 'R$2,145 a month', 'R$3,796 a year']);
});

test('a floor in words the page does not know is left out in English', () => {
  assert.equal(floorText('térreo', 'en'), 'ground floor');
  assert.equal(floorText('10º andar', 'en'), 'floor 10');
  assert.equal(floorText('mezanino', 'en'), '');
});
