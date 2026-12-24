"""The real street stage over the published listings; pictures and records go to the artifact."""
import json, os, shutil, time
from pathlib import Path
import httpx
from screener import photos, street
L = json.load(open('/tmp/leiloes.json'))['listings']
class C: http = httpx.Client(timeout=30)
from screener import geocode
from screener.http import Client
before = {l['id']: l.get('geo') for l in L}
geocode.attach(L, Client('/tmp/http'), Path('data/cache/geo'), 840)
folder = Path('/tmp/photos'); out = Path('/tmp/out'); out.mkdir(exist_ok=True)
t = time.monotonic()
street.from_the_street(L, C, folder, time.monotonic() + 900, os.environ['MAPILLARY_TOKEN'], Path('data/cache/geo/cnefe') / photos.INDEX)
print(round(time.monotonic() - t), 's', photos.pictures_of(L))
print(street.publish(L, folder, out), 'pictures', sum(f.stat().st_size for f in (out / 'fotos').iterdir()) // 1024, 'KB')
json.dump([{k: l.get(k) for k in ('id', 'address', 'neighbourhood', 'city', 'geo', 'photos', 'photo_sources', 'photo_dates', 'photo_authors', 'price', 'kind')} for l in L], open(out / 'records.json', 'w'))
shutil.copy(folder / 'mapillary.json', out)
