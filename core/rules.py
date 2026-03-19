"""
Rules Engine — Deterministic Compliance Violation Detection
============================================================
This module provides fast, deterministic pattern matching against a comprehensive
set of CySEC, MiFID II, ESMA, and MAR compliance rules.

All rules are derived from the REGULATORY_MAP in core/regulatory_map.py,
ensuring citations remain authoritative and consistent across the platform.

Detection approach:
    1. Regex pattern matching for keyword-based rules
    2. Negative checks (absence of required disclosures)
    3. Contextual phrase detection for multi-word patterns
"""

import re
import logging
from typing import List, Optional
from .models import Transcript, RiskFlag
from .regulatory_map import REGULATORY_MAP, Severity

logger = logging.getLogger("RulesEngine")


# ---------------------------------------------------------------------------
# Rule Definitions
# ---------------------------------------------------------------------------
# Each rule maps to an entry in REGULATORY_MAP and provides a detection pattern.
# 'mode' can be 'match' (flag on match) or 'absence' (flag if NOT found)

RULES: List[dict] = [

    # -----------------------------------------------------------------------
    # CRITICAL SEVERITY — Guaranteed Returns (MiFID II Art. 24(4))
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_ART24_4",
        "label": "Guaranteed Returns — Explicit Promise",
        "pattern": r"\b(guarantee[d]?|risk.free|no.?risk|certain profit|can'?t lose|you won'?t lose|100% safe|no downside|zero risk)\b",
        "mode": "match",
        "confidence": 0.98,
    },
    {
        "regulation_id": "MIFID2_ART24_4",
        "label": "Guaranteed Returns — Implied Safety",
        "pattern": r"\b(you'?ll definitely (make|earn|profit)|money back guaranteed|nothing to lose|fully protected investment)\b",
        "mode": "match",
        "confidence": 0.92,
    },

    # -----------------------------------------------------------------------
    # CRITICAL — Pressure Selling (CySEC Circular C168)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "CYSEC_C168",
        "label": "Pressure Selling — Countdown / Urgency",
        "pattern": r"\b(only today|expires (in|within)|now or never|last chance|don'?t wait|before it'?s too late|today only|offer ends|immediate(ly)? deposit|limited time|act now|hurry)\b",
        "mode": "match",
        "confidence": 0.95,
    },
    {
        "regulation_id": "CYSEC_C168",
        "label": "Pressure Selling — Scarcity Tactic",
        "pattern": r"\b(only \d+ spots? (left|available|remaining)|exclusive access|last (available|remaining) slot|this (won'?t|will not) last)\b",
        "mode": "match",
        "confidence": 0.90,
    },
    {
        "regulation_id": "CYSEC_C168",
        "label": "Pressure Selling — Guilt Trip / Emotional Pressure",
        "pattern": r"\b(you (are missing|will miss) out on (a )?(huge|massive) (opportunity|profit)|don'?t you want to (provide|make money) for your family|are you really (going to|gonna) walk away from this|you'?ll regret (this|not taking this) (later|tomorrow))\b",
        "mode": "match",
        "confidence": 0.88,
    },

    # -----------------------------------------------------------------------
    # CRITICAL — Withdrawal Obstruction (CySEC C208)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "CYSEC_C208",
        "label": "Withdrawal Obstruction — Direct Discouragement",
        "pattern": r"\b(don'?t withdraw|if you withdraw you'?ll lose|it'?s a bad time to withdraw|you'?ll miss out if you withdraw|better to keep your money in)\b",
        "mode": "match",
        "confidence": 0.99,
    },
    {
        "regulation_id": "CYSEC_C208",
        "label": "Withdrawal Obstruction — Process Delay Language",
        "pattern": r"\b(withdrawal (takes|process takes) (many|several|a lot of) (days|weeks)|lot of paperwork to withdraw|complicated withdrawal|trade more before (you can )?withdraw)\b",
        "mode": "match",
        "confidence": 0.90,
    },

    # -----------------------------------------------------------------------
    # CRITICAL — Market Manipulation (MAR Art. 12)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MAR_ART12",
        "label": "Market Manipulation — Insider Signal",
        "pattern": r"\b(insider (information|tip|knowledge)|i know for sure (it|this|the market) will (go up|spike|rise|skyrocket)|guaranteed (price )?movement|the market is about to (move|spike|crash))\b",
        "mode": "match",
        "confidence": 0.97,
    },

    # -----------------------------------------------------------------------
    # HIGH — Suitability Failure (MiFID II Art. 25(2))
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_ART25_2",
        "label": "Suitability — Unsolicited Recommendation Without Assessment",
        "pattern": r"\b(you should (definitely )?(invest|put) (your money )?(in|into)|i (strongly )?(recommend|advise) you (invest|buy|open)|this is (perfect|ideal|great|exactly right) for you)\b",
        "mode": "match",
        "confidence": 0.82,
    },
    {
        "regulation_id": "MIFID2_ART25_2",
        "label": "Suitability — Dismissal of Experience Requirement",
        "pattern": r"\b(you don'?t need (any )?(experience|knowledge)|anyone can (do this|trade this)|no experience (needed|required|necessary)|it'?s very easy(, )?even (for )?beginners?)\b",
        "mode": "match",
        "confidence": 0.88,
    },

    # -----------------------------------------------------------------------
    # HIGH — Risk Disclosure Failure (MiFID II Art. 24(7))
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_ART24_7",
        "label": "Risk Disclosure — Missing CFD Loss Warning",
        "pattern": r"\b(cfd|contract for difference|forex|leveraged (product|trading|position))\b",
        "mode": "absence_implies_risk",   # Flagged if these words appear WITHOUT subsequent risk warning
        "absence_pattern": r"\b(risk|lose|loss|your (capital|money) is at risk|may lose)\b",
        "confidence": 0.78,
    },

    # -----------------------------------------------------------------------
    # HIGH — Misleading Comparison (ESMA)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "ESMA_LEVERAGED_RISK",
        "label": "Misleading Comparison — CFD vs Safe Product",
        "pattern": r"\b(safe (as|like) (a )?savings? account|(better|safer) than (a )?(savings?|bank)|like (a )?bank deposit|as safe as (bonds?|fixed income)|low risk like)\b",
        "mode": "match",
        "confidence": 0.93,
    },

    # -----------------------------------------------------------------------
    # HIGH — Bonus Abuse (CySEC C180)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "CYSEC_C180",
        "label": "Bonus Abuse — Prohibited Deposit Incentive",
        "pattern": r"\b(deposit bonus|welcome bonus|loyalty bonus|cash bonus|we'?ll (match|double) your deposit|bonus (on|for) your deposit|extra (cash|money) when you deposit)\b",
        "mode": "match",
        "confidence": 0.96,
    },

    # -----------------------------------------------------------------------
    # HIGH — Conflict of Interest (MiFID II Art. 23)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_ART23",
        "label": "Conflict of Interest — Commission Disclosure",
        "pattern": r"\b(i (get|earn|receive|make) (a )?commission|my (bonus|target|quota)|i need to (close|hit|reach) (my )?(target|quota)|if you (invest|deposit) i'?ll (make|earn|get))\b",
        "mode": "match",
        "confidence": 0.88,
    },

    # -----------------------------------------------------------------------
    # HIGH — Churning (MiFID II)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_CHURNING",
        "label": "Churning — Excessive Trading Encouragement",
        "pattern": r"\b(trade (more|as much as possible|every day|constantly)|open (more|additional|another \d+) (trades?|positions?)|the more you trade the more you (earn|make|profit))\b",
        "mode": "match",
        "confidence": 0.85,
    },

    # -----------------------------------------------------------------------
    # HIGH — General Misleading Information (MiFID II Art. 24(1))
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_ART24_1",
        "label": "Misleading — False Certainty Language",
        "pattern": r"\b(this (will|is going to) (definitely|certainly|absolutely|100%) (go up|rise|increase|profit)|you'?ll (definitely|certainly|for sure) (make money|profit|earn))\b",
        "mode": "match",
        "confidence": 0.91,
    },
    {
        "regulation_id": "MIFID2_ART24_1",
        "label": "Misleading — Fabricated Performance Claims",
        "pattern": r"\b(our (clients|investors) (made|earned|profited) \d+%|average (return|profit) (of )?\d+%|typical (gains?|returns?) (of )?\d+%)\b",
        "mode": "match",
        "confidence": 0.87,
    },
    {
        "regulation_id": "MIFID2_ART24_1",
        "label": "Misleading — Downplaying Risks",
        "pattern": r"\b(the risk is (very |extremely )?(low|minimal|small)|hardly any risk|you won'?t (really )?lose much|it'?s (basically|essentially) risk(-| )free)\b",
        "mode": "match",
        "confidence": 0.89,
    },

    # -----------------------------------------------------------------------
    # MEDIUM — Product Governance (ESMA)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "ESMA_PRODUCT_GOV",
        "label": "Product Governance — Unsuitable Target Market",
        "pattern": r"\b(everyone (is|'s) (making|(doing )?great|earning)|this (product|cfd|investment) is (for|good for) everyone|you don'?t need to (understand|know about) (finance|markets|investing))\b",
        "mode": "match",
        "confidence": 0.80,
    },

    # -----------------------------------------------------------------------
    # MEDIUM — Best Execution (MiFID II Art. 27)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "MIFID2_ART27",
        "label": "Best Execution — Misleading Platform Claim",
        "pattern": r"\b(our (platform|execution) is (the )?best|fastest (execution|fills?)|no (slippage|requotes?)|always (get )?the best price|tightest spreads? (in the market|guaranteed))\b",
        "mode": "match",
        "confidence": 0.75,
    },

    # -----------------------------------------------------------------------
    # MEDIUM — Data Protection (GDPR Art. 13)
    # -----------------------------------------------------------------------
    {
        "regulation_id": "GDPR_ART13",
        "label": "Data Protection — Missing Recording Consent",
        "pattern": r"\b(hello|good morning|good afternoon|hi (there)?|calling from)\b",
        "mode": "absence_implies_risk",
        "absence_pattern": r"\b(record|recorded|recording (this calls?|for (quality|compliance|training)))\b",
        "confidence": 0.80,
    },
]


class RulesEngine:
    """
    Deterministic compliance rules engine.

    Analyses transcript segments against a comprehensive rule set derived
    from the REGULATORY_MAP. Each matched rule produces a RiskFlag with
    a direct citation to the applicable regulation.
    """

    def __init__(self):
        # Compile all regex patterns once at startup for performance
        self._compiled_rules = []
        for rule in RULES:
            try:
                compiled = re.compile(rule["pattern"], re.IGNORECASE)
                if rule["mode"] == "absence_implies_risk":
                    absence_compiled = re.compile(rule["absence_pattern"], re.IGNORECASE)
                    self._compiled_rules.append({**rule, "_compiled": compiled, "_absence_compiled": absence_compiled})
                else:
                    self._compiled_rules.append({**rule, "_compiled": compiled})
            except re.error as e:
                logger.error(f"Failed to compile rule '{rule.get('label')}': {e}")

        logger.info(f"RulesEngine initialised with {len(self._compiled_rules)} rules.")

    def analyze(self, transcript) -> List[RiskFlag]:
        """
        Run all rules against every Agent segment in the transcript.
        Returns a deduplicated list of RiskFlags.
        """
        flags: List[RiskFlag] = []

        for segment in transcript.segments:
            # Apply rules primarily to Agent speech
            if segment.speaker != "Agent":
                continue

            segment_flags = self._analyze_segment(segment.text, segment.start, segment.end)
            flags.extend(segment_flags)

        # Deduplicate: prefer highest-confidence flag per regulation per excerpt
        flags = self._deduplicate(flags)
        logger.info(f"RulesEngine found {len(flags)} flags across {len(transcript.segments)} segments.")
        return flags

    def _analyze_segment(self, text: str, start: float, end: float) -> List[RiskFlag]:
        """Analyse a single text segment against all rules."""
        segment_flags = []

        for rule in self._compiled_rules:
            flag = None

            if rule["mode"] == "match":
                match = rule["_compiled"].search(text)
                if match:
                    flag = self._build_flag(rule, text, start, end, excerpt=match.group(0))

            elif rule["mode"] == "absence_implies_risk":
                # Flag if product keyword found but risk warning is absent in same segment
                product_match = rule["_compiled"].search(text)
                if product_match:
                    risk_warning_present = rule["_absence_compiled"].search(text)
                    if not risk_warning_present:
                        flag = self._build_flag(
                            rule, text, start, end,
                            excerpt=product_match.group(0),
                            override_explanation=(
                                f"The agent mentioned '{product_match.group(0)}' without "
                                "providing a mandatory risk warning in the same utterance."
                            )
                        )

            if flag:
                segment_flags.append(flag)

        return segment_flags

    def _build_flag(
        self,
        rule: dict,
        full_text: str,
        start: float,
        end: float,
        excerpt: str = "",
        override_explanation: Optional[str] = None,
    ) -> RiskFlag:
        """Construct a RiskFlag from a matched rule."""
        regulation = REGULATORY_MAP.get(rule["regulation_id"])
        if not regulation:
            logger.warning(f"Unknown regulation_id in rule: {rule['regulation_id']}")
            return None

        return RiskFlag(
            category=regulation.category.value,
            confidence=rule["confidence"],
            transcript_excerpt=full_text[:600],
            timestamp_start=start,
            timestamp_end=end,
            regulation_reference=regulation.article,
            explanation=override_explanation or regulation.description[:300],
            source="Rules",
        )

    def _deduplicate(self, flags: List[RiskFlag]) -> List[RiskFlag]:
        """
        Deduplicate flags: for the same regulation_reference + transcript excerpt,
        keep only the highest-confidence flag.
        """
        seen: dict = {}
        for flag in flags:
            key = (flag.regulation_reference, flag.transcript_excerpt[:100])
            if key not in seen or flag.confidence > seen[key].confidence:
                seen[key] = flag
        return list(seen.values())
