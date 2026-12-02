# Technical Report — Automated Coding Task Factory (`pallets/click`)

## 1. System Architecture & Design Decisions

The factory (`factory.py`) separates **codebase analysis**, **task synthesis**, **local self-healing**, **Harbor packaging**, and **containerized validation** into five decoupled modules under `src/`:

1. **AST-Driven Subsystem Analysis (`src/repo_analyzer.py`)**: Parses target Python modules using `ast.parse()` to extract public classes, method signatures, functions, and bounded source excerpts paired with their corresponding upstream `pytest` regression suites.
2. **Search/Replace Synthesis & Canonical Diff Generation (`src/task_generator.py`)**: Rather than asking an LLM to emit brittle line-numbered unified diffs directly, the pipeline prompts for exact verbatim `search`/`replace` snippets, applies them inside a disposable `git worktree` checked out at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, and exports a mathematically valid patch via `git diff src/`.
3. **Self-Healing & Strict Per-Test NOP Filtering (`src/task_generator.py`)**: Every candidate task runs up to 3 automated repair rounds in the isolated worktree. After verifying that all new feature tests pass on the patched tree, the pipeline temporarily reverts `src/` and executes each new test individually—retaining only genuine `fail_to_pass` tests that fail on the unmodified baseline so Harbor `nop` strictly scores `0.0`.
4. **Harbor v0.25.0 Packaging (`src/harbor_packager.py`)**: Emits `schema_version = "1.4"` task packages with `environment_mode = "shared"`, pinned `base_commit` metadata, Unix `LF` line endings on all scripts, SWE-bench-style `tests/fail_to_pass.json` and `tests/pass_to_pass.json`, and a deterministic `tests/grade.py` implementing the exact Innodata reward contract (regression gate = `0.0` on any regression failure; `1.0` when all feature tests pass; fractional share otherwise).
5. **Containerized Harbor Validation & Mutation Testing (`src/validator.py`)**: Executes `harbor run` for both `nop` and `oracle` inside Docker, then mutates added lines in `solution/solution.patch` (inverting conditionals, flipping boolean/comparison operators, removing raises, nullifying returns) in disposable worktrees to prove the generated feature tests catch broken implementations.

## 2. Declared Tools, Models & Zero-Cost Execution

Per hackathon disclosure rules, all models and tools used by the pipeline are declared below:
- **Target Repository**: `pallets/click` release `8.5.1` (`base_commit`: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause).
- **LLM Inference**: `openai/gpt-oss-120b` accessed via the Groq OpenAI-compatible API free tier (`https://api.groq.com/openai/v1`), configured via `.env` so any OpenAI-compatible provider (Groq, OpenRouter, Gemini, or organizer credits) can be swapped with zero code changes.
- **Evaluation & Sandboxing**: Harbor CLI `0.25.0`, Docker Engine (WSL2 Ubuntu), Python 3.12 (`python:3.12-slim` task images), `pytest`, and Git worktrees.
- **Total Execution Cost**: ₹0 (100% open-source tooling + free-tier API).

## 3. Task Variation Strategy

To guarantee substantive behavioral variation (rather than cosmetic rewording), each task targets a distinct Click subsystem and developer workflow:
1. `click-feature-01-types` (`src/click/types.py`): Parameter validation & conversion lifecycle (regex-validating `ParamType`).
2. `click-feature-02-testing` (`src/click/testing.py`): CLI test harness ergonomics (`assert_output_contains` on `Result`).
3. `click-feature-03-formatting` (`src/click/formatting.py`): Help-page layout & rendering (`HelpFormatter` section heading underlines).
4. `click-feature-04-decorators` (`src/click/decorators.py`): Composable command metadata & option preset registry/decorator.
5. `click-feature-05-shell-completion` (`src/click/utils.py`): Filesystem helper utility (`click.utils.ensure_dir` with empty-path validation).

## 4. Observed Failure Cases & Documented Fixes

During iterative development, four concrete failure modes were caught by the validation harness and resolved systematically:

1. **Top-Level Import Collection Crash on Baseline (`nop`)**: Early generated tests referenced newly added symbols (e.g., `click.Regex`) at module import time, causing `pytest --collect-only` to fail before enumerating test node IDs. *Fix*: Updated the system prompt to define `@click.command()` and new symbol references inside each `def test_*()` function and shifted node collection to the post-patch phase.
2. **Partial-Credit Leak on Baseline (`NOP = 0.25`)**: `click-feature-03-formatting` initially scored `0.25` on `nop` because 1 of its 4 feature tests checked backwards-compatible default behavior that already passed on unmodified Click. *Fix*: Added per-test baseline verification in `src/task_generator.py` so only tests failing on unmodified baseline enter `fail_to_pass.json`, reducing `NOP` strictly to `0.0`.
3. **Large-File Excerpt Drift (`src/click/core.py`) & Token Caps**: `src/click/core.py` exceeds 3,000 lines; sending a 12,000-character excerpt triggered Groq's 8,000 TPM limit and caused out-of-window search-snippet hallucinations. *Fix*: Bounded source excerpts to 5,500 characters, enabled strict `response_format={"type": "json_object"}`, preserved the excerpt in repair prompts, and swapped the oversized `core` target to `src/click/testing.py`.
4. **Transparent Note on Task 05 Target Shift & Mutation Discovery**: During self-healing Attempt 3 on `click-feature-05-shell-completion`, the model converged on a clean, verified feature in `src/click/utils.py` (`ensure_dir`) rather than `shell_completion.py`. Because it represents a genuinely distinct 5th Click module passing all 4 feature tests and 58 regression tests, it was retained and documented transparently. Additionally, `src/validator.py` was updated to resolve the feature test filename directly from `tests/fail_to_pass.json` rather than assuming a `test_feature_*.py` glob, raising Task 05's mutation evidence from `0/0` to `3/3` (100%).

## 5. Core Assumptions & Limitations
- Generated tasks assume deterministic, offline Python execution inside `python:3.12-slim` with no external network calls or credentials.
- Mutation testing currently targets line-level operator/condition/return mutations on added patch lines (achieving 10/11 = 90.9% kill rate across the 5 packages); full AST-level mutant generation across multi-file patches is a natural next extension.
