"""Fabricated visual fixture only. Model: GPT Astra 6.2."""
from pathlib import Path
import json
import sys

from PIL import Image, ImageDraw, ImageFont

import redact as r


def make(out):
    root = Path(out)
    root.mkdir()
    drawing = Image.new("RGB", (480, 240), (246, 246, 240))
    canvas = ImageDraw.Draw(drawing)
    regular = ImageFont.load_default(size=18)
    canvas.text((10, 4), "SYNTHETIC TOP SCREEN LABEL", fill=(27, 40, 60), font=regular)
    canvas.text((18, 26), "SYNTHETIC RECEIPT", fill=(27, 40, 60), font=regular)
    canvas.text((20, 58), "SAMPLE PRIVATE MARK", fill=(97, 62, 82), font=regular)
    canvas.text((22, 207), "FAINT SAMPLE BACK TEXT", fill=(165, 165, 164), font=regular)
    canvas.polygon([(39,114),(70,109),(132,167),(142,191),(106,184),(48,156)], fill=(150, 88, 57))
    canvas.polygon([(70,115),(77,132),(109,144),(96,161),(83,143),(75,151)], fill=(219, 161, 123))
    canvas.text((71, 146), "MARK", fill=(48, 39, 38), font=regular)
    canvas.rectangle((226, 86, 470, 161), outline=(32, 65, 96), width=2)
    canvas.text((240, 100), "Sample service", fill=(21, 48, 75), font=regular)
    canvas.text((240, 129), "Amount $42.00", fill=(21, 48, 75), font=regular)
    raw=root/"Synthetic_Original.png"
    drawing.save(raw)
    plan={
        "schema":"evidence_redaction_plan.v1",
        "evidence_id":"E1",
        "original_sha256":r.sha(raw.read_bytes()),
        "crop_rect":[12,23,476,231],
        "opaque_masks":[
            {"rect":[19,61,215,80],"pad":10,"reason":"identifier"},
            {"rect":[20,207,267,227],"pad":8,"reason":"background_text"},
            {"rect":[70,147,119,166],"pad":9,"reason":"body_identifier"}
        ],
        "body_mosaics":[[25,99,154,199]],
        "preserve_rects":[[226,86,471,162]]
    }
    (root/"Synthetic_Demo_Plan.json").write_text(json.dumps(plan,indent=2))


if __name__ == "__main__":
    make(sys.argv[1])
