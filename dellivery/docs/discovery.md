# Discovery

Source: the project brief as restated in the build prompt. The pilot pack (README, kickoff transcript,
data files) was not available while writing this; check it against these notes.

## Users
- Customers of D2C brands whose cash-on-delivery parcel failed on the first attempt (English, Hindi, Hinglish, Tamil).
- Operations staff who handle cases the agent cannot finish.
- Brands (about 2,000 on the platform), who may bring their own LLM key.

## Problem and current process
About 18% of COD shipments fail the first delivery attempt, and each return to origin costs about
Rs 150-200. The goal is to reach the customer, learn why, fix it and record the outcome in the TMS.
How this is handled today is not known from the brief; confirm from the kickoff transcript.

## Success metrics (denominator: shipments contacted)
- Rescued: confirmed reattempt, address update or prepaid switch. This is not proof of delivery.
- Resolution rate and average time to resolution.
- TMS write success, failed and unknown rates.
- Zero writes without customer confirmation (STOP opt-out excepted).
No baseline or target is given in the brief.

## Scope
NDR intake, four-language conversation, confirmed write-back, one reminder, opt-out, ops console,
browser chat, evaluation API, bring-your-own-key.

## Non-scope
Real WhatsApp or SMS sending, discounts or refunds, delivery routing, visual polish.

## Assumptions
- TMS response field names (unverified; see reports/FINAL_HANDOFF.md).
- Reattempts: today to 3 days ahead, no Sunday (as built previously; confirm in the pack).
- One server process.

## Risks
- Wrong field assumptions break intake or reconciliation on the live sandbox.
- Rules are tuned to sample phrasing, so accuracy on unseen messages will be lower.
- Customer messages are stored unmasked; names cannot be reliably masked before LLM calls.
