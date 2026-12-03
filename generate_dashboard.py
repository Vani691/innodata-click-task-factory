#!/usr/bin/env python3
"""Generates a static, self-contained HTML Evaluation Dashboard for EvalFoundry."""

from __future__ import annotations

import html
import json
import tomllib
from pathlib import Path
from typing import Any, Dict, List


def build_svg_chart(tasks: List[str], bench: Dict[str, List[Dict[str, Any]]]) -> str:
    models = list(bench.keys())
    colors = ["#1D4ED8", "#047857", "#D97706"]
    row_h = 56
    top_pad = 36
    left_pad = 220
    chart_w = 420
    height = top_pad + len(tasks) * row_h + 44

    svg = [f'<svg viewBox="0 0 700 {height}" width="100%" role="img" aria-label="Reward comparison across tasks">']
    # Gridlines 0.0, 0.5, 1.0
    for tick in (0.0, 0.5, 1.0):
        x = left_pad + tick * chart_w
        dash = ' stroke-dasharray="3,4"' if tick == 0.5 else ""
        svg.append(f'<line x1="{x}" y1="24" x2="{x}" y2="{height - 34}" stroke="#CBD5E1" stroke-width="1"{dash}/>')
        svg.append(
            f'<text x="{x}" y="{height - 14}" text-anchor="middle" font-family="IBM Plex Mono, monospace" font-size="12" fill="#4B5563">{tick:.1f}</text>'
        )

    for idx, tid in enumerate(tasks):
        y0 = top_pad + idx * row_h
        short_name = tid.replace("click-feature-", "")
        svg.append(
            f'<text x="{left_pad - 12}" y="{y0 + 24}" text-anchor="end" font-family="IBM Plex Sans, sans-serif" font-size="13.5" font-weight="500" fill="#111827">{html.escape(short_name)}</text>'
        )
        # Oracle bar (subtle full track)
        svg.append(f'<rect x="{left_pad}" y="{y0 + 6}" width="{chart_w}" height="10" fill="#E2E8F0"/>')
        svg.append(f'<text x="{left_pad + chart_w + 8}" y="{y0 + 15}" font-family="IBM Plex Mono, monospace" font-size="11.5" fill="#4B5563">Oracle 1.0</text>')

        for m_i, model in enumerate(models[:2]):
            row = next((r for r in bench[model] if r["task_id"] == tid), None)
            val = float(row["reward"]) if row else 0.0
            bar_w = max(val * chart_w, 3 if val == 0 else val * chart_w)
            y_bar = y0 + 20 + m_i * 14
            col = colors[m_i % len(colors)]
            svg.append(f'<rect x="{left_pad}" y="{y_bar}" width="{bar_w:.1f}" height="11" fill="{col}"/>')
            svg.append(
                f'<text x="{left_pad + bar_w + 8:.1f}" y="{y_bar + 10}" font-family="IBM Plex Mono, monospace" font-size="11.5" fill="{col}">{val:.2f}</text>'
            )

    svg.append("</svg>")
    return "\n".join(svg)


def main() -> None:
    root = Path(__file__).resolve().parent
    ev_dir = root / "validation_evidence"
    tasks_dir = root / "outputs" / "tasks"

    reports = json.loads((ev_dir / "all_reports.json").read_text(encoding="utf-8"))
    bench_path = ev_dir / "benchmark_results.json"
    bench = json.loads(bench_path.read_text(encoding="utf-8")) if bench_path.exists() else {}

    total_tasks = len(reports)
    passed_tasks = sum(1 for r in reports if r.get("passed_validation_matrix"))
    total_mut_tested = sum(r["mutation"]["mutants_tested"] for r in reports)
    total_mut_killed = sum(r["mutation"]["mutants_killed"] for r in reports)
    kill_pct = round(100 * total_mut_killed / total_mut_tested, 1) if total_mut_tested else 0.0

    rows_html = []
    total_f2p = 0
    total_p2p = 0
    task_ids = []

    for r in reports:
        tid = r["task_id"]
        task_ids.append(tid)
        tdir = tasks_dir / tid
        cfg = tomllib.loads((tdir / "task.toml").read_text(encoding="utf-8"))
        f2p = json.loads((tdir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
        p2p = json.loads((tdir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8"))
        total_f2p += len(f2p)
        total_p2p += len(p2p)
        desc = html.escape(cfg["task"]["description"])
        sub = html.escape(cfg["metadata"].get("subsystem", ""))
        mut = f"{r['mutation']['mutants_killed']}/{r['mutation']['mutants_tested']}"
        status = "PASS" if r["passed_validation_matrix"] else "FAIL"
        badge_cls = "pass" if status == "PASS" else "fail"
        rows_html.append(
            f"<tr><td><code>{html.escape(tid)}</code></td>"
            f"<td><code>{sub}</code></td>"
            f"<td>{desc}</td>"
            f"<td class='num'>{len(f2p)}</td>"
            f"<td class='num'>{len(p2p)}</td>"
            f"<td class='num'>{r['nop']['reward']}</td>"
            f"<td class='num'>{r['oracle']['reward']}</td>"
            f"<td class='num'>{mut}</td>"
            f"<td><span class='{badge_cls}'>{status}</span></td></tr>"
        )

    bench_section = ""
    if bench:
        legend = " · ".join(
            f"<span style='color:{['#1D4ED8', '#047857'][i % 2]};font-weight:600'>■ {html.escape(m)}</span>"
            for i, m in enumerate(list(bench.keys())[:2])
        )
        svg_chart = build_svg_chart(task_ids, bench)
        bench_section = f"""
        <section class="sec">
          <h2>Zero-Leakage Live LLM Benchmark Separation</h2>
          <p class="sub">Models receive only <code>instruction.md</code> and baseline source—never reference patches or tests. {legend}</p>
          <div class="chart-wrap">{svg_chart}</div>
        </section>
        """

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>EvalFoundry — Harbor v0.25.0 Evaluation Dashboard</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; padding: 48px 7vw 72px; color: #111827; background: #FFFFFF; line-height: 1.55; }}
  header {{ border-bottom: 2px solid #111827; padding-bottom: 22px; display: flex; justify-content: space-between; align-items: flex-end; flex-wrap: wrap; gap: 16px; }}
  h1 {{ margin: 0; font-size: 36px; letter-spacing: -0.02em; }}
  .tag {{ font-family: ui-monospace, monospace; font-size: 13px; color: #1E40AF; font-weight: 600; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; margin-top: 28px; }}
  .kpi {{ border-top: 2px solid #CBD5E1; padding-top: 12px; }}
  .kpi-num {{ font-size: 34px; font-weight: 700; color: #1E40AF; line-height: 1.1; }}
  .kpi-num.green {{ color: #065F46; }}
  .kpi-lbl {{ font-size: 13px; color: #4B5563; margin-top: 4px; }}
  .sec {{ margin-top: 48px; }}
  h2 {{ font-size: 22px; margin: 0 0 8px; letter-spacing: -0.01em; }}
  .sub {{ color: #4B5563; margin: 0 0 18px; font-size: 14.5px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th {{ font-family: ui-monospace, monospace; font-size: 12px; text-align: left; color: #4B5563; border-bottom: 2px solid #111827; padding: 8px 10px 8px 0; }}
  td {{ border-bottom: 1px solid #E2E8F0; padding: 11px 10px 11px 0; vertical-align: top; }}
  td.num, th.num {{ font-family: ui-monospace, monospace; text-align: right; white-space: nowrap; padding-left: 10px; }}
  code {{ font-family: ui-monospace, monospace; font-size: 12.5px; background: #F1F5F9; padding: 1px 5px; }}
  .pass {{ font-family: ui-monospace, monospace; font-weight: 700; color: #065F46; }}
  .fail {{ font-family: ui-monospace, monospace; font-weight: 700; color: #B91C1C; }}
  .chart-wrap {{ border-top: 1px solid #CBD5E1; border-bottom: 1px solid #CBD5E1; padding: 14px 0; }}
  footer {{ margin-top: 48px; font-size: 13px; color: #4B5563; border-top: 1px solid #E2E8F0; padding-top: 14px; }}
</style>
</head>
<body>
  <header>
    <div>
      <div class="tag">TEAM EVALFOUNDRY · INNODATA AI HACKATHON · TRACK 1</div>
      <h1>Harbor v0.25.0 Coding Task Factory Dashboard</h1>
    </div>
    <div class="tag">pallets/click 8.5.1 · commit cf19179e8e</div>
  </header>

  <section class="kpis">
    <div class="kpi"><div class="kpi-num green">{passed_tasks}/{total_tasks}</div><div class="kpi-lbl">Harbor Matrix PASS (NOP 0.0 / Oracle 1.0)</div></div>
    <div class="kpi"><div class="kpi-num">{total_f2p} / {total_p2p}</div><div class="kpi-lbl">Feature (fail_to_pass) / Regression Tests</div></div>
    <div class="kpi"><div class="kpi-num green">{kill_pct}%</div><div class="kpi-lbl">Mutation Kill Rate ({total_mut_killed}/{total_mut_tested} mutants)</div></div>
    <div class="kpi"><div class="kpi-num">₹0</div><div class="kpi-lbl">Total Pipeline &amp; Evaluation Cost</div></div>
  </section>

  <section class="sec">
    <h2>Harbor Validation &amp; Mutation Matrix</h2>
    <p class="sub">Every task package runs in an isolated Docker container (<code>schema_version = "1.4"</code>, <code>environment_mode = "shared"</code>).</p>
    <table>
      <thead>
        <tr><th>Task ID</th><th>Subsystem</th><th>Feature Specification</th><th class="num">F2P</th><th class="num">P2P</th><th class="num">NOP</th><th class="num">Oracle</th><th class="num">Mutants</th><th>Status</th></tr>
      </thead>
      <tbody>
        {''.join(rows_html)}
      </tbody>
    </table>
  </section>

  {bench_section}

  <footer>Generated automatically by <code>generate_dashboard.py</code> · Repo: <code>github.com/Vani691/innodata-click-task-factory</code></footer>
</body>
</html>
"""
    out_path = ev_dir / "dashboard.html"
    out_path.write_text(page, encoding="utf-8")
    print(f"[Dashboard] Wrote static evaluation dashboard to {out_path}")


if __name__ == "__main__":
    main()
