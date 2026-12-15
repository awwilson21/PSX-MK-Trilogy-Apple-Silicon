#!/usr/bin/env python3
"""Test the clean source-distribution verifier's fail-closed checks."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify_source_distribution as verify  # noqa: E402


def good_records() -> dict[str, bytes]:
    return {
        "CMakeLists.txt": b"project(test)\n",
        "LICENSE": b"license\n",
        "README.md": b"readme\n",
        "THIRD_PARTY_NOTICES.md": b"notices\n",
        "VERSION": b"0.1.1\n",
        "catalog_identity.json": b"{}\n",
        "codegen_setup.c": b"int main(void){return 0;}\n",
        "codegen_setup.h": b"\n",
        "disc_identity.json": b"{}\n",
        "game.toml": b"[game]\n",
        "project-manifest.toml": b"[release]\nversion = \"0.1.1\"\n",
        "mods/preloaded/packages/psx.enhancement.fast-loading/1.0.0/manifest.toml": b"",
        "mods/preloaded/packages/psx.enhancement.cd-speed/1.0.0/manifest.toml": b"",
        "psxrecomp/LICENSE": b"license\n",
        "recomp-ui/LICENSE": b"license\n",
    }


def manifest_for(records: dict[str, bytes]) -> bytes:
    return json.dumps({
        "format_version": 1,
        "files": [
            {
                "path": name,
                "bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest().upper(),
            }
            for name, data in sorted(records.items())
        ],
    }).encode()


def expect_problem(records: dict[str, bytes], fragment: str, *, require_manifest: bool = False) -> None:
    problems = verify.verify_records(records, require_manifest=require_manifest)
    assert any(fragment in problem for problem in problems), (
        f"expected problem containing {fragment!r}, got {problems}"
    )


def main() -> int:
    records = good_records()
    records["SOURCE_MANIFEST.json"] = manifest_for(good_records())
    assert verify.verify_records(records, require_manifest=True) == []

    expect_problem(
        {**good_records(), "disc/Mortal Kombat.cue": b"x"},
        "disc/",
    )
    expect_problem(
        {**good_records(), "generated/SLUS_003.30_full_00.c": b"x"},
        "generated/",
    )
    expect_problem(
        {**good_records(), "psxrecomp/generated/SCPH1001_full.c": b"x"},
        "psxrecomp/generated/",
    )
    expect_problem(
        {**good_records(), "psxrecomp/bios/SCPH1001.BIN": b"x"},
        "BIN payload",
    )
    expect_problem(
        {**good_records(), "mods/state.toml": b"x"},
        "state.toml",
    )
    expect_problem(
        {**good_records(), "CMakeLists.txt.bak": b"x"},
        "local machine",
    )
    private_path = b"/" + b"Users" + b"/alice/project/file"
    expect_problem(
        {**good_records(), "docs/private.md": private_path},
        "private developer path",
    )
    expect_problem(good_records(), "missing SOURCE_MANIFEST.json", require_manifest=True)

    bad_manifest = good_records()
    bad_manifest["CMakeLists.txt"] = b"changed\n"
    bad_manifest["SOURCE_MANIFEST.json"] = manifest_for(good_records())
    expect_problem(bad_manifest, "manifest sha256 mismatch", require_manifest=True)

    unlisted = good_records()
    unlisted["unlisted.txt"] = b"x"
    unlisted["SOURCE_MANIFEST.json"] = manifest_for(good_records())
    expect_problem(unlisted, "files not listed", require_manifest=True)

    # An actual ZIP round-trip rejects symlinks (external_attr) and passes clean.
    with tempfile.TemporaryDirectory() as tmp:
        good_zip = Path(tmp) / "good.zip"
        with zipfile.ZipFile(good_zip, "w") as archive:
            for name, data in {**good_records(), "SOURCE_MANIFEST.json": manifest_for(good_records())}.items():
                archive.writestr(name, data)
        assert verify.verify_path(good_zip, require_manifest=True) == []

        link_zip = Path(tmp) / "link.zip"
        with zipfile.ZipFile(link_zip, "w") as archive:
            for name, data in good_records().items():
                archive.writestr(name, data)
            info = zipfile.ZipInfo("link")
            info.external_attr = 0o120777 << 16
            archive.writestr(info, "CMakeLists.txt")
        problems = verify.verify_path(link_zip)
        assert any("symbolic link" in p for p in problems), problems

    print("PASS: source distribution verifier checks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
