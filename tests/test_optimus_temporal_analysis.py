import unittest
from optimus_temporal_analysis import analyse_optimus_events

class OptimusTemporalAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.events = [
            {"event_id":"e1","timestamp":"2026-12-30T09:00:00Z","event_type":"telemetry",
             "attributes":{"cycle_time_s":8.2,"motor_temperature_c":54,"grip_force_n":31}},
            {"event_id":"e2","timestamp":"2026-12-30T09:01:00Z","event_type":"telemetry",
             "attributes":{"cycle_time_s":14.8,"motor_temperature_c":63,"grip_force_n":24}},
            {"event_id":"e3","timestamp":"2026-12-30T09:02:00Z","event_type":"slip_detected","attributes":{}},
            {"event_id":"e4","timestamp":"2026-12-30T09:03:00Z","event_type":"task_paused","attributes":{}},
        ]

    def test_detects_descriptive_changes_and_flags(self):
        report = analyse_optimus_events(self.events)
        self.assertEqual(report["event_count"], 4)
        self.assertIn("Task performance degradation", report["risk_flags"])
        self.assertIn("Object-handling reliability concern", report["risk_flags"])
        self.assertEqual(len(report["causal_hypotheses"]), 2)
        self.assertTrue(all("Low" in h["confidence"] for h in report["causal_hypotheses"]))

    def test_empty_events_rejected(self):
        with self.assertRaises(ValueError):
            analyse_optimus_events([])

    def test_invalid_rows_reported_not_silently_dropped(self):
        report = analyse_optimus_events(self.events + [{"event_id":"bad","timestamp":"not-a-date"}])
        self.assertEqual(report["rejected_event_count"], 1)
        self.assertEqual(report["event_count"], 4)

    def test_no_sensor_attributes_does_not_invent_metric_values(self):
        report = analyse_optimus_events([{"event_id":"x","timestamp":"2026-12-30T10:00:00Z","event_type":"fault"}])
        self.assertIsNone(report["metrics"]["cycle_time_s"]["first"])
        self.assertIn("Insufficient telemetry", report["causal_hypotheses"][0]["hypothesis"])

if __name__ == "__main__":
    unittest.main()
