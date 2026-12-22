"""Synthetic acceptance only. Model: GPT Astra 6.2."""
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw, PngImagePlugin
import redact as r


def encode(img, fmt="PNG", **attrs):
    buffer = io.BytesIO()
    img.save(buffer, format=fmt, **attrs)
    return buffer.getvalue()


def plan(data, *, crop=None, opaque=None, bodies=None, keep=None):
    return {
        "schema": "evidence_redaction_plan.v1", "evidence_id": "E1",
        "original_sha256": r.sha(data), "crop_rect": crop or [0, 0, 160, 120],
        "opaque_masks": opaque if opaque is not None else [
            {"rect": [20, 20, 60, 34], "pad": 8, "reason": "identifier"}],
        "body_mosaics": bodies or [],
        "preserve_rects": keep or [[85, 45, 140, 85]]
    }


def sample():
    img = Image.new("RGB", (160, 120), (211, 223, 197))
    draw = ImageDraw.Draw(img)
    draw.rectangle((20, 14, 55, 24), fill=(123, 44, 95))
    draw.rectangle((58, 34, 64, 40), fill=(91, 81, 71))
    draw.rectangle((85, 45, 139, 84), fill=(10, 59, 120))
    return img


def reviewed(receipt, outcome="pass", reason=None):
    review = r.review_template(receipt)
    review.update(outcome=outcome, reason=reason, reviewer_role="owner")
    review["checklist"] = {k: True for k in r.CHECKS}
    return review


class EvidenceTests(unittest.TestCase):
    def test_padded_mask_hides_glyph_top_and_descender_and_keeps_evidence(self):
        img = sample()
        src = encode(img)
        out, receipt = r.burn(src, plan(src))
        rendered = Image.open(io.BytesIO(out))
        for x, y in ((21, 14), (58, 39), (64, 40), (12, 12), (67, 41)):
            self.assertEqual(rendered.getpixel((x, y)), (0, 0, 0))
        self.assertEqual(rendered.getpixel((11, 12)), img.getpixel((11, 12)))
        self.assertEqual(rendered.crop((85, 45, 140, 85)).tobytes(),
                         img.crop((85, 45, 140, 85)).tobytes())
        self.assertEqual(receipt["status"], "rendered_unreviewed")

    def test_faint_text_reaches_right_edge_beyond_nominal_box(self):
        img = sample()
        draw = ImageDraw.Draw(img)
        draw.line((11, 107, 72, 107), fill=(202, 214, 190))
        raw = encode(img)
        fitted = plan(raw, opaque=[{"rect": [12, 101, 75, 114],
                                    "pad": 8, "reason": "background_text"}])
        result, _ = r.burn(raw, fitted)
        view = Image.open(io.BytesIO(result))
        self.assertEqual(view.getpixel((72, 107)), (0, 0, 0))
        self.assertEqual(view.getpixel((82, 107)), (0, 0, 0))
        self.assertEqual(view.getpixel((83, 107)), img.getpixel((83,107)))

    def test_not_allowed_to_paint_over_preserved_facts_including_padding(self):
        data = encode(sample())
        candidate = plan(data, opaque=[{"rect": [74, 46, 83, 59],
                                       "pad": 8, "reason": "identifier"}])
        with self.assertRaisesRegex(r.Stop, "mask_overlaps"):
            r.burn(data, candidate)
        with self.assertRaisesRegex(r.Stop, "mask_overlaps"):
            r.burn(data, plan(data, bodies=[[80, 40, 110, 75]]))

    def test_mosaic_cannot_leak_opaque_input_into_adjacent_tiles(self):
        a = Image.new("RGB", (160, 120), (190, 180, 170))
        ImageDraw.Draw(a).rectangle((5, 60, 28, 82), fill=(111, 119, 123))
        b = a.copy()
        ImageDraw.Draw(a).rectangle((25, 26, 48, 36), fill=(244, 0, 30))
        ImageDraw.Draw(b).rectangle((25, 26, 48, 36), fill=(17, 244, 255))
        outs = []
        for im in a, b:
            raw = encode(im)
            chosen = plan(raw, bodies=[[5, 8, 82, 94]], opaque=[
                {"rect": [24, 25, 49, 37], "pad": 8, "reason": "body_identifier"},
                {"rect": [35, 35, 48, 45], "pad": 8, "reason": "identifier"}])
            out, receipt = r.burn(raw, chosen)
            self.assertEqual(receipt["mosaic_count"], 1)
            self.assertEqual(Image.open(io.BytesIO(out)).getpixel((36, 30)), (0, 0, 0))
            self.assertNotEqual(Image.open(io.BytesIO(out)).getpixel((28, 80)), im.getpixel((28, 80)))
            outs.append(out)
        self.assertEqual(outs[0], outs[1])

    def test_metadata_and_transparent_source_color_are_destroyed(self):
        img = Image.new("RGBA", (160,120), (14, 55, 71, 0))
        attrs = PngImagePlugin.PngInfo()
        attrs.add_text("Comment", "SYNTHETIC_HIDDEN_METADATA_ONLY")
        data = encode(img, pnginfo=attrs)
        out, _ = r.burn(data, plan(data))
        self.assertEqual(r.verify_png(out), (160, 120))
        self.assertNotIn(b"SYNTHETIC_HIDDEN_METADATA_ONLY", out)
        with Image.open(io.BytesIO(out)) as got:
            self.assertEqual(got.info, {})
            self.assertEqual(got.getpixel((100, 82)), (255, 255, 255))
            self.assertEqual(got.mode, "RGB")

    def test_exif_orientation_is_applied_once_and_exif_removed(self):
        im = Image.new("RGB", (120, 160), (229, 229, 220))
        exif = im.getexif()
        exif[274] = 6
        exif[270] = "SYNTHETIC_PRIVATE_EXIF"
        raw = encode(im, "JPEG", exif=exif)
        out, _ = r.burn(raw, plan(raw))
        self.assertEqual(r.verify_png(out), (160, 120))
        self.assertFalse(Image.open(io.BytesIO(out)).getexif())

    def test_crop_discards_surrounding_pixels_and_preserves_remaining_positions(self):
        img = sample()
        raw = encode(img)
        params = plan(raw, crop=[19, 15, 150, 110])
        out, _ = r.burn(raw, params)
        got = Image.open(io.BytesIO(out))
        self.assertEqual(got.size, (131, 95))
        self.assertEqual(got.getpixel((0, 0)), (0, 0, 0))
        self.assertEqual(got.getpixel((80, 50)), img.getpixel((99, 65)))

    def test_receipt_held_until_all_checks_and_exact_bytes(self):
        raw = encode(sample())
        out, receipt = r.burn(raw, plan(raw))
        incomplete = reviewed(receipt)
        incomplete["checklist"]["enhanced_rotated_ocr_reviewed"] = False
        with self.assertRaisesRegex(r.Stop, "rendered_review_incomplete"):
            r.finalize(receipt, out, incomplete)
        with self.assertRaisesRegex(r.Stop, "candidate_or_scope_changed"):
            r.finalize(receipt, out + b"x", reviewed(receipt))
        done = r.finalize(receipt, out, reviewed(receipt))
        self.assertEqual(done["status"], "operator_review_attested")
        self.assertEqual(done["public_file_name"], "Evidence_E1.png")

    def test_fault_logs_use_stable_codes_not_ocr_text(self):
        raw = encode(sample())
        out, receipt = r.burn(raw, plan(raw))
        stop = r.finalize(receipt, out, reviewed(receipt, "fail", "edge_leak"))
        self.assertEqual(stop["status"], "review_failed")
        self.assertEqual(stop["reason"], "edge_leak")
        bad = reviewed(receipt, "fail", "synthetic secret")
        with self.assertRaisesRegex(r.Stop, "review_invalid"):
            r.finalize(receipt, out, bad)

    def test_tampered_png_with_ancillary_metadata_or_trailing_bytes_fails(self):
        im = sample()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Comment", "SYNTHETIC")
        for data in (encode(im, pnginfo=metadata), encode(im) + b"trailing"):
            with self.assertRaisesRegex(r.Stop, "metadata_unverified"):
                r.verify_png(data)

    def test_disallowed_type_and_animated_png_are_held(self):
        im = sample()
        gif = encode(im, "GIF")
        with self.assertRaisesRegex(r.Stop, "unsupported_image_type"):
            r.burn(gif, plan(gif))
        apng = encode(im, save_all=True, append_images=[Image.new("RGB", im.size)],
                      duration=300, loop=0)
        with self.assertRaisesRegex(r.Stop, "animated_source_disallowed"):
            r.burn(apng, plan(apng))

    def test_source_hash_or_out_of_bounds_mask_cannot_proceed(self):
        raw = encode(sample())
        bad = plan(raw)
        bad["original_sha256"] = "0" * 64
        with self.assertRaisesRegex(r.Stop, "source_hash_changed"):
            r.burn(raw, bad)
        for invalid in (plan(raw, crop=[0, 0, 170, 120]),
                        plan(raw, opaque=[{"rect": [20,20,161,40], "pad": 8,
                                           "reason": "identifier"}])):
            with self.assertRaises(r.Stop):
                r.burn(raw, invalid)

    def sandbox(self, directory):
        d = Path(directory)
        raw = encode(sample())
        img, spec = d / "Synthetic.png", d / "Plan.json"
        img.write_bytes(raw)
        spec.write_text(json.dumps(plan(raw)))
        return img, spec

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            out = r.cli([str(x) for x in args])
        return out, buf.getvalue()

    def test_cli_first_attempt_fails_then_regenerates_from_untouched_original(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            img, spec = self.sandbox(d)
            original = img.read_bytes()
            for n in (1, 2):
                attempt = d / f"Attempt{n}"
                self.assertEqual(self.run_cli("render", img, spec, attempt)[0], 0)
                self.assertFalse((attempt/"Reviewed").exists())
                receipt = r.read_json(attempt/"Render_Receipt_PRIVATE.json")
                attestation = d / f"Review{n}.json"
                outcome, reason = ("fail", "edge_leak") if n == 1 else ("pass", None)
                attestation.write_text(json.dumps(reviewed(receipt, outcome, reason)))
                args = ("review", attempt, attestation, "--original", img, "--plan", spec)
                self.assertEqual(self.run_cli(*args)[0], 2 if n == 1 else 0)
                self.assertEqual((attempt/"Reviewed").exists(), n == 2)
                self.assertEqual(self.run_cli(*args)[0], 2)
                self.assertEqual(img.read_bytes(), original)

    def test_cli_tampered_candidate_and_matching_sidecar_still_fail_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            img, spec = self.sandbox(d)
            attempt = d / "Attempt"
            self.assertEqual(self.run_cli("render", img, spec, attempt)[0], 0)
            review_file = attempt/"Render_Receipt_PRIVATE.json"
            receipt = r.read_json(review_file)
            forged = encode(Image.new("RGB", (160,120), (228, 228, 228)))
            (attempt/"Candidate_PRIVATE.png").write_bytes(forged)
            receipt["redacted_sha256"] = r.sha(forged)
            review_file.write_text(json.dumps(receipt))
            attestation = d / "Review.json"
            attestation.write_text(json.dumps(reviewed(receipt)))
            rc, message = self.run_cli("review", attempt, attestation, "--original",
                                       img, "--plan", spec)
            self.assertEqual(rc, 2)
            self.assertIn("candidate_or_scope_changed", message)
            self.assertFalse((attempt/"Reviewed").exists())

    def test_cli_plan_geometry_review_is_bound_even_if_pixel_output_is_same(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            img, spec = self.sandbox(d)
            attempt = d / "Attempt"
            self.assertEqual(self.run_cli("render", img, spec, attempt)[0], 0)
            receipt = r.read_json(attempt/"Render_Receipt_PRIVATE.json")
            edited_plan = r.read_json(spec)
            edited_plan["preserve_rects"].append([95, 48, 110, 68])
            spec.write_text(json.dumps(edited_plan))
            attestation = d / "Review.json"
            attestation.write_text(json.dumps(reviewed(receipt)))
            rc, message = self.run_cli("review", attempt, attestation, "--original",
                                       img, "--plan", spec)
            self.assertEqual(rc, 2)
            self.assertIn("candidate_or_scope_changed", message)
            self.assertFalse((attempt/"Reviewed").exists())

    def test_failed_render_receipt_does_not_log_paths_or_publish_any_file(self):
        with tempfile.TemporaryDirectory() as folder:
            d = Path(folder)
            img, spec = self.sandbox(d)
            spec.write_text('{"schema": 1, "schema": 2}')
            attempt = d / "Attempt"
            self.assertEqual(self.run_cli("render", img, spec, attempt)[0], 2)
            failure = r.read_json(attempt/"Failure.json")
            self.assertEqual(failure, {"status":"render_failed", "reason":"json_duplicate_fields"})
            self.assertEqual([x.name for x in attempt.iterdir()], ["Failure.json"])


if __name__ == "__main__":
    unittest.main()
