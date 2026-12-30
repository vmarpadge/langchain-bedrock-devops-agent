"""DevOps agent: LangChain + Amazon Bedrock, with an offline mock mode.

Flow: classify the question -> call read-only tools -> summarise.
With AWS credentials + `langchain-aws` installed, the summary is
written by a Bedrock model. Without them, a deterministic mock
summariser is used so demos and tests work anywhere.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field

from .tools import (
    check_service_health,
    estimate_monthly_cost,
    get_recent_logs,
    suggest_runbook,
)

SERVICES = ("api", "worker", "web", "db")
DEFAULT_MODEL_ID = os.getenv(
    "BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
DEFAULT_REGION = os.getenv("AWS_REGION", "us-east-1")


@dataclass
class AgentResult:
    question: str
    intent: str
    evidence: list[str] = field(default_factory=list)
    answer: str = ""
    used_bedrock: bool = False


def detect_service(question: str) -> str:
    q = question.lower()
    for service in SERVICES:
        if re.search(rf"\b{service}\b", q):
            return service
    return "api"


def classify_intent(question: str) -> str:
    q = question.lower()
    if any(w in q for w in ("cost", "price", "bill", "spend", "$")):
        return "cost"
    if any(w in q for w in ("log", "error", "exception", "trace")):
        return "logs"
    if any(w in q for w in ("runbook", "fix", "what should i do", "remediat")):
        return "runbook"
    return "health"


def gather_evidence(question: str) -> tuple[str, list[str]]:
    """Run the read-only tools for this question. Returns (intent, evidence)."""
    intent = classify_intent(question)
    service = detect_service(question)
    evidence: list[str] = []

    if intent == "cost":
        match = re.search(r"(\d+)\s*(?:instance|server|node|replica)", question.lower())
        instances = int(match.group(1)) if match else 3
        cost = estimate_monthly_cost(instances)
        evidence.append(
            f"{instances} instances running 24x7 at $0.05/hr "
            f"≈ ${cost:,.2f}/month (sample rate).")
        return intent, evidence

    health = check_service_health(service)
    evidence.append(
        f"{health.service}: status={health.status}, cpu={health.cpu_percent}%, "
        f"memory={health.memory_percent}%, error_rate={health.error_rate_percent}%, "
        f"p95={health.p95_latency_ms}ms")

    if intent in ("logs", "health", "runbook"):
        evidence.extend(f"log: {line}" for line in get_recent_logs(service, limit=3))

    if intent == "runbook" or health.status != "healthy":
        symptom = "high_error_rate" if health.error_rate_percent > 1 else "high_cpu"
        evidence.extend(f"runbook: {step}" for step in suggest_runbook(symptom))

    return intent, evidence


def mock_summarise(question: str, evidence: list[str]) -> str:
    lines = "\n".join(f"- {item}" for item in evidence)
    return (f"[mock mode — no Bedrock call]\n"
            f"Investigation for: {question}\n{lines}\n"
            f"Recommendation: follow the runbook steps above; "
            f"any restart/scale/rollback needs human approval.")


def bedrock_summarise(question: str, evidence: list[str],
                      model_id: str = DEFAULT_MODEL_ID,
                      region: str = DEFAULT_REGION) -> str:
    """Summarise evidence with LangChain + Amazon Bedrock.

    Requires: pip install langchain-aws, AWS credentials with
    bedrock:InvokeModel, and model access enabled in the region.
    """
    from langchain_aws import ChatBedrockConverse  # imported lazily

    llm = ChatBedrockConverse(model=model_id, region_name=region, temperature=0)
    prompt = (
        "You are a DevOps assistant. Using ONLY the evidence below, "
        "explain what is happening and the safest next step. "
        "Never recommend a destructive action without human approval.\n\n"
        f"Question: {question}\nEvidence:\n" + "\n".join(evidence))
    return str(llm.invoke(prompt).content)


def ask(question: str, use_bedrock: bool = False) -> AgentResult:
    if not question.strip():
        raise ValueError("question must not be empty")
    intent, evidence = gather_evidence(question)
    if use_bedrock:
        answer = bedrock_summarise(question, evidence)
    else:
        answer = mock_summarise(question, evidence)
    return AgentResult(question=question, intent=intent, evidence=evidence,
                       answer=answer, used_bedrock=use_bedrock)


def build_langchain_agent():
    """Optional: a real LangChain tool-calling agent on Bedrock.

    Shows how the same read-only tools plug into LangChain's agent
    runtime. Requires langchain + langchain-aws + AWS credentials.
    """
    from langchain.agents import create_agent
    from langchain.tools import tool
    from langchain_aws import ChatBedrockConverse

    @tool
    def service_health(service: str) -> str:
        """Get health metrics for a service (api, worker, web, db)."""
        h = check_service_health(service)
        return (f"{h.service} status={h.status} cpu={h.cpu_percent}% "
                f"error_rate={h.error_rate_percent}% p95={h.p95_latency_ms}ms")

    @tool
    def recent_logs(service: str) -> str:
        """Get recent log lines for a service."""
        return "\n".join(get_recent_logs(service))

    @tool
    def monthly_cost(instances: int) -> str:
        """Estimate monthly compute cost for N instances."""
        return f"${estimate_monthly_cost(instances):,.2f}/month (sample rate)"

    llm = ChatBedrockConverse(model=DEFAULT_MODEL_ID,
                              region_name=DEFAULT_REGION, temperature=0)
    return create_agent(
        llm, tools=[service_health, recent_logs, monthly_cost],
        system_prompt=("You are a read-only DevOps assistant. Investigate "
                       "with tools, cite evidence, and never perform or "
                       "approve destructive actions."))
