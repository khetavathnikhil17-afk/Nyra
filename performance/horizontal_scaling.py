"""
Horizontal Scaling — Multi-instance coordination.

Service discovery, consistent hashing, leader election,
and health-based routing.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import uuid
from typing import Any, Callable, Coroutine, Optional

from performance.interfaces import HorizontalScalingConfig, ScalingStrategy

logger = logging.getLogger("nyra.performance.horizontal_scaling")


class ServiceInstance:
    """Represents a single service instance."""

    def __init__(
        self,
        instance_id: str,
        host: str,
        port: int,
        *,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.instance_id = instance_id
        self.host = host
        self.port = port
        self.metadata = metadata or {}
        self.healthy = True
        self.weight = 1.0
        self.connections = 0
        self.last_health_check = time.time()
        self.registered_at = time.time()

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "instance_id": self.instance_id,
            "host": self.host,
            "port": self.port,
            "healthy": self.healthy,
            "weight": self.weight,
            "connections": self.connections,
            "url": self.url,
        }


class ConsistentHashRing:
    """Consistent hashing for request routing."""

    def __init__(self, virtual_nodes: int = 150) -> None:
        self._virtual_nodes = virtual_nodes
        self._ring: dict[int, str] = {}
        self._sorted_keys: list[int] = []

    def add_instance(self, instance_id: str) -> None:
        for i in range(self._virtual_nodes):
            key = hashlib.sha256(f"{instance_id}:vn{i}".encode()).hexdigest()
            hash_val = int(key, 16)
            self._ring[hash_val] = instance_id
        self._sorted_keys = sorted(self._ring.keys())

    def remove_instance(self, instance_id: str) -> None:
        to_remove = [
            h for h, iid in self._ring.items() if iid == instance_id
        ]
        for h in to_remove:
            del self._ring[h]
        self._sorted_keys = sorted(self._ring.keys())

    def get_instance(self, key: str) -> str | None:
        if not self._sorted_keys:
            return None
        hash_val = int(hashlib.sha256(key.encode()).hexdigest(), 16)
        idx = _bisect_right(self._sorted_keys, hash_val) % len(self._sorted_keys)
        return self._ring[self._sorted_keys[idx]]

    def get_distribution(self) -> dict[str, int]:
        dist: dict[str, int] = {}
        for instance_id in self._ring.values():
            dist[instance_id] = dist.get(instance_id, 0) + 1
        return dist


class ServiceRegistry:
    """Service discovery and instance registry."""

    def __init__(self) -> None:
        self._instances: dict[str, ServiceInstance] = {}
        self._hash_ring = ConsistentHashRing()
        self._leader_id: str | None = None

    def register(self, instance: ServiceInstance) -> None:
        self._instances[instance.instance_id] = instance
        self._hash_ring.add_instance(instance.instance_id)
        logger.info("Registered instance: %s", instance.instance_id)

    def deregister(self, instance_id: str) -> None:
        self._instances.pop(instance_id, None)
        self._hash_ring.remove_instance(instance_id)
        if self._leader_id == instance_id:
            self._leader_id = None
        logger.info("Deregistered instance: %s", instance_id)

    def get_instance(self, instance_id: str) -> ServiceInstance | None:
        return self._instances.get(instance_id)

    def get_healthy_instances(self) -> list[ServiceInstance]:
        return [i for i in self._instances.values() if i.healthy]

    def route_request(self, key: str) -> ServiceInstance | None:
        healthy = self.get_healthy_instances()
        if not healthy:
            return None
        instance_id = self._hash_ring.get_instance(key)
        if instance_id and instance_id in self._instances:
            inst = self._instances[instance_id]
            if inst.healthy:
                return inst
        return min(healthy, key=lambda i: i.connections)

    def get_leader(self) -> ServiceInstance | None:
        if self._leader_id and self._leader_id in self._instances:
            return self._instances[self._leader_id]
        return None

    def elect_leader(self) -> ServiceInstance | None:
        healthy = self.get_healthy_instances()
        if not healthy:
            self._leader_id = None
            return None
        self._leader_id = min(
            healthy, key=lambda i: i.registered_at
        ).instance_id
        return self._instances[self._leader_id]

    def get_stats(self) -> dict[str, Any]:
        instances = list(self._instances.values())
        return {
            "total_instances": len(instances),
            "healthy_instances": sum(1 for i in instances if i.healthy),
            "leader_id": self._leader_id,
            "total_connections": sum(i.connections for i in instances),
        }


class AutoScaler:
    """Auto-scaling based on metrics."""

    def __init__(self, config: HorizontalScalingConfig | None = None) -> None:
        self._config = config or HorizontalScalingConfig()
        self._current_instances = 1
        self._last_scale_up = 0.0
        self._last_scale_down = 0.0
        self._scaling_events: list[dict[str, Any]] = []

    @property
    def current_instances(self) -> int:
        return self._current_instances

    def evaluate(
        self,
        cpu_percent: float,
        memory_percent: float,
        request_rate: float,
        queue_depth: int,
    ) -> int:
        now = time.time()
        action = 0

        if self._config.strategy == ScalingStrategy.FIXED:
            return self._current_instances

        should_scale_up = (
            cpu_percent > self._config.target_cpu_percent
            or memory_percent > self._config.target_memory_percent
        )
        should_scale_down = (
            cpu_percent < self._config.target_cpu_percent * 0.5
            and memory_percent < self._config.target_memory_percent * 0.5
            and queue_depth == 0
        )

        if should_scale_up and self._current_instances < self._config.max_instances:
            if now - self._last_scale_up >= self._config.scale_up_cooldown_seconds:
                action = min(
                    2,
                    self._config.max_instances - self._current_instances,
                )
                self._current_instances += action
                self._last_scale_up = now
                self._record_event("scale_up", action, cpu_percent, memory_percent)

        elif should_scale_down and self._current_instances > self._config.min_instances:
            if now - self._last_scale_down >= self._config.scale_down_cooldown_seconds:
                action = -min(
                    1,
                    self._current_instances - self._config.min_instances,
                )
                self._current_instances += action
                self._last_scale_down = now
                self._record_event("scale_down", action, cpu_percent, memory_percent)

        return action

    def _record_event(
        self, action: str, delta: int, cpu: float, memory: float
    ) -> None:
        self._scaling_events.append({
            "action": action,
            "delta": delta,
            "cpu_percent": cpu,
            "memory_percent": memory,
            "timestamp": time.time(),
            "new_count": self._current_instances,
        })

    def get_scaling_history(self, limit: int = 50) -> list[dict[str, Any]]:
        return self._scaling_events[-limit:]

    def get_stats(self) -> dict[str, Any]:
        return {
            "current_instances": self._current_instances,
            "strategy": self._config.strategy.name,
            "min_instances": self._config.min_instances,
            "max_instances": self._config.max_instances,
            "scaling_events": len(self._scaling_events),
        }


class HorizontalScalingManager:
    """Central horizontal scaling coordinator."""

    def __init__(self, config: HorizontalScalingConfig | None = None) -> None:
        self.registry = ServiceRegistry()
        self.auto_scaler = AutoScaler(config)

    def register_self(self, host: str, port: int) -> ServiceInstance:
        instance = ServiceInstance(
            instance_id=str(uuid.uuid4()),
            host=host,
            port=port,
        )
        self.registry.register(instance)
        if self.registry.get_leader() is None:
            self.registry.elect_leader()
        return instance

    def get_stats(self) -> dict[str, Any]:
        return {
            "registry": self.registry.get_stats(),
            "auto_scaler": self.auto_scaler.get_stats(),
        }


def _bisect_right(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if x < a[mid]:
            hi = mid
        else:
            lo = mid + 1
    return lo
