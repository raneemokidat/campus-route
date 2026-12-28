# SLO and alerts for the agent (Part 2)

## The SLO

> **95% of `/chat` requests are answered in under 15 seconds.**

| | |
|---|---|
| Service | Campus Route agent (`agent/main.py`, port 8002) |
| SLI | share of `/chat` requests with latency under 15 s |
| Target | 95% |
| Window | alert on the last 10 minutes; report over 30 days |
| Error budget | 5% of requests may be slower than 15 s (for 1,000 questions a day that is 1,500 slow answers a month) |
| Measured by | `agent_request_latency_seconds` histogram on `GET /metrics`, scraped by Prometheus |

The SLI as PromQL (recording rule `agent:latency_sli:ratio_rate10m` in `monitoring/alerts.yml`):

```promql
sum(rate(agent_request_latency_seconds_bucket{le="15.0"}[10m]))
/
sum(rate(agent_request_latency_seconds_count[10m]))
```

### Why 15 seconds

The LLM (`qwen2.5:3b`) runs on a laptop CPU, and one question needs **two** LLM calls: one to decide to call
the `route_message` tool and one to write the answer. A normal answer takes a few seconds. The first question
after Ollama starts is much slower because the model has to load into memory. 15 s is the longest a student
would wait in a chat window, and it leaves room for the slow first answer without breaking the SLO.
Run `make traffic` to measure p50 / p95 on your own laptop.

### Why latency, not only "is it up"

The agent almost never returns an error: if Ollama is down it still answers with the Part 1 model (degraded mode),
and blocked messages are answered at once. So "up" is not enough. What students feel is **waiting**, so the SLO
is on latency. Errors and degraded mode have their own alerts below.

## Alerts (`monitoring/alerts.yml`)

| Alert | Fires when | Severity | What to do |
|---|---|---|---|
| `AgentLatencySLOBreach` | fewer than 95% of chats under 15 s, for 5 min | page | Check Ollama: is the model loaded (`ollama ps`)? Is the CPU busy? Look at the traces for the slow step. A smaller model or a shorter prompt fixes it (see COST.md). |
| `AgentHighErrorRate` | more than 5% of chats fail (503), for 5 min | page | The Part 1 router is down: `curl localhost:8000/ready`, then `make run`. |
| `AgentLLMDegraded` | the agent used template answers, for 2 min | warning | Ollama is down: `ollama list`, then `ollama serve`. |
| `AgentDown` | Prometheus cannot scrape `/metrics`, for 1 min | page | The agent is not running: `make agent`. |

The `for:` time stops one slow answer from waking anybody up: the problem must last.

## Run it

```bash
make run              # Part 1 API on :8000
make agent            # agent on :8002 (needs Ollama)
make monitoring-up    # Prometheus on :9090 with the alert rules
make traffic          # send 20+ real questions, prints p50 / p95
```

- Metrics: http://localhost:8002/metrics
- Alert rules and their state: http://localhost:9090/alerts
- SLI right now: query `agent:latency_sli:ratio_rate10m` at http://localhost:9090

To see an alert fire: stop the agent (Ctrl+C in its terminal). After about a minute `AgentDown` turns red
(firing) on the alerts page. Start it again with `make agent` and the alert clears.

## Tests

`monitoring/alerts_test.yml` feeds fake metrics to the rules with `promtool` and checks that each alert
fires when it should and stays quiet when it should not (slow LLM, healthy traffic, router down, agent down):

```bash
make alerts-test      # SUCCESS
```

`tests/test_agent_metrics.py` checks that every `/chat` result updates the right metrics.

## Metrics the agent exports

| Metric | Type | Used for |
|---|---|---|
| `agent_requests_total{status}` | counter | traffic and errors (`ok`, `blocked`, `degraded`, `error`) |
| `agent_request_latency_seconds` | histogram | latency and the SLO |
| `agent_in_flight_requests` | gauge | saturation |
| `agent_llm_tokens_total{kind}` | counter | tokens and cost (`prompt`, `completion`) |
| `agent_tool_calls_total{forced}` | counter | how often the LLM called the tool itself |
| `agent_department_total{department}` | counter | drift: is the mix of departments changing? |
| `agent_confidence` | histogram | drift: is the router getting less sure? |
| `agent_guardrail_blocks_total{reason}` | counter | prompt injection and too-long messages |
| `agent_pii_redactions_total{type}` | counter | how much personal data was removed |

The Grafana dashboard uses these same metrics, with Prometheus as its data source.
