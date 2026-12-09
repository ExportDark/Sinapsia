"""ASGI middleware: a body limit that does not trust Content-Length, and the optional API token."""

from __future__ import annotations

import hmac
import json
from collections.abc import Callable

from app.core.config import Settings, get_settings

MB = 1024 * 1024
MAX_PDF_BYTES = 20 * MB  # DECISIONS section 15.10
MAX_TEXT_BYTES = 2 * MB


def body_limit(method: str, path: str) -> int:
    """Largest body each route can have: the PDF (plus the multipart form), the text (a JSON string can spend up to
    six bytes per character escaped), and a small one for everything else."""
    if method == "POST" and path == "/documents":
        return MAX_PDF_BYTES + MB
    if method == "POST" and path == "/documents/text":
        return MAX_TEXT_BYTES * 3 + MB
    return MB


async def _reply(send, status: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})  # fmt: skip
    await send({"type": "http.response.body", "body": body})


class RequestGuard:
    """Rejects a request body over the limit while it is being read (chunked uploads have no Content-Length, and
    Starlette would write the whole thing to disk first) and, if `API_TOKEN` is set, requests without the token."""

    def __init__(self, app, settings: Callable[[], Settings] | None = None) -> None:
        self.app = app
        self._settings = settings

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        method, path = scope["method"], scope["path"]
        headers = {k.lower(): v for k, v in scope["headers"]}

        token = (self._settings or get_settings)().api_token_value
        if token and method != "OPTIONS" and path != "/health":
            given = headers.get(b"x-api-token", b"").decode("latin-1")
            if not hmac.compare_digest(given.encode(), token.encode()):
                await _reply(send, 401, "Falta el token de la API o no es válido (X-Api-Token)")
                return

        if method not in ("POST", "PUT", "PATCH"):
            await self.app(scope, receive, send)
            return
        limit = body_limit(method, path)
        declared = headers.get(b"content-length", b"")
        if declared.isdigit() and int(declared) > limit:
            await _reply(send, 413, "El cuerpo de la petición es demasiado grande")
            return

        received = 0
        started = too_large = False

        async def limited_receive():
            nonlocal received, too_large
            if too_large:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    # raising here would be caught by FastAPI's body parsing and shown as a 400: pretend the client
                    # left, throw away whatever the app answers, and send the 413 ourselves
                    too_large = True
                    return {"type": "http.disconnect"}
            return message

        async def tracking_send(message) -> None:
            nonlocal started
            if too_large:
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except Exception:
            if not too_large:
                raise
        if too_large and not started:
            await _reply(send, 413, "El cuerpo de la petición es demasiado grande")
