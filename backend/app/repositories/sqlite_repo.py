from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from threading import RLock
from typing import Any

from .base import StateRepository

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sim_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    scenario_id TEXT NOT NULL,
    seed INTEGER NOT NULL,
    sim_now TEXT NOT NULL,
    traffic_scenario TEXT NOT NULL,
    flood_active INTEGER NOT NULL,
    flood_polygon_ids_json TEXT NOT NULL,
    offline_mode INTEGER NOT NULL,
    reporting_delay_minutes INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    static_registry_tier TEXT NOT NULL,
    location_json TEXT NOT NULL,
    static_capabilities_json TEXT NOT NULL,
    prep_minutes_json TEXT NOT NULL,
    handover_history_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resource_observations (
    hospital_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    value_json TEXT NOT NULL,
    source_tier TEXT NOT NULL,
    source TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    PRIMARY KEY (hospital_id, resource_id)
);

CREATE TABLE IF NOT EXISTS incidents (
    incident_id TEXT PRIMARY KEY,
    pathway_id TEXT NOT NULL,
    origin_id TEXT NOT NULL,
    origin_location_json TEXT,
    severity TEXT NOT NULL,
    intake_flags_json TEXT NOT NULL,
    handover_card_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    selected_destination_id TEXT
);

CREATE TABLE IF NOT EXISTS prealerts (
    incident_id TEXT NOT NULL,
    hospital_id TEXT NOT NULL,
    status TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    preparation_started_at TEXT,
    initial_remaining_minutes REAL,
    confirmed_remaining_minutes REAL,
    handover_card_json TEXT NOT NULL,
    PRIMARY KEY (incident_id, hospital_id)
);

CREATE TABLE IF NOT EXISTS confirmations (
    request_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    hospital_id TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    status TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    responded_at TEXT,
    note TEXT
);

CREATE TABLE IF NOT EXISTS inbound_commitments (
    event_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    hospital_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL,
    consumable_demands_json TEXT NOT NULL,
    serial_service_minutes_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS overrides (
    event_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    target_hospital_id TEXT NOT NULL,
    engine_plan_a_id TEXT,
    reason TEXT NOT NULL,
    operator_role TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id TEXT NOT NULL UNIQUE,
    sim_now TEXT NOT NULL,
    actor_role TEXT NOT NULL,
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    incident_id TEXT,
    hospital_id TEXT,
    payload_json TEXT NOT NULL
);
"""


class SqliteRepository(StateRepository):
    def __init__(self, db_path: str) -> None:
        self.lock = RLock()
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self.lock:
            if db_path != ":memory:":
                self._conn.execute("PRAGMA journal_mode=WAL;")
            self._conn.executescript(SCHEMA_SQL)
            self._conn.commit()

    def close(self) -> None:
        with self.lock:
            self._conn.close()

    def clear_all(self) -> None:
        with self.lock:
            for table in (
                "events",
                "overrides",
                "inbound_commitments",
                "confirmations",
                "prealerts",
                "incidents",
                "resource_observations",
                "hospitals",
                "sim_state",
            ):
                self._conn.execute(f"DELETE FROM {table}")
            self._conn.execute("DELETE FROM sqlite_sequence WHERE name = 'events'")
            self._conn.commit()

    def get_sim_state(self) -> dict[str, Any] | None:
        with self.lock:
            row = self._conn.execute("SELECT * FROM sim_state WHERE id = 1").fetchone()
            if row is None:
                return None
            return {
                "scenario_id": row["scenario_id"],
                "seed": int(row["seed"]),
                "sim_now": row["sim_now"],
                "traffic_scenario": row["traffic_scenario"],
                "flood_active": bool(row["flood_active"]),
                "flood_polygon_ids": json.loads(row["flood_polygon_ids_json"]),
                "offline_mode": bool(row["offline_mode"]),
                "reporting_delay_minutes": int(row["reporting_delay_minutes"]),
            }

    def save_sim_state(self, state: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO sim_state (
                    id, scenario_id, seed, sim_now, traffic_scenario,
                    flood_active, flood_polygon_ids_json, offline_mode, reporting_delay_minutes
                ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    scenario_id = excluded.scenario_id,
                    seed = excluded.seed,
                    sim_now = excluded.sim_now,
                    traffic_scenario = excluded.traffic_scenario,
                    flood_active = excluded.flood_active,
                    flood_polygon_ids_json = excluded.flood_polygon_ids_json,
                    offline_mode = excluded.offline_mode,
                    reporting_delay_minutes = excluded.reporting_delay_minutes
                """,
                (
                    state["scenario_id"],
                    int(state["seed"]),
                    state["sim_now"],
                    state["traffic_scenario"],
                    int(bool(state["flood_active"])),
                    json.dumps(state.get("flood_polygon_ids", [])),
                    int(bool(state["offline_mode"])),
                    int(state.get("reporting_delay_minutes", 0)),
                ),
            )
            self._conn.commit()

    def upsert_hospital(self, hospital: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO hospitals (
                    hospital_id, display_name, static_registry_tier, location_json,
                    static_capabilities_json, prep_minutes_json, handover_history_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(hospital_id) DO UPDATE SET
                    display_name = excluded.display_name,
                    static_registry_tier = excluded.static_registry_tier,
                    location_json = excluded.location_json,
                    static_capabilities_json = excluded.static_capabilities_json,
                    prep_minutes_json = excluded.prep_minutes_json,
                    handover_history_json = excluded.handover_history_json
                """,
                (
                    hospital["hospital_id"],
                    hospital["display_name"],
                    hospital["static_registry_tier"],
                    json.dumps(hospital["location"]),
                    json.dumps(hospital["static_capabilities"]),
                    json.dumps(hospital.get("prep_minutes_by_pathway", {})),
                    json.dumps(hospital.get("handover_history", {})),
                ),
            )
            self._conn.commit()

    def _row_to_hospital(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "hospital_id": row["hospital_id"],
            "display_name": row["display_name"],
            "static_registry_tier": row["static_registry_tier"],
            "location": json.loads(row["location_json"]),
            "static_capabilities": json.loads(row["static_capabilities_json"]),
            "prep_minutes_by_pathway": json.loads(row["prep_minutes_json"]),
            "handover_history": json.loads(row["handover_history_json"]),
        }

    def list_hospitals(self) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute("SELECT * FROM hospitals ORDER BY hospital_id").fetchall()
            return [self._row_to_hospital(row) for row in rows]

    def get_hospital(self, hospital_id: str) -> dict[str, Any] | None:
        with self.lock:
            row = self._conn.execute(
                "SELECT * FROM hospitals WHERE hospital_id = ?", (hospital_id,)
            ).fetchone()
            return None if row is None else self._row_to_hospital(row)

    def upsert_observation(
        self,
        hospital_id: str,
        resource_id: str,
        value: bool | float,
        source_tier: str,
        source: str,
        observed_at: str,
    ) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO resource_observations (
                    hospital_id, resource_id, value_json, source_tier, source, observed_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(hospital_id, resource_id) DO UPDATE SET
                    value_json = excluded.value_json,
                    source_tier = excluded.source_tier,
                    source = excluded.source,
                    observed_at = excluded.observed_at
                """,
                (hospital_id, resource_id, json.dumps(value), source_tier, source, observed_at),
            )
            self._conn.commit()

    def get_observations(self, hospital_id: str) -> dict[str, dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM resource_observations WHERE hospital_id = ?", (hospital_id,)
            ).fetchall()
            return {
                row["resource_id"]: {
                    "value": json.loads(row["value_json"]),
                    "source_tier": row["source_tier"],
                    "source": row["source"],
                    "observed_at": row["observed_at"],
                }
                for row in rows
            }

    def upsert_incident(self, incident: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO incidents (
                    incident_id, pathway_id, origin_id, origin_location_json, severity,
                    intake_flags_json, handover_card_json, created_at, selected_destination_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(incident_id) DO UPDATE SET
                    pathway_id = excluded.pathway_id,
                    origin_id = excluded.origin_id,
                    origin_location_json = excluded.origin_location_json,
                    severity = excluded.severity,
                    intake_flags_json = excluded.intake_flags_json,
                    handover_card_json = excluded.handover_card_json,
                    created_at = excluded.created_at,
                    selected_destination_id = excluded.selected_destination_id
                """,
                (
                    incident["incident_id"],
                    incident["pathway_id"],
                    incident["origin_id"],
                    json.dumps(incident.get("origin_location"))
                    if incident.get("origin_location") is not None
                    else None,
                    incident["severity"],
                    json.dumps(incident.get("intake_flags", {})),
                    json.dumps(incident.get("handover_card", {})),
                    incident["created_at"],
                    incident.get("selected_destination_id"),
                ),
            )
            self._conn.commit()

    def _row_to_incident(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "incident_id": row["incident_id"],
            "pathway_id": row["pathway_id"],
            "origin_id": row["origin_id"],
            "origin_location": (
                json.loads(row["origin_location_json"]) if row["origin_location_json"] else None
            ),
            "severity": row["severity"],
            "intake_flags": json.loads(row["intake_flags_json"]),
            "handover_card": json.loads(row["handover_card_json"]),
            "created_at": row["created_at"],
            "selected_destination_id": row["selected_destination_id"],
        }

    def get_incident(self, incident_id: str) -> dict[str, Any] | None:
        with self.lock:
            row = self._conn.execute(
                "SELECT * FROM incidents WHERE incident_id = ?", (incident_id,)
            ).fetchone()
            return None if row is None else self._row_to_incident(row)

    def list_incidents(self) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM incidents ORDER BY created_at, incident_id"
            ).fetchall()
            return [self._row_to_incident(row) for row in rows]

    def upsert_prealert(self, prealert: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO prealerts (
                    incident_id, hospital_id, status, updated_at, preparation_started_at,
                    initial_remaining_minutes, confirmed_remaining_minutes, handover_card_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(incident_id, hospital_id) DO UPDATE SET
                    status = excluded.status,
                    updated_at = excluded.updated_at,
                    preparation_started_at = excluded.preparation_started_at,
                    initial_remaining_minutes = excluded.initial_remaining_minutes,
                    confirmed_remaining_minutes = excluded.confirmed_remaining_minutes,
                    handover_card_json = excluded.handover_card_json
                """,
                (
                    prealert["incident_id"],
                    prealert["hospital_id"],
                    prealert["status"],
                    prealert["updated_at"],
                    prealert.get("preparation_started_at"),
                    prealert.get("initial_remaining_minutes"),
                    prealert.get("confirmed_remaining_minutes"),
                    json.dumps(prealert.get("handover_card", {})),
                ),
            )
            self._conn.commit()

    def _row_to_prealert(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "incident_id": row["incident_id"],
            "hospital_id": row["hospital_id"],
            "status": row["status"],
            "updated_at": row["updated_at"],
            "preparation_started_at": row["preparation_started_at"],
            "initial_remaining_minutes": row["initial_remaining_minutes"],
            "confirmed_remaining_minutes": row["confirmed_remaining_minutes"],
            "handover_card": json.loads(row["handover_card_json"]),
        }

    def get_prealert(self, incident_id: str, hospital_id: str) -> dict[str, Any] | None:
        with self.lock:
            row = self._conn.execute(
                "SELECT * FROM prealerts WHERE incident_id = ? AND hospital_id = ?",
                (incident_id, hospital_id),
            ).fetchone()
            return None if row is None else self._row_to_prealert(row)

    def list_prealerts_for_incident(self, incident_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM prealerts WHERE incident_id = ? ORDER BY updated_at DESC",
                (incident_id,),
            ).fetchall()
            return [self._row_to_prealert(row) for row in rows]

    def list_prealerts_for_hospital(self, hospital_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM prealerts WHERE hospital_id = ? ORDER BY updated_at DESC",
                (hospital_id,),
            ).fetchall()
            return [self._row_to_prealert(row) for row in rows]

    def upsert_confirmation(self, confirmation: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO confirmations (
                    request_id, incident_id, hospital_id, resource_id, status,
                    requested_at, responded_at, note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(request_id) DO UPDATE SET
                    status = excluded.status,
                    responded_at = excluded.responded_at,
                    note = excluded.note
                """,
                (
                    confirmation["request_id"],
                    confirmation["incident_id"],
                    confirmation["hospital_id"],
                    confirmation["resource_id"],
                    confirmation["status"],
                    confirmation["requested_at"],
                    confirmation.get("responded_at"),
                    confirmation.get("note"),
                ),
            )
            self._conn.commit()

    def _row_to_confirmation(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "request_id": row["request_id"],
            "incident_id": row["incident_id"],
            "hospital_id": row["hospital_id"],
            "resource_id": row["resource_id"],
            "status": row["status"],
            "requested_at": row["requested_at"],
            "responded_at": row["responded_at"],
            "note": row["note"],
        }

    def get_confirmation(self, request_id: str) -> dict[str, Any] | None:
        with self.lock:
            row = self._conn.execute(
                "SELECT * FROM confirmations WHERE request_id = ?", (request_id,)
            ).fetchone()
            return None if row is None else self._row_to_confirmation(row)

    def list_confirmations_for_incident(self, incident_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM confirmations WHERE incident_id = ? ORDER BY requested_at DESC",
                (incident_id,),
            ).fetchall()
            return [self._row_to_confirmation(row) for row in rows]

    def list_confirmations_for_hospital(self, hospital_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM confirmations WHERE hospital_id = ? ORDER BY requested_at DESC",
                (hospital_id,),
            ).fetchall()
            return [self._row_to_confirmation(row) for row in rows]

    def upsert_commitment(self, commitment: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT INTO inbound_commitments (
                    event_id, incident_id, hospital_id, created_at, status,
                    consumable_demands_json, serial_service_minutes_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    status = excluded.status
                """,
                (
                    commitment["event_id"],
                    commitment["incident_id"],
                    commitment["hospital_id"],
                    commitment["created_at"],
                    commitment["status"],
                    json.dumps(commitment.get("consumable_demands", {})),
                    json.dumps(commitment.get("serial_service_minutes", {})),
                ),
            )
            self._conn.commit()

    def list_commitments(self) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM inbound_commitments ORDER BY created_at"
            ).fetchall()
            return [
                {
                    "event_id": row["event_id"],
                    "incident_id": row["incident_id"],
                    "hospital_id": row["hospital_id"],
                    "created_at": row["created_at"],
                    "status": row["status"],
                    "consumable_demands": json.loads(row["consumable_demands_json"]),
                    "serial_service_minutes": json.loads(row["serial_service_minutes_json"]),
                }
                for row in rows
            ]

    def add_override(self, override: dict[str, Any]) -> None:
        with self.lock:
            self._conn.execute(
                """
                INSERT OR IGNORE INTO overrides (
                    event_id, incident_id, target_hospital_id, engine_plan_a_id,
                    reason, operator_role, recorded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    override["event_id"],
                    override["incident_id"],
                    override["target_hospital_id"],
                    override.get("engine_plan_a_id"),
                    override["reason"],
                    override["operator_role"],
                    override["recorded_at"],
                ),
            )
            self._conn.commit()

    def list_overrides_for_incident(self, incident_id: str) -> list[dict[str, Any]]:
        with self.lock:
            rows = self._conn.execute(
                "SELECT * FROM overrides WHERE incident_id = ? ORDER BY recorded_at DESC",
                (incident_id,),
            ).fetchall()
            return [dict(row) for row in rows]

    def has_event(self, event_id: str) -> bool:
        with self.lock:
            row = self._conn.execute(
                "SELECT 1 FROM events WHERE event_id = ?", (event_id,)
            ).fetchone()
            return row is not None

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
    ) -> dict[str, Any] | None:
        with self.lock:
            cursor = self._conn.execute(
                """
                INSERT OR IGNORE INTO events (
                    event_id, sim_now, actor_role, event_type, summary,
                    incident_id, hospital_id, payload_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    sim_now,
                    actor_role,
                    event_type,
                    summary,
                    incident_id,
                    hospital_id,
                    json.dumps(payload or {}),
                ),
            )
            self._conn.commit()
            if cursor.rowcount == 0:
                return None
            seq = int(cursor.lastrowid)
            return {
                "event_id": event_id,
                "seq": seq,
                "sim_now": sim_now,
                "actor_role": actor_role,
                "event_type": event_type,
                "summary": summary,
                "incident_id": incident_id,
                "hospital_id": hospital_id,
                "payload": payload or {},
            }

    def list_events(
        self,
        incident_id: str | None = None,
        hospital_id: str | None = None,
        limit: int = 100,
        include_global: bool = False,
    ) -> list[dict[str, Any]]:
        with self.lock:
            clauses: list[str] = []
            params: list[Any] = []
            if incident_id is not None:
                if include_global:
                    clauses.append("(incident_id = ? OR incident_id IS NULL)")
                else:
                    clauses.append("incident_id = ?")
                params.append(incident_id)
            if hospital_id is not None:
                clauses.append("hospital_id = ?")
                params.append(hospital_id)
            where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
            params.append(limit)
            rows = self._conn.execute(
                f"SELECT * FROM events {where} ORDER BY seq DESC LIMIT ?",
                params,
            ).fetchall()
            return [
                {
                    "event_id": row["event_id"],
                    "seq": int(row["seq"]),
                    "sim_now": row["sim_now"],
                    "actor_role": row["actor_role"],
                    "event_type": row["event_type"],
                    "summary": row["summary"],
                    "incident_id": row["incident_id"],
                    "hospital_id": row["hospital_id"],
                    "payload": json.loads(row["payload_json"]),
                }
                for row in reversed(rows)
            ]
