"""Bounded public-web fetching: allowlisted hosts, private-IP checks and robots."""

import hashlib
import ipaddress
import socket
import time
from datetime import timedelta
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import requests
from django.db import transaction
from django.utils import timezone

from events.models import RateLimitBucket

UA = "VentiPeruEvents/0.1 (+public-event-calendar; respects robots.txt)"
MAX_BYTES = 4 * 1024 * 1024


class FetchBlocked(ValueError):
    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after


def validate_public_url(url, allowed_hosts):
    parts = urlsplit(url)
    if (
        parts.scheme not in ("http", "https")
        or parts.username
        or parts.password
        or parts.port not in (None, 80, 443)
    ):
        raise FetchBlocked("Only public HTTP(S) URLs on standard ports are supported")
    host = (parts.hostname or "").lower().rstrip(".")
    if host not in allowed_hosts:
        raise FetchBlocked("Host is outside the configured source allowlist")
    try:
        addresses = socket.getaddrinfo(
            host,
            parts.port or (443 if parts.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as e:
        raise FetchBlocked("Source DNS unavailable") from e
    if not addresses or any(
        not ipaddress.ip_address(addr[4][0]).is_global for addr in addresses
    ):
        raise FetchBlocked(
            "Private, loopback and reserved network addresses are not allowed"
        )
    return url


class PublicFetcher:
    def __init__(self, allowed_hosts):
        self.allowed_hosts = {h.lower().rstrip(".") for h in allowed_hosts if h}
        # Only www aliases and the published Luma domain migration are implicit.
        self.allowed_hosts |= {h.removeprefix("www.") for h in self.allowed_hosts}
        self.allowed_hosts |= {
            "www." + h for h in tuple(self.allowed_hosts) if not h.startswith("www.")
        }
        if self.allowed_hosts & {"lu.ma", "luma.com"}:
            self.allowed_hosts |= {"lu.ma", "luma.com", "www.luma.com"}
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.headers.update(
            {
                "User-Agent": UA,
                "Accept": "text/html,application/json,text/calendar;q=0.9",
            }
        )
        self.last_requests = {}
        self.robots = {}
        self.delays = {}

    def _request(self, url, headers=None, check_robots=False):
        for _ in range(5):
            validate_public_url(url, self.allowed_hosts)
            if check_robots:
                self.check_robots(url)
            host = urlsplit(url).hostname
            key = hashlib.sha256(("crawl-host:" + host).encode()).hexdigest()
            delay = self.delays.get(host, 2.0)
            with transaction.atomic():
                bucket, _ = RateLimitBucket.objects.get_or_create(
                    key=key, defaults={"expires_at": timezone.now()}
                )
                bucket = RateLimitBucket.objects.select_for_update().get(pk=bucket.pk)
                slot = max(timezone.now(), bucket.expires_at)
                bucket.expires_at = slot + timedelta(seconds=delay)
                bucket.save(update_fields=["expires_at"])
            remaining = (slot - timezone.now()).total_seconds()
            if remaining > 45:
                raise FetchBlocked(
                    "Domain crawl delay is still active", retry_after=remaining
                )
            if remaining > 0:
                time.sleep(remaining)
            response = self.session.get(
                url,
                headers=headers,
                timeout=(8, 20),
                allow_redirects=False,
                stream=True,
            )
            if response.is_redirect:
                target = urljoin(url, response.headers.get("Location", ""))
                response.close()
                url = target
                continue
            pieces = []
            size = 0
            for chunk in response.iter_content(65536):
                size += len(chunk)
                if size > MAX_BYTES:
                    response.close()
                    raise FetchBlocked("Page exceeds extraction size limit")
                pieces.append(chunk)
            response._content = b"".join(pieces)
            response._content_consumed = True
            # requests defaults unlabelled text/html to ISO-8859-1. Most public
            # event pages declare UTF-8 in HTML; preserve their Spanish dates.
            if "charset=" not in response.headers.get("Content-Type", "").lower():
                try:
                    response._content.decode("utf-8")
                    response.encoding = "utf-8"
                except UnicodeDecodeError:
                    pass
            response.close()
            return response
        raise FetchBlocked("Too many redirects")

    def check_robots(self, url):
        validate_public_url(url, self.allowed_hosts)
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self.robots:
            res = self._request(origin + "/robots.txt")
            if res.status_code in (401, 403, 429) or res.status_code >= 500:
                raise FetchBlocked(
                    "robots.txt unavailable or access denied; retry later",
                    status=res.status_code,
                    retry_after=res.headers.get("Retry-After"),
                )
            rp = RobotFileParser()
            rp.parse(res.text.splitlines() if res.ok else [])
            self.robots[origin] = rp
            self.delays[parts.hostname] = max(
                2.0, float(rp.crawl_delay(UA) or rp.crawl_delay("*") or 0)
            )
        if not self.robots[origin].can_fetch(UA, url):
            raise FetchBlocked("robots.txt excludes this URL")

    def get(self, url, headers=None):
        # Check robots on every redirect origin/path, not just the initial URL.
        res = self._request(url, headers=headers, check_robots=True)
        if res.status_code in (401, 403, 429):
            raise FetchBlocked(
                f"Source returned HTTP {res.status_code}; no bypass attempted",
                status=res.status_code,
                retry_after=res.headers.get("Retry-After"),
            )
        res.raise_for_status()
        return res
