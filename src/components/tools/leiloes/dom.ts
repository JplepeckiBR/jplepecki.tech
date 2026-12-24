// Small DOM helpers. Text only ever goes in as text nodes: the data is not trusted.
import type { Lang } from '../../../lib/leiloes/format';
import { byId } from '../../../lib/leiloes/glossary';
import { t, type Key } from '../../../lib/leiloes/i18n';

type Child = Node | string | number | false | null | undefined;
type Attrs = Record<string, string | number | boolean | undefined | ((event: Event) => void)>;

export function h<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Attrs = {}, ...children: Child[]): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === undefined || value === false) continue;
    if (typeof value === 'function') node.addEventListener(name, value);
    else node.setAttribute(name, value === true ? '' : String(value));
  }
  for (const child of children) {
    if (child !== false && child !== null && child !== undefined && child !== '') node.append(typeof child === 'number' ? String(child) : child);
  }
  return node;
}

/** A word with its translation and meaning one tap away. */
export function term(id: string, lang: Lang, label?: string): HTMLButtonElement {
  const entry = byId.get(id)!;
  return h('button', { type: 'button', class: 'lx-term', 'data-term': id }, label ?? entry[lang]);
}

export function translate(root: ParentNode, lang: Lang): void {
  root.querySelectorAll<HTMLElement>('[data-i18n]').forEach((el) => { el.textContent = t(lang, el.dataset.i18n as Key); });
  root.querySelectorAll<HTMLElement>('[data-i18n-label]').forEach((el) => { el.setAttribute('aria-label', t(lang, el.dataset.i18nLabel as Key)); });
  root.querySelectorAll<HTMLInputElement>('[data-i18n-ph]').forEach((el) => { el.placeholder = t(lang, el.dataset.i18nPh as Key); });
}

export function read<T>(key: string, fallback: T): T {
  try {
    return (JSON.parse(localStorage.getItem(key) ?? 'null') as T | null) ?? fallback;
  } catch {
    return fallback;
  }
}

export function write(key: string, value: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Private mode: nothing is remembered, everything still works.
  }
}

/** One floating box for every glossary term: hover, focus or tap. */
export function initTooltip(getLang: () => Lang): void {
  const tip = document.getElementById('lx-tip')!;
  let owner: HTMLElement | null = null;

  const hide = () => {
    if (!owner) return;
    owner.removeAttribute('aria-describedby');
    owner = null;
    tip.hidePopover?.();
    tip.classList.remove('is-open');
  };

  const show = (button: HTMLElement) => {
    const entry = byId.get(button.dataset.term ?? '');
    if (!entry) return;
    hide();
    owner = button;
    const lang = getLang();
    const other = lang === 'pt' ? 'en' : 'pt';
    tip.replaceChildren(
      h('strong', {}, entry[lang]),
      h('span', { class: 'lx-tip__other', lang: other === 'pt' ? 'pt-BR' : 'en' }, entry[other]),
      h('span', {}, lang === 'pt' ? entry.defPt : entry.defEn),
    );
    button.setAttribute('aria-describedby', tip.id);
    // A modal dialog makes the rest of the page inert, so the box moves inside the one that is open.
    (button.closest('dialog') ?? document.querySelector('[data-lx]')!).append(tip);
    tip.showPopover?.();
    tip.classList.add('is-open');
    place(button);
  };

  const place = (button: HTMLElement) => {
    const at = button.getBoundingClientRect();
    const width = tip.offsetWidth;
    const height = tip.offsetHeight;
    const left = Math.max(8, Math.min(at.left, document.documentElement.clientWidth - width - 8));
    const below = at.bottom + 8;
    tip.style.left = `${left}px`;
    tip.style.top = `${below + height > innerHeight && at.top > height + 8 ? at.top - height - 8 : below}px`;
  };

  const termOf = (target: EventTarget | null) => (target instanceof Element ? target.closest<HTMLElement>('[data-term]') : null);

  document.addEventListener('click', (event) => {
    const button = termOf(event.target);
    if (button) {
      event.preventDefault();
      show(button);
    } else if (!(event.target instanceof Node && tip.contains(event.target))) hide();
  }, true);
  document.addEventListener('focusin', (event) => { const b = termOf(event.target); if (b) show(b); });
  document.addEventListener('focusout', (event) => { if (termOf(event.target)) hide(); });
  document.addEventListener('pointerover', (event) => {
    const b = termOf(event.target);
    if (b && event.pointerType === 'mouse' && b !== owner) show(b);
  });
  document.addEventListener('pointerout', (event) => {
    const b = termOf(event.target);
    if (b && event.pointerType === 'mouse' && document.activeElement !== b) hide();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && owner) {
      event.preventDefault();
      hide();
    }
  });
  document.addEventListener('scroll', () => { if (owner) place(owner); }, { passive: true, capture: true });
}
