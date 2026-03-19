"""
Sandbox Runner — Executes All Scenarios Through the Full Analysis Pipeline
==========================================================================
Runs every scenario from sandbox.scenarios through the RulesEngine
and computes precision/recall per scenario for validation purposes.

Does NOT require real audio files — uses in-memory SimulatedTranscript objects.

Usage:
    python -m sandbox.runner
    python -m sandbox.runner --scenario S01
    python -m sandbox.runner --json   # Machine-readable output
"""

import sys
import json
import argparse
import logging
from dataclasses import dataclass, field
from typing import List, Optional

from core.rules import RulesEngine
from sandbox.scenarios import ALL_SCENARIOS, Scenario

logging.basicConfig(level=logging.WARNING)  # Suppress engine noise during simulation
logger = logging.getLogger("SandboxRunner")


@dataclass
class ScenarioResult:
    scenario_id: str
    scenario_name: str
    is_breach: bool
    expected_categories: List[str]
    detected_categories: List[str]
    expected_regulations: List[str]
    detected_regulations: List[str]
    flags_detected: int
    true_positives: int        # Expected categories that were detected
    false_negatives: int       # Expected categories that were missed
    false_positives: int       # Detected categories not in expected list
    passed: bool               # True if all expected categories were detected (breach) or 0 flags (clean)
    flag_details: List[dict] = field(default_factory=list)


def _make_transcript_compat(sim_transcript):
    """
    Wrap a SimulatedTranscript to be compatible with the RulesEngine interface.
    The RulesEngine expects an object with a .segments list where each segment
    has .speaker, .text, .start, .end.
    """
    return sim_transcript  # SimulatedTranscript already matches the interface


def run_scenario(scenario: Scenario, engine: RulesEngine) -> ScenarioResult:
    """Run a single scenario through the rules engine and evaluate results."""
    flags = engine.analyze(_make_transcript_compat(scenario.transcript))

    detected_categories = list({f.category for f in flags})
    detected_regulations = list({f.regulation_reference for f in flags})

    if scenario.is_breach:
        expected_set = set(scenario.expected_categories)
        detected_set = set(detected_categories)
        tp = len(expected_set & detected_set)
        fn = len(expected_set - detected_set)
        fp = len(detected_set - expected_set)
        passed = tp == len(expected_set)  # All expected violations were caught
    else:
        # Clean call — must produce zero flags
        tp = 0
        fn = 0
        fp = len(flags)
        passed = len(flags) == 0

    return ScenarioResult(
        scenario_id=scenario.id,
        scenario_name=scenario.name,
        is_breach=scenario.is_breach,
        expected_categories=scenario.expected_categories,
        detected_categories=detected_categories,
        expected_regulations=scenario.expected_regulations,
        detected_regulations=detected_regulations,
        flags_detected=len(flags),
        true_positives=tp,
        false_negatives=fn,
        false_positives=fp,
        passed=passed,
        flag_details=[{
            "category": f.category,
            "regulation": f.regulation_reference,
            "confidence": f.confidence,
            "excerpt": f.transcript_excerpt[:80] + "..." if len(f.transcript_excerpt) > 80 else f.transcript_excerpt,
        } for f in flags],
    )


def run_all(scenario_id_filter: Optional[str] = None) -> List[ScenarioResult]:
    """Run all (or a filtered subset of) scenarios and return results."""
    engine = RulesEngine()
    scenarios = ALL_SCENARIOS

    if scenario_id_filter:
        scenarios = [s for s in scenarios if s.id == scenario_id_filter]
        if not scenarios:
            print(f"ERROR: No scenario found with id '{scenario_id_filter}'")
            sys.exit(1)

    results = []
    for scenario in scenarios:
        result = run_scenario(scenario, engine)
        results.append(result)

    return results


def print_results(results: List[ScenarioResult]):
    """Print a human-readable simulation report to stdout."""
    from sandbox.report import generate_report
    report = generate_report(results)
    print(report)


def print_json(results: List[ScenarioResult]):
    """Print machine-readable JSON output."""
    output = []
    for r in results:
        output.append({
            "id": r.scenario_id,
            "name": r.scenario_name,
            "passed": r.passed,
            "is_breach": r.is_breach,
            "flags_detected": r.flags_detected,
            "true_positives": r.true_positives,
            "false_negatives": r.false_negatives,
            "false_positives": r.false_positives,
            "expected_categories": r.expected_categories,
            "detected_categories": r.detected_categories,
            "flags": r.flag_details,
        })
    print(json.dumps(output, indent=2))


def main():
    parser = argparse.ArgumentParser(description="CySEC Compliance Sandbox Runner")
    parser.add_argument("--scenario", type=str, help="Run a specific scenario by ID (e.g. S01)")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    results = run_all(scenario_id_filter=args.scenario)

    if args.json:
        print_json(results)
    else:
        print_results(results)


if __name__ == "__main__":
    main()
