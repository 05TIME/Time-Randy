"""Restore the public URL path when Vercel forwards the function entrypoint."""

from __future__ import annotations

from urllib.parse import urlsplit

FUNCTION_PATHS = frozenset({"/api", "/api/index", "/api/index.py"})
ORIGINAL_PATH_KEYS = (
    "RAW_URI",
    "REQUEST_URI",
    "HTTP_X_FORWARDED_URI",
    "HTTP_X_INVOKE_PATH",
    "HTTP_X_MATCHED_PATH",
)


def original_public_path(environ: dict) -> str | None:
    for key in ORIGINAL_PATH_KEYS:
        raw = environ.get(key) or ""
        if not raw:
            continue
        candidate = urlsplit(raw).path or str(raw).split("?", 1)[0]
        if candidate and candidate not in FUNCTION_PATHS:
            return candidate
    return None


class RestorePublicPath:
    """Expose the visitor path to Flask instead of `/api/index.py`."""

    def __init__(self, wsgi_app):
        self.wsgi_app = wsgi_app

    def __call__(self, environ, start_response):
        path = environ.get("PATH_INFO") or ""
        if path in FUNCTION_PATHS:
            restored = original_public_path(environ)
            if restored:
                environ["PATH_INFO"] = restored
        return self.wsgi_app(environ, start_response)
