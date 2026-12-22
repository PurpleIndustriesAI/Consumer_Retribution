"""Read-only documentation integrity; never runs app or network."""
from pathlib import Path, PureWindowsPath, PurePosixPath
from hashlib import sha256
from html.parser import HTMLParser
from urllib.parse import urlsplit
import json,re
root=Path(__file__).resolve().parent
seen=set()
for row in (root/'SHA256SUMS.txt').read_text().splitlines():
    sha,p=row.split('  ',1)
    assert re.fullmatch(r'[a-f0-9]{64}',sha) and re.fullmatch(r'[A-Za-z0-9_./-]+',p)
    assert p not in seen and not p.startswith('/') and '..' not in Path(p).parts
    f=root/p
    assert f.is_file() and not f.is_symlink() and sha256(f.read_bytes()).hexdigest()==sha,p
    seen.add(p)
def archive_key(path, base):
    return path.relative_to(base).as_posix()
# Verify the actual serializer on both path flavors without requiring a second OS.
for flavor, target in ((PureWindowsPath,'C:/neutral/root'),(PurePosixPath,'/neutral/root')):
    sample_root=flavor(target)
    nested=sample_root / 'Wiki' / 'Home.md'
    assert archive_key(nested,sample_root)=='Wiki/Home.md'
    assert archive_key(sample_root / 'INDEX.html',sample_root)=='INDEX.html'
assert set(seen)|{'SHA256SUMS.txt'}=={archive_key(x,root) for x in root.rglob('*') if x.is_file()}
class Links(HTMLParser):
    def __init__(self): super().__init__(); self.files=set()
    def handle_starttag(self,tag,attrs):
        assert tag not in {'script','iframe','img','form'}
        if tag=='a':
            a=urlsplit(dict(attrs)['href'])
            assert not a.scheme and not a.netloc
            self.files.add(a.path)
l=Links();l.feed((root/'INDEX.html').read_text())
assert l.files==set(json.loads((root/'catalog.json').read_text())['paths']) and l.files<=seen
cv=json.loads((root/'Mind_Map.canvas').read_text())
ids={n['id'] for n in cv['nodes']}
assert len(ids)==len(cv['nodes']) and all(n['file'] in seen for n in cv['nodes'])
assert all(e['fromNode'] in ids and e['toNode'] in ids for e in cv['edges'])
a=json.loads((root/'ACCEPTANCE.json').read_text())
assert not a['runtime_implemented'] and len(a['cases'])==29 and len({c[0] for c in a['cases']})==29
assert all(len(c)==4 and all(isinstance(v,str) and v for v in c) for c in a['cases'])
print(f'PASS Windows and POSIX path fixtures; {len(seen)} hashes, {len(l.files)} index links, {len(ids)} graph nodes, {len(a["cases"])} design acceptance specs (runtime unimplemented)')
