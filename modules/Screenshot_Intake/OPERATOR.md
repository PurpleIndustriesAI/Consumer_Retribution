# Operator guide

Authoring model: Astra 6.2. Category: screenshot ZIP intake. This module reads only owner selected local screenshot archives. Use the separate stages in the project guide.

## Intake

Use an approved private POSIX review workspace and its vetted Pillow installation. Tested here on Linux, Python 3.12.16 and Pillow 13.0.0. No installer, dependency downloader or network is used. The input ZIP should be an ordinary owner file, mode 0600 or 0400. Output should be an existing private directory mode 0700, outside the source ZIP directory tree.

```text
python -B Zip_Intake.py intake "<private archive.zip>" "<separate private output folder>"
```

The operation preflights ZIP32 count, directory table, exact local headers, flags, names, file types and compressed bounds before creating an intake directory. Its input format is intentionally narrow: regular PNG/JPEG still images, stored or DEFLATE, up to 64 MiB archive, 80 records including directories, 40 images, three path components and 16 MiB per image, 96 MiB total expanded, 200 times the compressed member size and 16 million decoded pixels. A complete boundary check is separate from determining what an image means. For unsupported media request a separately reviewed local path; do not change extensions to defeat the parser.

The module never uses an archive member name as an output path. It assigns stable IDs E1, E2 and so on in sorted source path order. The private manifest maps the entire accepted set with original member paths, hashes, exact preserved bytes, format and dimensions. Retain the original archive separately for custody. `Complete.json` appears only after verifying all bytes and writing the private manifest. An incomplete attempt is held, never presumed empty or resumed. Preserve it for diagnosis; an identical input will not overwrite it. Mode 0400 expresses read only intent, not privileged immutable storage. Every downstream decision rechecks exact bytes. Windows remains held until an independently verified native ACL and reparse safe route exists. macOS native operation is unverified. The POSIX path gate checks owner and mode but does not identify all remote mounts or ACL policies; confirm the workspace really is private local storage and has no unexpected access grants.

## Check one candidate

Run redaction separately for each intended image using the exact independent redaction kit. Review the original and candidate using [the visual protocol](REDACTION_REVIEW.md). The operator declares the original author review in the redactor. A separate reviewer records all current visual checks, including any finding. Keep plan, candidate, redactor receipt and visual receipt in dedicated private storage. Candidate file naming is `Evidence_E1.png`, matching the intake evidence ID.

```text
python -B Zip_Intake.py check-candidate "<private intake batch>" E1 "<private plan JSON>" "<private Evidence_E1.png>" "<private redactor receipt JSON>" "<private visual record JSON>"
```

The checker reads only the exact listed ordinary files. It verifies the sealed intake manifest and source bytes, checks oriented crop and protected evidence geometry, compares canonical plan SHA256 with the redactor receipt, hashes the exact opaque RGB candidate and checks crop dimensions. It requires both the owner declared redactor record and a separate visual checklist bound to the same ID, source, candidate and plan. A transcript, OCR result, pass token or generated boolean is not a substitute. A successful JSON result is a **private integrity receipt with unverified local attestations**, not an approval or release.

Match the result's `originalSha256`, `redactedSha256` and `expectedPlanSha256` to the existing Workbench V2 intake entry. Supply only already verified private file names and per item review locations. If arranging distinct Workbench case, original, candidate or output roots, use exact copy and independently rehash before proceeding. Confirm the complete private stage remains marked held for public release. The module does not run the redactor, move candidate files, create a complaint, call a model, or publish a review.

## Boundaries and intentionally unavailable routes

No nested ZIPs or documents, password protected containers, symlinks, device files, macros, executable types, remote folders, general archive tools, bulk posts, contacts, permission change, uploader, public release, auto review or source rewrite. Image container checks catch out of scope formats and trailing layers; they cannot prove absence of private visible material, hidden meaning, or arbitrary steganography. Complex metadata and nonstandard image encodings may hold. Never weaken screening in response to a hold. Official source records and actual user image reviews are separate from this synthetic source package.
