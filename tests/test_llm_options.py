"""The answer-length limit (LLM_NUM_PREDICT) used for the FinOps optimisation in COST.md."""

import agent.llm as llm_module
from agent.config import get_agent_settings
from agent.llm import OllamaClient


def _sent_payload(monkeypatch, client):
    sent = {}

    def fake_post_json(url, payload, timeout):
        sent.update(payload)
        return {"message": {"content": "ok"}}

    monkeypatch.setattr(llm_module, "post_json", fake_post_json)
    client.chat([{"role": "user", "content": "hi"}])
    return sent


def test_no_limit_by_default(monkeypatch):
    sent = _sent_payload(monkeypatch, OllamaClient("http://x", "qwen2.5:3b"))
    assert sent["options"] == {"temperature": 0}


def test_num_predict_is_sent_when_set(monkeypatch):
    sent = _sent_payload(monkeypatch, OllamaClient("http://x", "qwen2.5:1.5b", num_predict=128))
    assert sent["options"] == {"temperature": 0, "num_predict": 128}


def test_num_predict_comes_from_env(monkeypatch):
    monkeypatch.setenv("LLM_NUM_PREDICT", "128")
    assert get_agent_settings().llm_num_predict == 128
    monkeypatch.setenv("LLM_NUM_PREDICT", "")
    assert get_agent_settings().llm_num_predict is None
