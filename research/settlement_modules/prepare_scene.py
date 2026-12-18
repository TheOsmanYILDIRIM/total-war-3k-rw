"""Prepare exact archived inputs and procedural V3 scene; no generated OBJ exports."""
import argparse, hashlib, io, json, subprocess, sys, zipfile
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent
INPUT_SHA = '21bf72504fe859754a8ba9a254cd42350531f8fd53cafa8726d5f00b85ed7e91'

def prepare(out, source_dir):
    out.mkdir(parents=True, exist_ok=True)
    parts = sorted(source_dir.glob('part-*.bin'))
    if len(parts) != 7:
        raise ValueError('Expected seven input archive parts')
    data = b''.join(p.read_bytes() for p in parts)
    if hashlib.sha256(data).hexdigest() != INPUT_SHA:
        raise ValueError('Source archive checksum mismatch')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for m in z.infolist():
            p = Path(m.filename)
            if p.is_absolute() or '..' in p.parts or m.file_size > 30_000_000:
                raise ValueError(f'Unexpected archive entry {m.filename}')
        if z.testzip() is not None:
            raise ValueError('Input archive CRC mismatch')
        z.extractall(out)
    for script, args in [
        ('han_prepare_textures.py', [out/'textures/original_atlas.webp', out/'albedo']),
        ('han_prepare_normals.py', [out/'textures/normal_atlas_original.webp',out/'textures/original_atlas.webp',out/'normals']),
        ('build_models_v3.py', ['--mesh-only','--compact',out/'inputs/compact','--work',out/'inputs/work','--out',out/'mesh'])]:
        subprocess.run([sys.executable,str(ROOT/script),*map(str,args)],check=True)
    with np.load(out/'mesh/scene_mesh.npz') as m:
        v,uv,n,mi = (m[k] for k in ('triangles','uv','normals','material'))
        assert v.shape == (394866,3,3) and uv.shape == (len(v),3,2) and n.shape == (len(v),3)
        assert all(np.isfinite(x).all() for x in (v,uv,n)) and set(mi)==set(range(12))
        assert np.all(np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)>1e-9)
        assert np.max(abs(np.linalg.norm(n,axis=1)-1)) < 1e-5
        assert np.allclose(v.min((0,1)),[-66.776,-54.46183,0],atol=.001)
        assert np.allclose(v.max((0,1)),[79.82,55.85,10.202658],atol=.001)
    meta=json.loads((out/'inputs/compact/render_manifest.json').read_text())
    assert sum(x['id'].startswith('building') for x in meta['placements'])==37
    assert len(meta['gate_ports'])==4 and sum(x['id'].startswith('tower_') for x in meta['placements'])==6
    print('Verified source bundle, 394866 triangles, 12 materials, 37 buildings, 4 gates, 6 towers',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True);p.add_argument('--source-dir',type=Path,default=ROOT/'han_inputs');a=p.parse_args();prepare(a.out.resolve(),a.source_dir.resolve())
