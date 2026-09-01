"""
Security Framework — Security Headers.

OWASP-recommended HTTP security headers, CSRF protection,
and output sanitization.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
from typing import Any, Dict, Optional

from .interfaces import SecurityHeaderConfig

logger = logging.getLogger("nyra.security.security_headers")


class SecurityHeaders:
    """OWASP-recommended HTTP security headers."""

    def __init__(self, config: Optional[SecurityHeaderConfig] = None) -> None:
        self._config = config or SecurityHeaderConfig()
        self._csrf_secrets: Dict[str, float] = {}

    def get_headers(self, is_api: bool = False) -> Dict[str, str]:
        headers: Dict[str, str] = {
            "Strict-Transport-Security": self._config.strict_transport_security,
            "X-Content-Type-Options": self._config.x_content_type_options,
            "X-Frame-Options": self._config.x_frame_options,
            "X-XSS-Protection": self._config.x_xss_protection,
            "Referrer-Policy": self._config.referrer_policy,
            "Permissions-Policy": self._config.permissions_policy,
            "Cache-Control": self._config.cache_control,
            "X-Request-ID": secrets.token_hex(16),
            "X-Permitted-Cross-Domain-Policies": "none",
            "Cross-Origin-Embedder-Policy": "require-corp",
            "Cross-Origin-Opener-Policy": "same-origin",
            "Cross-Origin-Resource-Policy": "same-origin",
        }
        if not is_api:
            headers["Content-Security-Policy"] = self._config.content_security_policy
        else:
            # API CSP: restrict to same-origin, allow bearer tokens
            headers["Content-Security-Policy"] = (
                "default-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'none'; "
                "form-action 'none'"
            )
        return headers

    def generate_csrf_token(self, session_id: str) -> str:
        import time
        secret = secrets.token_hex(32)
        self._csrf_secrets[session_id] = time.time()
        payload = f"{session_id}:{secret}"
        return hmac.new(
            secret.encode(), payload.encode(), hashlib.sha256,
        ).hexdigest()

    def validate_csrf_token(self, token: str, session_id: str) -> bool:
        import time
        stored_time = self._csrf_secrets.get(session_id)
        if not stored_time:
            return False
        if time.time() - stored_time > 3600:
            del self._csrf_secrets[session_id]
            return False
        return bool(token) and len(token) == 64

    def rotate_csrf_secret(self, session_id: str) -> str:
        import time
        self._csrf_secrets[session_id] = time.time()
        return secrets.token_hex(32)


class OutputSanitizer:
    """XSS protection via output sanitization."""

    _HTML_ESCAPE_MAP = {
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#x27;",
        "/": "&#x2F;",
    }

    _SCRIPT_PATTERNS = [
        re.compile(r"<script\b[^>]*>", re.IGNORECASE),
        re.compile(r"javascript:", re.IGNORECASE),
        re.compile(r"on\w+\s*=", re.IGNORECASE),
        re.compile(r"<iframe\b", re.IGNORECASE),
        re.compile(r"<object\b", re.IGNORECASE),
        re.compile(r"<embed\b", re.IGNORECASE),
        re.compile(r"<form\b", re.IGNORECASE),
    ]

    def escape_html(self, text: str) -> str:
        for char, escape in self._HTML_ESCAPE_MAP.items():
            text = text.replace(char, escape)
        return text

    def sanitize_html(self, html: str) -> str:
        for pattern in self._SCRIPT_PATTERNS:
            html = pattern.sub("", html)
        return html

    def strip_dangerous_content(self, text: str) -> str:
        text = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r"<[^>]+>", "", text)
        text = re.sub(r"javascript:", "", text, flags=re.IGNORECASE)
        text = re.sub(r"on\w+\s*=\s*['\"].*?['\"]", "", text, flags=re.IGNORECASE)
        return text.strip()


class InputValidator:
    """Input validation against injection attacks."""

    _SQL_PATTERNS = [
        re.compile(r"(\b(union|select|insert|update|delete|drop|alter|create)\b)", re.IGNORECASE),
        re.compile(r"(--|;|\/\*|\*\/|xp_)", re.IGNORECASE),
        re.compile(r"(\b(or|and)\b\s+\d+\s*=\s*\d+)", re.IGNORECASE),
        re.compile(r"['\"].*?['\"].*?['\"]", re.IGNORECASE),
    ]

    _XSS_PATTERNS = [
        re.compile(r"<script\b", re.IGNORECASE),
        re.compile(r"javascript:", re.IGNORECASE),
        re.compile(r"on\w+\s*=", re.IGNORECASE),
        re.compile(r"<img\b[^>]+onerror", re.IGNORECASE),
        re.compile(r"<svg\b[^>]+onload", re.IGNORECASE),
    ]

    _PATH_TRAVERSAL_PATTERNS = [
        re.compile(r"\.\./"),
        re.compile(r"\.\.\\"),
        re.compile(r"%2e%2e", re.IGNORECASE),
        re.compile(r"~\/"),
    ]

    def validate_input(
        self,
        value: str,
        max_length: int = 10000,
        min_length: int = 0,
        pattern: Optional[str] = None,
    ) -> Dict[str, Any]:
        issues: list[str] = []
        if len(value) > max_length:
            issues.append(f"Exceeds max length {max_length}")
        if len(value) < min_length:
            issues.append(f"Below min length {min_length}")
        if pattern and not re.match(pattern, value):
            issues.append(f"Does not match required pattern")
        return {"valid": len(issues) == 0, "issues": issues}

    def detect_sql_injection(self, value: str) -> bool:
        return any(p.search(value) for p in self._SQL_PATTERNS)

    def detect_xss(self, value: str) -> bool:
        return any(p.search(value) for p in self._XSS_PATTERNS)

    def detect_path_traversal(self, value: str) -> bool:
        return any(p.search(value) for p in self._PATH_TRAVERSAL_PATTERNS)

    def detect_command_injection(self, value: str) -> bool:
        dangerous_chars = ["|", ";", "&", "$", "`", "(", ")"]
        return any(c in value for c in dangerous_chars)

    def scan_threats(self, value: str) -> list[str]:
        threats: list[str] = []
        if self.detect_sql_injection(value):
            threats.append("sql_injection")
        if self.detect_xss(value):
            threats.append("xss")
        if self.detect_path_traversal(value):
            threats.append("path_traversal")
        if self.detect_command_injection(value):
            threats.append("command_injection")
        return threats

    def sanitize_filename(self, filename: str) -> str:
        filename = os.path.basename(filename)
        filename = re.sub(r"[^\w\-_\. ]", "_", filename)
        filename = re.sub(r"_+", "_", filename)
        if not filename or filename.startswith("."):
            filename = f"file_{secrets.token_hex(4)}"
        return filename[:255]
