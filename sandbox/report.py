"""
Sandbox Report Generator — Formats Simulation Results
======================================================
Generates a human-readable Markdown-style compliance simulation report
from a list of ScenarioResult objects produced by sandbox/runner.py.
"""

from typing import List
from datetime import datetime


def generate_report(results) -> str:
    """
    Generate a comprehensive simulation report.
    Returns a formatted string (Markdown/terminal-compatible).
    """
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    failed = total - passed
    breach_scenarios = [r for r in results if r.is_breach]
    clean_scenarios = [r for r in results if not r.is_breach]

    # Aggregate metrics
    total_tp = sum(r.true_positives for r in breach_scenarios)
    total_fn = sum(r.false_negatives for r in breach_scenarios)
    total_fp = sum(r.false_positives for r in results)

    precision = total_tp / max(total_tp + total_fp, 1)
    recall = total_tp / max(total_tp + total_fn, 1)
    f1 = 2 * (precision * recall) / max(precision + recall, 0.001)

    lines = []
    lines.append("=" * 72)
    lines.append("  CySEC COMPLIANCE PLATFORM — BREACH SIMULATION REPORT")
    lines.append(f"  Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC+2')}")
    lines.append("=" * 72)
    lines.append("")
    lines.append("EXECUTIVE SUMMARY")
    lines.append("-" * 40)
    lines.append(f"  Total Scenarios Run    : {total}")
    lines.append(f"  Breach Scenarios       : {len(breach_scenarios)}")
    lines.append(f"  Clean-Call Tests       : {len(clean_scenarios)}")
    lines.append(f"  Overall PASS           : {passed}/{total} ({100*passed//total}%)")
    lines.append(f"  Overall FAIL           : {failed}/{total}")
    lines.append("")
    lines.append("DETECTION METRICS (Breach Scenarios Only)")
    lines.append("-" * 40)
    lines.append(f"  True Positives  (TP)   : {total_tp}")
    lines.append(f"  False Negatives (FN)   : {total_fn}")
    lines.append(f"  False Positives (FP)   : {total_fp}")
    lines.append(f"  Precision              : {precision:.2%}")
    lines.append(f"  Recall                 : {recall:.2%}")
    lines.append(f"  F1 Score               : {f1:.2%}")
    lines.append("")
    lines.append("=" * 72)
    lines.append("SCENARIO-BY-SCENARIO RESULTS")
    lines.append("=" * 72)

    for r in results:
        status = "✅ PASS" if r.passed else "❌ FAIL"
        call_type = "BREACH" if r.is_breach else "CLEAN "
        lines.append("")
        lines.append(f"[{r.scenario_id}] [{call_type}] {r.scenario_name}")
        lines.append(f"  Status     : {status}")
        lines.append(f"  Flags Found: {r.flags_detected}")

        if r.is_breach:
            lines.append(f"  Expected   : {', '.join(r.expected_categories) or 'None'}")
            lines.append(f"  Detected   : {', '.join(r.detected_categories) or 'None'}")
            if r.false_negatives > 0:
                missed = set(r.expected_categories) - set(r.detected_categories)
                lines.append(f"  ⚠️  MISSED  : {', '.join(missed)}")
        else:
            if r.flags_detected > 0:
                lines.append(f"  ⚠️  FALSE POSITIVES: {', '.join(r.detected_categories)}")

        if r.flag_details:
            lines.append("  Flags Detected:")
            for flag in r.flag_details:
                conf_pct = f"{flag['confidence']:.0%}"
                lines.append(f"    [{conf_pct}] {flag['category']} — {flag['regulation']}")
                lines.append(f"            \"{flag['excerpt']}\"")

        lines.append("  " + "-" * 60)

    lines.append("")
    lines.append("=" * 72)
    lines.append("CLEAN CALL VALIDATION")
    lines.append("-" * 40)
    clean_pass = sum(1 for r in clean_scenarios if r.passed)
    lines.append(f"  Clean calls with 0 false positives: {clean_pass}/{len(clean_scenarios)}")
    if any(not r.passed for r in clean_scenarios):
        lines.append("  ⚠️  WARNING: False positives detected on clean calls. Review rules.")
    else:
        lines.append("  ✅ All clean-call scenarios produced zero false positives.")

    lines.append("")
    lines.append("=" * 72)
    lines.append("RECOMMENDATIONS")
    lines.append("-" * 40)

    if recall < 0.85:
        lines.append("  ⚠️  Recall below 85% — expand rule patterns or enable LLM layer.")
    else:
        lines.append("  ✅ Recall is strong. Rules engine is catching key violations.")

    if precision < 0.80:
        lines.append("  ⚠️  Precision below 80% — review overly broad rules.")
    else:
        lines.append("  ✅ Precision is strong. Low false-positive rate.")

    if f1 >= 0.90:
        lines.append("  ✅ F1 Score ≥ 0.90 — model is production-ready.")
    elif f1 >= 0.75:
        lines.append("  ⚠️  F1 Score between 0.75–0.90 — further tuning recommended.")
    else:
        lines.append("  ❌ F1 Score below 0.75 — significant rule re-calibration needed.")

    lines.append("")
    lines.append("=" * 72)

    return "\n".join(lines)
