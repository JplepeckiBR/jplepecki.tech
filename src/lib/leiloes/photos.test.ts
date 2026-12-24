import assert from 'node:assert/strict';
import { test } from 'node:test';
import { mapUrl, photoSource } from './photos.ts';
import type { Listing } from './types.ts';

const l = (extra: Partial<Listing>) => ({ id: 'x', kind: 'apartamento', city: 'Rio de Janeiro', sources: [], ...extra }) as Listing;
const CAIXA = 'https://venda-imoveis.caixa.gov.br/fotos/F878770275084421.jpg';

test('a picture says what it may show', () => {
  assert.equal(photoSource(CAIXA, l({})), 'predio');
  assert.equal(photoSource(CAIXA, l({ kind: 'casa' })), 'site');
  assert.equal(photoSource('https://seuimovelbb.com.br/a.jpg', l({})), 'ilustrativa');
  assert.equal(photoSource('https://example.invalid/venda-imoveis.caixa.gov.br/a.jpg', l({})), 'site');
});

test('the map link needs a street', () => {
  assert.equal(new URL(mapUrl(l({ address: 'RUA FRANCISCO SÁ, N. 38', neighbourhood: 'Copacabana' }))!).searchParams.get('query'),
    'RUA FRANCISCO SÁ, 38, Copacabana, Rio de Janeiro, RJ');
  assert.equal(mapUrl(l({ address: 'Lote de terreno' })), undefined);
  assert.equal(mapUrl(l({ address: 'Rua Um', city: undefined })), undefined);
});
