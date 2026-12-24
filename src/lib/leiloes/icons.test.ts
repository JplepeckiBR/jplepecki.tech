import test from 'node:test';
import assert from 'node:assert/strict';
import { HOWS, WHOS } from './classify.ts';
import { HOW_ICONS, PAPER, WHO_ICONS, iconSvg, markSvg, type Icon } from './icons.ts';

const marks = WHOS.filter((w) => w !== 'desconhecido');
const all: Icon[] = [...HOWS.map((h) => HOW_ICONS[h]), ...marks.map((w) => WHO_ICONS[w]!)];

function contrast(a: string, b: string): number {
  const luminance = (hex: string) => [1, 3, 5]
    .map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4))
    .reduce((sum, c, i) => sum + c * [0.2126, 0.7152, 0.0722][i], 0);
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

test('every how and who has an icon, and only an unknown seller has no mark', () => {
  for (const how of HOWS) assert.ok(HOW_ICONS[how].shapes.length, how);
  for (const who of marks) {
    assert.ok(WHO_ICONS[who]?.shapes.length, who);
    assert.ok(markSvg(who).startsWith('<svg'), who);
  }
  assert.equal(WHO_ICONS.desconhecido, null);
  assert.equal(markSvg('desconhecido'), '');
});

test('every combination draws its own picture, with no text in it', () => {
  const drawn = new Set<string>();
  for (const how of HOWS) for (const who of WHOS) {
    const svg = iconSvg(how, who);
    assert.ok(svg.startsWith('<svg') && svg.endsWith('</svg>') && svg.includes('aria-hidden="true"'), `${how} ${who}`);
    assert.doesNotMatch(svg, /<text|<title|undefined|NaN/);
    drawn.add(svg);
  }
  assert.equal(drawn.size, HOWS.length * WHOS.length);
});

test('silhouettes differ and every colour stands out on the paper', () => {
  for (const group of [HOWS.map((h) => HOW_ICONS[h]), marks.map((w) => WHO_ICONS[w]!)]) {
    assert.equal(new Set(group.map((i) => i.shapes[0].d)).size, group.length);
    assert.equal(new Set(group.map((i) => i.color)).size, group.length);
  }
  for (const icon of all) {
    // --paper and the brighter cut-out colour.
    assert.ok(contrast(icon.color, '#f1eee6') >= 3, icon.color);
    assert.ok(contrast(icon.color, PAPER) >= 3, icon.color);
  }
});
