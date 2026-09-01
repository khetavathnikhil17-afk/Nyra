"""
Learning Module — Knowledge Provenance.

Tracks the full lifecycle of every knowledge fact:
  - Origin (who said what, when, in which conversation)
  - Validation history (when validated, by whom)
  - Modification history (when changed, why)
  - Access history (when used, in which context)
  - Confidence changes (when confidence changed and why)

Provides audit trail for accountability and debugging.
"""

from __future__ import annotations

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("nyra.learning.provenance")


# ============================================================
# Provenance event types
# ============================================================


class ProvenanceEventType(str, Enum):
    CREATED = "created"
    VALIDATED = "validated"
    CORRECTED = "corrected"
    CONFIRMED = "confirmed"
    CONFIDENCE_CHANGED = "confidence_changed"
    ACCESSED = "accessed"
    CONTRADICTED = "contradicted"
    RESOLVED = "resolved"
    DEACTIVATED = "deactivated"
    REACTIVATED = "reactivated"
    MERGED = "merged"
    CORROBORATED = "corroborated"


@dataclass
class ProvenanceEvent:
    """A single event in the knowledge lifecycle."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    event_type: ProvenanceEventType = ProvenanceEventType.CREATED
    fact_id: str = ""
    user_id: str = ""
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = ""  # What triggered this event
    details: Dict[str, Any] = field(default_factory=dict)
    conversation_id: Optional[str] = None
    previous_value: Optional[str] = None
    new_value: Optional[str] = None


@dataclass
class FactProvenance:
    """Complete provenance record for a single fact."""
    fact_id: str
    user_id: str
    events: List[ProvenanceEvent] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    last_modified: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    access_count: int = 0
    confidence_history: List[Dict[str, Any]] = field(default_factory=list)


# ============================================================
# Provenance Tracker
# ============================================================


class ProvenanceTracker:
    """
    Tracks the full lifecycle of knowledge facts.

    Every change to a fact is recorded as a ProvenanceEvent,
    providing a complete audit trail.
    """

    def __init__(self) -> None:
        self._records: Dict[str, FactProvenance] = {}
        self._events: List[ProvenanceEvent] = []
        self._user_events: Dict[str, List[ProvenanceEvent]] = {}

    # ----------------------------------------------------------
    # Recording events
    # ----------------------------------------------------------

    def record_creation(
        self,
        fact_id: str,
        user_id: str,
        source: str = "",
        conversation_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProvenanceEvent:
        """Record fact creation."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.CREATED,
            fact_id=fact_id,
            user_id=user_id,
            source=source,
            details=details or {},
            conversation_id=conversation_id,
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)
        record.created_at = event.timestamp

        return event

    def record_validation(
        self,
        fact_id: str,
        user_id: str,
        source: str = "",
        is_valid: bool = True,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProvenanceEvent:
        """Record fact validation."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.VALIDATED,
            fact_id=fact_id,
            user_id=user_id,
            source=source,
            details={"is_valid": is_valid, **(details or {})},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)

        return event

    def record_correction(
        self,
        fact_id: str,
        user_id: str,
        old_value: str,
        new_value: str,
        source: str = "",
        conversation_id: Optional[str] = None,
    ) -> ProvenanceEvent:
        """Record a fact correction."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.CORRECTED,
            fact_id=fact_id,
            user_id=user_id,
            source=source,
            conversation_id=conversation_id,
            previous_value=old_value,
            new_value=new_value,
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)
        record.last_modified = event.timestamp

        return event

    def record_confirmation(
        self,
        fact_id: str,
        user_id: str,
        source: str = "",
        conversation_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProvenanceEvent:
        """Record user confirmation of a fact."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.CONFIRMED,
            fact_id=fact_id,
            user_id=user_id,
            source=source,
            conversation_id=conversation_id,
            details=details or {},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)

        return event

    def record_confidence_change(
        self,
        fact_id: str,
        user_id: str,
        old_confidence: str,
        new_confidence: str,
        reason: str = "",
    ) -> ProvenanceEvent:
        """Record a confidence level change."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.CONFIDENCE_CHANGED,
            fact_id=fact_id,
            user_id=user_id,
            previous_value=old_confidence,
            new_value=new_confidence,
            details={"reason": reason},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)
        record.confidence_history.append({
            "timestamp": event.timestamp.isoformat(),
            "old": old_confidence,
            "new": new_confidence,
            "reason": reason,
        })

        return event

    def record_access(
        self,
        fact_id: str,
        user_id: str,
        context: str = "",
        conversation_id: Optional[str] = None,
    ) -> ProvenanceEvent:
        """Record fact access/usage."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.ACCESSED,
            fact_id=fact_id,
            user_id=user_id,
            source=context,
            conversation_id=conversation_id,
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)
        record.access_count += 1

        return event

    def record_contradiction(
        self,
        fact_id: str,
        user_id: str,
        contradicting_fact_id: str,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProvenanceEvent:
        """Record that a fact was contradicted."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.CONTRADICTED,
            fact_id=fact_id,
            user_id=user_id,
            details={"contradicting_fact_id": contradicting_fact_id, **(details or {})},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)

        return event

    def record_resolution(
        self,
        fact_id: str,
        user_id: str,
        resolution: str,
        kept: bool,
        details: Optional[Dict[str, Any]] = None,
    ) -> ProvenanceEvent:
        """Record contradiction resolution."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.RESOLVED,
            fact_id=fact_id,
            user_id=user_id,
            new_value="kept" if kept else "deprecated",
            details={"resolution": resolution, **(details or {})},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)

        return event

    def record_deactivation(
        self,
        fact_id: str,
        user_id: str,
        reason: str = "",
        deactivated_by: Optional[str] = None,
    ) -> ProvenanceEvent:
        """Record fact deactivation."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.DEACTIVATED,
            fact_id=fact_id,
            user_id=user_id,
            details={"reason": reason, "deactivated_by": deactivated_by},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)

        return event

    def record_corroboration(
        self,
        fact_id: str,
        user_id: str,
        corroborating_fact_id: str,
        source: str = "",
    ) -> ProvenanceEvent:
        """Record that a fact was corroborated by another source."""
        event = ProvenanceEvent(
            event_type=ProvenanceEventType.CORROBORATED,
            fact_id=fact_id,
            user_id=user_id,
            source=source,
            details={"corroborating_fact_id": corroborating_fact_id},
        )
        self._add_event(event)

        record = self._get_or_create_record(fact_id, user_id)
        record.events.append(event)

        return event

    # ----------------------------------------------------------
    # Querying provenance
    # ----------------------------------------------------------

    def get_fact_provenance(self, fact_id: str) -> Optional[FactProvenance]:
        """Get complete provenance for a fact."""
        return self._records.get(fact_id)

    def get_fact_timeline(self, fact_id: str) -> List[ProvenanceEvent]:
        """Get chronological timeline of events for a fact."""
        record = self._records.get(fact_id)
        if record is None:
            return []
        return sorted(record.events, key=lambda e: e.timestamp)

    def get_user_events(
        self, user_id: str, event_type: Optional[ProvenanceEventType] = None,
    ) -> List[ProvenanceEvent]:
        """Get all events for a user, optionally filtered by type."""
        events = self._user_events.get(user_id, [])
        if event_type is not None:
            events = [e for e in events if e.event_type == event_type]
        return sorted(events, key=lambda e: e.timestamp, reverse=True)

    def get_recent_events(self, limit: int = 100) -> List[ProvenanceEvent]:
        """Get most recent events across all facts."""
        return sorted(self._events, key=lambda e: e.timestamp, reverse=True)[:limit]

    def get_event_count(self, fact_id: str) -> int:
        """Get total number of events for a fact."""
        record = self._records.get(fact_id)
        return len(record.events) if record else 0

    def get_provenance_summary(self, fact_id: str) -> Dict[str, Any]:
        """Get a summary of provenance for a fact."""
        record = self._records.get(fact_id)
        if record is None:
            return {"fact_id": fact_id, "exists": False}

        event_counts: Dict[str, int] = {}
        for event in record.events:
            key = event.event_type.value
            event_counts[key] = event_counts.get(key, 0) + 1

        return {
            "fact_id": fact_id,
            "exists": True,
            "user_id": record.user_id,
            "total_events": len(record.events),
            "event_counts": event_counts,
            "created_at": record.created_at.isoformat(),
            "last_modified": record.last_modified.isoformat(),
            "access_count": record.access_count,
            "confidence_changes": len(record.confidence_history),
            "first_event": record.events[0].event_type.value if record.events else None,
            "last_event": record.events[-1].event_type.value if record.events else None,
        }

    # ----------------------------------------------------------
    # Audit and statistics
    # ----------------------------------------------------------

    def get_audit_trail(
        self,
        user_id: Optional[str] = None,
        fact_id: Optional[str] = None,
        event_type: Optional[ProvenanceEventType] = None,
        since: Optional[datetime] = None,
        limit: int = 1000,
    ) -> List[ProvenanceEvent]:
        """
        Get audit trail with optional filters.
        """
        events = list(self._events)

        if user_id is not None:
            events = [e for e in events if e.user_id == user_id]

        if fact_id is not None:
            events = [e for e in events if e.fact_id == fact_id]

        if event_type is not None:
            events = [e for e in events if e.event_type == event_type]

        if since is not None:
            events = [e for e in events if e.timestamp >= since]

        return sorted(events, key=lambda e: e.timestamp, reverse=True)[:limit]

    def get_statistics(self) -> Dict[str, Any]:
        """Get overall provenance statistics."""
        if not self._events:
            return {
                "total_events": 0,
                "total_facts": 0,
                "total_users": 0,
                "events_by_type": {},
            }

        events_by_type: Dict[str, int] = {}
        unique_facts = set()
        unique_users = set()

        for event in self._events:
            key = event.event_type.value
            events_by_type[key] = events_by_type.get(key, 0) + 1
            unique_facts.add(event.fact_id)
            unique_users.add(event.user_id)

        return {
            "total_events": len(self._events),
            "total_facts": len(unique_facts),
            "total_users": len(unique_users),
            "events_by_type": events_by_type,
        }

    # ----------------------------------------------------------
    # Internal helpers
    # ----------------------------------------------------------

    def _add_event(self, event: ProvenanceEvent) -> None:
        """Add an event to the global log."""
        self._events.append(event)

        if event.user_id not in self._user_events:
            self._user_events[event.user_id] = []
        self._user_events[event.user_id].append(event)

    def _get_or_create_record(self, fact_id: str, user_id: str) -> FactProvenance:
        """Get or create a provenance record for a fact."""
        if fact_id not in self._records:
            self._records[fact_id] = FactProvenance(
                fact_id=fact_id,
                user_id=user_id,
            )
        return self._records[fact_id]
