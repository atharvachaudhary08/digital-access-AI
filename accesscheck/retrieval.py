"""Public-only retrieval with DNS pinning, validated redirects and bounded work."""
import ipaddress
import multiprocessing
import re
import socket
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3 import HTTPConnectionPool, HTTPSConnectionPool

MAX_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 5
DEADLINE_SECONDS = 30


class RetrievalError(ValueError):
    """An expected submission/retrieval error safe to show to the user."""


@dataclass
class RetrievedPage:
    url: str
    html: bytes


def validate_url(raw: str) -> str:
    url = raw.strip()
    if not url or re.search(r"[\x00-\x20\x7f\\]", url):
        raise RetrievalError("Enter a valid URL without spaces or control characters.")
    try:
        parts = urlsplit(url)
        if parts.scheme.lower() not in {"http", "https"} or not parts.hostname:
            raise ValueError
        if parts.username is not None or parts.password is not None:
            raise RetrievalError("URLs containing credentials are not supported.")
        host = parts.hostname.encode("idna").decode("ascii").lower()
        if "%" in host or not host or parts.port == 0:
            raise ValueError
        port = parts.port
    except (ValueError, UnicodeError) as exc:
        if isinstance(exc, RetrievalError):
            raise
        raise RetrievalError("Enter a valid, explicit HTTP or HTTPS URL.") from exc
    authority = f"[{host}]" if ":" in host else host
    if port is not None:
        authority += f":{port}"
    return urlunsplit((parts.scheme.lower(), authority, parts.path or "/", parts.query, ""))


def public_address(host: str, port: int) -> str:
    try:
        addresses = sorted({entry[4][0] for entry in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)})
    except OSError as exc:
        raise RetrievalError("The website hostname could not be resolved.") from exc
    if not addresses:
        raise RetrievalError("The website hostname has no usable addresses.")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        # Reject transition/mapped forms too: their embedded endpoint can differ.
        if not ip.is_global or ip.is_multicast or (isinstance(ip, ipaddress.IPv6Address) and
                (ip.ipv4_mapped or ip.sixtofour or ip.teredo or ip in ipaddress.ip_network("64:ff9b::/96"))):
            raise RetrievalError("Only public internet destinations are supported; private or special network addresses are blocked.")
    return addresses[0]


class PinnedAdapter(HTTPAdapter):
    """Connect to the validated IP, retaining the original HTTPS identity."""
    def __init__(self, scheme: str, host: str, port: int, address: str):
        super().__init__(max_retries=0)
        if scheme == "https":
            self.pool = HTTPSConnectionPool(address, port, assert_hostname=host, server_hostname=host, maxsize=1)
        else:
            self.pool = HTTPConnectionPool(address, port, maxsize=1)

    def get_connection_with_tls_context(self, request, verify, proxies=None, cert=None):
        return self.pool

    def get_connection(self, url, proxies=None):
        return self.pool

    def close(self):
        self.pool.close()
        super().close()


def _fetch_html(url: str) -> RetrievedPage:
    deadline = time.monotonic() + DEADLINE_SECONDS
    current = validate_url(url)
    try:
        for redirect in range(MAX_REDIRECTS + 1):
            if time.monotonic() >= deadline:
                raise RetrievalError("Website retrieval exceeded the 30-second deadline.")
            parts = urlsplit(current)
            port = parts.port or (443 if parts.scheme == "https" else 80)
            address = public_address(parts.hostname, port)
            # A fresh session per hop avoids forwarding cookies or credentials.
            with requests.Session() as session:
                session.trust_env = False
                session.mount(parts.scheme + "://", PinnedAdapter(parts.scheme, parts.hostname, port, address))
                with session.get(current, allow_redirects=False, stream=True, timeout=(5, 5), headers={
                    "Host": parts.netloc, "User-Agent": "AccessCheck/0.1 (static accessibility audit)",
                    "Accept": "text/html, application/xhtml+xml", "Accept-Encoding": "identity",
                }) as response:
                    if response.status_code in {301, 302, 303, 307, 308}:
                        if redirect >= MAX_REDIRECTS:
                            raise RetrievalError("The website exceeded the five-redirect limit.")
                        location = response.headers.get("Location")
                        if not location:
                            raise RetrievalError("The website returned a redirect without a destination.")
                        current = validate_url(urljoin(current, location))
                        continue
                    if response.status_code == 401 or response.headers.get("WWW-Authenticate"):
                        raise RetrievalError("Login-protected webpages are not supported.")
                    if response.status_code in {403, 429}:
                        raise RetrievalError("The website blocked or rate-limited the request.")
                    if not 200 <= response.status_code < 300:
                        raise RetrievalError(f"The website returned HTTP {response.status_code}.")
                    media_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
                    if media_type not in {"text/html", "application/xhtml+xml"}:
                        raise RetrievalError("The URL did not return an HTML webpage.")
                    size_header = response.headers.get("Content-Length", "")
                    if size_header.isdigit() and int(size_header) > MAX_BYTES:
                        raise RetrievalError("The HTML response exceeds the 5 MiB limit.")
                    body = bytearray()
                    for chunk in response.iter_content(chunk_size=16384):
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise RetrievalError("The HTML response exceeds the 5 MiB limit.")
                        if time.monotonic() >= deadline:
                            raise RetrievalError("Website retrieval exceeded the 30-second deadline.")
                    html = bytes(body)
                    soup = BeautifulSoup(html, "html.parser")
                    if any(str(e.get("type", "")).lower() == "password" for e in soup.find_all("input")):
                        raise RetrievalError("This page contains a password form; login-protected content is not supported.")
                    return RetrievedPage(current, html)
    except requests.Timeout as exc:
        raise RetrievalError("The website connection or response timed out.") from exc
    except requests.exceptions.SSLError as exc:
        raise RetrievalError("The website's TLS certificate could not be verified.") from exc
    except requests.RequestException as exc:
        raise RetrievalError("The website could not be retrieved due to a connection or response error.") from exc
    raise RetrievalError("The website could not be retrieved.")


def _worker(url, pipe):
    try:
        pipe.send((True, _fetch_html(url)))
    except RetrievalError as exc:
        pipe.send((False, str(exc)))
    except Exception:
        pipe.send((False, "An unexpected error occurred while retrieving the website."))
    finally:
        pipe.close()


def fetch_html(url: str) -> RetrievedPage:
    """A process deadline also bounds DNS lookup and slow-drip responses."""
    url = validate_url(url)
    context = multiprocessing.get_context("spawn")
    receiving, sending = context.Pipe(duplex=False)
    process = context.Process(target=_worker, args=(url, sending), daemon=True)
    process.start()
    sending.close()
    try:
        if not receiving.poll(DEADLINE_SECONDS):
            raise RetrievalError("Website retrieval exceeded the 30-second deadline.")
        try:
            ok, result = receiving.recv()
        except EOFError as exc:
            raise RetrievalError("The retrieval process stopped unexpectedly.") from exc
        if not ok:
            raise RetrievalError(result)
        return result
    finally:
        receiving.close()
        if process.is_alive():
            process.terminate()
        process.join(timeout=1)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()
