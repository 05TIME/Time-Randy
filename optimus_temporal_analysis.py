"""TIMEŒ Optimus synthetic telemetry analysis.
Deterministic descriptive rules only; no robot control, causal estimation,
safety decision, or validated predictive-maintenance model is provided.
"""
from __future__ import annotations
from typing import Any
from temporal_analysis import ingest_events, reconstruct_timeline

METRICS = {
    "cycle_time_s": ("Cycle time", "s"),
    "motor_temperature_c": ("Motor temperature", "°C"),
    "grip_force_n": ("Grip force", "N"),
}

def analyse_optimus_events(raw_events: list[dict[str, Any]]) -> dict[str, Any]:
    ingested = ingest_events(raw_events)
    items = ingested["items"]
    if not items:
        raise ValueError("at least one valid event is required")
    series = {key: [] for key in METRICS}
    for event in items:
        attrs = event.get("attributes") or {}
        for key in METRICS:
            value = attrs.get(key)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                continue
            number = float(value)
            if number == number and abs(number) != float("inf"):
                series[key].append((event["occurred_at"], number))
    observations, hypotheses, flags, metrics = [], [], [], {}
    for key, (label, unit) in METRICS.items():
        points = series[key]
        if not points:
            metrics[key] = {"count": 0, "first": None, "last": None, "delta": None}
            continue
        first, last = points[0][1], points[-1][1]
        delta = last - first
        metrics[key] = {"count": len(points), "first": first, "last": last,
                        "delta": delta, "unit": unit,
                        "first_at": points[0][0], "last_at": points[-1][0]}
        if len(points) >= 2 and delta:
            observations.append(f"{label} changed from {first:g}{unit} to {last:g}{unit}.")
        if len(points) >= 2 and key == "cycle_time_s" and last > first * 1.35:
            flags.append("Task performance degradation")
        if len(points) >= 2 and key == "motor_temperature_c" and delta >= 8:
            hypotheses.append({
                "hypothesis": "Thermal or mechanical load may be associated with slower operation.",
                "support": ["Motor temperature increased across the observed event window."],
                "confidence": "Low; temporal association only.",
                "verification": "Review authorised motor telemetry, duty cycle, ambient conditions and maintenance history."
            })
        if len(points) >= 2 and key == "grip_force_n" and first > 0 and last < first * .85:
            hypotheses.append({
                "hypothesis": "Gripper performance, calibration or object-contact conditions may be involved.",
                "support": ["Grip force decreased across the observed event window."],
                "confidence": "Low; temporal association only.",
                "verification": "Have an authorised engineer review gripper telemetry, calibration and object conditions."
            })
    event_types = [item["event_type"].lower() for item in items]
    if any("slip" in x for x in event_types):
        observations.append("A slip-related event was recorded.")
        flags.append("Object-handling reliability concern")
    if any("fault" in x for x in event_types):
        observations.append("A fault-related event was recorded.")
    if any("pause" in x for x in event_types):
        observations.append("A pause-related event was recorded.")
        flags.append("Human review required before resumption")
    if not hypotheses:
        hypotheses.append({"hypothesis":"Insufficient telemetry to rank a likely explanation.",
                           "support":[],"confidence":"Not assessed.",
                           "verification":"Collect additional approved telemetry and maintenance context."})
    timeline = reconstruct_timeline(raw_events)
    return {
        "analysis_type":"optimus_temporal_descriptive_v1",
        "data_classification":"synthetic_or_user-supplied_telemetry; source authenticity not independently verified",
        "event_count":timeline["accepted_count"],
        "rejected_event_count":timeline["rejected_count"],
        "event_errors":timeline["errors"],
        "event_window":{"start":timeline["first_event_at"],"end":timeline["last_event_at"]},
        "event_type_counts":timeline["event_type_counts"],
        "metrics":metrics,"observations":observations,
        "causal_hypotheses":hypotheses,"risk_flags":sorted(set(flags)),
        "recommended_next_steps":[
            "Keep any safety-relevant task under the authorised operator's procedures.",
            "Review relevant telemetry and maintenance history.",
            "Check whether similar patterns occurred in earlier tasks.",
            "Record engineer findings and supporting evidence."
        ],
        "limitations":[
            "This is deterministic descriptive analysis, not a validated predictive model.",
            "Temporal association does not establish causation.",
            "Source authenticity and sensor calibration are not independently verified.",
            "No robot-control, motion-planning or safety-system interface is present.",
            "The output is not a safety certification or maintenance diagnosis."
        ]
    }
