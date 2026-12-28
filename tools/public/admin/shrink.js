// Shrinks a camera video to 1080p H.264 on the phone, using its own video chip (WebCodecs),
// and hands out the result in upload-sized parts while it is still being made. Shrinking and
// uploading overlap, and the whole video never has to fit in memory.
import { Input, Output, Conversion, BlobSource, StreamTarget, Mp4OutputFormat, MP4, QTFF, Quality } from './vendor/mediabunny.mjs';

const LONG_SIDE = 1920;
const FULL_HD = 1920 * 1080;
const BITRATE = 5_000_000; // at 1080p; plenty for a phone screen
const STALL_MS = 30_000;
const even = (n) => Math.max(2, Math.round(n / 2) * 2);

// Returns null when shrinking wouldn't pay off, or this browser can't do it.
export async function planShrink(file) {
  if (!('VideoEncoder' in window) || !('VideoDecoder' in window)) return null;
  const input = new Input({ source: new BlobSource(file), formats: [MP4, QTFF] });
  const video = await input.getPrimaryVideoTrack();
  if (!video || !(await video.canDecode())) return null;
  const [w, h, duration, stats, hdr] = await Promise.all([
    video.getDisplayWidth(),
    video.getDisplayHeight(),
    input.computeDuration(),
    video.computePacketStats(120),
    video.hasHighDynamicRange(),
  ]);
  const scale = Math.min(1, LONG_SIDE / Math.max(w, h));
  // HDR frames get normal colours by being redrawn at the new size. With no resize they would
  // be re-encoded as they are and could come out grey, so leave those alone.
  if (hdr && scale === 1) return null;
  const width = even(w * scale);
  const height = even(h * scale);
  const bitrate = Math.round(BITRATE * Math.min(1, Math.max(0.4, (width * height) / FULL_HD)));
  if ((file.size * 8) / duration < bitrate * 1.6) return null; // already small
  const hasAudio = Boolean(await input.getPrimaryAudioTrack());
  return { input, width, height, bitrate, hasAudio, frameRate: stats.averagePacketRate > 33 ? 30 : undefined };
}

// sendPart(blob, n) must return a promise. Parts are partSize bytes each, except the last.
export async function shrink(plan, { partSize, sendPart, onProgress }) {
  let first = null; // held back: the index at the front of the file is only filled in at the end
  let firstLen = 0;
  let buf = new Uint8Array(partSize);
  let used = 0;
  let end = 0;
  let n = 1;
  let produced = 0;
  const inFlight = new Set();
  let failed = null;

  const send = async (bytes, number) => {
    const job = sendPart(new Blob([bytes]), number)
      .catch((err) => { failed ||= err; })
      .finally(() => inFlight.delete(job));
    inFlight.add(job);
    // Waiting here pauses the encoder, so a slow connection can't fill the memory.
    if (inFlight.size >= 4) await Promise.race(inFlight);
  };

  const writable = new WritableStream({
    async write({ data, position }) {
      if (failed) throw failed;
      if (position < end) {
        // Filling in the reserved space. It always sits inside the first part.
        const target = first || buf;
        if (position + data.length > (first ? firstLen : used)) throw new Error('unexpected rewrite');
        target.set(data, position);
        return;
      }
      if (position > end) throw new Error('unexpected gap');
      end += data.length;
      for (let off = 0; off < data.length; ) {
        const take = Math.min(partSize - used, data.length - off);
        buf.set(data.subarray(off, off + take), used);
        used += take;
        off += take;
        if (used === partSize) {
          const full = buf;
          buf = new Uint8Array(partSize);
          used = 0;
          if (n === 1) {
            first = full;
            firstLen = partSize;
          } else await send(full, n);
          n++;
          produced = end;
        }
      }
    },
  });

  const conversion = await Conversion.init({
    input: plan.input,
    output: new Output({ format: new Mp4OutputFormat({ fastStart: 'reserve' }), target: new StreamTarget(writable) }),
    tracks: 'primary',
    video: {
      width: plan.width,
      height: plan.height,
      fit: 'fill',
      codec: 'avc',
      quality: new Quality({ bitrate: plan.bitrate }),
      frameRate: plan.frameRate,
      keyFrameInterval: 2,
      forceTranscode: true,
    },
    showWarnings: false,
  });
  // Never drop the sound silently: the caller sends the original instead.
  if (!conversion.isValid || conversion.utilizedTracks.length < (plan.hasAudio ? 2 : 1)) throw new Error("can't convert");

  let last = Date.now();
  conversion.onProgress = (p) => {
    last = Date.now();
    onProgress(p, Math.max(produced, end));
  };
  const watchdog = setInterval(() => {
    if (inFlight.size) last = Date.now(); // waiting for the network, not stuck
    if (failed || Date.now() - last > STALL_MS) conversion.cancel();
  }, 1000);
  try {
    await conversion.execute();
  } catch (err) {
    throw failed || err;
  } finally {
    clearInterval(watchdog);
  }
  onProgress(1, end);
  if (first) {
    if (used) await send(buf.subarray(0, used), n);
    await send(first, 1);
  } else await send(buf.subarray(0, used), 1);
  while (inFlight.size) await Promise.race(inFlight);
  if (failed) throw failed;
  return { width: plan.width, height: plan.height };
}
