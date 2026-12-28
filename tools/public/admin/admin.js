import qrcode from '/admin/qrcode.mjs';
import { TEXT_GROUPS, textOf } from '/her/texts.js';

// Unlock times are entered and shown in her time zone, wherever JP is editing from.
const HER_TZ = 'America/New_York';
const MY_TZ = Intl.DateTimeFormat().resolvedOptions().timeZone;
const CHUNK = 10 * 1024 * 1024; // R2 needs equal-size parts of at least 5 MB

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];

let state = null;
let seenEvents = Number(localStorage.getItem('countdown:seenEvents') || 0);

// ---------------------------------------------------------------- utilities

async function api(path, { method = 'GET', body, raw } = {}) {
  const res = await fetch(`/api/admin/${path}`, {
    method,
    headers: raw ? {} : body ? { 'content-type': 'application/json' } : {},
    body: raw ?? (body ? JSON.stringify(body) : undefined),
    credentials: 'same-origin',
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== 'login') {
    showLogin();
    throw new Error('Signed out.');
  }
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

let toastTimer;
function toast(msg, error = false) {
  const el = $('#toast');
  el.textContent = msg;
  el.classList.toggle('error', error);
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (el.hidden = true), error ? 5000 : 2200);
}

// Wall-clock parts of a UTC instant in a given zone.
function partsIn(ms, tz) {
  const p = Object.fromEntries(
    new Intl.DateTimeFormat('en-US', {
      timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
    })
      .formatToParts(new Date(ms))
      .map((x) => [x.type, x.value]),
  );
  return { date: `${p.year}-${p.month}-${p.day}`, time: `${p.hour}:${p.minute}`, ...p };
}

function offsetAt(ms, tz) {
  const p = partsIn(ms, tz);
  return Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute) - Math.floor(ms / 60000) * 60000;
}

// "2026-12-28" + "20:00" in Boston -> UTC ms. Second pass handles DST edges.
function zonedToUtc(date, time, tz) {
  const [y, mo, d] = date.split('-').map(Number);
  const [h, mi] = time.split(':').map(Number);
  const guess = Date.UTC(y, mo - 1, d, h, mi);
  let utc = guess - offsetAt(guess, tz);
  const second = guess - offsetAt(utc, tz);
  if (second !== utc) utc = second;
  return utc;
}

const fmt = (ms, tz, opts) => new Intl.DateTimeFormat('en-US', { timeZone: tz, ...opts }).format(new Date(ms));
const fmtShort = (ms, tz) =>
  fmt(ms, tz, { weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });

function relative(ms) {
  const diff = ms - Date.now();
  const s = Math.abs(diff) / 1000;
  const d = Math.floor(s / 86400);
  const h = Math.floor((s % 86400) / 3600);
  const m = Math.floor((s % 3600) / 60);
  const txt = d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${Math.max(1, m)}m`;
  return diff >= 0 ? `in ${txt}` : `${txt} ago`;
}

const mb = (n) => `${(n / 1024 / 1024).toFixed(n > 100 * 1024 * 1024 ? 0 : 1)} MB`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// ---------------------------------------------------------------- auth

let setupMode = false;

async function showLogin() {
  $('#app').hidden = true;
  $('#login').hidden = false;
  try {
    setupMode = (await api('setup')).needsSetup;
  } catch {
    setupMode = false;
  }
  const f = $('#login-form');
  $('#login-title').textContent = setupMode ? 'Set up' : 'Sign in';
  $('#setup-note').hidden = !setupMode;
  $('#confirm-field').hidden = !setupMode;
  f.confirm.required = setupMode;
  f.password.autocomplete = setupMode ? 'new-password' : 'current-password';
  f.password.minLength = setupMode ? 10 : 0;
  $('#pw-label').textContent = setupMode ? 'New admin password' : 'Admin password';
  $('#login-btn').textContent = setupMode ? 'Create password' : 'Sign in';
  f.password.focus();
}

$('#login-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const btn = $('button', e.target);
  $('#login-error').textContent = '';
  if (setupMode && e.target.password.value !== e.target.confirm.value) {
    $('#login-error').textContent = "The two passwords don't match.";
    return;
  }
  btn.disabled = true;
  try {
    await api(setupMode ? 'setup' : 'login', { method: 'POST', body: { password: e.target.password.value } });
    e.target.reset();
    await load();
  } catch (err) {
    $('#login-error').textContent = err.message;
  } finally {
    btn.disabled = false;
  }
});

$('#logout').addEventListener('click', async () => {
  await api('logout', { method: 'POST' }).catch(() => {});
  showLogin();
});

// ---------------------------------------------------------------- tabs

function selectTab(name) {
  for (const b of $$('.tabs button')) b.setAttribute('aria-selected', String(b.dataset.tab === name));
  for (const p of $$('.panel')) p.hidden = p.dataset.panel !== name;
  if (name === 'activity') loadActivity();
  if (name === 'setup') renderSetup();
  if (name === 'page') renderTexts();
  if (name === 'calls') loadCalls().catch((e) => toast(e.message, true));
  history.replaceState(null, '', `#${name}`);
}
for (const b of $$('.tabs button')) b.addEventListener('click', () => selectTab(b.dataset.tab));

// ---------------------------------------------------------------- envelopes

function statusOf(entry, nextId) {
  if (entry.events.open) return ['opened', 'opened'];
  if (entry.unlock_at <= Date.now()) return ['ready', 'next'];
  if (entry.id === nextId) return ['next', 'next'];
  return ['sealed', ''];
}

function renderHead(li, entry, nextId) {
  const [label, cls] = statusOf(entry, nextId);
  const status = $('.status', li);
  status.textContent = label;
  status.className = `status mono ${cls}`;
  $('.entry-title', li).textContent = entry.title || 'Untitled envelope';
  $('.entry-when', li).textContent = `${fmtShort(entry.unlock_at, HER_TZ)} · ${relative(entry.unlock_at)}`;
  const flags = [];
  flags.push(mediaSummary(entry.media) || '<span class="warn">no photos or videos</span>');
  flags.push(entry.password ? `pw “${escapeHtml(entry.password)}”` : 'no password');
  if (entry.events.early) flags.push(`<span class="warn">${entry.events.early} early ${entry.events.early === 1 ? 'try' : 'tries'}</span>`);
  if (entry.events.wrong) flags.push(`${entry.events.wrong} wrong`);
  $('.entry-flags', li).innerHTML = flags.join(' · ');
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
}

function fillEditor(form, entry) {
  const { date, time } = partsIn(entry.unlock_at, HER_TZ);
  form.title.value = entry.title;
  form.date.value = date;
  form.time.value = time;
  form.password.value = entry.password;
  form.body.value = entry.body;
  form.early_message.value = entry.early_message;
  form.wrong_message.value = entry.wrong_message;
  updateLocalHint(form);
  setDirty(form, false);
}

function updateLocalHint(form) {
  const hint = $('.local-time', form);
  if (!form.date.value || !form.time.value) return (hint.textContent = '');
  const ms = zonedToUtc(form.date.value, form.time.value, HER_TZ);
  const bits = [relative(ms)];
  if (offsetAt(ms, MY_TZ) !== offsetAt(ms, HER_TZ)) bits.unshift(`= ${fmtShort(ms, MY_TZ)} your time`);
  hint.textContent = bits.join(' · ');
}

function setDirty(form, dirty) {
  form.dataset.dirty = dirty ? '1' : '';
  $('.dirty', form).hidden = !dirty;
}

function readEditor(form) {
  return {
    title: form.title.value.trim(),
    unlock_at: zonedToUtc(form.date.value, form.time.value, HER_TZ),
    password: form.password.value.trim(),
    body: form.body.value,
    early_message: form.early_message.value.trim(),
    wrong_message: form.wrong_message.value.trim(),
  };
}

const isPhoto = (m) => m.type.startsWith('image/');
const count = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
function mediaSummary(media) {
  const photos = media.filter(isPhoto).length;
  const videos = media.length - photos;
  return [photos && count(photos, 'photo'), videos && count(videos, 'video')].filter(Boolean).join(' · ');
}

const entryEl = (id) => $(`.entry[data-id="${id}"]`);

// Looks the envelope up by id each time: saving rebuilds the list while uploads keep running.
function setMedia(entryId, media) {
  const entry = current(entryId);
  if (!entry) return;
  entry.media = media;
  const li = entryEl(entryId);
  if (!li) return;
  renderHead(li, entry, nextIdOf());
  // Links are only fetched when the envelope is opened; until then there's nothing to draw.
  if (media.every((m) => m.url)) renderTiles(li, entry);
}

async function showMedia(entryId) {
  if (!current(entryId).media.length) return setMedia(entryId, []);
  const { media } = await api(`entries/${entryId}/media`);
  setMedia(entryId, media);
}

function renderTiles(li, entry) {
  const { media } = entry;
  const total = media.reduce((n, m) => n + (m.size || 0), 0);
  $('.media-note', li).textContent = media.length
    ? `${mediaSummary(media)} · ${mb(total)}. She sees them in this order.`
    : 'Nothing here yet. Pick as many photos and videos as you want at once.';
  $('.file-label', li).textContent = media.length ? 'Add more' : 'Add photos & videos';
  const grid = $('.tiles', li);
  const old = new Map($$('.tile', grid).map((t) => [Number(t.dataset.id), t]));
  grid.replaceChildren(
    ...media.map((m, i) => {
      // Reuse tiles so a playing video or loaded photo doesn't reload after every upload.
      const tile = old.get(m.id) || buildTile(m, entry.id);
      $('.earlier', tile).disabled = i === 0;
      $('.later', tile).disabled = i === media.length - 1;
      $('.tile-n', tile).textContent = i + 1;
      return tile;
    }),
  );
}

function buildTile(m, entryId) {
  const li = document.createElement('li');
  li.className = 'tile';
  li.dataset.id = m.id;
  const view = document.createElement(isPhoto(m) ? 'img' : 'video');
  if (isPhoto(m)) {
    view.loading = 'lazy';
    view.alt = '';
    view.src = m.url;
  } else {
    view.controls = true;
    view.playsInline = true;
    view.preload = 'metadata';
    view.src = `${m.url}#t=0.05`;
  }
  const bar = document.createElement('div');
  bar.className = 'tile-bar';
  bar.innerHTML = `<button type="button" class="earlier" aria-label="Move earlier">←</button>
    <span class="tile-n mono"></span>
    <button type="button" class="later" aria-label="Move later">→</button>
    <button type="button" class="remove" aria-label="Remove">×</button>`;
  li.append(view, bar);

  const move = async (step) => {
    const before = current(entryId).media;
    const i = before.findIndex((x) => x.id === m.id);
    const next = [...before];
    if (!next[i + step]) return;
    [next[i], next[i + step]] = [next[i + step], next[i]];
    setMedia(entryId, next);
    try {
      const res = await api(`entries/${entryId}/media`, { method: 'PUT', body: { ids: next.map((x) => x.id) } });
      const pos = new Map(res.media.map((x) => [x.id, x.position]));
      for (const x of current(entryId).media) x.position = pos.get(x.id) ?? x.position;
    } catch (err) {
      setMedia(entryId, before);
      toast(err.message, true);
    }
  };
  $('.earlier', li).addEventListener('click', () => move(-1));
  $('.later', li).addEventListener('click', () => move(1));
  $('.remove', li).addEventListener('click', async () => {
    if (!confirm(`Remove this ${isPhoto(m) ? 'photo' : 'video'}? The file is deleted.`)) return;
    try {
      await api(`media/${m.id}`, { method: 'DELETE' });
      setMedia(entryId, current(entryId).media.filter((x) => x.id !== m.id));
      toast('Removed');
    } catch (err) {
      toast(err.message, true);
    }
  });
  return li;
}

function buildEntry(entry, nextId) {
  const li = $('#tpl-entry').content.firstElementChild.cloneNode(true);
  li.dataset.id = entry.id;
  const head = $('.entry-head', li);
  const form = $('.editor', li);
  renderHead(li, entry, nextId);
  fillEditor(form, entry);

  head.addEventListener('click', () => {
    const open = form.hidden;
    form.hidden = !open;
    head.setAttribute('aria-expanded', String(open));
    li.classList.toggle('expanded', open);
    if (open) showMedia(entry.id).catch((e) => toast(e.message, true));
  });

  form.addEventListener('input', (e) => {
    if (e.target.type === 'file' || e.target.name === 'shrink') return;
    setDirty(form, true);
    if (e.target.name === 'date' || e.target.name === 'time') updateLocalHint(form);
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = $('button[type=submit]', form);
    btn.disabled = true;
    try {
      const { entry: saved } = await api(`entries/${entry.id}`, { method: 'PUT', body: readEditor(form) });
      Object.assign(current(entry.id), saved);
      setDirty(form, false);
      toast('Saved');
      renderList({ keepOpen: entry.id });
    } catch (err) {
      toast(err.message, true);
    } finally {
      btn.disabled = false;
    }
  });

  $('.delete', form).addEventListener('click', async () => {
    const e = current(entry.id);
    if (!confirm(`Delete “${e.title || 'Untitled envelope'}”${e.media.length ? ` and its ${mediaSummary(e.media).replace(' · ', ' and ')}` : ''}? This can't be undone.`)) return;
    try {
      await api(`entries/${entry.id}`, { method: 'DELETE' });
      state.entries = state.entries.filter((x) => x.id !== entry.id);
      dropUploads(entry.id);
      renderList();
      toast('Deleted');
    } catch (err) {
      toast(err.message, true);
    }
  });

  $('input[type=file]', form).addEventListener('change', (e) => {
    const files = [...e.target.files]; // copy first: clearing the input empties the live list
    e.target.value = '';
    addUploads(entry.id, files);
  });
  form.shrink.checked = shrinkOn();
  form.shrink.addEventListener('change', () => {
    try { localStorage.setItem('countdown:shrink', form.shrink.checked ? '1' : '0'); } catch { /* private mode */ }
    for (const box of $$('input[name=shrink]')) box.checked = form.shrink.checked;
  });
  renderUploads(entry.id, li);

  return li;
}

const current = (id) => state.entries.find((x) => x.id === id);
const nextIdOf = () => state.entries.find((e) => e.unlock_at > Date.now())?.id;

function renderList({ keepOpen } = {}) {
  const list = $('#list');
  const nextId = nextIdOf();
  list.replaceChildren(...state.entries.map((e) => buildEntry(e, nextId)));
  const empty = state.entries.length === 0;
  $('#empty').hidden = !empty;
  $('#add-entry').hidden = empty;
  if (empty) {
    const plan = $('#plan-form');
    if (!plan.date.value) plan.date.value = partsIn(Date.now() + 86400000, HER_TZ).date;
  }
  if (keepOpen) $(`.entry[data-id="${keepOpen}"] .entry-head`)?.click();
}

$('#plan-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target;
  const btn = $('button', f);
  btn.disabled = true;
  try {
    const count = Math.min(12, Math.max(1, Number(f.count.value)));
    const [y, m, d] = f.date.value.split('-').map(Number);
    for (let i = 0; i < count; i++) {
      // Step by calendar days in her zone so DST doesn't shift the hour.
      const day = new Date(Date.UTC(y, m - 1, d + i * 7)).toISOString().slice(0, 10);
      const { entry } = await api('entries', {
        method: 'POST',
        body: { title: i === 0 ? 'Open me first' : `Week ${i}`, unlock_at: zonedToUtc(day, f.time.value, HER_TZ) },
      });
      state.entries.push(entry);
    }
    state.entries.sort((a, b) => a.unlock_at - b.unlock_at);
    renderList();
    toast(`${count} envelopes created`);
  } catch (err) {
    toast(err.message, true);
  } finally {
    btn.disabled = false;
  }
});

$('#add-entry').addEventListener('click', async () => {
  const last = state.entries.at(-1);
  const unlock_at = last ? last.unlock_at + 7 * 86400000 : Date.now() + 86400000;
  try {
    const { entry } = await api('entries', { method: 'POST', body: { title: '', unlock_at } });
    state.entries.push(entry);
    state.entries.sort((a, b) => a.unlock_at - b.unlock_at);
    renderList({ keepOpen: entry.id });
    $(`.entry[data-id="${entry.id}"]`).scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (err) {
    toast(err.message, true);
  }
});

// ---------------------------------------------------------------- upload

// One queue for all envelopes. Up to 4 parts travel at once, whatever file they belong to:
// each part ends with a wait for the server's answer, and with only one in the air the
// connection sits idle during every one of those waits. A failed file never stops the rest.
let uploads = []; // { id, entryId, file, position, state: 'waiting' | 'active' | 'failed', pct, text }
const MAX_PARTS = 4;
const MAX_PHOTOS = 3;
const MAX_VIDEOS = 1; // the phone has one video chip, and one video already fills all 4 slots
let doneCount = 0;
let wakeLock = null;

function shrinkOn() {
  try { return localStorage.getItem('countdown:shrink') !== '0'; } catch { return true; }
}

// Lets `max` jobs run at once; the rest wait in line.
function limiter(max) {
  let free = max;
  const line = [];
  return async (fn) => {
    if (free > 0) free--;
    else await new Promise((go) => line.push(go));
    try {
      return await fn();
    } finally {
      if (line.length) line.shift()();
      else free++;
    }
  };
}
const partSlot = limiter(MAX_PARTS);
const photoSlot = limiter(1); // decoding several 48 MP photos together can crash Safari
let uploadId = 0;

const VIDEO_EXT = /\.(mov|mp4|m4v|webm)$/i;
const PHOTO_EXT = /\.(jpe?g|png|webp|gif|heic|heif|avif)$/i;
const isVideoFile = (f) => f.type.startsWith('video/') || (!f.type && VIDEO_EXT.test(f.name));
const isPhotoFile = (f) => (f.type.startsWith('image/') && !/svg/.test(f.type)) || (!f.type && PHOTO_EXT.test(f.name));

function addUploads(entryId, files) {
  const good = files.filter((f) => (isVideoFile(f) || isPhotoFile(f)) && f.size <= 4 * 1024 ** 3);
  const bad = files.length - good.length;
  if (bad) toast(`${count(bad, 'file')} skipped: only photos and videos up to 4 GB`, true);
  // Files finish in any order, so each gets its place now: she sees them in the order picked.
  let position = Math.max(
    0,
    ...(current(entryId)?.media || []).map((m) => m.position || 0),
    ...uploads.filter((u) => u.entryId === entryId).map((u) => u.position),
  );
  for (const file of good) {
    uploads.push({ id: ++uploadId, entryId, file, position: ++position, state: 'waiting', pct: 0, text: 'waiting' });
  }
  renderUploads(entryId);
  runQueue();
}

function dropUploads(entryId) {
  uploads = uploads.filter((u) => u.entryId !== entryId || u.state === 'active');
}

function renderUploads(entryId, li = entryEl(entryId)) {
  if (!li) return;
  const mine = uploads.filter((u) => u.entryId === entryId);
  const box = $('.uploads', li);
  box.hidden = mine.length === 0;
  $('.uploads-note', box).hidden = !mine.some((u) => u.state !== 'failed');
  $('.uploads-list', box).replaceChildren(
    ...mine.map((u) => {
      const row = document.createElement('li');
      row.className = `upload ${u.state}`;
      row.innerHTML = `<p class="upload-name"></p><p class="mono progress-text"></p>
        <div class="progress"><div class="bar"></div></div>`;
      $('.upload-name', row).textContent = u.file.name;
      if (u.state === 'failed') {
        const acts = document.createElement('div');
        acts.className = 'actions-row';
        acts.innerHTML = '<button type="button" class="btn small">Try again</button><button type="button" class="btn small ghost">Dismiss</button>';
        const [retry, dismiss] = $$('button', acts);
        retry.addEventListener('click', () => {
          Object.assign(u, { state: 'waiting', pct: 0, text: 'waiting' });
          renderUploads(entryId);
          runQueue();
        });
        dismiss.addEventListener('click', () => {
          uploads = uploads.filter((x) => x !== u);
          u.sender?.abort();
          renderUploads(entryId);
        });
        row.append(acts);
      }
      u.row = row;
      paintUpload(u);
      return row;
    }),
  );
}

function paintUpload(u) {
  if (!u.row) return;
  $('.bar', u.row).style.width = `${u.pct}%`;
  $('.progress-text', u.row).textContent = u.text;
}

async function keepAwake() {
  // iOS pauses uploads when the screen locks. The lock is lost whenever the tab is hidden.
  if (wakeLock && !wakeLock.released) return;
  try { wakeLock = await navigator.wakeLock?.request('screen'); } catch { /* not supported */ }
}
document.addEventListener('visibilitychange', () => {
  if (document.visibilityState === 'visible' && uploads.some((u) => u.state === 'active')) keepAwake();
});

function runQueue() {
  const active = (test) => uploads.filter((u) => u.state === 'active' && test(u.file)).length;
  const next = (test) => uploads.find((u) => u.state === 'waiting' && test(u.file));
  for (const [test, max] of [[(f) => !isVideoFile(f), MAX_PHOTOS], [isVideoFile, MAX_VIDEOS]]) {
    for (let u; active(test) < max && (u = next(test)); ) runOne(u);
  }
  if (uploads.some((u) => u.state === 'active')) return void keepAwake();
  wakeLock?.release?.().catch?.(() => {});
  wakeLock = null;
  const failed = uploads.filter((u) => u.state === 'failed').length;
  if (failed) toast(`${doneCount} uploaded, ${failed} failed`, true);
  else if (doneCount) toast(`${count(doneCount, 'file')} uploaded`);
  doneCount = 0;
}

async function runOne(u) {
  u.state = 'active';
  renderUploads(u.entryId);
  try {
    const { key, media } = await sendFile(u);
    uploads = uploads.filter((x) => x !== u);
    const entry = current(u.entryId);
    const added = media.find((m) => m.key === key);
    // Add only the new file: with several finishing together, an older reply could
    // otherwise overwrite a newer list.
    if (entry && added) {
      setMedia(u.entryId, [...entry.media.filter((m) => m.id !== added.id), added].sort((a, b) => a.position - b.position || a.id - b.id));
    }
    doneCount++;
  } catch (err) {
    u.state = 'failed';
    u.pct = 0;
    u.text = err.message;
  }
  if (!current(u.entryId)) uploads = uploads.filter((x) => x !== u); // envelope deleted meanwhile
  renderUploads(u.entryId);
  runQueue();
}

async function withRetry(u, what, fn) {
  for (let attempt = 1; ; attempt++) {
    try {
      return await fn();
    } catch (err) {
      if (attempt >= 5 || err.message === 'Signed out.') throw err;
      u.text = `connection hiccup, retrying ${what} (${attempt}/4)…`;
      paintUpload(u);
      await sleep(1500 * attempt);
    }
  }
}

// fetch() can't report upload progress, XMLHttpRequest can.
function putPart(query, blob, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    let stall;
    // Phones that switch networks can leave a request hanging forever.
    const alive = () => {
      clearTimeout(stall);
      stall = setTimeout(() => xhr.abort(), 60000);
    };
    const fail = (msg) => {
      clearTimeout(stall);
      onProgress(0);
      reject(new Error(msg));
    };
    xhr.open('PUT', `/api/admin/upload/part?${query}`);
    xhr.upload.onprogress = (e) => {
      alive();
      onProgress(e.loaded);
    };
    xhr.onerror = () => fail('Connection lost.');
    xhr.onabort = () => fail('Connection stalled.');
    xhr.onload = () => {
      let data = {};
      try { data = JSON.parse(xhr.responseText); } catch { /* error page */ }
      if (xhr.status === 401) {
        showLogin();
        return fail('Signed out.');
      }
      if (xhr.status !== 200) return fail(data.error || `Request failed (${xhr.status})`);
      clearTimeout(stall);
      onProgress(blob.size);
      resolve(data);
    };
    alive();
    xhr.send(blob);
  });
}

// One file on its way to R2. Remembers finished parts, so "Try again" continues from there.
function createSender(u, name, type) {
  const parts = new Map(); // n -> receipt from R2
  const sent = new Map(); // n -> bytes sent
  let started = null;
  let dead = false;
  const sender = {
    onBytes: () => {},
    bytes: () => [...sent.values()].reduce((a, b) => a + b, 0),
    async start() {
      dead = false;
      started ||= await withRetry(u, 'start', () =>
        api('upload/start', { method: 'POST', body: { entryId: u.entryId, filename: name, type } }),
      );
    },
    send: (n, blob) =>
      partSlot(async () => {
        if (parts.has(n)) return;
        if (dead) throw new Error('Upload stopped.');
        try {
          const q = new URLSearchParams({ ...started, n: String(n) });
          parts.set(n, await withRetry(u, `part ${n}`, () =>
            putPart(q, blob, (b) => {
              sent.set(n, b);
              sender.onBytes();
            }),
          ));
        } catch (err) {
          dead = true; // the other parts of this file stop too
          err.network = true;
          throw err;
        }
      }),
    async finish(dims) {
      u.text = 'finishing…';
      paintUpload(u);
      const list = [...parts].sort((a, b) => a[0] - b[0]).map(([, p]) => p);
      const res = await withRetry(u, 'finish', () =>
        api('upload/complete', { method: 'POST', body: { ...started, parts: list, entryId: u.entryId, position: u.position, ...dims } }),
      );
      return { key: started.key, media: res.media };
    },
    abort() {
      dead = true;
      if (started) api('upload/abort', { method: 'POST', body: started }).catch(() => {});
    },
  };
  return sender;
}

const mbps = (bytes, ms) => `${((bytes * 8) / 1e6 / Math.max(0.5, ms / 1000)).toFixed(1)} Mbps`;

async function sendFile(u) {
  if (!u.ready) {
    u.text = 'preparing…';
    paintUpload(u);
    if (isVideoFile(u.file)) {
      if (shrinkOn()) {
        const res = await sendShrunk(u);
        if (res) return res;
      }
      u.ready = await prepareVideo(u.file);
    } else u.ready = await photoSlot(() => preparePhoto(u.file));
  }
  const { blob, name, type, width, height } = u.ready;
  const sender = (u.sender ||= createSender(u, name, type));
  await sender.start();
  const t0 = Date.now();
  const before = sender.bytes();
  sender.onBytes = () => {
    const sent = Math.min(sender.bytes(), blob.size);
    const ms = Date.now() - t0;
    const eta = Math.round(((blob.size - sent) * ms) / Math.max(1, sent - before) / 1000);
    u.pct = (sent / blob.size) * 100;
    u.text = `${mb(sent)} of ${mb(blob.size)} · ${mbps(sent - before, ms)}`;
    if (sent < blob.size && ms > 3000) u.text += ` · ${eta > 60 ? `${Math.ceil(eta / 60)} min` : `${eta}s`} left`;
    paintUpload(u);
  };
  const jobs = [];
  for (let n = 1; n <= Math.max(1, Math.ceil(blob.size / CHUNK)); n++) {
    jobs.push(sender.send(n, blob.slice((n - 1) * CHUNK, n * CHUNK)));
  }
  // Wait for every part to settle, so a retry never races parts that are still going.
  const failed = (await Promise.allSettled(jobs)).filter((r) => r.status === 'rejected').map((r) => r.reason);
  if (failed.length) throw failed.find((e) => e.network) || failed[0];
  return sender.finish({ width, height });
}

// Shrinks and uploads at the same time. Returns null when the original should go up instead:
// already small, unsupported browser, or anything going wrong while converting.
async function sendShrunk(u) {
  let sender;
  try {
    const { planShrink, shrink } = await import('/admin/shrink.js');
    const plan = await planShrink(u.file);
    if (!plan) return null;
    sender = createSender(u, 'video.mp4', 'video/mp4');
    await sender.start();
    let progress = 0;
    let made = 0;
    const t0 = Date.now();
    const paint = () => {
      const sent = Math.min(sender.bytes(), made);
      // Size of the finished file, estimated from what's been made so far.
      const total = progress ? made / progress : u.file.size;
      // Half the bar is shrinking, half is sending, so it moves from the first second.
      u.pct = progress * 50 + Math.min(50, (sent / total) * 50);
      u.text = progress < 1
        ? `shrinking ${Math.floor(progress * 100)}% · ${mb(sent)} sent`
        : `${mb(sent)} of ${mb(made)} · was ${mb(u.file.size)} · ${mbps(sent, Date.now() - t0)}`;
      paintUpload(u);
    };
    sender.onBytes = paint;
    const dims = await shrink(plan, {
      partSize: 5 * 1024 * 1024, // R2's minimum, so sending starts early
      sendPart: (blob, n) => sender.send(n, blob),
      onProgress: (p, bytes) => {
        progress = p;
        made = bytes;
        paint();
      },
    });
    return await sender.finish(dims);
  } catch (err) {
    sender?.abort();
    if (err.network || err.message === 'Signed out.') throw err;
    console.warn('Shrinking failed, sending the original:', err);
    return null;
  }
}

// Photos are redrawn as JPEG, at most 2400 px on the long side. That turns iPhone HEIC into
// something every phone can show, drops the GPS position hidden in the file, and cuts a 5 MB
// photo to well under 1 MB. GIFs go up untouched or they'd stop moving.
const PHOTO_MAX = 2400;
async function preparePhoto(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = new Image();
    img.src = url;
    try {
      await img.decode();
    } catch {
      throw new Error("This browser can't read that photo. If it's an iPhone HEIC file, upload it from your iPhone.");
    }
    const { naturalWidth: w, naturalHeight: h } = img; // already includes the camera's rotation
    if (file.type === 'image/gif') return { blob: file, name: file.name, type: file.type, width: w, height: h };
    const scale = Math.min(1, PHOTO_MAX / Math.max(w, h));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(w * scale);
    canvas.height = Math.round(h * scale);
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#fff'; // JPEG has no transparency
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    const { width, height } = canvas;
    const blob = await new Promise((r) => canvas.toBlob(r, 'image/jpeg', 0.86));
    canvas.width = canvas.height = 0; // iOS is slow to free canvas memory; a big batch would run out
    if (!blob) throw new Error("Couldn't process that photo.");
    return { blob, name: 'photo.jpg', type: 'image/jpeg', width, height };
  } finally {
    URL.revokeObjectURL(url);
  }
}

// Videos go up as they are. The size only reserves the right space on her page, so it's optional.
async function prepareVideo(file) {
  const type = file.type || (/\.mov$/i.test(file.name) ? 'video/quicktime' : /\.webm$/i.test(file.name) ? 'video/webm' : 'video/mp4');
  const url = URL.createObjectURL(file);
  const v = document.createElement('video');
  const dims = await new Promise((resolve) => {
    v.preload = 'metadata';
    v.muted = true;
    v.onloadedmetadata = () => resolve({ width: v.videoWidth, height: v.videoHeight });
    v.onerror = () => resolve({});
    setTimeout(() => resolve({}), 4000);
    v.src = url;
  });
  v.removeAttribute('src');
  URL.revokeObjectURL(url);
  return { blob: file, name: file.name, type, ...dims };
}

// ---------------------------------------------------------------- activity

const KIND = {
  visit: ['Opened the page', ''],
  early: ['Tried too early', 'early'],
  wrong: ['Wrong password', 'wrong'],
  open: ['Opened', 'open'],
};

// ---- devices: who's been here ---------------------------------------------------------
const WHO = { her: 'says: girlfriend', friend: 'says: a friend' };
function displayName(nickname, who, label) {
  if (nickname) return nickname;
  if (who === 'her') return `Girlfriend? (${label || 'device'})`;
  if (who === 'friend') return `A friend (${label || 'device'})`;
  return label || 'Unknown device';
}

async function loadDevices() {
  const { devices } = await api('devices');
  const box = $('#devices');
  const testing = state.settings.log_admin === '1';
  box.innerHTML = `<div class="an-card"><h3>Who's been here</h3>
    <p class="muted">Each phone or browser that opened her page. Name them so every log line shows who it was. A device you don't recognise means someone else opened the link.</p>
    <label class="consent-check testing"><input type="checkbox" id="log-admin" ${testing ? 'checked' : ''}>
      <span>Testing mode: log my own visits too. Your signed-in devices count like hers. Turn off before you give her the QR.</span></label>
    ${devices.length ? '' : '<p class="muted">No devices yet.</p>'}
    ${devices
      .map(
        (d) => `<div class="dev-row" data-id="${escapeHtml(d.device_id)}">
        <form class="dev-name"><input name="nickname" maxlength="60" placeholder="Name this device, e.g. Lilly's iPhone" value="${escapeHtml(d.nickname || '')}"><button class="btn small" type="submit">Save</button></form>
        <p>${d.is_admin ? '<span class="who-pill you">you (admin)</span>' : d.who ? `<span class="who-pill ${d.who}">${WHO[d.who]}</span>` : '<span class="who-pill">didn\'t say</span>'}
          ${d.choice ? `<span class="consent-pill ${d.choice}">${d.choice === 'full' ? 'track everything' : 'basics'}</span>` : ''}</p>
        ${kv([
          ['device', d.label],
          ['first seen', when(d.first_seen)],
          ['last seen', when(d.last_seen)],
          ['activity', `${d.visits} visits · ${d.opened} opened · ${d.early} early · ${d.wrong} wrong`],
        ])}</div>`,
      )
      .join('')}</div>`;
  $('#log-admin').addEventListener('change', async (e) => {
    const value = e.target.checked ? '1' : '';
    try {
      await api('settings', { method: 'PUT', body: { log_admin: value } });
      state.settings.log_admin = value;
      toast(value ? 'Testing mode on: your visits are logged' : 'Testing mode off');
    } catch (err) {
      e.target.checked = !e.target.checked;
      toast(err.message, true);
    }
  });
  for (const form of box.querySelectorAll('.dev-name')) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const id = form.closest('.dev-row').dataset.id;
      try {
        await api(`devices/${encodeURIComponent(id)}`, { method: 'PUT', body: { nickname: form.nickname.value } });
        toast('Saved');
        loadActivity();
      } catch (err) {
        toast(err.message, true);
      }
    });
  }
}

// ---- opt-in analytics ----------------------------------------------------------------
const dur = (ms) => {
  const s = Math.round(ms / 1000);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  if (m < 60) return `${m}m ${String(s % 60).padStart(2, '0')}s`;
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, '0')}m`;
};
const when = (ms) => fmt(ms, MY_TZ, { weekday: 'short', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const kv = (pairs) =>
  `<dl class="kv">${pairs
    .filter(([, v]) => v !== null && v !== undefined && v !== '')
    .map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(String(v))}</dd>`)
    .join('')}</dl>`;

function deviceName(info) {
  if (!info) return 'Unknown device';
  const model = info.ua_hints?.model;
  return model ? `${model} · ${info.device || ''}` : info.device || 'Unknown device';
}
function place(net) {
  if (!net) return null;
  return [net.city, net.region, net.country].filter(Boolean).join(', ') || null;
}

// Phones hand out different things. Say so, or a missing line looks like a bug.
const isApple = (label) => /iPhone|iPad|Safari/.test(label || '');
function missing(label, chrome = 'not shared by this browser') {
  return isApple(label) ? 'Apple never shares this with websites' : chrome;
}
function browserVersion(ua = '') {
  const m = ua.match(/(?:Version|CriOS|FxiOS|Chrome|Firefox|Edg)\/(\d+(?:\.\d+)?)/);
  return m ? m[1] : '';
}
// Shared by her Activity tab and the Calls tab. `i` is the device info, `net` what Cloudflare knows.
function deviceRows(i, net, label) {
  return [
    ['area', place(net) || 'unknown'],
    ['network', net?.isp],
    ['screen', i.screen ? `${i.screen.w}×${i.screen.h} @${i.screen.dpr}x` : null],
    ['model', i.ua_hints?.model || missing(label)],
    ['browser', [label, browserVersion(i.ua_full || net?.ua_full)].filter(Boolean).join(' ')],
    ['os version', i.ua_hints?.platformVersion ? `${i.ua_hints.platform} ${i.ua_hints.platformVersion}` : missing(label)],
    ['language', (i.languages || []).join(', ')],
    ['time zone', i.tz],
    ['battery', i.battery ? `${i.battery.level}%${i.battery.charging ? ' · charging' : ''}` : missing(label)],
    ['connection', i.connection ? [i.connection.type, i.connection.effective].filter(Boolean).join(' · ') : missing(label)],
    ['theme', i.dark === undefined ? null : i.dark ? 'dark mode' : 'light mode'],
  ];
}
function preciseText(geo, asked) {
  if (geo?.lat) return `${geo.lat.toFixed(4)}, ${geo.lon.toFixed(4)} (±${geo.accuracy_m} m)`;
  if (!asked) return "she didn't tick the location box";
  if (geo?.reason === 'blocked') return 'she ticked the box, then the phone said no';
  if (geo?.reason) return `the phone couldn't find it (${geo.reason})`;
  return 'ticked, not received yet; asks again on her next visit';
}

async function loadAnalytics() {
  const a = await api('analytics');
  const out = [];
  const nameOf = (deviceId, info) => {
    const n = a.names?.[deviceId] || {};
    return n.nickname || (n.who ? displayName(null, n.who, deviceName(info)) : deviceName(info));
  };

  // consent
  const c = a.consents;
  out.push(`<div class="an-card"><h3>Privacy choices</h3>${
    c.length
      ? c
          .map(
            (x) =>
              `<p><span class="consent-pill ${x.choice}">${x.choice === 'full' ? 'track everything' : 'just the basics'}</span> ${
                x.choice === 'full' ? (x.precise ? '· precise location on' : '· precise location off') : ''
              }<br><span class="muted">${escapeHtml(displayName(x.nickname, x.who, x.device))} · chosen ${escapeHtml(when(x.at))}${
                x.choice === 'full' ? '' : '<br>So for this device you only get visits, opens and password tries. No time on page, videos, device or location.'
              }</span></p>`,
          )
          .join('')
      : '<p class="muted">She hasn\'t opened the page yet, so no choice has been made.</p>'
  }</div>`);

  if (!a.sessions.length) {
    out.push('<div class="an-card"><h3>Analytics</h3><p class="muted">Nothing yet. This fills in once she opens the page and picks “track everything”.</p></div>');
    $('#analytics').innerHTML = out.join('');
    return;
  }

  // totals
  const total = a.sessions.reduce((n, s) => n + s.active_ms, 0);
  const longest = a.sessions.reduce((m, s) => Math.max(m, s.active_ms), 0);
  out.push(`<div class="stats">${[
    ['sessions', a.sessions.length],
    ['time on page', dur(total)],
    ['avg visit', dur(total / a.sessions.length)],
    ['longest', dur(longest)],
  ]
    .map(([l, n]) => `<div class="stat"><b>${escapeHtml(String(n))}</b><span>${l}</span></div>`)
    .join('')}</div>`);

  // when she visits, by hour in her time zone
  const hours = Array(24).fill(0);
  for (const s of a.sessions) hours[Number(partsIn(s.start, HER_TZ).hour) % 24]++;
  const peak = Math.max(...hours, 1);
  out.push(`<div class="an-card"><h3>When she visits (Boston time)</h3>
    <div class="hours">${hours.map((n, h) => `<div title="${h}:00 · ${n}" style="height:${(n / peak) * 100}%"></div>`).join('')}</div>
    <div class="hours-axis"><span>0h</span><span>6h</span><span>12h</span><span>18h</span><span>23h</span></div></div>`);

  // videos
  if (a.videos.length) {
    out.push(`<div class="an-card"><h3>Vlogs</h3>${a.videos
      .map(
        (v) => `<div class="vid"><div class="bar-row"><div class="label"><span>${escapeHtml(v.title)}</span><span>${v.max_pct}% watched</span></div>
        <div class="bar"><i style="width:${v.max_pct}%"></i></div></div>
        <p class="meta">${v.plays} plays · ${v.finishes} finished · ${Math.max(0, v.plays - 1)} rewatches · ${dur(v.play_time_s * 1000)} watching · ${v.pauses} pauses · ${v.seeks} skips${v.fullscreen ? ' · fullscreen' : ''}</p>
        <p class="meta">last watched ${escapeHtml(when(v.last))}</p></div>`,
      )
      .join('')}</div>`);
  }

  // attention per envelope
  if (a.dwell.length) {
    const top = a.dwell[0].ms || 1;
    out.push(`<div class="an-card"><h3>Envelopes she looked at longest</h3>${a.dwell
      .map(
        (d) => `<div class="bar-row"><div class="label"><span>${escapeHtml(d.title)}</span><span>${dur(d.ms)}</span></div>
        <div class="bar"><i style="width:${(d.ms / top) * 100}%"></i></div></div>`,
      )
      .join('')}</div>`);
  }

  // devices
  out.push(`<div class="an-card"><h3>Devices</h3>${a.devices
    .map((d) => {
      const i = d.info || {};
      const asked = c.find((x) => x.device_id === d.device_id)?.precise;
      return `<div class="session"><p><b>${escapeHtml(nameOf(d.device_id, i))}</b></p>${kv([
        ['sessions', `${d.sessions} · ${dur(d.active_ms)} total`],
        ['first / last', `${when(d.first)} → ${when(d.last)}`],
        ['precise', preciseText(d.geo, asked)],
        ...deviceRows(i, i.net, i.device),
        ['home screen app', i.standalone ? 'yes' : null],
      ])}${d.geo?.lat ? `<p><a href="https://www.openstreetmap.org/?mlat=${d.geo.lat}&mlon=${d.geo.lon}#map=15/${d.geo.lat}/${d.geo.lon}" target="_blank" rel="noopener">open map</a></p>` : ''}</div>`;
    })
    .join('')}</div>`);

  // sessions
  out.push(`<div class="an-card"><h3>Visits</h3>${a.sessions
    .map((s) => {
      const i = s.info || {};
      const dwell = Object.entries(s.dwell || {})
        .sort((x, y) => y[1] - x[1])
        .map(([id, ms]) => `${a.titles[id] || 'Untitled'} ${dur(ms)}`)
        .join(' · ');
      return `<details class="session"><summary>${escapeHtml(when(s.start))} <span>· ${escapeHtml(dur(s.active_ms))} · ${escapeHtml(nameOf(s.device_id, i))}</span></summary>${kv([
        ['area', place(i.net)],
        ['time on page', `${dur(s.active_ms)} active · ${dur(s.wall_ms)} open`],
        ['scrolled', `${s.scroll_max}%`],
        ['looked at', dwell],
        ['arrived', i.from_qr ? 'by scanning the QR / opening the link' : i.referrer || null],
        ['battery', i.battery ? `${i.battery.level}%${i.battery.charging ? ' · charging' : ''}` : null],
        ['connection', i.connection ? [i.connection.type, i.connection.effective].filter(Boolean).join(' · ') : null],
        ['local time', i.local_time],
      ])}</details>`;
    })
    .join('')}</div>`);

  $('#analytics').innerHTML = out.join('');
}

async function loadActivity() {
  loadDevices().catch((e) => ($('#devices').innerHTML = `<p class="muted">Devices failed to load: ${escapeHtml(e.message)}</p>`));
  loadAnalytics().catch((e) => ($('#analytics').innerHTML = `<p class="muted">Analytics failed to load: ${escapeHtml(e.message)}</p>`));
  const { events } = await api('events');
  const counts = { visit: 0, early: 0, wrong: 0, open: 0 };
  for (const e of events) counts[e.kind] = (counts[e.kind] || 0) + 1;
  $('#stats').innerHTML = [
    ['visits', counts.visit],
    ['early', counts.early],
    ['wrong', counts.wrong],
    ['opened', counts.open],
  ]
    .map(([l, n]) => `<div class="stat"><b>${n}</b><span>${l}</span></div>`)
    .join('');

  const tl = $('#timeline');
  tl.replaceChildren();
  let lastDay = '';
  for (const ev of events) {
    const day = fmt(ev.at, MY_TZ, { weekday: 'long', month: 'short', day: 'numeric' });
    if (day !== lastDay) {
      const h = document.createElement('li');
      h.className = 'day';
      h.textContent = day;
      tl.append(h);
      lastDay = day;
    }
    const [label, cls] = KIND[ev.kind] || [ev.kind, ''];
    const li = document.createElement('li');
    li.className = 'event';
    const what = ev.entry_title !== null && ev.entry_id ? `${label}: “${ev.entry_title || 'Untitled'}”` : label;
    const meta = [];
    if (ev.kind === 'early' && ev.entry_unlock_at) {
      meta.push(`${relative(Date.now() + (ev.entry_unlock_at - ev.at)).replace('in ', '')} before it opened`);
    }
    if (ev.typed && ev.kind !== 'open') meta.push(`typed “${ev.typed}”`);
    meta.unshift(ev.nickname || (ev.is_admin ? `You (${ev.device})` : displayName(null, ev.who, ev.device)));
    li.innerHTML = `<time>${escapeHtml(fmt(ev.at, MY_TZ, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }))}</time>
      <div><p class="what ${cls}">${escapeHtml(what)}</p><p class="meta">${escapeHtml(meta.join(' · '))}</p></div>`;
    tl.append(li);
  }
  $('#timeline-empty').hidden = events.length > 0;
  seenEvents = events.length ? events[0].id : seenEvents;
  try { localStorage.setItem('countdown:seenEvents', String(seenEvents)); } catch {}
  $('#activity-badge').hidden = true;
}

async function checkNewActivity() {
  try {
    const { events } = await api('events');
    const fresh = events.filter((e) => e.id > seenEvents && e.kind !== 'visit').length;
    $('#activity-badge').textContent = fresh;
    $('#activity-badge').hidden = fresh === 0;
  } catch { /* ignore */ }
}

$('#refresh-activity').addEventListener('click', () => loadActivity().then(() => toast('Updated')));
$('#clear-activity').addEventListener('click', async () => {
  if (!confirm('Clear the whole activity log and all analytics? Early-try counts reset too. This cannot be undone.')) return;
  await api('events', { method: 'DELETE' });
  await loadActivity();
  await reloadState();
  toast('Log cleared');
});

// ---------------------------------------------------------------- call requests

// Strangers write this text, so every value goes through escapeHtml before it reaches the page.
const FIELD = { email: 'email', purpose: 'purpose', details: 'details' };
function visitDetails(v, visits) {
  const d = v.data || {};
  const nth = visits.filter((x) => x.visitor_id === v.visitor_id && x.first_at <= v.first_at).length;
  return kv([
    ['came', `${when(v.first_at)}${nth > 1 ? ` · visit #${nth}` : ''}`],
    ['from', d.referrer || 'typed the link or came from an app'],
    ['time on page', d.active_ms ? `${dur(d.active_ms)} active · ${dur(d.wall_ms || 0)} open` : null],
    ['filled in', (d.fields || []).map((f) => FIELD[f]).filter(Boolean).join(', ') || 'nothing'],
    ['scrolled', d.scroll_max === undefined ? null : `${Number(d.scroll_max)}%`],
    ['their time', d.local_time],
    ...deviceRows(d.info || {}, v.net, v.net?.device),
  ]);
}

async function loadCalls() {
  const { calls, visits, last30 } = await api('calls');
  const byId = new Map(visits.map((v) => [v.visit_id, v]));
  const used = new Set(calls.map((c) => c.visit_id));
  const left = visits.filter((v) => !used.has(v.visit_id));
  const box = $('#calls');
  box.innerHTML = `<div class="stats three">${[['opened page', last30.view], ['started form', last30.start], ['sent', last30.sent]]
    .map(([l, n]) => `<div class="stat"><b>${Number(n) || 0}</b><span>${l}</span></div>`)
    .join('')}</div><p class="muted">Last 30 days, everyone. Below, visit details only show for people who ticked the sharing box.</p>
    ${calls.length
      ? calls
        .map((c) => {
          const v = byId.get(c.visit_id);
          return `<article class="an-card" data-id="${c.id}">
        <h3>${escapeHtml(c.purpose)}</h3>
        <p>${c.name ? `<b>${escapeHtml(c.name)}</b> · ` : ''}<a href="mailto:${encodeURIComponent(c.email).replace('%40', '@')}">${escapeHtml(c.email)}</a></p>
        ${c.details ? `<p class="call-details">${escapeHtml(c.details)}</p>` : '<p class="muted">No details added.</p>'}
        ${v ? `<details class="session"><summary>Their visit <span>· ${escapeHtml(place(v.net) || 'unknown area')} · ${escapeHtml(v.net.device || '')}</span></summary>${visitDetails(v, visits)}</details>` : '<p class="muted">Visit not shared.</p>'}
        <div class="actions-row"><span class="muted call-when">Sent ${escapeHtml(when(c.at))}</span>
          <button class="btn ghost small danger-text" type="button">Delete</button></div>
      </article>`;
        })
        .join('')
      : '<p class="muted">No requests yet.</p>'}
    ${left.length ? `<div class="an-card"><h3>Looked but didn't send</h3>${left
      .map((v) => `<details class="session"><summary>${escapeHtml(when(v.first_at))} <span>· ${escapeHtml(place(v.net) || 'unknown area')} · ${escapeHtml(v.net.device || '')}</span></summary>${visitDetails(v, visits)}</details>`)
      .join('')}</div>` : ''}`;
  for (const btn of $$('button', box)) {
    btn.addEventListener('click', async () => {
      const card = btn.closest('[data-id]');
      if (!confirm("Delete this request? This can't be undone.")) return;
      try {
        await api(`calls/${card.dataset.id}`, { method: 'DELETE' });
        await loadCalls();
        toast('Deleted');
      } catch (err) {
        toast(err.message, true);
      }
    });
  }
}

// ---------------------------------------------------------------- setup

// The printed QR must always point at the real domain, even when admin is opened
// on the *.pages.dev address or a preview deployment.
const PUBLIC_ORIGIN = 'https://tools.jplepecki.tech';
function secretUrl() {
  const origin = location.hostname.endsWith('.pages.dev') ? PUBLIC_ORIGIN : location.origin;
  return `${origin}/l/${state.secret_path}`;
}

function renderSetup() {
  const url = secretUrl();
  $('#secret-link').textContent = url;
  const qr = qrcode(0, 'M');
  qr.addData(url);
  qr.make();
  $('#qr').innerHTML = qr.createSvgTag({ cellSize: 8, margin: 2, scalable: true });
}

function download(name, href) {
  const a = document.createElement('a');
  a.href = href;
  a.download = name;
  document.body.append(a);
  a.click();
  a.remove();
}

$('#copy-link').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(secretUrl());
    toast('Link copied');
  } catch {
    toast('Copy failed. Long-press the link instead.', true);
  }
});

$('#dl-svg').addEventListener('click', () => {
  const svg = $('#qr svg').outerHTML;
  download('countdown-qr.svg', URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' })));
});

$('#dl-png').addEventListener('click', () => {
  const qr = qrcode(0, 'M');
  qr.addData(secretUrl());
  qr.make();
  download('countdown-qr.png', qr.createDataURL(24, 4));
});



// ---------------------------------------------------------------- her page text

function autosize(t) {
  t.style.height = 'auto';
  t.style.height = `${Math.max(44, t.scrollHeight + 2)}px`;
}

function markField(wrap, field) {
  const t = $('textarea', wrap);
  wrap.classList.toggle('changed', t.value !== field.def);
  wrap.classList.toggle('hidden-text', t.value === '');
  $('.tnote.hide', wrap).hidden = t.value !== '';
}

function setTextsDirty(d) {
  $('#texts-form').dataset.dirty = d ? '1' : '';
  $('#texts-dirty').hidden = !d;
}

function renderTexts() {
  const box = $('#texts-groups');
  box.replaceChildren();
  $('#texts-preview').href = secretUrl();
  for (const [gi, g] of TEXT_GROUPS.entries()) {
    const card = document.createElement('div');
    card.className = 'tgroup';
    card.innerHTML = `<h2>${escapeHtml(g.title)}</h2>${g.note ? `<p class="muted">${escapeHtml(g.note)}</p>` : ''}`;
    for (const f of g.fields) {
      if (f.type === 'toggle') {
        const l = document.createElement('label');
        l.className = 'ttoggle';
        l.innerHTML = `<input type="checkbox" data-key="${f.key}"> <span>${escapeHtml(f.label)}</span>`;
        $('input', l).checked = textOf(state.settings, f.key);
        card.append(l);
        continue;
      }
      const w = document.createElement('div');
      w.className = 'tfield';
      w.innerHTML = `<div class="tlabel"><span>${escapeHtml(f.label)}</span><button type="button">default</button></div>
        <textarea data-key="${f.key}" rows="1" spellcheck="true"></textarea>
        ${f.vars ? `<p class="tnote">${escapeHtml(f.vars)} get filled in</p>` : ''}
        <p class="tnote hide">empty: hidden on her page</p>`;
      const t = $('textarea', w);
      t.value = textOf(state.settings, f.key) ?? '';
      $('button', w).addEventListener('click', () => {
        t.value = f.def;
        autosize(t);
        markField(w, f);
        setTextsDirty(true);
      });
      t.addEventListener('input', () => {
        autosize(t);
        markField(w, f);
      });
      card.append(w);
      requestAnimationFrame(() => autosize(t));
      markField(w, f);
    }
    if (gi === 0) {
      // The countdown date isn't text, but it belongs with the pink phone.
      const re = Number(state.settings.recoupling_at);
      const d = document.createElement('div');
      d.className = 'field';
      d.innerHTML = `<span>Countdown date (Boston time) <em>clear both to hide the countdown</em></span>
        <div class="row"><input type="date" name="re_date" aria-label="Countdown date"><input type="time" name="re_time" aria-label="Countdown time"></div>`;
      $('[name=re_date]', d).value = re ? partsIn(re, HER_TZ).date : '';
      $('[name=re_time]', d).value = re ? partsIn(re, HER_TZ).time : '';
      card.append(d);
    }
    box.append(card);
  }
  setTextsDirty(false);
}

$('#texts-form').addEventListener('input', () => setTextsDirty(true));
$('#texts-form').addEventListener('change', () => setTextsDirty(true));

$('#texts-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const f = e.target;
  if (Boolean(f.re_date.value) !== Boolean(f.re_time.value)) return toast('Set both the countdown date and time, or clear both.', true);
  const body = {};
  const fields = Object.fromEntries(TEXT_GROUPS.flatMap((g) => g.fields).map((x) => [x.key, x]));
  for (const el of f.querySelectorAll('[data-key]')) {
    const def = fields[el.dataset.key].def;
    if (el.type === 'checkbox') body[el.dataset.key] = el.checked === def ? null : el.checked ? '1' : '0';
    else body[el.dataset.key] = el.value === def ? null : el.value;
  }
  body.recoupling_at = f.re_date.value && f.re_time.value ? String(zonedToUtc(f.re_date.value, f.re_time.value, HER_TZ)) : null;
  const btn = $('button[type=submit]', f);
  btn.disabled = true;
  try {
    await api('settings', { method: 'PUT', body });
    for (const [k, v] of Object.entries(body)) {
      if (v === null) delete state.settings[k];
      else state.settings[k] = v;
    }
    setTextsDirty(false);
    toast('Saved. Her page is updated');
  } catch (err) {
    toast(err.message, true);
  } finally {
    btn.disabled = false;
  }
});

// ---------------------------------------------------------------- boot

async function reloadState() {
  state = await api('state');
  renderList();
  $('#view-her').href = secretUrl();
}

async function load() {
  try {
    await reloadState();
  } catch (err) {
    if (err.message !== 'Signed out.') {
      document.body.innerHTML = `<p style="padding:24px;font-family:monospace">${escapeHtml(err.message)}</p>`;
    }
    return;
  }
  $('#login').hidden = true;
  $('#app').hidden = false;
  selectTab(['envelopes', 'page', 'activity', 'calls', 'setup'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'envelopes');
  checkNewActivity();
}

window.addEventListener('beforeunload', (e) => {
  if (uploads.some((u) => u.state !== 'failed') || $$('.editor').some((f) => f.dataset.dirty) || $('#texts-form').dataset.dirty) e.preventDefault();
});

// Relative times ("in 3d 4h") drift; refresh heads every minute without touching open editors.
setInterval(() => {
  if (!state) return;
  const nextId = nextIdOf();
  for (const li of $$('.entry')) renderHead(li, current(Number(li.dataset.id)), nextId);
}, 60000);

load();
