"""Automated feature-task generator with isolated git-worktree self-healing verification."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List

from src.llm_client import LLMClient
from src.repo_analyzer import SubsystemProfile


@dataclass
class GeneratedTask:
    """Verified candidate task ready for Harbor v0.25.0 packaging."""

    task_id: str
    title: str
    subsystem: str
    description: str
    instruction_md: str
    solution_patch: str
    test_file_name: str
    test_code: str
    fail_to_pass: List[str]
    pass_to_pass: List[str]
    attempts_used: int
    local_verification_log: str


SYSTEM_PROMPT = """You are a senior software benchmark architect building realistic, self-contained feature-development evaluation tasks for the `pallets/click` Python library (version 8.5.1).

Rules you MUST obey:
1. Design a brand-new, realistic feature (NOT a bug fix, NOT already present in Click 8.5.1).
2. Keep edits clean, idiomatic, backwards-compatible, and scoped to the provided source file inside `src/click/`. Prefer extending existing public Click classes/methods already exported by `click` (or import new classes from `click.<module>` in tests rather than assuming `click.__init__` exports them).
3. Never require external network access, new third-party dependencies, or OS-specific hacks.
4. Provide EXACT `search` and `replace` text blocks copied verbatim from the provided source code so patches apply cleanly without line-number drift.
5. Write 4 to 6 thorough, deterministic `pytest` unit tests in `test_code` covering normal behavior, edge cases, and error handling. Define all `@click.command()` functions and references to newly added classes/parameters INSIDE each `def test_...():` function (never at module top-level) so `pytest` collects every test cleanly even on the unmodified baseline repository.
6. `instruction_md` must clearly specify public APIs, module import paths, parameter names, default values, return values, and error types so an independent coding agent can implement the exact expected behavior WITHOUT seeing the solution or tests. Never mention internal test filenames in `instruction_md`.
7. `test_file_name` must be a bare filename only (e.g., `test_feature_types.py`) with NO directory prefix.
8. Respond ONLY with a valid JSON object matching the exact schema requested.
"""


def _build_initial_prompt(profile: SubsystemProfile, task_slug: str, existing_titles: List[str]) -> str:
    avoid_block = ""
    if existing_titles:
        avoid_block = (
            "\nAlready generated tasks in this batch (you MUST create something substantively different):\n"
            + "\n".join(f"- {t}" for t in existing_titles)
            + "\n"
        )

    return f"""Target Repository: pallets/click (Python 3.12+, pytest)
Target Subsystem: {profile.key} ({profile.source_file})
Task Slug: {task_slug}
Guidance: {profile.focus_prompt}
{avoid_block}
Public classes in {profile.source_file}: {', '.join(profile.classes[:12])}
Public functions in {profile.source_file}: {', '.join(profile.functions[:12])}

--- SOURCE EXCERPT ({profile.source_file}) ---
{profile.source_excerpt}
--- END SOURCE EXCERPT ---

Return a SINGLE JSON object with these exact keys:
{{
  "title": "Short feature title (5-10 words)",
  "description": "One-sentence summary for task.toml",
  "instruction_md": "Full Markdown specification for the coding agent (Goal, Requirements, API contract, Edge Cases, Constraints).",
  "edits": [
    {{
      "file": "{profile.source_file}",
      "search": "exact verbatim multi-line snippet from the source file",
      "replace": "modified snippet implementing the new feature"
    }}
  ],
  "test_file_name": "test_feature_{profile.key}.py",
  "test_code": "Complete standalone pytest file testing the new feature (4-6 test_ functions, no top-level references to new symbols)."
}}
"""


def _build_repair_prompt(previous_json: Dict[str, Any], error_report: str, profile: SubsystemProfile) -> str:
    return f"""Your previous generated task failed automated verification in an isolated git worktree.

Verification failure details:
{error_report}

Fix the edits, tests, or instruction_md so that:
1. Every `search` block matches the baseline file verbatim.
2. All `@click.command()` definitions and references to newly added classes/parameters are INSIDE each `def test_...():` function (not at module top-level).
3. On the UNMODIFIED baseline repo, the new feature tests FAIL (fail_to_pass).
4. On the PATCHED repo, ALL new feature tests PASS AND ALL existing Click regression tests PASS.
5. `test_file_name` is a bare filename like `test_feature_types.py` (no `tests/` prefix).

Return the COMPLETE corrected JSON object with these EXACT keys:
{{
  "title": "...",
  "description": "...",
  "instruction_md": "...",
  "edits": [{{"file": "{profile.source_file}", "search": "EXACT verbatim snippet from excerpt below", "replace": "modified snippet"}}],
  "test_file_name": "test_feature_{profile.key}.py",
  "test_code": "..."
}}

--- SOURCE EXCERPT ({profile.source_file}) ---
{profile.source_excerpt[:3500]}
--- END SOURCE EXCERPT ---
Previous title: {previous_json.get('title', '')}
"""


def _apply_edits(worktree_dir: Path, edits: List[Dict[str, str]]) -> None:
    if not edits:
        raise ValueError("LLM returned empty `edits` list.")
    for idx, edit in enumerate(edits, 1):
        rel_path = edit.get("file", "").strip()
        search = edit.get("search", "")
        replace = edit.get("replace", "")
        if not rel_path or not search:
            raise ValueError(f"Edit #{idx} missing 'file' or 'search'.")
        target = worktree_dir / rel_path
        if not target.exists():
            raise FileNotFoundError(f"Edit #{idx} target file does not exist: {rel_path}")
        content = target.read_text(encoding="utf-8")
        if search not in content:
            raise ValueError(
                f"Edit #{idx} `search` snippet was not found verbatim in {rel_path}. "
                f"First 120 chars of search: {search[:120]!r}"
            )
        if content.count(search) > 1:
            raise ValueError(f"Edit #{idx} `search` snippet matched multiple places in {rel_path}; make it more specific.")
        target.write_text(content.replace(search, replace, 1), encoding="utf-8")


def _worktree_env(worktree_dir: Path) -> Dict[str, str]:
    env = os.environ.copy()
    src_path = str(worktree_dir / "src")
    env["PYTHONPATH"] = src_path + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


def _run_pytest_nodes(worktree_dir: Path, test_target: str) -> tuple[int, str, List[str]]:
    env_python = sys.executable
    env = _worktree_env(worktree_dir)
    collect = subprocess.run(
        [env_python, "-m", "pytest", "--collect-only", "-q", test_target],
        cwd=worktree_dir,
        capture_output=True,
        text=True,
        env=env,
    )
    node_ids = [
        line.strip()
        for line in collect.stdout.splitlines()
        if "::test_" in line and not line.startswith(" ")
    ]
    run = subprocess.run(
        [env_python, "-m", "pytest", "-q", test_target],
        cwd=worktree_dir,
        capture_output=True,
        text=True,
        env=env,
    )
    return run.returncode, (run.stdout + "\n" + run.stderr).strip(), node_ids


def generate_verified_task(
    llm: LLMClient,
    repo_dir: Path,
    base_commit: str,
    profile: SubsystemProfile,
    task_index: int,
    existing_titles: List[str],
    max_heal_attempts: int = 3,
) -> GeneratedTask:
    """Generate a single Click feature task and self-heal it inside a disposable git worktree."""
    task_id = f"click-feature-{task_index:02d}-{profile.key.replace('_', '-')}"
    print(f"\n[Factory] Generating {task_id} (subsystem: {profile.key})...")

    candidate = llm.chat_json(
        SYSTEM_PROMPT,
        _build_initial_prompt(profile, task_id, existing_titles),
        temperature=0.25,
    )

    last_error = ""
    for attempt in range(1, max_heal_attempts + 1):
        tmp_dir = Path(tempfile.mkdtemp(prefix=f"wt_{task_id}_"))
        try:
            subprocess.run(
                ["git", "worktree", "add", "--detach", str(tmp_dir), base_commit],
                cwd=repo_dir,
                check=True,
                capture_output=True,
                text=True,
            )

            raw_name = candidate.get("test_file_name") or f"test_feature_{profile.key}.py"
            test_file_name = Path(raw_name).name
            if not test_file_name.startswith("test_"):
                test_file_name = f"test_{test_file_name}"
            if not test_file_name.endswith(".py"):
                test_file_name += ".py"

            test_rel = f"tests/{test_file_name}"
            test_path = tmp_dir / test_rel
            test_code = candidate.get("test_code", "").strip() + "\n"
            test_path.write_text(test_code, encoding="utf-8")

            # Check 1: Baseline (NOP) — new feature tests MUST fail before applying patch
            rc_nop, out_nop, _ = _run_pytest_nodes(tmp_dir, test_rel)
            if rc_nop == 0:
                raise RuntimeError(
                    f"Feature tests unexpectedly PASSED on unmodified baseline Click {base_commit[:8]}! "
                    "The feature already exists or tests are trivial."
                )

            # Check 2: Apply LLM edits and generate canonical git diff
            _apply_edits(tmp_dir, candidate.get("edits", []))
            diff_proc = subprocess.run(
                ["git", "diff", "src/"],
                cwd=tmp_dir,
                check=True,
                capture_output=True,
                text=True,
            )
            solution_patch = diff_proc.stdout
            if not solution_patch.strip():
                raise RuntimeError("Edits produced an empty `git diff src/`.")

            # Check 3: Oracle — collect test node IDs and confirm ALL feature tests pass
            rc_oracle, out_oracle, all_new_nodes = _run_pytest_nodes(tmp_dir, test_rel)
            if rc_oracle != 0:
                raise RuntimeError(f"Feature tests FAILED after applying reference edits:\n{out_oracle[-1500:]}")
            if len(all_new_nodes) < 3:
                raise RuntimeError(f"Expected at least 3 collected pytest functions, got {len(all_new_nodes)}:\n{out_oracle[-1000:]}")

            # Verify each individual new test FAILS on clean baseline so NOP reward is strictly 0.0
            subprocess.run(["git", "checkout", "--", "src/"], cwd=tmp_dir, check=True, capture_output=True)
            feature_nodes: List[str] = []
            for node in all_new_nodes:
                rc_n, _, _ = _run_pytest_nodes(tmp_dir, node)
                if rc_n != 0:
                    feature_nodes.append(node)
            if len(feature_nodes) < 2:
                raise RuntimeError(f"Only {len(feature_nodes)} new tests failed on baseline; need >= 2 genuine fail_to_pass tests.")
            _apply_edits(tmp_dir, candidate.get("edits", []))

            # Check 4: Regression — existing Click subsystem tests MUST still pass
            pass_to_pass_nodes: List[str] = []
            for reg_file in profile.regression_test_files:
                rc_reg, out_reg, reg_nodes = _run_pytest_nodes(tmp_dir, reg_file)
                if rc_reg != 0:
                    raise RuntimeError(f"Regression tests FAILED in {reg_file}:\n{out_reg[-1500:]}")
                pass_to_pass_nodes.extend(reg_nodes)

            print(
                f"  [Local Worktree PASS] attempt={attempt} | "
                f"fail_to_pass={len(feature_nodes)} | pass_to_pass={len(pass_to_pass_nodes)}"
            )
            return GeneratedTask(
                task_id=task_id,
                title=candidate["title"].strip(),
                subsystem=profile.key,
                description=candidate.get("description", candidate["title"]).strip(),
                instruction_md=candidate["instruction_md"].strip() + "\n",
                solution_patch=solution_patch,
                test_file_name=test_file_name,
                test_code=test_code,
                fail_to_pass=feature_nodes,
                pass_to_pass=pass_to_pass_nodes,
                attempts_used=attempt,
                local_verification_log=(
                    f"Baseline NOP rc={rc_nop} (expected !=0); "
                    f"Oracle rc={rc_oracle} (expected 0); "
                    f"Regressions passed={len(pass_to_pass_nodes)}."
                ),
            )

        except Exception as exc:
            last_error = str(exc)
            print(f"  [Self-Heal {attempt}/{max_heal_attempts}] {last_error[:240]}")
            if attempt < max_heal_attempts:
                candidate = llm.chat_json(
                    SYSTEM_PROMPT,
                    _build_repair_prompt(candidate, last_error, profile),
                    temperature=0.2,
                )
        finally:
            subprocess.run(
                ["git", "worktree", "remove", "--force", str(tmp_dir)],
                cwd=repo_dir,
                capture_output=True,
                text=True,
            )
            shutil.rmtree(tmp_dir, ignore_errors=True)

    raise RuntimeError(f"Failed to generate verified task {task_id} after {max_heal_attempts} attempts: {last_error}")
