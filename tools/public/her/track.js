// Opt-in analytics for her page. Only started after she picks "track everything".
// Events are queued and sent in small batches; on tab hide they go out with
// sendBeacon so closing the page doesn't lose the last few seconds.

const DEVICE_KEY = 'countdown:device';
const uid = () => crypto.randomUUID?.() || `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;

export function deviceId() {
  try {
    let id = localStorage.getItem(DEVICE_KEY);
    if (!id) {
      id = uid();
      localStorage.setItem(DEVICE_KEY, id);
    }
    return id;
  } catch {
    return uid(); // private mode: a new id per visit
  }
}

export function createTracker({ key, precise }) {
  const device_id = deviceId();
  const session_id = uid();
  const queue = [];
  const started = Date.now();
  let activeMs = 0;
  let visibleSince = document.visibilityState === 'visible' ? Date.now() : 0;
  let scrollMax = 0;
  const dwell = {}; // entry id -> ms on screen
  const onScreen = new Map(); // entry id -> since
  const videos = {}; // media id -> stats

  const push = (kind, data, entry_id) => queue.push({ kind, data, entry_id, at: Date.now() });

  function payload() {
    return JSON.stringify({ key, device_id, session_id, events: queue.splice(0, 100) });
  }

  function flush(useBeacon = false) {
    if (!queue.length) return;
    const body = payload();
    if (useBeacon && navigator.sendBeacon) {
      navigator.sendBeacon('/api/her/track', new Blob([body], { type: 'text/plain' }));
    } else {
      fetch('/api/her/track', { method: 'POST', body, keepalive: true }).catch(() => {});
    }
  }

  // ---- session snapshot -------------------------------------------------------
  async function sessionInfo() {
    const n = navigator;
    const info = {
      screen: { w: screen.width, h: screen.height, dpr: devicePixelRatio, orientation: screen.orientation?.type || null },
      viewport: { w: innerWidth, h: innerHeight },
      dark: matchMedia('(prefers-color-scheme: dark)').matches,
      reduced_motion: matchMedia('(prefers-reduced-motion: reduce)').matches,
      standalone: matchMedia('(display-mode: standalone)').matches || n.standalone === true,
      languages: n.languages || [n.language],
      tz: Intl.DateTimeFormat().resolvedOptions().timeZone,
      tz_offset_min: -new Date().getTimezoneOffset(),
      touch_points: n.maxTouchPoints || 0,
      cores: n.hardwareConcurrency || null,
      memory_gb: n.deviceMemory || null,
      connection: n.connection
        ? { type: n.connection.type || null, effective: n.connection.effectiveType || null, downlink: n.connection.downlink || null, rtt: n.connection.rtt || null, save_data: n.connection.saveData || false }
        : null,
      referrer: document.referrer || null,
      from_qr: !document.referrer && history.length <= 1,
      local_time: new Date().toString(),
    };
    try {
      if (n.userAgentData?.getHighEntropyValues) {
        info.ua_hints = await n.userAgentData.getHighEntropyValues(['model', 'platform', 'platformVersion', 'fullVersionList']);
      }
    } catch { /* not available (Safari) */ }
    try {
      const b = await n.getBattery?.();
      if (b) info.battery = { level: Math.round(b.level * 100), charging: b.charging };
    } catch { /* not available */ }
    return info;
  }

  // ---- time + scroll ------------------------------------------------------------
  function bankVisible() {
    if (visibleSince) {
      activeMs += Date.now() - visibleSince;
      visibleSince = document.visibilityState === 'visible' ? Date.now() : 0;
    }
    for (const [id, since] of onScreen) {
      dwell[id] = (dwell[id] || 0) + (Date.now() - since);
      onScreen.set(id, Date.now());
    }
  }

  function ping() {
    bankVisible();
    push('ping', { active_ms: activeMs, wall_ms: Date.now() - started, scroll_max: scrollMax, dwell: { ...dwell } });
  }

  addEventListener(
    'scroll',
    () => {
      const max = document.documentElement.scrollHeight - innerHeight;
      if (max > 0) scrollMax = Math.max(scrollMax, Math.round((scrollY / max) * 100));
    },
    { passive: true },
  );

  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') {
      bankVisible();
      for (const id of Object.keys(videos)) emitVideo(id);
      ping();
      flush(true);
      visibleSince = 0;
    } else {
      visibleSince = Date.now();
      for (const id of onScreen.keys()) onScreen.set(id, Date.now());
    }
  });
  addEventListener('pagehide', () => {
    ping();
    flush(true);
  });

  // ---- envelopes on screen --------------------------------------------------------
  const io = new IntersectionObserver(
    (entries) => {
      for (const e of entries) {
        const id = Number(e.target.dataset.entryId);
        // An opened envelope full of photos is taller than the phone, so it can never be 60%
        // visible. Filling half the screen counts too.
        const looking = e.isIntersecting && (e.intersectionRatio >= 0.6 || e.intersectionRect.height >= innerHeight / 2);
        if (looking) {
          if (!onScreen.has(id)) onScreen.set(id, Date.now());
        } else if (onScreen.has(id)) {
          dwell[id] = (dwell[id] || 0) + (Date.now() - onScreen.get(id));
          onScreen.delete(id);
        }
      }
    },
    { threshold: Array.from({ length: 41 }, (_, i) => i / 40) },
  );

  function watchEnvelope(el, entryId) {
    el.dataset.entryId = entryId;
    io.observe(el);
  }

  // ---- video -------------------------------------------------------------------------
  function emitVideo(id) {
    const v = videos[id];
    if (!v) return;
    // Bank the time of a video that's still playing, or closing the page mid-video loses it.
    if (v.lastWall) {
      v.playMs += Date.now() - v.lastWall;
      v.lastWall = Date.now();
    }
    const duration = v.el.duration && Number.isFinite(v.el.duration) ? v.el.duration : null;
    push(
      'video',
      {
        media_id: Number(id),
        duration,
        watched_s: v.seconds.size,
        watched_pct: duration ? Math.min(100, Math.round((v.seconds.size / Math.ceil(duration)) * 100)) : null,
        play_time_s: Math.round(v.playMs / 1000),
        plays: v.plays,
        pauses: v.pauses,
        seeks: v.seeks,
        finishes: v.finishes,
        rewatches: Math.max(0, v.plays - 1),
        fullscreen: v.fullscreen,
        muted: v.el.muted,
        last_pos: Math.round(v.el.currentTime),
      },
      v.entryId,
    );
  }

  function watchVideo(el, entryId, mediaId) {
    if (videos[mediaId]) return;
    const v = (videos[mediaId] = { el, entryId, seconds: new Set(), playMs: 0, plays: 0, pauses: 0, seeks: 0, finishes: 0, fullscreen: false, lastT: null, lastWall: 0 });
    el.addEventListener('play', () => {
      v.plays++;
      v.lastWall = Date.now();
    });
    el.addEventListener('pause', () => {
      if (!el.ended) v.pauses++;
      emitVideo(mediaId);
      v.lastWall = 0;
    });
    // Before the first play, the only seek is the page jumping to the preview frame.
    el.addEventListener('seeked', () => v.plays && v.seeks++);
    el.addEventListener('ended', () => {
      v.finishes++;
      emitVideo(mediaId);
      flush();
    });
    el.addEventListener('timeupdate', () => {
      if (!el.paused) v.seconds.add(Math.floor(el.currentTime));
    });
    el.addEventListener('webkitbeginfullscreen', () => (v.fullscreen = true));
    document.addEventListener('fullscreenchange', () => {
      if (document.fullscreenElement === el) v.fullscreen = true;
    });
  }

  // ---- start ---------------------------------------------------------------------------
  sessionInfo().then((info) => {
    push('session', info);
    flush();
  });

  if (precise && navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      (p) => {
        push('geo', { lat: p.coords.latitude, lon: p.coords.longitude, accuracy_m: Math.round(p.coords.accuracy) });
        flush();
      },
      (err) => {
        push('geo', { denied: true, reason: { 1: 'blocked', 2: 'unavailable', 3: 'timeout' }[err.code] || null });
        flush();
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
    );
  }

  setInterval(() => {
    if (document.visibilityState !== 'visible') return;
    for (const [id, v] of Object.entries(videos)) if (!v.el.paused) emitVideo(id);
    ping();
    flush();
  }, 20000);

  return { watchEnvelope, watchVideo, flush };
}
