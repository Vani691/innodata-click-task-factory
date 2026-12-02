"""Emits Harbor v0.25.0 (schema_version 1.4) compliant containerized task packages."""

from __future__ import annotations

import json
import stat
from pathlib import Path

from src.task_generator import GeneratedTask


def _write_lf(path: Path, content: str, executable: bool = False) -> None:
    """Write text with strict Unix LF line endings (required by Linux Harbor containers)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    normalized = content.replace("\r\n", "\n")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(normalized)
    if executable:
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def package_harbor_task(
    task: GeneratedTask,
    output_root: Path,
    org: str,
    repo_url: str,
    base_commit: str,
    generator_model: str,
) -> Path:
    """Write a complete Harbor v0.25.0 task directory conforming to Innodata guidelines."""
    task_dir = output_root / task.task_id
    task_dir.mkdir(parents=True, exist_ok=True)

    # 1. instruction.md (only file visible to evaluated coding agents)
    _write_lf(task_dir / "instruction.md", task.instruction_md)

    # 2. task.toml (Harbor 0.25.0 schema_version 1.4 + base_commit metadata)
    safe_desc = task.description.replace('"', '\\"')
    task_toml = f'''schema_version = "1.4"
artifacts = []

[task]
name = "{org.lower()}/{task.task_id}"
version = "1.0.0"
description = "{safe_desc}"
authors = [{{ name = "{org}" }}]
keywords = ["click", "python", "feature-development", "{task.subsystem}"]

[metadata]
repo = "pallets/click"
repo_url = "{repo_url}"
base_commit = "{base_commit}"
license = "BSD-3-Clause"
subsystem = "{task.subsystem}"
generator_model = "{generator_model}"

[verifier]
timeout_sec = 600.0
environment_mode = "shared"
collect = []

[verifier.env]

[agent]
timeout_sec = 600.0

[environment]
network_mode = "public"
build_timeout_sec = 600.0
os = "linux"
mcp_servers = []

[environment.env]

[solution.env]
'''
    _write_lf(task_dir / "task.toml", task_toml)

    # 3. environment/Dockerfile (reproducible clean baseline at base_commit)
    dockerfile = f'''FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone {repo_url} /app \\
    && git checkout {base_commit} \\
    && pip install --no-cache-dir -e . pytest
'''
    _write_lf(task_dir / "environment" / "Dockerfile", dockerfile)

    # 4. solution/solution.patch + solution/solve.sh
    _write_lf(task_dir / "solution" / "solution.patch", task.solution_patch)
    solve_sh = '''#!/bin/bash
set -euo pipefail

cd /app
git apply /solution/solution.patch
'''
    _write_lf(task_dir / "solution" / "solve.sh", solve_sh, executable=True)

    # 5. tests/ (feature tests, SWE-bench JSON lists, exact Innodata reward grader, test.sh)
    _write_lf(task_dir / "tests" / task.test_file_name, task.test_code)
    _write_lf(
        task_dir / "tests" / "fail_to_pass.json",
        json.dumps(task.fail_to_pass, indent=2) + "\n",
    )
    _write_lf(
        task_dir / "tests" / "pass_to_pass.json",
        json.dumps(task.pass_to_pass, indent=2) + "\n",
    )

    grade_py = f'''"""Innodata Hackathon Verifier Grader.

Reward contract:
- If ANY regression test in pass_to_pass.json fails -> reward = 0.0
- If ALL feature tests in fail_to_pass.json pass -> reward = 1.0
- Otherwise -> reward = (passed_feature_tests / total_feature_tests)
"""

import json
import subprocess
import sys
from pathlib import Path

TESTS_DIR = Path("/tests")
APP_DIR = Path("/app")
REWARD_PATH = Path("/logs/verifier/reward.txt")
REPORT_PATH = Path("/logs/verifier/grading_summary.json")


def run_node_group(nodes: list[str]) -> tuple[int, int, str]:
    if not nodes:
        return 0, 0, ""
    passed = 0
    logs = []
    for node in nodes:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--tb=short", node],
            cwd=APP_DIR,
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            passed += 1
        else:
            logs.append(f"FAILED {{node}}:\\n{{proc.stdout}}\\n{{proc.stderr}}")
    return passed, len(nodes), "\\n".join(logs)


def main() -> None:
    REWARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    fail_to_pass = json.loads((TESTS_DIR / "fail_to_pass.json").read_text(encoding="utf-8"))
    pass_to_pass = json.loads((TESTS_DIR / "pass_to_pass.json").read_text(encoding="utf-8"))

    # Copy feature test file into /app/tests/ for execution
    feature_src = TESTS_DIR / "{task.test_file_name}"
    feature_dst = APP_DIR / "tests" / "{task.test_file_name}"
    feature_dst.write_text(feature_src.read_text(encoding="utf-8"), encoding="utf-8")

    # 1. Run all pass_to_pass regression tests as a fast batch first
    reg_proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *pass_to_pass],
        cwd=APP_DIR,
        capture_output=True,
        text=True,
    )
    regression_ok = reg_proc.returncode == 0

    # 2. Run fail_to_pass feature tests individually for exact partial-credit scoring
    feat_passed, feat_total, feat_logs = run_node_group(fail_to_pass)

    if not regression_ok:
        reward = 0.0
    elif feat_total > 0 and feat_passed == feat_total:
        reward = 1.0
    elif feat_total > 0:
        reward = round(feat_passed / feat_total, 4)
    else:
        reward = 0.0

    REWARD_PATH.write_text(f"{{reward}}\\n", encoding="utf-8")
    REPORT_PATH.write_text(
        json.dumps(
            {{
                "regression_ok": regression_ok,
                "regression_total": len(pass_to_pass),
                "feature_passed": feat_passed,
                "feature_total": feat_total,
                "reward": reward,
                "feature_failure_excerpt": feat_logs[:2000],
            }},
            indent=2,
        )
        + "\\n",
        encoding="utf-8",
    )
    print(f"[Grader] regression_ok={{regression_ok}} | feature={{feat_passed}}/{{feat_total}} | reward={{reward}}")


if __name__ == "__main__":
    main()
'''
    _write_lf(task_dir / "tests" / "grade.py", grade_py)

    test_sh = '''#!/bin/bash
set -euo pipefail

python3 /tests/grade.py
'''
    _write_lf(task_dir / "tests" / "test.sh", test_sh, executable=True)

    return task_dir
