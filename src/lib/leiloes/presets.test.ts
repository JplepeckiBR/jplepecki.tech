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

test('high-end is the default; the two short lists come first', () => {
  assert.deepEqual(PRESET_IDS.slice(0, 3), ['top', 'flip', 'alto']);
  assert.equal(DEFAULT_PRESET, 'alto');
  assert.equal(PRESETS.alto.sort, 'ajustado', 'best deals first, never the dearest');
  assert.deepEqual(PRESETS.top, filters({ room: true, sort: 'ajustado' }));
});

test('quick flip: a wide margin and no estimated loss, not tied to the maximum bid', () => {
  const f = PRESETS.flip;
  assert.deepEqual([f.marginMin, f.returnMin, f.room, f.fewDebts, f.quick, f.sort], [30, 0, false, true, true, 'ajustado']);
});

test('high-end shows every home in those neighbourhoods, best first', () => {
  assert.equal(PRESETS.alto.priceMin, null);
  assert.equal(PRESETS.alto.sort, 'ajustado');
});

test('the flip search leaves out the occupied, not the ones that do not say', () => {
  assert.deepEqual(PRESETS.flip.occupancy, ['livre', 'desconhecido']);
});
