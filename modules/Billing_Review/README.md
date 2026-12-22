# Billing review

Model: Astra 6.2. This module checks source scope, review age, distinct invoice lines, compatible evidence, pending versus posted adjustments and separate allocation. It returns a private letter preview and a conservative reconciliation request when monetary proof is incomplete.

The included [directory](Synthetic_Directory.json) is fictional. Its hosts use the reserved example domain. Its route fields test validation only. No live corporate or government routes are included or verified by the software. A local declaration does not verify a person, account or recipient. Do not use the test record as a real filing.

Run `python -B -m unittest -q test_corporate_draft` in this directory. The pinned fixture directory uses a fixed example date. The tests use an explicit synthetic clock instead of bypassing the normal stale route hold. The other two [examples](Example_Neutral_Refund.json) and [pending adjustment](Example_Neutral_Pending_Adjustment.json) are source contract references only.
