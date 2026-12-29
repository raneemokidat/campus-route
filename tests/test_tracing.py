from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from agent.agent import CampusAgent
from agent.llm import LLMError

FINANCE = {
    "department": "finance",
    "department_name": "Financial Department",
    "confidence": 0.88,
    "needs_review": False,
}


def tool_reply(text):
    return {
        "message": {
            "role": "assistant",
            "tool_calls": [{"function": {"name": "route_message", "arguments": {"text": text}}}],
        },
        "prompt_eval_count": 12,
        "eval_count": 3,
    }


def answer_reply(text):
    return {"message": {"role": "assistant", "content": text}, "prompt_eval_count": 18, "eval_count": 5}


class FakeLLM:
    model = "fake-model"

    def __init__(self, replies):
        self.replies = list(replies)

    def chat(self, messages, tools=None):
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


class FakeRouter:
    def __call__(self, text):
        self.last_text = text
        return FINANCE


def traced_agent(replies):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    agent = CampusAgent(FakeLLM(replies), FakeRouter(), tracer=provider.get_tracer("test-agent"))
    return agent, exporter


def test_agent_records_llm_tool_and_guardrail_spans_without_message_text():
    private_email = "student@example.edu"
    agent, exporter = traced_agent(
        [tool_reply("I paid the fees"), answer_reply("Please contact the Financial Department.")]
    )

    result = agent.run(f"I paid the fees, contact me at {private_email}")

    spans = exporter.get_finished_spans()
    names = {span.name for span in spans}
    assert result.department == "finance"
    assert {
        "agent.run",
        "agent.guardrail.input",
        "agent.llm.chat",
        "agent.tool.route_message",
        "agent.guardrail.output",
    }.issubset(names)
    trace_data = repr([(span.name, span.attributes, span.events) for span in spans])
    assert private_email not in trace_data
    input_guard = next(span for span in spans if span.name == "agent.guardrail.input")
    assert input_guard.attributes["guardrail.redactions"] == ("EMAIL",)
    llm_spans = [span for span in spans if span.name == "agent.llm.chat"]
    assert [span.attributes["llm.tokens.prompt"] for span in llm_spans] == [12, 18]


def test_failed_llm_call_is_marked_as_an_error_span():
    agent, exporter = traced_agent([LLMError("offline")])

    result = agent.run("I need help with tuition fees")

    assert result.reason == "llm_unavailable"
    llm_span = next(span for span in exporter.get_finished_spans() if span.name == "agent.llm.chat")
    assert llm_span.status.status_code.name == "ERROR"
