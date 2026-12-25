"""Authenticated TIMEŒ CHAMBER API.

Creates and stores chambers, scenarios and simulation-run records. This API
records work only; it does not claim to alter real time or execute external
side effects.
"""
from __future__ import annotations

import os
import json
import re
import uuid
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from flask import Blueprint, jsonify, request
from supabase import create_client

from auth import authenticate_request, authorize_business, unauthorized_response

bp = Blueprint("timeoe_chamber", __name__, url_prefix="/timeoe/chamber")

ANALYSIS_MODES = {"historical", "forecast", "causal", "counterfactual"}
EVIDENCE_STATUSES = {
    "Established", "Supported", "Inconclusive", "Refuted",
    "Theoretical", "Experimental target", "Speculative",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _client(access_token: str):
    """Create a request-scoped client that relies on user JWT + database RLS.

    No service-role credential is required or exposed by this API.
    """
    url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    key = os.environ.get("SUPABASE_PUBLISHABLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY are required")
    client = create_client(url, key)
    client.postgrest.auth(access_token)
    return client


def _context():
    try:
        user_id = authenticate_request()
    except PermissionError as exc:
        return None, None, (unauthorized_response(str(exc)), 401)
    except RuntimeError as exc:
        return None, None, (jsonify({"error": str(exc)}), 503)
    scheme, _, access_token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not access_token:
        return None, None, (unauthorized_response("missing bearer token"), 401)
    try:
        client = _client(access_token)
    except RuntimeError as exc:
        return None, None, (jsonify({"error": str(exc)}), 503)
    return client, user_id, None



def _invoke_worker(access_token: str, limit: int = 5):
    """Invoke the RLS-scoped Supabase Edge Function using the caller JWT."""
    base_url = (os.environ.get("SUPABASE_URL") or "").rstrip("/")
    publishable_key = os.environ.get("SUPABASE_PUBLISHABLE_KEY") or os.environ.get("SUPABASE_ANON_KEY")
    if not base_url or not publishable_key:
        return None, "worker invocation is not configured"
    endpoint = base_url + "/functions/v1/timeoe-chamber-worker"
    payload = json.dumps({"limit": min(max(int(limit), 1), 10)}).encode("utf-8")
    req = urllib.request.Request(endpoint, data=payload, method="POST", headers={
        "Authorization": "Bearer " + access_token,
        "apikey": publishable_key,
        "Content-Type": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
            return json.loads(response.read().decode("utf-8")), None
    except urllib.error.HTTPError as exc:
        return None, "worker returned HTTP " + str(exc.code)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return None, "worker invocation failed: " + type(exc).__name__


def _invoke_hauntrace(access_token: str, method: str, path: str, payload=None):
    """Call the private HAUNTRACE service with both the internal token and user JWT."""
    base_url = (os.environ.get("TIMEOE_HAUNTRACE_URL") or "").rstrip("/")
    service_token = os.environ.get("TIMEOE_HAUNTRACE_SERVICE_TOKEN") or ""
    if not base_url or not service_token:
        return None, "HAUNTRACE service is not configured"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": "Bearer " + access_token,
        "X-TIMEOE-Service-Token": service_token,
        "Accept": "application/json",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base_url + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as response:
            return json.loads(response.read().decode("utf-8")), None
    except urllib.error.HTTPError as exc:
        return None, "HAUNTRACE service returned HTTP " + str(exc.code)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return None, "HAUNTRACE request failed: " + type(exc).__name__


def _hauntrace_observations(events):
    """Whitelist low-detail event fields; discard arbitrary source payloads."""
    if not isinstance(events, list):
        return []
    observations = []
    for index, event in enumerate(events[:1000]):
        if not isinstance(event, dict):
            continue
        # Use a synthetic sequence ID; never copy a source record or guest identifier.
        event_id = "event-" + str(index + 1)
        raw_type = event.get("type") or event.get("event_type") or "unspecified"
        known_types = {
            "booking", "check-in", "check_in", "check-out", "check_out",
            "payment", "maintenance", "cleaning", "cancellation",
            "message", "incident", "status_change", "other",
        }
        normalized_type = raw_type.strip().lower() if isinstance(raw_type, str) else ""
        event_type = normalized_type if normalized_type in known_types else "unspecified"
        raw_timestamp = event.get("timestamp") or event.get("occurred_at") or event.get("date")
        if raw_timestamp is None:
            timestamp = None
        elif isinstance(raw_timestamp, str) and re.fullmatch(
            r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?(?:Z|[+-]\d{2}:\d{2}))?",
            raw_timestamp,
        ):
            timestamp = raw_timestamp[:64]
        else:
            # Preserve the fact that the timestamp was invalid, not its raw contents.
            timestamp = "invalid"
        observations.append({
            "eventId": event_id,
            "eventType": event_type,
            "timestamp": timestamp,
        })
    return observations


def _record_hauntrace_for_run(client, user_id: str, access_token: str, scenario: dict, run_id: str):
    """Record historical timeline metadata; never blocks the existing run queue."""
    if scenario.get("mode") != "historical":
        return {"status": "not_applicable", "reason": "HAUNTRACE timeline agent is historical-only"}
    observations = _hauntrace_observations(scenario.get("events") or [])
    if not observations:
        return {"status": "no_events"}
    chambers = (
        client.table("timeoe_chambers").select("business_id")
        .eq("id", scenario["chamber_id"]).eq("owner_id", user_id).limit(1).execute().data or []
    )
    if not chambers:
        return {"status": "failed", "error": "owning chamber could not be verified"}
    # CHAMBER currently enforces owner-scoped RLS. For a personal chamber, the
    # owner's UUID is the tenant scope; shared business membership is not enabled here.
    business_id = chambers[0].get("business_id") or user_id
    payload = {
        "businessId": str(business_id),
        "commandId": run_id,
        "taskId": str(scenario["id"]),
        "observations": observations,
        "seed": 0,
        "startMs": 0,
        "stepMs": 1,
    }
    result, invoke_error = _invoke_hauntrace(access_token, "POST", "/v1/runs", payload)
    if invoke_error or not isinstance(result, dict):
        status = "pending" if invoke_error == "HAUNTRACE service is not configured" else "failed"
        return {"status": status, "error": invoke_error or "invalid HAUNTRACE response"}
    try:
        trace_id = str(uuid.UUID(str(result.get("traceId"))))
    except (ValueError, TypeError, AttributeError):
        return {"status": "failed", "error": "HAUNTRACE returned an invalid trace ID"}
    try:
        client.table("timeoe_simulation_runs").update(
            {"hauntrace_trace_id": trace_id}
        ).eq("id", run_id).eq("owner_id", user_id).execute()
        linked = (
            client.table("timeoe_simulation_runs").select("hauntrace_trace_id")
            .eq("id", run_id).eq("owner_id", user_id).limit(1).execute().data or []
        )
    except Exception:
        return {"status": "trace_created_unlinked", "trace_id": trace_id}
    if not linked or linked[0].get("hauntrace_trace_id") != trace_id:
        return {"status": "trace_created_unlinked", "trace_id": trace_id}
    return {"status": "recorded", "trace_id": trace_id}


def _business_access(client, user_id: str, business_id: str | None):
    if not business_id:
        return None
    try:
        allowed = authorize_business(client, user_id, business_id)
    except Exception:
        return jsonify({"error": "business access could not be verified"}), 503
    if not allowed:
        return jsonify({"error": "forbidden"}), 403
    return None


def _json_error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _owned_chamber(client, user_id: str, chamber_id: str):
    rows = (
        client.table("timeoe_chambers").select("*")
        .eq("id", chamber_id).eq("owner_id", user_id).limit(1).execute().data or []
    )
    return rows[0] if rows else None


@bp.get("/health")
def chamber_health():
    return jsonify({"service": "TIMEŒ CHAMBER", "status": "ready", "persistence": "Supabase required"})


@bp.get("/chambers")
def list_chambers():
    client, user_id, error = _context()
    if error:
        return error
    business_id = request.args.get("business_id")
    denied = _business_access(client, user_id, business_id)
    if denied:
        return denied
    query = client.table("timeoe_chambers").select("*")
    query = query.eq("business_id", business_id) if business_id else query.eq("owner_id", user_id)
    rows = query.order("updated_at", desc=True).limit(100).execute().data or []
    return jsonify({"items": rows, "count": len(rows)})


@bp.post("/chambers")
def create_chamber():
    client, user_id, error = _context()
    if error:
        return error
    body = request.get_json(silent=True) or {}
    title = body.get("title")
    if not isinstance(title, str) or not title.strip():
        return _json_error("title is required")
    business_id = body.get("business_id")
    denied = _business_access(client, user_id, business_id)
    if denied:
        return denied
    row = {
        "owner_id": user_id,
        "business_id": business_id,
        "title": title.strip()[:160],
        "description": str(body.get("description") or "")[:4000],
        "status": "draft",
        "version": 1,
        "created_at": _now(),
        "updated_at": _now(),
    }
    created = client.table("timeoe_chambers").insert(row).execute().data or []
    if not created:
        return _json_error("chamber could not be created", 500)
    return jsonify({"item": created[0]}), 201


@bp.get("/chambers/<chamber_id>")
def get_chamber(chamber_id: str):
    client, user_id, error = _context()
    if error:
        return error
    chamber = _owned_chamber(client, user_id, chamber_id)
    if not chamber:
        return _json_error("chamber not found", 404)
    scenarios = (
        client.table("timeoe_scenarios").select("*")
        .eq("chamber_id", chamber_id).order("created_at", desc=True).limit(100).execute().data or []
    )
    return jsonify({"item": chamber, "scenarios": scenarios})


@bp.post("/chambers/<chamber_id>/scenarios")
def create_scenario(chamber_id: str):
    client, user_id, error = _context()
    if error:
        return error
    chamber = _owned_chamber(client, user_id, chamber_id)
    if not chamber:
        return _json_error("chamber not found", 404)
    body = request.get_json(silent=True) or {}
    name = body.get("name")
    mode = body.get("mode", "historical")
    if not isinstance(name, str) or not name.strip():
        return _json_error("name is required")
    if mode not in ANALYSIS_MODES:
        return _json_error("mode must be historical, forecast, causal, or counterfactual")
    time_range = body.get("time_range") or {}
    start_at, end_at = time_range.get("start_at"), time_range.get("end_at")
    if start_at and end_at:
        try:
            if datetime.fromisoformat(start_at.replace("Z", "+00:00")) > datetime.fromisoformat(end_at.replace("Z", "+00:00")):
                return _json_error("time_range.start_at must be before end_at")
        except (AttributeError, TypeError, ValueError):
            return _json_error("time_range dates must be ISO-8601 strings")
    evidence = body.get("evidence") or []
    if not isinstance(evidence, list):
        return _json_error("evidence must be an array")
    for item in evidence:
        if not isinstance(item, dict) or item.get("status") not in EVIDENCE_STATUSES:
            return _json_error("each evidence item must use an approved evidence status")
    row = {
        "chamber_id": chamber_id,
        "owner_id": user_id,
        "name": name.strip()[:160],
        "mode": mode,
        "time_range": time_range,
        "events": body.get("events") if isinstance(body.get("events"), list) else [],
        "variables": body.get("variables") if isinstance(body.get("variables"), list) else [],
        "assumptions": body.get("assumptions") if isinstance(body.get("assumptions"), list) else [],
        "evidence": evidence,
        "version": 1,
        "status": "draft",
    }
    created = client.table("timeoe_scenarios").insert(row).execute().data or []
    if not created:
        return _json_error("scenario could not be created", 500)
    return jsonify({"item": created[0]}), 201


@bp.post("/scenarios/<scenario_id>/runs")
def create_simulation_run(scenario_id: str):
    client, user_id, error = _context()
    if error:
        return error
    scenarios = (
        client.table("timeoe_scenarios").select("*")
        .eq("id", scenario_id).eq("owner_id", user_id).limit(1).execute().data or []
    )
    if not scenarios:
        return _json_error("scenario not found", 404)
    scenario = scenarios[0]
    body = request.get_json(silent=True) or {}
    run = {
        "scenario_id": scenario_id,
        "owner_id": user_id,
        "mode": scenario["mode"],
        "status": "QUEUED",
        "inputs": body.get("inputs") if isinstance(body.get("inputs"), dict) else {},
        "provenance": body.get("provenance") if isinstance(body.get("provenance"), list) else [],
        "assumptions": scenario.get("assumptions") or [],
        "model_version": str(body.get("model_version") or "unspecified")[:120],
        "limitations": body.get("limitations") if isinstance(body.get("limitations"), list) else [
            "A forecast or counterfactual simulation is not proof of causation.",
            "This record does not alter past or future events.",
        ],
    }
    created = client.table("timeoe_simulation_runs").insert(run).execute().data or []
    if not created:
        return _json_error("simulation run could not be queued", 500)

    scheme, _, access_token = request.headers.get("Authorization", "").partition(" ")
    hauntrace = (
        _record_hauntrace_for_run(client, user_id, access_token, scenario, str(created[0]["id"]))
        if scheme.lower() == "bearer"
        else {"status": "failed", "error": "missing bearer token"}
    )
    worker_result, worker_error = _invoke_worker(access_token) if scheme.lower() == "bearer" else (None, "missing bearer token")
    created[0]["hauntrace_trace_id"] = hauntrace.get("trace_id")
    return jsonify({
        "item": created[0],
        "execution": "worker_invoked" if worker_result is not None else "queued_worker_pending",
        "worker": worker_result,
        "worker_error": worker_error,
        "hauntrace": hauntrace,
    }), 202


@bp.get("/scenarios/<scenario_id>/runs")
def list_simulation_runs(scenario_id: str):
    client, user_id, error = _context()
    if error:
        return error
    scenario = (
        client.table("timeoe_scenarios").select("id")
        .eq("id", scenario_id).eq("owner_id", user_id).limit(1).execute().data or []
    )
    if not scenario:
        return _json_error("scenario not found", 404)
    rows = (
        client.table("timeoe_simulation_runs").select("*")
        .eq("scenario_id", scenario_id).eq("owner_id", user_id)
        .order("created_at", desc=True).limit(100).execute().data or []
    )
    return jsonify({"items": rows, "count": len(rows)})


@bp.get("/scenarios/<scenario_id>/runs/<run_id>/trace")
def get_simulation_run_trace(scenario_id: str, run_id: str):
    client, user_id, error = _context()
    if error:
        return error
    rows = (
        client.table("timeoe_simulation_runs").select("id,scenario_id,hauntrace_trace_id")
        .eq("id", run_id).eq("scenario_id", scenario_id).eq("owner_id", user_id)
        .limit(1).execute().data or []
    )
    if not rows:
        return _json_error("simulation run not found", 404)
    trace_id = rows[0].get("hauntrace_trace_id")
    if not trace_id:
        return jsonify({"status": "not_available", "reason": "No HAUNTRACE trace is linked to this run."}), 409
    chambers = (
        client.table("timeoe_scenarios").select("chamber_id")
        .eq("id", scenario_id).eq("owner_id", user_id).limit(1).execute().data or []
    )
    if not chambers:
        return _json_error("scenario not found", 404)
    chamber = (
        client.table("timeoe_chambers").select("business_id")
        .eq("id", chambers[0]["chamber_id"]).eq("owner_id", user_id).limit(1).execute().data or []
    )
    if not chamber:
        return _json_error("chamber not found", 404)
    business_id = chamber[0].get("business_id") or user_id
    scheme, _, access_token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not access_token:
        return unauthorized_response("missing bearer token")
    query = urllib.parse.urlencode({"businessId": str(business_id)})
    path = "/v1/traces/" + urllib.parse.quote(str(trace_id), safe="") + "?" + query
    result, invoke_error = _invoke_hauntrace(access_token, "GET", path)
    if invoke_error or result is None:
        return jsonify({"status": "unavailable", "error": invoke_error or "HAUNTRACE returned no response"}), 503
    return jsonify(result)
