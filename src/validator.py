"""Runs Harbor v0.25.0 NOP/Oracle validation plus AST mutation testing and saves evidence."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List


def _find_reward_value(job_out_dir: Path) -> float | None:
    """Locate reward.txt produced by Harbor inside job_out_dir."""
    candidates = sorted(job_out_dir.rglob("reward.txt"))
    if not candidates:
        return None
    raw = candidates[-1].read_text(encoding="utf-8").strip()
    try:
        return float(raw)
    except ValueError:
        return None


def run_harbor_check(task_dir: Path, agent: str, jobs_root: Path) -> Dict[str, Any]:
    """Execute official Innodata Harbor command for `nop` or `oracle`."""
    out_dir = jobs_root / f"{task_dir.name}_{agent}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        "harbor",
        "run",
        "-p",
        str(task_dir.parent),
        "-t",
        task_dir.name,
        "-a",
        agent,
        "-k",
        "1",
        "-o",
        str(out_dir),
        "--no-delete",
        "-y",
    ]
    print(f"  [Harbor] Running: {' '.join(cmd)}")
    proc = subprocess.run(cmd, capture_output=True, text=True)
    reward = _find_reward_value(out_dir)
    return {
        "agent": agent,
        "command": " ".join(cmd),
        "returncode": proc.returncode,
        "reward": reward,
        "stdout_tail": proc.stdout[-1200:],
        "stderr_tail": proc.stderr[-800:],
    }


def run_mutation_check(task_dir: Path, repo_dir: Path, base_commit: str) -> Dict[str, Any]:
    """Deliberately mutate added lines in solution.patch and verify feature tests catch the bug."""
    patch_text = (task_dir / "solution" / "solution.patch").read_text(encoding="utf-8")
    f2p = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    if not f2p:
        return {"mutants_tested": 0, "mutants_killed": 0, "kill_rate": 0.0, "details": []}
    fname = Path(f2p[0].split("::")[0]).name
    feature_file = task_dir / "tests" / fname
    if not feature_file.exists():
        return {"mutants_tested": 0, "mutants_killed": 0, "kill_rate": 0.0, "details": []}

    # Simple deterministic mutations on added lines (+) in the patch
    mutation_rules = [
        ("flip_eq", lambda line: line.replace(" == ", " != ", 1) if " == " in line else None),
        ("flip_neq", lambda line: line.replace(" != ", " == ", 1) if " != " in line else None),
        ("flip_true", lambda line: line.replace("True", "False", 1) if "True" in line else None),
        ("flip_false", lambda line: line.replace("False", "True", 1) if "False" in line else None),
        ("invert_not", lambda line: line.replace("if not ", "if ", 1) if "if not " in line else None),
        ("break_raise", lambda line: re.sub(r"raise\s+\w+\(", "pass # mutated (", line, count=1) if "raise " in line else None),
        ("flip_gt", lambda line: line.replace(" > ", " < ", 1) if " > " in line else None),
        ("flip_ge", lambda line: line.replace(" >= ", " <= ", 1) if " >= " in line else None),
        ("flip_in", lambda line: line.replace(" in ", " not in ", 1) if " in " in line and " not in " not in line and "for " not in line else None),
        ("null_return", lambda line: re.sub(r"return\s+(?!None\b).+", "return None", line, count=1) if "return " in line else None),
        ("noop_assign", lambda line: re.sub(r"^(\+\s+)([a-zA-Z_][a-zA-Z0-9_.]*\s*=\s*).+$", r"\1pass # mutated", line) if "=" in line and not any(k in line for k in ("def ", "class ", "==", "!=", "<=", ">=", "import ")) else None),
    ]

    lines = patch_text.splitlines(keepends=True)
    mutants: List[tuple[str, str]] = []
    for idx, line in enumerate(lines):
        if not line.startswith("+") or line.startswith("+++"):
            continue
        for rule_name, fn in mutation_rules:
            mutated_line = fn(line)
            if mutated_line and mutated_line != line:
                new_lines = lines.copy()
                new_lines[idx] = mutated_line
                mutants.append((f"{rule_name}@line{idx + 1}", "".join(new_lines)))
                if len(mutants) >= 3:
                    break
        if len(mutants) >= 3:
            break

    details = []
    killed = 0
    for name, mutated_patch in mutants:
        tmp_dir = Path(tempfile.mkdtemp(prefix="mut_"))
        try:
            subprocess.run(
                ["git", "worktree", "add", "--detach", str(tmp_dir), base_commit],
                cwd=repo_dir,
                check=True,
                capture_output=True,
            )
            apply_proc = subprocess.run(
                ["git", "apply", "-"],
                cwd=tmp_dir,
                input=mutated_patch,
                text=True,
                capture_output=True,
            )
            if apply_proc.returncode != 0:
                details.append({"mutant": name, "status": "patch_failed"})
                continue

            dst = tmp_dir / "tests" / feature_file.name
            dst.write_text(feature_file.read_text(encoding="utf-8"), encoding="utf-8")

            import os
            env = os.environ.copy()
            env["PYTHONPATH"] = str(tmp_dir / "src")
            test_proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", f"tests/{feature_file.name}"],
                cwd=tmp_dir,
                capture_output=True,
                text=True,
                env=env,
            )
            was_killed = test_proc.returncode != 0
            if was_killed:
                killed += 1
            details.append({"mutant": name, "killed": was_killed, "pytest_rc": test_proc.returncode})
        finally:
            subprocess.run(["git", "worktree", "remove", "--force", str(tmp_dir)], cwd=repo_dir, capture_output=True)
            shutil.rmtree(tmp_dir, ignore_errors=True)

    tested = len([d for d in details if "killed" in d])
    kill_rate = round(killed / tested, 2) if tested else 0.0
    return {
        "mutants_tested": tested,
        "mutants_killed": killed,
        "kill_rate": kill_rate,
        "details": details,
    }


def validate_task_package(
    task_dir: Path,
    repo_dir: Path,
    base_commit: str,
    jobs_root: Path,
    evidence_dir: Path,
) -> Dict[str, Any]:
    """Run full NOP + Oracle Harbor checks + mutation testing and save JSON evidence."""
    print(f"\n[Validator] Validating {task_dir.name} via Harbor v0.25.0 + Mutation Testing...")
    nop = run_harbor_check(task_dir, "nop", jobs_root)
    oracle = run_harbor_check(task_dir, "oracle", jobs_root)
    mutation = run_mutation_check(task_dir, repo_dir, base_commit)

    passed_matrix = (nop["reward"] == 0.0) and (oracle["reward"] == 1.0)
    report = {
        "task_id": task_dir.name,
        "base_commit": base_commit,
        "passed_validation_matrix": passed_matrix,
        "nop": nop,
        "oracle": oracle,
        "mutation": mutation,
    }

    evidence_dir.mkdir(parents=True, exist_ok=True)
    out_file = evidence_dir / f"{task_dir.name}_validation.json"
    out_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        f"  [Result] {task_dir.name}: NOP={nop['reward']} | ORACLE={oracle['reward']} | "
        f"MUTATION_KILL={mutation['mutants_killed']}/{mutation['mutants_tested']} | MATRIX_PASS={passed_matrix}"
    )
    return report
