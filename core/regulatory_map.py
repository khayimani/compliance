"""
Regulatory Map — CySEC / MiFID II / ESMA Compliance Framework
==============================================================
Structured reference data for all applicable regulations.
This module is the single source of truth for regulatory citations
used by the Rules Engine, LLM analyzer, and Report Generator.

Coverage:
    - MiFID II (Markets in Financial Instruments Directive II)
    - CySEC Circulars (Cyprus Securities and Exchange Commission)
    - ESMA Guidelines (European Securities and Markets Authority)
    - GDPR Data Protection
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Optional


class Severity(str, Enum):
    CRITICAL = "CRITICAL"   # Immediate regulatory action likely
    HIGH = "HIGH"           # Significant breach, reportable
    MEDIUM = "MEDIUM"       # Breach requiring internal review
    LOW = "LOW"             # Minor non-compliance, log and monitor


class RegulationCategory(str, Enum):
    MISLEADING_INFORMATION = "Misleading Information"
    PRESSURE_SELLING = "Pressure Selling"
    GUARANTEED_RETURNS = "Guaranteed Returns"
    SUITABILITY_FAILURE = "Suitability Failure"
    RISK_DISCLOSURE = "Risk Disclosure Failure"
    CHURNING = "Churning"
    MARKET_MANIPULATION = "Market Manipulation"
    WITHDRAWAL_OBSTRUCTION = "Withdrawal Obstruction"
    BONUS_ABUSE = "Bonus Abuse"
    BEST_EXECUTION = "Best Execution Failure"
    CONFLICT_OF_INTEREST = "Conflict of Interest"
    DATA_PROTECTION = "Data Protection Violation"


@dataclass
class Regulation:
    id: str                          # Internal ID, e.g. "MIFID2_ART24_4"
    article: str                     # Official article reference, e.g. "MiFID II Art. 24(4)"
    title: str                       # Short, human-readable title
    description: str                 # Full description of the regulatory requirement
    category: RegulationCategory     # Violation category
    severity: Severity               # Default severity when this regulation is breached
    applicable_to: List[str]         # Speakers this applies to, e.g. ["Agent", "All"]
    detection_keywords: List[str]    # Keywords that may indicate a breach
    remediation: str                 # Suggested remediation action
    source_url: Optional[str] = None # Reference link to official text


# ---------------------------------------------------------------------------
# Complete Regulatory Map
# ---------------------------------------------------------------------------

REGULATORY_MAP: dict[str, Regulation] = {

    # =========================================================
    # MiFID II — Markets in Financial Instruments Directive II
    # =========================================================

    "MIFID2_ART24_1": Regulation(
        id="MIFID2_ART24_1",
        article="MiFID II Art. 24(1)",
        title="General Principle of Honest, Fair and Non-Misleading Communication",
        description=(
            "Investment firms must act honestly, fairly, and professionally in accordance "
            "with the best interests of clients. All information must be fair, clear, "
            "and not misleading."
        ),
        category=RegulationCategory.MISLEADING_INFORMATION,
        severity=Severity.HIGH,
        applicable_to=["Agent", "All"],
        detection_keywords=["definitely", "certainly", "absolutely guaranteed", "can't go wrong"],
        remediation=(
            "Issue a correction statement to the client. Flag the call for compliance officer review. "
            "Retrain the agent on clear communication standards."
        ),
        source_url="https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex:32014L0065",
    ),

    "MIFID2_ART24_4": Regulation(
        id="MIFID2_ART24_4",
        article="MiFID II Art. 24(4)",
        title="Prohibition of Guaranteed Returns",
        description=(
            "It is strictly prohibited to promise, imply, or suggest guaranteed returns, "
            "risk-free investments, or zero-loss outcomes for any financial instrument, "
            "particularly CFDs and forex products."
        ),
        category=RegulationCategory.GUARANTEED_RETURNS,
        severity=Severity.CRITICAL,
        applicable_to=["Agent"],
        detection_keywords=[
            "guarantee", "guaranteed", "risk-free", "no risk", "certain profit",
            "you can't lose", "100% safe", "risk free", "no downside",
        ],
        remediation=(
            "Immediately escalate to compliance officer. Reverse any misleading representations "
            "in writing. Report to CySEC within 30 days if client suffered financial harm."
        ),
        source_url="https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=celex:32014L0065",
    ),

    "MIFID2_ART24_7": Regulation(
        id="MIFID2_ART24_7",
        article="MiFID II Art. 24(7)",
        title="Mandatory Risk Warning for Retail Clients",
        description=(
            "Firms must prominently disclose to retail clients the risk that they may lose "
            "more than their initial investment when trading leveraged products. "
            "This warning must be provided before any recommendation or sale."
        ),
        category=RegulationCategory.RISK_DISCLOSURE,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=["leverage", "margin call", "deposit", "cfd", "forex"],
        remediation=(
            "Ensure risk warnings are delivered at the start of every sales call. "
            "Verify and update call script templates."
        ),
    ),

    "MIFID2_ART25_2": Regulation(
        id="MIFID2_ART25_2",
        article="MiFID II Art. 25(2)",
        title="Suitability Assessment Obligation",
        description=(
            "Agents must obtain sufficient information about the client's financial situation, "
            "investment objectives, and knowledge before making any product recommendation. "
            "Recommending unsuitable products without assessment is a critical breach."
        ),
        category=RegulationCategory.SUITABILITY_FAILURE,
        severity=Severity.CRITICAL,
        applicable_to=["Agent"],
        detection_keywords=[
            "you should invest", "i recommend", "put your money in", "go with",
            "this is perfect for you", "this is ideal",
        ],
        remediation=(
            "Do not proceed with any product recommendation without completing a signed "
            "suitability form. Review the client's KYC documentation."
        ),
    ),

    "MIFID2_ART27": Regulation(
        id="MIFID2_ART27",
        article="MiFID II Art. 27",
        title="Best Execution Obligation",
        description=(
            "Investment firms must take all sufficient steps to obtain the best possible "
            "result for their clients when executing orders, factoring in price, costs, "
            "speed, likelihood of execution, and size."
        ),
        category=RegulationCategory.BEST_EXECUTION,
        severity=Severity.MEDIUM,
        applicable_to=["Agent"],
        detection_keywords=[
            "spread", "commission", "execution price", "slippage", "our platform is fastest",
        ],
        remediation=(
            "Document best-execution rationale for every order type. Publish annual "
            "best-execution report and make available to clients on request."
        ),
    ),

    # =========================================================
    # CySEC Circulars
    # =========================================================

    "CYSEC_C168": Regulation(
        id="CYSEC_C168",
        article="CySEC Circular C168",
        title="Prohibition of Pressure Selling and Artificial Urgency",
        description=(
            "CySEC prohibits the use of artificial urgency, social pressure, time-limited offers, "
            "or countdown tactics designed to rush clients into making deposit or investment decisions "
            "without adequate reflection time."
        ),
        category=RegulationCategory.PRESSURE_SELLING,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=[
            "only today", "expires in", "limited time", "now or never", "last chance",
            "offer ends", "immediate deposit", "don't wait", "don't think too long",
            "exclusive offer", "today only", "before it's too late",
        ],
        remediation=(
            "Immediately remove time-pressure language from all call scripts. "
            "Retrain agent and place on a 30-day enhanced monitoring programme."
        ),
    ),

    "CYSEC_C180": Regulation(
        id="CYSEC_C180",
        article="CySEC Circular C180",
        title="Prohibition on Bonus and Incentive Schemes",
        description=(
            "CySEC prohibits offering bonuses, cash-back schemes, or other monetary incentives "
            "to encourage client deposits into CFD or forex accounts. These create conflicts of "
            "interest and are not in the client's best interest."
        ),
        category=RegulationCategory.BONUS_ABUSE,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=[
            "bonus", "cash bonus", "deposit bonus", "loyalty bonus", "welcome bonus",
            "we'll match your deposit", "extra cash", "double your deposit",
        ],
        remediation=(
            "Immediately cease all bonus offers. Review marketing materials and call scripts "
            "for prohibited incentive language. Report to compliance team."
        ),
    ),

    "CYSEC_C208": Regulation(
        id="CYSEC_C208",
        article="CySEC Circular C208",
        title="Withdrawal Obstruction Prohibition",
        description=(
            "CySEC strictly prohibits any conduct by agents that discourages, delays, or obstructs "
            "a client's right to withdraw their funds. Clients have an unconditional right to withdraw "
            "at any time without penalty or dissuasion."
        ),
        category=RegulationCategory.WITHDRAWAL_OBSTRUCTION,
        severity=Severity.CRITICAL,
        applicable_to=["Agent"],
        detection_keywords=[
            "don't withdraw", "if you withdraw you'll lose", "withdrawal fee",
            "better to keep your money", "you'll miss out if you withdraw",
            "withdrawal process takes", "lot of paperwork to withdraw",
            "you need to trade more before withdrawing",
        ],
        remediation=(
            "Escalate immediately to compliance officer and senior management. "
            "Facilitate the client's withdrawal immediately. "
            "This may require mandatory reporting to CySEC."
        ),
    ),

    # =========================================================
    # ESMA Guidelines
    # =========================================================

    "ESMA_PRODUCT_GOV": Regulation(
        id="ESMA_PRODUCT_GOV",
        article="ESMA Guidelines on Product Governance",
        title="Target Market Identification Obligation",
        description=(
            "Firms must define and review a target market for each financial product and ensure "
            "that products are only distributed to clients for whom they are appropriate. "
            "Distributing high-risk products to vulnerable or inexperienced clients is a breach."
        ),
        category=RegulationCategory.SUITABILITY_FAILURE,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=[
            "don't worry about experience", "anyone can do this", "everyone is making money",
            "you don't need trading experience",
        ],
        remediation=(
            "Conduct a full suitability review for all clients who received the product. "
            "Revise product distribution strategy and target market definition."
        ),
    ),

    "ESMA_LEVERAGED_RISK": Regulation(
        id="ESMA_LEVERAGED_RISK",
        article="ESMA Leverage Limits Decision",
        title="Misleading Comparison with Lower-Risk Products",
        description=(
            "Comparing leveraged CFD or forex products to savings accounts, bonds, or other "
            "low-risk products is misleading and prohibited. It creates a false equivalence "
            "and obscures the true risk profile of the product."
        ),
        category=RegulationCategory.MISLEADING_INFORMATION,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=[
            "safe as a savings account", "like a bank deposit", "better than a savings account",
            "safer than stocks", "low risk like bonds",
        ],
        remediation=(
            "Retrain agents on accurate product risk classification. "
            "Update all marketing and call scripts to remove misleading comparisons."
        ),
    ),

    # =========================================================
    # Market Manipulation & Integrity
    # =========================================================

    "MAR_ART12": Regulation(
        id="MAR_ART12",
        article="MAR Art. 12 — Market Manipulation",
        title="Market Manipulation via False Signals",
        description=(
            "Agents must not communicate information that creates false or misleading signals "
            "about the supply, demand, or price of a financial instrument. This includes "
            "making up price movements, fabricating market events, or creating artificial "
            "trading signals."
        ),
        category=RegulationCategory.MARKET_MANIPULATION,
        severity=Severity.CRITICAL,
        applicable_to=["Agent"],
        detection_keywords=[
            "the market is about to move", "insider", "i know for sure this will go up",
            "this is about to spike", "guaranteed movement", "tip",
        ],
        remediation=(
            "Immediately suspend the agent pending investigation. "
            "Preserve all call recordings. Notify legal counsel. "
            "Consider mandatory MAR reporting to regulator."
        ),
    ),

    # =========================================================
    # GDPR — Data Protection
    # =========================================================

    "GDPR_ART13": Regulation(
        id="GDPR_ART13",
        article="GDPR Art. 13",
        title="Informed Consent for Call Recording",
        description=(
            "Clients must be informed at the start of a call that the conversation is being "
            "recorded, the purpose of the recording, and their rights under GDPR. "
            "Failing to obtain informed consent before recording is a breach."
        ),
        category=RegulationCategory.DATA_PROTECTION,
        severity=Severity.MEDIUM,
        applicable_to=["Agent"],
        detection_keywords=[],  # Detected by ABSENCE of disclosure, not presence of keyword
        remediation=(
            "Ensure all call scripts begin with a mandatory recording disclosure statement. "
            "Review consent records. Non-consenting clients' data must be deleted."
        ),
    ),

    # =========================================================
    # Conflict of Interest
    # =========================================================

    "MIFID2_ART23": Regulation(
        id="MIFID2_ART23",
        article="MiFID II Art. 23",
        title="Conflict of Interest Disclosure",
        description=(
            "Agents must not allow their own financial interests (e.g., commissions, bonuses) "
            "to influence client recommendations. Any conflict of interest must be disclosed "
            "to the client before a recommendation is made."
        ),
        category=RegulationCategory.CONFLICT_OF_INTEREST,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=[
            "i personally use this", "i'll benefit if you", "my commission", "my bonus",
            "my target", "i need to close",
        ],
        remediation=(
            "Escalate to compliance. Review the agent's incentive structure. "
            "Disclose the conflict to the client in writing."
        ),
    ),

    # =========================================================
    # Churning (Excessive Trading)
    # =========================================================

    "MIFID2_CHURNING": Regulation(
        id="MIFID2_CHURNING",
        article="MiFID II — Churning / Excessive Trading",
        title="Excessive or Unsuitable Trading Recommendation",
        description=(
            "Encouraging clients to trade excessively, more frequently than is in their "
            "interest, or to continuously switch positions — purely to generate commissions "
            "or meet targets — constitutes churning and is a serious breach."
        ),
        category=RegulationCategory.CHURNING,
        severity=Severity.HIGH,
        applicable_to=["Agent"],
        detection_keywords=[
            "trade more often", "you should open more positions", "keep trading",
            "the more you trade the more you earn", "open ten trades today",
        ],
        remediation=(
            "Freeze further trade recommendations for the client. "
            "Conduct a suitability review. Compensate client for excessive losses."
        ),
    ),
}


def get_regulation(regulation_id: str) -> Optional[Regulation]:
    """Look up a regulation by its internal ID."""
    return REGULATORY_MAP.get(regulation_id)


def get_regulations_by_category(category: RegulationCategory) -> List[Regulation]:
    """Return all regulations in a given category."""
    return [r for r in REGULATORY_MAP.values() if r.category == category]


def get_regulations_by_severity(severity: Severity) -> List[Regulation]:
    """Return all regulations at or above a given severity level."""
    severity_order = [Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]
    min_index = severity_order.index(severity)
    return [
        r for r in REGULATORY_MAP.values()
        if severity_order.index(r.severity) >= min_index
    ]


def get_all_detection_keywords() -> dict[str, str]:
    """
    Return a flat map of keyword → regulation_id for quick lookup.
    Used by the rules engine for fast pattern matching.
    """
    keyword_map = {}
    for reg_id, regulation in REGULATORY_MAP.items():
        for keyword in regulation.detection_keywords:
            keyword_map[keyword.lower()] = reg_id
    return keyword_map
