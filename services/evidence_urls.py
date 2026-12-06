from urllib.parse import parse_qsl, urlencode, urlsplit


def canonical_url(value: str) -> str:
    url = urlsplit(value)
    identity_query = sorted(
        (name, entry) for name, entry in parse_qsl(url.query)
        if not name.casefold().startswith("utm_") and name.casefold() not in {"fbclid", "gclid"}
    )
    host = url.hostname or ""
    port = f":{url.port}" if url.port not in (None, 80, 443) else ""
    return f"{host}{port}{url.path.rstrip('/')}?{urlencode(identity_query)}"
