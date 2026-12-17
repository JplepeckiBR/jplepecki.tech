// Her page. The key is the last path segment of the secret link.
const KEY = decodeURIComponent(location.pathname.split('/').filter(Boolean).pop() || '');
const STORE = 'countdown:opened';

const $ = (sel, el = document) => el.querySelector(sel);
let skew = 0; // server clock minus device clock, so a wrong phone clock doesn't break the countdown
const cards = new Map();

function remember() {
  try { return JSON.parse(localStorage.getItem(STORE) || '{}'); } catch { return {}; }
}
function save(id, password) {
  try {
    const all = remember();
    all[id] = password;
    localStorage.setItem(STORE, JSON.stringify(all));
  } catch { /* private mode: she just retypes */ }
}

async function api(path, body) {
  const res = await fetch(`/api/her/${path}`, {
    method: body ? 'POST' : 'GET',
    headers: { 'x-key': KEY, ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

const fmtWhen = new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
// Postmark in Portuguese, like it was really posted in Rio: "28 DEZ".
const fmtPostmark = new Intl.DateTimeFormat('pt-BR', { day: 'numeric', month: 'short', timeZone: 'America/Sao_Paulo' });
const DEFAULT_VILLA =
  "JP has been sent to Casa Amor: Brazil edition.\nDon't worry, he's only there for the pão de queijo. One envelope a week until he's back in the villa.";
let recouplingAt = 0;

function renderClock(el, ms) {
  const s = Math.max(0, Math.floor(ms / 1000));
  const parts = [
    [Math.floor(s / 86400), 'd'],
    [Math.floor((s % 86400) / 3600), 'h'],
    [Math.floor((s % 3600) / 60), 'm'],
    [s % 60, 's'],
  ];
  // Drop leading zero units so "0d 0h 12m" reads as "12m 04s".
  while (parts.length > 2 && parts[0][0] === 0) parts.shift();
  el.innerHTML = parts
    .map(([v, u], i) => `${i === 0 ? v : String(v).padStart(2, '0')}<span class="unit">${u}</span>`)
    .join('');
}

function showReply(card, kind, text, meta = '') {
  const box = $('.reply', card.el);
  box.classList.toggle('wrong', kind === 'wrong');
  $('.reply-text', box).textContent = text;
  $('.reply-meta', box).textContent = meta;
  box.hidden = false;
  // Restart the drop animation on repeat tries.
  box.style.animation = 'none';
  void box.offsetWidth;
  box.style.animation = '';
}

function openLetter(card, entry) {
  card.el.classList.remove('ready');
  card.el.classList.add('open');
  $('.letter', card.el).hidden = false;
  $('.body', card.el).textContent = entry.body || '';
  if (entry.video) {
    const wrap = $('.video', card.el);
    const v = $('video', wrap);
    v.src = entry.video.url;
    wrap.hidden = false;
  }
  card.opened = true;
}

async function tryOpen(card, password, auto = false) {
  const res = await api('open', { id: card.entry.id, password, auto });
  if (res.status === 'open') {
    save(card.entry.id, password);
    openLetter(card, res.entry);
  } else if (res.status === 'early' && !res.silent) {
    const meta = [`attempt #${res.attempt}`, res.right_password ? 'right password, wrong time' : '']
      .filter(Boolean)
      .join(' · ');
    showReply(card, 'early', res.message, meta);
  } else if (res.status === 'wrong' && !auto) {
    showReply(card, 'wrong', res.message);
  }
  return res.status;
}

function build(entry) {
  const el = $('#tpl-envelope').content.firstElementChild.cloneNode(true);
  const card = { el, entry, opened: false };
  $('.when', el).textContent = fmtWhen.format(new Date(entry.unlock_at));
  $('.title', el).textContent = entry.title || 'Untitled';
  const pm = Object.fromEntries(fmtPostmark.formatToParts(new Date(entry.unlock_at)).map((x) => [x.type, x.value]));
  $('.pm-date', el).textContent = `${pm.day} ${pm.month.replace('.', '')}`.toUpperCase();
  const input = $('input', el);
  if (!entry.needs_password) {
    input.remove();
    $('button', el).textContent = 'Open';
  }
  $('form', el).addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const btn = $('button', el);
    btn.disabled = true;
    try {
      await tryOpen(card, input.isConnected ? input.value : '');
    } catch {
      showReply(card, 'wrong', 'No connection. Try again in a second.');
    } finally {
      btn.disabled = false;
    }
  });
  cards.set(entry.id, card);
  return el;
}

function tick() {
  const now = Date.now() + skew;
  if (recouplingAt) {
    const left = recouplingAt - now;
    if (left > 0) renderClock($('#recoupling-clock'), left);
    else $('#recoupling').innerHTML = '<span class="hash">#recoupling</span> is today';
  }
  for (const card of cards.values()) {
    if (card.opened) continue;
    const left = card.entry.unlock_at - now;
    card.el.classList.toggle('ready', left <= 0);
    if (left > 0) renderClock($('.clock', card.el), left);
  }
}

async function main() {
  let state;
  try {
    state = await api('state');
  } catch {
    $('#loading').hidden = true;
    $('#error').hidden = false;
    return;
  }
  skew = state.now - Date.now();
  $('#loading').hidden = true;

  const { title, intro, signoff, villa_text, recoupling_at } = state.settings;
  $('#intro-title').textContent = title;
  $('#intro-title').hidden = !title;
  $('#intro-text').textContent = intro;
  $('#intro-text').hidden = !intro;
  if (title) document.title = title;

  $('#villa-text').textContent = villa_text || DEFAULT_VILLA;
  $('#villa').hidden = false;
  recouplingAt = Number(recoupling_at) || 0;
  $('#recoupling').hidden = !recouplingAt;

  $('#couple').hidden = false;
  if (signoff) {
    $('#signoff').textContent = signoff;
    $('#signoff').hidden = false;
  }

  const stack = $('#stack');
  for (const entry of state.entries) stack.append(build(entry));
  tick();
  setInterval(tick, 1000);

  // Reopen anything she already unlocked on this phone.
  const saved = remember();
  for (const card of cards.values()) {
    if (!card.entry.unlocked) continue;
    if (!card.entry.needs_password) tryOpen(card, '', true).catch(() => {});
    else if (card.entry.id in saved) tryOpen(card, saved[card.entry.id], true).catch(() => {});
  }

  api('visit', {}).catch(() => {});
}

main();
