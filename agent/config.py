"""Agent settings come from environment variables (same idea as app/config.py),
so the same code runs on a laptop, in CI and on Kubernetes."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentSettings:
    # Ollama server that serves the LLM
    ollama_url: str = "http://localhost:11434"
    # the model choose_model.py picked for our laptops in Lab 6
    llm_model: str = "qwen2.5:3b"
    # the Part 1 Campus Route API (the tool the agent calls)
    router_url: str = "http://localhost:8000"
    # a 3B model on CPU can be slow, so the LLM gets a long timeout
    llm_timeout: float = 120.0
    tool_timeout: float = 10.0
    max_input_chars: int = 1000
    # optional cap on answer length (Ollama num_predict); None = no cap.
    # COST.md: 128 with qwen2.5:1.5b was our measured FinOps optimisation
    llm_num_predict: int | None = None
    # how many LLM <-> tool rounds before we stop (protects against loops)
    max_steps: int = 3


def get_agent_settings() -> AgentSettings:
    return AgentSettings(
        ollama_url=os.getenv("OLLAMA_URL", AgentSettings.ollama_url),
        llm_model=os.getenv("LLM_MODEL", AgentSettings.llm_model),
        router_url=os.getenv("ROUTER_URL", AgentSettings.router_url),
        llm_timeout=float(os.getenv("LLM_TIMEOUT", AgentSettings.llm_timeout)),
        tool_timeout=float(os.getenv("TOOL_TIMEOUT", AgentSettings.tool_timeout)),
        max_input_chars=int(os.getenv("MAX_INPUT_CHARS", AgentSettings.max_input_chars)),
        llm_num_predict=_optional_int(os.getenv("LLM_NUM_PREDICT")),
    )


def _optional_int(value: str | None) -> int | None:
    """Empty or missing env var -> None (no limit)."""
    if value is None or not value.strip():
        return None
    return int(value)
