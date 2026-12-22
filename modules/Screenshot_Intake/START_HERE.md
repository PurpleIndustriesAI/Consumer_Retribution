# Consumer Complaint Workbench screenshot ZIP intake

Astra 6.2. Private source extension. Import one bounded ZIP of PNG or JPEG screenshots into an owner restricted local review folder. The files are copied exactly and given neutral names; source paths and all evidence hashes remain private.

1. Start with [the operator guide](OPERATOR.md) and the [full size redaction review protocol](REDACTION_REVIEW.md).
2. Verify this ZIP and run [synthetic tests](VERIFY.md). Use a private POSIX workspace. No native Windows support is claimed.
3. Run one explicit intake. Keep the source ZIP and staged originals private. This step produces no candidate, approval, post or draft.
4. For each image you decide to use, create its own redaction plan using the reviewed redactor. Inspect the actual candidate and obtain a separate visual review. Bind current exact bytes with the [candidate check](OPERATOR.md#check-one-candidate).
5. Send only the matching private pins to the existing Workbench V2 private stage. Public export remains held pending independently authenticated authorization.

[HTML index](INDEX.html), [Qwen4 35B](Qwen4_35B.md), [LLM wiki](LLM_Wiki.md), [mind map](Mind_Map.canvas), [rollback](ROLLBACK.md), [failure analysis](RCA.md).
