// Everything drawn by the video itself, in the site's look: the cutting mat, paper sheets and its fonts.
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ASSETS = path.join(path.dirname(fileURLToPath(import.meta.url)), '../../../src/assets');
const data = (file, type) => `data:${type};base64,${readFileSync(path.join(ASSETS, file)).toString('base64')}`;
const font = (family, file, weight) =>
  `@font-face{font-family:'${family}';src:url(${data(`fonts/${file}.woff2`, 'font/woff2')}) format('woff2');font-weight:${weight}}`;

const CSS = [
  font('Serif', 'source-serif-4-regular', 400), font('Serif', 'source-serif-4-semibold', 600),
  font('Mono', 'jetbrains-mono-regular', 400), font('Mono', 'jetbrains-mono-semibold', 600),
  `*{margin:0;padding:0;box-sizing:border-box}
  html,body{overflow:hidden;background:transparent;color:#1e2220;font-family:Serif}
  .mat{position:absolute;inset:0;background-color:#2e5c48;background-image:url(${data('textures/mat-patina.svg', 'image/svg+xml')}),
    linear-gradient(rgba(255,255,255,.3) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.3) 1px,transparent 1px),
    linear-gradient(rgba(255,255,255,.13) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.13) 1px,transparent 1px);
    background-size:512px 512px,150px 150px,150px 150px,30px 30px,30px 30px}
  .paper{position:absolute;background-color:#f1eee6;background-image:url(${data('textures/paper-grain.svg', 'image/svg+xml')});
    box-shadow:0 2px 3px rgba(0,0,0,.42),0 14px 30px -8px rgba(0,0,0,.45)}
  .mono{font-family:Mono}
  b{font-weight:600}`,
].join('\n');

export const page = (body, script = '') =>
  `<!doctype html><html lang="pt-BR"><meta charset="utf-8"><style>${CSS}</style><body>${body}<script>${script}</script></body></html>`;

// A line never breaks inside "R$ 700 mil".
export const escape = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/R\$ ([\d.,]+)(?: (?=mi))?/g, (all, n) => `R$\u00a0${n}${all.endsWith(' ') ? '\u00a0' : ''}`)
  // A number stays with the word it counts: "5 ficaram", "24 meses".
  .replace(/(?<!R\$\u00a0[\d.,]*)(\d) (?=[a-zà-ú])/g, '$1\u00a0');

/** The two videos: their size, and where the phone's screen sits. Each has its own layout. */
export const FORMATS = {
  '16x9': { width: 1920, height: 1080, phone: { x: 1240, y: 40, w: 557, h: 1000 } },
  '9x16': { width: 1080, height: 1920, phone: { x: 190, y: 626, w: 700, h: 1256 } },
};

export const matHtml = () => page('<div class="mat"></div>');

/** The phone's body with a transparent window where the screen shows. */
export function bezelHtml(format) {
  const { width, height, phone: { x, y, w, h } } = FORMATS[format];
  const b = 16;
  return page(`<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">
    <path fill="#0e1110" fill-rule="evenodd" d="${round(x - b, y - b, w + 2 * b, h + 2 * b, 54)} ${round(x, y, w, h, 38)}"/>
    <path fill="none" stroke="#4a524e" stroke-width="2" d="${round(x - b, y - b, w + 2 * b, h + 2 * b, 54)}"/>
  </svg>`);
}
const round = (x, y, w, h, r) =>
  `M${x + r} ${y}h${w - 2 * r}a${r} ${r} 0 0 1 ${r} ${r}v${h - 2 * r}a${r} ${r} 0 0 1 -${r} ${r}h-${w - 2 * r}a${r} ${r} 0 0 1 -${r} -${r}v-${h - 2 * r}a${r} ${r} 0 0 1 ${r} -${r}z`;

/** The caption beside (16:9) or above (9:16) the phone, with live figures while the slider moves. */
/** The end card shows what the voice says. */
export const LAST_WORDS = 'Antes do lance, leia a matrícula e o edital, que traz as regras da venda.';

/** `moving`: the slider is between two periods, so the sentence about one of them makes way for the figures. */
export function caption(format, { kicker, text, readout, moving }) {
  const tall = format === '9x16';
  const figures = readout ? `
    <div class="mono" style="font-size:${tall ? 30 : 34}px;margin-bottom:6px">venda em <b>${readout.months} meses</b> · ${readout.what}</div>
    <div style="font-size:${tall ? 84 : 104}px;font-weight:600;line-height:1.1;color:${readout.level ? '#1c2320' : readout.short ? '#8f2d1f' : '#1d5a3c'}">≈ ${escape(readout.maximum)}</div>
    <div class="mono" style="font-size:${tall ? 28 : 30}px;margin:6px 0 ${tall ? 16 : 40}px">${readout.label} ${escape(readout.minimum)}</div>` : '';
  const size = tall ? (readout ? 44 : 56) : (readout ? 48 : 64);
  const box = tall ? 'left:50px;width:980px;top:300px;transform:translateY(-50%);padding:34px 50px 38px'
    : 'left:130px;top:50%;transform:translateY(-50%);width:1010px;padding:60px 70px 66px';
  return page(`
    <div class="paper" ${tall ? '' : 'data-beside'} style="${box}">
      <div class="mono" style="font-size:${tall ? 30 : 30}px;color:#1d5a3c;font-weight:600;margin-bottom:${tall ? 16 : 28}px">${escape(kicker)}</div>
      ${figures}
      <div style="font-size:${size}px;line-height:1.22;font-weight:600;text-wrap:balance${moving ? ';visibility:hidden' : ''}">${escape(text)}</div>
    </div>
    ${tall ? '' : '<div class="mono" style="position:absolute;left:130px;bottom:46px;font-size:26px;color:#f4f3ee">jplepecki.tech/tools/leiloes</div>'}`);
}

/** A caption along the bottom, under the drawn scenes. */
export function stripCaption(format, text) {
  const box = format === '9x16' ? 'left:50px;width:980px;top:1450px;height:380px;font-size:60px'
    : 'left:192px;width:1536px;top:870px;height:192px;font-size:50px';
  return page(`<div class="paper" style="${box};display:flex;align-items:center;justify-content:center;padding:0 50px">
    <div style="line-height:1.22;font-weight:600;text-align:center;text-wrap:balance">${escape(text)}</div></div>`);
}

// Shared by the two animated scenes: render(t) places everything for one instant, so capture needs no clock.
const EASE = `const ease=(x)=>{x=Math.min(1,Math.max(0,x));return 1-Math.pow(1-x,3)};
  const put=(id,p,dx,dy,rot)=>{const e=document.getElementById(id);e.style.opacity=p;e.style.transform='translate('+(1-p)*dx+'px,'+(1-p)*dy+'px) rotate('+rot+'deg)'};`;

/** The problem: the homework someone has to do before a bid. `at` holds the two cue starts. */
export function problemHtml(format, at) {
  const tall = format === '9x16';
  // [left, top] of each sheet: side by side on a wide screen, stacked on a tall one.
  const spot = tall ? { slips: [[90, 50], [570, 110], [260, 280]], docs: [90, 520], sums: [150, 985] }
    : { slips: [[120, 110], [200, 340], [100, 570]], docs: [690, 140], sums: [1290, 180] };
  const slips = ['anúncio do leiloeiro', 'anúncio do banco', 'lista da Caixa'].map((name, i) => `<div class="paper" id="s${i}" style="left:${spot.slips[i][0]}px;top:${spot.slips[i][1]}px;width:400px;height:200px;padding:28px">
      <div class="mono" style="font-size:28px">${name}</div>
      ${[310, 240, 280].map((w) => `<div style="height:12px;width:${w}px;background:#c9c5b8;margin-top:22px"></div>`).join('')}</div>`).join('');
  const list = (id, [left, top], width, title, lines) => `<div class="paper" id="${id}" style="left:${left}px;top:${top}px;width:${width}px;padding:${tall ? 32 : 46}px 50px">
      <div style="font-size:52px;font-weight:600;margin-bottom:8px">${title}</div>
      ${lines.map((line, i) => `<div id="${id}${i}" class="mono" style="font-size:36px;border-bottom:2px solid rgba(30,34,32,.22);padding:${tall ? 18 : 24}px 0">${line}</div>`).join('')}</div>`;
  return page(`<div class="mat"></div>${slips}
    ${list('docs', spot.docs, tall ? 900 : 520, 'Documentos', ['edital', 'matrícula', 'ocupação'])}
    ${list('sums', spot.sums, tall ? 840 : 510, 'Contas', ['lance', 'taxas e dívidas', 'reforma'])}`,
  `${EASE}
  const at=${JSON.stringify(at)};
  window.render=(t)=>{
    for(let i=0;i<3;i++)put('s'+i,ease((t+.3-i*.25)/.6),(i%2?1:-1)*140,80,[-4,3,-2][i]);
    put('docs',ease((t-at[0]-1.4)/.6),0,100,1.1);put('sums',ease((t-at[0]-2.8)/.6),0,100,-1.3);
    for(let i=0;i<3;i++){put('docs'+i,ease((t-at[0]-1.9-i*.35)/.4),40,0,0);put('sums'+i,ease((t-at[0]-3.3-i*.35)/.4),40,0,0)}
  };render(0);`);
}

/** The close: the caveat stays on screen, with the address. */
export function closeHtml(format, second) {
  const tall = format === '9x16';
  const box = tall ? 'left:60px;top:400px;width:960px;height:1120px;padding:0 70px' : 'left:210px;top:170px;width:1500px;height:740px;padding:0 100px';
  return page(`<div class="mat"></div>
    <div class="paper" id="card" style="${box};display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:52px">
      <div id="a" style="font-size:${tall ? 92 : 88}px;font-weight:600;line-height:1.15;text-wrap:balance">Estimativas não são garantia.</div>
      <div id="b" style="font-size:${tall ? 62 : 60}px;line-height:1.3;text-wrap:balance">${LAST_WORDS}</div>
      <div style="width:260px;border-top:3px solid #c89b5c;margin-top:16px"></div>
      <div class="mono" id="c" style="font-size:${tall ? 44 : 54}px;font-weight:600;color:#1d5a3c;white-space:nowrap">jplepecki.tech/tools/leiloes</div>
    </div>`,
  `${EASE}
  window.render=(t)=>{put('b',ease((t-${second})/.5),0,24,0);put('c',ease((t-.7)/.5),0,24,0)};render(0);`);
}
