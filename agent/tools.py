"""The tool the agent can call: our Part 1 model, through its POST /predict endpoint."""

from agent.http_client import HTTPError, get_json, post_json


class ToolError(Exception):
    """The Part 1 router could not be reached."""


# The description the LLM reads to decide when to call the tool (Ollama / OpenAI tool format)
ROUTE_TOOL = {
    "type": "function",
    "function": {
        "name": "route_message",
        "description": (
            "Find which university department should handle a student's message "
            "(registration, finance, IT support, student affairs, library or housing). "
            "Always call this before answering."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "the student's message, as written"},
            },
            "required": ["text"],
        },
    },
}


class RouterTool:
    """Calls the Part 1 Campus Route API."""

    name = "route_message"

    def __init__(self, base_url: str, timeout: float = 10.0):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def __call__(self, text: str) -> dict:
        try:
            return post_json(f"{self.base_url}/predict", {"text": text}, self.timeout)
        except HTTPError as err:
            raise ToolError(str(err)) from err

    def is_up(self) -> bool:
        try:
            get_json(f"{self.base_url}/ready", timeout=3)
            return True
        except HTTPError:
            return False
