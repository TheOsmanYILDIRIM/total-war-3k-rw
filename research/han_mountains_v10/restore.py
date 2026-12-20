"""Reassemble and verify the exact approved V10 archive. Python standard library only."""
from pathlib import Path
import hashlib, json, zipfile, io, argparse
root=Path(__file__).resolve().parent
m=json.loads((root/'manifest.json').read_text())
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,default=Path(m['archive']))
parser.add_argument('--extract',type=Path,default=None)
args=parser.parse_args()
parts=[]
for p in m['parts']:
    b=(root/'parts'/p['name']).read_bytes()
    if len(b)!=p['bytes'] or hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()!=p['git_blob_sha1']:
        raise ValueError('Invalid part: '+p['name'])
    parts.append(b)
b=b''.join(parts)
if len(b)!=m['bytes'] or hashlib.sha256(b).hexdigest()!=m['sha256']:
    raise ValueError('Archive hash mismatch')
with zipfile.ZipFile(io.BytesIO(b)) as z:
    if len(z.infolist())!=m['files'] or z.testzip() is not None:
        raise ValueError('ZIP integrity failure')
    if args.extract:
        dest=args.extract.resolve()
        for f in z.infolist():
            if not (dest/f.filename).resolve().is_relative_to(dest):
                raise ValueError('Unsafe ZIP path')
        z.extractall(dest)
args.output.write_bytes(b)
print('Verified:',args.output,m['sha256'])
