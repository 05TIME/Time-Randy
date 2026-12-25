"""TIMEŒ temporal analysis pipeline (v1).

Deterministic, auditable primitives for event ingestion, timeline reconstruction,
evidence validation, association diagnostics, and forecast evaluation.

Important: association diagnostics are not causal estimates. Forecast evaluation
scores supplied predictions; it does not generate a production forecast.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from math import sqrt
from typing import Any


EVIDENCE_STATUSES = {
    "Established", "Supported", "Inconclusive", "Refuted",
    "Theoretical", "Experimental target", "Speculative",
}


def _parse_timestamp(value: Any, field: str = "occurred_at") -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be an ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} is not a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def ingest_events(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Validate and normalize event records without silently dropping bad rows."""
    if not isinstance(events, list):
        raise ValueError("events must be an array")
    normalized, errors, seen = [], [], set()
    for index, raw in enumerate(events):
        if not isinstance(raw, dict):
            errors.append({"index": index, "error": "event must be an object"})
            continue
        event_id = str(raw.get("event_id") or raw.get("id") or f"row-{index}")
        if event_id in seen:
            errors.append({"index": index, "event_id": event_id, "error": "duplicate event_id"})
            continue
        seen.add(event_id)
        try:
            occurred = _parse_timestamp(
                raw.get("occurred_at") or raw.get("timestamp") or raw.get("at")
            )
            event_type = raw.get("event_type") or raw.get("type") or "unspecified"
            if not isinstance(event_type, str) or not event_type.strip():
                raise ValueError("event_type must be a non-empty string")
            normalized.append({
                "event_id": event_id,
                "occurred_at": occurred.isoformat(),
                "event_type": event_type.strip()[:120],
                "description": str(raw.get("description") or "")[:2000],
                "source_id": str(raw.get("source_id") or "")[:200],
                "attributes": raw.get("attributes") if isinstance(raw.get("attributes"), dict) else {},
                "source_index": index,
            })
        except ValueError as exc:
            errors.append({"index": index, "event_id": event_id, "error": str(exc)})
    normalized.sort(key=lambda item: (item["occurred_at"], item["source_index"]))
    return {
        "items": normalized,
        "accepted_count": len(normalized),
        "rejected_count": len(errors),
        "errors": errors,
        "ordering": "UTC ascending; original order breaks timestamp ties",
    }


def reconstruct_timeline(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Return ordered event sequence and transparent time-gap summaries."""
    ingested = ingest_events(events)
    items = ingested["items"]
    gaps = []
    for previous, current in zip(items, items[1:]):
        a = _parse_timestamp(previous["occurred_at"])
        b = _parse_timestamp(current["occurred_at"])
        gaps.append({
            "from_event_id": previous["event_id"],
            "to_event_id": current["event_id"],
            "gap_seconds": (b - a).total_seconds(),
        })
    return {
        **ingested,
        "event_type_counts": dict(Counter(x["event_type"] for x in items)),
        "gaps": gaps,
        "first_event_at": items[0]["occurred_at"] if items else None,
        "last_event_at": items[-1]["occurred_at"] if items else None,
        "finding": "Chronology and elapsed-time gaps are descriptive; they do not establish causation.",
    }


def validate_evidence(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    if not isinstance(evidence, list):
        raise ValueError("evidence must be an array")
    accepted, errors = [], []
    for index, item in enumerate(evidence):
        if not isinstance(item, dict):
            errors.append({"index": index, "error": "evidence item must be an object"})
            continue
        status = item.get("status")
        if status not in EVIDENCE_STATUSES:
            errors.append({"index": index, "error": "unrecognized evidence status"})
            continue
        source_id = item.get("source_id")
        if not isinstance(source_id, str) or not source_id.strip():
            errors.append({"index": index, "error": "source_id is required"})
            continue
        accepted.append({
            "source_id": source_id.strip()[:200],
            "status": status,
            "claim": str(item.get("claim") or "")[:2000],
            "method": str(item.get("method") or "")[:500],
            "limitations": item.get("limitations") if isinstance(item.get("limitations"), list) else [],
        })
    return {
        "items": accepted,
        "accepted_count": len(accepted),
        "rejected_count": len(errors),
        "errors": errors,
        "note": "Status labels are user-supplied classifications; sources are not independently authenticated.",
    }


def association_diagnostic(exposure: list[float], outcome: list[float]) -> dict[str, Any]:
    """Pearson association diagnostic; intentionally makes no causal claim."""
    if not isinstance(exposure, list) or not isinstance(outcome, list) or len(exposure) != len(outcome):
        raise ValueError("exposure and outcome must be lists of equal length")
    if len(exposure) < 3:
        raise ValueError("at least 3 paired observations are required")
    try:
        x, y = [float(v) for v in exposure], [float(v) for v in outcome]
    except (TypeError, ValueError) as exc:
        raise ValueError("all observations must be numeric") from exc
    if any(not (v == v and abs(v) != float("inf")) for v in x + y):
        raise ValueError("observations must be finite numbers")
    mx, my = sum(x) / len(x), sum(y) / len(y)
    dx, dy = [v - mx for v in x], [v - my for v in y]
    sx, sy = sum(v * v for v in dx), sum(v * v for v in dy)
    if sx == 0 or sy == 0:
        return {"n": len(x), "pearson_r": None, "status": "not_estimable",
                "warning": "A variable has zero variance; no association statistic can be calculated."}
    r = sum(a * b for a, b in zip(dx, dy)) / sqrt(sx * sy)
    return {
        "n": len(x), "pearson_r": max(-1.0, min(1.0, r)),
        "status": "descriptive_association",
        "warning": "Correlation is not causation. Confounding, selection, measurement error, temporal order, and uncertainty have not been addressed.",
    }


def evaluate_forecast(actual: list[float], predicted: list[float]) -> dict[str, Any]:
    """Evaluate supplied out-of-sample predictions with MAE, RMSE and optional MAPE."""
    if not isinstance(actual, list) or not isinstance(predicted, list) or len(actual) != len(predicted):
        raise ValueError("actual and predicted must be lists of equal length")
    if not actual:
        raise ValueError("at least one actual/predicted pair is required")
    try:
        a, p = [float(v) for v in actual], [float(v) for v in predicted]
    except (TypeError, ValueError) as exc:
        raise ValueError("actual and predicted values must be numeric") from exc
    if any(not (v == v and abs(v) != float("inf")) for v in a + p):
        raise ValueError("values must be finite numbers")
    errors = [yhat - y for y, yhat in zip(a, p)]
    mae = sum(abs(e) for e in errors) / len(errors)
    rmse = sqrt(sum(e * e for e in errors) / len(errors))
    nonzero = [(y, e) for y, e in zip(a, errors) if y != 0]
    return {
        "n": len(a), "mae": mae, "rmse": rmse,
        "mape": sum(abs(e / y) for y, e in nonzero) / len(nonzero) * 100 if nonzero else None,
        "mape_excluded_zero_actuals": len(a) - len(nonzero),
        "status": "evaluation_only",
        "warning": "Metrics evaluate supplied predictions only. Use a chronological holdout and compare against a baseline; these metrics do not validate a forecasting model by themselves.",
    }
