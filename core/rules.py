import re
import logging
from typing import List
from .models import Transcript, RiskFlag

logger = logging.getLogger("RulesEngine")

class RulesEngine:
    def __init__(self):
        # Initial set of rules - will be expanded/loaded from config later
        self.rules = [
            {
                "category": "Guaranteed Returns",
                "pattern": r"(guarantee|guaranteed|risk-free|no risk|certain profit)",
                "regulation": "MiFID II Art. 24(4)",
                "explanation": "Promising guaranteed returns or zero risk is strictly prohibited."
            },
            {
                "category": "Pressure Selling",
                "pattern": r"(now or never|expires in \d+ minutes|limited time offer|immediate deposit)",
                "regulation": "CySEC Circular C168",
                "explanation": "Creating false urgency to pressure client into depositing."
            },
            {
               "category": "Misleading Comparison",
               "pattern": r"(savings account|safe as bank)",
               "regulation": "ESMA Guidelines",
               "explanation": "Comparing high-risk CFDs to safe savings accounts is misleading."
            }
        ]
    
    def analyze(self, transcript: Transcript) -> List[RiskFlag]:
        flags = []
        for segment in transcript.segments:
            # Only analyze Agent speech for now
            if segment.speaker == "Agent":
                for rule in self.rules:
                    match = re.search(rule["pattern"], segment.text, re.IGNORECASE)
                    if match:
                        logger.info(f"Rule match: {rule['category']} in segment {segment.text}")
                        flag = RiskFlag(
                            category=rule["category"],
                            confidence=1.0, # Deterministic rules have high confidence if matched
                            transcript_excerpt=segment.text,
                            timestamp_start=segment.start,
                            timestamp_end=segment.end,
                            regulation_reference=rule["regulation"],
                            explanation=rule["explanation"],
                            source="Rules"
                        )
                        flags.append(flag)
        return flags
