"""AST-based repository analyzer for extracting subsystem context and regression tests."""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List


@dataclass
class SubsystemProfile:
    """Architectural summary of one Click subsystem."""

    key: str
    source_file: str
    regression_test_files: List[str]
    focus_prompt: str
    classes: List[str] = field(default_factory=list)
    functions: List[str] = field(default_factory=list)
    source_excerpt: str = ""


# Five orthogonal architectural subsystems of pallets/click for meaningful variation
CLICK_SUBSYSTEMS: List[Dict[str, object]] = [
    {
        "key": "types",
        "source_file": "src/click/types.py",
        "regression_test_files": ["tests/test_types.py", "tests/test_arguments.py"],
        "focus_prompt": (
            "Design a realistic new parameter type capability or conversion/validation "
            "contract in click/types.py (e.g., a new validation option on Choice/IntRange/"
            "FloatRange/Path or a new composable ParamType feature) that integrates with "
            "Click's convert() and get_metavar() lifecycle."
        ),
    },
    {
        "key": "testing",
        "source_file": "src/click/testing.py",
        "regression_test_files": ["tests/test_testing.py"],
        "focus_prompt": (
            "Design a realistic new CliRunner or Result capability in click/testing.py "
            "(e.g., structured invocation metadata, output/stderr assertion helpers on Result, "
            "or configurable default env/isolated filesystem helpers on CliRunner) using ONLY "
            "code visible in the excerpt."
        ),
    },
    {
        "key": "core",
        "source_file": "src/click/core.py",
        "regression_test_files": ["tests/test_options.py", "tests/test_commands.py"],
        "focus_prompt": (
            "Design a realistic new option/command interaction rule in click/core.py "
            "(e.g., declarative mutual-exclusion/dependency groups between Options, "
            "or a new Context/Command parameter validation hook) that raises proper "
            "click.UsageError messages when violated."
        ),
    },
    {
        "key": "formatting",
        "source_file": "src/click/formatting.py",
        "regression_test_files": ["tests/test_formatting.py"],
        "focus_prompt": (
            "Design a realistic new help-formatting or layout feature in click/formatting.py "
            "(e.g., structured table/column alignment options, wrapping policies, or "
            "custom section rendering controls on HelpFormatter) that preserves existing "
            "help output by default."
        ),
    },
    {
        "key": "decorators",
        "source_file": "src/click/decorators.py",
        "regression_test_files": ["tests/test_options.py", "tests/test_basic.py"],
        "focus_prompt": (
            "Design a realistic new decorator-level ergonomics feature in click/decorators.py "
            "(e.g., a reusable option-preset/constraint decorator or enhanced version_option / "
            "confirmation_option / envvar prefix helper) that composes cleanly with @click.command."
        ),
    },
    {
        "key": "utils",
        "source_file": "src/click/utils.py",
        "regression_test_files": ["tests/test_utils.py"],
        "focus_prompt": (
            "Design a realistic new filesystem or text-stream helper utility in click/utils.py "
            "with strict input validation and backwards compatibility."
        ),
    },
    {
        "key": "shell_completion",
        "source_file": "src/click/shell_completion.py",
        "regression_test_files": ["tests/test_shell_completion.py"],
        "focus_prompt": (
            "Design a realistic new shell-completion capability in click/shell_completion.py "
            "(e.g., completion item filtering/sorting/deduplication policies or metadata "
            "formatting rules in CompletionItem / ShellComplete) that works across shells."
        ),
    },
]


def analyze_python_file(file_path: Path, max_chars: int = 5500, anchor: str | None = None) -> tuple[List[str], List[str], str]:
    """Parse a Python source file with AST to extract public symbols and a clean excerpt."""
    source = file_path.read_text(encoding="utf-8")
    tree = ast.parse(source)

    classes: List[str] = []
    functions: List[str] = []

    for node in tree.body:
        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
            methods = [
                n.name
                for n in node.body
                if isinstance(n, ast.FunctionDef) and not n.name.startswith("_")
            ][:8]
            sig = f"{node.name}({', '.join(methods)})" if methods else node.name
            classes.append(sig)
        elif isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            args = [a.arg for a in node.args.args][:6]
            functions.append(f"{node.name}({', '.join(args)})")

    start_idx = source.find(anchor) if anchor else -1
    if start_idx != -1:
        excerpt = source[start_idx : start_idx + max_chars]
    else:
        excerpt = source[:max_chars]
    if len(source) > max_chars:
        excerpt += "\n# ... (truncated for prompt context) ..."
    return classes, functions, excerpt


def build_subsystem_profiles(repo_dir: Path, selected_keys: List[str] | None = None) -> List[SubsystemProfile]:
    """Analyze the target repository and return structured profiles for selected subsystems."""
    profiles: List[SubsystemProfile] = []
    for cfg in CLICK_SUBSYSTEMS:
        key = str(cfg["key"])
        if selected_keys and key not in selected_keys:
            continue
        src_rel = str(cfg["source_file"])
        src_path = repo_dir / src_rel
        if not src_path.exists():
            raise FileNotFoundError(f"Expected source file not found: {src_path}")

        reg_tests = [
            t for t in cfg["regression_test_files"] if (repo_dir / t).exists()
        ]
        anchor = "class Context:" if key == "core" else None
        classes, functions, excerpt = analyze_python_file(src_path, anchor=anchor)
        profiles.append(
            SubsystemProfile(
                key=key,
                source_file=src_rel,
                regression_test_files=reg_tests,
                focus_prompt=str(cfg["focus_prompt"]),
                classes=classes,
                functions=functions,
                source_excerpt=excerpt,
            )
        )
    return profiles
