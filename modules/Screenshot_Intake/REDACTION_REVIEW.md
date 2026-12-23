# Full size redaction and independent review

Authoring model: Astra 6.2. This protocol is for each exact proposed image. Work privately from the exact original, not screenshots of a prior redaction. Use a manual final pixel privacy check; a model cannot certify that review. Do not use OCR, mirroring, enhancement or reconstruction on concealed, obscured or private markings. Keep the raw intake manifest, original, OCR output, drafts and receipts private.

## 1. Set the evidence purpose and compare the exact images

1. Check the original SHA256 against the intake manifest and confirm the image ID and authorized context. Decide which receipt row, subject line, dates, descriptions or amount the viewer must still see. Preserve those areas. Do not infer an account detail or change wording.
2. Normalize orientation for the review and plan. Compare original and candidate in the same orientation. At full native size, use a synchronized side by side view or a temporary aligned overlay in a private viewer. Map crop offset, scale and mask coordinates to the same source edges. Compare visible anchors plus all four corners to catch a displaced row. Delete no source. Keep separate review copies private.
3. Inspect the entire output at 100 percent, then use a magnified tile grid with overlap across all four corners, margins, crop boundaries and individual mask edges. Scroll every tile. Inspect the actual exported pixel version at full size, not only a thumbnail, fit view, mobile preview or rendered HTML. A black stripe can be misplaced even if its centre looks correct.

## 2. Inspect every realistic leak surface

| Check key | Required action on the exact candidate |
|---|---|
| `full_resolution_original_and_candidate` | Open both exact files at full resolution. Compare dimensions, crop edges, repeated pages and completeness. Reject stale or differently scaled previews. |
| `before_after_alignment` | Compare source and candidate anchors and use an aligned overlay or synchronized visual inspection. Check masks against actual source geometry and rotate into the intended orientation. |
| `corners_and_mask_edges` | Zoom and inspect all four corners, each crop edge and every opaque rectangle perimeter. Review overlapping corner and edge tiles manually at their ordinary rendered appearance. If a possible private marking remains, hold and cover the entire affected area without extracting it. |
| `ascenders_and_descenders` | Inspect above and below every masked line and any partially covered neighboring line. Widen opaque masks to cover the tallest ascenders, punctuation and deepest descenders, including complete email addresses. Keep adjacent approved subject text only when clearly separate. |
| `rotated_and_enhanced_views` | Legacy field. Normal orientation correction for a visible page is permitted for alignment only. Do not mirror, rotate to reveal, enhance, invert, reconstruct or run OCR on obscured or private markings. Inspect the final displayed pixels manually. If this legacy field requires a check that cannot be truthfully completed within these limits, leave it held; do not record a pass. |
| `reverse_paper_bleed_through` | Look only for visible indications of possible reverse side print, show through, underlying pages or reflections in the final exported pixels. Do not try to read, mirror, enhance, OCR or reconstruct the markings. Hold and mask or remove the entire possibly affected area, whether or not the mark is legible. |
| `body_mosaic_and_post_mosaic_identifier_check` | Cover identifiers with opaque masks before mosaic. Mosaic only unrelated body regions, then recheck every coarse tile and transition at full size. Never use blur or mosaic alone for an identifier; stronger render if shapes or digits remain inferable. |
| `phone_ui_and_notifications` | Remove phone status, app chrome, notifications, account avatars and recent app panels; crop only after checking the source content to preserve. Inspect borders, translucent overlays and edges for residual text or icons. |
| `qr_barcodes_and_account_numbers` | Cover QR, barcodes and related numbers fully. Account digits remain private by default. If owner requests a visible suffix in the exact artifact, apply that only after verifying the scope and checking no other digits, identifiers or readable encodings remain. |
| `opaque_rgb_and_metadata` | Require newly flattened opaque RGB PNG with no EXIF, ancillary profile, comment, thumbnails, layers, alpha or appended data. Verify the exact file structurally and compare what is visible. |
| `meaning_and_required_evidence_text` | Verify the needed source words, data type, order, amounts when allowed, and relationships remain legible. No invented figures, silently replaced words or cropped context that changes a claim. |
| `uncertainty_resolved_and_exact_rehash` | Resolve all unreadable or low confidence regions before reviewing. Compare the actual source, canonical plan and candidate digests. Any changed byte or uncertain check holds the image. |

A manual review may miss low contrast marks, fragments, similarly colored backgrounds and marks near masks. Failure to notice a mark never proves removal. Uncertainty about a private marking holds the derivative; do not try to recover it. If no item of a named type appears, record a pass only after actually inspecting that area for it, not by default. Where masking the sole evidence prevents a safe meaningful display, keep it private and use a supported narrative aggregate or mark the evidence gap.

## 3. Log, correct, regenerate, and repeat

Write the affected evidence ID, exact failing check, crop or mask area, observed symptom, reviewer action and outcome in a private failure log only. Do not log exposed private characters in a shared or public record. Keep the old candidate held. Expand margins, correct coordinate alignment, add opacity or crop irrelevant chrome from the original. Preserve the required content and generate a fresh candidate directly from the same pinned original. Rehash the revised canonical plan and candidate; prior review no longer applies. Repeat the entire manual final pixel inspection, including opposite edges after correction, and repeat the separate derivative structure checks when applicable. Do not reuse a receipt, patch a public image in place, or merely acknowledge a defect. Declined or low confidence review stays held.

## 4. Require a distinct visual reviewer

A second person or separately authorized visual reviewer should independently perform the current exact visual checklist before looking at the first reviewer outcome, then record each item and the exact source, candidate and plan hashes. Do not reuse the first reviewer checklist or fill unknown items. The redaction owner record retains the workflow's legacy OCR flags. If those fields require an unsupported or privacy compromising check, keep the record held and never claim completion. The optional empty [visual review template](VISUAL_REVIEW_TEMPLATE.json) cannot pass until a real, complete review is recorded; the expected role is a local declaration only, and the software does not authenticate that person.

The checker validates data and metadata structure plus nonchanging bindings. It does not detect bleed through, evaluate mosaic strength or independently authenticate either reviewer. Public release remains held. Actual release would need separate supported owner authentication for the exact content and audience. No present integration may publish or post.

## Derivative privacy guard

Review the [final pixel and derivative package checklist](Derivative_Privacy_Acceptance.md) and [two fictional cases](Derivative_Privacy_Fixtures.json). A possible bleed through or mirrored marking is sufficient to hold the derivative and cover or remove its entire region. Do not attempt to recover concealed content, reveal underlying characters, or extract hidden PDF text to satisfy the existing review fields. Unresolved checks remain held; do not claim they passed. Structural object, attachment and metadata checks are separate from the actual final rendered pixels. Keep originals and review notes private.
