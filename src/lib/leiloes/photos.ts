// Where a picture comes from, said on the picture itself. No DOM here, so node --test can run it.
import type { Lang } from './format';
import type { Listing } from './types';

export type PhotoSource = 'site' | 'predio' | 'ilustrativa';

const host = (url: string): string => {
  try {
    return new URL(url).hostname;
  } catch {
    return '';
  }
};

/** Caixa publishes one picture per property and, for flats, it is nearly always the building from the street. */
export function photoSource(url: string, l: Listing): PhotoSource {
  if (host(url) === 'venda-imoveis.caixa.gov.br') return l.kind === 'apartamento' ? 'predio' : 'site';
  if (/(^|\.)seuimovelbb\.com\.br$/.test(host(url))) return 'ilustrativa'; // the site itself says so
  return 'site';
}

export const PHOTO_LABEL: Record<PhotoSource, Record<Lang, string>> = {
  site: { pt: 'site', en: 'site' },
  predio: { pt: 'prédio', en: 'building' },
  ilustrativa: { pt: 'ilustrativa', en: 'illustrative' },
};

export const PHOTO_NOTE: Record<PhotoSource, Record<Lang, string>> = {
  site: { pt: 'Foto do site do anúncio.', en: 'Photo from the listing’s own page.' },
  predio: {
    pt: 'Foto da Caixa: costuma mostrar o prédio, não a unidade.',
    en: 'Caixa’s photo: it usually shows the building, not the unit.',
  },
  ilustrativa: {
    pt: 'O Banco do Brasil avisa que suas fotos são só ilustrativas.',
    en: 'Banco do Brasil says its photos are only illustrative.',
  },
};

export const SEE_MAP: Record<Lang, string> = { pt: 'ver no mapa ↗', en: 'see on map ↗' };

/** A Google Maps search for the street address, one tap from Street View. Nothing when no street is known. */
export function mapUrl(l: Listing): string | undefined {
  const street = (l.address ?? '').replace(/\s+/g, ' ').trim();
  if (!l.city || !/^(rua|r\.|av|avenida|estrada|estr\.|travessa|trav\.|praça|praca|alameda|rodovia|rod\.|largo|ladeira|praia|beco|boulevard)[\s.]/i.test(street)) return undefined;
  const query = [street.replace(/,?\s*n[.º°]\s*(?=\d)/i, ', '), l.neighbourhood, l.city, 'RJ'].filter(Boolean).join(', ');
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}
