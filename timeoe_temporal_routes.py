"""Supabase-backed event and evidence ingestion for TIMEŒ CHAMBER."""
from __future__ import annotations

from flask import Blueprint, jsonify, request

from temporal_analysis import ingest_events, reconstruct_timeline, validate_evidence
from timeoe_chamber_api import _context, _json_error

bp = Blueprint("timeoe_temporal", __name__, url_prefix="/timeoe/chamber")


def _owned_scenario(client, user_id: str, scenario_id: str):
    rows = (
        client.table("timeoe_scenarios").select("*")
        .eq("id", scenario_id).eq("owner_id", user_id).limit(1).execute().data or []
    )
    return rows[0] if rows else None


@bp.post("/scenarios/<scenario_id>/events/ingest")
def ingest_scenario_events(scenario_id: str):
    client, user_id, error = _context()
    if error:
        return error
    scenario = _owned_scenario(client, user_id, scenario_id)
    if not scenario:
        return _json_error("scenario not found", 404)
    body = request.get_json(silent=True) or {}
    raw_events = body.get("events")
    if not isinstance(raw_events, list):
        return _json_error("events must be an array")
    result = ingest_events(raw_events)
    updated = (
        client.table("timeoe_scenarios").update({"events": result["items"]})
        .eq("id", scenario_id).eq("owner_id", user_id).execute().data or []
    )
    if not updated:
        return _json_error("events could not be persisted", 500)
    return jsonify({
        "scenario_id": scenario_id,
        "accepted_count": result["accepted_count"],
        "rejected_count": result["rejected_count"],
        "errors": result["errors"],
        "ordering": result["ordering"],
        "persisted": True,
    }), 200


@bp.get("/scenarios/<scenario_id>/timeline")
def get_scenario_timeline(scenario_id: str):
    client, user_id, error = _context()
    if error:
        return error
    scenario = _owned_scenario(client, user_id, scenario_id)
    if not scenario:
        return _json_error("scenario not found", 404)
    timeline = reconstruct_timeline(scenario.get("events") or [])
    return jsonify({"scenario_id": scenario_id, "timeline": timeline})


@bp.post("/scenarios/<scenario_id>/evidence/validate")
def validate_scenario_evidence(scenario_id: str):
    client, user_id, error = _context()
    if error:
        return error
    scenario = _owned_scenario(client, user_id, scenario_id)
    if not scenario:
        return _json_error("scenario not found", 404)
    body = request.get_json(silent=True) or {}
    raw_evidence = body.get("evidence")
    if not isinstance(raw_evidence, list):
        return _json_error("evidence must be an array")
    result = validate_evidence(raw_evidence)
    updated = (
        client.table("timeoe_scenarios").update({"evidence": result["items"]})
        .eq("id", scenario_id).eq("owner_id", user_id).execute().data or []
    )
    if not updated:
        return _json_error("evidence could not be persisted", 500)
    return jsonify({
        "scenario_id": scenario_id,
        "accepted_count": result["accepted_count"],
        "rejected_count": result["rejected_count"],
        "errors": result["errors"],
        "note": result["note"],
        "persisted": True,
    }), 200
