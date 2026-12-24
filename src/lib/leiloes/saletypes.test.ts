import test from 'node:test';
import assert from 'node:assert/strict';
import { HOWS, WHOS } from './classify.ts';
import { CAIXA_TYPES, HOW_TYPES, POINTS, POINT_LABELS, WHO_TYPES, iconLabel, saleType, type Bi } from './saletypes.ts';

const filled = (text: Bi, where: string) => {
  assert.ok(text?.pt.trim(), `${where} pt`);
  assert.ok(text?.en.trim(), `${where} en`);
};

test('every way of selling is explained in both languages', () => {
  for (const point of POINTS) filled(POINT_LABELS[point], point);
  for (const type of [...HOWS.map((h) => HOW_TYPES[h]), ...Object.values(CAIXA_TYPES)]) {
    for (const key of ['name', 'summary', ...POINTS] as const) filled(type[key], `${type.name.pt} ${key}`);
    for (const source of type.sources) assert.match(source.url, /^https:\/\/(www\.planalto|www\.stj|venda-imoveis\.caixa)\./);
  }
});

test('every seller has a name and a line in both languages', () => {
  for (const who of WHOS) {
    filled(WHO_TYPES[who].name, who);
    filled(WHO_TYPES[who].line, who);
  }
});

test('Caixa has its own rules for its four sales, and every pair has a label', () => {
  for (const how of ['extrajudicial', 'licitacao', 'online', 'direta'] as const) {
    assert.notEqual(saleType(how, 'caixa'), saleType(how, 'banco'), how);
    assert.ok(saleType(how, 'caixa').sources.length, how);
  }
  assert.equal(saleType('judicial', 'caixa'), HOW_TYPES.judicial);
  for (const how of HOWS) for (const who of WHOS) for (const lang of ['pt', 'en'] as const) assert.ok(iconLabel(how, who, lang));
  assert.equal(iconLabel('online', 'caixa', 'pt'), 'Venda Online (Caixa)');
});
