"""Polite HTTP: one request every few seconds per host, on-disk cache, robots.txt respected.

Safe to use from several threads: the delay per host is shared by every Client in the process.
"""
import hashlib
import re
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "leiloes-screener/0.1 (personal research tool)"
MAX_BYTES = 40 * 1024 * 1024
# Rules that shut out only these are not about this tool, a personal scraper that names itself honestly (the owner's
# decision, 23 Dec 2026). They are noted in Client.names_ai; a rule for every robot, or for us, still applies.
AI_CRAWLERS = {"claudebot", "claude-web", "claude-user", "claude-searchbot", "anthropic-ai", "gptbot",
               "chatgpt-user", "oai-searchbot", "ccbot"}


class Blocked(Exception):
    """The site refuses automated access. Skip it; never work around it."""


class Missing(Exception):
    """A linked page no longer exists."""


_hosts: dict[str, list] = {}  # host -> [lock, time of the last request]
_hosts_guard = threading.Lock()


def _host(name: str) -> list:
    with _hosts_guard:
        return _hosts.setdefault(name, [threading.Lock(), 0.0])


class Unfit(ValueError):
    """The answer is a web page or far too large: asking again tomorrow would bring the same."""


class _LastRequest:
    """Dict-like view of the shared request times, for code that paces its own requests."""

    def get(self, host: str, default: float = 0.0) -> float:
        return _host(host.lower())[1] or default

    def __setitem__(self, host: str, when: float) -> None:
        _host(host.lower())[1] = when


def bans_ai(robots: str) -> str:
    """The AI crawler that robots.txt shuts out of the whole site, or ""."""
    agents, in_rules = [], False
    for line in robots.splitlines():
        key, _, value = line.split("#")[0].partition(":")
        key, value = key.strip().lower(), value.strip().lower()
        if key == "user-agent":
            if in_rules:
                agents, in_rules = [], False
            agents.append(value)
        elif key in ("allow", "disallow"):
            in_rules = True
            if key == "disallow" and value in ("/", "/*"):
                if named := AI_CRAWLERS.intersection(agents):
                    return sorted(named)[0]
    return ""


class Client:
    def __init__(self, cache_dir="data/cache", delay=3.0, max_age_hours=6.0):
        self.cache = Path(cache_dir)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.delay, self.max_age = delay, max_age_hours * 3600
        self.http = httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=40, follow_redirects=True)
        self._robots: dict[str, RobotFileParser] = {}
        self._robots_lock = threading.Lock()
        self.names_ai: dict[str, str] = {}  # host -> an AI crawler its robots.txt shuts out
        self._last = _LastRequest()

    def _fetch(self, url: str, data: dict | None = None) -> httpx.Response:
        host = _host(urlsplit(url).netloc.lower())
        with host[0]:
            wait = host[1] + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                if data is not None:  # never repeated: the first attempt may have arrived
                    return self.http.post(url, data=data)
                try:
                    return self.http.get(url)
                except httpx.TransportError:  # one retry for a dropped connection
                    time.sleep(self.delay * 3)
                    return self.http.get(url)
            finally:
                host[1] = time.monotonic()

    def _check(self, url: str) -> None:
        """Raise Blocked unless robots.txt lets us read this URL."""
        parts = urlsplit(url)
        with self._robots_lock:
            if parts.netloc not in self._robots:
                r = self._fetch(f"{parts.scheme}://{parts.netloc}/robots.txt")
                rp = RobotFileParser()
                if r.status_code == 200 and (named := bans_ai(r.text)):
                    self.names_ai[parts.netloc] = named
                if r.status_code in (401, 403, 429) or r.status_code >= 500:
                    rp.parse(["User-agent: *", "Disallow: /"])
                    rp.refused = r.status_code
                else:
                    rp.parse(r.text.splitlines() if r.status_code == 200 else [])
                self._robots[parts.netloc] = rp
            rp = self._robots[parts.netloc]
        if status := getattr(rp, "refused", 0):
            raise Blocked(f"{parts.netloc} refused us its robots.txt (HTTP {status})")
        if not rp.can_fetch(USER_AGENT, url):
            raise Blocked(f"robots.txt disallows {url}")

    def _allowed(self, url: str) -> bool:
        try:
            self._check(url)
        except Blocked:
            return False
        return True

    def _cached(self, url: str, suffix: str, max_age_hours: float | None) -> tuple[Path, bool]:
        max_age = self.max_age if max_age_hours is None or not self.max_age else max_age_hours * 3600
        path = self.cache / (hashlib.sha256(url.encode()).hexdigest()[:24] + suffix)
        return path, path.exists() and time.time() - path.stat().st_mtime < max_age

    def _response(self, url: str, data: dict | None = None) -> httpx.Response:
        self._check(url)
        r = self._fetch(url, data)
        if r.status_code in (401, 403, 429):
            raise Blocked(f"HTTP {r.status_code} at {url}")
        if r.status_code in (404, 410):
            raise Missing(url)
        return r

    def picture(self, url: str, seconds: float = 30.0, max_bytes: int = 15 * 1024 * 1024) -> bytes:
        """A photo or a PDF, under the same rules and never kept. A server that trickles is cut off after `seconds`. A web
        page in its place raises Blocked for a bot check and ValueError otherwise: it says nothing about the photo."""
        self._check(url)
        host = _host(urlsplit(url).netloc.lower())
        with host[0]:
            time.sleep(max(0.0, host[1] + self.delay - time.monotonic()))
            started, data = time.monotonic(), bytearray()
            try:
                with self.http.stream("GET", url, timeout=min(seconds, 20)) as r:
                    if r.status_code in (401, 403, 429):
                        raise Blocked(f"HTTP {r.status_code} at {url}")
                    if r.status_code in (404, 410):
                        raise Missing(url)
                    r.raise_for_status()
                    for block in r.iter_bytes():  # no block size: a full block could outlast the limit
                        data += block
                        if len(data) > max_bytes:
                            raise Unfit(f"too large at {url}")
                        if time.monotonic() - started > seconds:
                            raise ValueError(f"too slow at {url}")
            finally:
                host[1] = time.monotonic()
        head = data[:2000].decode("utf-8", "ignore").lstrip("\ufeff")
        _not_a_challenge(head, url)
        if head.lstrip()[:1] == "<" and re.search(r"<(!doctype html|html|head|body|script)", head, re.I):
            raise Unfit(f"a web page at {url}")
        return bytes(data)

    def _store(self, path: Path, data: bytes) -> None:
        temp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
        temp.write_bytes(data)
        temp.replace(path)

    def get(self, url: str, encoding: str | None = None, max_age_hours: float | None = None) -> str:
        path, fresh = self._cached(url, ".html", max_age_hours)
        if fresh:
            return path.read_bytes().decode("utf-8")
        r = self._response(url)
        if encoding:  # must be set before r.text is first read
            r.encoding = encoding
        _not_a_challenge(r.text[:2000], url)
        r.raise_for_status()
        self._store(path, r.text.encode("utf-8"))
        return r.text

    def post(self, url: str, data: dict) -> str:
        """A form that a public page posts itself, under the same rules as get. Never cached."""
        r = self._response(url, data)
        _not_a_challenge(r.text[:2000], url)
        r.raise_for_status()
        return r.text

    def get_bytes(self, url: str, max_age_hours: float | None = None) -> bytes:
        """A file such as a PDF, cached like a page. Files over MAX_BYTES are refused with ValueError."""
        path, fresh = self._cached(url, ".bin", max_age_hours)
        if fresh:
            return path.read_bytes()
        r = self._response(url)
        _not_a_challenge(r.content[:2000].decode("utf-8", "ignore"), url)
        r.raise_for_status()
        if len(r.content) > MAX_BYTES:
            raise ValueError(f"file too large at {url}")
        self._store(path, r.content)
        return r.content


def _not_a_challenge(head: str, url: str) -> None:
    if re.search(r"<title>(Just a moment|Radware)", head):
        raise Blocked(f"bot challenge at {url}")
