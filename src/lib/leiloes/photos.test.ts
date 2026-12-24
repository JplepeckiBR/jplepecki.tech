import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  PHOTO_LABEL, PHOTO_NOTE, aerialUrl, aerialUrls, credits, fitsPin, mapUrl, photoNote, photoSource, spot, streetViewUrl, thumbLabel,
} from './photos.ts';
import type { Listing } from './types.ts';

const l = (extra: Partial<Listing>) => ({ id: 'x', kind: 'apartamento', city: 'Rio de Janeiro', sources: [], ...extra }) as Listing;
const CAIXA = 'https://venda-imoveis.caixa.gov.br/fotos/F878770275084421.jpg';

test('a picture says what it may show', () => {
  assert.equal(photoSource(CAIXA, l({})), 'caixa');
  assert.equal(photoSource('https://a.example/a.jpg', l({ photos_illustrative: ['https://a.example/a.jpg'] })), 'ilustrativa');
  assert.equal(photoSource('https://a.example/b.jpg', l({ photos_illustrative: ['https://a.example/a.jpg'] })), 'site');
  assert.equal(photoSource('https://example.invalid/venda-imoveis.caixa.gov.br/a.jpg', l({})), 'site');
});

test('the map link needs a street', () => {
  assert.equal(new URL(mapUrl(l({ address: 'RUA FRANCISCO SÁ, N. 38', neighbourhood: 'Copacabana' }))!).searchParams.get('query'),
    'RUA FRANCISCO SÁ, 38, Copacabana, Rio de Janeiro, RJ');
  for (const address of ['EST DO CAMPINHO, N. 5', 'R NEREU RAMOS', 'R.Dr. Mattos, 8', 'Pça. Um, 2']) assert.ok(mapUrl(l({ address })), address);
  assert.equal(mapUrl(l({ address: 'Residencial Um' })), undefined);
  assert.equal(mapUrl(l({ address: 'Lote de terreno' })), undefined);
  assert.equal(mapUrl(l({ address: 'Rua Um', city: undefined })), undefined);
});

const AD = 'https://a.example/a.jpg';
const geo = (precision = 'numero', extra = {}) => ({ geo: { lat: -22.98, lon: -43.22, precision, source: 'cadastro', ...extra } }) as Partial<Listing>;

test('a photo not from the ad says its stage, and an unknown stage is only a photo', () => {
  for (const stage of ['edital', 'outro_site', 'predio', 'rua']) assert.equal(photoSource(AD, l({ photo_sources: { [AD]: stage } })), stage);
  for (const stage of ['satelite', 'constructor', 'aerea', '']) assert.equal(photoSource(AD, l({ photo_sources: { [AD]: stage } })), 'foto', stage);
  assert.equal(photoSource(CAIXA, l({ photo_sources: { [CAIXA]: 'edital' } })), 'edital');
  assert.equal(photoSource(AD, l({ photo_sources: { [AD]: 'predio' }, photos_illustrative: [AD] })), 'ilustrativa');
});

test('every label fits a thumbnail and every source has a note in both languages', () => {
  for (const [source, label] of Object.entries(PHOTO_LABEL)) {
    for (const lang of ['pt', 'en'] as const) {
      assert.ok(label[lang].length <= 11, label[lang]);
      assert.ok(PHOTO_NOTE[source as keyof typeof PHOTO_NOTE][lang].endsWith('.'), source);
    }
  }
  assert.deepEqual(PHOTO_LABEL.site, { pt: 'anúncio', en: 'ad' });
});

test('only a position good enough, inside the state, is used', () => {
  for (const precision of ['numero', 'proximo', 'rua']) assert.ok(spot(l(geo(precision))), precision);
  for (const bad of [{}, geo('bairro'), geo('cidade'), geo('toString'), geo('numero', { lat: NaN }), geo('numero', { lat: '-22.9' }),
    geo('numero', { lat: -23.6 }), geo('numero', { lat: -20.6 }), geo('numero', { lon: -45.1 }), geo('numero', { lon: -40.8 }), { geo: null as never }]) {
    assert.equal(aerialUrl(l(bad)), undefined, JSON.stringify(bad));
    assert.equal(streetViewUrl(l(bad)), undefined, JSON.stringify(bad));
  }
});

const CITY = 'https://pgeo3.rio.rj.gov.br/arcgis/rest/services/Imagens/Mosaico_2025/ImageServer/exportImage';
const ESRI = 'https://services.arcgisonline.com/arcgis/rest/services/World_Imagery/MapServer/export';
/** Server, metres across and pixels of one aerial view. */
function shape(url: string): [string, number, string] {
  const { origin, pathname, searchParams } = new URL(url);
  const [w, s, e, n] = searchParams.get('bbox')!.split(',').map(Number);
  const size = searchParams.get('size')!;
  const [width, height] = size.split(',').map(Number);
  const across = (e - w) * 111_320 * Math.cos((-22.98 * Math.PI) / 180);
  assert.ok(Math.abs(across / ((n - s) * 111_320) - width / height) < 0.02, url);
  assert.ok(Math.abs((w + e) / 2 + 43.22) < 1e-5 && Math.abs((s + n) / 2 + 22.98) < 1e-5);
  assert.match(url, /&bboxSR=4326&imageSR=3857&size=\d+,\d+&format=jpg&f=image$/);
  return [origin + pathname, Math.round(across), size];
}

test('the aerial views: the city’s server, Esri and Esri wider in Rio, Esri alone elsewhere, each with its own box', () => {
  for (const [precision, city, esri, size] of [['numero', 130, 260, '400,250'], ['proximo', 200, 300, '460,288'], ['rua', 420, 420, '640,400']] as const) {
    const urls = aerialUrls(l(geo(precision)));
    assert.deepEqual(urls.map(shape), [[CITY, city, '640,400'], [ESRI, esri, size], [ESRI, 700, '640,400']], precision);
    assert.equal(aerialUrl(l(geo(precision))), urls[0]);
    assert.deepEqual(aerialUrls(l({ ...geo(precision), city: 'Niterói' })), urls.slice(1));
    for (const url of urls) assert.equal(photoSource(url, l(geo(precision))), 'aerea');
  }
});

test('the aerial note says when the position is approximate', () => {
  const note = (precision: string) => photoNote(aerialUrl(l(geo(precision)))!, l(geo(precision)), 'pt');
  assert.doesNotMatch(note('numero'), /aproximada/);
  for (const precision of ['proximo', 'rua']) assert.match(note(precision), /Vista aérea do endereço.*aproximada/);
});

const lines = (shown: string[], listing: Listing) => credits(shown, listing, 'pt').map((line) => line.map((p) => (typeof p === 'string' ? p : p.text)).join(''));
const links = (shown: string[], listing: Listing) => credits(shown, listing, 'pt').flat().flatMap((p) => (typeof p === 'string' ? [] : p.href));
const OSM = 'Posição: © OpenStreetMap contributors';

test('what is shown is credited in words', () => {
  const at = l(geo('numero', { source: 'nominatim' }));
  const [city, esri] = aerialUrls(at);
  assert.ok(lines([city], at).includes('Imagem: Prefeitura do Rio / IPP, 2025'));
  assert.ok(lines([esri], at).includes('Imagem: Esri, Vantor, Earthstar Geographics e comunidade GIS'));
  assert.deepEqual(lines([AD], at), [OSM], 'Street View uses it too');
  assert.deepEqual(links([AD], at), ['https://www.openstreetmap.org/copyright']);
  assert.deepEqual(lines([AD], l(geo())), []);
  assert.deepEqual(lines([], l(geo('bairro', { source: 'nominatim' }))), []);
});

test('a street photo links Mapillary, the picture itself when its id is in the address, and the licence', () => {
  const licence = 'https://creativecommons.org/licenses/by-sa/4.0/';
  const own = 'https://a.example/x/mapillary-123456.jpg';
  const listing = l({ photo_sources: { [own]: 'rua', [AD]: 'rua' } });
  assert.deepEqual(lines([own], listing), ['Foto da rua: Mapillary, CC BY-SA 4.0, reduzida']);
  assert.deepEqual(lines([own], { ...listing, photo_authors: { [own]: 'ana' } }), ['Foto da rua: ana / Mapillary, CC BY-SA 4.0, reduzida']);
  assert.deepEqual(links([own], listing), ['https://www.mapillary.com/app/?pKey=123456', licence]);
  assert.deepEqual(links([AD], listing), [licence]);
});

test('a thumbnail says just "aérea"', () => {
  assert.equal(thumbLabel('aerea', 'pt'), 'aérea');
  assert.equal(thumbLabel('aerea', 'en'), 'aerial');
  assert.equal(thumbLabel('predio', 'pt'), 'prédio');
});

test('Street View looks from the position', () => {
  assert.equal(streetViewUrl(l(geo('rua'))), 'https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=-22.98,-43.22');
});

test('a place name goes under the pin only when it fits', () => {
  for (const name of ['Leblon', 'Copacabana', 'Barra da Tijuca', 'Campo Grande', 'Jacarepaguá']) assert.ok(fitsPin(name), name);
  for (const name of ['Recreio dos Bandeirantes', 'Itanhangá Barra Funda Velha']) assert.ok(!fitsPin(name), name);
});
