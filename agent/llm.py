"""Client for the LLM served by Ollama (POST /api/chat).

Docs: https://github.com/ollama/ollama/blob/main/docs/api.md#chat-request-with-tools
"""

from agent.http_client import HTTPError, get_json, post_json


class LLMError(Exception):
    """The LLM server is down or too slow."""


class OllamaClient:
    def __init__(self, base_url: str, model: str, timeout: float = 120.0, num_predict: int | None = None):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.num_predict = num_predict

    def chat(self, messages: list[dict], tools: list[dict] | None = None) -> dict:
        """Send the conversation and return Ollama's reply.

        The reply has reply["message"] (content and maybe tool_calls) and token counts in
        reply["prompt_eval_count"] / reply["eval_count"].
        """
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            # temperature 0 -> the same question gives the same answer (needed for the golden-set eval)
            "options": {"temperature": 0},
        }
        if self.num_predict is not None:
            # shorter answers -> faster and fewer tokens (see COST.md)
            payload["options"]["num_predict"] = self.num_predict
        if tools:
            payload["tools"] = tools
        try:
            return post_json(f"{self.base_url}/api/chat", payload, self.timeout)
        except HTTPError as err:
            raise LLMError(str(err)) from err

    def is_up(self) -> bool:
        try:
            get_json(f"{self.base_url}/api/tags", timeout=3)
            return True
        except HTTPError:
            return False
