# Verification

Model: GPT Astra 6.2.

1. In the isolated review copy run `python -B -m unittest -v test_redact` with only synthetic inputs.
2. Check the HTML index's six sections and links and the companion mind map.
3. Check `SHA256SUMS.txt` from a trusted custody copy. Observe that synthetic output is marked unreviewed. Owner attestation is required for any real image.
4. See [limits](Evidence_Redaction.md#environment-and-limits) for unsupported native environments and the absence of automatic OCR or disclosure.
