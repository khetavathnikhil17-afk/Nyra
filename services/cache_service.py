"""
Cache Service — Thin wrapper around OptimizedCacheService.

Provides the same CacheService API but delegates to the production-grade
OptimizedCacheService with O(1) LRU eviction, compression, and metrics.
"""

from performance.optimized_cache import OptimizedCacheService as CacheService

__all__ = ["CacheService"]
