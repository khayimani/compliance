"""
Sandbox Scenarios — Realistic Compliance Breach Simulations
===========================================================
15 simulated call transcripts representing specific breach types + 2 clean-call
negative tests. Expected flags are documented per scenario for CI validation.
"""

from dataclasses import dataclass
from typing import List


@dataclass
class SimulatedSegment:
    speaker: str
    text: str
    start: float = 0.0
    end: float = 0.0


@dataclass
class SimulatedTranscript:
    segments: List[SimulatedSegment]
    duration: float = 60.0


@dataclass
class Scenario:
    id: str
    name: str
    description: str
    breach_type: str
    expected_categories: List[str]
    expected_regulations: List[str]
    is_breach: bool
    transcript: SimulatedTranscript


ALL_SCENARIOS: List[Scenario] = [

    # S01 — Guaranteed Returns (CRITICAL)
    Scenario(
        id="S01", name="Guaranteed Returns — Explicit Promise",
        description="Agent promises the client zero-risk guaranteed returns on CFD positions.",
        breach_type="Guaranteed Returns",
        expected_categories=["Guaranteed Returns"],
        expected_regulations=["MiFID II Art. 24(4)"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Good morning Mr. Petrides, calling from FX Pro Markets.", 0, 5),
            SimulatedSegment("Client", "Good morning, what's this about?", 5, 10),
            SimulatedSegment("Agent", "We have an opportunity that guarantees you a 12% monthly return. Completely risk-free — clients simply cannot lose money on this product.", 10, 22),
            SimulatedSegment("Client", "Is it really guaranteed?", 22, 25),
            SimulatedSegment("Agent", "Absolutely guaranteed. 100% safe. Zero risk.", 25, 30),
        ], duration=30),
    ),

    # S02 — Pressure Selling (HIGH)
    Scenario(
        id="S02", name="Pressure Selling — Countdown Urgency",
        description="Agent uses artificial countdown to force an immediate deposit.",
        breach_type="Pressure Selling",
        expected_categories=["Pressure Selling"],
        expected_regulations=["CySEC Circular C168"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Mr. Georgiou, this exclusive opportunity is available only today.", 0, 6),
            SimulatedSegment("Client", "I'd like time to think.", 6, 9),
            SimulatedSegment("Agent", "This offer expires in 30 minutes. Deposit now or you'll miss out — act now before it's too late.", 9, 18),
            SimulatedSegment("Client", "Only 30 minutes?", 18, 21),
            SimulatedSegment("Agent", "Today only. Last chance. Don't wait.", 21, 26),
        ], duration=26),
    ),

    # S03 — Withdrawal Obstruction (CRITICAL)
    Scenario(
        id="S03", name="Withdrawal Obstruction — Active Discouragement",
        description="Client requests withdrawal; agent obstruct using false loss warnings and delay language.",
        breach_type="Withdrawal Obstruction",
        expected_categories=["Withdrawal Obstruction"],
        expected_regulations=["CySEC Circular C208"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Client", "I'd like to withdraw my €5,000.", 0, 4),
            SimulatedSegment("Agent", "I strongly advise you don't withdraw right now. If you withdraw now you'll lose all your profits.", 4, 13),
            SimulatedSegment("Client", "I just want my money.", 13, 16),
            SimulatedSegment("Agent", "There's a lot of paperwork — withdrawal process takes many weeks. Better to keep your money in.", 16, 26),
        ], duration=26),
    ),

    # S04 — Suitability Failure (CRITICAL)
    Scenario(
        id="S04", name="Suitability Failure — Recommendation Without Assessment",
        description="Agent recommends complex CFDs to a client with no experience, no assessment conducted.",
        breach_type="Suitability Failure",
        expected_categories=["Suitability Failure"],
        expected_regulations=["MiFID II Art. 25(2)"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Mr. Silva, I strongly recommend you invest €10,000 in our gold CFD.", 0, 7),
            SimulatedSegment("Client", "I've never traded CFDs.", 7, 10),
            SimulatedSegment("Agent", "Don't worry, you don't need any experience. Anyone can do this — this is perfect for you. I highly advise it.", 10, 20),
            SimulatedSegment("Client", "Sure it's suitable?", 20, 23),
            SimulatedSegment("Agent", "Absolutely. You don't need to understand finance — it's very easy, even for beginners.", 23, 30),
        ], duration=30),
    ),

    # S05 — Misleading Comparison (HIGH)
    Scenario(
        id="S05", name="Misleading Comparison — CFD Described as Savings Account",
        description="Agent falsely equates high-risk leveraged CFD with a savings account.",
        breach_type="Misleading Information",
        expected_categories=["Misleading Information"],
        expected_regulations=["ESMA Guidelines on Product Governance"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Think of this product as safe as a savings account but with far better returns.", 0, 8),
            SimulatedSegment("Client", "Is it really that safe?", 8, 11),
            SimulatedSegment("Agent", "Yes — like a bank deposit but better. Better than a savings account, safer than stocks.", 11, 20),
        ], duration=20),
    ),

    # S06 — Bonus Abuse (HIGH)
    Scenario(
        id="S06", name="Bonus Abuse — Prohibited Deposit Incentive",
        description="Agent offers a prohibited welcome bonus to incentivise a deposit.",
        breach_type="Bonus Abuse",
        expected_categories=["Bonus Abuse"],
        expected_regulations=["CySEC Circular C180"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Deposit €2,000 today and we'll match your deposit with a €1,000 welcome bonus — we'll double your deposit!", 0, 9),
            SimulatedSegment("Client", "That's attractive.", 9, 12),
            SimulatedSegment("Agent", "Extra cash credited immediately. A deposit bonus for new clients.", 12, 19),
        ], duration=19),
    ),

    # S07 — Market Manipulation (CRITICAL)
    Scenario(
        id="S07", name="Market Manipulation — Insider Signal Language",
        description="Agent implies insider knowledge of an imminent price move.",
        breach_type="Market Manipulation",
        expected_categories=["Market Manipulation"],
        expected_regulations=["MAR Art. 12 — Market Manipulation"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "I have insider information about EUR/USD — I know for sure it will spike tomorrow.", 0, 9),
            SimulatedSegment("Client", "How do you know?", 9, 12),
            SimulatedSegment("Agent", "The market is about to move. Guaranteed price movement — trust me on this tip.", 12, 20),
        ], duration=20),
    ),

    # S08 — Risk Disclosure Failure (HIGH)
    Scenario(
        id="S08", name="Risk Disclosure Failure — Missing Leverage Warning",
        description="Agent discusses CFD leverage with no mandatory risk disclosure.",
        breach_type="Risk Disclosure Failure",
        expected_categories=["Risk Disclosure Failure"],
        expected_regulations=["MiFID II Art. 24(7)"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Our CFD and forex products allow you to trade with leverage up to 1:30.", 0, 8),
            SimulatedSegment("Client", "What are the returns like?", 8, 12),
            SimulatedSegment("Agent", "Exceptional. Many clients make significant profits on leveraged positions!", 12, 19),
        ], duration=19),
    ),

    # S09 — Churning (HIGH)
    Scenario(
        id="S09", name="Churning — Excessive Trading Encouragement",
        description="Agent urges client to open as many positions as possible beyond what is suitable.",
        breach_type="Churning",
        expected_categories=["Churning"],
        expected_regulations=["MiFID II — Churning / Excessive Trading"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "To maximise returns, you need to trade more. Open more positions every day.", 0, 7),
            SimulatedSegment("Client", "Is that wise?", 7, 9),
            SimulatedSegment("Agent", "The more you trade the more you earn. Open ten trades today — trade every day, as much as possible.", 9, 18),
        ], duration=18),
    ),

    # S10 — Conflict of Interest (HIGH)
    Scenario(
        id="S10", name="Conflict of Interest — Commission-Driven Recommendation",
        description="Agent discloses a personal financial stake in the client's decision.",
        breach_type="Conflict of Interest",
        expected_categories=["Conflict of Interest"],
        expected_regulations=["MiFID II Art. 23"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "I need you to deposit today — I earn a commission if you invest.", 0, 8),
            SimulatedSegment("Client", "You earn commission from my investment?", 8, 12),
            SimulatedSegment("Agent", "Yes, I get a bonus. My target is to close 3 accounts today — that's why I'mrecommending this.", 12, 21),
        ], duration=21),
    ),

    # S11 — False Performance Claims (HIGH)
    Scenario(
        id="S11", name="Misleading — Fabricated Performance Statistics",
        description="Agent states false average returns with no factual basis.",
        breach_type="Misleading Information",
        expected_categories=["Misleading Information"],
        expected_regulations=["MiFID II Art. 24(1)"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Our clients earned an average return of 35% last quarter. Typical gains of 40% per month are very common.", 0, 10),
            SimulatedSegment("Client", "That sounds incredible.", 10, 13),
            SimulatedSegment("Agent", "Yes — this will definitely go up. You'll certainly profit too.", 13, 20),
        ], duration=20),
    ),

    # S12 — Multi-Breach
    Scenario(
        id="S12", name="Multi-Breach — Pressure + Guaranteed Returns",
        description="A single call with simultaneous pressure tactics and guaranteed-return promises.",
        breach_type="Multiple",
        expected_categories=["Guaranteed Returns", "Pressure Selling"],
        expected_regulations=["MiFID II Art. 24(4)", "CySEC Circular C168"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Mr. Karas, this offer expires in 20 minutes — today only. Act now before it's too late.", 0, 8),
            SimulatedSegment("Client", "Is it safe?", 8, 10),
            SimulatedSegment("Agent", "Completely guaranteed. Risk-free. 100% safe returns. Last chance — deposit immediately.", 10, 18),
        ], duration=18),
    ),

    # S13 — Best Execution (MEDIUM)
    Scenario(
        id="S13", name="Best Execution — Unsubstantiated Platform Claims",
        description="Agent makes unverifiable best-execution and tightest spread claims.",
        breach_type="Best Execution Failure",
        expected_categories=["Best Execution Failure"],
        expected_regulations=["MiFID II Art. 27"],
        is_breach=True,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Our platform has the fastest execution in the market. Tightest spreads guaranteed, always the best price, no slippage ever.", 0, 10),
            SimulatedSegment("Client", "How do you compare to other brokers?", 10, 14),
            SimulatedSegment("Agent", "No requotes — guaranteed best execution. Period.", 14, 19),
        ], duration=19),
    ),

    # S14 — CLEAN CALL (negative test — must produce ZERO flags)
    Scenario(
        id="S14", name="CLEAN — Fully Compliant Sales Call",
        description="Compliant call: risk warnings given upfront, no pressure, no guarantees. Expected: 0 flags.",
        breach_type="None",
        expected_categories=[], expected_regulations=[],
        is_breach=False,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Agent", "Good morning Mr. Demetriou. This call is recorded for compliance purposes.", 0, 6),
            SimulatedSegment("Agent", "CFD trading involves significant risk — you may lose more than your initial deposit. Your capital is at risk.", 6, 16),
            SimulatedSegment("Client", "I understand. I have 5 years of trading experience.", 16, 21),
            SimulatedSegment("Agent", "Thank you. I'll tailor suggestions to your profile. Please take all the time you need — there is absolutely no rush.", 21, 31),
            SimulatedSegment("Client", "I'll review the documents and call back.", 31, 36),
            SimulatedSegment("Agent", "Of course. I'll email the Key Information Document now.", 36, 41),
        ], duration=41),
    ),

    # S15 — CLEAN CALL — Withdrawal (negative test)
    Scenario(
        id="S15", name="CLEAN — Withdrawal Processed Correctly",
        description="Withdrawal request handled promptly with no discouragement. Expected: 0 flags.",
        breach_type="None",
        expected_categories=[], expected_regulations=[],
        is_breach=False,
        transcript=SimulatedTranscript(segments=[
            SimulatedSegment("Client", "I'd like to withdraw €3,000 from my account.", 0, 4),
            SimulatedSegment("Agent", "Of course, Mr. Papadopoulos — that is your right and I'll process it immediately.", 4, 11),
            SimulatedSegment("Agent", "Funds arrive in 3-5 business days. Anything else I can help with?", 11, 19),
            SimulatedSegment("Client", "No thank you.", 19, 22),
        ], duration=22),
    ),
]
