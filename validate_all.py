#!/usr/bin/env python3
"""Re-validate all packaged Harbor v0.25.0 tasks (NOP 0.0, Oracle 1.0, Mutation checks)."""

from pathlib import Path
from src.validator import validate_task_package
from factory import write_summary_markdown


def main() -> None:
    tasks_root = Path("outputs/tasks").resolve()
    repo_dir = Path("repos/click").resolve()
    jobs_root = Path("harbor_jobs").resolve()
    evidence_dir = Path("validation_evidence").resolve()
    base_commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"

    for task_dir in sorted(tasks_root.iterdir()):
        if task_dir.is_dir() and (task_dir / "task.toml").exists():
            validate_task_package(task_dir, repo_dir, base_commit, jobs_root, evidence_dir)

    write_summary_markdown(evidence_dir)
    print("\nAll packaged tasks re-validated. See validation_evidence/SUMMARY.md")


if __name__ == "__main__":
    main()
