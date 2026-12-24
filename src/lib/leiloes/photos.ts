// Where a picture comes from, said on the picture itself. No DOM here, so node --test can run it.
import type { Lang } from './format';
import type { Listing } from './types';

/** Stages the data may name for a photo that is not from the ad. */
const STAGES = ['edital', 'outro_site', 'predio', 'rua', 'rua_proxima'] as const;
type Stage = (typeof STAGES)[number];
/** 'foto': a stage this page does not know yet. 'aerea': no photo, the address seen from above. */
export type PhotoSource = 'site' | 'caixa' | 'ilustrativa' | 'foto' | 'aerea' | Stage;

const host = (url: string): string => {
  try {
    return new URL(url).hostname;
  } catch {
    return '';
  }
};

export function photoSource(url: string, l: Listing): PhotoSource {
  if (l.photos_illustrative?.includes(url)) return 'ilustrativa';
  if (aerialUrls(l).includes(url)) return 'aerea';
  if (l.photo_sources && Object.hasOwn(l.photo_sources, url)) return STAGES.find((s) => s === l.photo_sources![url]) ?? 'foto';
  return host(url) === 'venda-imoveis.caixa.gov.br' ? 'caixa' : 'site';
}

export const PHOTO_LABEL: Record<PhotoSource, Record<Lang, string>> = {
  site: { pt: 'anúncio', en: 'ad' },
  caixa: { pt: 'Caixa', en: 'Caixa' },
  edital: { pt: 'edital', en: 'notice' },
  outro_site: { pt: 'outro site', en: 'other site' },
  predio: { pt: 'prédio', en: 'building' },
  rua: { pt: 'rua', en: 'street' },
  rua_proxima: { pt: 'Rua (próximo)', en: 'Street (nearby)' },
  aerea: { pt: 'vista aérea', en: 'aerial view' },
  ilustrativa: { pt: 'ilustrativa', en: 'example' },
  foto: { pt: 'foto', en: 'photo' },
};

/** Shorter words where the whole label would not fit on a thumbnail. */
const SHORT: Partial<Record<PhotoSource, Record<Lang, string>>> = {
  aerea: { pt: 'aérea', en: 'aerial' },
  rua_proxima: { pt: 'rua próx.', en: 'nearby' },
};
export const thumbLabel = (source: PhotoSource, lang: Lang): string => (SHORT[source] ?? PHOTO_LABEL[source])[lang];

/** Taken from the street: at the door, or somewhere close on the same street. */
export const fromStreet = (source: PhotoSource): boolean => source === 'rua' || source === 'rua_proxima';

const MONTHS: Record<Lang, string[]> = {
  pt: ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'],
  en: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
};

/** "mai 2023": when a street photo was taken. Nothing for other pictures, or for anything that is not "YYYY-MM". */
export function photoDate(url: string, l: Listing, lang: Lang): string | undefined {
  if (!fromStreet(photoSource(url, l))) return undefined;
  const found = /^(\d{4})-(0[1-9]|1[0-2])$/.exec(String(l.photo_dates?.[url] ?? ''));
  return found ? `${MONTHS[lang][Number(found[2]) - 1]} ${found[1]}` : undefined;
}

/** The words on a picture: where it comes from, and when for a street photo. */
export function photoLabel(url: string, l: Listing, lang: Lang, thumbnail = false): string {
  const source = photoSource(url, l);
  const words = thumbnail ? thumbLabel(source, lang) : PHOTO_LABEL[source][lang];
  return [words, photoDate(url, l, lang)].filter(Boolean).join(' · ');
}

export const PHOTO_NOTE: Record<PhotoSource, Record<Lang, string>> = {
  site: { pt: 'Foto do site do anúncio.', en: 'Photo from the listing’s own page.' },
  // In a sample of 100, nearly all showed the building or the gate from the street, and a few a map.
  caixa: {
    pt: 'Foto da Caixa: costuma mostrar o prédio ou a rua, às vezes só um mapa. Não mostra a unidade por dentro.',
    en: 'Caixa’s photo: it usually shows the building or the street, sometimes only a map, not the inside.',
  },
  edital: { pt: 'Foto tirada do edital do leilão.', en: 'Photo taken from the auction notice.' },
  outro_site: { pt: 'Foto do mesmo imóvel em outro site.', en: 'Photo of the same property on another site.' },
  predio: { pt: 'Foto de outra unidade no mesmo prédio, não desta.', en: 'Photo from another unit in the same building, not of this unit.' },
  rua: { pt: 'Foto feita da rua: não mostra o imóvel por dentro e pode ser antiga.', en: 'Photo taken from the street: it does not show the inside and may be old.' },
  rua_proxima: {
    pt: 'Foto tirada na mesma rua, a até uns 50 m do endereço: pode não mostrar este imóvel.',
    en: 'Photo taken on the same street, up to about 50 m from the address: it may not show this property.',
  },
  aerea: { pt: 'Vista aérea do endereço, não uma foto do imóvel.', en: 'Aerial view of the address, not a photo of the property.' },
  ilustrativa: {
    pt: 'O site avisa que a imagem é só ilustrativa: pode não ser deste imóvel.',
    en: 'The site says the image is only illustrative: it may not be this property.',
  },
  foto: { pt: 'Foto de outra origem: confira no anúncio.', en: 'Photo from another origin: check the ad.' },
};

/** The city's server: metres of ground across an aerial view. A position that only knows the neighbourhood gets none. */
const GROUND = { numero: 130, proximo: 200, rua: 420 };
/**
 * Esri's: metres, then pixels. It answers 500 when the picture is finer than the imagery it has, so it gets
 * wider ground or fewer pixels, and one wider view as the last try.
 */
const ESRI = { numero: [260, 400, 250], proximo: [300, 460, 288], rua: [420, 640, 400] } as const;
const ESRI_WIDE = [700, 640, 400] as const;
export type Spot = { lat: number; lon: number; precision: keyof typeof GROUND };

/** Where the property is, when that is good enough for a picture or Street View. */
export function spot(l: Listing): Spot | undefined {
  const { lat, lon, precision } = l.geo ?? {};
  if (!precision || !Object.hasOwn(GROUND, precision) || !Number.isFinite(lat) || !Number.isFinite(lon)) return undefined;
  // Inside Rio de Janeiro state.
  if (lat! < -23.5 || lat! > -20.7 || lon! < -45 || lon! > -40.9) return undefined;
  return { lat: lat!, lon: lon!, precision: precision as Spot['precision'] };
}

export const approximate = (s: Spot): boolean => s.precision !== 'numero';

const CITY_HOST = 'pgeo3.rio.rj.gov.br';
const CITY_IMAGES = `https://${CITY_HOST}/arcgis/rest/services/Imagens/Mosaico_2025/ImageServer/exportImage`;
const ESRI_IMAGES = 'https://services.arcgisonline.com/arcgis/rest/services/World_Imagery/MapServer/export';

function view(base: string, at: Spot, metres: number, width: number, height: number): string {
  // The ground has the picture's shape, 111 320 m to a degree of latitude.
  const y = (metres * height) / width / 2 / 111_320;
  const x = metres / 2 / (111_320 * Math.cos((at.lat * Math.PI) / 180));
  const box = [at.lon - x, at.lat - y, at.lon + x, at.lat + y].map((v) => v.toFixed(6)).join(',');
  return `${base}?bbox=${box}&bboxSR=4326&imageSR=3857&size=${width},${height}&format=jpg&f=image`;
}

/** The aerial views to try, in order. */
export function aerialUrls(l: Listing): string[] {
  const at = spot(l);
  if (!at) return [];
  const esri = [ESRI[at.precision], ESRI_WIDE].map(([metres, width, height]) => view(ESRI_IMAGES, at, metres, width, height));
  return l.city === 'Rio de Janeiro' ? [view(CITY_IMAGES, at, GROUND[at.precision], 640, 400), ...esri] : esri;
}

export const aerialUrl = (l: Listing): string | undefined => aerialUrls(l)[0];

export function photoNote(url: string, l: Listing, lang: Lang): string {
  const source = photoSource(url, l);
  const note = PHOTO_NOTE[source][lang];
  const date = photoDate(url, l, lang);
  if (date) return `${note} ${lang === 'pt' ? 'Tirada em' : 'Taken in'} ${date}.`;
  if (source !== 'aerea' || !approximate(spot(l)!)) return note;
  return `${note} ${lang === 'pt' ? 'A posição é aproximada.' : 'The position is approximate.'}`;
}

export type Part = string | { text: string; href: string };

const MAPILLARY_LICENCE = 'https://creativecommons.org/licenses/by-sa/4.0/';
const OSM_COPYRIGHT = 'https://www.openstreetmap.org/copyright';

function streetCredit(url: string, author: string | undefined, date: string | undefined, lang: Lang): Part[] {
  const id = /\/mapillary-(\d+)\.jpg$/.exec(url)?.[1];
  return [`${lang === 'pt' ? 'Foto da rua' : 'Street photo'}${date ? `, ${date}` : ''}: `, ...(author ? [`${author} / `] : []),
    id ? { text: 'Mapillary', href: `https://www.mapillary.com/app/?pKey=${id}` } : 'Mapillary', ', ', { text: 'CC BY-SA 4.0', href: MAPILLARY_LICENCE }, lang === 'pt' ? ', reduzida' : ', resized'];
}

/** The lines to write under the pictures being shown: whose they are, and whose the position is. */
export function credits(shown: string[], l: Listing, lang: Lang): Part[][] {
  const aerial = shown.find((url) => photoSource(url, l) === 'aerea');
  return [
    aerial && [photoNote(aerial, l, lang)],
    aerial && [host(aerial) === CITY_HOST
      ? { pt: 'Imagem: Prefeitura do Rio / IPP, 2025', en: 'Image: Prefeitura do Rio / IPP, 2025' }[lang]
      : { pt: 'Imagem: Esri, Vantor, Earthstar Geographics e comunidade GIS', en: 'Image: Esri, Vantor, Earthstar Geographics and the GIS community' }[lang]],
    ...shown.flatMap((url) => {
      const source = photoSource(url, l);
      if (!fromStreet(source)) return [];
      // That it may show a neighbour is said in sight, not only when the pointer rests on the picture.
      return [source === 'rua_proxima' && [PHOTO_NOTE.rua_proxima[lang]], streetCredit(url, l.photo_authors?.[url], photoDate(url, l, lang), lang)];
    }),
    l.geo?.source === 'nominatim' && spot(l) && [lang === 'pt' ? 'Posição: ' : 'Position: ', { text: '© OpenStreetMap contributors', href: OSM_COPYRIGHT }],
  ].filter((line): line is Part[] => !!line);
}

/** One picture of a listing. The aerial view has several addresses, tried in order; a photo has one. */
export interface Picture { source: PhotoSource; urls: string[] }

/**
 * Everything there is to show of a listing: the ad's photos, the street photo, the aerial view. `card` is the two a list
 * shows, and `spare` what takes the place of one that fails, best first. `photos` are the data's, already checked.
 */
export function gallery(l: Listing, photos: string[]): { all: Picture[]; card: Picture[]; spare: Picture[] } {
  const found: Picture[] = photos.map((url) => ({ source: photoSource(url, l), urls: [url] }));
  const ads = found.filter((p) => !fromStreet(p.source));
  // A position that only knows the neighbourhood places no street photo at this property.
  const street = l.geo?.precision === 'bairro' ? undefined : found.find((p) => fromStreet(p.source));
  const views = aerialUrls(l);
  const aerial: Picture | undefined = views.length ? { source: 'aerea', urls: views } : undefined;
  const real = ads.filter((p) => p.source !== 'ilustrativa');
  const examples = ads.filter((p) => p.source === 'ilustrativa');
  // An example picture leads only when a street photo and an aerial view are not both there.
  const lead = real[0] ?? (street && aerial ? undefined : examples[0]);
  const card = [lead, street, aerial, ...real, ...examples].filter((p): p is Picture => !!p);
  const two = [...new Set(card)].slice(0, 2);
  return {
    all: [...ads, street, aerial].filter((p): p is Picture => !!p),
    card: two,
    spare: [...new Set([aerial, street, ...real, ...examples])].filter((p): p is Picture => !!p && !two.includes(p)),
  };
}

export function streetViewUrl(l: Listing): string | undefined {
  const at = spot(l);
  return at && `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${at.lat},${at.lon}`;
}

export const SEE_STREET: Record<Lang, string> = { pt: 'Ver no Street View ↗', en: 'See in Street View ↗' };
export const APPROXIMATE: Record<Lang, string> = { pt: 'posição aproximada', en: 'approximate position' };

/** Whether a place name fits under the pin of a thumbnail: two lines of 11 characters. */
export function fitsPin(name: string): boolean {
  let lines = 1;
  let length = 0;
  for (const word of name.split(' ')) {
    if (word.length > 11) return false;
    if (length && length + 1 + word.length > 11) { lines += 1; length = word.length; } else length += (length ? 1 : 0) + word.length;
  }
  return lines <= 2;
}

export const SEE_MAP: Record<Lang, string> = { pt: 'ver no mapa ↗', en: 'see on map ↗' };

/** A Google Maps search for the street address, one tap from Street View. Nothing when no street is known. */
export function mapUrl(l: Listing): string | undefined {
  const street = (l.address ?? '').replace(/\s+/g, ' ').trim();
  if (!l.city || !/^(rua|r|av|avenida|estrada|estr?|travessa|trav|tv|praça|praca|pça|pca|alameda|al|rodovia|rod|largo|ladeira|praia|beco|boulevard)[\s.]/i.test(street)) return undefined;
  const query = [street.replace(/,?\s*n[.º°]\s*(?=\d)/i, ', '), l.neighbourhood, l.city, 'RJ'].filter(Boolean).join(', ');
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}
