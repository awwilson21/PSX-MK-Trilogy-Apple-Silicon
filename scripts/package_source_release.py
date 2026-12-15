#!/usr/bin/env python3
"""Create a clean, allowlisted source distribution archive.

The title repository is packaged from the explicit allowlist in
scripts/source_allowlist.txt. Submodules are exported from their pinned
commits (gitlinks), never from a dirty working tree, and are filtered with the
same exclusions the setup-host packager applies. Disc data, saves, generated
retail C, retail BIOS dumps and local machine state are rejected before the
archive is written.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify_source_distribution import (  # noqa: E402
    FORBIDDEN_DIR_PARTS,
    FORBIDDEN_SUFFIXES,
    OPENBIOS_PATH,
    verify_path,
)


SUBMODULES = ("psxrecomp", "recomp-ui")
PSXRECOMP_EXCLUDE_PREFIXES = (
    "generated/",
    "recompiler/build/",
    "overlay_toolchain/",
    "docs/internal/",
    "docs/performance/",
    "recompiler/lib/ELFIO/tests/",
    "tools/aot_overlay_spike/",
    "tools/tasreplays/",
    "tools/public_studio/",
)
PSXRECOMP_EXCLUDE_FILES = {
    "CLAUDE.md",
    "AGENTS.md",
    "docs/STRING_TRANSLATION.md",
    "docs/PARITY_CAMPAIGN.md",
    "tools/audio_capture_ab.py",
    "tools/launch_tomba2_interp_perf.ps1",
    "tools/preserved_consumer_verify.ps1",
    "tools/upstream_pgo_verify.ps1",
}
RECOMP_UI_EXCLUDE_PREFIXES = ("test_data/",)
RECOMP_UI_EXCLUDE_FILES = {"docs/HANDOFF.md", "keybinds.ini"}


def _run(args: list[str], *, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        args,
        cwd=str(cwd) if cwd else None,
        check=check,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def _load_allowlist(path: Path) -> list[str]:
    entries: list[str] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("/") or ".." in PurePosixPath(line).parts:
            raise ValueError(f"unsafe allowlist entry: {line}")
        entries.append(line)
    if not entries:
        raise ValueError(f"empty allowlist: {path}")
    return entries


def _git_link(root: Path, name: str) -> str:
    out = _run(["git", "-C", str(root), "ls-tree", "HEAD", name]).stdout.decode()
    fields = out.strip().split()
    if len(fields) < 3 or fields[0] != "160000":
        raise ValueError(f"{name} is not a gitlink in HEAD")
    commit = fields[2]
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError(f"invalid gitlink for {name}: {commit}")
    return commit


def _root_files(root: Path, allowlist: list[str], require_clean: bool) -> dict[str, bytes]:
    records: dict[str, bytes] = {}
    selected: list[tuple[str, Path]] = []
    for entry in allowlist:
        target = root / entry
        if entry.endswith("/"):
            if not target.is_dir():
                raise ValueError(f"allowlisted directory missing: {entry}")
            if require_clean:
                listed = _run(["git", "-C", str(root), "ls-files", "-z", "--", entry]).stdout
                names = [n.decode("utf-8") for n in listed.split(b"\0") if n]
            else:
                names = [
                    p.relative_to(root).as_posix()
                    for p in sorted(target.rglob("*"))
                    if p.is_file()
                ]
            if not names:
                raise ValueError(f"allowlisted directory has no files: {entry}")
            for name in names:
                selected.append((name, root / name))
        else:
            if not target.is_file():
                raise ValueError(f"allowlisted file missing: {entry}")
            selected.append((entry, target))
    names = [name for name, _ in selected]
    folded = [name.casefold() for name in names]
    if len(folded) != len(set(folded)):
        raise ValueError("allowlist selects duplicate/case-colliding paths")
    if require_clean:
        listed = _run(["git", "-C", str(root), "ls-files", "-z", "--", *names]).stdout
        tracked = {n.decode("utf-8") for n in listed.split(b"\0") if n}
        untracked = sorted(set(names) - tracked)
        if untracked:
            raise ValueError(
                "allowlisted files are not tracked by git; add/commit them or pass "
                "--no-require-clean for a local preview: " + ", ".join(untracked)
            )
        status = _run(
            ["git", "-C", str(root), "status", "--porcelain", "--untracked-files=no", "--", *names],
        ).stdout.decode()
        if status.strip():
            raise ValueError(
                "included source files have uncommitted changes; commit them or pass "
                "--no-require-clean for a local preview:\n" + status
            )
    for name, path in selected:
        records[name] = path.read_bytes()
    return records


def _allowed_submodule_path(module: str, rel: str) -> bool:
    lower = rel.lower()
    parts = PurePosixPath(lower).parts
    suffix = PurePosixPath(lower).suffix
    if suffix in FORBIDDEN_SUFFIXES:
        return False
    if suffix == ".bin" and f"{module}/{lower}" != OPENBIOS_PATH:
        return False
    if any(part in FORBIDDEN_DIR_PARTS for part in parts):
        return False
    if any(part == "build" or part.startswith("build-") for part in parts):
        return False
    if any(part == "__pycache__" for part in parts):
        return False
    if module == "psxrecomp":
        if lower.startswith(PSXRECOMP_EXCLUDE_PREFIXES):
            return False
        if lower in PSXRECOMP_EXCLUDE_FILES:
            return False
    elif module == "recomp-ui":
        if lower.startswith(RECOMP_UI_EXCLUDE_PREFIXES):
            return False
        if lower in RECOMP_UI_EXCLUDE_FILES:
            return False
    else:
        return False
    return True


def _submodule_records(
    root: Path, module: str, commit: str, require_clean: bool,
) -> tuple[dict[str, bytes], dict[str, int]]:
    src = root / module
    if not src.is_dir():
        raise ValueError(f"submodule checkout missing: {module}")
    if require_clean:
        head = _run(["git", "-C", str(src), "rev-parse", "HEAD"]).stdout.decode().strip()
        if head != commit:
            raise ValueError(f"{module} HEAD {head} does not match pinned commit {commit}")
        status = _run(["git", "-C", str(src), "status", "--porcelain"]).stdout.decode()
        if status.strip():
            raise ValueError(
                f"submodule {module} has local changes; commit/pin or discard them before "
                "packaging (clean export uses the pinned commit only):\n" + status
            )
    archive = _run(["git", "-C", str(src), "archive", "--format=tar", commit]).stdout
    records: dict[str, bytes] = {}
    modes: dict[str, int] = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:") as tar:
        for member in tar:
            if member.isdir():
                continue
            rel = member.name.replace("\\", "/")
            if rel.startswith("./"):
                rel = rel[2:]
            if not member.isfile():
                raise ValueError(f"unsupported non-file entry in {module}: {rel}")
            if not _allowed_submodule_path(module, rel):
                continue
            stream = tar.extractfile(member)
            if stream is None:
                raise ValueError(f"cannot read {module}/{rel}")
            name = f"{module}/{rel}"
            records[name] = stream.read()
            modes[name] = member.mode & 0o777
    if not records:
        raise ValueError(f"no distributable files selected from {module}")
    return records, modes


def _write_zip(output: Path, records: dict[str, bytes], modes: dict[str, int], manifest: dict[str, object]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    all_records = dict(records)
    all_records["SOURCE_MANIFEST.json"] = manifest_bytes
    modes = dict(modes)
    modes["SOURCE_MANIFEST.json"] = 0o644
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(all_records):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            mode = modes.get(name, 0o644)
            info.external_attr = (0o100000 | mode) << 16
            archive.writestr(info, all_records[name])
    sidecar = output.with_name(output.name + ".manifest.json")
    sidecar.write_bytes(manifest_bytes)


def package_source(root: Path, output: Path, *, require_clean: bool = True) -> dict[str, object]:
    allowlist_path = root / "scripts" / "source_allowlist.txt"
    entries = _load_allowlist(allowlist_path)
    records = _root_files(root, entries, require_clean)
    modes: dict[str, int] = {}
    for name in records:
        modes[name] = (root / name).stat().st_mode & 0o777

    pinned: dict[str, str] = {}
    for module in SUBMODULES:
        commit = _git_link(root, module)
        pinned[module] = commit
        module_records, module_modes = _submodule_records(root, module, commit, require_clean)
        records.update(module_records)
        modes.update(module_modes)

    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    try:
        source_commit = _run(["git", "-C", str(root), "rev-parse", "HEAD"]).stdout.decode().strip()
    except subprocess.CalledProcessError:
        source_commit = ""
    files = [
        {"path": name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest().upper()}
        for name, data in sorted(records.items())
    ]
    manifest = {
        "format_version": 1,
        "project": "mortal-kombat-trilogy-recomp",
        "version": version,
        "source_commit": source_commit,
        "framework_commit": pinned["psxrecomp"],
        "recomp_ui_commit": pinned["recomp-ui"],
        "clean_source_checkout": require_clean,
        "allowlist_sha256": hashlib.sha256(allowlist_path.read_bytes()).hexdigest().upper(),
        "files": files,
    }
    _write_zip(output, records, modes, manifest)
    problems = verify_path(output, require_manifest=True)
    if problems:
        output.unlink(missing_ok=True)
        output.with_name(output.name + ".manifest.json").unlink(missing_ok=True)
        for problem in problems:
            print(f"FAIL: {problem}", file=sys.stderr)
        raise RuntimeError("generated source archive failed verification")
    # Remove only after successful verification; keep the sidecar alongside it.
    return {"output": str(output), "files": len(files) + 1, "bytes": output.stat().st_size}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=None,
                        help="output zip (default: dist/mortal-kombat-trilogy-<VERSION>-source.zip)")
    parser.add_argument("--no-require-clean", action="store_true",
                        help="local preview only: allow dirty/untracked working tree files")
    args = parser.parse_args()
    root = args.root.resolve()
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    output = args.output
    if output is None:
        output = root / "dist" / f"mortal-kombat-trilogy-{version}-source.zip"
    elif not output.is_absolute():
        output = root / output
    try:
        result = package_source(root, output, require_clean=not args.no_require_clean)
    except (OSError, ValueError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    print(f"PASS: wrote clean source distribution: {result['output']} "
          f"({result['files']} files, {result['bytes']} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
