import logging
import time
from typing import List
from .models import Transcript, AnalysisResult, RiskFlag
from .stt import STTEngine, MockSTTEngine
from .rules import RulesEngine
from .llm import LLMClient

logger = logging.getLogger("Analyzer")

class RiskAnalyzer:
    def __init__(self):
        # In production, swap with real STT engine config
        self.stt: STTEngine = MockSTTEngine()
        self.rules: RulesEngine = RulesEngine()
        self.llm: LLMClient = LLMClient()
    
    def process_file(self, filepath: str) -> AnalysisResult:
        logger.info(f"Analyzing file: {filepath}")
        
        # 1. Transcribe
        transcript = self.stt.transcribe(filepath)
        logger.info(f"Transcript generated. Duration: {transcript.duration}s")
        
        flags: List[RiskFlag] = []
        
        # 2. Rules Engine (Deterministic)
        rule_flags = self.rules.analyze(transcript)
        flags.extend(rule_flags)
        logger.info(f"Rules engine found {len(rule_flags)} issues.")
        
        # 3. LLM Engine (Probabilistic) - analyzing segments marked as risky or potentially tricky
        # For MVP: simple pass over suspicious segments not caught by rules, or refining rule flags
        # In a real system, we might chunk the whole transcript and feed it to LLM
        for segment in transcript.segments:
            if segment.speaker == "Agent":
                llm_flag = self.llm.analyze_context(segment.text, segment.speaker)
                if llm_flag:
                    # Enrich flag with timestamps from segment
                    llm_flag.timestamp_start = segment.start
                    llm_flag.timestamp_end = segment.end
                    flags.append(llm_flag)

        # 4. Filter duplicates or merge overlapping flags
        # (Naive implementation for now)
        unique_flags = {f.transcript_excerpt: f for f in flags}.values()
        
        result = AnalysisResult(
            flags=list(unique_flags),
            metadata={
                "processed_at": time.time(),
                "file": filepath,
                "engine_version": "0.1.0"
            }
        )
        
        return result
