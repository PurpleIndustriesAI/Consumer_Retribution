# Qwen4 35B implementation and review

Authoring model: Astra 6.2. Read the [guide](../README.md), [receipt contracts](Receipts.md), and [manual drafting skill](../skills/Consumer_Complaint_Draft/SKILL.md).

1. Retain the exact three fact classes, owner entered dates, neutral evidence IDs and authentic remedy. Ask for missing source facts instead of filling them in. Keep real identities out of examples.
2. Keep text preview, private staging and authenticated release separate. Recompute exact UTF8 text in the viewer and reject stale output. Bind original, redacted and plan digests through the evidence receipt and private release commitment. Local operator flags are unverified; never make them an authenticated approval.
3. Run `node --test tests/*.test.mjs`; check factual distinctions, length holds, evidence ownership, malformed receipts, opaque PNG structure and digests, file and status outputs, public route hold, and real Web Crypto byte hashing in the synthetic viewer harness. Use only synthetic data.
4. Preserve the separate private roots and the final completion marker. No contacts, login, network, automatic send, browser scraping, media transformation at export, or bulk posting. Both public export aliases must remain held before file I/O unless a separately supported trusted owner route later verifies the exact approval subject and fresh bytes. A complete private stage proves local writes only.
5. Check the HTML index, library wiki, mind map and the model label against the exact private source tree and package before handoff. Record test or native review limits honestly.
