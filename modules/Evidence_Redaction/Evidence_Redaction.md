---
title: Evidence Redaction and Review
category: Consumer evidence privacy
tags: [redaction, privacy, evidence, local_image, reusable, qwen4_35b]
model: GPT Astra 6.2
scope: Synthetic source review
---

# Evidence Redaction and Review

[HTML table of contents](Evidence_Redaction.html) · [Mind map](Evidence_Redaction.canvas) · [CLI source](redact.py) · [Synthetic fixtures](test_redact.py)

## What this tool does

The tool copies real source pixels into a cropped and flattened PNG, removes opaque rectangles and mosaics only explicitly selected body areas. It uses no network, posting action, generative rendering, identity recognition or automatic data collection. PNG and JPEG source types only. The public output is an opaque RGB PNG stripped of ancillary chunks and text. Source and release receipts stay private. This reference has only synthetic tests, not an installed application or a disclosure decision.

## Inspect and plan

Keep the original in an owner restricted local directory. Inspect the displayed page privately at full resolution, including edges, the phone interface, faces and visible indications of reflections, faint reverse side markings, barcodes or attached codes. Do not try to read private markings or decode codes. Hold and cover the entire potentially exposed region; do not use OCR, mirroring, enhancement or reconstruction to expose it. Review what the crop must preserve so the amounts, descriptions and service dates still mean the same thing.

Use the oriented display pixel coordinates, after advertised EXIF rotation, for the crop and every rectangle. Rectangles are half open: left, top, right, bottom. The crop discards everything outside it. Keep masks and minimum required evidence rectangles inside the crop. The minimum mask padding is eight pixels in each direction; use more for stray marks, anti aliasing and visibly raised or lowered characters. Mark opaque rectangle reason using only a supported category.

Default to no identifier suffix. A separate owner human review and case specific policy are required before intentionally revealing any suffix, including the last eight. This CLI never creates or selects a suffix automatically. Prefer no account references, or a pseudonymous public label outside the evidence image if needed. Never use body mosaics for text, faces, distinctive tattoos or other recognizable identifiers; use an opaque padded mask for those. A body mosaic reduces detail and is not an anonymity guarantee.

## Run the local commands

Use an approved current Python and a vetted Pillow installation in an isolated owner private environment. The test used Python 3.12 and Pillow 13.0.0. This is an observed test pin, not a package or dependency security approval. Verify the exact wheel and current advisories before handling arbitrary images. The decoder is restricted to PNG and JPEG; no automatic package installation.

1. Compute the ex ante input digest: `python -B redact.py digest Original.png`.
2. Create a plan like `Synthetic_Plan.json` using that exact digest and reviewed coordinates. Use a fresh private attempt each time: `python -B redact.py render Original.png Plan.json Attempt1`.
3. Open `Candidate_PRIVATE.png` at original displayed pixel size, and scan every retained row and the full perimeter of each black rectangle. Check top strokes, descenders, edge slivers, thin backgrounds, all body features and meaningful financial text. Inspect the exact final displayed pixels manually. Normal page orientation correction is permitted only for alignment, not to reveal protected content. If faint mirrored print, show through, a barcode or QR code might expose private material, hold and cover or remove the entire area. Do not decode codes, run OCR, mirror, enhance or reconstruct concealed, obscured or private markings. A missing visible finding is not proof of privacy. Keep unsupported legacy OCR or enhanced view checks held rather than falsely recording a pass.
4. Make a separate review JSON from `Review_Template_PRIVATE.json`. Set `reviewer_role` to `owner` only for a true local owner attestation. Set a checklist flag true only after actually completing that check within the privacy boundary. A legacy OCR or enhanced view field that cannot be truthfully completed remains held. Only record `outcome` as `pass` with `reason` null after all applicable requirements are genuinely satisfied. Obtain a separate full resolution check when sharing a batch. The CLI does not prove who performed the review or independently certify pixel omissions.
5. Run `python -B redact.py review Attempt1 Attestation.json --original Original.png --plan Plan.json`. The tool rerenders from exactly the same source and plan and checks both receipt and PNG. Only a passing attestation creates the reviewed file. A draft application must also match both digests and the owner scope. Share only the reviewed PNG after separate explicit destination approval. Never send private templates, logs, hashes of originals or raw media.

## If a check fails

Use a supported failure reason such as `edge_leak`, `background_leak`, `ocr_finding`, `body_visible` or `evidence_obscured`. Set `outcome` to `fail` and pass the same review command to retain a private failure receipt with a reason code only. Do not copy the candidate into a public package. Enlarge or reposition rectangles, recheck neighboring rows, and regenerate in a new attempt directly from the same immutable original. Keep protected evidence clear. If privacy and faithful meaning conflict, disclose the supported claim in text or with a different private approved excerpt. Do not create a synthetic substitute that claims to be a source excerpt.

## Qwen 4 35B acceptance and handoff

1. Work from the exact private review in a disposable nonproduction directory. Run `python -B -m unittest -v test_redact` with no user content. Windows package and native OCR remain unverified.
2. Require exact expected original and redacted SHA256, stable policy and evidence scope, a fresh reviewed output and every mandatory checklist flag. Treat a device identity, a hidden source path and a generated statement as different from owner consent. Never send anything.
3. Report image count, metadata status, preserved evidence verification, human reviewer state and any withheld material. Require a separate approving act before external disclosure. The caller must separately bind the actual approving owner and inspect the whole set for unique combinations of details. Keep raw content and original locators out of repo, logs, URLs and public receipts.

## Environment and limits

The tool refuses aliases and reparse points it observes and expects the workspace and parent directories to be access controlled by the owner. Windows ACLs must be set by the operator before use. It does not provide hostile shared directory or concurrent writer isolation. The CLI does not infer missing masks, discover identifiers, automatically run OCR, or certify disclosure checks without a manual review. Use a separate manual checker for actual full resolution review and keep unsupported or unresolved legacy OCR fields held. Source limits: integer coordinates up to 8192, maximum 24 million decoded pixels, 32 MiB encoded input, no animated images. The package does not implement or schedule any social action.

[Pillow Image API](https://pillow.readthedocs.io/en/stable/reference/Image.html) documents decoder selection and image pixel bounds. [Tesseract usage](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) is a historical reference for OCR of already visible, approved nonprivate text only; it does not authorize extracting concealed, obscured or private markings.

## Derivative package review

For the final export, use the [derivative privacy acceptance checklist](../Screenshot_Intake/Derivative_Privacy_Acceptance.md) and its [fictional metadata cases](../Screenshot_Intake/Derivative_Privacy_Fixtures.json). When faint markings or retained objects may expose private material, hold the output and cover or remove the whole affected region. Never recover concealed text or inspect hidden object content; unresolved checks remain held. This is a manual review requirement, not PDF support or automated disclosure.
