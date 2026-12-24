import test from 'node:test';
import assert from 'node:assert/strict';
import { CERTIFICATE_COST, CERTIFICATE_URL, freeCopy, orderText, registryRequest, VIEW_COST, VIEW_URL } from './registry.ts';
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

test('a free copy: where it is, how old, and when it is too old', () => {
  const l = { ...base, edital_url: 'https://a.br/edital.pdf', registry_url: 'https://a.br/matricula.pdf', registry_issued: '2026-11-24' };
  assert.deepEqual(freeCopy(l, '2026-12-24'), { url: l.registry_url, inEdital: false, issued: '2026-11-24', days: 30, old: false });
  assert.equal(freeCopy(l, '2026-12-25')!.old, true);
  assert.equal(freeCopy({ ...l, registry_url: 'https://a.br/edital.pdf#page=7' }, '2026-12-24')!.inEdital, true);
  const undated = freeCopy({ ...l, registry_issued: undefined }, '2026-12-24')!;
  assert.deepEqual([undated.days, undated.old], [undefined, false]);
  for (const url of [undefined, 'javascript:alert(1)']) assert.equal(freeCopy({ ...l, registry_url: url }, '2026-12-24'), null);
});

test('what is copied when the portal opens', () => {
  assert.equal(orderText({ ...base, matricula: '1234', cartorio: '5º RGI', city: 'Rio de Janeiro' }), 'Matrícula 1234, 5º RGI, Rio de Janeiro');
});
