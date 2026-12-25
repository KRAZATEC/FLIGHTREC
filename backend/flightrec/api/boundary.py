"""Bound input before framework decoding and never expose exception text."""

import re
from uuid import uuid4

from fastapi import Request
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from flightrec.probes import LIMIT, strict

CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "too_large",
    415: "json_required",
    422: "invalid_input",
    500: "internal_error",
    503: "unavailable",
}
SECRET = re.compile(
    r"(?i)(?:sk-[a-z0-9_-]{8,}|fr_[a-z0-9_-]{20,}|bearer\s+\S+|-----begin .*private key|gh[pousr]_[a-z0-9]{20,}|://[^/\s]+@)"
)
PRIVATE = {
    "password",
    "token",
    "accesstoken",
    "apikey",
    "secret",
    "authorization",
    "credential",
    "providerkey",
    "headers",
    "privatekey",
    "clientsecret",
}


def safe(value: object) -> bool:
    if isinstance(value, dict):
        return all(
            re.sub("[^a-z]", "", k.lower()) not in PRIVATE
            and safe(k)
            and safe(v)
            and (k != "schema_version" or type(v) is int)
            for k, v in value.items()
        )
    if isinstance(value, list):
        return all(safe(x) for x in value)
    if isinstance(value, str):
        return "\x00" not in value and SECRET.search(value) is None
    return True


def error(request: Request, status: int) -> JSONResponse:
    code = CODES.get(status, "request_failed")
    return JSONResponse(
        {
            "code": code,
            "message": code.replace("_", " "),
            "request_id": request.state.request_id,
            "details": {},
        },
        status_code=status,
        headers={"WWW-Authenticate": "Bearer"} if status == 401 else None,
    )


def allowed_origin(profile: str, origins: list[str]) -> bool:
    if not origins:
        return True
    return profile in ("dev", "demo") and origins in (
        ["http://127.0.0.1:5173"],
        ["http://localhost:5173"],
    )


class Boundary:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request = Request(scope, receive)
        request.state.request_id = str(uuid4())
        started = False

        async def guarded(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request.state.request_id
                headers["Cache-Control"] = "no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Content-Security-Policy"] = (
                    "default-src 'none'; frame-ancestors 'none'"
                )
            await send(message)

        async def reject(status: int) -> None:
            await error(request, status)(scope, receive, guarded)

        if len(request.headers.getlist("authorization")) > 1 or request.headers.get(
            "content-encoding"
        ):
            return await reject(400)
        if request.method not in ("GET", "HEAD") and not allowed_origin(
            request.app.state.profile, request.headers.getlist("origin")
        ):
            return await reject(403)
        if len(scope["query_string"]) > 1024 or any(
            k not in ("limit", "offset") or len(request.query_params.getlist(k)) != 1
            for k in request.query_params
        ):
            return await reject(400)
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > LIMIT:
                return await reject(413)
            body.extend(chunk)
        if body:
            if request.method in ("GET", "HEAD", "DELETE"):
                return await reject(400)
            if (
                request.headers.get("content-type", "").split(";")[0].strip().lower()
                != "application/json"
            ):
                return await reject(415)
            try:
                if not safe(strict(body.decode("utf8"))):
                    return await reject(422)
            except (ValueError, RecursionError):
                return await reject(422)

        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if delivered:
                return await receive()
            delivered = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        try:
            await self.app(scope, replay, guarded)
        except Exception:
            if started:
                raise
            await reject(500)
