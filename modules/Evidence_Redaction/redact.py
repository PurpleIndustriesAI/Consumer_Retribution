"""Local evidence redaction with a separate owner review. Model: GPT Astra 6.2."""
from __future__ import annotations

import argparse
from collections.abc import Sequence
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import warnings
import zlib

from PIL import Image, ImageDraw, ImageOps

SCHEMA = "evidence_redaction_receipt.v1"
POLICY = "opaque_defaults_v1"
LIMIT = 32 * 1024 * 1024
PIXELS = 24_000_000
PNG = b"\x89PNG\r\n\x1a\n"
HEX = re.compile(r"[0-9a-f]{64}\Z", re.ASCII)
EID = re.compile(r"E(?:0|[1-9][0-9]{0,5})\Z", re.ASCII)
MASKS = {"identifier", "barcode", "background_text", "body_identifier",
         "secret", "unrelated"}
FAILURES = {"edge_leak", "background_leak", "ocr_finding", "body_visible",
            "evidence_obscured", "metadata_unverified", "independent_review_pending"}
CHECKS = {"owner_full_resolution_verified", "original_ocr_reviewed",
          "output_ocr_reviewed", "enhanced_rotated_ocr_reviewed",
          "meaning_preserved_verified", "identifiers_and_body_checked"}


class Stop(Exception):
    """Only stable, non-sensitive reason codes cross the CLI boundary."""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(condition, reason="invalid_plan"):
    if not condition:
        raise Stop(reason)


def box(value):
    require(isinstance(value, list) and len(value) == 4 and
            all(type(n) is int and 0 <= n <= 8192 for n in value))
    x0, y0, x1, y1 = value
    require(x0 < x1 and y0 < y1)
    return tuple(value)


def covers(outer, inner):
    return all((outer[0] <= inner[0], outer[1] <= inner[1],
                outer[2] >= inner[2], outer[3] >= inner[3]))


def intersects(a, b):
    return max(a[0], b[0]) < min(a[2], b[2]) and max(a[1], b[1]) < min(a[3], b[3])


def padded(rect, margin, crop):
    return (max(crop[0], rect[0] - margin), max(crop[1], rect[1] - margin),
            min(crop[2], rect[2] + margin), min(crop[3], rect[3] + margin))


def relative(rect, crop):
    x0, y0, x1, y1 = rect
    return x0 - crop[0], y0 - crop[1], x1 - crop[0], y1 - crop[1]


def exact_object(value, keys):
    require(type(value) is dict and set(value) == set(keys))


def parse_plan(plan, size):
    exact_object(plan, {"schema", "evidence_id", "original_sha256", "crop_rect",
                        "opaque_masks", "body_mosaics", "preserve_rects"})
    require(plan["schema"] == "evidence_redaction_plan.v1")
    require(type(plan["evidence_id"]) is str and EID.fullmatch(plan["evidence_id"]))
    require(type(plan["original_sha256"]) is str and HEX.fullmatch(plan["original_sha256"]))
    crop = box(plan["crop_rect"])
    require(covers((0, 0, *size), crop), "crop_outside_oriented_source")
    for key in ("opaque_masks", "body_mosaics", "preserve_rects"):
        require(type(plan[key]) is list and len(plan[key]) <= 64)
    preserve = [box(v) for v in plan["preserve_rects"]]
    require(preserve and all(covers(crop, r) for r in preserve), "protected_rows_missing")
    opaque, mosaics = [], []
    for m in plan["opaque_masks"]:
        exact_object(m, {"rect", "pad", "reason"})
        require(type(m["pad"]) is int and 8 <= m["pad"] <= 256)
        require(type(m["reason"]) is str and m["reason"] in MASKS)
        rect = box(m["rect"])
        require(covers(crop, rect), "mask_outside_crop")
        opaque.append(padded(rect, m["pad"], crop))
    for m in plan["body_mosaics"]:
        rect = box(m)
        require(covers(crop, rect), "mask_outside_crop")
        require(rect[2] - rect[0] >= 24 and rect[3] - rect[1] >= 24,
                "body_region_too_small_use_opaque")
        mosaics.append(rect)
    require(not any(intersects(a, b) for a in opaque + mosaics for b in preserve),
            "mask_overlaps_protected_evidence")
    return crop, opaque, mosaics


def verify_png(data):
    """Verify a simple, single, opaque PNG without ancillary or trailing bytes."""
    require(data.startswith(PNG), "metadata_unverified")
    offset, ihdr, pixels = 8, False, False
    while offset + 12 <= len(data):
        count, tag = struct.unpack_from("!I4s", data, offset)
        end = offset + 12 + count
        require(end <= len(data), "metadata_unverified")
        body = data[offset + 8:end - 4]
        crc = struct.unpack_from("!I", data, end - 4)[0]
        require(zlib.crc32(tag + body) == crc, "metadata_unverified")
        if tag == b"IHDR":
            require(not ihdr and not pixels and offset == 8 and count == 13,
                    "metadata_unverified")
            w, h, bpp, mode, compression, filtered, interlace = struct.unpack("!IIBBBBB", body)
            require(0 < w <= 8192 and 0 < h <= 8192 and w * h <= PIXELS and
                    (bpp, mode, compression, filtered, interlace) == (8, 2, 0, 0, 0),
                    "metadata_unverified")
            ihdr = True
        elif tag == b"IDAT":
            require(ihdr, "metadata_unverified")
            pixels = True
        elif tag == b"IEND":
            require(ihdr and pixels and end == len(data) and count == 0,
                    "metadata_unverified")
            return w, h
        else:
            raise Stop("metadata_unverified")
        offset = end
    raise Stop("metadata_unverified")


def source_image(data):
    require(0 < len(data) <= LIMIT, "source_outside_size_bound")
    expected = "PNG" if data.startswith(PNG) else "JPEG" if data.startswith(b"\xff\xd8\xff") else None
    require(expected is not None, "unsupported_image_type")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=[expected]) as im:
                w, h = im.size
                require(0 < w <= 8192 and 0 < h <= 8192 and w * h <= PIXELS,
                        "source_outside_size_bound")
                require(getattr(im, "n_frames", 1) == 1, "animated_source_disallowed")
                require(im.mode in {"1", "L", "LA", "P", "RGB", "RGBA"},
                        "unsupported_color_mode")
                fixed = ImageOps.exif_transpose(im).convert("RGBA")
                bg = Image.new("RGBA", fixed.size, (255, 255, 255, 255))
                bg.alpha_composite(fixed)
                return bg.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise Stop("source_decode_failed") from None


def burn(data, plan):
    """No image substitutions: only orientation, crop, mosaic, opacity and flatten."""
    original = sha(data)
    require(isinstance(plan, dict) and original == plan.get("original_sha256"), "source_hash_changed")
    bitmap = source_image(data)
    crop, masks, bodies = parse_plan(plan, bitmap.size)
    bitmap = bitmap.crop(crop)
    opaque = [relative(m, crop) for m in masks]

    def erase():
        draw = ImageDraw.Draw(bitmap)
        for x0, y0, x1, y1 in opaque:
            draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=(0, 0, 0))

    # A cleared secret must never contribute to any averaged body tile.
    erase()
    for region in map(lambda v: relative(v, crop), bodies):
        tile = bitmap.crop(region)
        w, h = tile.size
        reduced = tile.resize((max(1, min(10, w // 16)),
                               max(1, min(10, h // 16))), Image.Resampling.BOX)
        bitmap.paste(reduced.resize((w, h), Image.Resampling.NEAREST), region)
    erase()
    # Direct RGB construction drops EXIF, ICC profiles, comments, binary layers.
    clean = Image.frombytes("RGB", bitmap.size, bitmap.tobytes())
    out = io.BytesIO()
    clean.save(out, format="PNG", compress_level=6)
    result = out.getvalue()
    require(len(result) <= LIMIT * 3, "output_outside_size_bound")
    width, height = verify_png(result)
    receipt = {
        "schema": SCHEMA, "policy_id": POLICY, "evidence_id": plan["evidence_id"],
        "original_sha256": original, "redacted_sha256": sha(result),
        "plan_sha256": sha(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode("ascii")),
        "public_file_name": "Evidence_" + plan["evidence_id"] + ".png",
        "status": "rendered_unreviewed", "reviewer_role": None,
        "width": width, "height": height, "opaque_mask_count": len(masks),
        "mosaic_count": len(bodies), "metadata_stripped_verified": True,
        **{k: False for k in sorted(CHECKS)},
    }
    return result, receipt


def finalize(receipt, candidate, review):
    exact_object(review, {"schema", "evidence_id", "original_sha256", "redacted_sha256",
                          "outcome", "reviewer_role", "checklist", "reason"})
    require(review["schema"] == "evidence_redaction_review.v1", "review_invalid")
    require(receipt.get("schema") == SCHEMA and receipt.get("policy_id") == POLICY and
            receipt.get("status") == "rendered_unreviewed", "review_invalid")
    eid = receipt.get("evidence_id")
    require(type(eid) is str and EID.fullmatch(eid) and
            receipt.get("public_file_name") == "Evidence_" + eid + ".png", "review_invalid")
    require(type(receipt.get("original_sha256")) is str and HEX.fullmatch(receipt["original_sha256"])
            and receipt.get("metadata_stripped_verified") is True, "review_invalid")
    require(all(receipt.get(k) == review.get(k) for k in
                ("evidence_id", "original_sha256", "redacted_sha256")) and
            sha(candidate) == review["redacted_sha256"], "candidate_or_scope_changed")
    require(verify_png(candidate) == (receipt.get("width"), receipt.get("height")), "review_invalid")
    require(review["reviewer_role"] == "owner", "review_invalid")
    checks = review["checklist"]
    exact_object(checks, CHECKS)
    require(all(type(v) is bool for v in checks.values()), "review_invalid")
    if review["outcome"] == "fail":
        require(type(review["reason"]) is str and review["reason"] in FAILURES, "review_invalid")
        return dict(receipt, status="review_failed", reason=review["reason"], reviewer_role="owner")
    require(review["outcome"] == "pass" and review["reason"] is None and
            all(checks.values()), "rendered_review_incomplete")
    return dict(receipt, **checks, status="operator_review_attested", reviewer_role="owner")


def _same_file(a, b):
    return (a.st_dev, a.st_ino, a.st_size, a.st_mtime_ns) == (
        b.st_dev, b.st_ino, b.st_size, b.st_mtime_ns)


def secure(path):
    p = Path(os.path.abspath(path))
    for q in (p, *p.parents):
        try:
            info = q.lstat()
        except FileNotFoundError:
            continue
        require(not stat.S_ISLNK(info.st_mode) and
                not getattr(info, "st_file_attributes", 0) & 1024, "aliased_path_disallowed")
    return p


def read(path, limit=LIMIT):
    p = secure(path)
    info = p.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_size <= limit, "input_not_bounded_regular_file")
    descriptor = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0))
    with os.fdopen(descriptor, "rb") as stream:
        require(_same_file(info, os.fstat(stream.fileno())), "input_changed")
        data = stream.read(limit + 1)
        require(len(data) <= limit and _same_file(info, os.fstat(stream.fileno())) and
                _same_file(info, p.lstat()), "input_changed")
    return data


def read_json(path):
    def unique(pairs):
        out = dict(pairs)
        require(len(out) == len(pairs), "json_duplicate_fields")
        return out
    return json.loads(read(path, 100_000), object_pairs_hook=unique)


def write_new(path, content):
    path = secure(path)
    desc = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    with os.fdopen(desc, "wb") as f:
        f.write(content)


def record(path, content):
    write_new(path, (json.dumps(content, sort_keys=True) + "\n").encode("utf-8"))


def review_template(receipt):
    return {
        "schema": "evidence_redaction_review.v1",
        **{k: receipt[k] for k in ("evidence_id", "original_sha256", "redacted_sha256")},
        "outcome": "pending", "reviewer_role": None, "reason": None,
        "checklist": {k: False for k in sorted(CHECKS)},
    }


class QuietParser(argparse.ArgumentParser):
    def error(self, _message):
        self.exit(2, "invalid_arguments\n")


def cli(args: Sequence[str]) -> int:
    p = QuietParser(description="Local evidence redaction. Nothing is posted.")
    sub = p.add_subparsers(dest="op", required=True)
    sub.add_parser("digest").add_argument("original")
    r = sub.add_parser("render")
    r.add_argument("original")
    r.add_argument("plan")
    r.add_argument("new_attempt")
    v = sub.add_parser("review")
    v.add_argument("attempt")
    v.add_argument("attestation")
    v.add_argument("--original", required=True)
    v.add_argument("--plan", required=True)
    a = p.parse_args(args)
    try:
        if a.op == "digest":
            print(sha(read(a.original)))
        elif a.op == "render":
            out = secure(a.new_attempt)
            out.mkdir(mode=0o700)
            try:
                result, receipt = burn(read(a.original), read_json(a.plan))
            except (OSError, ValueError, Stop) as exc:
                reason = str(exc) if isinstance(exc, Stop) else "input_unavailable_or_invalid"
                record(out / "Failure.json", {"status": "render_failed", "reason": reason})
                raise Stop(reason) from None
            write_new(out / "Candidate_PRIVATE.png", result)
            record(out / "Render_Receipt_PRIVATE.json", receipt)
            record(out / "Review_Template_PRIVATE.json", review_template(receipt))
            print("rendered_unreviewed")
        else:
            d = secure(a.attempt)
            if (d / "Review_Receipt_PRIVATE.json").exists() or (d / "Reviewed").exists():
                raise Stop("attempt_already_reviewed")
            candidate = read(d / "Candidate_PRIVATE.png", LIMIT * 3)
            receipt = read_json(d / "Render_Receipt_PRIVATE.json")
            try:
                # Bind acceptance to a reproducible rendering, not an edited preview or receipt.
                same_pixels, same_receipt = burn(read(a.original), read_json(a.plan))
                require((same_pixels, same_receipt) == (candidate, receipt), "candidate_or_scope_changed")
                result = finalize(receipt, candidate, read_json(a.attestation))
            except (Stop, OSError, ValueError) as exc:
                reason = str(exc) if isinstance(exc, Stop) else "attestation_unavailable_or_invalid"
                record(d / "Review_Receipt_PRIVATE.json", {"status": "review_failed", "reason": reason})
                raise Stop(reason) from None
            record(d / "Review_Receipt_PRIVATE.json", result)
            if result["status"] == "operator_review_attested":
                reviewed = d / "Reviewed"
                reviewed.mkdir(mode=0o700)
                write_new(reviewed / result["public_file_name"], candidate)
            print(result["status"])
            return 0 if result["status"] == "operator_review_attested" else 2
        return 0
    except (OSError, ValueError, Stop) as exc:
        print(str(exc) if isinstance(exc, Stop) else "local_input_or_output_unavailable",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(cli(sys.argv[1:]))
