"""Explicit private screenshot ZIP intake. Model: Astra 6.2. No delivery or execution route."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import sys
import warnings
import zipfile
import zlib

from PIL import Image

MIB = 1024 * 1024
MAX_ZIP = 64 * MIB
MAX_MEMBER = 16 * MIB
MAX_TOTAL = 96 * MIB
MAX_PIXELS = 16_000_000
MAX_DIM = 8192
MAX_ENTRIES = 80
MAX_IMAGES = 40
MAX_RATIO = 200
CHUNK = 65536
POLICY = "complaint_zip_intake_private_v1"
PUBLIC_HOLD = "HELD_AUTHENTICATED_OWNER_APPROVAL_REQUIRED"
PNG = b"\x89PNG\r\n\x1a\n"
FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._()\-]{0,63}\Z", re.ASCII)
HEX = re.compile(r"[a-f0-9]{64}\Z", re.ASCII)
EID = re.compile(r"E[1-9][0-9]?\Z", re.ASCII)
DEV = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\..*)?\Z", re.I | re.ASCII)
SOURCE_PNG = {b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"sRGB", b"gAMA", b"cHRM", b"pHYs"}
CANDIDATE_PNG = {b"IHDR", b"IDAT", b"IEND"}
MASK_REASONS = {"identifier","barcode","background_text","body_identifier","secret","unrelated"}
OCR_FLAGS = {"owner_full_resolution_verified", "original_ocr_reviewed", "output_ocr_reviewed",
             "enhanced_rotated_ocr_reviewed", "meaning_preserved_verified",
             "metadata_stripped_verified", "identifiers_and_body_checked"}
VISUAL_CHECKS = {"full_resolution_original_and_candidate", "before_after_alignment",
                 "corners_and_mask_edges", "ascenders_and_descenders", "rotated_and_enhanced_views",
                 "reverse_paper_bleed_through", "body_mosaic_and_post_mosaic_identifier_check",
                 "phone_ui_and_notifications", "qr_barcodes_and_account_numbers",
                 "opaque_rgb_and_metadata", "meaning_and_required_evidence_text",
                 "uncertainty_resolved_and_exact_rehash"}


class Hold(ValueError):
    """Return only stable codes to a CLI caller."""


def must(condition, code):
    if not condition:
        raise Hold(code)


def hashbytes(value):
    return sha256(value).hexdigest()


def hex_digest(value):
    return type(value) is str and HEX.fullmatch(value) is not None


def unique(fields):
    value = dict(fields)
    must(len(value) == len(fields), "DUPLICATE_JSON_FIELD")
    return value


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("ascii")


def json_read(data):
    try:
        return json.loads(data.decode("utf-8", "strict"), object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(Hold("INPUT_JSON")))
    except (ValueError, UnicodeError, RecursionError) as error:
        if isinstance(error, Hold):
            raise
        raise Hold("INPUT_JSON") from None


def exact(value, keys, code):
    must(type(value) is dict and set(value) == set(keys), code)


def file_key(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size, info.st_ctime_ns, info.st_mtime_ns)


def private_scope(path):
    # No verified Windows owner ACL and reparse safe open implementation in this pilot.
    must(os.name == "posix" and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"), "NATIVE_PRIVATE_SCOPE_UNVERIFIED")
    p = Path(os.path.abspath(path))
    must(not p.as_posix().startswith("//") and p.resolve(strict=True) == p, "PRIVATE_PATH_ALIAS")
    for level in (p.parent, *p.parent.parents):
        info = level.lstat()
        must(stat.S_ISDIR(info.st_mode) and info.st_uid in (0, os.getuid())
             and (info.st_mode & 0o022 == 0 or info.st_mode & 0o1000), "PRIVATE_PARENT_SCOPE")
    info = p.lstat()
    must(info.st_uid == os.getuid() and info.st_mode & 0o077 == 0, "PRIVATE_OWNER_SCOPE")
    return p


def directory(path):
    p = private_scope(path)
    must(stat.S_ISDIR(p.lstat().st_mode), "PRIVATE_DIRECTORY_SCOPE")
    return p


@contextmanager
def ordinary(path, cap):
    p = private_scope(path)
    baseline = p.lstat()
    must(stat.S_ISREG(baseline.st_mode) and baseline.st_nlink == 1 and 0 < baseline.st_size <= cap,
         "INPUT_FILE_SCOPE")
    flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(p, flags), "rb") as stream:
        must(file_key(baseline) == file_key(os.fstat(stream.fileno())), "INPUT_CHANGED")
        yield stream, baseline.st_size
        must(file_key(baseline) == file_key(os.fstat(stream.fileno())) == file_key(p.lstat()), "INPUT_CHANGED")


def private_data(path, max_size):
    with ordinary(path, max_size) as (stream, size):
        data = stream.read(max_size + 1)
        must(len(data) == size, "INPUT_CHANGED")
        return data


def write_new(path, mode, data):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, mode), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())


def sync_directory(path):
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path, flags)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def hash_stream(stream, size):
    h = sha256()
    total = 0
    stream.seek(0)
    while data := stream.read(CHUNK):
        total += len(data)
        must(total <= size, "INPUT_CHANGED")
        h.update(data)
    must(total == size, "INPUT_CHANGED")
    stream.seek(0)
    return h.hexdigest()


def archive_layout(stream, size):
    # Bound the central directory count before ZipFile parses it. Narrow ZIP32 only.
    must(size >= 22, "ZIP_LAYOUT")
    stream.seek(-22, os.SEEK_END)
    sig, disk, central_disk, n_disk, n_all, central_size, offset, comments = struct.unpack("<4s4H2IH", stream.read(22))
    must(sig == b"PK\x05\x06" and (disk, central_disk, comments) == (0, 0, 0)
         and n_disk == n_all and 0 < n_all <= MAX_ENTRIES and 0 < central_size <= 128 * 1024
         and offset + central_size == size - 22 and offset > 0, "ZIP_LAYOUT")
    stream.seek(0)
    must(stream.read(4) == b"PK\x03\x04", "ZIP_LAYOUT")
    stream.seek(0)
    return offset, n_all


def name_parts(name, is_dir):
    must(type(name) is str and len(name) <= 196 and not name.startswith(("/", "\\")) and "\\" not in name,
         "ZIP_PATH")
    name = name[:-1] if is_dir else name
    nodes = name.split("/")
    must(1 <= len(nodes) <= 3 and all(TOKEN.fullmatch(n) and not n.endswith((".", " "))
                                     and not DEV.fullmatch(n) for n in nodes), "ZIP_PATH")
    return nodes


def limited_extra(raw):
    # Accept bounded timestamp/ownership metadata only. Extra fields never reach output payloads.
    allowed = {0x5455, 0x7875, 0x000a}
    seen = set()
    offset = 0
    while offset < len(raw):
        must(len(raw) - offset >= 4, "ZIP_EXTRA")
        kind, size = struct.unpack_from("<HH", raw, offset)
        must(kind in allowed and kind not in seen and 0 < size <= 40 and offset + 4 + size <= len(raw), "ZIP_EXTRA")
        seen.add(kind)
        offset += 4 + size


@dataclass(frozen=True)
class Member:
    info: zipfile.ZipInfo
    kind: str
    source: str
    data_offset: int


def members(stream, store, offset, count):
    infos = store.infolist()
    must(len(infos) == count and store.start_dir == offset and not store.comment, "ZIP_LAYOUT")
    explicit = set()
    path_types = {}
    selected = []
    expanded = 0
    next_offset = 0
    for info in sorted(infos, key=lambda x: x.header_offset):
        is_dir = info.is_dir()
        name = info.filename
        must(info.orig_filename == name and info.header_offset == next_offset and not info.comment, "ZIP_LAYOUT")
        parts = name_parts(name, is_dir)
        exact_name = "/".join(parts)
        folded = exact_name.casefold()
        must(folded not in explicit, "ZIP_DUPLICATE_PATH")
        explicit.add(folded)
        for i in range(1, len(parts) + 1):
            value = "/".join(parts[:i])
            role = "dir" if i < len(parts) or is_dir else "file"
            key = value.casefold()
            must(path_types.setdefault(key, (value, role)) == (value, role), "ZIP_PATH_COLLISION")
        mode = info.external_attr >> 16
        filetype = stat.S_IFMT(mode)
        must(info.create_system in (0, 3) and filetype in (0, stat.S_IFDIR if is_dir else stat.S_IFREG)
             and (not info.external_attr & 0x10 or is_dir) and not info.external_attr & 0x400,
             "ZIP_MEMBER_TYPE")
        flags = info.flag_bits
        method = info.compress_type
        must(method in (0, 8) and not flags & ~(0x808 | (0x6 if method == 8 else 0))
             and info.extract_version <= 20 and info.volume == 0, "ZIP_MEMBER_FEATURE")
        limited_extra(info.extra)
        if is_dir:
            must(info.file_size == info.CRC == 0 and (method == 0 and info.compress_size == 0
                 or method == 8 and 1 <= info.compress_size <= 16), "ZIP_DIRECTORY_SCOPE")
        else:
            suffix = Path(parts[-1]).suffix.lower()
            must(suffix in FORMATS and not any(p.lower() in {"__macosx"} for p in parts), "ZIP_MEMBER_KIND")
            must(0 < info.file_size <= MAX_MEMBER and 0 < info.compress_size <= MAX_MEMBER
                 and info.file_size <= MAX_RATIO * info.compress_size
                 and (method != 0 or info.file_size == info.compress_size), "ZIP_EXPANSION_BOUND")
            expanded += info.file_size
            must(expanded <= MAX_TOTAL, "ZIP_EXPANSION_BOUND")
        stream.seek(next_offset)
        raw = stream.read(30)
        must(len(raw) == 30, "ZIP_LAYOUT")
        a, version, local_flags, local_method, _, _, crc, packed, unpacked, n, x = struct.unpack("<4s5H3I2H", raw)
        must(a == b"PK\x03\x04" and version == info.extract_version and (flags, method) == (local_flags, local_method)
             and n == len(name) and x <= 128 and stream.read(n) == name.encode("ascii"), "ZIP_HEADER_MISMATCH")
        limited_extra(stream.read(x))
        must(stream.tell() == next_offset + 30 + n + x, "ZIP_HEADER_MISMATCH")
        start_data = stream.tell()
        if not is_dir:
            selected.append(Member(info, FORMATS[suffix], exact_name, start_data))
        elif method == 8:
            inflate_exact(raw_chunks(stream, start_data, info.compress_size), 0, -15, lambda _: None,
                          "ZIP_DIRECTORY_SCOPE")
        next_offset = start_data + info.compress_size
        expected = (info.CRC, info.compress_size, info.file_size)
        if flags & 8:
            must((crc, packed, unpacked) == (0, 0, 0), "ZIP_HEADER_MISMATCH")
            stream.seek(next_offset)
            descriptor = stream.read(16)
            must(len(descriptor) == 16 and struct.unpack("<4s3I", descriptor) == (b"PK\x07\x08", *expected),
                 "ZIP_HEADER_MISMATCH")
            next_offset += 16
        else:
            must((crc, packed, unpacked) == expected, "ZIP_HEADER_MISMATCH")
        must(next_offset <= offset, "ZIP_LAYOUT")
    must(next_offset == offset and 0 < len(selected) <= MAX_IMAGES, "ZIP_LAYOUT")
    return sorted(selected, key=lambda item: (item.source.casefold(), item.source))


def dimensions(w, h):
    must(0 < w <= MAX_DIM and 0 < h <= MAX_DIM and w * h <= MAX_PIXELS, "IMAGE_PIXEL_BOUND")


def inflate_exact(pieces, expected, wbits, emit, code):
    d = zlib.decompressobj(wbits)
    n = 0
    try:
        for piece in pieces:
            while piece:
                must(not d.eof, code)
                out = d.decompress(piece, min(CHUNK, expected - n + 1))
                n += len(out)
                must(n <= expected and not d.unused_data, code)
                emit(out)
                piece = d.unconsumed_tail
    except zlib.error:
        raise Hold(code) from None
    must(d.eof and n == expected and not d.unused_data and not d.unconsumed_tail, code)


def png_stream_length(w, h, depth, color, interlace):
    options = {0:{1,2,4,8,16}, 2:{8,16}, 3:{1,2,4,8}, 4:{8,16}, 6:{8,16}}
    must(color in options and depth in options[color], "IMAGE_CONTAINER")
    bits = depth * {0:1,2:3,3:1,4:2,6:4}[color]
    if not interlace:
        return h * (1 + (w * bits + 7)//8)
    passes = ((0,0,8,8),(4,0,8,8),(0,4,4,8),(2,0,4,4),(0,2,2,4),(1,0,2,2),(0,1,1,2))
    expected = 0
    for x,y,ix,iy in passes:
        if x < w and y < h:
            cols, rows = (w-x+ix-1)//ix, (h-y+iy-1)//iy
            expected += rows * (1 + (cols * bits + 7)//8)
    return expected


def png_structure(data, candidate=False):
    must(data.startswith(PNG), "IMAGE_FORMAT")
    allowed = CANDIDATE_PNG if candidate else SOURCE_PNG
    pos = 8
    seen = set()
    idat_closed = False
    pixels = None
    parts = []
    expected = 0
    count = 0
    while pos + 12 <= len(data):
        n, kind = struct.unpack_from("!I4s", data, pos)
        end = pos + n + 12
        count += 1
        must(count <= 4096 and kind in allowed and end <= len(data)
             and (pos != 8 or kind == b"IHDR") and (kind == b"IDAT" or kind not in seen), "IMAGE_CONTAINER")
        must(zlib.crc32(memoryview(data)[pos + 4:end - 4]) == struct.unpack_from("!I", data, end-4)[0],
             "IMAGE_CONTAINER")
        if kind == b"IHDR":
            must(pos == 8 and n == 13, "IMAGE_CONTAINER")
            w, h, depth, color, comp, filters, interlace = struct.unpack_from("!IIBBBBB", data, pos+8)
            dimensions(w, h)
            must((comp, filters) == (0, 0) and interlace in (0, 1), "IMAGE_CONTAINER")
            if candidate:
                must((depth, color, interlace) == (8, 2, 0), "IMAGE_CANDIDATE_NOT_OPAQUE")
            pixels = (w, h)
            expected = png_stream_length(w,h,depth,color,interlace)
        if kind == b"IDAT":
            must(not idat_closed and pixels is not None, "IMAGE_CONTAINER")
            parts.append(memoryview(data)[pos+8:end-4])
        elif b"IDAT" in seen:
            idat_closed = True
        if kind == b"IEND":
            must(n == 0 and b"IDAT" in seen and end == len(data), "IMAGE_CONTAINER")
            inflate_exact(parts, expected, 15, lambda _: None, "IMAGE_DEFLATE_BOUND")
            return pixels
        seen.add(kind)
        pos = end
    raise Hold("IMAGE_CONTAINER")


def jpeg_structure(data):
    must(data.startswith(b"\xff\xd8\xff"), "IMAGE_FORMAT")
    pos = 2
    h_w = None
    scan = False
    saw_scan = False
    marker_count = 0
    while pos < len(data):
        if scan:
            marker_at = data.find(b"\xff", pos)
            must(marker_at >= 0, "IMAGE_CONTAINER")
            pos = marker_at
        must(data[pos] == 255, "IMAGE_CONTAINER")
        while pos < len(data) and data[pos] == 255:
            pos += 1
        must(pos < len(data), "IMAGE_CONTAINER")
        mark, pos = data[pos], pos+1
        if scan and (mark == 0 or 208 <= mark <= 215):
            continue
        marker_count += 1
        must(marker_count <= 4096, "IMAGE_CONTAINER")
        scan = False
        if mark == 217:
            must(saw_scan and h_w is not None and pos == len(data), "IMAGE_CONTAINER")
            return h_w
        must(mark in {192, 193, 194, 196, 219, 221, 218, 224, 225, 226, 238} and pos+2 <= len(data), "IMAGE_CONTAINER")
        n = struct.unpack_from("!H", data, pos)[0]
        must(n >= 2 and pos+n <= len(data), "IMAGE_CONTAINER")
        body = data[pos+2:pos+n]
        pos += n
        if mark in (192, 193, 194):
            must(h_w is None and len(body) >= 6 and body[0] == 8, "IMAGE_CONTAINER")
            h, w = struct.unpack_from("!HH", body, 1)
            dimensions(w, h)
            h_w = (w, h)
        if mark >= 224:
            signature = {224: b"JFIF\x00", 225: b"Exif\x00\x00", 226: b"ICC_PROFILE\x00", 238: b"Adobe"}[mark]
            must(body.startswith(signature) and b"PK\x03\x04" not in body and b"PK\x05\x06" not in body, "IMAGE_CONTAINER")
        if mark == 218:
            must(h_w is not None, "IMAGE_CONTAINER")
            saw_scan = True
            scan = True
    raise Hold("IMAGE_CONTAINER")


def inspect_image(data, kind, candidate=False):
    size = png_structure(data, candidate) if kind == "PNG" else jpeg_structure(data)
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            for verify in (True, False):
                with Image.open(io.BytesIO(data), formats=[kind]) as im:
                    must(im.format == kind and im.size == size and getattr(im, "n_frames", 1) == 1
                         and im.mode in {"1","L","LA","P","RGB","RGBA"}, "IMAGE_FORMAT")
                    if verify:
                        im.verify()
                    else:
                        im.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        if isinstance(error, Hold):
            raise
        raise Hold("IMAGE_DECODE") from None
    return size


def raw_chunks(stream, offset, length):
    stream.seek(offset)
    remaining = length
    while remaining:
        data = stream.read(min(CHUNK, remaining))
        must(bool(data), "ZIP_READ_LENGTH")
        remaining -= len(data)
        yield data


def copy_member(stream, member, target):
    count = crc = 0
    h = sha256()
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(target, flags, 0o600), "wb") as dest:
        def emit(data):
            nonlocal count, crc
            count += len(data)
            must(count <= member.info.file_size and count <= MAX_MEMBER, "ZIP_READ_BOUND")
            h.update(data)
            crc = zlib.crc32(data, crc)
            dest.write(data)
        # Central metadata comes from stdlib zipfile. The bounded raw stream additionally
        # requires exact DEFLATE termination; it never truncates to a declared output size.
        pieces = raw_chunks(stream, member.data_offset, member.info.compress_size)
        if member.info.compress_type == zipfile.ZIP_DEFLATED:
            inflate_exact(pieces, member.info.file_size, -15, emit, "ZIP_DEFLATE_BOUND")
        else:
            for data in pieces:
                emit(data)
        must(count == member.info.file_size and crc == member.info.CRC, "ZIP_MEMBER_INTEGRITY")
        dest.flush()
        os.fchmod(dest.fileno(), 0o400)
        os.fsync(dest.fileno())
    checked = private_data(target, MAX_MEMBER)
    must(hashbytes(checked) == h.hexdigest(), "INPUT_CHANGED")
    w, hgt = inspect_image(checked, member.kind)
    return {"sha256": h.hexdigest(), "bytes": count, "width": w, "height": hgt}


def intake(zip_path, output_root):
    root = directory(output_root)
    source = private_scope(zip_path)
    must(root not in (source, *source.parents), "PRIVATE_ROOTS_OVERLAP")
    with ordinary(source, MAX_ZIP) as (stream, size):
        offset, count = archive_layout(stream, size)
        digest = hash_stream(stream, size)
        with zipfile.ZipFile(stream, "r") as store:
            chosen = members(stream, store, offset, count)
            folder = root / ("Private_Intake_" + digest[:24])
            try:
                folder.mkdir(mode=0o700)
            except FileExistsError:
                raise Hold("PRIVATE_INTAKE_EXISTS") from None
            sync_directory(root)
            items = []
            for n, member in enumerate(chosen, 1):
                eid = f"E{n}"
                target = "Original_" + eid + (".png" if member.kind=="PNG" else ".jpg")
                record = copy_member(stream, member, folder / target)
                items.append({"id": eid, "member_path_private": member.source, "original_file": target,
                              "format": member.kind, **record})
        must(hash_stream(stream, size) == digest, "INPUT_CHANGED")
    manifest = canonical({"schema":"complaint_zip_intake_manifest.v1","policy":POLICY,"archive_sha256":digest,
                          "archive_bytes":size,"items":items,"release_status":PUBLIC_HOLD}) + b"\n"
    write_new(folder / "INTAKE_MANIFEST_PRIVATE.json", 0o400, manifest)
    sync_directory(folder)
    write_new(folder / "Complete.json", 0o400, canonical({"status":"PRIVATE_INTAKE_COMPLETE",
        "manifest_sha256":hashbytes(manifest),"release_status":PUBLIC_HOLD}) + b"\n")
    sync_directory(folder)
    return {"status":"PRIVATE_INTAKE_COMPLETE","folder":folder.name,"image_count":len(items),"release_status":PUBLIC_HOLD}


def sealed_item(batch, eid):
    must(type(eid) is str and EID.fullmatch(eid) and int(eid[1:]) <= MAX_IMAGES, "EVIDENCE_ID")
    root = directory(batch)
    marker_path = root / "Complete.json"
    must(marker_path.exists(), "INTAKE_INCOMPLETE")
    complete = json_read(private_data(marker_path, 16000))
    manifest_bytes = private_data(root / "INTAKE_MANIFEST_PRIVATE.json", 100000)
    must(complete == {"status":"PRIVATE_INTAKE_COMPLETE","manifest_sha256":hashbytes(manifest_bytes),
                      "release_status":PUBLIC_HOLD}, "INTAKE_RECEIPT_HELD")
    manifest = json_read(manifest_bytes)
    must(type(manifest) is dict and manifest.get("schema") == "complaint_zip_intake_manifest.v1"
         and manifest.get("release_status") == PUBLIC_HOLD and manifest.get("policy") == POLICY
         and hex_digest(manifest.get("archive_sha256")) and root.name == "Private_Intake_" + manifest["archive_sha256"][:24]
         and type(manifest.get("items")) is list and 0 < len(manifest["items"]) <= MAX_IMAGES, "INTAKE_RECEIPT_HELD")
    candidates = [x for x in manifest["items"] if type(x) is dict and x.get("id") == eid]
    must(len(candidates) == 1, "EVIDENCE_ID")
    rec = candidates[0]
    ext = {"PNG":".png","JPEG":".jpg"}.get(rec.get("format"))
    must(ext is not None and rec.get("original_file") == "Original_" + eid + ext and hex_digest(rec.get("sha256")),
         "INTAKE_RECEIPT_HELD")
    return root, rec


def geometry(plan, original, kind, native_size):
    # Match the reviewed redaction worker's oriented crop and preserve rules.
    with Image.open(io.BytesIO(original), formats=[kind]) as image:
        orientation = image.getexif().get(274, 1) if kind == "JPEG" else 1
    w, h = native_size
    if orientation in (5,6,7,8):
        w, h = h, w
    def rect(value):
        must(type(value) is list and len(value) == 4 and all(type(n) is int and 0 <= n <= MAX_DIM for n in value)
             and value[0] < value[2] and value[1] < value[3], "PLAN_GEOMETRY")
        return tuple(value)
    def contains(a,b):
        return a[0] <= b[0] and a[1] <= b[1] and b[2] <= a[2] and b[3] <= a[3]
    def intersects(a,b):
        return max(a[0],b[0]) < min(a[2],b[2]) and max(a[1],b[1]) < min(a[3],b[3])
    crop = rect(plan["crop_rect"])
    must(contains((0,0,w,h),crop), "PLAN_GEOMETRY")
    for k in ("opaque_masks","body_mosaics","preserve_rects"):
        must(type(plan[k]) is list and len(plan[k]) <= 64, "PLAN_GEOMETRY")
    preserve = [rect(x) for x in plan["preserve_rects"]]
    must(preserve and all(contains(crop,p) for p in preserve), "PLAN_EVIDENCE_PRESERVATION")
    masks = []
    for m in plan["opaque_masks"]:
        exact(m, {"rect","pad","reason"}, "PLAN_GEOMETRY")
        x0,y0,x1,y1 = area = rect(m["rect"])
        pad = m["pad"]
        must(contains(crop,area) and type(pad) is int and 8 <= pad <= 256
             and type(m["reason"]) is str and m["reason"] in MASK_REASONS, "PLAN_GEOMETRY")
        masks.append((max(crop[0],x0-pad),max(crop[1],y0-pad),min(crop[2],x1+pad),min(crop[3],y1+pad)))
    for m in plan["body_mosaics"]:
        x0,y0,x1,y1 = area = rect(m)
        must(contains(crop,area) and x1-x0 >= 24 and y1-y0 >= 24, "PLAN_GEOMETRY")
        masks.append(area)
    must(not any(intersects(m,p) for m in masks for p in preserve), "PLAN_EVIDENCE_PRESERVATION")
    return crop[2]-crop[0], crop[3]-crop[1]


def check_candidate(batch, eid, plan_path, candidate_path, receipt_path, visual_path):
    root, rec = sealed_item(batch, eid)
    orig = private_data(root / rec["original_file"], MAX_MEMBER)
    must(hashbytes(orig) == rec["sha256"] and len(orig)==rec.get("bytes"), "ORIGINAL_CHANGED")
    plan = json_read(private_data(plan_path, 100000))
    exact(plan, {"schema","evidence_id","original_sha256","crop_rect","opaque_masks","body_mosaics","preserve_rects"}, "PLAN_SCOPE")
    must(plan["schema"] == "evidence_redaction_plan.v1" and plan["evidence_id"] == eid
         and plan["original_sha256"] == rec["sha256"], "PLAN_SCOPE")
    must(type(rec.get("width")) is int and type(rec.get("height")) is int, "INTAKE_RECEIPT_HELD")
    expected_size = geometry(plan, orig, rec["format"], (rec["width"],rec["height"]))
    plan_sha = hashbytes(canonical(plan))
    must(Path(candidate_path).name == "Evidence_" + eid + ".png", "CANDIDATE_NAME")
    candidate = private_data(candidate_path, MAX_MEMBER)
    cand_sha = hashbytes(candidate)
    must(cand_sha != rec["sha256"], "CANDIDATE_EQUALS_ORIGINAL")
    receipt = json_read(private_data(receipt_path, 100000))
    binding = {"evidence_id":eid,"original_sha256":rec["sha256"],"redacted_sha256":cand_sha,"plan_sha256":plan_sha}
    must(type(receipt) is dict and receipt.get("schema") == "evidence_redaction_receipt.v1"
         and receipt.get("policy_id") == "opaque_defaults_v1" and receipt.get("status") == "operator_review_attested"
         and receipt.get("reviewer_role") == "owner" and receipt.get("public_file_name") == "Evidence_" + eid + ".png"
         and all(receipt.get(k) == v for k,v in binding.items()) and all(receipt.get(k) is True for k in OCR_FLAGS),
         "REDACTION_RECEIPT_HELD")
    w, h = inspect_image(candidate, "PNG", candidate=True)
    must((receipt.get("width"), receipt.get("height")) == (w, h) == expected_size, "CANDIDATE_GEOMETRY_CHANGED")
    visual = json_read(private_data(visual_path, 100000))
    exact(visual, {"schema","reviewer_role","outcome","checks",*binding.keys()}, "VISUAL_REVIEW_HELD")
    must(visual["schema"] == "complaint_visual_review.v1" and visual["reviewer_role"]=="independent_visual_reviewer"
         and visual["outcome"] == "pass" and all(visual.get(k) == v for k,v in binding.items()), "VISUAL_REVIEW_HELD")
    exact(visual["checks"], VISUAL_CHECKS, "VISUAL_REVIEW_HELD")
    must(all(v == "pass" for v in visual["checks"].values()), "VISUAL_REVIEW_HELD")
    return {"status":"PRIVATE_CANDIDATE_BINDINGS_CHECKED","local_attestation_status":"UNVERIFIED_LOCAL_ATTESTATIONS",
            "release_status":PUBLIC_HOLD,"evidence_id":eid,"originalSha256":rec["sha256"],
            "redactedSha256":cand_sha,"expectedPlanSha256":plan_sha}


def main():
    parser = argparse.ArgumentParser(description="Local private screenshot ZIP intake and candidate integrity checks.")
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("intake")
    for key in ("archive","private_output"):
        ingest.add_argument(key)
    review = sub.add_parser("check-candidate")
    for key in ("batch","evidence_id","plan","candidate","receipt","visual"):
        review.add_argument(key)
    ns = parser.parse_args()
    args = vars(ns)
    try:
        report = intake(args["archive"], args["private_output"]) if ns.command == "intake" else             check_candidate(*(args[key] for key in ("batch","evidence_id","plan","candidate","receipt","visual")))
        print(canonical(report).decode("ascii"))
        return 0
    except Hold as error:
        print(canonical({"status":"HELD","code":str(error),"release_status":PUBLIC_HOLD}).decode("ascii"))
        return 3
    except (OSError, TypeError, RuntimeError, OverflowError, zlib.error, zipfile.BadZipFile,
            zipfile.LargeZipFile, struct.error):
        print(canonical({"status":"HELD","code":"LOCAL_INPUT_OR_INTERRUPTION","release_status":PUBLIC_HOLD}).decode("ascii"))
        return 3
    except KeyboardInterrupt:
        print(canonical({"status":"HELD","code":"LOCAL_INPUT_OR_INTERRUPTION","release_status":PUBLIC_HOLD}).decode("ascii"))
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
