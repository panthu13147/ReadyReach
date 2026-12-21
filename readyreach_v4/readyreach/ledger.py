from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from threading import RLock
from typing import Dict, Iterable, List, Mapping, Optional, Tuple

from .models import InboundCommitment


class InboundLedger:
    """In-memory ledger for the prototype.

    Production implementation should persist events and apply capacity checks
    plus commitment creation in one database transaction.
    """

    def __init__(self, commitments: Optional[Iterable[InboundCommitment]] = None) -> None:
        self._lock = RLock()
        self._commitments: List[InboundCommitment] = list(commitments or [])
        self._event_ids = {item.event_id for item in self._commitments}

    def add(self, commitment: InboundCommitment) -> bool:
        """Add an event once. Returns False for a duplicate event_id."""
        with self._lock:
            if commitment.event_id in self._event_ids:
                return False
            self._commitments.append(commitment)
            self._event_ids.add(commitment.event_id)
            return True

    def update_status(self, event_id: str, status: str) -> None:
        with self._lock:
            for index, item in enumerate(self._commitments):
                if item.event_id == event_id:
                    self._commitments[index] = InboundCommitment(
                        event_id=item.event_id,
                        incident_id=item.incident_id,
                        hospital_id=item.hospital_id,
                        created_at=item.created_at,
                        status=status,
                        consumable_demands=item.consumable_demands,
                        serial_service_minutes=item.serial_service_minutes,
                    )
                    return
            raise KeyError(f"Unknown inbound commitment event_id: {event_id}")

    def active_for_hospital(
        self,
        hospital_id: str,
        exclude_incident_id: Optional[str] = None,
    ) -> Tuple[InboundCommitment, ...]:
        with self._lock:
            return tuple(
                item
                for item in self._commitments
                if item.hospital_id == hospital_id
                and item.active
                and item.incident_id != exclude_incident_id
            )

    def consumable_demand_since(
        self,
        hospital_id: str,
        resource_id: str,
        observation_time: datetime,
        exclude_incident_id: Optional[str] = None,
    ) -> int:
        """Count only active commitments newer than the resource snapshot.

        A newer hospital observation is assumed to already include older
        arrivals/commitments; counting them again would double-count demand.
        """
        total = 0
        for item in self.active_for_hospital(hospital_id, exclude_incident_id):
            if item.created_at > observation_time:
                total += int(item.consumable_demands.get(resource_id, 0))
        return total

    def serial_workload_since(
        self,
        hospital_id: str,
        resource_id: str,
        observation_time: datetime,
        default_service_minutes: float,
        exclude_incident_id: Optional[str] = None,
    ) -> float:
        """Return queued service minutes created after the latest snapshot.

        Serial resources (for example CT scanners) do not lose server count
        when an ambulance is acknowledged; their inbound work increases the
        expected queue/preparation time instead.
        """
        total = 0.0
        for item in self.active_for_hospital(hospital_id, exclude_incident_id):
            if item.created_at > observation_time:
                total += float(
                    item.serial_service_minutes.get(resource_id, default_service_minutes)
                )
        return total

    def snapshot(self) -> Tuple[InboundCommitment, ...]:
        with self._lock:
            return tuple(self._commitments)
