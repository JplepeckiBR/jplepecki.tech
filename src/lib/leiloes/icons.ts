// The two card icons as data: a main badge for how a property is sold, a small corner mark for who sells it.
// Each one differs in silhouette and in colour, so neither depends on colour alone.
// Own drawings on a 24×24 grid; the Caixa mark is a house with a coin, not the company's logo.
import type { How, Who } from './classify.ts';

export interface Shape {
  d: string;
  /** 'ink' is the badge's colour, 'paper' cuts out of it. */
  fill?: 'ink' | 'paper';
  stroke?: 'ink' | 'paper';
  width?: number;
  dash?: string;
  cap?: 'round' | 'butt';
}
export interface Icon { color: string; shapes: Shape[] }

/** The paper the icons sit on and cut out to (--paper-bright). */
export const PAPER = '#fbfaf6';

const fill = (d: string): Shape => ({ d, fill: 'ink' });
const cut = (d: string): Shape => ({ d, fill: 'paper' });
const line = (d: string, width: number, stroke: Shape['stroke'] = 'paper', cap: Shape['cap'] = 'butt'): Shape => ({ d, stroke, width, cap });
const circle = (x: number, y: number, r: number) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`;

export const HOW_ICONS: Record<How, Icon> = {
  // Octagon, a large gavel.
  judicial: {
    color: '#1f3a68',
    shapes: [
      fill('M7.200 .500h9.600L23.500 7.200v9.600L16.800 23.500H7.200L.500 16.800V7.200Z'),
      line('M10.500 4.500 17.500 11.500', 5.4),
      line('M13 9 5 17', 2.8, 'paper', 'round'),
      cut('M11 16.500h9v4h-9Z'),
    ],
  },
  // A sheet with a folded corner, a small gavel and lines of text: no court, a contract.
  extrajudicial: {
    color: '#8a4b00',
    shapes: [
      fill('M3 .500h12.500L21 6v17.500H3Z'),
      cut('M15 1.500 20 6.500h-5Z'),
      line('M9 4.500 13.800 9.300', 3.6),
      line('M11.400 6.900 6.500 11.800', 2, 'paper', 'round'),
      line('M6 15.500h12M6 19.500h12', 1.8),
    ],
  },
  // Three stacks of offers, each higher than the last.
  licitacao: {
    color: '#6a2c78',
    shapes: [
      fill([[0.5, 2], [8.5, 4], [16.5, 6]].map(([x, n]) =>
        Array.from({ length: n }, (_, i) => `M${x} ${20.2 - i * 3.9}h7v3.1h-7Z`).join('')).join('')),
    ],
  },
  // A clock: the sale closes when the countdown ends.
  online: {
    color: '#00665a',
    shapes: [fill(circle(12, 12, 11.5)), line('M12 4.500V12l5.500 3.500', 2.6, 'paper', 'round')],
  },
  // A price tag.
  direta: {
    color: '#9c1f45',
    shapes: [fill('M1 1h11.500L23.500 12 12 23.500 1 12.500Z'), cut(circle(7, 7, 2.4)), line('M10.500 16.500 16.500 10.500M13.500 18.500l5-5', 1.8)],
  },
  // Dashed, empty: nothing is claimed.
  desconhecido: {
    color: '#5f5b53',
    shapes: [
      { d: circle(12, 12, 10.6), fill: 'paper', stroke: 'ink', width: 1.8, dash: '3.6 2.4' },
      line('M8.700 9.300a3.300 3.300 0 1 1 4.800 2.900c-1.100.600-1.500 1.200-1.500 2.600', 2.4, 'ink', 'round'),
      fill(circle(12, 18.2, 1.5)),
    ],
  },
};

export const WHO_ICONS: Record<Who, Icon | null> = {
  // A house with a C.
  caixa: {
    color: '#1d5a3c',
    shapes: [fill('M12 0 24 10.500V24H0V10.500Z'), line('M16.200 11.800a5.300 5.300 0 1 0 0 7', 3.6)],
  },
  // A bank front: pediment, three columns, step.
  banco: {
    color: '#1e2220',
    shapes: [fill('M12 0 24 7v3H0V7ZM1.500 11.500h4.500v8H1.500ZM9.750 11.500h4.500v8h-4.500ZM18 11.500h4.500v8H18ZM0 20.500h24V24H0Z')],
  },
  // A shield with scales: the court.
  justica: {
    color: '#1f3a68',
    shapes: [
      fill('M0 0h24v11c0 6.500-5 10.800-12 13C5 21.800 0 17.500 0 11Z'),
      line('M12 3v15M4 6h16M8 18.500h8', 2.4),
      cut('M1.800 13 5 6.500 8.200 13a3.200 3.200 0 0 1-6.400 0ZM15.800 13 19 6.500l3.200 6.500a3.200 3.200 0 0 1-6.400 0Z'),
    ],
  },
  // A megaphone in a disc: an auctioneer or private seller.
  leiloeiro: {
    color: '#8a3000',
    shapes: [fill(circle(12, 12, 12)), cut('M4 9.500h4L18 4v16L8 14.500H4Z'), cut('M7 15h3.500l1.500 5.500H8.500Z')],
  },
  desconhecido: null,
};

// The main badge is 24 units; the mark is 12, hanging off its lower right corner.
const VIEW = 30;
const MARK = 'translate(17.5 17.5) scale(.5)';

interface Tree { tag: 'svg' | 'g' | 'path'; attrs: Record<string, string>; children: Tree[] }

const paint = (icon: Icon, value?: Shape['fill']) => (value === 'ink' ? icon.color : value === 'paper' ? PAPER : 'none');

function paths(icon: Icon): Tree[] {
  return icon.shapes.map((s) => ({
    tag: 'path',
    attrs: {
      d: s.d,
      fill: paint(icon, s.fill),
      ...(s.stroke && {
        stroke: paint(icon, s.stroke),
        'stroke-width': String(s.width),
        'stroke-linecap': s.cap ?? 'butt',
        ...(s.dash && { 'stroke-dasharray': s.dash }),
      }),
    },
    children: [],
  }));
}

function tree(how: How, who: Who): Tree {
  const main = HOW_ICONS[how];
  const mark = WHO_ICONS[who];
  const children: Tree[] = [{ tag: 'g', attrs: {}, children: paths(main) }];
  if (mark) {
    children.push({
      tag: 'g',
      attrs: { transform: MARK },
      children: [
        // A paper rim around the silhouette keeps the mark apart from the badge under it.
        { tag: 'path', attrs: { d: mark.shapes[0].d, fill: PAPER, stroke: PAPER, 'stroke-width': '5', 'stroke-linejoin': 'round' }, children: [] },
        ...paths(mark),
      ],
    });
  }
  return {
    tag: 'svg',
    // 35px wide gives a 28px badge and a 14px mark. CSS may resize it.
    attrs: { class: 'lx-icon__svg', viewBox: `0 0 ${VIEW} ${VIEW}`, width: '35', height: '35', 'aria-hidden': 'true', focusable: 'false' },
    children,
  };
}

// Every value is a constant above, so nothing needs escaping.
const markup = ({ tag, attrs, children }: Tree): string =>
  `<${tag}${Object.entries(attrs).map(([k, v]) => ` ${k}="${v}"`).join('')}>${children.map(markup).join('')}</${tag}>`;

/** For Astro, with set:html. Decorative: put the name next to it or on its wrapper. */
export const iconSvg = (how: How, who: Who): string => markup(tree(how, who));

function element({ tag, attrs, children }: Tree): SVGElement {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [name, value] of Object.entries(attrs)) node.setAttribute(name, value);
  node.append(...children.map(element));
  return node;
}

/** For the browser. The words are only in the tooltip and the accessible name, never on screen. */
export function iconNode(how: How, who: Who, label: string): HTMLElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'lx-icon';
  button.title = label;
  button.setAttribute('aria-label', label);
  button.dataset.how = how;
  button.dataset.who = who;
  // Inline so that it needs no stylesheet: a 44px target around the picture.
  button.style.cssText = 'display:inline-grid;place-items:center;flex:none;width:44px;height:44px;padding:0;border:0;background:none;cursor:help';
  button.append(element(tree(how, who)));
  return button;
}

/** The seller's mark alone, for a legend. Empty when the seller is unknown. */
export function markSvg(who: Who): string {
  const mark = WHO_ICONS[who];
  return mark
    ? markup({ tag: 'svg', attrs: { class: 'lx-icon__mark', viewBox: '0 0 24 24', width: '20', height: '20', 'aria-hidden': 'true', focusable: 'false' }, children: paths(mark) })
    : '';
}
