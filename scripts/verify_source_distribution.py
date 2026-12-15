#!/usr/bin/env python3
"""Verify that a source distribution directory or ZIP is clean and complete.

Checks are intentionally fail-closed:
  * reject disc/BIOS/save dumps, generated C, build output and local state
  * reject symlinks, unsafe/duplicate paths and private developer paths
  * require the licence/notice/recipe files the setup kit needs
  * when SOURCE_MANIFEST.json is present (and with --require-manifest),
    verify every file hash and reject unlisted files
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import sys
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".release"))
try:
    from audit_release_payload import (  # type: ignore
        PRIVATE_FIXTURE_ALLOWLIST,
        PRIVATE_FIXTURE_HASHES,
        PRIVATE_PATTERNS,
    )
except ImportError as exc:  # pragma: no cover - broken checkout
    raise SystemExit(f"cannot load .release/audit_release_payload.py: {exc}")

# Keep in sync with psxrecomp/tools/package_setup_host.sh plus game formats.
FORBIDDEN_SUFFIXES = {
    ".cue", ".iso", ".chd", ".ccd", ".sub", ".img", ".mdf", ".mds",
    ".pbp", ".mcd", ".mcr", ".rom", ".sav", ".state", ".dmp", ".ram",
    ".vram",
}
FORBIDDEN_DIR_PARTS = {
    ".git", "__pycache__", "installed", "state.toml.tmp",
}
FORBIDDEN_PATH_PREFIXES = (
    "disc/",
    "saves/",
    "generated/",
    "build/",
    "dist/",
    "_scratch/",
    ".cache/",
    "psxrecomp/generated/",
    "psxrecomp/overlay_toolchain/",
)
FORBIDDEN_BASENAMES = {
    "state.toml",
    "settings.toml",
    "bios.cfg",
    "disc.cfg",
    "psx_last_run_report.json",
}
REQUIRED_FILES = {
    "CMakeLists.txt",
    "LICENSE",
    "README.md",
    "THIRD_PARTY_NOTICES.md",
    "VERSION",
    "catalog_identity.json",
    "codegen_setup.c",
    "codegen_setup.h",
    "disc_identity.json",
    "game.toml",
    "project-manifest.toml",
    "mods/preloaded/packages/psx.enhancement.fast-loading/1.0.0/manifest.toml",
    "mods/preloaded/packages/psx.enhancement.cd-speed/1.0.0/manifest.toml",
    "psxrecomp/LICENSE",
    "recomp-ui/LICENSE",
}
OPENBIOS_PATH = "psxrecomp/bios/openbios.bin"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _check_name(name: str, problems: list[str]) -> None:
    if not name or name.endswith("/"):
        return
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        problems.append(f"unsafe absolute archive path: {name}")
    parts = PurePosixPath(name).parts
    if ".." in parts:
        problems.append(f"unsafe parent path: {name}")
    lower = name.lower()
    suffix = PurePosixPath(lower).suffix
    if suffix in FORBIDDEN_SUFFIXES:
        problems.append(f"forbidden data/state suffix: {name}")
    if suffix == ".bin" and lower != OPENBIOS_PATH:
        problems.append(f"forbidden BIOS/disc BIN payload: {name}")
    if PurePosixPath(lower).name in FORBIDDEN_BASENAMES or suffix in {".bak", ".tmp", ".log"}:
        problems.append(f"local machine/build artifact: {name}")
    if lower.startswith(FORBIDDEN_PATH_PREFIXES):
        problems.append(f"forbidden generated/disc/build path: {name}")
    for part in parts:
        if part in FORBIDDEN_DIR_PARTS:
            problems.append(f"forbidden path component '{part}': {name}")
            break
        if part == "build" or part.startswith("build-"):
            problems.append(f"build directory in distribution: {name}")
            break
    if lower.endswith("state.toml.tmp"):
        problems.append(f"local mod state: {name}")


def verify_records(records: dict[str, bytes], *, require_manifest: bool = False) -> list[str]:
    """Verify a mapping of POSIX relative path -> bytes."""
    problems: list[str] = []
    folded: set[str] = set()
    for name, data in sorted(records.items()):
        _check_name(name, problems)
        folded_name = name.casefold()
        if folded_name in folded:
            problems.append(f"case-insensitive duplicate path: {name}")
        folded.add(folded_name)
        if any(pattern.search(data) for pattern in PRIVATE_PATTERNS):
            if (name in PRIVATE_FIXTURE_ALLOWLIST or
                    PRIVATE_FIXTURE_HASHES.get(name) == _sha256(data)):
                pass
            else:
                problems.append(f"private developer path in file content: {name}")

    missing = sorted(REQUIRED_FILES.difference(records))
    if missing:
        problems.append(f"missing required files: {missing}")

    manifest_bytes = records.get("SOURCE_MANIFEST.json")
    if require_manifest and manifest_bytes is None:
        problems.append("missing SOURCE_MANIFEST.json")
    if manifest_bytes is not None:
        try:
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            problems.append(f"SOURCE_MANIFEST.json is invalid: {exc}")
        else:
            entries = manifest.get("files")
            if not isinstance(entries, list):
                problems.append("SOURCE_MANIFEST.json has no files list")
            else:
                listed: dict[str, dict[str, object]] = {}
                for entry in entries:
                    if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                        problems.append("SOURCE_MANIFEST.json has a malformed file entry")
                        continue
                    listed[entry["path"]] = entry
                actual = set(records) - {"SOURCE_MANIFEST.json"}
                if set(listed) != actual:
                    extra = sorted(actual - set(listed))
                    absent = sorted(set(listed) - actual)
                    if extra:
                        problems.append(f"files not listed in SOURCE_MANIFEST.json: {extra}")
                    if absent:
                        problems.append(f"manifest lists missing files: {absent}")
                for name in sorted(actual & set(listed)):
                    entry = listed[name]
                    data = records[name]
                    if entry.get("sha256") != _sha256(data):
                        problems.append(f"manifest sha256 mismatch: {name}")
                    if entry.get("bytes") != len(data):
                        problems.append(f"manifest byte count mismatch: {name}")
    return problems


def _records_from_zip(path: Path) -> tuple[dict[str, bytes], list[str]]:
    records: dict[str, bytes] = {}
    problems: list[str] = []
    with zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir():
                continue
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                problems.append(f"symbolic link in archive: {name}")
                continue
            records[name] = archive.read(info)
    return records, problems


def _records_from_dir(root: Path) -> tuple[dict[str, bytes], list[str]]:
    records: dict[str, bytes] = {}
    problems: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames.sort()
        filenames.sort()
        for name in dirnames + filenames:
            full = Path(dirpath) / name
            if full.is_symlink():
                problems.append(f"symbolic link in tree: {full.relative_to(root).as_posix()}")
        for name in filenames:
            full = Path(dirpath) / name
            if full.is_symlink():
                continue
            rel = full.relative_to(root).as_posix()
            records[rel] = full.read_bytes()
    return records, problems


def verify_path(path: Path, *, require_manifest: bool = False) -> list[str]:
    if path.is_dir():
        records, problems = _records_from_dir(path)
    elif path.is_file() and zipfile.is_zipfile(path):
        records, problems = _records_from_zip(path)
    else:
        return [f"not a directory or ZIP archive: {path}"]
    problems.extend(verify_records(records, require_manifest=require_manifest))
    return sorted(set(problems))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="source distribution directory or ZIP")
    parser.add_argument("--require-manifest", action="store_true",
                        help="fail when SOURCE_MANIFEST.json is absent")
    args = parser.parse_args()
    problems = verify_path(args.path, require_manifest=args.require_manifest)
    if problems:
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)
        return 1
    print(f"PASS: clean source distribution: {args.path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
