"""Astra 6.2. Fixed offline project verification; no installs, network or real records."""
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CASES = (
    ("Evidence_Redaction", [sys.executable, "-B", "-m", "unittest", "-q", "test_redact"], "Ran 16 tests"),
    ("Screenshot_Intake", [sys.executable, "-B", "-m", "unittest", "-q", "test_zip_intake"], "Ran 20 tests"),
    ("Workbench", ["node", "--test", "tests/Complaint.test.mjs", "tests/Review_UI.test.mjs"], "pass 17"),
    ("Platform_Guide", [sys.executable, "-B", "Verify_Review.py"], "VERIFIED"),
    ("Platform_Compose", ["node", "--test", "Platform_Compose.test.mjs"], "pass 30"),
    ("Official_Route_Reference", ["node", "--test", "Consumer_Routes.test.mjs"], "pass 21"),
    ("Support_Case_Review", [sys.executable, "-B", "-m", "unittest", "-q", "Test_Review_States"], "Ran 32 tests"),
    ("Privacy_Rights_Design", [sys.executable, "-B", "verify.py"], "29 design acceptance specs (runtime unimplemented)"),
    ("Billing_Review", [sys.executable, "-B", "-m", "unittest", "-q", "test_corporate_draft"], "Ran 39 tests"),
)


def main():
    links = 0
    for p in sorted(ROOT.rglob("*")):
        if ".git" in p.relative_to(ROOT).parts or p.suffix not in (".md", ".html", ".canvas"):
            continue
        if p.is_symlink():
            raise RuntimeError("source link is not an ordinary file")
        if p.suffix == ".canvas":
            c = json.loads(p.read_text(encoding="utf-8"))
            ids = {n["id"] for n in c["nodes"]}
            if any(e["fromNode"] not in ids or e["toNode"] not in ids for e in c["edges"]):
                raise RuntimeError("canvas edge target is absent")
            targets = [n["file"] for n in c["nodes"] if n["type"] == "file"]
            candidates = [ROOT, p.parent]
            for q in p.parents:
                candidates.append(q)
        else:
            source = p.read_text(encoding="utf-8")
            targets = re.findall(r"\]\(([^)]+)\)", source) + re.findall(r'href="([^"]+)"', source)
            candidates = [p.parent]
        for label in targets:
            if label.startswith(("https://", "#")):
                continue
            raw = label.split("#")[0]
            if not raw:
                continue
            if not any((q / raw).resolve().is_relative_to(ROOT) and (q / raw).exists() for q in candidates):
                raise RuntimeError("missing local link: " + str(p.relative_to(ROOT)) + " " + raw)
            links += 1
    for name, command, expected in CASES:
        result = subprocess.run(command, cwd=ROOT / "modules" / name, timeout=35, text=True, capture_output=True)
        if result.returncode or expected not in result.stdout + result.stderr:
            raise RuntimeError("fixture failure in " + name + ": " + result.stdout + result.stderr)
        print(name + ": " + expected)
    print(json.dumps({"status":"VERIFIED_SYNTHETIC_SOURCE","modules":len(CASES),"synthetic_tests":175,"privacy_design_specs":29,"local_links":links},sort_keys=True))


if __name__ == "__main__":
    main()
