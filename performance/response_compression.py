"""
Response Compression — Gzip/Brotli middleware.

Transparent compression for API responses with content-type detection
and minimum size threshold.
"""

from __future__ import annotations

import gzip
import io
import logging
import time
from typing import Any, Optional

from performance.interfaces import CompressionResult, CompressionType

logger = logging.getLogger("nyra.performance.compression")

COMPRESSIBLE_TYPES = {
    "application/json",
    "application/javascript",
    "application/xml",
    "text/html",
    "text/css",
    "text/plain",
    "text/xml",
    "text/csv",
    "application/vnd.api+json",
}


class ResponseCompressor:
    """Compress response bodies with Gzip or Brotli."""

    def __init__(
        self,
        *,
        min_size_bytes: int = 1024,
        default_method: CompressionType = CompressionType.GZIP,
        gzip_level: int = 6,
        brotli_level: int = 4,
    ) -> None:
        self._min_size = min_size_bytes
        self._default_method = default_method
        self._gzip_level = gzip_level
        self._brotli_level = brotli_level
        self._brotli_available = False
        try:
            import brotli
            self._brotli_available = True
        except ImportError:
            pass
        self._total_saved_bytes = 0
        self._total_requests_compressed = 0

    def should_compress(self, content_type: str | None, size: int) -> bool:
        if size < self._min_size:
            return False
        if content_type is None:
            return False
        base_type = content_type.split(";")[0].strip().lower()
        return base_type in COMPRESSIBLE_TYPES

    def _resolve_method(self, method: CompressionType | None) -> CompressionType:
        """Resolve effective compression method, falling back if brotli unavailable."""
        effective = method or self._default_method
        if effective == CompressionType.BROTLI and not self._brotli_available:
            return CompressionType.GZIP
        return effective

    def _compress_bytes(self, data: bytes, method: CompressionType) -> bytes:
        """Compress raw bytes with the given method."""
        if method == CompressionType.GZIP:
            return gzip.compress(data, compresslevel=self._gzip_level)
        elif method == CompressionType.BROTLI:
            import brotli
            return brotli.compress(data, quality=self._brotli_level)
        return data

    def compress(
        self,
        data: bytes,
        method: CompressionType | None = None,
    ) -> CompressionResult:
        effective_method = self._resolve_method(method)
        compressed = self._compress_bytes(data, effective_method)

        if len(compressed) >= len(data):
            return CompressionResult(
                original_size=len(data),
                compressed_size=len(data),
                compression_type=CompressionType.NONE,
            )

        saved = len(data) - len(compressed)
        self._total_saved_bytes += saved
        self._total_requests_compressed += 1

        return CompressionResult(
            original_size=len(data),
            compressed_size=len(compressed),
            compression_type=effective_method,
        )

    def compress_data(self, data: bytes, method: CompressionType | None = None) -> bytes:
        effective_method = self._resolve_method(method)
        compressed = self._compress_bytes(data, effective_method)

        if len(compressed) >= len(data):
            return data
        return compressed

    def decompress(self, data: bytes, method: CompressionType) -> bytes:
        if method == CompressionType.GZIP:
            return gzip.decompress(data)
        elif method == CompressionType.BROTLI:
            import brotli
            return brotli.decompress(data)
        return data

    def negotiate(self, accept_encoding: str | None) -> CompressionType:
        if not accept_encoding:
            return self._default_method
        encodings = [e.strip().lower() for e in accept_encoding.split(",")]
        if self._brotli_available and any("br" in e for e in encodings):
            return CompressionType.BROTLI
        if any("gzip" in e for e in encodings):
            return CompressionType.GZIP
        if any("deflate" in e for e in encodings):
            return CompressionType.DEFLATE
        return CompressionType.NONE

    def get_stats(self) -> dict[str, Any]:
        return {
            "total_requests_compressed": self._total_requests_compressed,
            "total_bytes_saved": self._total_saved_bytes,
            "brotli_available": self._brotli_available,
            "min_size_threshold": self._min_size,
        }

    def reset_stats(self) -> None:
        self._total_saved_bytes = 0
        self._total_requests_compressed = 0
