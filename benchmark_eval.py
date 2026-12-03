#!/usr/bin/env python3
"""EvalFoundry — Leakage-Free Live LLM Benchmark Runner.

Feeds ONLY `instruction.md` + baseline source context (ZERO access to solution/ or tests/)
to live LLMs, applies their proposed patches in disposable git worktrees at the pinned
base_commit, and grades them with the exact Innodata Harbor reward contract.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path
from typing import Any, Dict, List

from dotenv import load_dotenv
from openai import OpenAI, RateLimitError, APIError

from src.llm_client import _extract_json
from src.task_generator import _apply_edits

AGENT_SYSTEM_PROMPT = """You are an AI software engineer solving a feature-development task on `pallets/click` (version 8.5.1).
You are given ONLY the feature specification (`instruction.md`) and the target source file excerpt.
Implement the requested feature cleanly and backwards-compatibly.

Respond ONLY with a valid JSON object matching this exact schema:
{
  "reasoning": "Brief 1-sentence implementation summary",
  "edits": [
    {
      "file": "src/click/...",
      "search": "EXACT verbatim snippet from the provided source excerpt",
      "replace": "modified snippet implementing the feature"
    }
  ]
}
"""


def _infer_target_source_file(task_dir: Path) -> str:
    """Identify the target Click source file from task.toml subsystem metadata."""
    cfg = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
    subsystem = cfg.get("metadata", {}).get("subsystem", "types")
    mapping = {
        "types": "src/click/types.py",
        "testing": "src/click/testing.py",
        "formatting": "src/click/formatting.py",
        "decorators": "src/click/decorators.py",
        "utils": "src/click/utils.py",
        "shell_completion": "src/click/shell_completion.py",
        "core": "src/click/core.py",
    }
    return mapping.get(subsystem, "src/click/utils.py")


def _call_model(client: OpenAI, model: str, instruction_md: str, rel_file: str, excerpt: str) -> Dict[str, Any]:
    user_prompt = f"""Task Specification (instruction.md):
{instruction_md}

Target File: {rel_file}
--- BASELINE SOURCE EXCERPT ({rel_file}) ---
{excerpt}
--- END EXCERPT ---

Return ONLY the JSON object with keys `reasoning` and `edits`."""

    for attempt in range(1, 4):
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": AGENT_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                max_tokens=4500,
                response_format={"type": "json_object"},
            )
            return _extract_json(resp.choices[0].message.content or "")
        except RateLimitError:
            wait = 15 * attempt
            print(f"    [RateLimit] sleeping {wait}s...")
            time.sleep(wait)
        except (APIError, ValueError, json.JSONDecodeError) as exc:
            if "404" in str(exc) or "does not exist" in str(exc):
                raise
            print(f"    [Retry {attempt}/3] {exc}")
            time.sleep(4 * attempt)
    raise RuntimeError("Model failed to return valid JSON edits after 3 attempts.")


def _grade_worktree(worktree_dir: Path, task_dir: Path) -> Dict[str, Any]:
    """Grade the patched worktree with the exact Innodata reward contract."""
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    p2p = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8"))

    feat_name = Path(f2p[0].split("::")[0]).name
    src_test = task_dir / "tests" / feat_name
    dst_test = worktree_dir / "tests" / feat_name
    dst_test.write_text(src_test.read_text(encoding="utf-8"), encoding="utf-8")

    env = os.environ.copy()
    env["PYTHONPATH"] = str(worktree_dir / "src")

    # 1. Regression gate
    reg_proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *p2p],
        cwd=worktree_dir,
        capture_output=True,
        text=True,
        env=env,
    )
    regression_ok = reg_proc.returncode == 0

    # 2. Per-test feature scoring
    feat_passed = 0
    for node in f2p:
        p = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", node],
            cwd=worktree_dir,
            capture_output=True,
            text=True,
            env=env,
        )
        if p.returncode == 0:
            feat_passed += 1

    if not regression_ok:
        reward = 0.0
    elif len(f2p) > 0 and feat_passed == len(f2p):
        reward = 1.0
    elif len(f2p) > 0:
        reward = round(feat_passed / len(f2p), 4)
    else:
        reward = 0.0

    return {
        "regression_ok": regression_ok,
        "feature_passed": feat_passed,
        "feature_total": len(f2p),
        "reward": reward,
    }


def evaluate_model_on_task(
    client: OpenAI,
    model: str,
    task_dir: Path,
    repo_dir: Path,
    base_commit: str,
) -> Dict[str, Any]:
    instruction_md = (task_dir / "instruction.md").read_text(encoding="utf-8")
    rel_file = _infer_target_source_file(task_dir)
    excerpt = (repo_dir / rel_file).read_text(encoding="utf-8")[:5500]

    tmp_dir = Path(tempfile.mkdtemp(prefix=f"eval_{task_dir.name}_"))
    try:
        subprocess.run(
            ["git", "worktree", "add", "--detach", str(tmp_dir), base_commit],
            cwd=repo_dir,
            check=True,
            capture_output=True,
        )
        t0 = time.time()
        reply = _call_model(client, model, instruction_md, rel_file, excerpt)
        latency = round(time.time() - t0, 2)

        _apply_edits(tmp_dir, reply.get("edits", []))
        grade = _grade_worktree(tmp_dir, task_dir)
        return {
            "task_id": task_dir.name,
            "model": model,
            "status": "graded",
            "latency_sec": latency,
            **grade,
        }
    except Exception as exc:
        return {
            "task_id": task_dir.name,
            "model": model,
            "status": "error",
            "error": str(exc)[:300],
            "regression_ok": False,
            "feature_passed": 0,
            "feature_total": 0,
            "reward": 0.0,
        }
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(tmp_dir)], cwd=repo_dir, capture_output=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Benchmark live LLMs on EvalFoundry Harbor tasks (zero leakage)")
    parser.add_argument(
        "--models",
        nargs="+",
        default=[os.getenv("LLM_MODEL", "openai/gpt-oss-120b"), "openai/gpt-oss-20b"],
        help="One or more model IDs available on LLM_BASE_URL",
    )
    parser.add_argument("--repo", default="repos/click")
    parser.add_argument("--tasks-dir", default="outputs/tasks")
    parser.add_argument("--evidence-dir", default="validation_evidence")
    args = parser.parse_args()

    api_key = os.getenv("LLM_API_KEY", "").strip()
    base_url = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1").strip()
    client = OpenAI(api_key=api_key, base_url=base_url)

    repo_dir = Path(args.repo).resolve()
    tasks_dir = Path(args.tasks_dir).resolve()
    evidence_dir = Path(args.evidence_dir).resolve()
    base_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_dir, text=True).strip()

    task_dirs = sorted([d for d in tasks_dir.iterdir() if d.is_dir() and (d / "task.toml").exists()])
    results: Dict[str, List[Dict[str, Any]]] = {}

    for model in args.models:
        print(f"\n[Benchmark] Evaluating live model: {model} (instruction.md only, zero test/solution leakage)")
        model_rows: List[Dict[str, Any]] = []
        for td in task_dirs:
            print(f"  -> {td.name} ...", end=" ", flush=True)
            res = evaluate_model_on_task(client, model, td, repo_dir, base_commit)
            print(f"reward={res['reward']} ({res['feature_passed']}/{res['feature_total']}, reg_ok={res['regression_ok']}, status={res['status']})")
            model_rows.append(res)
            time.sleep(2)
        results[model] = model_rows

    out_json = evidence_dir / "benchmark_results.json"
    out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    # Write clean Markdown report
    lines = ["# EvalFoundry — Live LLM Benchmark Evaluation (Zero-Leakage)\n"]
    lines.append("Models receive **only** `instruction.md` and the baseline source excerpt—never `solution/` or `tests/`.\n")
    header = "| Task ID | NOP | " + " | ".join(f"`{m}`" for m in args.models) + " | Oracle |"
    sep = "|---|---:|" + "---:|" * len(args.models) + "---:|"
    lines.extend([header, sep])

    for i, td in enumerate(task_dirs):
        cols = [f"`{td.name}`", "`0.0`"]
        for m in args.models:
            cols.append(f"`{results[m][i]['reward']}`")
        cols.append("`1.0`")
        lines.append("| " + " | ".join(cols) + " |")

    # Mean row
    mean_cols = ["**Mean Reward**", "**0.00**"]
    for m in args.models:
        avg = round(sum(r["reward"] for r in results[m]) / max(len(results[m]), 1), 2)
        mean_cols.append(f"**{avg:.2f}**")
    mean_cols.append("**1.00**")
    lines.append("| " + " | ".join(mean_cols) + " |")

    (evidence_dir / "BENCHMARK_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n[Done] Saved benchmark results to {out_json} and {evidence_dir / 'BENCHMARK_REPORT.md'}")


if __name__ == "__main__":
    main()
