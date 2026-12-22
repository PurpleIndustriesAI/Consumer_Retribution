# Private staging and approval boundaries

Authoring model: Astra 6.2. These are operator declarations and private integrity commitments. Matching strings and flags cannot authenticate a sender or verify a review happened. Never auto populate approval booleans, copy an approval between versions, or include private receipts in public output.

## Text review input

Use the exact private preview values after human review. Required fields:

```json
{
  "schema": "complaint_text_review.v2",
  "policy_id": "consumer_complaint_private_stage_v2",
  "platform": "reddit",
  "draft_sha256": "<exact private preview draft digest>",
  "evidence_binding_sha256": "<exact private preview evidence binding digest>",
  "reviewer_role": "owner",
  "status": "review_pending",
  "owner_full_text_verified": false,
  "identifiers_and_evidence_checked": false
}
```

The operator should mark `operator_review_attested` and both checks true only after reviewing the exact preview. The placeholders and pending status above cannot stage. A changed wording, platform, original digest, candidate digest or plan digest requires a fresh V2 declaration. Treat the identity and approval claims as unverified.

## Evidence review input

The separate redaction package supplies `schema=evidence_redaction_receipt.v1`, `policy_id=opaque_defaults_v1`, `evidence_id`, original, redacted and `plan_sha256` digests, neutral `public_file_name`, `reviewer_role=owner`, and `status=operator_review_attested`. Identities use E1, E2 and so on without leading zeros; evidence files use Evidence_E1.png and equivalent names.

Every required boolean must be true: `owner_full_resolution_verified`, `original_ocr_reviewed`, `output_ocr_reviewed`, `enhanced_rotated_ocr_reviewed`, `meaning_preserved_verified`, `metadata_stripped_verified`, `identifiers_and_body_checked`.

The original and redacted bytes must differ. Independently record exact locally reviewed `originalSha256`, `redactedSha256` and `expectedPlanSha256` in each request evidence entry. Compare both actual files and the receipt to those pins; a missing or mismatched receipt plan digest holds with `EVIDENCE_PLAN_HELD`. The external redaction worker hashes canonical plan JSON, so the expected pin is its independently checked canonical plan hash, not the hash of the pretty printed plan file. Equality links the receipt to the specified plan identifier; it does not rerun the plan or prove privacy. Metadata, unsupported color, unknown chunks, malformed data or compressed trailing payloads hold. The PNG test is a structural check rather than a reading of visible content.

## Private stage completion

Private_Stage_Manifest.json binds the selected platform, exact draft SHA256, exact evidence digest list and a domain scoped `release_binding_sha256` for later review. Complete.json is written last and binds the private manifest. It says `PRIVATE_STAGE_COMPLETE`, not release approved. `UNVERIFIED_LOCAL_ATTESTATIONS` and `HELD_AUTHENTICATED_OWNER_APPROVAL_REQUIRED` remain visible.

Both CLI public export aliases hold before file I/O. The runtime has no verification key, authenticated owner ingress or public manifest writer. A future authorized integration must verify the signer independently on the exact platform and action, current draft and evidence binding and freshness, then rehash the subject files. Do not retroactively promote a local attestation, completion marker or digest, and do not add a flag to override this hold. Private manifests and receipt bodies must stay private.
