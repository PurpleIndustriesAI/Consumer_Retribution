# Model: Astra 6.2. Only verification of the local documentation bundle.
from hashlib import sha256
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json, re

root = Path(__file__).resolve().parent
def require(ok, why):
    if not ok:
        raise SystemExit(why)

class Index(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids, self.links, self.executable = [], [], []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs: self.ids.append(attrs["id"])
        if tag == "a" and attrs.get("href"): self.links.append(attrs["href"])
        if tag in ("script", "iframe", "object", "embed", "img", "link") or any(k.startswith("on") for k in attrs):
            self.executable.append(tag)

manifest = dict(row.split("  ", 1)[::-1] for row in (root/"SHA256SUMS.txt").read_text().splitlines())
paths = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
require(set(manifest)|{"SHA256SUMS.txt"}==paths,"inventory mismatch")
for path, expected in manifest.items():
    require(re.fullmatch(r"[a-zA-Z0-9_./-]+",path) and not {"..", "."} & set(Path(path).parts),"unsafe listing")
    require(sha256((root/path).read_bytes()).hexdigest()==expected,"hash mismatch")
catalog = json.loads((root/"Catalog.json").read_text())
require({entry["path"] for entry in catalog["files"]}==paths and catalog["model"]=="Astra 6.2","catalog mismatch")
index = Index()
index.feed((root/"INDEX.html").read_text())
require("TOC" in index.ids and len(set(index.ids))==len(index.ids) and not index.executable,"unexpected HTML")
platform_host = {"support.reddithelp.com","business-auth.facebook.com","docs.x.com","help.x.com","about.fb.com"}
def link_check(source, value):
    url = urlsplit(value)
    if url.scheme:
        require(url.scheme=="https" and url.hostname in platform_host and not url.username and not url.query,"unsafe external reference")
        return
    path = (source.parent/unquote(url.path)).resolve() if url.path else source
    target = path.relative_to(root).as_posix()
    require(target in paths,"broken file link: "+target)
    if url.fragment:
        require(target in {"Platform_Guide.md","INDEX.html"} and url.fragment in index.ids,"broken section link")
for link in index.links:
    link_check(root/"INDEX.html",link)
for path in paths:
    if path.endswith(".md"):
        src=root/path
        for url in re.findall(r"\]\(([^()]+)\)",src.read_text()):
            link_check(src,url)
canvas=json.loads((root/"Mind_Map.canvas").read_text())
nodes={n["id"] for n in canvas["nodes"]}
require(len(nodes)==len(canvas["nodes"]) and all(e["fromNode"] in nodes and e["toNode"] in nodes for e in canvas["edges"]),"broken node link")
fixtures=json.loads((root/"Fixture_Cases.json").read_text())
require(fixtures["status"]=="test_specifications_not_new_app_results" and len({c["id"] for c in fixtures["cases"]})==28,"fixture specification mismatch")
sample=(root/"Synthetic_Example.md").read_text()
for header in ("Reddit","Instagram","X","Threads","Facebook"):
    content=sample.split("## "+header+"\n",1)[1].split("\n##",1)[0].strip()
    require("$60" in content and "asking" in content.lower() or "$60" in content and "requesting" in content.lower(),"example missing remedy: "+header)
    require("marked complete" in content and ("I did not" in content or "I didn't" in content or "I saw no" in content),"example lost qualification: "+header)
    if header in ("X","Threads","Facebook"):
        require(len(content.encode("ascii")) <= {"X":250,"Threads":450,"Facebook":1200}[header],"ASCII fixture draft too long")
discoverability=(root/"Discoverability.md").read_text()
for literal in ("## Strong opening and concrete evidence", "## Optional manual adaptation and dedupe",
                "normalized_destination_id", "material_change_fingerprint",
                "Exclude private evidence IDs, event IDs, new confirming references",
                "An actual event date may contribute only if it is an approved, materially relevant proposition"):
    require(literal in discoverability,"missing discoverability control: "+literal)
required={"duplicate_update","meaningful_update","relevance_and_tag_limits","tag_privacy","repeated_manual_unknown","unsupported_strong_opening","composition_changed_after_approval","different_destination_is_not_campaign","unknown_invoice_chronology","same_proposition_new_provenance","confirmed_public_material_change"}
require(required <= {case["id"] for case in fixtures["cases"]} and len(nodes)==8,"V3 cases or mind map absent")
thread=sample.split("## Threads\n",1)[1].split("\n##",1)[0].strip()
require(thread.startswith("My May internet bill shows a $60 charge. Two May visits were marked complete."),"Threads invented issuance chronology")
for platform in ("Reddit","Instagram","X","Threads","Facebook"):
    lines=[line for line in discoverability.splitlines() if line.startswith("| "+platform+" |")]
    require(len(lines)==1 and "$60" in lines[0],"discoverability example absent: "+platform)
print(f"VERIFIED {len(manifest)} file hashes, eight graph nodes, linked HTML and Wiki, five draft examples; 28 cases specified")
