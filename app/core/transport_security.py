"""What a URL may carry: https anywhere, plain http only where it cannot leak.

The matrix asks for encryption in transit. The app already talks https to services,
but it also serves a dashboard and a phone bridge over plain http on the local
network, and nothing anywhere decides which of those is acceptable - so a key sent to
the wrong address would look exactly like a key sent to the right one.

The rules here are about *credentials*: a password, a token, an API key, a session
cookie, a one-time code.

* https is allowed to any host;
* plain http is allowed only to loopback, where the traffic does not leave the machine;
* plain http to a private LAN address is refused when the request carries credentials,
  and allowed only when the caller says it is LAN-only and carries none - the caller
  has to say it, this does not guess;
* plain http to a public host is refused outright, whatever it carries;
* a URL with a username or password inside it is refused: those end up in logs;
* a scheme that is not http or https is refused, and a URL that cannot be parsed is
  refused with the reason rather than a stack trace.
"""
from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit

LOOPBACK = "loopback"
PRIVATE = "private"
PUBLIC = "public"


class TransportSecurityError(RuntimeError):
    """The URL cannot be judged, or cannot be used for this kind of request."""


def describe(url: str) -> str:
    """loopback, private or public - from the host in the URL, not from its name."""
    parts = urlsplit(str(url or "").strip())
    host = (parts.hostname or "").strip("[]").lower()
    if not host:
        raise TransportSecurityError(f"the URL has no host: {url!r}")
    if host == "localhost" or host.endswith(".localhost"):
        return LOOPBACK
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return PUBLIC
    if address.is_loopback:
        return LOOPBACK
    if address.is_private or address.is_link_local:
        return PRIVATE
    return PUBLIC


def check(url: str, *, carries_credentials: bool = True, allow_private_http: bool = False) -> dict:
    """Whether this URL may be used, and why not when it may not."""
    text = str(url or "").strip()
    parts = urlsplit(text)
    scheme = (parts.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise TransportSecurityError(f"only http and https are allowed, not {scheme or 'nothing'}")
    if parts.username or parts.password:
        raise TransportSecurityError("a URL must not carry a username or password; they end up in logs")
    where = describe(text)
    if scheme == "https":
        return {"url": text, "allowed": True, "where": where, "reason": "https"}
    if where == LOOPBACK:
        return {"url": text, "allowed": True, "where": where,
                "reason": "plain http to loopback does not leave this machine"}
    if where == PRIVATE and allow_private_http and not carries_credentials:
        return {"url": text, "allowed": True, "where": where,
                "reason": "plain http on the local network, with nothing secret in it"}
    if where == PRIVATE:
        reason = ("plain http to a local address would put what it carries in clear on the "
                  "network; use https, or say it carries no credentials and is LAN-only")
    else:
        reason = "plain http to a public host is refused; anything it carries is readable on the way"
    return {"url": text, "allowed": False, "where": where, "reason": reason}


def require(url: str, **kwargs) -> str:
    """The URL when it is allowed, or TransportSecurityError with the reason."""
    verdict = check(url, **kwargs)
    if not verdict["allowed"]:
        raise TransportSecurityError(verdict["reason"])
    return verdict["url"]
