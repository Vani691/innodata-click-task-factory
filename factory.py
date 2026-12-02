#!/usr/bin/env python3
"""Innodata AI Hackathon — Automated Coding Task Factory CLI (Harbor v0.25.0)."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import List

from src.harbor_packager import package_harbor_task
from src.llm_client import LLMClient
from src.repo_analyzer import build_subsystem_profiles
from src.task_generator import generate_verified_task
from src.validator import validate_task_package


def write_summary_markdown(evidence_dir: Path) -> None:
    report_files = sorted(evidence_dir.glob("*_validation.json"))
    reports = [json.loads(f.read_text(encoding="utf-8")) for f in report_files]
    lines = [
        "# Innodata Coding Task Factory — Validation Matrix Summary\n",
        "| Task ID | Base Commit | NOP Reward (Expected 0.0) | Oracle Reward (Expected 1.0) | Mutation Killed | Status |",
        "|---|---|---:|---:|---:|---|",
    ]
    for r in reports:
        mut = f"{r['mutation']['mutants_killed']}/{r['mutation']['mutants_tested']}"
        status = "PASS" if r["passed_validation_matrix"] else "FAIL"
        lines.append(
            f"| `{r['task_id']}` | `{r['base_commit'][:10]}` | `{r['nop']['reward']}` | `{r['oracle']['reward']}` | `{mut}` | **{status}** |"
        )
    (evidence_dir / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (evidence_dir / "all_reports.json").write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated Harbor v0.25.0 Coding Task Factory for pallets/click")
    parser.add_argument("--repo", default="repos/click", help="Path to local clone of pallets/click")
    parser.add_argument("--org", default="vani691", help="Lowercase Harbor org/team slug")
    parser.add_argument("--count", type=int, default=5, help="Number of distinct tasks to generate (1-5)")
    parser.add_argument("--start-index", type=int, default=1, help="Starting task number (e.g. 2 for task 02)")
    parser.add_argument("--subsystems", nargs="*", help="Optional subset: types core formatting decorators shell_completion")
    parser.add_argument("--output-dir", default="outputs/tasks", help="Directory for generated Harbor task packages")
    parser.add_argument("--evidence-dir", default="validation_evidence", help="Directory for validation logs")
    parser.add_argument("--skip-harbor", action="store_true", help="Skip Docker Harbor run (local worktree checks only)")
    args = parser.parse_args()

    repo_dir = Path(args.repo).resolve()
    output_dir = Path(args.output_dir).resolve()
    evidence_dir = Path(args.evidence_dir).resolve()
    jobs_root = Path("harbor_jobs").resolve()

    base_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_dir, text=True).strip()
    print(f"[Factory] Repo: {repo_dir} | Pinned base_commit: {base_commit}")

    llm = LLMClient()
    profiles = build_subsystem_profiles(repo_dir, args.subsystems)[: args.count]

    existing_titles: List[str] = []
    for offset, profile in enumerate(profiles):
        idx = args.start_index + offset
        try:
            task = generate_verified_task(
                llm=llm,
                repo_dir=repo_dir,
                base_commit=base_commit,
                profile=profile,
                task_index=idx,
                existing_titles=existing_titles,
            )
            existing_titles.append(task.title)

            task_dir = package_harbor_task(
                task=task,
                output_root=output_dir,
                org=args.org,
                repo_url="https://github.com/pallets/click.git",
                base_commit=base_commit,
                generator_model=llm.model,
            )
            print(f"  [Packaged] Harbor v0.25.0 package written to: {task_dir}")

            if not args.skip_harbor:
                validate_task_package(task_dir, repo_dir, base_commit, jobs_root, evidence_dir)
                write_summary_markdown(evidence_dir)
        except Exception as exc:
            print(f"  [ERROR] Subsystem '{profile.key}' failed: {exc}")
            continue

    write_summary_markdown(evidence_dir)
    print(f"\n[Done] Full validation summary written to {evidence_dir / 'SUMMARY.md'}")


if __name__ == "__main__":
    main()
