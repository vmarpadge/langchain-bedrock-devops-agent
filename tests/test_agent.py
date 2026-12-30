import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from devops_agent import ask, classify_intent, detect_service  # noqa: E402
from devops_agent.tools import (  # noqa: E402
    check_service_health,
    estimate_monthly_cost,
    get_recent_logs,
    requires_approval,
    suggest_runbook,
)


class TestTools(unittest.TestCase):
    def test_health_known_service(self):
        health = check_service_health("api")
        self.assertEqual(health.service, "api")
        self.assertEqual(health.status, "degraded")

    def test_health_unknown_service(self):
        with self.assertRaises(ValueError):
            check_service_health("nope")

    def test_logs_limit(self):
        self.assertEqual(len(get_recent_logs("api", limit=2)), 2)
        with self.assertRaises(ValueError):
            get_recent_logs("api", limit=0)

    def test_cost_math(self):
        # 3 instances * 24h * 30d * $0.05 = $108
        self.assertEqual(estimate_monthly_cost(3), 108.0)
        self.assertEqual(estimate_monthly_cost(0), 0.0)
        with self.assertRaises(ValueError):
            estimate_monthly_cost(-1)

    def test_runbook_aliases(self):
        self.assertTrue(suggest_runbook("cpu"))
        self.assertTrue(suggest_runbook("high error rate"))
        with self.assertRaises(ValueError):
            suggest_runbook("aliens")

    def test_approval_gate(self):
        self.assertTrue(requires_approval("rollback_deploy"))
        self.assertFalse(requires_approval("check_service_health"))


class TestAgent(unittest.TestCase):
    def test_intent_classification(self):
        self.assertEqual(classify_intent("what will 5 instances cost?"), "cost")
        self.assertEqual(classify_intent("show me api error logs"), "logs")
        self.assertEqual(classify_intent("how do I fix high cpu?"), "runbook")
        self.assertEqual(classify_intent("is the worker healthy?"), "health")

    def test_detect_service_defaults_to_api(self):
        self.assertEqual(detect_service("check the db"), "db")
        self.assertEqual(detect_service("something is slow"), "api")

    def test_ask_mock_mode_includes_evidence(self):
        result = ask("why is the api slow?")
        self.assertFalse(result.used_bedrock)
        self.assertTrue(any("error_rate" in e for e in result.evidence))
        self.assertIn("mock mode", result.answer)

    def test_ask_cost_question(self):
        result = ask("cost of 10 instances?")
        self.assertEqual(result.intent, "cost")
        self.assertIn("$360.00", result.evidence[0])

    def test_ask_rejects_empty_question(self):
        with self.assertRaises(ValueError):
            ask("   ")


if __name__ == "__main__":
    unittest.main()
