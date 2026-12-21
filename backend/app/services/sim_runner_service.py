from __future__ import annotations

import csv
import json
import sys
import threading
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from ..errors import ApiError
from ..settings import REPO_ROOT
from .ws_manager import WebSocketManager

# Ensure sibling simulator/ package is importable without altering readyreach_v4/.
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

OUTPUT_ROOT = REPO_ROOT / "simulator" / "outputs"
ALLOWED_ARTIFACT_EXTENSIONS = {".json", ".yaml", ".csv", ".png"}

_jobs_lock = threading.Lock()
_jobs: dict[str, dict[str, Any]] = {}


def _read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def list_runs() -> list[dict[str, Any]]:
    runs: dict[str, dict[str, Any]] = {}
    if OUTPUT_ROOT.exists():
        for child in sorted(OUTPUT_ROOT.iterdir(), reverse=True):
            if not child.is_dir():
                continue
            summary_path = child / "simulation_summary.json"
            if summary_path.exists():
                try:
                    s = json.loads(summary_path.read_text(encoding="utf-8"))
                    runs[child.name] = {
                        "run_id": s.get("run_id", child.name),
                        "preset": s.get("preset", child.name),
                        "status": s.get("status", "COMPLETED"),
                        "progress_pct": 100,
                        "stage": "Completed",
                        "total_held_out_cases": s.get("total_held_out_cases", 0),
                        "eval_seeds_range": s.get("eval_seeds_range", ""),
                        "generated_at": s.get("generated_at", ""),
                        "label": "SIMULATED RESULTS",
                    }
                except (OSError, json.JSONDecodeError):
                    continue
    with _jobs_lock:
        for run_id, job in _jobs.items():
            if run_id not in runs or job["status"] in {"QUEUED", "RUNNING", "FAILED"}:
                runs[run_id] = dict(job)
    return sorted(runs.values(), key=lambda r: r.get("generated_at", ""), reverse=True)


def get_run_detail(run_id: str) -> dict[str, Any]:
    if not run_id or "/" in run_id or "\\" in run_id or ".." in run_id:
        raise ApiError(400, "INVALID_RUN_ID", "Invalid simulation run identifier.")
    with _jobs_lock:
        job = _jobs.get(run_id)
        if job and job["status"] in {"QUEUED", "RUNNING", "FAILED"}:
            return {**job, "simulated": True, "label": "SIMULATED RESULTS"}

    run_dir = OUTPUT_ROOT / run_id
    summary_path = run_dir / "simulation_summary.json"
    if not summary_path.exists():
        raise ApiError(404, "SIMULATION_RUN_NOT_FOUND", f"Simulation run '{run_id}' not found.")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    ablation_rows = summary.get("ablation_results") or _read_csv_rows(run_dir / "ablation_results.csv")
    sensitivity_rows = _read_csv_rows(run_dir / "sensitivity_results.csv")
    charts = [
        {
            "filename": fname,
            "url": f"/api/simulation/results/{run_id}/artifacts/{fname}",
        }
        for fname in summary.get("charts", [])
    ]
    artifacts = [
        {
            "filename": fname,
            "url": f"/api/simulation/results/{run_id}/artifacts/{fname}",
        }
        for fname in summary.get("artifacts", [])
    ]
    return {
        "run_id": run_id,
        "status": "COMPLETED",
        "progress_pct": 100,
        "stage": "Completed",
        "simulated": True,
        "label": "SIMULATED RESULTS",
        "summary": summary,
        "metrics_by_strategy": summary.get("metrics_by_strategy", []),
        "metrics_by_regime": summary.get("metrics_by_regime", []),
        "ablation_results": ablation_rows,
        "sensitivity_results": sensitivity_rows,
        "charts": charts,
        "artifacts": artifacts,
    }


def get_artifact_path(run_id: str, filename: str) -> Path:
    if (
        "/" in run_id
        or "\\" in run_id
        or ".." in run_id
        or "/" in filename
        or "\\" in filename
        or ".." in filename
    ):
        raise ApiError(400, "INVALID_ARTIFACT_PATH", "Invalid run_id or filename.")
    path = (OUTPUT_ROOT / run_id / filename).resolve()
    if path.suffix.lower() not in ALLOWED_ARTIFACT_EXTENSIONS or not path.exists():
        raise ApiError(404, "ARTIFACT_NOT_FOUND", f"Artifact '{filename}' not found for '{run_id}'.")
    if OUTPUT_ROOT.resolve() not in path.parents:
        raise ApiError(400, "INVALID_ARTIFACT_PATH", "Artifact path outside output directory.")
    return path


def start_background_run(
    preset_name: str,
    train_seeds: list[int] | None,
    eval_seeds: list[int] | None,
    cases_per_seed: int,
    run_ablations: bool,
    run_sweeps: bool,
    ws: WebSocketManager,
) -> dict[str, Any]:
    from simulator.__main__ import run_simulation_pipeline
    from simulator.config import get_preset

    base = get_preset(preset_name, cases_per_seed_override=cases_per_seed)
    chosen_train = train_seeds if train_seeds else base.train_seeds
    chosen_eval = eval_seeds if eval_seeds else base.eval_seeds
    preset = replace(
        base,
        train_seeds=chosen_train,
        eval_seeds=chosen_eval,
        cases_per_seed=cases_per_seed,
        run_ablations=run_ablations,
        run_sweeps=run_sweeps,
    )
    run_id = f"{preset_name}_{uuid4().hex[:6]}"
    out_dir = OUTPUT_ROOT / run_id
    now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    job_info = {
        "run_id": run_id,
        "preset": preset_name,
        "status": "QUEUED",
        "progress_pct": 0,
        "stage": "Queued",
        "total_held_out_cases": len(chosen_eval) * cases_per_seed,
        "eval_seeds_range": f"{min(chosen_eval)}–{max(chosen_eval)}",
        "generated_at": now_iso,
        "label": "SIMULATED RESULTS",
        "output_dir": str(out_dir.relative_to(REPO_ROOT)),
    }
    with _jobs_lock:
        _jobs[run_id] = job_info

    def _worker() -> None:
        def _progress(stage: str, pct: int) -> None:
            with _jobs_lock:
                _jobs[run_id]["status"] = "RUNNING" if pct < 100 else "COMPLETED"
                _jobs[run_id]["stage"] = stage
                _jobs[run_id]["progress_pct"] = pct

        try:
            _progress("Starting simulation pipeline", 5)
            run_simulation_pipeline(preset, out_dir, run_id=run_id, progress_cb=_progress)
            ws.broadcast_sync(
                {
                    "type": "sim_run_completed",
                    "sim_now": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                    "event_id": f"SIMRUN-{run_id}",
                    "payload": {"run_id": run_id, "status": "COMPLETED"},
                }
            )
        except Exception as exc:  # noqa: BLE001
            with _jobs_lock:
                _jobs[run_id]["status"] = "FAILED"
                _jobs[run_id]["stage"] = f"Failed: {exc}"

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    return dict(job_info)
