# Innodata AI Hackathon — Automated Coding Task Factory (`pallets/click`)

An automated, reusable task-generation and verification factory for **Track 1: Coding Task Factory** of the Innodata AI Hackathon. Given a pinned baseline commit of [`pallets/click`](https://github.com/pallets/click) (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), the pipeline analyzes Python source modules via AST, synthesizes realistic new feature-development tasks with reference patches and `pytest` suites, self-heals them in isolated Git worktrees, packages them in **Harbor v0.25.0 (`schema_version = "1.4"`)** format, and verifies every package inside Docker (`nop = 0.0`, `oracle = 1.0`) plus automated mutation testing.

## Validation Matrix (5/5 Verified Harbor v0.25.0 Packages)

| Task ID | Edited Module | New Feature Summary | `fail_to_pass` | `pass_to_pass` | Harbor `nop` | Harbor `oracle` | Mutants Killed | Status |
|---|---|---|---:|---:|---:|---:|---:|---|
| `click-feature-01-types` | `src/click/types.py` | Regex-validating `ParamType` | 5 | 116 | `0.0` | `1.0` | `1/1` (100%) | **PASS** |
| `click-feature-02-testing` | `src/click/testing.py` | `assert_output_contains` helper on `Result` | 4 | 45 | `0.0` | `1.0` | `2/2` (100%) | **PASS** |
| `click-feature-03-formatting` | `src/click/formatting.py` | Optional heading underlines in `HelpFormatter` | 3 | 37 | `0.0` | `1.0` | `2/2` (100%) | **PASS** |
| `click-feature-04-decorators` | `src/click/decorators.py` | Option preset registry & decorator | 5 | 785 | `0.0` | `1.0` | `2/3` (67%) | **PASS** |
| `click-feature-05-shell-completion` | `src/click/utils.py` | `click.utils.ensure_dir` directory utility | 4 | 58 | `0.0` | `1.0` | `3/3` (100%) | **PASS** |
| **Total** | **5 distinct modules** | **5 distinct behavioral features** | **21** | **1,041** | **5/5 = `0.0`** | **5/5 = `1.0`** | **10/11 (90.9%)** | **5/5 PASS** |

## Repository Layout

```text
.
├── factory.py                 # Main CLI to generate, package, and validate fresh tasks
├── validate_all.py            # Re-runs Harbor NOP/Oracle + mutation checks on all 5 packages
├── src/
│   ├── repo_analyzer.py       # AST scanner mapping Click subsystems & regression test suites
│   ├── llm_client.py          # OpenAI-compatible client (Groq / OpenRouter / Gemini) with retries
│   ├── task_generator.py      # Isolated git-worktree synthesis, strict NOP split & self-healing loop
│   ├── harbor_packager.py     # Emits Harbor v0.25.0 (schema_version 1.4) packages with LF endings
│   └── validator.py           # Runs Harbor NOP/Oracle Docker trials + patch mutation testing
├── outputs/tasks/             # 5 verified Harbor v0.25.0 task packages
├── validation_evidence/       # Per-task JSON logs, all_reports.json, and SUMMARY.md
├── TECHNICAL_REPORT.md        # Architecture, assumptions, declared models, and failure-case audit
├── requirements.txt
└── .env.example
```

## Quickstart (Setup & Reproducibility)

### Prerequisites
- Linux / WSL2 Ubuntu with **Docker** running
- Python 3.11+ and `git`

### 1. Install Dependencies & Clone Baseline Commit
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

git clone https://github.com/pallets/click.git repos/click
git -C repos/click checkout cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
```

### 2. Re-Validate All 5 Packaged Tasks (No API Key Required)
```bash
python3 validate_all.py
```

### 3. Generate Fresh Tasks from Scratch (Requires Free LLM API Key)
```bash
cp .env.example .env
# Add your free Groq or OpenRouter API key to .env
python3 factory.py --count 5 --subsystems types testing formatting decorators shell_completion
```

## Documentation
- Full design decisions, declared tools/models, task variation strategy, and failure-case audit: see `TECHNICAL_REPORT.md`.
- Raw Harbor & mutation validation logs: see `validation_evidence/SUMMARY.md` and `validation_evidence/*_validation.json`.
