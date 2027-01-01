"""Campus Route Agent API (Part 2).

Endpoints:
    GET  /health  liveness  -> is the process alive?
    GET  /ready   readiness -> can we reach the LLM (Ollama) and the Part 1 router?
    POST /chat    ask the agent a question
    GET  /metrics Prometheus metrics (golden signals, tokens, drift) for the SLO alerts and Grafana

Run locally (Part 1 API on port 8000 and Ollama on 11434 must be running):
    uvicorn agent.main:app --port 8002
"""

import logging
import time
from dataclasses import asdict

from fastapi import FastAPI, HTTPException, Response

from agent.agent import CampusAgent
from agent.config import AgentSettings, get_agent_settings
from agent.llm import OllamaClient
from agent.metrics import CONTENT_TYPE, AgentMetrics
from agent.schemas import AgentHealth, ChatRequest, ChatResponse
from agent.tools import RouterTool, ToolError
from agent.tracing import configure_tracing

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("campus_agent")


def create_app(
    settings: AgentSettings | None = None,
    agent: CampusAgent | None = None,
    metrics: AgentMetrics | None = None,
) -> FastAPI:
    configure_tracing()
    settings = settings or get_agent_settings()
    metrics = metrics or AgentMetrics()
    if agent is None:
        llm = OllamaClient(
            settings.ollama_url, settings.llm_model, settings.llm_timeout, settings.llm_num_predict
        )
        router_tool = RouterTool(settings.router_url, settings.tool_timeout)
        agent = CampusAgent(llm, router_tool, settings.max_steps, settings.max_input_chars)

    app = FastAPI(
        title="Campus Route Agent",
        description="An LLM assistant that uses the Campus Route model as a tool.",
        version="2.0.0",
    )
    app.state.agent = agent
    app.state.metrics = metrics

    @app.get("/health", response_model=AgentHealth, response_model_exclude_none=True)
    def health():
        return AgentHealth(status="ok")

    @app.get("/ready", response_model=AgentHealth)
    def ready():
        llm_up = agent.llm.is_up()
        router_up = agent.router_tool.is_up()
        if not (llm_up and router_up):
            raise HTTPException(status_code=503, detail={"llm_up": llm_up, "router_up": router_up})
        return AgentHealth(status="ready", llm_up=True, router_up=True)

    @app.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest):
        start = time.perf_counter()
        metrics.in_flight.inc()
        try:
            result = agent.run(request.message)
        except ToolError as err:
            metrics.record_error(time.perf_counter() - start)
            logger.error("router tool failed: %s", err)
            raise HTTPException(status_code=503, detail="Router service is not available") from err
        finally:
            metrics.in_flight.dec()
        seconds = time.perf_counter() - start
        metrics.record(result, seconds)
        latency_ms = round(seconds * 1000, 1)

        # like Part 1: log the decision, never the message text (privacy)
        logger.info(
            "chat department=%s blocked=%s reason=%s redacted=%s tools=%d tokens=%d+%d latency_ms=%.0f",
            result.department,
            result.blocked,
            result.reason,
            result.redacted,
            len(result.tool_calls),
            result.prompt_tokens,
            result.completion_tokens,
            latency_ms,
        )
        return ChatResponse(**asdict(result), latency_ms=latency_ms, llm_model=settings.llm_model)

    @app.get("/metrics")
    def prometheus_metrics():
        return Response(content=metrics.export(), media_type=CONTENT_TYPE)

    return app


app = create_app()
