"""Polite HTTP: one request every few seconds per host, on-disk cache, robots.txt respected."""
import hashlib
import re
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "leiloes-screener/0.1 (personal research tool)"


class Blocked(Exception):
    """The site refuses automated access. Skip it; never work around it."""


class Missing(Exception):
    """A linked page no longer exists."""


class Client:
    def __init__(self, cache_dir="data/cache", delay=3.0, max_age_hours=6.0):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.delay, self.max_age = delay, max_age_hours * 3600
        self.http = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=40, follow_redirects=True)
        self._last: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser] = {}

    def _fetch(self, url: str) -> httpx.Response:
        host = urlsplit(url).netloc
        wait = self._last.get(host, 0) + self.delay - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            try:
                return self.http.get(url)
            except httpx.TransportError:  # one retry for a dropped connection
                time.sleep(self.delay * 3)
                return self.http.get(url)
        finally:
            self._last[host] = time.monotonic()

    def _allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        if parts.netloc not in self._robots:
            r = self._fetch(f"{parts.scheme}://{parts.netloc}/robots.txt")
            rp = RobotFileParser()
            if r.status_code in (401, 403) or r.status_code >= 500:
                rp.parse(["User-agent: *", "Disallow: /"])
            else:
                rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            self._robots[parts.netloc] = rp
        return self._robots[parts.netloc].can_fetch(USER_AGENT, url)

    def get(self, url: str, encoding: str | None = None, max_age_hours: float | None = None) -> str:
        max_age = self.max_age if max_age_hours is None or not self.max_age else max_age_hours * 3600
        path = self.cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + ".html")
        if path.exists() and time.time() - path.stat().st_mtime < max_age:
            return path.read_text(encoding="utf-8")
        if not self._allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        r = self._fetch(url)
        if encoding:  # must be set before r.text is first read
            r.encoding = encoding
        if r.status_code in (401, 403, 429) or re.search(r"<title>(Just a moment|Radware)", r.text[:2000]):
            raise Blocked(f"HTTP {r.status_code} at {url}")
        if r.status_code in (404, 410):
            raise Missing(url)
        r.raise_for_status()
        path.write_text(r.text, encoding="utf-8")
        return r.text
