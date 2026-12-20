// Her page. The key is the last path segment of the secret link.
import { createTracker, deviceId } from '/her/track.js';
import { textOf } from '/her/texts.js';

const CONSENT_KEY = 'countdown:consent';
let tracker = null;
let preview = false;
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
    headers: { 'x-key': KEY, 'x-device': deviceId(), ...(body ? { 'content-type': 'application/json' } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(String(res.status));
  return res.json();
}

const fmtWhen = new Intl.DateTimeFormat(undefined, { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
// Postmark in Portuguese, like it was really posted in Rio: "28 DEZ".
const fmtPostmark = new Intl.DateTimeFormat('pt-BR', { day: 'numeric', month: 'short', timeZone: 'America/Sao_Paulo' });
let texts = {}; // saved overrides from admin; textOf() falls back to the defaults in texts.js
const T = (key) => textOf(texts, key);
const fillVars = (tpl, vars) => String(tpl).replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));

// Fill every [data-t] element under root; an empty value hides it.
function applyTexts(root = document) {
  for (const el of root.querySelectorAll('[data-t]')) {
    const v = T(el.dataset.t);
    el.textContent = v;
    el.hidden = v === '';
  }
  for (const el of root.querySelectorAll('[data-t-ph]')) el.placeholder = T(el.dataset.tPh);
  // A headline line with its text hidden shouldn't leave the phone icon alone.
  for (const el of root.querySelectorAll('.text-alert')) el.hidden = el.querySelector('[data-t]')?.hidden ?? false;
}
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
    card.video = v;
    if (tracker) tracker.watchVideo(v, entry.id);
  }
  card.opened = true;
}

async function tryOpen(card, password, auto = false) {
  const res = await api('open', { id: card.entry.id, password, auto });
  if (res.status === 'open') {
    save(card.entry.id, password);
    openLetter(card, res.entry);
  } else if (res.status === 'early' && !res.silent) {
    const meta = [fillVars(T('attempt_meta'), { attempt: res.attempt }), res.right_password ? T('right_pw') : '']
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
  applyTexts(el);
  $('article', el).dataset.ribbon = T('ready_ribbon');
  if (!T('show_stamps')) {
    $('.stamp', el).hidden = true;
    $('.postmark', el).hidden = true;
  }
  $('.title', el).textContent = entry.title || T('untitled');
  const pm = Object.fromEntries(fmtPostmark.formatToParts(new Date(entry.unlock_at)).map((x) => [x.type, x.value]));
  $('.pm-date', el).textContent = `${pm.day} ${pm.month.replace('.', '')}`.toUpperCase();
  const input = $('input', el);
  if (!entry.needs_password) {
    input.remove();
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
    else {
      $('#recoupling-clock').textContent = '';
      $('#recoupling [data-t="recoupling_in"]').textContent = T('recoupling_done');
    }
  }
  for (const card of cards.values()) {
    if (card.opened) continue;
    const left = card.entry.unlock_at - now;
    card.el.classList.toggle('ready', left <= 0);
    if (left > 0) renderClock($('.clock', card.el), left);
  }
}

// ---- consent ------------------------------------------------------------------
function storedConsent() {
  try {
    return JSON.parse(localStorage.getItem(CONSENT_KEY) || 'null');
  } catch {
    return null;
  }
}

function startTracking(precise) {
  if (tracker || preview) return;
  tracker = createTracker({ key: KEY, precise });
  for (const card of cards.values()) {
    tracker.watchEnvelope(card.el, card.entry.id);
    if (card.video) tracker.watchVideo(card.video, card.entry.id);
  }
}

const whoChoice = () => document.querySelector('input[name="who"]:checked')?.value || null;

function syncConsentButtons() {
  const ready = Boolean(whoChoice());
  $('#consent-full').disabled = !ready;
  $('#consent-basic').disabled = !ready;
  $('#who-hint').hidden = ready;
}
for (const r of document.querySelectorAll('input[name="who"]')) r.addEventListener('change', syncConsentButtons);

async function saveConsent(choice, precise) {
  const who = whoChoice();
  try {
    localStorage.setItem(CONSENT_KEY, JSON.stringify({ choice, precise, who, at: Date.now() }));
  } catch { /* private mode */ }
  await api('consent', { device_id: deviceId(), choice, precise, who }).catch(() => {});
}

function showConsent() {
  const c = storedConsent();
  $('#consent-precise').checked = Boolean(c?.precise);
  for (const r of document.querySelectorAll('input[name="who"]')) r.checked = r.value === c?.who;
  syncConsentButtons();
  $('#consent').hidden = false;
  document.body.style.overflow = 'hidden';
  $('#consent-full').focus();
}

function closeConsent() {
  $('#consent').hidden = true;
  document.body.style.overflow = '';
}

$('#consent-full').addEventListener('click', async () => {
  const precise = $('#consent-precise').checked;
  $('#consent-full').disabled = true;
  await saveConsent('full', precise);
  closeConsent();
  startTracking(precise);
});

$('#consent-basic').addEventListener('click', async () => {
  $('#consent-basic').disabled = true;
  await saveConsent('basic', false);
  closeConsent();
  // Stop tracking on this page right away; the server already deleted the extra data.
  if (tracker) location.reload();
});

$('#privacy-link').addEventListener('click', showConsent);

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
  preview = Boolean(state.preview);
  // The server's cookie id wins, so this browser and the server always agree on who it is.
  if (state.device_id) {
    try {
      localStorage.setItem('countdown:device', state.device_id);
    } catch { /* private mode */ }
  }
  $('#preview').hidden = !state.admin;
  $('#preview').textContent = preview
    ? 'preview mode · nothing you do here is logged'
    : 'testing mode · your visits are being logged';

  texts = state.settings || {};
  applyTexts();
  $('#loading').hidden = true; // applyTexts filled them; they stay hidden once loaded
  $('#error').hidden = true;
  $('#intro').hidden = !T('show_flight') && !T('title') && !T('intro');
  document.title = T('page_title') || ' ';
  $('#villa').hidden = !T('show_villa');
  $('#flight').hidden = !T('show_flight');
  $('#pair').hidden = !T('show_couple');
  $('[data-t="coupled"]').hidden = !T('show_couple') || T('coupled') === '';
  recouplingAt = Number(texts.recoupling_at) || 0;
  $('#recoupling').hidden = !recouplingAt || T('recoupling_label') === '';
  $('#couple').hidden = false;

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

  const consent = storedConsent();
  if (!consent) showConsent();
  else {
    // Re-send the stored choice so the server always agrees with this device.
    if (!preview) api('consent', { device_id: deviceId(), choice: consent.choice, precise: consent.precise, who: consent.who }).catch(() => {});
    if (consent.choice === 'full') startTracking(consent.precise);
  }
}

main();
