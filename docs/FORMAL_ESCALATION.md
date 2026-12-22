# Formal customer escalation

Model: Astra 6.2. A reusable writing pattern for a private complaint or support escalation. It prepares one draft for review. It does not choose or contact a recipient, transmit evidence, submit a complaint, or make a legal finding.

Start with the [two fictional examples](examples/FORMAL_ESCALATION_EXAMPLES.md), [review checklist](FORMAL_ESCALATION_CHECKS.md), or [agent skill](../skills/Formal_Escalation/SKILL.md).

## Build the letter from evidence

| Section | What belongs |
|---|---|
| Subject | State the disputed issue and the useful outcome: “Replacement unit and invoice review.” Omit identifiers and remedies that are still unproven. |
| Opening | In one or two first person sentences, state the unresolved problem, request escalation to the appropriate team, and say what you need. Explain prior ordinary support only if it helps the reader act. |
| Inventory | List only the affected services, products, quantities or billing lines. Identify what the account view, invoice or notice actually displays. Separate the notification observed from whether it was received or whether its notice was accurate. |
| Time and effort | Keep appointment windows, elapsed days, active calls or visits, and time estimates separate. Cite a log for documented active effort. If a time estimate is useful, use “about” and explain its basis. A window alone does not prove active work or uninterrupted waiting. |
| Requested remedies | Give each concrete action one line in a numbered list. Put the main remedy first. Ask for an itemized explanation before asking for any unproved credit, refund or amount. Tie each remedy to the issue it addresses. |
| Measured and target cost | Compare like periods and quantities. Confirm which amount is billed, paid, advertised, estimated, or still pending. Separate recurring charges, taxes, fees, one time items, temporary rates and credits. Check eligibility, service scope and expiry. Show a target as a request, not a promise or a proven entitlement. If the values are not comparable, ask for a matched itemized comparison instead of computing savings. |
| Timeline and records | Ask the provider or carrier to reconcile the relevant order, service, notice and billing records in date order. Name the exact discrepancy. A status such as “complete” records what the system displayed; it does not establish what a technician or representative did. Request only applicable records or an explanation through the verified private route. |
| Evidence and close | Say which supporting material is available, without claiming it is attached unless the exact attachment is approved and present. Ask for one named representative or case owner if it would reduce handoffs, and for a written resolution. Include a reply date only if the author chose it; say “Please reply by…” and treat it as a requested response date, not a legal deadline. If unreasonable or unavailable, ask when a written response can be expected. |

## Match each statement to what supports it

Use documented facts for what a record actually says. Keep firsthand observations in the author's voice. Attribute what someone else said. Mark estimates and unknowns as such. Never turn a discrepancy into an allegation about intent. “The account shows the visit as complete. I was home during the scheduled window and did not see a visit” states the two observations. “They invented a visit” asserts an intent and an event the record does not establish.

A promise, pending adjustment, posted credit and received refund are different events. For a money claim, establish the original line, applicable scope, conditions, and actual payment or posted adjustment with the appropriate records. Otherwise lead with the documented state and what still needs checking. “The account lists an adjustment as pending. Please confirm whether it posted and identify the line it applies to” is clearer than several disclaimers about what it is not.

Retain one version of each time estimate, date or paragraph of history. Put the full short chronology where it helps most. If an item is already in the fact summary, make the remedy list an action list instead of repeating the facts. Preserve uncertainty but say the same restriction once when one sentence is enough.

## Keep the letter private and direct

Use ordinary words, short paragraphs, first person and one respectful opening. Avoid unnecessary hyphens, em dashes and en dashes in authored prose. Rephrase instead of removing required punctuation. Preserve approved exact quotes, technical identifiers, labels, values, dates, and URLs including parameters and fragments. Review clickable text and target separately. Preserve exact source wording where you quote it.

An optional public post link belongs in a private escalation only if the owner explicitly authorizes that link for the intended recipient, it materially helps review, and the exact public content and link have passed a privacy check. Keep account links, case URLs, private screenshots, raw evidence, access parameters and identifiers out of examples and public materials. If a safe, authorized link is not available, omit it. Do not use a public post or its reach as pressure. No threats, pile ons, coordinated outreach, or contacting unrelated people.

Show the exact draft to the owner with any evidence questions outside it. The draft is not authorization to send. Any approved transmission is a separate action through a verified channel with exact wording, recipient, attachments and scope reviewed.

If a delivery result later shows an SMTP size rejection, keep it separate from the writing review. Use the [delivery failure fixture](SMTP_BOUNCE_SIZE_REVIEW.md). Confirm the result per recipient and do not retry from the old draft.

## Qwen4 35B and human readback

1. Extract fields into a private evidence checklist: issue, affected inventory, notification discrepancy, documented effort and estimate, matched cost period, timeline, remedies, attachments, and requested reply date.
2. Write the escalation from that checklist. Omit or qualify uncertain information. If a needed amount, status or authorization is missing, ask one specific question outside the draft.
3. Read the subject alone, then the body as the recipient. Remove duplicate facts, totals and vague complaints. Keep the requested action and written response clear.
4. Compare exact measures, units, periods, decimal values, literals, link targets and evidence against the private record. Ask for matched line items if terms materially differ. Treat requested dates and future expectations as requests or estimates.
5. Apply the [review checklist](FORMAL_ESCALATION_CHECKS.md) to the final rendered draft. Stay in draft mode. Do not browse case links, copy account details, select recipients or issue an approval.

For a contract specific dispute notice, use the separate [individual notice review](FORMAL_NOTICE_REVIEW.md). Verify the governing route and dates before treating a support escalation as a formal notice.
