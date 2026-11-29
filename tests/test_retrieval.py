import socket

import pytest
import requests

from accesscheck import retrieval as r


@pytest.mark.parametrize("url", ["", "example.com", "ftp://example.com", "file:///tmp/x", "https://", "http://x:bad", "http://x:0", "http://x:65536", "http://user:secret@example.com", "https://exa mple.com", "http://example.com\\@localhost", "http://[fe80::1%25en0]/"])
def test_invalid_urls(url):
    with pytest.raises(r.RetrievalError):
        r.validate_url(url)


def test_normalize_url():
    assert r.validate_url(" HTTPS://Example.COM/path?q=x#fragment ") == "https://example.com/path?q=x"


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "172.16.0.1", "192.168.1.1", "169.254.169.254", "0.0.0.0", "100.64.0.1", "224.0.0.1", "::1", "fc00::1", "fe80::1", "::ffff:127.0.0.1", "2002:7f00:1::", "64:ff9b::7f00:1"])
def test_private_and_special_addresses_blocked(monkeypatch, address):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: [(None, None, None, None, (address, 80))])
    with pytest.raises(r.RetrievalError, match="public"):
        r.public_address("example.com", 80)


def test_mixed_dns_answers_blocked(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **kw: [(None, None, None, None, (a, 80)) for a in ["93.184.216.34", "127.0.0.1"]])
    with pytest.raises(r.RetrievalError):
        r.public_address("example.com", 80)


def test_dns_failure(monkeypatch):
    def fail(*a, **kw):
        raise socket.gaierror()
    monkeypatch.setattr(socket, "getaddrinfo", fail)
    with pytest.raises(r.RetrievalError, match="resolved"):
        r.public_address("invalid.example", 80)


class Response:
    def __init__(self, status=200, headers=None, body=b'<html lang="en"><title>Test</title></html>'):
        self.status_code = status
        self.headers = {"Content-Type": "text/html", **(headers or {})}
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_content(self, chunk_size):
        yield self.body


@pytest.fixture
def network(monkeypatch):
    responses, calls, addresses = [], [], []
    def public(host, port):
        addresses.append(host)
        if host in {"127.0.0.1", "::1"}:
            raise r.RetrievalError("Private destination")
        return "93.184.216.34"
    class Session:
        trust_env = True
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def mount(self, prefix, adapter):
            self.adapter = adapter
        def get(self, url, **kwargs):
            assert self.trust_env is False
            assert kwargs["allow_redirects"] is False
            assert kwargs["stream"] is True
            assert self.adapter.pool.host == "93.184.216.34"
            calls.append((url, kwargs))
            result = responses.pop(0)
            if isinstance(result, Exception):
                raise result
            return result
    monkeypatch.setattr(r, "public_address", public)
    monkeypatch.setattr(requests, "Session", Session)
    return responses, calls, addresses


def test_success_and_relative_redirect(network):
    responses, calls, hosts = network
    responses.extend([Response(302, {"Location": "/final"}), Response()])
    page = r._fetch_html("https://example.com/start")
    assert page.url == "https://example.com/final"
    assert b"<title>Test</title>" in page.html
    assert hosts == ["example.com", "example.com"]
    assert calls[0][1]["headers"]["Host"] == "example.com"


def test_redirect_to_private_never_requested(network):
    responses, calls, hosts = network
    responses.append(Response(302, {"Location": "http://127.0.0.1/"}))
    with pytest.raises(r.RetrievalError, match="Private"):
        r._fetch_html("https://example.com")
    assert len(calls) == 1


@pytest.mark.parametrize("response,message", [
    (Response(401), "Login-protected"), (Response(403), "blocked"), (Response(429), "rate-limited"),
    (Response(404), "HTTP 404"), (Response(500), "HTTP 500"),
    (Response(headers={"Content-Type": "application/json"}), "HTML"),
    (Response(headers={"Content-Length": str(r.MAX_BYTES + 1)}), "5 MiB"),
    (Response(body=b"x" * (r.MAX_BYTES + 1)), "5 MiB"),
    (Response(body=b'<form><input type="PASSWORD"></form>'), "password form"),
    (Response(302), "without a destination"),
    (requests.Timeout(), "timed out"),
    (requests.exceptions.SSLError(), "TLS"),
    (requests.ConnectionError(), "connection"),
])
def test_retrieval_errors(network, response, message):
    network[0].append(response)
    with pytest.raises(r.RetrievalError, match=message):
        r._fetch_html("https://example.com")


def test_redirect_limit(network):
    network[0].extend(Response(302, {"Location": "/again"}) for _ in range(6))
    with pytest.raises(r.RetrievalError, match="five-redirect"):
        r._fetch_html("https://example.com")
    assert len(network[1]) == 6


def test_https_adapter_pins_address_and_preserves_tls_identity():
    adapter = r.PinnedAdapter("https", "example.com", 443, "93.184.216.34")
    assert adapter.pool.host == "93.184.216.34"
    assert adapter.pool.assert_hostname == "example.com"
    assert adapter.pool.conn_kw["server_hostname"] == "example.com"
    request = requests.Request("GET", "https://example.com/").prepare()
    pool = adapter.get_connection_with_tls_context(request, verify=True)
    adapter.cert_verify(pool, request.url, True, None)
    assert pool.cert_reqs == "CERT_REQUIRED"
    adapter.close()


def test_deadline_terminates_worker(monkeypatch):
    events = []
    class Pipe:
        def close(self):
            events.append("pipe closed")
        def poll(self, timeout):
            assert timeout == 30
            return False
    class Process:
        def start(self):
            events.append("started")
        def is_alive(self):
            return "terminated" not in events
        def terminate(self):
            events.append("terminated")
        def join(self, timeout=None):
            events.append("joined")
        def close(self):
            events.append("process closed")
    class Context:
        def Pipe(self, duplex):
            return Pipe(), Pipe()
        def Process(self, **kwargs):
            return Process()
    monkeypatch.setattr(r.multiprocessing, "get_context", lambda *args: Context())
    with pytest.raises(r.RetrievalError, match="deadline"):
        r.fetch_html("https://example.com")
    assert "terminated" in events and "process closed" in events
