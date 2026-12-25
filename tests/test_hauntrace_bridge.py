from timeoe_chamber_api import _hauntrace_observations, _invoke_hauntrace, _record_hauntrace_for_run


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


def test_chamber_lookup_failure_does_not_raise_or_block_queued_run():
    class FailingQuery:
        def select(self, *_args, **_kwargs):
            return self

        def eq(self, *_args, **_kwargs):
            return self

        def limit(self, *_args, **_kwargs):
            return self

        def execute(self):
            raise RuntimeError("temporary database outage")

    class FailingClient:
        def table(self, _name):
            return FailingQuery()

    result = _record_hauntrace_for_run(
        FailingClient(),
        "11111111-1111-4111-8111-111111111111",
        "caller-token",
        {
            "id": "scenario-1",
            "chamber_id": "chamber-1",
            "mode": "historical",
            "events": [{"type": "booking", "timestamp": "2026-12-01"}],
        },
        "run-1",
    )

    assert result == {
        "status": "failed",
        "error": "owning chamber lookup failed",
    }
