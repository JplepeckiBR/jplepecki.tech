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
  flags.push(entry.video_key ? 'video' : '<span class="warn">no video</span>');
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

async function showVideo(li, entry) {
  const v = $('video', li);
  const has = Boolean(entry.video_key);
  $('.video-empty', li).hidden = has;
  $('.remove-video', li).hidden = !has;
  $('.file-label', li).textContent = has ? 'Replace video' : 'Upload video';
  v.hidden = !has;
  if (has && v.dataset.key !== entry.video_key) {
    const { url } = await api(`entries/${entry.id}/preview`);
    v.src = url;
    v.dataset.key = entry.video_key;
  } else if (!has) {
    v.removeAttribute('src');
  }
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
    if (open) showVideo(li, current(entry.id)).catch((e) => toast(e.message, true));
  });

  form.addEventListener('input', (e) => {
    if (e.target.type === 'file') return;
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
    if (!confirm(`Delete “${e.title || 'Untitled envelope'}”${e.video_key ? ' and its video' : ''}? This can't be undone.`)) return;
    try {
      await api(`entries/${entry.id}`, { method: 'DELETE' });
      state.entries = state.entries.filter((x) => x.id !== entry.id);
      renderList();
      toast('Deleted');
    } catch (err) {
      toast(err.message, true);
    }
  });

  $('.remove-video', form).addEventListener('click', async () => {
    if (!confirm('Remove this video? The file is deleted.')) return;
    try {
      await api(`entries/${entry.id}/video`, { method: 'DELETE' });
      Object.assign(current(entry.id), { video_key: null, video_type: null, video_size: null });
      await showVideo(li, current(entry.id));
      renderHead(li, current(entry.id), nextIdOf());
      toast('Video removed');
    } catch (err) {
      toast(err.message, true);
    }
  });

  $('input[type=file]', form).addEventListener('change', (e) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (file) upload(li, entry.id, file);
  });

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

async function upload(li, entryId, file) {
  if (!file.type.startsWith('video/') && !/\.(mov|mp4|m4v|webm)$/i.test(file.name)) {
    return toast('That is not a video file.', true);
  }
  if (file.size > 4 * 1024 ** 3) return toast('Over 4 GB. Trim or compress it first.', true);

  const box = $('.progress', li);
  const bar = $('.bar', box);
  const text = $('.progress-text', box);
  const fileBtn = $('.file-btn', li);
  box.hidden = false;
  fileBtn.style.pointerEvents = 'none';
  fileBtn.style.opacity = '0.5';

  // Keep the phone awake; iOS pauses uploads when the screen locks.
  let lock = null;
  try { lock = await navigator.wakeLock?.request('screen'); } catch { /* not supported */ }

  const total = Math.max(1, Math.ceil(file.size / CHUNK));
  let started;
  try {
    text.textContent = 'Starting upload… keep this screen open';
    started = await api('upload/start', { method: 'POST', body: { entryId, filename: file.name, type: file.type } });
    const parts = [];
    const t0 = Date.now();
    for (let n = 1; n <= total; n++) {
      const blob = file.slice((n - 1) * CHUNK, Math.min(n * CHUNK, file.size));
      for (let attempt = 1; ; attempt++) {
        try {
          const q = new URLSearchParams({ key: started.key, uploadId: started.uploadId, n: String(n) });
          parts.push(await api(`upload/part?${q}`, { method: 'PUT', raw: blob }));
          break;
        } catch (err) {
          if (attempt >= 5) throw err;
          text.textContent = `Connection hiccup, retrying part ${n} (${attempt}/4)…`;
          await sleep(1500 * attempt);
        }
      }
      const done = Math.min(n * CHUNK, file.size);
      const rate = done / ((Date.now() - t0) / 1000);
      const eta = Math.round((file.size - done) / rate);
      bar.style.width = `${(done / file.size) * 100}%`;
      text.textContent = `${mb(done)} of ${mb(file.size)} · ${eta > 60 ? `${Math.ceil(eta / 60)} min` : `${eta}s`} left · keep this screen open`;
    }
    text.textContent = 'Finishing…';
    await api('upload/complete', {
      method: 'POST',
      body: { key: started.key, uploadId: started.uploadId, parts, entryId, type: file.type || 'video/mp4', size: file.size },
    });
    Object.assign(current(entryId), { video_key: started.key, video_type: file.type, video_size: file.size });
    await showVideo(li, current(entryId));
    renderHead(li, current(entryId), nextIdOf());
    toast('Video uploaded');
    box.hidden = true;
  } catch (err) {
    if (started) api('upload/abort', { method: 'POST', body: started }).catch(() => {});
    text.textContent = `Upload failed: ${err.message}. Pick the file again to retry.`;
    toast('Upload failed', true);
  } finally {
    bar.style.width = '0';
    fileBtn.style.pointerEvents = '';
    fileBtn.style.opacity = '';
    lock?.release?.().catch?.(() => {});
  }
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
              }<br><span class="muted">${escapeHtml(displayName(x.nickname, x.who, x.device))} · chosen ${escapeHtml(when(x.at))}</span></p>`,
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
      const geo = d.geo && d.geo.lat ? `${d.geo.lat.toFixed(4)}, ${d.geo.lon.toFixed(4)} (±${d.geo.accuracy_m} m)` : null;
      return `<div class="session"><p><b>${escapeHtml(nameOf(d.device_id, i))}</b></p>${kv([
        ['area', place(i.net)],
        ['network', i.net?.isp],
        ['precise', geo],
        ['sessions', `${d.sessions} · ${dur(d.active_ms)} total`],
        ['first / last', `${when(d.first)} → ${when(d.last)}`],
        ['screen', i.screen ? `${i.screen.w}×${i.screen.h} @${i.screen.dpr}x` : null],
        ['os version', i.ua_hints?.platformVersion ? `${i.ua_hints.platform} ${i.ua_hints.platformVersion}` : null],
        ['language', (i.languages || []).join(', ')],
        ['time zone', i.tz],
        ['battery', i.battery ? `${i.battery.level}%${i.battery.charging ? ' · charging' : ''}` : null],
        ['connection', i.connection ? [i.connection.type, i.connection.effective].filter(Boolean).join(' · ') : null],
        ['theme', i.dark === undefined ? null : i.dark ? 'dark mode' : 'light mode'],
        ['home screen app', i.standalone ? 'yes' : null],
      ])}${geo ? `<p><a href="https://www.openstreetmap.org/?mlat=${d.geo.lat}&mlon=${d.geo.lon}#map=15/${d.geo.lat}/${d.geo.lon}" target="_blank" rel="noopener">open map</a></p>` : ''}</div>`;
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
async function loadCalls() {
  const { calls } = await api('calls');
  const box = $('#calls');
  box.innerHTML = calls.length
    ? calls
        .map(
          (c) => `<article class="an-card" data-id="${c.id}">
        <h3>${escapeHtml(c.purpose)}</h3>
        <p>${c.name ? `<b>${escapeHtml(c.name)}</b> · ` : ''}<a href="mailto:${encodeURIComponent(c.email).replace('%40', '@')}">${escapeHtml(c.email)}</a></p>
        ${c.details ? `<p class="call-details">${escapeHtml(c.details)}</p>` : '<p class="muted">No details added.</p>'}
        <div class="actions-row"><span class="muted call-when">Sent ${escapeHtml(when(c.at))}</span>
          <button class="btn ghost small danger-text" type="button">Delete</button></div>
      </article>`,
        )
        .join('')
    : '<p class="muted">No requests yet.</p>';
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
  if ($$('.editor').some((f) => f.dataset.dirty) || $('#texts-form').dataset.dirty) e.preventDefault();
});

// Relative times ("in 3d 4h") drift; refresh heads every minute without touching open editors.
setInterval(() => {
  if (!state) return;
  const nextId = nextIdOf();
  for (const li of $$('.entry')) renderHead(li, current(Number(li.dataset.id)), nextId);
}, 60000);

load();
