"""Narrow HTTPS allowlist plus per-hop DNS checks; never general URL fetching.

Only provider-controlled exact hosts are accepted. No user-controlled subdomains,
ports or arbitrary origins. This limits DNS rebinding exposure to trusted job
providers; it is not a claim that a string/DNS check pins arbitrary destinations.
"""
import asyncio
import ipaddress
import socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx

from backend.app.workflows.exceptions import StepFailure

SUPPORTED_HOSTS = ("boards.greenhouse.io", "job-boards.greenhouse.io", "jobs.lever.co")


def validate_job_url(url):
    try:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.username or parts.password or parts.port not in (None, 443) or parts.hostname not in SUPPORTED_HOSTS or "\\" in url or len(url) > 2000:
            raise ValueError()
    except ValueError:
        raise ValueError("Use pasted text or an HTTPS job URL on a supported Greenhouse/Lever host") from None
    return parts.hostname


async def validate_destination(url, resolver=None):
    hostname = validate_job_url(url)
    records = await (resolver(hostname) if resolver else asyncio.to_thread(socket.getaddrinfo, hostname, 443, type=socket.SOCK_STREAM))
    if not records or any(not ipaddress.ip_address(record[4][0]).is_global for record in records):
        raise ValueError("Job destination does not resolve exclusively to public addresses")


class HTMLText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden, self.chunks = 0, []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.hidden += 1
        elif tag in {"p", "li", "div", "br", "h1", "h2", "h3"}:
            self.chunks.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.chunks.append(data)


async def retrieve_job(url, settings, *, transport=None, resolver=None):
    try:
        timeout = httpx.Timeout(settings.job_read_timeout_seconds, connect=settings.job_connect_timeout_seconds)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False, transport=transport) as client:
            for redirect in range(settings.job_max_redirects + 1):
                await validate_destination(url, resolver)
                async with client.stream("GET", url, headers={"Accept": "text/html,text/plain", "User-Agent": "ApplyFlow-Job-Reader/1"}) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        if redirect == settings.job_max_redirects or not response.headers.get("location"):
                            raise ValueError("Redirect limit")
                        url = urljoin(url, response.headers["location"])
                        continue
                    if response.status_code != 200:
                        raise ValueError("Job page unavailable or restricted")
                    content_type = response.headers.get("content-type", "").split(";")[0]
                    if content_type not in {"text/html", "text/plain"}:
                        raise ValueError("Unsupported response format")
                    chunks, count = [], 0
                    async for chunk in response.aiter_bytes():
                        count += len(chunk)
                        if count > settings.job_max_response_bytes:
                            raise ValueError("Response too large")
                        chunks.append(chunk)
                    source = b"".join(chunks).decode("utf-8", errors="replace")
                    parser = HTMLText()
                    parser.feed(source)
                    text = "\n".join(line.strip() for line in "".join(parser.chunks).splitlines() if line.strip())
                    if any(marker in text.casefold() for marker in ("captcha", "sign in to view", "login required", "access denied")) or len(text) < 100 or len(text) > settings.max_job_characters:
                        raise ValueError("Paste required")
                    return text
    except (httpx.HTTPError, OSError, ValueError):
        raise StepFailure("JOB_INPUT_REQUIRED") from None
    raise StepFailure("JOB_INPUT_REQUIRED")
