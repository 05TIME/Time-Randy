from timeoe_chamber_api import _hauntrace_observations, _invoke_hauntrace


def test_hauntrace_observations_whitelist_only_temporal_fields():
    observations = _hauntrace_observations([
        {
            "id": "guest-private-id",
            "type": "booking",
            "timestamp": "2026-12-01T10:00:00Z",
            "guest_name": "must not be copied",
            "payload": {"email": "private@example.com"},
        },
        "malformed-event",
        {"event_type": "maintenance", "occurred_at": "2026-12-02"},
        {"type": "personal note", "timestamp": "private free text"},
    ])

    assert observations == [
        {
            "eventId": "event-1",
            "eventType": "booking",
            "timestamp": "2026-12-01T10:00:00Z",
        },
        {
            "eventId": "event-3",
            "eventType": "maintenance",
            "timestamp": "2026-12-02",
        },
        {
            "eventId": "event-4",
            "eventType": "unspecified",
            "timestamp": "invalid",
        },
    ]
    assert all(set(item) == {"eventId", "eventType", "timestamp"} for item in observations)


def test_hauntrace_observations_are_bounded():
    observations = _hauntrace_observations([{"id": str(i)} for i in range(1_005)])
    assert len(observations) == 1_000


def test_hauntrace_bridge_fails_open_as_pending_when_not_configured(monkeypatch):
    monkeypatch.delenv("TIMEOE_HAUNTRACE_URL", raising=False)
    monkeypatch.delenv("TIMEOE_HAUNTRACE_SERVICE_TOKEN", raising=False)

    result, error = _invoke_hauntrace("user-token", "POST", "/v1/runs", {"observations": []})

    assert result is None
    assert error == "HAUNTRACE service is not configured"
