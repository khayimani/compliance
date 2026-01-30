import logging
import random
from typing import List, Optional
from .models import Transcript, RiskFlag

logger = logging.getLogger("LLMClient")

class LLMClient:
    def __init__(self, model_path: str = "llama-3-8b-quantized"):
        self.model_path = model_path
        logger.info(f"Initialized LLM client with model: {model_path}")

    def analyze_context(self, transcript_text: str, speaker: str) -> Optional[RiskFlag]:
        """
        Simulates LLM analysis. In production this would call a local vLLM endpoint.
        """
        # Simple simulation: detect phrases that imply pressure but aren't strictly blocked by regex
        lower_text = transcript_text.lower()
        
        if "special offer" in lower_text and "expires" in lower_text:
             # Let's say rules caught this but LLM adds nuance or confirms confidence
             return RiskFlag(
                category="Pressure Selling",
                confidence=0.85,
                transcript_excerpt=transcript_text,
                timestamp_start=0.0, # Placeholder, needs mapping back to segment
                timestamp_end=0.0,
                regulation_reference="MiFID II Art. 24",
                explanation="Agent is creating artificial scarcity to compel a deposit.",
                source="LLM"
            )
        
        # Default behavior: Uncertain
        return None
