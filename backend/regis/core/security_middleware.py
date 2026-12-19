"""Security middleware for headers and CSRF protection."""

from __future__ import annotations

from typing import Callable

from fastapi import FastAPI, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Add security headers to all responses."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        hsts_max_age: int = 31536000,
        csp: str | None = None,
    ) -> None:
        super().__init__(app)
        self.hsts_max_age = hsts_max_age
        self.csp = csp or "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'"

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # HSTS - only add for HTTPS
        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = f"max-age={self.hsts_max_age}; includeSubDomains"

        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"

        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"

        # XSS protection (legacy but still useful)
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # Referrer policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # Content Security Policy
        response.headers["Content-Security-Policy"] = self.csp

        # Permissions policy
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        return response


class CSRFMiddleware(BaseHTTPMiddleware):
    """CSRF protection for state-changing requests.

    Uses double-submit cookie pattern:
    - Sets a CSRF token in a secure, HttpOnly cookie on safe requests
    - Validates the token on state-changing requests (POST, PUT, PATCH, DELETE)
    - Token can be sent via header (X-CSRF-Token) or form field (csrf_token)

    Only applies to requests that use cookie-based authentication.
    Requests with Authorization: Bearer or X-API-Key headers are exempt.
    """

    def __init__(
        self,
        app: ASGIApp,
        *,
        secret_key: str,
        cookie_name: str = "csrf_token",
        header_name: str = "X-CSRF-Token",
        form_field: str = "csrf_token",
        safe_methods: frozenset[str] | None = None,
        cookie_secure: bool = True,
        cookie_httponly: bool = True,
        cookie_samesite: str = "lax",
    ) -> None:
        super().__init__(app)
        self.secret_key = secret_key
        self.cookie_name = cookie_name
        self.header_name = header_name
        self.form_field = form_field
        self.safe_methods = safe_methods or frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
        self.cookie_secure = cookie_secure
        self.cookie_httponly = cookie_httponly
        self.cookie_samesite = cookie_samesite

    def _generate_token(self) -> str:
        import secrets
        return secrets.token_urlsafe(32)

    def _validate_token(self, request_token: str, cookie_token: str) -> bool:
        import hmac
        return hmac.compare_digest(request_token, cookie_token)

    def _is_cookie_auth(self, request: Request) -> bool:
        """Check if request uses cookie-based authentication (no Bearer/API key)."""
        auth_header = request.headers.get("Authorization", "")
        api_key = request.headers.get("X-API-Key", "")
        # If Bearer token or API key is present, it's not cookie auth
        if auth_header.startswith("Bearer ") or api_key:
            return False
        # If session cookie is present, it's cookie auth
        return "session" in request.cookies or "auth" in request.cookies

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Skip CSRF for safe methods
        if request.method in self.safe_methods:
            response = await call_next(request)
            # Set CSRF cookie if not present and using cookie auth
            if self._is_cookie_auth(request) and self.cookie_name not in request.cookies:
                token = self._generate_token()
                response.set_cookie(
                    self.cookie_name,
                    token,
                    secure=self.cookie_secure,
                    httponly=self.cookie_httponly,
                    samesite=self.cookie_samesite,
                    path="/",
                )
            return response

        # Skip CSRF for non-cookie auth (Bearer tokens, API keys)
        if not self._is_cookie_auth(request):
            return await call_next(request)

        # For state-changing methods with cookie auth, validate CSRF token
        cookie_token = request.cookies.get(self.cookie_name)
        if not cookie_token:
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="CSRF token missing")

        # Check header first
        request_token = request.headers.get(self.header_name)

        # If not in header, try form data
        if not request_token:
            form = await request.form()
            form_value = form.get(self.form_field)
            if isinstance(form_value, str):
                request_token = form_value

        if not request_token or not self._validate_token(request_token, cookie_token):
            from fastapi import HTTPException
            raise HTTPException(status_code=403, detail="Invalid CSRF token")

        # Valid token - proceed
        response = await call_next(request)
        return response


def add_security_middleware(app: FastAPI, secret_key: str, csp_policy: str | None = None, hsts_max_age: int = 31536000) -> None:
    """Add security middleware to the FastAPI app."""
    app.add_middleware(SecurityHeadersMiddleware, csp=csp_policy, hsts_max_age=hsts_max_age)
    app.add_middleware(CSRFMiddleware, secret_key=secret_key)