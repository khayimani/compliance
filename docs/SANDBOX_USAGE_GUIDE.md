# Sandbox Usage Guide — CySEC Compliance Simulation Environment

The **Compliance Sandbox** is a deterministic testing environment designed to validate the `RiskAnalyzer` pipeline against 15 highly realistic simulated call transcripts. 

It allows you to explicitly prove that your rules engine, trained models, and LLM classifiers successfully detect standard industry breaches — without putting real client data at risk or requiring complex audio pipelines.

## 1. Running Simulations

The `sandbox/runner.py` script executes every scenario in `sandbox/scenarios.py` through the compliance rules engine. It calculates True Positives, False Positives, and outputs a human-readable or machine-readable JSON status report.

### Standard Output
Run the entire test suite and print a detailed CLI report:
```bash
python -m sandbox.runner
```

### JSON Output (For CI/CD)
To integrate the sandbox into an automated testing pipeline, output raw JSON:
```bash
python -m sandbox.runner --json
```

### Run a Single Scenario
If you're debugging a specific compliance rule (e.g., *Pressure Selling*), isolate that scenario:
```bash
python -m sandbox.runner --scenario S02
```

---

## 2. Understanding the Report Output

When you run `runner.py`, you'll receive a report detailing the hit rate for each compliance rule.

* **PASSED (✓)**: The analyzer correctly flagged the call *and* correctly identified the specific regulation breached.
* **FAILED (✗)**: The analyzer missed the breach entirely, flagged the wrong regulation, or threw a false positive on a clean call.

### Evaluating Metrics:
- **True Positives (TP)**: The analyzer correctly fired a flag for the expected regulation.
- **False Negative (FN)**: A real breach occurred in the transcript, but the analyzer missed it. (You need to adjust your `core.rules.py` or ML model weights).
- **False Positive (FP)**: The analyzer flagged a perfectly compliant statement as a breach.

---

## 3. Adding New Scenarios

To expand the sandbox's coverage, simply add a new `Scenario` object to the `ALL_SCENARIOS` list in `sandbox/scenarios.py`.

```python
    # S16 — An Example New Scenario 
    Scenario(
        id="S16", name="Your New Scenario Name",
        description="A short description of what this transcript simulates.",
        breach_type="Name of the Breach",
        expected_categories=["Category From Regulatory Map"],
        expected_regulations=["The Exact Regulation ID"],
        is_breach=True, # Will be expected to fire a flag
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Client", "Is this a good idea?", 0, 5),
            SimulatedSegment("Agent", "I guarantee you cannot lose money on this.", 5, 10),
        ], duration=10),
    ),
```

### Writing Good Mock Transcripts
- **Keep it brief**: 4-6 lines of dialogue is enough to simulate an isolated breach.
- **Test Edge Cases**: Write dialogue that uses synonyms or dances around a direct Keyword trigger to test the ML Layer. 
- **Include Negative Tests**: Remember to write `is_breach=False` scenarios with completely compliant dialogue to ensure your rules aren't being overly aggressive and creating False Positives.
