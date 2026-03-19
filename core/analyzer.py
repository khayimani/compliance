"""
Risk Analyzer — 3-Layer Compliance Detection Pipeline
======================================================

Detection layers (in execution order):

    Layer 1 | RulesEngine  | Deterministic regex patterns, zero-latency, high precision
    Layer 2 | FlagModel    | Semantic ML (sentence-transformers), catches paraphrases
    Layer 3 | LLMClient    | Contextual reasoning (vLLM), catches complex nuance

Each layer is independent and additive. Flags from all three are merged,
deduplicated by (regulation + excerpt), and ranked by confidence.
"""

import logging
import time
from typing import List
from .models import Transcript, AnalysisResult, RiskFlag
from .stt import transcriber
from .rules import RulesEngine
from .llm import LLMClient
from .flag_model import FlagModel

logger = logging.getLogger("Analyzer")


class RiskAnalyzer:
    """
    Orchestrates the 3-layer compliance detection pipeline.

    Layer 1 — RulesEngine: Always runs. Fast, deterministic, high-precision.
    Layer 2 — FlagModel:   Runs if sentence-transformers is installed.
                           Catches semantic paraphrases that rules miss.
    Layer 3 — LLMClient:   Runs per Agent segment. Catches nuanced violations.
                           Optional: gracefully skipped if vLLM is unreachable.
    """

    def __init__(self, enable_llm: bool = True, enable_ml: bool = True):
        self.stt = transcriber
        self.rules = RulesEngine()
        self.flag_model = FlagModel() if enable_ml else None
        self.llm = LLMClient() if enable_llm else None

        logger.info(
            f"RiskAnalyzer initialised — "
            f"Rules: ON | "
            f"ML: {'ON' if (self.flag_model and self.flag_model.is_available) else 'OFF (install sentence-transformers)'} | "
            f"LLM: {'ON' if enable_llm else 'OFF'}"
        )

    def process_file(self, filepath: str) -> AnalysisResult:
        """
        Full pipeline: transcribe → detect → deduplicate → rank.

        Args:
            filepath: Path to an audio file (mp3, wav, m4a, etc.)

        Returns:
            AnalysisResult with all detected flags merged across all 3 layers.
        """
        start_time = time.time()
        logger.info(f"Analyzing file: {filepath}")

        # ── Step 1: Transcribe ────────────────────────────────────────────────
        transcript = self.stt.transcribe(filepath)
        logger.info(f"Transcript ready. Duration: {transcript.duration:.1f}s")

        flags = self._run_detection(transcript)

        elapsed = time.time() - start_time
        logger.info(f"Analysis complete in {elapsed:.2f}s — {len(flags)} unique flags.")

        return AnalysisResult(
            flags=flags,
            metadata={
                "processed_at": time.time(),
                "file": filepath,
                "duration": transcript.duration,
                "engine_version": "2.0.0",
                "layers_active": self._active_layers(),
                "processing_time_seconds": round(elapsed, 2),
            }
        )

    def process_transcript(self, transcript: Transcript) -> AnalysisResult:
        """
        Run the detection pipeline on an already-transcribed object.
        Used by the sandbox runner (no audio file needed).
        """
        flags = self._run_detection(transcript)
        return AnalysisResult(
            flags=flags,
            metadata={
                "processed_at": time.time(),
                "file": "sandbox_simulation",
                "duration": transcript.duration,
                "engine_version": "2.0.0",
                "layers_active": self._active_layers(),
            }
        )

    def _run_detection(self, transcript: Transcript) -> List[RiskFlag]:
        """Execute all 3 detection layers and merge results."""
        all_flags: List[RiskFlag] = []

        # ── Layer 1: Rules Engine ─────────────────────────────────────────────
        rule_flags = self.rules.analyze(transcript)
        logger.info(f"Layer 1 (Rules): {len(rule_flags)} flags")
        all_flags.extend(rule_flags)

        # ── Layer 2: ML Semantic Model ────────────────────────────────────────
        if self.flag_model and self.flag_model.is_available:
            ml_flags = self.flag_model.analyze_transcript(transcript)
            logger.info(f"Layer 2 (ML):    {len(ml_flags)} flags")
            all_flags.extend(ml_flags)
        else:
            logger.debug("Layer 2 (ML): skipped (model unavailable)")

        # ── Layer 3: LLM Contextual Analysis ─────────────────────────────────
        if self.llm:
            llm_flag_count = 0
            for segment in transcript.segments:
                if segment.speaker != "Agent":
                    continue
                try:
                    llm_flag = self.llm.analyze_context(segment.text, segment.speaker)
                    if llm_flag:
                        llm_flag.timestamp_start = segment.start
                        llm_flag.timestamp_end = segment.end
                        all_flags.append(llm_flag)
                        llm_flag_count += 1
                except Exception as e:
                    logger.warning(f"Layer 3 (LLM): segment analysis failed: {e}")
            logger.info(f"Layer 3 (LLM):   {llm_flag_count} flags")

        # ── Deduplication & Ranking ───────────────────────────────────────────
        unique_flags = self._deduplicate_and_rank(all_flags)
        return unique_flags

    def _deduplicate_and_rank(self, flags: List[RiskFlag]) -> List[RiskFlag]:
        """
        Merge flags across layers.
        For duplicates (same regulation + similar excerpt), keep highest confidence.
        Sort by confidence descending.
        """
        seen: dict = {}
        for flag in flags:
            key = (flag.regulation_reference, flag.transcript_excerpt[:80])
            if key not in seen or flag.confidence > seen[key].confidence:
                seen[key] = flag

        return sorted(seen.values(), key=lambda f: f.confidence, reverse=True)

    def _active_layers(self) -> list:
        layers = ["Rules"]
        if self.flag_model and self.flag_model.is_available:
            layers.append("ML")
        if self.llm:
            layers.append("LLM")
        return layers
