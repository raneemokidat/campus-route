"""Prometheus metrics for the agent, served on GET /metrics.

Prometheus scrapes them, the SLO alert rules in monitoring/alerts.yml use them,
and the Grafana dashboard draws them (golden signals, tokens and drift).

Golden signals:
    traffic    agent_requests_total
    errors     agent_requests_total{status="error"}
    latency    agent_request_latency_seconds  (histogram, the SLO is on this one)
    saturation agent_in_flight_requests
Plus:
    tokens     agent_llm_tokens_total{kind="prompt"|"completion"}   (cost)
    drift      agent_department_total{department=...}, agent_confidence
    safety     agent_guardrail_blocks_total{reason=...}, agent_pii_redactions_total{type=...}
"""

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, generate_latest
from prometheus_client.exposition import CONTENT_TYPE_LATEST

# a 3B model on a laptop CPU needs a few seconds, so the buckets go up to 60 s.
# 15 s must be a bucket because the SLO threshold is 15 s.
LATENCY_BUCKETS = (0.5, 1, 2, 3, 5, 8, 10, 15, 20, 30, 60)
CONFIDENCE_BUCKETS = (0.2, 0.35, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0)

CONTENT_TYPE = CONTENT_TYPE_LATEST


class AgentMetrics:
    """All metrics in their own registry, so every test can start from zero."""

    def __init__(self, registry: CollectorRegistry | None = None):
        self.registry = registry or CollectorRegistry()
        r = self.registry
        self.requests = Counter(
            "agent_requests", "Chat requests by result", ["status"], registry=r
        )  # status: ok, blocked, degraded, error
        self.latency = Histogram(
            "agent_request_latency_seconds", "Time to answer /chat", buckets=LATENCY_BUCKETS, registry=r
        )
        self.in_flight = Gauge("agent_in_flight_requests", "Chat requests being answered now", registry=r)
        self.tokens = Counter("agent_llm_tokens", "LLM tokens used", ["kind"], registry=r)
        self.tool_calls = Counter("agent_tool_calls", "route_message tool calls", ["forced"], registry=r)
        self.departments = Counter(
            "agent_department", "Answers per department (drift)", ["department"], registry=r
        )
        self.confidence = Histogram(
            "agent_confidence", "Router confidence (drift)", buckets=CONFIDENCE_BUCKETS, registry=r
        )
        self.blocks = Counter(
            "agent_guardrail_blocks", "Messages blocked by a guardrail", ["reason"], registry=r
        )
        self.pii = Counter("agent_pii_redactions", "PII found and removed", ["type"], registry=r)

    def record(self, result, seconds: float) -> None:
        """Update the metrics after one successful /chat call."""
        self.latency.observe(seconds)
        if result.blocked:
            self.requests.labels(status="blocked").inc()
            self.blocks.labels(reason=result.reason).inc()
            return

        status = "degraded" if result.reason == "llm_unavailable" else "ok"
        self.requests.labels(status=status).inc()
        self.tokens.labels(kind="prompt").inc(result.prompt_tokens)
        self.tokens.labels(kind="completion").inc(result.completion_tokens)
        for call in result.tool_calls:
            self.tool_calls.labels(forced=str(call["forced"]).lower()).inc()
        for pii_type in result.redacted:
            self.pii.labels(type=pii_type).inc()
        if result.department:
            self.departments.labels(department=result.department).inc()
        if result.confidence is not None:
            self.confidence.observe(result.confidence)

    def record_error(self, seconds: float) -> None:
        self.latency.observe(seconds)
        self.requests.labels(status="error").inc()

    def export(self) -> bytes:
        return generate_latest(self.registry)
