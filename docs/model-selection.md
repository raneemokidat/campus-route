# Part 2 model-selection memo

**Decision:** keep `qwen2.5:3b` as the current local demo default. Benchmark `qwen2.5:7b` as the next candidate before switching. This is a resource-first decision for the laptop/CPU demo, not a claim that the 3B model has better answer quality.

## Candidates and evidence

| Criterion | `qwen2.5:3b` (current) | `qwen2.5:7b` (candidate) |
|---|---|---|
| Quality for this agent | Existing default; the repository has no measured LLM answer/tool-call score yet. It is small enough for the current local setup. | Larger parameter count may improve instruction following and tool-call reliability, but that is a hypothesis for this task until the local golden set is run against it. |
| Arabic | Qwen2.5 model cards state multilingual support that includes Arabic. Jordanian dialect and the quality of short student-service replies have not been measured here. | Same stated Arabic language coverage. The larger size is not proof of better Jordanian-dialect answers; compare it with the same prompt and cases. |
| Download footprint | Ollama lists about **1.9 GB** for the `3b` tag. | Ollama lists about **4.7 GB** for the `7b` tag. |
| CPU latency | Expected to be lower than 7B on the same CPU because fewer parameters are evaluated. No apples-to-apples latency measurement was available in this environment. | Expected to be slower and use more RAM on the same CPU. No measured tokens/second or p95 result is claimed. |
| Inference cost | Local Ollama has no per-token API charge; cost is the host's compute, electricity and storage. | Same local cost model, with a larger download and higher compute/RAM demand. |
| License | Ollama identifies the 3B model as using the **Qwen Research License**; check its terms for the intended use. | Model card identifies the 7B model as **Apache 2.0**. |
| Data residency | With Ollama on the local laptop/cluster and no remote inference provider, prompts stay in that environment. Tracing in this project records safe metadata only; a configured OTLP collector receives those spans. | Same when served locally. A remote endpoint or collector changes the data boundary and should be explicitly reviewed. |

Ollama's catalog lists the model sizes and the 3B/72B license exception. The upstream model cards list Arabic among supported languages; the 7B card specifies Apache 2.0. [Ollama Qwen2.5 catalog](https://ollama.com/library/qwen2.5), [Qwen2.5 3B model card](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct), [Qwen2.5 7B model card](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct).

## How to make the switch decision

The Part 2 CI golden set currently checks the **Part 1 department router**; it does not call Ollama, so it does not establish which LLM writes the better answer. Before changing the default, run both Ollama tags on the same hardware, prompt and held-out examples, and record:

1. Correct `route_message` tool-call rate and department agreement.
2. Human-rated Arabic and English answer quality (including Jordanian dialect).
3. Warm p50/p95 response latency and tokens/second, with model-load time recorded separately.
4. Peak RAM, model download size and measured electricity/cost assumptions.
5. Exact model tag/digest, Ollama version, prompt, decoding options and license text reviewed.

Keep the current `qwen2.5:3b` until that comparison shows a meaningful quality gain from 7B that fits the demo's CPU latency and memory budget. Do not present the 24-case router golden-set score as an LLM benchmark.

## Reproducibility notes

- Both models are served through the existing Ollama API; set `LLM_MODEL=qwen2.5:3b` or `LLM_MODEL=qwen2.5:7b`.
- The agent uses temperature 0 for repeatable calls, but hardware/runtime changes can still affect latency.
- The current machine did not run both model variants, so no comparative latency, answer-quality or cost numbers are reported here.
