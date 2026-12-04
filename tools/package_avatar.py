#!/usr/bin/env python3
"""Package the actual Figura folder and verify every archived byte."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent.parent
AVATAR = ROOT / "avatar" / "Anya_Sugarcloud"
ARCHIVE = ROOT / "downloads" / "Anya_Sugarcloud_v1.zip"
MANIFEST = ROOT / "docs" / "evidence" / "package_manifest.json"

def digest(data):
    return hashlib.sha256(data).hexdigest()

for required in ("avatar.json", "avatar.png", "models/model.bbmodel",
                 "models/things.bbmodel", "scripts/avatar.lua"):
    if not (AVATAR / required).is_file():
        raise RuntimeError("Missing required avatar file: " + required)

files = sorted(p for p in AVATAR.rglob("*") if p.is_file())
if any(p.name.endswith(("~", ".bak", ".pyc")) for p in files):
    raise RuntimeError("Unexpected backup or cache in avatar directory")
ARCHIVE.parent.mkdir(parents=True, exist_ok=True)
entries = []
with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for path in files:
        relative = path.relative_to(AVATAR).as_posix()
        data = path.read_bytes()
        info = zipfile.ZipInfo("Anya_Sugarcloud/" + relative, (2026, 12, 4, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o644 << 16
        z.writestr(info, data, compresslevel=9)
        entries.append({"path": relative, "bytes": len(data), "sha256": digest(data)})

with zipfile.ZipFile(ARCHIVE) as z:
    assert z.testzip() is None
    for entry in entries:
        assert digest(z.read("Anya_Sugarcloud/" + entry["path"])) == entry["sha256"]

archive_hash = digest(ARCHIVE.read_bytes())
MANIFEST.parent.mkdir(parents=True, exist_ok=True)
MANIFEST.write_text(json.dumps({
    "archive": ARCHIVE.relative_to(ROOT).as_posix(),
    "archive_bytes": ARCHIVE.stat().st_size,
    "archive_sha256": archive_hash,
    "file_count": len(entries),
    "archive_crc_and_bytes_verified": True,
    "files": entries,
}, indent=2) + "\n")
ARCHIVE.with_suffix(".sha256").write_text(archive_hash + "  " + ARCHIVE.name + "\n")
print(f"Packaged {len(entries)} files, {ARCHIVE.stat().st_size:,} bytes; all archived bytes verified.")
print("SHA-256 " + archive_hash)
