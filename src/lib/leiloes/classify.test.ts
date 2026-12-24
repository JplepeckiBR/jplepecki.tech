import assert from 'node:assert/strict';
import test from 'node:test';
import { howSold, whoSells } from './classify.ts';
import type { Listing } from './types';

const lot = (over: Partial<Listing>): Listing => ({ id: 'x', kind: 'casa', sources: [], sale: 'leilao', modality: 'extrajudicial', ...over });

test('banks are recognised with accents, and only as whole words', () => {
  for (const seller of ['Itaú', 'ITAU UNIBANCO S.A.', 'Banco do Brasil', 'Bradesco', 'Santander', 'BANCO BRB', 'Safra']) assert.equal(whoSells(lot({ seller })), 'banco', seller);
  assert.equal(whoSells(lot({ seller: 'Caixa' })), 'caixa');
  assert.equal(whoSells(lot({ seller: 'Bancorbrás Imóveis' })), 'leiloeiro');
});

test('a court sale is the court\u2019s, and what is not stated stays unknown', () => {
  assert.equal(whoSells(lot({ modality: 'judicial', seller: 'Bradesco' })), 'justica');
  assert.equal(whoSells(lot({})), 'desconhecido');
  assert.equal(howSold(lot({ modality: undefined })), 'desconhecido');
  assert.equal(howSold(lot({ sale: 'venda_direta', modality: 'judicial' })), 'direta');
});
