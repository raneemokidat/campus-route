"""Request / response models for the agent API."""

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    # hard limit for the HTTP body; the friendly 1000-character limit is checked by the guardrails
    message: str = Field(..., max_length=5000, examples=["دفعت الرسوم بس لسا مش قادر اسجل مواد، شو اعمل؟"])


class ToolCall(BaseModel):
    name: str | None
    forced: bool
    result: dict


class ChatResponse(BaseModel):
    answer: str
    department: str | None
    confidence: float | None
    needs_review: bool
    blocked: bool
    reason: str | None
    redacted: list[str]
    tool_calls: list[ToolCall]
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    llm_model: str


class AgentHealth(BaseModel):
    status: str
    llm_up: bool | None = None
    router_up: bool | None = None
