import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { STRINGS, reason } from './i18n.ts';

test('every warning and reason from the estimate has English', () => {
  const source = readFileSync(new URL('./estimate.ts', import.meta.url), 'utf8');
  const texts = [
    ...source.slice(source.indexOf('RED_FLAGS = {'), source.indexOf('} as const')).matchAll(/: '(.+)',/g),
    ...source.matchAll(/(?:low|mid)\.push\(\s*['`](.+?)['`]\s*\)/g),
  ].map((m) => m[1].replace(/\$\{[^}]+\}/g, '7'));
  assert.ok(texts.length > 15);
  for (const text of texts) assert.notEqual(reason(text, 'en'), text, text);
});

test('both languages fill the same blanks', () => {
  const blanks = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join();
  for (const [key, value] of Object.entries(STRINGS.pt)) assert.equal(blanks(STRINGS.en[key as keyof typeof STRINGS.en]), blanks(value), key);
});

test('numbers inside a translated reason use English separators', () => {
  assert.equal(
    reason('Pela mediana valeria R$ 548.290, 1,5 vezes a avaliação. A conta usa no máximo 1,2 vez a avaliação: R$ 451.200.', 'en'),
    'At the median it would be worth R$ 548,290, 1.5 times the appraisal. The estimate uses at most 1.2 times the appraisal: R$ 451,200.',
  );
});
