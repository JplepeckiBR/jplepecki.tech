import type { ImageMetadata } from 'astro';
import leiloesShot from '../assets/leiloes-docs/explorar.webp';
import type { ProjectArt } from '../components/objects/ProjectSpecimen.astro';

/** Hand-drawn workbench objects per project slug. Projects not listed appear as a plain paper tag. */
const PROJECT_ART: Record<string, ProjectArt> = {
  'smart-vivarium': 'vivarium',
  talaria: 'talaria',
  'leiloes-screener': 'leiloes',
};

export function projectArt(slug: string): ProjectArt {
  return PROJECT_ART[slug] ?? 'tag';
}

/** Projects that are also a live tool on this site: linked from the project page. */
const PROJECT_LINKS: Record<string, Array<{ href: string; label: string }>> = {
  'leiloes-screener': [
    { href: '/tools/leiloes/', label: 'open the tool' },
    { href: '/tools/leiloes/como-funciona/', label: 'how it works' },
  ],
};

export function projectLinks(slug: string) {
  return PROJECT_LINKS[slug] ?? [];
}

/** A screenshot kept in this repo, used when the Notion page has no cover of its own. */
const PROJECT_SHOTS: Record<string, { asset: ImageMetadata; alt: string }> = {
  'leiloes-screener': { asset: leiloesShot, alt: 'The Leilões Screener list of auction properties with its filters' },
};

export function projectShot(slug: string) {
  return PROJECT_SHOTS[slug];
}
