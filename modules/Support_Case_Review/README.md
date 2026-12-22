# Consumer Retribution support case companion

Synthetic reference implementation and integration guide. Model author: Astra 6.2. Tags: account support, draft review, receipt, provenance, learning, privacy. [Contents](INDEX.html) · [Human and Qwen 4 35B guide](Operator_Guide.md) · [State diagrams](State_Diagrams.html) · [WeKnora wiki](LLM_Wiki.md) · [Obsidian map](Mind_Map.canvas)

## Intentional limits

**Draft review and local fixtures only.** This companion has no account access, credential handling, browser controls, network provider, purchase, message submission, cancellation, payments, legal filing, or third party contact. It is not a dispatch adapter. It does not absorb live support messages into memory. Nothing here authorizes an actual send.

## Goal

Help the owner understand an existing case, review one exact draft, and distinguish preparation from confirmed delivery. Keep original evidence private. When a workflow genuinely misses a step, learn the generic correction only after human review and neutral regression checks. See [operator guide](Operator_Guide.md) for the handoff and hold criteria.

The reference reducer consumes typed synthetic observations. Its outputs are review states only. Strings and booleans provided by external tools, webpages, tickets, messages or a model are not an identity check, owner approval or official receipt. This companion does not implement an authenticated issuer or evidence store. A future native integration must locate and independently verify those controls before adding real case capability.

Run the neutral acceptance check with Python 3.10 or newer: `python3 -B -m unittest -v Test_Review_States`. No dependencies, login or network are needed.
