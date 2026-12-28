// Streams a photo or video from R2, only with a short-lived signed token issued after the
// server has checked the unlock time. Supports Range requests, which iPhone
// Safari needs to play video at all.
import { checkToken, getConfig } from '../../lib/core.js';

export async function onRequestGet({ request, env, params }) {
  const key = (params.path || []).map(decodeURIComponent).join('/');
  const token = new URL(request.url).searchParams.get('t');
  const cfg = await getConfig(env);
  if (!key.startsWith('countdown/') || !(await checkToken(cfg.sessionSecret, `media:${key}`, token))) {
    return new Response('Not found', { status: 404 });
  }

  const head = await env.MEDIA.head(key);
  if (!head) return new Response('Not found', { status: 404 });
  const size = head.size;

  const headers = new Headers({
    'content-type': head.httpMetadata?.contentType || 'video/mp4',
    'accept-ranges': 'bytes',
    'cache-control': 'private, max-age=43200',
    'x-robots-tag': 'noindex',
  });

  const range = request.headers.get('range');
  const m = range && range.match(/bytes=(\d*)-(\d*)/);
  if (m && (m[1] !== '' || m[2] !== '')) {
    let start;
    let end;
    if (m[1] === '') {
      // suffix range: last N bytes
      start = Math.max(0, size - Number(m[2]));
      end = size - 1;
    } else {
      start = Number(m[1]);
      end = m[2] === '' ? size - 1 : Math.min(Number(m[2]), size - 1);
    }
    if (start >= size || start > end) {
      return new Response(null, { status: 416, headers: { 'content-range': `bytes */${size}` } });
    }
    const obj = await env.MEDIA.get(key, { range: { offset: start, length: end - start + 1 } });
    headers.set('content-range', `bytes ${start}-${end}/${size}`);
    headers.set('content-length', String(end - start + 1));
    return new Response(obj.body, { status: 206, headers });
  }

  const obj = await env.MEDIA.get(key);
  headers.set('content-length', String(size));
  return new Response(obj.body, { status: 200, headers });
}
