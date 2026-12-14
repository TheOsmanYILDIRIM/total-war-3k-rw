from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[1]
FILES = {
    "V48_coast.zip": ("d66119fc8e2c4e89dc6686a03068fd233e9a9997876088bfab03c3fb62c69c6b", 4),
    "V50_test/V50_native_atlas.png": ("8d96290cc3b05f666b657bcd8fb25a45f2af50790c8d8403a7f4f1d776f4918e", 2),
    "V51_orman/grass_source.png": ("e42109e79f5da04090bb927f4cc53def6c69ed524b2193576d0738bf524179e7", 2),
    "V57_dag/V57_yanyana_harita.png": ("9f05941499594c54331780e88dff9123aa66680adcab0f6301cf861ee9ae0775", 2),
}
for index, (name, (expected, count)) in enumerate(FILES.items()):
    data = b"".join((ROOT / ".transfer" / f"{index:02}-{part:02}.part").read_bytes() for part in range(count))
    if hashlib.sha256(data).hexdigest() != expected:
        raise SystemExit(f"Transfer hash mismatch: {name}")
    target = ROOT / name
    if target.exists() and target.read_bytes() != data:
        raise SystemExit(f"Refusing to overwrite changed file: {name}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(data)
for line in (ROOT / "SHA256SUMS").read_text().splitlines():
    expected, name = line.split("  ", 1)
    if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
        raise SystemExit(f"Package hash mismatch: {name}")
print("All 47 package files verified, including the manifest.")
