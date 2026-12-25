"""Controlled TIMEŒ CHAMBER run worker.

This first worker performs bounded descriptive processing only. It deliberately
does not infer causation or invent forecasts/counterfactual outcomes.
"""
from __future__ import annotations

import hmac
import os
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from supabase import create_client

bp = Blueprint("timeoe_chamber_worker", __name__, url_prefix="/timeoe/chamber")


def _client():
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise RuntimeError("worker requires server-side SUPABASE_SECRET_KEY")
    return create_client(url, key)


def _authorized():
    expected = os.environ.get("TIMEOE_CHAMBER_WORKER_SECRET", "")
    supplied = request.headers.get("x-timeoe-chamber-worker-secret", "")
    return bool(expected and supplied and hmac.compare_digest(expected, supplied))


def _historical_result(scenario):
    events = scenario.get("events") or []
    if not isinstance(events, list):
        raise ValueError("scenario events must be an array")
    dated = []
    undated = 0
    for index, event in enumerate(events):
        if not isinstance(event, dict):
            continue
        stamp = event.get("occurred_at") or event.get("timestamp") or event.get("at")
        if not stamp:
            undated += 1
            continue
        if not isinstance(stamp, str):
            raise ValueError(f"event {index} timestamp must be an ISO-8601 string")
        try:
            parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
        except ValueError as exc:
            raise ValueError(f"event {index} timestamp is invalid") from exc
        dated.append((parsed, index))
    dated.sort(key=lambda item: item[0])
    return {
        "analysis_type": "descriptive_historical",
        "event_count": len(events),
        "dated_event_count": len(dated),
        "undated_event_count": undated,
        "chronological_event_indexes": [index for _, index in dated],
        "finding": "Events were counted and dated events were ordered; no causal effect was estimated.",
    }


@bp.post("/worker/run")
def process_chamber_runs():
    if not _authorized():
        return jsonify({"error": "unauthorized worker"}), 401
    try:
        limit = min(max(int(request.args.get("limit", "5")), 1), 10)
    except ValueError:
        return jsonify({"error": "limit must be an integer"}), 400

    try:
        client = _client()
        queued = (
            client.table("timeoe_simulation_runs").select("*")
            .eq("status", "QUEUED").order("created_at").limit(limit).execute().data or []
        )
    except Exception:
        return jsonify({"error": "worker database access failed"}), 503

    results = []
    for run in queued:
        run_id = run["id"]
        try:
            # Conditional update is the claim operation: only one worker can
            # transition a QUEUED row to RUNNING successfully.
            claimed = (
                client.table("timeoe_simulation_runs")
                .update({"status": "RUNNING"})
                .eq("id", run_id).eq("status", "QUEUED").execute().data or []
            )
            if not claimed:
                continue

            scenario_rows = (
                client.table("timeoe_scenarios").select("*")
                .eq("id", run["scenario_id"]).eq("owner_id", run["owner_id"])
                .limit(1).execute().data or []
            )
            if not scenario_rows:
                raise ValueError("associated scenario is unavailable")
            scenario = scenario_rows[0]
            mode = scenario.get("mode")

            if mode == "historical":
                result = _historical_result(scenario)
                status = "COMPLETED"
                uncertainty = {
                    "level": "not_quantified",
                    "note": "Descriptive counts and ordering only; source completeness is not independently verified.",
                }
                limitations = [
                    "Chronological ordering does not establish causation.",
                    "Undated events are counted but excluded from chronological ordering.",
                    "The worker does not independently verify source evidence.",
                ]
            else:
                result = {
                    "analysis_type": mode,
                    "execution_state": "awaiting_validated_model",
                    "message": "No forecast, causal estimate, or counterfactual outcome was generated.",
                }
                status = "WAITING"
                uncertainty = {"level": "not_estimated", "note": "A validated mode-specific model is not configured."}
                limitations = [
                    "This worker does not infer causal effects or generate unsupported forecasts.",
                    "A counterfactual is a model-dependent scenario, not an alteration of actual history.",
                    "A validated model, calibration data, and evaluation protocol are required before execution.",
                ]

            client.table("timeoe_simulation_runs").update({
                "status": status,
                "result": result,
                "uncertainty": uncertainty,
                "limitations": limitations,
                "error": None,
                "completed_at": datetime.now(timezone.utc).isoformat() if status == "COMPLETED" else None,
            }).eq("id", run_id).eq("status", "RUNNING").execute()
            results.append({"run_id": run_id, "status": status, "result": result})
        except Exception as exc:
            try:
                client.table("timeoe_simulation_runs").update({
                    "status": "FAILED",
                    "error": str(exc)[:1000],
                }).eq("id", run_id).eq("status", "RUNNING").execute()
            except Exception:
                pass
            results.append({"run_id": run_id, "status": "FAILED", "error": str(exc)[:300]})

    return jsonify({"worker": "TIMEŒ CHAMBER", "claimed": len(results), "results": results})
