import pytest

from temporal_analysis import (
    association_diagnostic,
    evaluate_forecast,
    ingest_events,
    reconstruct_timeline,
    validate_evidence,
)


def test_ingestion_normalizes_timezone_and_rejects_bad_timestamp():
    result = ingest_events([
        {"event_id": "b", "occurred_at": "2026-01-02T00:00:00+01:00", "type": "payment"},
        {"event_id": "a", "occurred_at": "not-a-date"},
    ])
    assert result["accepted_count"] == 1
    assert result["rejected_count"] == 1
    assert result["items"][0]["occurred_at"] == "2026-01-01T23:00:00+00:00"


def test_timeline_sorts_events_and_calculates_gap():
    result = reconstruct_timeline([
        {"event_id": "later", "occurred_at": "2026-01-01T00:00:10Z", "type": "b"},
        {"event_id": "first", "occurred_at": "2026-01-01T00:00:00Z", "type": "a"},
    ])
    assert [x["event_id"] for x in result["items"]] == ["first", "later"]
    assert result["gaps"][0]["gap_seconds"] == 10


def test_evidence_requires_known_status_and_source():
    result = validate_evidence([
        {"source_id": "doc-1", "status": "Supported", "claim": "claim"},
        {"status": "magic"},
    ])
    assert result["accepted_count"] == 1
    assert result["rejected_count"] == 1


def test_association_is_explicitly_non_causal():
    result = association_diagnostic([1, 2, 3], [2, 4, 6])
    assert result["pearson_r"] == pytest.approx(1.0)
    assert "not causation" in result["warning"]


def test_association_rejects_too_few_rows():
    with pytest.raises(ValueError):
        association_diagnostic([1, 2], [2, 4])


def test_forecast_metrics():
    result = evaluate_forecast([10, 20, 30], [12, 18, 33])
    assert result["mae"] == pytest.approx(7 / 3)
    assert result["rmse"] == pytest.approx((17 / 3) ** 0.5)
    assert result["status"] == "evaluation_only"
