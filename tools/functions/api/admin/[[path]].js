// Admin API: login, envelopes CRUD, chunked photo/video upload to R2, activity log, settings.
import { KEEP_DAYS } from '../call-visit.js';
import { TEXT_KEYS } from '../../../public/her/texts.js';
import { json, notFound, makeToken, mediaUrl, isAdmin, getConfig, getAdminHash, hashPassword, verifyAdminPassword } from '../../../lib/core.js';

const SESSION_DAYS = 45;
const ENTRY_FIELDS = ['title', 'unlock_at', 'password', 'body', 'early_message', 'wrong_message'];
const SETTING_KEYS = [...TEXT_KEYS, 'recoupling_at', 'log_admin'];

function cookie(value, maxAge) {
  return `jp_admin=${encodeURIComponent(value)}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${maxAge}`;
}

async function readJson(request) {
  try {
    return await request.json();
  } catch {
    return {};
  }
}

function cleanEntry(input) {
  const out = {};
  for (const k of ENTRY_FIELDS) {
    if (!(k in input)) continue;
    if (k === 'unlock_at') {
      const v = Number(input[k]);
      if (!Number.isFinite(v) || v <= 0) throw new Error('unlock time is invalid');
      out[k] = Math.round(v);
    } else {
      out[k] = String(input[k] ?? '').slice(0, 20000);
    }
  }
  return out;
}

// Photos and videos only. SVG is out because it can carry scripts.
const mediaType = (t) => (/^(image|video)\/[a-z0-9.+-]+$/i.test(t) && !/svg/i.test(t) ? t.toLowerCase() : null);

async function listMedia(env, cfg, entryId) {
  const { results } = await env.DB.prepare('SELECT * FROM media WHERE entry_id = ? ORDER BY position, id').bind(entryId).all();
  return Promise.all(results.map(async (m) => ({ ...m, url: await mediaUrl(cfg.sessionSecret, m.key) })));
}

export async function onRequest({ request, env, params }) {
  let cfg;
  try {
    cfg = await getConfig(env);
  } catch (e) {
    return json({ error: `Server not configured: ${e.message}` }, 500);
  }

  const route = (params.path || []).join('/');
  const method = request.method;
  const url = new URL(request.url);
  const now = Date.now();

  // ---- auth --------------------------------------------------------------
  const needsSetup = async () => !env.ADMIN_PASSWORD && !(await getAdminHash(env));

  if (route === 'setup' && method === 'GET') {
    return json({ needsSetup: await needsSetup() });
  }

  // First visit only: choose the admin password. Once set, this endpoint is closed.
  if (route === 'setup' && method === 'POST') {
    if (!(await needsSetup())) return json({ error: 'Admin password is already set.' }, 409);
    const { password } = await readJson(request);
    if (String(password || '').length < 10) return json({ error: 'Use at least 10 characters.' }, 400);
    await env.DB.prepare("INSERT OR IGNORE INTO settings (key, value) VALUES ('_admin_hash', ?)")
      .bind(await hashPassword(String(password)))
      .run();
    const token = await makeToken(cfg.sessionSecret, 'admin', SESSION_DAYS * 86400 * 1000);
    return json({ ok: true }, 200, { 'set-cookie': cookie(token, SESSION_DAYS * 86400) });
  }

  if (route === 'login' && method === 'POST') {
    const { n } = await env.DB.prepare('SELECT COUNT(*) AS n FROM login_failures WHERE at > ?')
      .bind(now - 15 * 60 * 1000)
      .first();
    if (n >= 8) return json({ error: 'Too many tries. Wait 15 minutes.' }, 429);
    const { password } = await readJson(request);
    if (!(await verifyAdminPassword(env, String(password || '')))) {
      await env.DB.prepare('INSERT INTO login_failures (at) VALUES (?)').bind(now).run();
      return json({ error: 'Wrong password.' }, 401);
    }
    await env.DB.prepare('DELETE FROM login_failures').run();
    const token = await makeToken(cfg.sessionSecret, 'admin', SESSION_DAYS * 86400 * 1000);
    return json({ ok: true }, 200, { 'set-cookie': cookie(token, SESSION_DAYS * 86400) });
  }

  if (route === 'logout' && method === 'POST') {
    return json({ ok: true }, 200, { 'set-cookie': cookie('', 0) });
  }

  if (!(await isAdmin(request, cfg))) return json({ error: 'Not signed in.' }, 401);

  // ---- overview ----------------------------------------------------------
  if (route === 'state' && method === 'GET') {
    const [entries, settings, counts, media] = await Promise.all([
      env.DB.prepare('SELECT * FROM entries ORDER BY unlock_at ASC, id ASC').all(),
      env.DB.prepare('SELECT key, value FROM settings').all(),
      env.DB.prepare('SELECT entry_id, kind, COUNT(*) AS n FROM events WHERE entry_id IS NOT NULL GROUP BY entry_id, kind').all(),
      env.DB.prepare('SELECT id, entry_id, type, size, position FROM media ORDER BY position, id').all(),
    ]);
    const tally = {};
    for (const c of counts.results) (tally[c.entry_id] ||= {})[c.kind] = c.n;
    return json({
      now,
      secret_path: cfg.secretPath,
      settings: Object.fromEntries(settings.results.filter((r) => !r.key.startsWith('_')).map((r) => [r.key, r.value])),
      entries: entries.results.map((e) => ({
        ...e,
        events: tally[e.id] || {},
        media: media.results.filter((m) => m.entry_id === e.id),
      })),
    });
  }

  // ---- envelopes ---------------------------------------------------------
  if (route === 'entries' && method === 'POST') {
    let data;
    try {
      data = cleanEntry(await readJson(request));
    } catch (e) {
      return json({ error: e.message }, 400);
    }
    if (!data.unlock_at) return json({ error: 'unlock time is required' }, 400);
    const row = { title: '', password: '', body: '', early_message: '', wrong_message: '', ...data };
    const res = await env.DB.prepare(
      `INSERT INTO entries (title, unlock_at, password, body, early_message, wrong_message, created_at, updated_at)
       VALUES (?, ?, ?, ?, ?, ?, ?, ?) RETURNING *`,
    )
      .bind(row.title, row.unlock_at, row.password, row.body, row.early_message, row.wrong_message, now, now)
      .first();
    return json({ entry: { ...res, events: {}, media: [] } });
  }

  const entryMatch = route.match(/^entries\/(\d+)$/);
  if (entryMatch) {
    const id = Number(entryMatch[1]);
    const existing = await env.DB.prepare('SELECT * FROM entries WHERE id = ?').bind(id).first();
    if (!existing) return json({ error: 'Not found.' }, 404);

    if (method === 'PUT') {
      let data;
      try {
        data = cleanEntry(await readJson(request));
      } catch (e) {
        return json({ error: e.message }, 400);
      }
      const keys = Object.keys(data);
      if (keys.length) {
        await env.DB.prepare(`UPDATE entries SET ${keys.map((k) => `${k} = ?`).join(', ')}, updated_at = ? WHERE id = ?`)
          .bind(...keys.map((k) => data[k]), now, id)
          .run();
      }
      return json({ entry: await env.DB.prepare('SELECT * FROM entries WHERE id = ?').bind(id).first() });
    }

    if (method === 'DELETE') {
      const { results } = await env.DB.prepare('SELECT key FROM media WHERE entry_id = ?').bind(id).all();
      if (results.length) await env.MEDIA.delete(results.map((m) => m.key)).catch(() => {});
      await env.DB.batch([
        env.DB.prepare('DELETE FROM media WHERE entry_id = ?').bind(id),
        env.DB.prepare('DELETE FROM entries WHERE id = ?').bind(id),
        env.DB.prepare('DELETE FROM events WHERE entry_id = ?').bind(id),
      ]);
      return json({ ok: true });
    }
  }

  // ---- photos and videos in an envelope -------------------------------------
  const mediaList = route.match(/^entries\/(\d+)\/media$/);
  if (mediaList && method === 'GET') {
    return json({ media: await listMedia(env, cfg, Number(mediaList[1])) });
  }
  // New order: { ids: [3, 1, 2] }. Ids from other envelopes are ignored by the WHERE.
  if (mediaList && method === 'PUT') {
    const { ids } = await readJson(request);
    if (!Array.isArray(ids) || !ids.length) return json({ error: 'bad order' }, 400);
    const id = Number(mediaList[1]);
    await env.DB.batch(
      ids.map((m, i) => env.DB.prepare('UPDATE media SET position = ? WHERE id = ? AND entry_id = ?').bind(i + 1, Number(m), id)),
    );
    return json({ media: await listMedia(env, cfg, id) });
  }

  const mediaMatch = route.match(/^media\/(\d+)$/);
  if (mediaMatch && method === 'DELETE') {
    const m = await env.DB.prepare('SELECT * FROM media WHERE id = ?').bind(Number(mediaMatch[1])).first();
    if (m) {
      await env.MEDIA.delete(m.key).catch(() => {});
      await env.DB.batch([
        env.DB.prepare('DELETE FROM media WHERE id = ?').bind(m.id),
        env.DB.prepare('UPDATE entries SET video_key = NULL, video_type = NULL, video_size = NULL WHERE video_key = ?').bind(m.key),
      ]);
    }
    return json({ ok: true });
  }

  // ---- chunked upload (R2 multipart) --------------------------------------
  // Phones on hotel wifi drop connections, so the file goes up in 10 MB parts
  // that are retried individually instead of one huge request.
  if (route === 'upload/start' && method === 'POST') {
    const { entryId, filename, type } = await readJson(request);
    const e = await env.DB.prepare('SELECT id FROM entries WHERE id = ?').bind(Number(entryId)).first();
    if (!e) return json({ error: 'Envelope not found.' }, 404);
    const ext = (String(filename || '').match(/\.([a-z0-9]{2,5})$/i) || [, 'mp4'])[1].toLowerCase();
    const key = `countdown/${e.id}-${crypto.randomUUID()}.${ext}`;
    const contentType = mediaType(String(type || '') || (ext === 'mov' ? 'video/quicktime' : 'video/mp4'));
    if (!contentType) return json({ error: 'Only photos and videos.' }, 400);
    const mpu = await env.MEDIA.createMultipartUpload(key, { httpMetadata: { contentType } });
    return json({ key, uploadId: mpu.uploadId });
  }

  if (route === 'upload/part' && method === 'PUT') {
    const key = url.searchParams.get('key');
    const uploadId = url.searchParams.get('uploadId');
    const n = Number(url.searchParams.get('n'));
    if (!key?.startsWith('countdown/') || !uploadId || !(n >= 1)) return json({ error: 'bad part' }, 400);
    const mpu = env.MEDIA.resumeMultipartUpload(key, uploadId);
    // Pass the bytes straight on to R2 as they arrive instead of waiting for the whole part.
    const body = request.headers.get('content-length') ? request.body : await request.arrayBuffer();
    const part = await mpu.uploadPart(n, body);
    return json({ partNumber: part.partNumber, etag: part.etag });
  }

  if (route === 'upload/complete' && method === 'POST') {
    const { key, uploadId, parts, entryId, width, height, position } = await readJson(request);
    if (!key?.startsWith('countdown/')) return json({ error: 'bad key' }, 400);
    const id = Number(entryId);
    // The phone may retry this after losing the reply, so finishing twice must be harmless.
    let done = await env.MEDIA.head(key);
    if (!done) {
      await env.MEDIA.resumeMultipartUpload(key, uploadId).complete(parts);
      done = await env.MEDIA.head(key);
    }
    const entry = await env.DB.prepare('SELECT id FROM entries WHERE id = ?').bind(id).first();
    if (!entry) {
      await env.MEDIA.delete(key).catch(() => {});
      return json({ error: 'Envelope was deleted.' }, 404);
    }
    const px = (v) => (Number(v) > 0 ? Math.round(Number(v)) : null);
    await env.DB.prepare(
      `INSERT OR IGNORE INTO media (entry_id, key, type, size, width, height, position, created_at)
       VALUES (?1, ?2, ?3, ?4, ?5, ?6, COALESCE(?8, (SELECT COALESCE(MAX(position), 0) + 1 FROM media WHERE entry_id = ?1)), ?7)`,
    )
      .bind(id, key, done.httpMetadata?.contentType || 'video/mp4', done.size, px(width), px(height), now, px(position))
      .run();
    return json({ ok: true, media: await listMedia(env, cfg, id) });
  }

  if (route === 'upload/abort' && method === 'POST') {
    const { key, uploadId } = await readJson(request);
    if (key?.startsWith('countdown/') && uploadId) {
      await env.MEDIA.resumeMultipartUpload(key, uploadId).abort().catch(() => {});
    }
    return json({ ok: true });
  }

  // ---- activity ------------------------------------------------------------
  if (route === 'events' && method === 'GET') {
    const { results } = await env.DB.prepare(
      `SELECT ev.*, en.title AS entry_title, en.unlock_at AS entry_unlock_at, d.nickname, d.who, d.is_admin
       FROM events ev
       LEFT JOIN entries en ON en.id = ev.entry_id
       LEFT JOIN devices d ON d.device_id = ev.device_id
       ORDER BY ev.at DESC LIMIT 300`,
    ).all();
    return json({ now, events: results });
  }

  if (route === 'events' && method === 'DELETE') {
    await env.DB.batch([env.DB.prepare('DELETE FROM events'), env.DB.prepare('DELETE FROM analytics')]);
    return json({ ok: true });
  }

  // ---- devices ---------------------------------------------------------------------
  if (route === 'devices' && method === 'GET') {
    const { results } = await env.DB.prepare(
      `SELECT d.*, c.choice, c.precise,
         (SELECT COUNT(*) FROM events e WHERE e.device_id = d.device_id AND e.kind = 'visit') AS visits,
         (SELECT COUNT(*) FROM events e WHERE e.device_id = d.device_id AND e.kind = 'early') AS early,
         (SELECT COUNT(*) FROM events e WHERE e.device_id = d.device_id AND e.kind = 'wrong') AS wrong,
         (SELECT COUNT(*) FROM events e WHERE e.device_id = d.device_id AND e.kind = 'open') AS opened
       FROM devices d LEFT JOIN consents c ON c.device_id = d.device_id
       ORDER BY d.last_seen DESC`,
    ).all();
    return json({ devices: results });
  }

  const deviceMatch = route.match(/^devices\/([A-Za-z0-9-]{1,64})$/);
  if (deviceMatch && method === 'PUT') {
    const { nickname } = await readJson(request);
    await env.DB.prepare('UPDATE devices SET nickname = ? WHERE device_id = ?')
      .bind(String(nickname || '').trim().slice(0, 60) || null, deviceMatch[1])
      .run();
    return json({ ok: true });
  }

  // ---- opt-in analytics summary ----------------------------------------------
  if (route === 'analytics' && method === 'GET') {
    const [consents, rows, entries, named, vids] = await Promise.all([
      env.DB.prepare(
        'SELECT c.*, d.nickname, d.who FROM consents c LEFT JOIN devices d ON d.device_id = c.device_id ORDER BY c.at DESC',
      ).all(),
      // The newest 20,000, then back in time order below.
      env.DB.prepare('SELECT device_id, session_id, kind, entry_id, data, at FROM analytics ORDER BY at DESC LIMIT 20000').all(),
      env.DB.prepare('SELECT id, title FROM entries').all(),
      env.DB.prepare('SELECT device_id, nickname, who FROM devices').all(),
      env.DB.prepare("SELECT id, entry_id FROM media WHERE type LIKE 'video/%' ORDER BY position, id").all(),
    ]);
    const names = Object.fromEntries(named.results.map((d) => [d.device_id, { nickname: d.nickname, who: d.who }]));
    const titles = Object.fromEntries(entries.results.map((e) => [e.id, e.title]));
    const videosOf = {}; // entry id -> its video ids, in the order she sees them
    for (const v of vids.results) (videosOf[v.entry_id] ||= []).push(v.id);
    // Events from before envelopes could hold several videos carry no media_id: they mean the oldest one.
    const mediaIdOf = (r, data) => data.media_id || (videosOf[r.entry_id] ? Math.min(...videosOf[r.entry_id]) : 0);
    const videoTitle = (entryId, mediaId) => {
      const list = videosOf[entryId] || [];
      const title = titles[entryId] || 'Untitled';
      if (!list.includes(mediaId)) return mediaId ? `${title} · removed video` : title;
      return list.length > 1 ? `${title} · video ${list.indexOf(mediaId) + 1}` : title;
    };
    const sessions = new Map();
    const devices = new Map();
    const videoLast = new Map(); // session|entry|video -> stats

    for (const r of rows.results.reverse()) {
      let data = {};
      try {
        data = JSON.parse(r.data || '{}');
      } catch { /* skip */ }
      let s = sessions.get(r.session_id);
      if (!s) {
        s = { session_id: r.session_id, device_id: r.device_id, start: r.at, end: r.at, active_ms: 0, wall_ms: 0, scroll_max: 0, dwell: {}, info: null, geo: null };
        sessions.set(r.session_id, s);
      }
      s.end = Math.max(s.end, r.at);
      if (r.kind === 'session') s.info = data;
      if (r.kind === 'ping') {
        s.active_ms = Math.max(s.active_ms, data.active_ms || 0);
        s.wall_ms = Math.max(s.wall_ms, data.wall_ms || 0);
        s.scroll_max = Math.max(s.scroll_max, data.scroll_max || 0);
        s.dwell = data.dwell || s.dwell;
      }
      if (r.kind === 'geo') s.geo = data;
      if (r.kind === 'video' && r.entry_id) {
        const media_id = mediaIdOf(r, data);
        videoLast.set(`${r.session_id}|${r.entry_id}|${media_id}`, { ...data, entry_id: r.entry_id, media_id, at: r.at });
      }
    }

    for (const s of sessions.values()) {
      let d = devices.get(s.device_id);
      if (!d) {
        d = { device_id: s.device_id, sessions: 0, active_ms: 0, first: s.start, last: s.end, info: null, geo: null };
        devices.set(s.device_id, d);
      }
      d.sessions++;
      d.active_ms += s.active_ms;
      d.first = Math.min(d.first, s.start);
      d.last = Math.max(d.last, s.end);
      if (s.info) d.info = s.info;
      if (s.geo && (s.geo.lat || !d.geo?.lat)) d.geo = s.geo;
    }

    const videos = {};
    for (const v of videoLast.values()) {
      const a = (videos[`${v.entry_id}|${v.media_id}`] ||= { entry_id: v.entry_id, title: videoTitle(v.entry_id, v.media_id), sessions: 0, plays: 0, finishes: 0, play_time_s: 0, max_pct: 0, seeks: 0, pauses: 0, fullscreen: false, last: 0 });
      a.sessions++;
      a.plays += v.plays || 0;
      a.finishes += v.finishes || 0;
      a.play_time_s += v.play_time_s || 0;
      a.seeks += v.seeks || 0;
      a.pauses += v.pauses || 0;
      a.max_pct = Math.max(a.max_pct, v.watched_pct || 0);
      a.fullscreen = a.fullscreen || Boolean(v.fullscreen);
      a.last = Math.max(a.last, v.at);
      a.duration = v.duration || a.duration;
    }

    const dwellTotals = {};
    for (const s of sessions.values()) for (const [id, ms] of Object.entries(s.dwell || {})) dwellTotals[id] = (dwellTotals[id] || 0) + ms;

    return json({
      now,
      consents: consents.results,
      devices: [...devices.values()].sort((a, b) => b.last - a.last),
      sessions: [...sessions.values()].sort((a, b) => b.start - a.start).slice(0, 60),
      videos: Object.values(videos),
      dwell: Object.entries(dwellTotals)
        .map(([id, ms]) => ({ entry_id: Number(id), title: titles[id] || 'Untitled', ms }))
        .sort((a, b) => b.ms - a.ms),
      titles,
      names,
    });
  }

  // ---- call requests (jplepecki.tech/call) -----------------------------------
  if (route === 'calls' && method === 'GET') {
    const { results } = await env.DB.prepare('SELECT * FROM call_requests ORDER BY at DESC LIMIT 200').all();
    await env.DB.prepare('DELETE FROM call_visits WHERE last_at < ?').bind(now - KEEP_DAYS * 86400 * 1000).run();
    const [visits, counts] = await Promise.all([
      env.DB.prepare('SELECT * FROM call_visits ORDER BY last_at DESC LIMIT 500').all(),
      env.DB.prepare("SELECT kind, SUM(n) AS n FROM call_counts WHERE day >= date('now', '-30 days') GROUP BY kind").all(),
    ]);
    const monthAgo = now - 30 * 86400 * 1000;
    return json({
      calls: results,
      visits: visits.results.map((v) => ({ ...v, data: JSON.parse(v.data), net: JSON.parse(v.net) })),
      last30: {
        ...Object.fromEntries(counts.results.map((c) => [c.kind, c.n])),
        sent: results.filter((c) => c.at > monthAgo).length,
      },
    });
  }

  const callMatch = route.match(/^calls\/(\d+)$/);
  if (callMatch && method === 'DELETE') {
    const id = Number(callMatch[1]);
    await env.DB.batch([
      env.DB.prepare('DELETE FROM call_visits WHERE visit_id = (SELECT visit_id FROM call_requests WHERE id = ?)').bind(id),
      env.DB.prepare('DELETE FROM call_requests WHERE id = ?').bind(id),
    ]);
    return json({ ok: true });
  }

  // ---- settings -----------------------------------------------------------
  if (route === 'settings' && method === 'PUT') {
    // A value of null deletes the setting, which brings back the default.
    const input = await readJson(request);
    const stmts = SETTING_KEYS.filter((k) => k in input).map((k) =>
      input[k] === null
        ? env.DB.prepare('DELETE FROM settings WHERE key = ?').bind(k)
        : env.DB.prepare('INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value').bind(
            k,
            String(input[k]).slice(0, 5000),
          ),
    );
    if (stmts.length) await env.DB.batch(stmts);
    return json({ ok: true });
  }

  return notFound();
}
