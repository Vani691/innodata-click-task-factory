# EvalFoundry — Live LLM Benchmark Evaluation (Zero-Leakage)

Models receive **only** `instruction.md` and the baseline source excerpt—never `solution/` or `tests/`.

| Task ID | NOP | `openai/gpt-oss-120b` | `openai/gpt-oss-20b` | Oracle |
|---|---:|---:|---:|---:|
| `click-feature-01-types` | `0.0` | `0.0` | `0.0` | `1.0` |
| `click-feature-02-testing` | `0.0` | `1.0` | `1.0` | `1.0` |
| `click-feature-03-formatting` | `0.0` | `0.0` | `0.0` | `1.0` |
| `click-feature-04-decorators` | `0.0` | `1.0` | `1.0` | `1.0` |
| `click-feature-05-utils` | `0.0` | `1.0` | `1.0` | `1.0` |
| **Mean Reward** | **0.00** | **0.60** | **0.60** | **1.00** |
