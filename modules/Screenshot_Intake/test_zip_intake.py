"""Offline synthetic acceptance only. Astra 6.2. No real evidence or authorities."""
import io
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile
import zlib

from PIL import Image, ImageDraw, PngImagePlugin
import Zip_Intake as Z


def image(kind="PNG", width=80, height=52, color=(230, 230, 230), mode="RGB", case=None, progressive=False):
    im = Image.new(mode, (width, height), color)
    if mode == "RGB" and case is None:
        ImageDraw.Draw(im).rectangle((11, 11, 52, 14), fill=(21, 58, 96))
    if case is not None:
        draw = ImageDraw.Draw(im)
        if case == "ascenders_and_descenders":
            draw.line([(12, 5), (16, 5), (16, 20), (11, 20)], fill="black")
        elif case == "reverse_paper_bleed_through":
            draw.rectangle((20, 13, 35, 20), outline=(218, 218, 218))
        elif case == "qr_barcodes_and_account_numbers":
            for x in range(10, 24, 3):
                draw.line((x, 10, x, 21), fill="black")
        elif case == "phone_ui_and_notifications":
            draw.rectangle((0, 0, width - 1, 8), fill="black")
        else:
            draw.line((12, 13, 30, 13), fill="black")
    b = io.BytesIO()
    im.save(b, format=kind, progressive=progressive)
    return b.getvalue()


class PrivateIntake(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.output = self.root / "Output"
        self.inputs = self.root / "Inputs"
        self.review = self.root / "Review"
        for p in (self.output, self.inputs, self.review):
            p.mkdir(mode=0o700)
        self.archive = self.inputs / "Screens.zip"

    def zipped(self, entries, compression=zipfile.ZIP_DEFLATED):
        with warnings.catch_warnings(), zipfile.ZipFile(self.archive, "w", compression=compression) as z:
            warnings.simplefilter("ignore", UserWarning)
            for key, value in entries:
                z.writestr(key, value)
        self.archive.chmod(0o600)

    def put(self, path, content):
        path.write_bytes(content if isinstance(content, bytes) else Z.canonical(content))
        path.chmod(0o600)
        return path

    def error(self, code, *args):
        with self.assertRaisesRegex(Z.Hold, "^"+code+"$"):
            Z.intake(self.archive, *args, self.output)

    def verify_stage(self, batch, allowed=("Original_E1.png",)):
        self.assertEqual(set(p.name for p in batch.iterdir()),
                         {"Complete.json","INTAKE_MANIFEST_PRIVATE.json",*allowed})
        return json.loads((batch/"INTAKE_MANIFEST_PRIVATE.json").read_bytes())

    def candidate_case(self, fault=None):
        self.zipped([("Screenshot.png", image())])
        result = Z.intake(self.archive, self.output)
        batch = self.output/result["folder"]
        rec=self.verify_stage(batch)["items"][0]
        body = image(color=(180, 180, 180), case=fault)
        plan = {"schema":"evidence_redaction_plan.v1","evidence_id":"E1","original_sha256":rec["sha256"],
                "crop_rect":[0,0,80,52],"opaque_masks":[],"body_mosaics":[],"preserve_rects":[[10,10,52,14]]}
        bind = {"evidence_id":"E1","original_sha256":rec["sha256"],"redacted_sha256":Z.hashbytes(body),
                "plan_sha256":Z.hashbytes(Z.canonical(plan))}
        receipt = {"schema":"evidence_redaction_receipt.v1","policy_id":"opaque_defaults_v1",
                   "public_file_name":"Evidence_E1.png","reviewer_role":"owner","status":"operator_review_attested",
                   "width":80,"height":52,**bind,**dict.fromkeys(Z.OCR_FLAGS,True)}
        checklist = {"schema":"complaint_visual_review.v1","reviewer_role":"independent_visual_reviewer","outcome":"pass",
                     **bind,"checks":dict.fromkeys(Z.VISUAL_CHECKS,"pass")}
        if fault:
            checklist["checks"][fault] = "hold"
        locations=[self.review/x for x in ("Plan.json","Evidence_E1.png","Receipt.json","Visual.json")]
        for path, data in zip(locations, (plan,body,receipt,checklist)):
            self.put(path,data)
        return (batch, "E1", *locations), plan, receipt, checklist

    def test_exact_png_and_progressive_jpeg_copies_use_sorted_neutral_names(self):
        png,jpg = image(),image("JPEG",progressive=True)
        self.zipped([("Album/",b""),("Album/Screenshot Z.jpeg",jpg),("Screenshot A.png",png)])
        out=Z.intake(self.archive,self.output)
        self.assertEqual(out["status"],"PRIVATE_INTAKE_COMPLETE")
        self.assertEqual(out["release_status"],Z.PUBLIC_HOLD)
        folder=self.output/out["folder"]
        m=self.verify_stage(folder,("Original_E1.jpg","Original_E2.png"))
        self.assertEqual([item["member_path_private"] for item in m["items"]],["Album/Screenshot Z.jpeg","Screenshot A.png"])
        self.assertEqual((folder/"Original_E1.jpg").read_bytes(),jpg)
        self.assertEqual(m["items"][1]["sha256"],Z.hashbytes(png))
        self.assertEqual((folder/"Original_E2.png").stat().st_mode & 0o777,0o400)
        self.error("PRIVATE_INTAKE_EXISTS")

    def test_stored_screenshot(self):
        self.zipped([("Screen.png",image())],compression=zipfile.ZIP_STORED)
        report=Z.intake(self.archive,self.output)
        self.assertEqual(report["image_count"],1)

    def test_preflight_rejects_unsafe_names_without_creating_output(self):
        # String-only boundary cases. No host paths are opened from these fixture names.
        for name in ("../Table.png","/Table.png","A/../Table.png","C:/Table.png","Folder\\Table.png",
                     "Table.png.","NUL.png","Folder//Table.png","A/B/C/D.png","Picture.JPG:Other"):
            with self.subTest(name=name):
                self.zipped([(name,image())])
                self.error("ZIP_PATH")
                self.assertEqual(list(self.output.iterdir()),[])

    def test_duplicate_and_colliding_names(self):
        for entries,code in [([("One.png",image()),("One.png",image())],"ZIP_DUPLICATE_PATH"),
            ([("One.png",image()),("ONE.PNG",image())],"ZIP_DUPLICATE_PATH"),
            ([("Folder/A.png",image()),("folder/B.png",image())],"ZIP_PATH_COLLISION"),
            ([("A.png",image()),("A.png/B.png",image())],"ZIP_PATH_COLLISION")]:
            self.zipped(entries); self.error(code)
        self.assertEqual(list(self.output.iterdir()),[])

    def test_link_and_unsupported_document_names_fail_preflight(self):
        link=zipfile.ZipInfo("Image.png");link.create_system=3;link.external_attr=(stat.S_IFLNK|0o777)<<16
        self.zipped([(link,b"fixture")]);self.error("ZIP_MEMBER_TYPE")
        for name in ("Archive.zip","Book.xlsm","Slides.pptm","Application.exe","Web.svg","Tool.py","Report.pdf"):
            self.zipped([(name,b"synthetic inert bytes")]);self.error("ZIP_MEMBER_KIND")
        self.assertEqual(list(self.output.iterdir()),[])

    def test_disguised_or_trailing_container_never_completes(self):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z: z.writestr("Test.txt","synthetic")
        for body,code in [(b.getvalue(),"IMAGE_FORMAT"),(image()+b"trailing neutral text","IMAGE_CONTAINER"),
                           (image("JPEG")+b"trailing neutral text","IMAGE_CONTAINER")]:
            self.zipped([("Screen.jpg" if body.startswith(b"\xff\xd8") else "Screen.png",body)])
            self.error(code)
        self.assertFalse(any((p/"Complete.json").exists() for p in self.output.iterdir()))

    def test_bad_archive_layout_and_too_many_central_entries(self):
        self.zipped([("Screen.png",image())])
        raw=self.archive.read_bytes()
        for body in (raw[:-4], b"PREFIX"+raw, raw+b"suffix"):
            self.put(self.archive,body);self.error("ZIP_LAYOUT")
        self.zipped([(f"Screen{i}.png",image()) for i in range(Z.MAX_ENTRIES + 1)])
        self.error("ZIP_LAYOUT")
        self.assertEqual(list(self.output.iterdir()),[])

    def test_bounds_reject_expansion_and_large_image_dimensions(self):
        self.zipped([("Image.png",b"0"*(400*1024))]);self.error("ZIP_EXPANSION_BOUND")
        valid=image()
        header=struct.pack("!IIBBBBB",Z.MAX_DIM+1,1,8,2,0,0,0)
        raw=valid[:8]+struct.pack("!I",13)+b"IHDR"+header+struct.pack("!I",zlib.crc32(b"IHDR"+header))+valid[33:]
        self.zipped([("Large.png",raw)]);self.error("IMAGE_PIXEL_BOUND")
        self.assertFalse(any((p/"Complete.json").exists() for p in self.output.iterdir()))

    def test_crc_mismatch_and_bounded_codec_reject_trailing_bytes(self):
        self.zipped([("Screen.png",image())],compression=zipfile.ZIP_STORED)
        data=bytearray(self.archive.read_bytes());data[30+len("Screen.png")+10]^=1
        self.put(self.archive,bytes(data));self.error("ZIP_MEMBER_INTEGRITY")
        small=b"synthetic"
        with self.assertRaisesRegex(Z.Hold,"FIXTURE"):
            Z.inflate_exact([zlib.compress(small)+b"trailer"],len(small),15,lambda _:None,"FIXTURE")
        with self.assertRaisesRegex(Z.Hold,"FIXTURE"):
            Z.inflate_exact([zlib.compress(small)],len(small)-1,15,lambda _:None,"FIXTURE")

    def test_nonseekable_writer_standard_signed_descriptor_is_supported(self):
        class Stream(io.BytesIO):
            def seek(self, *_args):raise io.UnsupportedOperation
        b = Stream()
        with zipfile.ZipFile(b, "w", compression=zipfile.ZIP_DEFLATED) as z:z.writestr("Test.png",image())
        self.put(self.archive,b.getvalue())
        self.assertEqual(Z.intake(self.archive,self.output)["image_count"],1)

    def test_interrupted_read_cannot_write_complete_or_resume_a_partial_batch(self):
        self.zipped([("Screen.png",image())],compression=zipfile.ZIP_STORED)
        def damaged(*_args):
            yield b"first neutral fragment"
            raise OSError("synthetic interrupted read")
        with patch.object(Z,"raw_chunks",damaged), self.assertRaises(OSError):
            Z.intake(self.archive,self.output)
        partial=next(self.output.iterdir())
        self.assertTrue((partial/"Original_E1.png").exists())
        self.assertFalse((partial/"Complete.json").exists())
        with self.assertRaisesRegex(Z.Hold,"INTAKE_INCOMPLETE"): Z.sealed_item(partial,"E1")
        self.error("PRIVATE_INTAKE_EXISTS")

    def test_private_path_permission_and_input_symlink_preflight(self):
        self.zipped([("Screen.png",image())])
        self.archive.chmod(0o644)
        self.error("PRIVATE_OWNER_SCOPE")
        self.archive.chmod(0o600)
        alias=self.inputs/"Alias.zip";alias.symlink_to(self.archive)
        with self.assertRaisesRegex(Z.Hold,"PRIVATE_PATH_ALIAS"):Z.intake(alias,self.output)
        self.assertEqual(list(self.output.iterdir()),[])

    def test_exact_private_candidate_contract_and_changed_references(self):
        args,plan,receipt,visual=self.candidate_case()
        result=Z.check_candidate(*args)
        self.assertEqual(result["status"],"PRIVATE_CANDIDATE_BINDINGS_CHECKED")
        self.assertEqual(result["local_attestation_status"],"UNVERIFIED_LOCAL_ATTESTATIONS")
        self.assertEqual(result["release_status"],Z.PUBLIC_HOLD)
        for k,v in (("status","rendered_unreviewed"),("plan_sha256","0"*64),("redacted_sha256","0"*64),
                    ("enhanced_rotated_ocr_reviewed",False)):
            self.put(args[-2],{**receipt,k:v})
            with self.assertRaisesRegex(Z.Hold,"REDACTION_RECEIPT_HELD"): Z.check_candidate(*args)
        self.put(args[-2],receipt)
        self.put(args[2],{**plan,"crop_rect":[1,1,80,52]})
        with self.assertRaisesRegex(Z.Hold,"REDACTION_RECEIPT_HELD"): Z.check_candidate(*args)
        self.put(args[2],plan)
        self.put(args[-1],{**visual,"original_sha256":"7"*64})
        with self.assertRaisesRegex(Z.Hold,"VISUAL_REVIEW_HELD"): Z.check_candidate(*args)

    def test_plan_cannot_cut_out_required_evidence_or_overlap_masks(self):
        args,plan,_receipt,_visual=self.candidate_case()
        self.put(args[2],{**plan,"crop_rect":[0,0,5,5]})
        with self.assertRaisesRegex(Z.Hold,"PLAN_EVIDENCE_PRESERVATION"): Z.check_candidate(*args)
        overlapping={"rect":[11,11,30,17],"pad":8,"reason":"identifier"}
        self.put(args[2],{**plan,"opaque_masks":[overlapping]})
        with self.assertRaisesRegex(Z.Hold,"PLAN_EVIDENCE_PRESERVATION"): Z.check_candidate(*args)

    def test_every_full_resolution_check_requires_affirmative_local_record(self):
        args, _p, _r, visual = self.candidate_case()
        for key in sorted(Z.VISUAL_CHECKS):
            with self.subTest(check=key):
                for value in ("hold","low_confidence",True):
                    self.put(args[-1],{**visual,"checks":{**visual["checks"],key:value}})
                    with self.assertRaisesRegex(Z.Hold,"VISUAL_REVIEW_HELD"): Z.check_candidate(*args)
                other={k:v for k,v in visual["checks"].items() if k!=key}
                self.put(args[-1],{**visual,"checks":other})
                with self.assertRaisesRegex(Z.Hold,"VISUAL_REVIEW_HELD"): Z.check_candidate(*args)

    def test_visual_regressions_reviewer_marks_image_holds_even_when_ocr_flags_claim_pass(self):
        for fault in ("ascenders_and_descenders","reverse_paper_bleed_through","qr_barcodes_and_account_numbers",
                      "phone_ui_and_notifications","body_mosaic_and_post_mosaic_identifier_check"):
            # Different neutral source pins create a different batch for each selected fixture shape.
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as scratch:
                folder=Path(scratch).resolve()
                old=(self.output,self.inputs,self.review,self.archive)
                try:
                    self.output,self.inputs,self.review=(folder/x for x in ("Output","Inputs","Review"))
                    for path in (self.output,self.inputs,self.review):path.mkdir(mode=0o700)
                    self.archive=self.inputs/"Screens.zip"
                    args, _p, _r, _v = self.candidate_case(fault=fault)
                    with self.assertRaisesRegex(Z.Hold,"VISUAL_REVIEW_HELD"): Z.check_candidate(*args)
                finally:
                    self.output,self.inputs,self.review,self.archive=old

    def test_nonopaque_or_metadata_cannot_pass_candidate_shape(self):
        with self.assertRaisesRegex(Z.Hold,"IMAGE_CANDIDATE_NOT_OPAQUE"):
            Z.inspect_image(image(mode="RGBA", color=(120,20,20,120)),"PNG",candidate=True)
        stream=io.BytesIO()
        meta=PngImagePlugin.PngInfo();meta.add_text("Comment","neutral fixture")
        Image.new("RGB",(21,21)).save(stream,format="PNG",pnginfo=meta)
        with self.assertRaisesRegex(Z.Hold,"IMAGE_CONTAINER"):
            Z.inspect_image(stream.getvalue(),"PNG",candidate=True)

    def test_original_change_holds_even_if_stage_marker_is_unchanged(self):
        args, _p, _r, _v = self.candidate_case()
        (args[0]/"Original_E1.png").chmod(0o600)
        self.put(args[0]/"Original_E1.png",image(color=(151,162,170)))
        with self.assertRaisesRegex(Z.Hold,"ORIGINAL_CHANGED"): Z.check_candidate(*args)

    def test_multichunk_decoded_pixels_and_archive_aggregate_bounds(self):
        screen = image(width=960,height=720)
        self.zipped([("Screen A.png",screen),("Screen B.png",screen)])
        with patch.object(Z,"MAX_TOTAL",len(screen)*2-1):
            self.error("ZIP_EXPANSION_BOUND")
        self.assertEqual(list(self.output.iterdir()),[])
        self.assertEqual(Z.intake(self.archive,self.output)["image_count"],2)

    def test_cli_private_output_only(self):
        self.zipped([("Screen.png",image())])
        cli = Path(Z.__file__)
        r=subprocess.run([sys.executable,"-B",str(cli),"intake",str(self.archive),str(self.output)],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stderr)
        self.assertEqual(json.loads(r.stdout)["image_count"],1)
        self.assertNotIn("Screen.png",r.stdout)
        r2=subprocess.run([sys.executable,"-B",str(cli),"intake",str(self.archive),str(self.output)],capture_output=True,text=True)
        self.assertEqual(r2.returncode,3)
        self.assertEqual(json.loads(r2.stdout)["code"],"PRIVATE_INTAKE_EXISTS")


if __name__ == "__main__":
    unittest.main()
