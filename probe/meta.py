"""What Mapillary answers near the listings' doors: metadata only, no token and no signed links in the output."""
import collections, json, math, os, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
L = json.load(open('/tmp/leiloes.json'))['listings']
places = {}
for l in sorted(L, key=lambda l: -(l.get('price') or 0)):
    g = l.get('geo') or {}
    if g.get('precision') in ('numero', 'proximo', 'rua'):
        places.setdefault((g['lat'], g['lon']), (g['precision'], l['id'], l.get('city')))
print(len(places), 'places')
http = httpx.Client(timeout=30, headers={'Authorization': 'OAuth ' + os.environ['MAPILLARY_TOKEN']})
F = 'id,computed_geometry,geometry,computed_compass_angle,compass_angle,captured_at,is_pano,camera_type,width,height,quality_score,creator,sequence,thumb_1024_url'
tally = collections.Counter()
def ask(item):
    (lat, lon), (precision, id_, city) = item
    dy = 60 / 111320; dx = dy / math.cos(math.radians(lat))
    for attempt in range(2):
        try:
            t = time.monotonic()
            r = http.get('https://graph.mapillary.com/images', params={'bbox': f'{lon-dx:.6f},{lat-dy:.6f},{lon+dx:.6f},{lat+dy:.6f}', 'limit': 200, 'fields': F})
            tally[r.status_code] += 1
            if r.status_code != 200:
                if tally[r.status_code] < 3: print(r.status_code, json.dumps(r.json().get('error', {}))[:300])
                time.sleep(2); continue
            data = r.json().get('data', [])
            for d in data:
                d['thumb'] = bool(d.pop('thumb_1024_url', None))
            return {'lat': lat, 'lon': lon, 'precision': precision, 'id': id_, 'city': city, 'took': round(time.monotonic() - t, 2), 'images': data}
        except Exception as e:
            tally[type(e).__name__] += 1
    return {'lat': lat, 'lon': lon, 'precision': precision, 'id': id_, 'city': city, 'failed': True}
began = time.monotonic()
with ThreadPoolExecutor(4) as ex:
    out = list(ex.map(ask, list(places.items())))
print(tally, round(time.monotonic() - began), 's')
Path('/tmp/out').mkdir(exist_ok=True)
json.dump(out, open('/tmp/out/meta.json', 'w'))
