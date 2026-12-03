#!/usr/bin/env python3
"""Align Task 05 cleanly to `click-feature-05-utils` and re-verify via Harbor v0.25.0."""

from __future__ import annotations

import shutil
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.validator import validate_task_package
from factory import write_summary_markdown


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    tasks_root = root / "outputs" / "tasks"
    ev_dir = root / "validation_evidence"
    old_dir = tasks_root / "click-feature-05-shell-completion"
    new_dir = tasks_root / "click-feature-05-utils"

    if old_dir.exists():
        if new_dir.exists():
            shutil.rmtree(new_dir)
        old_dir.rename(new_dir)
        print(f"[Upgrade] Renamed {old_dir.name} -> {new_dir.name}")
    elif not new_dir.exists():
        raise FileNotFoundError("Neither click-feature-05-shell-completion nor click-feature-05-utils found.")

    # Update task.toml metadata so org/name, subsystem, and keywords match src/click/utils.py
    toml_path = new_dir / "task.toml"
    toml_txt = toml_path.read_text(encoding="utf-8")
    toml_txt = toml_txt.replace("click-feature-05-shell-completion", "click-feature-05-utils")
    toml_txt = toml_txt.replace('"shell_completion"', '"utils"')
    toml_path.write_text(toml_txt, encoding="utf-8")
    print("[Upgrade] Updated task.toml metadata to subsystem='utils'")

    # Remove old validation JSON if present
    old_ev = ev_dir / "click-feature-05-shell-completion_validation.json"
    if old_ev.exists():
        old_ev.unlink()

    # Add 'utils' subsystem to src/repo_analyzer.py if missing
    ra_path = root / "src" / "repo_analyzer.py"
    ra_txt = ra_path.read_text(encoding="utf-8")
    if '"key": "utils"' not in ra_txt:
        utils_cfg = '''    {
        "key": "utils",
        "source_file": "src/click/utils.py",
        "regression_test_files": ["tests/test_utils.py"],
        "focus_prompt": (
            "Design a realistic new filesystem or text-stream helper utility in click/utils.py "
            "with strict input validation and backwards compatibility."
        ),
    },
'''
        marker = '    {\n        "key": "shell_completion",'
        if marker in ra_txt:
            ra_path.write_text(ra_txt.replace(marker, utils_cfg + marker, 1), encoding="utf-8")
            print("[Upgrade] Added 'utils' subsystem to src/repo_analyzer.py")

    # Re-run full Harbor NOP (0.0) + Oracle (1.0) + Mutation check under the clean task ID
    validate_task_package(
        task_dir=new_dir.resolve(),
        repo_dir=(root / "repos" / "click").resolve(),
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        jobs_root=(root / "harbor_jobs").resolve(),
        evidence_dir=ev_dir.resolve(),
    )
    write_summary_markdown(ev_dir.resolve())
    print("[Upgrade] Task 05 alignment + Harbor re-validation complete!")


if __name__ == "__main__":
    main()
