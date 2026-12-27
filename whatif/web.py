"""Reads public web pages as text, and finds the numbers on them. No LLM."""
import html
import io
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlsplit

import httpx2
import pypdf

NUMBER = re.compile(r"\d{1,3}(?:[ \u00a0\u202f,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?")


def numbers_on(text: str) -> set[float]:
    found = set()
    for token in NUMBER.findall(text):
        token = re.sub(r"[ \u00a0\u202f]", "", token)
        token = re.sub(r",(?=\d{3}(?:\D|$))", "", token)  # 83,678 -> 83678
        found.add(float(token.replace(",", ".")))  # 83678,5 -> 83678.5
    return found


def check_public(url: str) -> None:
    """The model picks URLs, so keep it away from this machine and the local network."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError(f"not a web address: {url}")
    for info in socket.getaddrinfo(parts.hostname, None):
        if not ipaddress.ip_address(info[4][0]).is_global:
            raise ValueError(f"not a public address: {url}")


def fetch_page(url: str) -> str:
    """Raw page text. The SDK's own WebFetch gives a summary, which numbers can't be checked against."""
    current = url
    for _ in range(5):
        check_public(current)
        r = httpx2.get(current, timeout=10, headers={"User-Agent": "whatif/0.2"})
        if not r.is_redirect:
            break
        current = urljoin(current, r.headers["location"])
    r.raise_for_status()
    if "json" in r.headers.get("content-type", ""):
        return r.text
    if "pdf" in r.headers.get("content-type", ""):
        try:
            return "\n".join(page.extract_text() or "" for page in pypdf.PdfReader(io.BytesIO(r.content)).pages[:80])
        except pypdf.errors.PyPdfError as err:
            raise ValueError(f"cannot read this PDF: {err}") from None
    if not r.headers.get("content-type", "").startswith("text/"):
        raise ValueError(f"not a text page: {r.headers.get('content-type')}")
    text = re.sub(r"(?s)<(script|style).*?</\1>", " ", r.text)
    text = re.sub(r"(?i)</(tr|p|div|li|h\d)>|<br[^>]*>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", " | ", text))
    lines = (re.sub(r"[ \t]*\|[| \t]*", " | ", line).strip(" |") for line in text.splitlines())
    return "\n".join(line for line in lines if line)
