from pathlib import Path
import hashlib,json,zipfile,io,sys
root=Path(__file__).resolve().parent
m=json.loads((root/'manifest.json').read_text())
dest=Path(sys.argv[1]).resolve()
dest.mkdir(parents=True,exist_ok=True)
parts=[]
for p in m['parts']:
 b=(root/'parts'/p['name']).read_bytes()
 assert len(b)==p['bytes'] and hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==p['git_blob_sha1'],p['name']
 parts.append(b)
b=b''.join(parts)
assert len(b)==m['bytes'] and hashlib.sha256(b).hexdigest()==m['sha256']
with zipfile.ZipFile(io.BytesIO(b)) as z:
 assert len(z.infolist())==m['files'] and z.testzip() is None
 for f in z.infolist():
  assert (dest/f.filename).resolve().is_relative_to(dest),f.filename
 z.extractall(dest)
print('Verified V11 source',m['sha256'])
