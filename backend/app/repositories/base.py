from __future__ import annotations

from abc import ABC, abstractmethod
from threading import RLock
from typing import Any


class StateRepository(ABC):
    """Thin repository boundary so SQLite can be swapped for PostgreSQL/PostGIS later."""

    lock: RLock

    @abstractmethod
    def clear_all(self) -> None: ...

    @abstractmethod
    def get_sim_state(self) -> dict[str, Any] | None: ...

    @abstractmethod
    def save_sim_state(self, state: dict[str, Any]) -> None: ...

    @abstractmethod
    def upsert_hospital(self, hospital: dict[str, Any]) -> None: ...

    @abstractmethod
    def list_hospitals(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def get_hospital(self, hospital_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def upsert_observation(
        self,
        hospital_id: str,
        resource_id: str,
        value: bool | float,
        source_tier: str,
        source: str,
        observed_at: str,
    ) -> None: ...

    @abstractmethod
    def get_observations(self, hospital_id: str) -> dict[str, dict[str, Any]]: ...

    @abstractmethod
    def upsert_incident(self, incident: dict[str, Any]) -> None: ...

    @abstractmethod
    def get_incident(self, incident_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def list_incidents(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def upsert_prealert(self, prealert: dict[str, Any]) -> None: ...

    @abstractmethod
    def get_prealert(self, incident_id: str, hospital_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def list_prealerts_for_incident(self, incident_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def list_prealerts_for_hospital(self, hospital_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def upsert_confirmation(self, confirmation: dict[str, Any]) -> None: ...

    @abstractmethod
    def get_confirmation(self, request_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def list_confirmations_for_incident(self, incident_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def list_confirmations_for_hospital(self, hospital_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def upsert_commitment(self, commitment: dict[str, Any]) -> None: ...

    @abstractmethod
    def list_commitments(self) -> list[dict[str, Any]]: ...

    @abstractmethod
    def add_override(self, override: dict[str, Any]) -> None: ...

    @abstractmethod
    def list_overrides_for_incident(self, incident_id: str) -> list[dict[str, Any]]: ...

    @abstractmethod
    def has_event(self, event_id: str) -> bool: ...

    @abstractmethod
    def append_event(
        self,
        event_id: str,
        sim_now: str,
        actor_role: str,
        event_type: str,
        summary: str,
        incident_id: str | None = None,
        hospital_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None: ...

    @abstractmethod
    def list_events(
        self,
        incident_id: str | None = None,
        hospital_id: str | None = None,
        limit: int = 100,
        include_global: bool = False,
    ) -> list[dict[str, Any]]: ...
