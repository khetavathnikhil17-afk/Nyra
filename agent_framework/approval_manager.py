"""
Agent Framework — Approval Manager.

Requires explicit user approval before executing high-impact actions.
Enforces the non-negotiable rule: Nyra MUST NEVER perform high-impact
actions without explicit user approval.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from .interfaces import (
    ApprovalRequest,
    ApprovalRiskLevel,
    ApprovalStatus,
)

logger = logging.getLogger("nyra.agent_framework.approval_manager")

HIGH_RISK_ACTIONS = frozenset({
    "send_email",
    "delete_file",
    "external_api_mutation",
    "financial_action",
    "account_modification",
    "file_delete",
    "database_write",
    "system_command",
    "network_request",
    "permission_change",
})

MEDIUM_RISK_ACTIONS = frozenset({
    "file_upload",
    "file_modify",
    "api_request",
    "data_export",
    "settings_change",
})


class ApprovalManager:
    """Manages approval requests for high-risk actions."""

    def __init__(
        self,
        *,
        default_timeout_seconds: float = 300.0,
        auto_deny_on_timeout: bool = True,
    ) -> None:
        self._requests: Dict[str, ApprovalRequest] = {}
        self._pending: List[str] = []
        self._user_requests: Dict[str, List[str]] = {}
        self._default_timeout = default_timeout_seconds
        self._auto_deny = auto_deny_on_timeout
        self._approval_fn: Optional[Callable[..., Any]] = None

    def set_approval_callback(
        self, fn: Callable[..., Any]
    ) -> None:
        self._approval_fn = fn

    def classify_risk(self, action: str) -> ApprovalRiskLevel:
        action_lower = action.lower().replace(" ", "_").replace("-", "_")
        if action_lower in HIGH_RISK_ACTIONS:
            return ApprovalRiskLevel.HIGH
        if action_lower in MEDIUM_RISK_ACTIONS:
            return ApprovalRiskLevel.MEDIUM
        if any(kw in action_lower for kw in ("delete", "remove", "drop", "purge")):
            return ApprovalRiskLevel.HIGH
        if any(kw in action_lower for kw in ("send", "post", "put", "create")):
            return ApprovalRiskLevel.MEDIUM
        return ApprovalRiskLevel.LOW

    def requires_approval(self, action: str) -> bool:
        risk = self.classify_risk(action)
        return risk in (ApprovalRiskLevel.MEDIUM, ApprovalRiskLevel.HIGH, ApprovalRiskLevel.CRITICAL)

    async def request_approval(
        self,
        user_id: str,
        action: str,
        description: str,
        task_id: str = "",
        workflow_id: str = "",
        risk_level: Optional[ApprovalRiskLevel] = None,
        timeout_seconds: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> ApprovalRequest:
        if risk_level is None:
            risk_level = self.classify_risk(action)
        request = ApprovalRequest(
            user_id=user_id,
            task_id=task_id,
            workflow_id=workflow_id,
            action_description=description,
            risk_level=risk_level,
            timeout_seconds=timeout_seconds or self._default_timeout,
            metadata=metadata or {},
        )
        self._requests[request.id] = request
        self._pending.append(request.id)
        user_list = self._user_requests.setdefault(user_id, [])
        user_list.append(request.id)
        logger.info(
            "Approval requested: %s (risk=%s, user=%s)",
            action, risk_level.value, user_id,
        )
        return request

    async def check_approval(self, request_id: str) -> ApprovalRequest:
        request = self._requests.get(request_id)
        if not request:
            raise ValueError(f"Approval request {request_id} not found")
        if request.status == ApprovalStatus.PENDING and request.is_expired:
            if self._auto_deny:
                request.status = ApprovalStatus.EXPIRED
                request.responded_at = datetime.now(timezone.utc)
                if request_id in self._pending:
                    self._pending.remove(request_id)
                logger.warning("Approval request %s expired", request_id)
        return request

    async def approve(
        self,
        request_id: str,
        message: Optional[str] = None,
    ) -> ApprovalRequest:
        request = self._requests.get(request_id)
        if not request:
            raise ValueError(f"Approval request {request_id} not found")
        request.status = ApprovalStatus.APPROVED
        request.responded_at = datetime.now(timezone.utc)
        request.response_message = message
        if request_id in self._pending:
            self._pending.remove(request_id)
        logger.info("Approval granted: %s", request_id)
        return request

    async def deny(
        self,
        request_id: str,
        message: Optional[str] = None,
    ) -> ApprovalRequest:
        request = self._requests.get(request_id)
        if not request:
            raise ValueError(f"Approval request {request_id} not found")
        request.status = ApprovalStatus.DENIED
        request.responded_at = datetime.now(timezone.utc)
        request.response_message = message
        if request_id in self._pending:
            self._pending.remove(request_id)
        logger.info("Approval denied: %s", request_id)
        return request

    async def get_pending_requests(
        self, user_id: Optional[str] = None
    ) -> List[ApprovalRequest]:
        results: List[ApprovalRequest] = []
        for rid in self._pending:
            req = self._requests.get(rid)
            if req and req.status == ApprovalStatus.PENDING:
                if user_id is None or req.user_id == user_id:
                    results.append(req)
        return results

    async def get_request(self, request_id: str) -> Optional[ApprovalRequest]:
        return self._requests.get(request_id)

    async def get_user_requests(
        self,
        user_id: str,
        status: Optional[ApprovalStatus] = None,
    ) -> List[ApprovalRequest]:
        rids = self._user_requests.get(user_id, [])
        results = [self._requests[rid] for rid in rids if rid in self._requests]
        if status:
            results = [r for r in results if r.status == status]
        return results

    async def expire_stale(self) -> int:
        expired_count = 0
        for rid in self._pending[:]:
            req = self._requests.get(rid)
            if req and req.is_expired:
                if self._auto_deny:
                    req.status = ApprovalStatus.EXPIRED
                    req.responded_at = datetime.now(timezone.utc)
                    self._pending.remove(rid)
                    expired_count += 1
        return expired_count

    async def get_stats(self, user_id: Optional[str] = None) -> Dict[str, Any]:
        requests = list(self._requests.values())
        if user_id:
            requests = [r for r in requests if r.user_id == user_id]
        status_counts: Dict[str, int] = {}
        risk_counts: Dict[str, int] = {}
        for r in requests:
            status_counts[r.status.value] = status_counts.get(r.status.value, 0) + 1
            risk_counts[r.risk_level.value] = risk_counts.get(r.risk_level.value, 0) + 1
        return {
            "total": len(requests),
            "pending": status_counts.get("pending", 0),
            "approved": status_counts.get("approved", 0),
            "denied": status_counts.get("denied", 0),
            "expired": status_counts.get("expired", 0),
            "by_risk": risk_counts,
        }
