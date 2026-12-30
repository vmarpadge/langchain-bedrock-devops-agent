"""Read-only DevOps tools.

In a real deployment each function would call CloudWatch, ECS/EKS,
Cost Explorer, etc. via boto3. Here they return deterministic sample
data so the project runs (and tests pass) with no AWS account.
All tools are read-only by design: the agent can investigate and
recommend, but never mutate infrastructure.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ServiceHealth:
    service: str
    status: str  # healthy | degraded | down
    cpu_percent: float
    memory_percent: float
    error_rate_percent: float
    p95_latency_ms: int


_SAMPLE_HEALTH = {
    "api": ServiceHealth("api", "degraded", 82.0, 71.0, 4.6, 940),
    "worker": ServiceHealth("worker", "healthy", 34.0, 48.0, 0.2, 210),
    "web": ServiceHealth("web", "healthy", 41.0, 55.0, 0.4, 320),
    "db": ServiceHealth("db", "healthy", 58.0, 76.0, 0.1, 45),
}

_SAMPLE_LOGS = {
    "api": [
        "ERROR upstream timeout calling payments after 2000ms",
        "WARN  connection pool at 90% (45/50)",
        "ERROR 502 returned to client req_id=sample-123",
        "INFO  deployment v1.4.2 completed",
    ],
    "worker": ["INFO job batch-42 completed in 3.1s", "INFO queue depth 12"],
    "web": ["INFO 200 GET /health 4ms", "WARN cache miss rate rising"],
    "db": ["INFO checkpoint complete", "WARN slow query 1.2s on orders table"],
}


def check_service_health(service: str) -> ServiceHealth:
    """Return current health for a service (sample data)."""
    key = service.strip().lower()
    if key not in _SAMPLE_HEALTH:
        known = ", ".join(sorted(_SAMPLE_HEALTH))
        raise ValueError(f"Unknown service '{service}'. Known services: {known}")
    return _SAMPLE_HEALTH[key]


def get_recent_logs(service: str, limit: int = 5) -> list[str]:
    """Return the most recent log lines for a service (sample data)."""
    key = service.strip().lower()
    if key not in _SAMPLE_LOGS:
        known = ", ".join(sorted(_SAMPLE_LOGS))
        raise ValueError(f"Unknown service '{service}'. Known services: {known}")
    if limit < 1:
        raise ValueError("limit must be >= 1")
    return _SAMPLE_LOGS[key][-limit:]


def estimate_monthly_cost(instances: int, hours_per_day: float = 24.0,
                          hourly_rate_usd: float = 0.05) -> float:
    """Rough monthly compute cost estimate in USD (30-day month)."""
    if instances < 0:
        raise ValueError("instances must be >= 0")
    if not 0 < hours_per_day <= 24:
        raise ValueError("hours_per_day must be in (0, 24]")
    if hourly_rate_usd < 0:
        raise ValueError("hourly_rate_usd must be >= 0")
    return round(instances * hours_per_day * 30 * hourly_rate_usd, 2)


_RUNBOOKS = {
    "high_cpu": [
        "Check top processes / container CPU limits",
        "Look for a recent deploy or traffic spike",
        "Scale out replicas if latency is user-visible",
        "Profile hot paths before raising instance size",
    ],
    "high_error_rate": [
        "Group errors by status code and upstream dependency",
        "Check dependency health (DB, payments, cache)",
        "Roll back the last deploy if errors started with it",
        "Raise an incident if error rate > 5% for 10 minutes",
    ],
    "slow_latency": [
        "Compare p95 latency before/after last deploy",
        "Check connection pool saturation and slow queries",
        "Verify cache hit rate",
        "Add timeouts + circuit breaker on slow upstreams",
    ],
}


def suggest_runbook(symptom: str) -> list[str]:
    """Return runbook steps for a known symptom."""
    key = symptom.strip().lower().replace(" ", "_").replace("-", "_")
    aliases = {"cpu": "high_cpu", "errors": "high_error_rate",
               "error_rate": "high_error_rate", "latency": "slow_latency",
               "slow": "slow_latency"}
    key = aliases.get(key, key)
    if key not in _RUNBOOKS:
        known = ", ".join(sorted(_RUNBOOKS))
        raise ValueError(f"Unknown symptom '{symptom}'. Known: {known}")
    return list(_RUNBOOKS[key])


# Actions the agent must never take without explicit human approval.
APPROVAL_REQUIRED = frozenset({
    "restart_service", "scale_service", "rollback_deploy",
    "delete_resource", "change_iam_policy", "rotate_secret",
})


def requires_approval(action: str) -> bool:
    return action.strip().lower() in APPROVAL_REQUIRED
