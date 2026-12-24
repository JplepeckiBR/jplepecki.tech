import test from 'node:test';
import assert from 'node:assert/strict';
import { CERTIFICATE_COST, CERTIFICATE_URL, registryRequest, VIEW_COST, VIEW_URL } from './registry.ts';
import type { Listing } from './types';

const base: Listing = { id: 'a', kind: 'apartamento', sources: [] };

test('the matrícula page is opened plain, never pre-filled', () => {
  const r = registryRequest({ ...base, city: 'Rio de Janeiro', matricula: '12345', cartorio: '9º RI' });
  assert.deepEqual(r, { url: VIEW_URL, prefilled: false, missing: [] });
  assert.doesNotMatch(r.url, /12345/);
});

test('says what the listing does not state', () => {
  assert.deepEqual(registryRequest(base).missing, ['matricula', 'cartorio']);
  assert.deepEqual(registryRequest({ ...base, matricula: '1' }).missing, ['cartorio']);
  assert.deepEqual(registryRequest({ ...base, matricula: '  ', cartorio: '2º RI' }).missing, ['matricula']);
});

test('links are official https pages and the view costs less than the certificate', () => {
  for (const url of [VIEW_URL, CERTIFICATE_URL]) assert.equal(new URL(url).hostname, 'ridigital.org.br');
  for (const cost of [VIEW_COST, CERTIFICATE_COST]) assert.ok(cost.min <= cost.rio && cost.rio <= cost.max);
  assert.ok(VIEW_COST.max < CERTIFICATE_COST.min);
});
