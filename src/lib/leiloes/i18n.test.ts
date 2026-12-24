import test from 'node:test';
import assert from 'node:assert/strict';
import { flagText } from './i18n.ts';
import { DEFAULTS, RED_FLAGS, estimate } from './estimate.ts';
import { STRINGS, reason } from './i18n.ts';
import type { Listing } from './types';

test('every warning and reason from the estimate has English', () => {
  const market = { ppm2: 12_000, n: 100, level: 'bairro', source: 'x', ref: '2026-11', basis: 'asking', err: 12, err80: 26 } as const;
  const base = { id: 'x', kind: 'apartamento', sources: [], city: 'Rio de Janeiro', area_private: 80, price: 500_000, market } as const;
  const texts = new Set<string>(Object.values(RED_FLAGS));
  for (const over of [
    {}, { price: 100_000 }, { share: 50 }, { flags: ['direitos', 'area_divergente'] }, { appraisal: 900_000 }, { appraisal: 1_500_000 },
    { city: 'Niterói', area_private: undefined, area_total: 80 },
    ...(['predio', 'rua', 'bairro', 'cidade', 'regiao'] as const).flatMap((level) => (['asking', 'transaction'] as const).flatMap((basis) =>
      [900_000, 1_600_000].map((appraisal) => ({ appraisal, market: { ...market, level, basis, units: 12, area: 10 } })))),
  ]) estimate({ ...base, ...over } as unknown as Listing, DEFAULTS)!.confidenceReasons.forEach((text) => texts.add(text));
  assert.ok(texts.size > 20, String(texts.size));
  for (const text of texts) assert.notEqual(reason(text, 'en'), text, text);
});

test('both languages fill the same blanks', () => {
  const blanks = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join();
  for (const [key, value] of Object.entries(STRINGS.pt)) assert.equal(blanks(STRINGS.en[key as keyof typeof STRINGS.en]), blanks(value), key);
});

test('numbers inside a translated reason use English separators', () => {
  assert.equal(
    reason('As vendas apontam R$ 548.290 e a avaliação diz R$ 451.200: o valor usado fica entre as duas.', 'en'),
    'Sales point to R$ 548,290 and the appraisal says R$ 451,200: the value used is between the two.',
  );
});

test('every warning has words in both languages, and an unknown one says nothing', () => {
  for (const flag of ['fracao', 'uso_e_posse', 'direitos', 'acao_judicial', 'outro_leilao', 'penhora_parcial', 'recurso_pendente', 'inalienabilidade', 'posse_disputada', 'avaliacao_atualizada', 'area_divergente', 'preco_divergente', 'data_divergente'])
    assert.ok(flagText(flag, 'pt') && flagText(flag, 'en') && flagText(flag, 'pt') !== flagText(flag, 'en'), flag);
  assert.equal(flagText('ainda_nao_existe', 'pt'), '');
});
