# Verify the source

Using Python 3.12 or newer, Node.js 22.13 or newer and a separately reviewed local Pillow environment, run:

    python -B tools/Verify_Source.py

The script runs fixed local synthetic test commands, verifies indexed local documentation and checks that module references are distinct. It installs nothing and needs no network. From a clean release extraction, separately compare SHA256SUMS.txt to the delivered release checksum. Do not edit or install files from an unexpected archive.

The support case companion adds 32 synthetic runtime checks. The Privacy Rights verifier checks 29 design specifications and Windows and POSIX path serialization fixtures. It does not exercise a Privacy Rights runtime or native Windows.

Synthetic acceptance verifies custody and stage boundaries, renderer formatting, evidence links, formula guards and failure behavior. It does not establish native Windows or macOS support, real redaction coverage, public approval or live directory routing.
