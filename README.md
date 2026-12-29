# signal-gtm-engine

▶️ **[Watch the 4-minute demo](https://www.loom.com/share/3fb827760a0c4cdd9f6d1635dc9c1168)**: live reply classification, code-enforced opt-out suppression, and eval results.

## Project Overview

Signal-Driven AI GTM Engine for a hypothetical HCM software company. It combines:

- Clay enrichment
- AI research and personalization
- Reply classification
- HubSpot CRM routing and attribution

## Target HCM ICP

### Primary ICP: Multi-location Healthcare (initial 20-company build)

- **Size:** 500–3,000 employees
- **Types:** Clinics, senior living, home health
- **Core pain:** Shift scheduling, credential tracking, overtime costs, high turnover
- **Personas:** See [Decision Makers](#decision-makers)

### Disqualification Rules

Exclude any account that matches one or more of the following:

- Fewer than 500 or more than 3,000 employees
- Government or VA hospitals
- Single-location practices

### Secondary Segments: Hourly / Deskless Verticals

| Vertical | Strongest Signals | Added Personas | Angle |
|----------|-------------------|----------------|-------|
| Manufacturing | New plant or acquisition; frontline hiring surge; strike or wage-and-hour suit | Plant Manager, VP Manufacturing, EHS Director | Accurate time and attendance, shift coverage, and labor compliance across plants |
| Logistics & Distribution | New distribution center or state; peak-season hiring surge; public understaffing | VP Distribution, DC/Warehouse General Manager, Director of Fleet/Transportation | Faster onboarding and overtime control across sites and shifts |
| Retail | New store openings; seasonal hiring surge; wage-and-hour or scheduling suit | VP Store Operations, Regional/District Manager | Consistent scheduling, pay rules, and onboarding across stores |
| Hospitality & Food Service | New locations or PE owner; continuous frontline hiring; tip or overtime claims | VP Restaurant/Hotel Operations, Franchise Owner/Operator, General Manager | High-volume hiring, tip and overtime accuracy, and shift coverage under high turnover |

## Decision Makers

| Persona | Role in Deal | Lead With |
|---------|--------------|-----------|
| CHRO / CPO | Executive sponsor; owns HR strategy and vendor direction | Retention, workforce visibility, one HR system across locations |
| VP HR / HR Director | Day-to-day champion; owns requirements and adoption | Less manual work, faster onboarding, consistent policies |
| CFO / VP Finance | Economic buyer; approves budget and business case | Labor cost control, overtime reduction, vendor consolidation |
| COO / VP Ops | Operational sponsor; owns staffing outcomes | Shift coverage, scheduling, manager time saved |
| VP / Director Payroll | Technical evaluator and process owner; can block the deal | Payroll accuracy, multi-state tax and pay rules, fewer off-cycle corrections |
| CIO / VP IT (prioritize CIO over CTO) | Technical approver; owns security and integration review | Integrations, data security, fewer systems to maintain |
| HRIS Director / Digital Transformation Officer (DTO) | System owner; leads evaluation and implementation | Data model, migration path, integrations, reporting |
| VP / Director TA | Functional influencer; owns hiring volume and speed | Time-to-fill, applicant drop-off, hire-to-onboard handoff |
| CNO (Healthcare only) | Clinical sponsor; owns nurse staffing | Nurse scheduling, credential tracking, overtime and agency reliance |

## 5 Buying Signals

| # | Signal | Why It Opens a Door | Call First / Then Bring In | Detection Source |
|---|--------|---------------------|----------------------------|------------------|
| 1 | New HR, IT, finance, or ops leader (first ~90 days) | Reviewing inherited systems. Open with discovery questions, not a rip-and-replace pitch. | **First:** New leader<br>**Then:** Peers, HRIS/Payroll Director | LinkedIn job changes, press releases |
| 2 | Merger, acquisition, or new PE owner | Multiple payrolls, HR systems, and policies to combine | **First:** CHRO, CFO<br>**Then:** CIO, VP Payroll, Digital Transformation | M&A/PE news, press releases, Crunchbase |
| 3 | New locations or states | More pay rules, schedules, and managers to keep consistent | **First:** COO/VP Ops, VP HR<br>**Then:** Payroll Director, CFO | Press releases, job posts in new states |
| 4 | Frontline hiring surge | Strains hiring, onboarding, scheduling, and retention | **First:** VP HR, VP/Director TA<br>**Then:** COO/VP Ops, CHRO | Careers page, job board velocity, LinkedIn headcount |
| 5 | Public operational pain (wage-and-hour suits, payroll errors, strikes, understaffing) | Problem is visible and costly | **First:** COO (staffing) or VP Payroll (pay issues)<br>**Then:** CHRO, CFO | Google News alerts, DOL/legal news |

## Reply Classifier

`03_reply_classifier/classify.py` labels one email reply, in any language, and returns JSON:

- **Category:** `interested`, `referral`, `not_interested`, `out_of_office`, `invalid_contact`, or `unsubscribe`
- **Routing:** next action, follow-up date, referral contact, and whether to suppress the address
- **Confidence:** 0 to 1. Below 0.7, the reply goes to `human_review`

Claude reads the text. Code handles bounces, suppression, dates, and next actions. Rules: [LABELING_RULES.md](03_reply_classifier/LABELING_RULES.md).

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Add `ANTHROPIC_API_KEY=...` to a `.env` file in the repo root.

### Run

```bash
# Classify one reply (1 API call)
python 03_reply_classifier/classify.py "Circle back in Q3."

# Offline tests for dates, bounces, suppression, and review rules (free, no API key)
python 03_reply_classifier/test_rules.py

# Score against the labeled test set (31 API calls, about $0.31)
python 03_reply_classifier/evaluate.py
```

### Latest scores

2026-12-28, `claude-opus-5-6`, low effort: **31/31 labeled replies correct on category, and 2/2 ambiguous replies sent to human review**. Full output: [eval_results.txt](03_reply_classifier/eval_results.txt).

The test set is small and made up, and the prompt was written with most of it in view. The score shows that the classifier follows the labeling rules, not how accurate it is on real replies. Two of the 33 replies are deliberately ambiguous: they are scored on reaching `human_review`, not on category.

### Design decisions

**Why is `invalid_contact` suppressed?**

If someone left the company, emailing that address either bounces, which hurts our domain's sender reputation, or reaches someone who isn't the buyer. So the code suppresses the address, not the account, and returns `replace_contact`, the cue to find who took over the role and add them as a new contact. A new leader is often the strongest buying signal in the account. If someone else replies from that inbox and says what they want, the reply is labeled by their request and the address stays active.

**Why does the code set `suppress` instead of the model?**

Suppression is a compliance rule that has to hold every time. Ignoring an opt-out violates CAN-SPAM, and repeated bounces hurt deliverability for the whole team. Models are probabilistic and can occasionally get a field wrong; code is deterministic. So the model does the judgment (what did this person mean?) and the code enforces the rule (if the category is `unsubscribe` or `invalid_contact`, always suppress). `test_rules.py` proves that rule holds in seconds, with no API cost, every time I change the code. If the model mislabels an opt-out, a keyword check in code still suppresses the address when the reply uses a clear English or Spanish opt-out phrase, and sends the reply to human review. The remaining risk is an opt-out that the keyword list does not cover, such as an indirect one or one in another language, and that the model also misreads with high confidence.

### What I changed after the first eval

The first version scored perfectly on my 30-reply test set, but reviewing the design showed a gap: I had dropped the confidence score, so nothing flagged the replies the model wasn't sure about, and its best guess was acted on automatically. In a real outbound program, a wrong call on an ambiguous reply could mean ignoring an interested buyer or emailing someone who wanted out.

So in commit 4d4c89e I added a confidence score (0–1) back to the output. Any reply below 0.7 is now marked `needs_review` and routed to `human_review` instead of being handled automatically, and I added test replies that should trigger it. The model handles the clear cases; a person handles the gray area.

Lesson: a perfect score on my own test set didn't prove the system was safe. Designing for the cases it gets wrong mattered more than the score.
