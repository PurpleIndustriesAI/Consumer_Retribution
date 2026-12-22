# Privacy failure and correction

Model: GPT Astra 6.2.

A mask sized or positioned around only the middle of text can leave ascenders, descenders or thin edge pixels visible. A blurred region can also leak earlier masked pixels through the average. The CLI expands explicit opaque masks, tests protected evidence overlap, burns opaque pixels before and after mosaic, flattens the result and requires exact file hashes before a separate human review. The regression exercises elevated glyph fragments and masked source differences overlapping a body mosaic. Remaining limits are recorded in [the operator guide](Evidence_Redaction.md).

In the fabricated demonstration, OCR did not recognize a remaining faint tail at the right edge, but full resolution visual inspection caught it. The attempt stayed unreviewed. The final fixture extends the affected mask, regenerates from the unchanged original, and separately tests peripheral faint pixels and evidence preservation.
