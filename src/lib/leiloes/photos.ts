// Where a picture comes from, said on the picture itself. No DOM here, so node --test can run it.
import type { Lang } from './format';
import type { Listing } from './types';

export type PhotoSource = 'site' | 'caixa' | 'ilustrativa';

const host = (url: string): string => {
  try {
    return new URL(url).hostname;
  } catch {
    return '';
  }
};

export function photoSource(url: string, l: Listing): PhotoSource {
  if (l.photos_illustrative?.includes(url)) return 'ilustrativa';
  return host(url) === 'venda-imoveis.caixa.gov.br' ? 'caixa' : 'site';
}

export const PHOTO_LABEL: Record<PhotoSource, Record<Lang, string>> = {
  site: { pt: 'site', en: 'site' },
  caixa: { pt: 'Caixa', en: 'Caixa' },
  ilustrativa: { pt: 'ilustrativa', en: 'illustrative' },
};

export const PHOTO_NOTE: Record<PhotoSource, Record<Lang, string>> = {
  site: { pt: 'Foto do site do anúncio.', en: 'Photo from the listing’s own page.' },
  // In a sample of 100, nearly all showed the building or the gate from the street, and a few a map.
  caixa: {
    pt: 'Foto da Caixa: costuma mostrar o prédio ou a rua, às vezes só um mapa. Não mostra a unidade por dentro.',
    en: 'Caixa’s photo: it usually shows the building or the street, sometimes only a map, not the inside.',
  },
  ilustrativa: {
    pt: 'O site avisa que a imagem é só ilustrativa: pode não ser deste imóvel.',
    en: 'The site says the image is only illustrative: it may not be this property.',
  },
};

export const SEE_MAP: Record<Lang, string> = { pt: 'ver no mapa ↗', en: 'see on map ↗' };

/** A Google Maps search for the street address, one tap from Street View. Nothing when no street is known. */
export function mapUrl(l: Listing): string | undefined {
  const street = (l.address ?? '').replace(/\s+/g, ' ').trim();
  if (!l.city || !/^(rua|r|av|avenida|estrada|estr?|travessa|trav|tv|praça|praca|pça|pca|alameda|al|rodovia|rod|largo|ladeira|praia|beco|boulevard)[\s.]/i.test(street)) return undefined;
  const query = [street.replace(/,?\s*n[.º°]\s*(?=\d)/i, ', '), l.neighbourhood, l.city, 'RJ'].filter(Boolean).join(', ');
  return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(query)}`;
}
