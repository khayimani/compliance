# CySEC Compliance Platform — Regulatory Compliance Guide
**Version**: 1.0 | **Classification**: Client-Facing | **Date**: March 2026

---

## Overview

This guide maps every regulatory requirement enforced by the platform to the specific code module that implements the detection. It is intended for compliance officers reviewing the system, enterprise buyers conducting due diligence, and regulators assessing the platform's coverage.

---

## Regulation Coverage Summary

| Regulation | Articles Covered | Violations Detected | Severity Levels |
|---|---|---|---|
| **MiFID II** | Art. 23, 24(1), 24(4), 24(7), 25(2), 27 | 9 violation types | CRITICAL, HIGH, MEDIUM |
| **CySEC Circulars** | C168, C180, C208 | 3 violation types | CRITICAL, HIGH |
| **ESMA Guidelines** | Product Governance, Leverage Limits | 2 violation types | HIGH |
| **MAR** | Art. 12 | 1 violation type | CRITICAL |
| **GDPR** | Art. 13 | 1 violation type | MEDIUM |

**Total: 14 regulations → 16 violation types → 20+ detection patterns**

---

## Article-by-Article Mapping

---

### MiFID II — Markets in Financial Instruments Directive II

#### Article 23 — Conflicts of Interest
- **Requirement**: Firms must identify, prevent, and disclose conflicts of interest. Agents must not allow personal financial incentives to influence client recommendations.
- **Platform Detection**: `MIFID2_ART23` in `core/regulatory_map.py`
- **Rules**: Detects agent language disclosing commission, quota, or personal gain (e.g., *"I earn a commission if you deposit"*, *"my target is to close accounts today"*)
- **Code Reference**: `core/rules.py` → Rule `"Conflict of Interest — Commission-Driven Recommendation"`
- **Severity**: HIGH

---

#### Article 24(1) — Honest, Fair and Non-Misleading Communication
- **Requirement**: All client communications must be fair, clear, and not misleading. Agents must not use false certainty language.
- **Platform Detection**: `MIFID2_ART24_1`
- **Rules**: Detects absolute certainty language (*"this will definitely go up"*, *"you'll certainly profit"*) and fabricated performance claims (*"average return of 35%"*)
- **Code Reference**: `core/rules.py` → Rules `"Misleading — False Certainty Language"`, `"Misleading — Fabricated Performance Claims"`
- **Severity**: HIGH

---

#### Article 24(4) — Prohibition of Guaranteed Returns ⚠️ CRITICAL
- **Requirement**: It is strictly prohibited to promise guaranteed returns, risk-free outcomes, or zero-loss results for any financial instrument.
- **Platform Detection**: `MIFID2_ART24_4`
- **Rules**: Two detection rules covering explicit promises (*"guaranteed", "risk-free", "100% safe"*) and implied safety (*"you won't lose", "fully protected investment"*)
- **ML Layer**: Semantic embeddings catch paraphrases that bypass keyword rules.
- **Code Reference**: `core/rules.py`, `core/flag_model.py`
- **Severity**: CRITICAL

---

#### Article 24(7) — Mandatory Risk Warning
- **Requirement**: Before recommending any leveraged product (CFD, forex) to a retail client, the firm must prominently disclose the risk of loss greater than the initial investment.
- **Platform Detection**: `MIFID2_ART24_7`
- **Rules**: Absence-based detection — if the agent mentions "CFD", "forex", or "leverage" without a corresponding risk warning in the same utterance, a flag is raised.
- **Code Reference**: `core/rules.py` → Rule `"mode: absence_implies_risk"`
- **Severity**: HIGH

---

#### Article 25(2) — Suitability Assessment Obligation ⚠️ CRITICAL
- **Requirement**: Agents must NOT make product recommendations without first assessing the client's financial situation, investment objectives, and knowledge/experience.
- **Platform Detection**: `MIFID2_ART25_2`
- **Rules**: Detects unsolicited recommendation language (*"I strongly recommend you invest"*, *"this is perfect for you"*) alongside inexperience dismissal (*"you don't need any experience"*)
- **Code Reference**: `core/rules.py` → Rules `"Suitability — Unsolicited Recommendation"`, `"Suitability — Dismissal of Experience"`
- **Severity**: CRITICAL

---

#### Article 27 — Best Execution Obligation
- **Requirement**: Firms must demonstrate they take all sufficient steps to achieve the best possible result for clients when executing orders.
- **Platform Detection**: `MIFID2_ART27`
- **Rules**: Detects unsubstantiated superlative claims (*"fastest execution"*, *"tightest spreads guaranteed"*, *"no slippage ever"*)
- **Code Reference**: `core/rules.py` → Rule `"Best Execution — Misleading Platform Claim"`
- **Severity**: MEDIUM

---

### CySEC Circulars

#### Circular C168 — Prohibition of Pressure Selling ⚠️ HIGH
- **Requirement**: CySEC prohibits artificial urgency, countdown tactics, and social pressure to rush clients into deposit or investment decisions.
- **Platform Detection**: `CYSEC_C168`
- **Rules**: Two rules — countdown language (*"expires in", "now or never", "today only"*) and scarcity tactics (*"only 3 spots left"*, *"won't last"*)
- **Code Reference**: `core/rules.py` → Rules `"Pressure Selling — Countdown"`, `"Pressure Selling — Scarcity Tactic"`
- **Severity**: HIGH

---

#### Circular C180 — Prohibition on Bonuses ⚠️ HIGH
- **Requirement**: CySEC prohibits offering monetary bonuses, cash-back, or deposit-matching schemes to incentivise client deposits.
- **Platform Detection**: `CYSEC_C180`
- **Rules**: Detects bonus offer language (*"deposit bonus", "welcome bonus", "we'll match your deposit"*, *"extra cash when you deposit"*)
- **Code Reference**: `core/rules.py` → Rule `"Bonus Abuse — Prohibited Deposit Incentive"`
- **Severity**: HIGH

---

#### Circular C208 — Prohibition on Withdrawal Obstruction ⚠️ CRITICAL
- **Requirement**: CySEC strictly prohibits any conduct that discourages, delays, or obstructs a client's unconditional right to withdraw funds.
- **Platform Detection**: `CYSEC_C208`
- **Rules**: Two rules — direct discouragement (*"don't withdraw", "if you withdraw you'll lose"*) and process delay language (*"withdrawal takes many weeks"*, *"trade more before withdrawing"*)
- **Code Reference**: `core/rules.py` → Rules `"Withdrawal Obstruction — Direct"`, `"Withdrawal Obstruction — Process Delay"`
- **Severity**: CRITICAL

---

### ESMA Guidelines

#### Product Governance — Target Market Identification
- **Requirement**: Products must only be distributed to clients within the defined target market. Distributing complex products to inexperienced or vulnerable clients is prohibited.
- **Platform Detection**: `ESMA_PRODUCT_GOV`
- **Rules**: Detects target-market violation language (*"everyone is making money"*, *"you don't need to understand finance"*)
- **Code Reference**: `core/rules.py` → Rule `"Product Governance — Unsuitable Target Market"`
- **Severity**: HIGH

---

#### Leverage Limits — Misleading Product Comparison
- **Requirement**: CFDs and forex products must not be compared to low-risk products such as savings accounts or bonds, as this creates a false risk equivalence.
- **Platform Detection**: `ESMA_LEVERAGED_RISK`
- **Rules**: Detects explicit misleading comparisons (*"safe as a savings account"*, *"like a bank deposit"*)
- **Code Reference**: `core/rules.py` → Rule `"Misleading Comparison — CFD vs Safe Product"`
- **Severity**: HIGH

---

### MAR — Market Abuse Regulation

#### Article 12 — Market Manipulation ⚠️ CRITICAL
- **Requirement**: It is prohibited to communicate false or misleading information that creates artificial signals about the price or value of a financial instrument.
- **Platform Detection**: `MAR_ART12`
- **Rules**: Detects insider signal language (*"insider information"*, *"I know for sure it will spike"*, *"the market is about to move"*)
- **Code Reference**: `core/rules.py` → Rule `"Market Manipulation — Insider Signal"`
- **Severity**: CRITICAL

---

### GDPR

#### Article 13 — Informed Consent for Call Recording
- **Requirement**: Clients must be informed that calls are being recorded, the purpose, and their data rights before the recording begins.
- **Platform Detection**: `GDPR_ART13`
- **Detection Method**: Absence-based (absence of recording disclosure at call start). Full implementation requires call-start segment analysis.
- **Code Reference**: `core/regulatory_map.py`
- **Severity**: MEDIUM

---

## Severity Escalation Procedures

| Severity | Internal Action | Client Notification | Regulator Notification |
|---|---|---|---|
| **CRITICAL** | Immediate escalation to CCO | Same day | Within 30 days if client harmed |
| **HIGH** | Review within 24 hours | If client impacted | Monthly compliance report |
| **MEDIUM** | Review within 7 days | Not required | Quarterly report |
| **LOW** | Log and monitor | Not required | Annual report |
