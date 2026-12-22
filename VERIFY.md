# Verify the source

Using Python 3.12 or newer, Node.js 22.13 or newer and a separately reviewed local Pillow environment, run:

    python -B tools/Verify_Source.py

The script runs fixed local synthetic test commands, verifies indexed local documentation and checks that module references are distinct. It installs nothing and needs no network. From a clean release extraction, separately compare SHA256SUMS.txt to the delivered release checksum. Do not edit or install files from an unexpected archive.

The support case companion adds 32 synthetic runtime checks. The Privacy Rights verifier checks 29 design specifications and Windows and POSIX path serialization fixtures. It does not exercise a Privacy Rights runtime or native Windows.

Synthetic acceptance verifies custody and stage boundaries, renderer formatting, evidence links, formula guards and failure behavior. It does not establish native Windows or macOS support, real redaction coverage, public approval or live directory routing.

The [SMTP size rejection fixture](docs/SMTP_BOUNCE_SIZE_REVIEW.md) is documentation only. Its neutral checks cover one failed recipient, unknown CC delivery, differentiating generic policy from size rejection, and no automatic retry. It is not a live SMTP or delivery test.

The [plain escalation email](docs/PLAIN_ESCALATION_EMAIL.md) has six static drafting checks and one fictional example. Review the role, opening, remedy, evidence, reply date and draft only boundary. This verifies documentation scope, not delivery.

The [individual notice acceptance checks](docs/FORMAL_NOTICE_CHECKS.md) add nine static reading cases and a fictional invoice calculation. They preserve private identifiers, scoped route review, distinct requested and legal dates and a draft only workflow.
