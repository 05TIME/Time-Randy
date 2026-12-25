from timeoe_chamber_worker import _historical_result


def test_historical_result_counts_and_orders_dated_events():
    scenario = {
        "events": [
            {"name": "later", "occurred_at": "2026-01-02T10:00:00Z"},
            {"name": "undated"},
            {"name": "earlier", "occurred_at": "2026-01-01T10:00:00"},
        ]
    }
    result = _historical_result(scenario)
    assert result["event_count"] == 3
    assert result["dated_event_count"] == 2
    assert result["undated_event_count"] == 1
    assert result["chronological_event_indexes"] == [2, 0]
    assert "no causal effect" in result["finding"]


def test_historical_result_handles_empty_events():
    result = _historical_result({"events": []})
    assert result["event_count"] == 0
    assert result["chronological_event_indexes"] == []


def test_historical_result_rejects_invalid_timestamp():
    try:
        _historical_result({"events": [{"occurred_at": "not-a-date"}]})
    except ValueError as exc:
        assert "timestamp is invalid" in str(exc)
    else:
        raise AssertionError("invalid timestamp should be rejected")
