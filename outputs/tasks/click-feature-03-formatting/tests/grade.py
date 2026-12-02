"""Innodata Hackathon Verifier Grader.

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
            logs.append(f"FAILED {node}:\n{proc.stdout}\n{proc.stderr}")
    return passed, len(nodes), "\n".join(logs)


def main() -> None:
    REWARD_PATH.parent.mkdir(parents=True, exist_ok=True)
    fail_to_pass = json.loads((TESTS_DIR / "fail_to_pass.json").read_text(encoding="utf-8"))
    pass_to_pass = json.loads((TESTS_DIR / "pass_to_pass.json").read_text(encoding="utf-8"))

    # Copy feature test file into /app/tests/ for execution
    feature_src = TESTS_DIR / "test_feature_formatting.py"
    feature_dst = APP_DIR / "tests" / "test_feature_formatting.py"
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

    REWARD_PATH.write_text(f"{reward}\n", encoding="utf-8")
    REPORT_PATH.write_text(
        json.dumps(
            {
                "regression_ok": regression_ok,
                "regression_total": len(pass_to_pass),
                "feature_passed": feat_passed,
                "feature_total": feat_total,
                "reward": reward,
                "feature_failure_excerpt": feat_logs[:2000],
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"[Grader] regression_ok={regression_ok} | feature={feat_passed}/{feat_total} | reward={reward}")


if __name__ == "__main__":
    main()
