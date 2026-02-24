"""
AI Landscape Scanner — the main script you run daily.

Collects rankings from all sources, compares against yesterday,
and flags what changed. Outputs JSON + markdown report.

Usage:
    python scripts/scan.py              # Normal scan
    python scripts/scan.py --force      # Force re-collect
    python scripts/scan.py --dry-run    # Print without writing
"""

import argparse
import importlib.util
import json
import os
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
OUTPUT_PATH = PROJECT_ROOT / "data" / "ai-scan-latest.json"
REPORT_DIR = PROJECT_ROOT / "output" / "reports"

# Import our DB module
sys.path.insert(0, str(SCRIPT_DIR))
from db import init_db, write_ai_models, write_scan_log

# Change detection thresholds
ELO_SHIFT_THRESHOLD = 50
TOP_N = 10


def _collect_all(conn, today: str):
    """Run all collectors and write results to DB."""
    collectors_dir = SCRIPT_DIR / "collectors"
    collector_files = {
        "lmarena": "lmarena.py",
        "tts_arena": "tts_arena.py",
        "stt_leaderboard": "stt_leaderboard.py",
        "openrouter": "openrouter.py",
    }

    for name, filename in collector_files.items():
        try:
            path = collectors_dir / filename
            spec = importlib.util.spec_from_file_location(name, str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

            result = mod.collect()
            if result.get("status") == "success":
                records = write_ai_models(conn, result, today)
                print(f"  {name}: {records} records", file=sys.stderr)
            else:
                print(f"  {name}: {result.get('status')} — {result.get('reason', '')}",
                      file=sys.stderr)
        except Exception as e:
            print(f"  {name}: exception — {e}", file=sys.stderr)


def _get_rankings(conn, date: str) -> dict:
    """Get top models per category for a given date."""
    rows = conn.execute(
        "SELECT category, model_name, elo_score, provider, source, rank_in_category "
        "FROM ai_models WHERE date = ? AND elo_score IS NOT NULL "
        "ORDER BY category, rank_in_category", (date,)
    ).fetchall()

    rankings = defaultdict(list)
    for r in rows:
        cat = r[0]
        if len(rankings[cat]) < TOP_N:
            rankings[cat].append({
                "model_name": r[1], "elo_score": r[2],
                "provider": r[3], "source": r[4], "rank": r[5],
            })
    return dict(rankings)


def _detect_changes(current: dict, previous: dict) -> list[dict]:
    """Compare rankings and return list of changes."""
    changes = []
    all_cats = set(list(current.keys()) + list(previous.keys()))

    for cat in sorted(all_cats):
        curr = current.get(cat, [])
        prev = previous.get(cat, [])

        if not prev and curr:
            changes.append({"category": cat, "type": "new_category",
                           "detail": f"New category with {len(curr)} models",
                           "model": curr[0]["model_name"] if curr else None,
                           "elo": curr[0]["elo_score"] if curr else None})
            continue

        if not curr:
            continue

        # Leader change
        if curr[0]["model_name"] != (prev[0]["model_name"] if prev else ""):
            changes.append({"category": cat, "type": "new_leader",
                           "detail": f"{curr[0]['model_name']} overtook {prev[0]['model_name'] if prev else 'N/A'}",
                           "model": curr[0]["model_name"], "elo": curr[0]["elo_score"]})

        # New models in top N
        prev_names = {m["model_name"] for m in prev}
        for m in curr:
            if m["model_name"] not in prev_names:
                score_str = f" (ELO: {m['elo_score']:.0f})" if m["elo_score"] else ""
                changes.append({"category": cat, "type": "new_model",
                               "detail": f"New in top {TOP_N}: {m['model_name']}{score_str}",
                               "model": m["model_name"], "elo": m["elo_score"]})

        # Significant ELO shifts
        prev_by_name = {m["model_name"]: m for m in prev}
        for m in curr:
            pm = prev_by_name.get(m["model_name"])
            if pm and m["elo_score"] and pm["elo_score"]:
                shift = m["elo_score"] - pm["elo_score"]
                if abs(shift) >= ELO_SHIFT_THRESHOLD:
                    direction = "up" if shift > 0 else "down"
                    changes.append({"category": cat, "type": "elo_shift",
                                   "detail": f"{m['model_name']} {direction} by {abs(shift):.0f}",
                                   "model": m["model_name"], "elo": m["elo_score"]})

    return changes


def _format_score(category: str, score: float | None) -> str:
    if score is None:
        return "—"
    if category == "speech-to-text":
        return f"{abs(score):.1f}% WER"
    return f"{score:.0f}"


def _write_report(scan_date: str, current: dict, changes: list[dict], compared_to: str | None):
    """Write markdown report."""
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"{scan_date}.md"

    lines = [f"# AI Landscape Report — {scan_date}", "",
             f"> Compared against: {compared_to or 'N/A (first scan)'}", ""]

    if changes:
        lines += ["## Changes Detected", ""]
        for c in changes:
            lines.append(f"- **{c['category']}** [{c['type']}]: {c['detail']}")
        lines.append("")
    else:
        lines += ["## No Changes", "", "All rankings stable.", ""]

    lines += ["## Current Leaders", ""]
    lines.append("| Category | #1 Model | Provider | Score |")
    lines.append("|----------|----------|----------|-------|")
    for cat in sorted(current.keys()):
        if current[cat]:
            m = current[cat][0]
            lines.append(f"| {cat} | {m['model_name']} | {m['provider']} | {_format_score(cat, m['elo_score'])} |")
    lines.append("")

    for cat in sorted(current.keys()):
        models = current[cat]
        metric = "WER" if cat == "speech-to-text" else "ELO"
        lines += [f"### {cat.replace('-', ' ').title()}", "",
                  f"| # | Model | {metric} | Provider |",
                  "|---|-------|-------|----------|"]
        for m in models:
            lines.append(f"| {m.get('rank', '—')} | {m['model_name']} | {_format_score(cat, m['elo_score'])} | {m.get('provider', '—')} |")
        lines.append("")

    path.write_text("\n".join(lines))
    print(f"  Report: {path}", file=sys.stderr)
    return str(path)


def scan(force: bool = False, dry_run: bool = False) -> dict:
    """Run the full scan pipeline."""
    start = time.time()
    conn = init_db()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    print(f"[{today}] AI Landscape scan starting...", file=sys.stderr)

    # Collect fresh data if needed
    has_data = conn.execute("SELECT COUNT(*) FROM ai_models WHERE date = ?",
                           (today,)).fetchone()[0] > 0
    if force or not has_data:
        print("  Collecting fresh data...", file=sys.stderr)
        _collect_all(conn, today)

    # Get current and previous rankings
    current = _get_rankings(conn, today)
    if not current:
        conn.close()
        return {"scan_date": today, "has_changes": False,
                "summary": "No data collected — check your internet connection"}

    row = conn.execute("SELECT DISTINCT date FROM ai_models WHERE date < ? "
                       "ORDER BY date DESC LIMIT 1", (today,)).fetchone()
    prev_date = row[0] if row else None
    previous = _get_rankings(conn, prev_date) if prev_date else {}

    # Detect changes
    changes = _detect_changes(current, previous)
    duration = time.time() - start

    # Build summary
    leaders = [c for c in changes if c["type"] == "new_leader"]
    new = [c for c in changes if c["type"] == "new_model"]
    shifts = [c for c in changes if c["type"] == "elo_shift"]

    parts = []
    if leaders:
        parts.extend(f"New #1 in {c['category']}: {c['detail']}" for c in leaders)
    if new:
        parts.append(f"{len(new)} new model(s) in top rankings")
    if shifts:
        parts.append(f"{len(shifts)} significant score shift(s)")
    summary = "; ".join(parts) if parts else "No significant changes detected."

    result = {
        "scan_date": today, "compared_to": prev_date,
        "has_changes": len(changes) > 0, "summary": summary,
        "changes": changes, "categories_scanned": list(current.keys()),
        "total_models": sum(len(v) for v in current.values()),
        "duration_seconds": round(duration, 1),
    }

    if changes:
        cats = sorted(set(c["category"] for c in changes))
        result["recommendation"] = f"Run: /update-ai-docs {' '.join(cats)}"

    if not dry_run:
        write_scan_log(conn, today, "daily_scan", ",".join(current.keys()),
                       len(new), len(leaders) + len(shifts), summary, duration)
        OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUTPUT_PATH.write_text(json.dumps(result, indent=2, default=str))
        _write_report(today, current, changes, prev_date)

    conn.close()
    print(f"[{today}] Done: {summary} ({duration:.1f}s)", file=sys.stderr)
    return result


def main():
    parser = argparse.ArgumentParser(description="AI Landscape Scanner")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = scan(force=args.force, dry_run=args.dry_run)
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
