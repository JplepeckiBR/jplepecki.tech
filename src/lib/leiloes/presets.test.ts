import test from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_PRESET, PRESETS, PRESET_IDS, fromQuery, presetOf, toQuery } from './presets.ts';
import { filters } from './filter.ts';

test('every preset has a short link that reproduces it', () => {
  for (const id of PRESET_IDS) {
    assert.equal(toQuery(PRESETS[id]), `p=${id}`);
    assert.deepEqual(fromQuery(`?p=${id}`), PRESETS[id]);
    assert.equal(presetOf(PRESETS[id]), id);
  }
});

test('an edited preset is shared in full', () => {
  const edited = filters({ ...PRESETS.terrenos, priceMax: 100 });
  assert.equal(presetOf(edited), null);
  assert.deepEqual(fromQuery(toQuery(edited)), edited);
});

test('order of chips and sorting do not change which preset it is', () => {
  assert.equal(presetOf(filters({ ...PRESETS.alto, hoods: [...PRESETS.alto.hoods].reverse(), sort: 'preco' })), 'alto');
});

test('an address without a search gives nothing', () => {
  assert.equal(fromQuery(''), null);
  assert.equal(fromQuery('?utm_source=x'), null);
});

test('the default is the top picks: within the maximum bid, solid, best against risk', () => {
  assert.deepEqual(PRESET_IDS.slice(0, 2), ['top', 'flip']);
  assert.equal(DEFAULT_PRESET, 'top');
  assert.deepEqual(PRESETS.top, filters({ room: true, sort: 'ajustado' }));
  assert.deepEqual([PRESETS.flip.marginMin, PRESETS.flip.room, PRESETS.flip.fewDebts, PRESETS.flip.quick], [30, true, true, true]);
});

test('high-end shows every home in those neighbourhoods, dearest first', () => {
  assert.equal(PRESETS.alto.priceMin, null);
  assert.equal(PRESETS.alto.sort, 'preco_desc');
});

test('the flip search leaves out the occupied, not the ones that do not say', () => {
  assert.deepEqual(PRESETS.flip.occupancy, ['livre', 'desconhecido']);
});
