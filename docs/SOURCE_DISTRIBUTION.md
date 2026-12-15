# Clean source distribution

The title's source distribution is built from an explicit allowlist, never from
a working-tree copy:

- Allowlist: `scripts/source_allowlist.txt`
- Builder: `scripts/package_source_release.py`
- Archive auditor: `scripts/verify_source_distribution.py`

```sh
# from a clean checkout (required):
python3 scripts/package_source_release.py
# local preview of uncommitted work:
python3 scripts/package_source_release.py --no-require-clean
# audit an existing archive or directory:
python3 scripts/verify_source_distribution.py dist/mortal-kombat-trilogy-0.1.1-source.zip --require-manifest
```

## Included

- The title source files listed in `scripts/source_allowlist.txt`.
- `psxrecomp` and `recomp-ui` exported from their pinned gitlink commits only,
  filtered the same way as the setup-host packager (no `.git`, build output,
  framework `generated/` retail-BIOS C, `overlay_toolchain/`, developer notes,
  private fixtures, or disc/save/BIOS payloads).
- `psxrecomp/bios/openbios.bin` only as the single permitted `.bin` image
  (OpenBIOS is open source and carries its licence alongside it).
- `seeds/ghidra_funcs.txt`: the address list required by the code-generation
  recipe. It contains function addresses only, not game code or disc data.

## Never included

`disc/`, `saves/`, `generated/` game C, retail BIOS dumps, `psxrecomp/generated/`
retail-BIOS recompilation C, per-machine `mods/state.toml`, installed mods,
local configs (`bios.cfg`, `disc.cfg`, `settings.toml`), build directories,
crash/runtime reports, logs, backups, and untracked local helper scripts.

`SOURCE_MANIFEST.json` is written into the archive (and beside it as
`<archive>.manifest.json`) with the exact file list and SHA-256 hashes. The
clean-checkout mode refuses uncommitted root changes, a submodule HEAD that
differs from its gitlink, or a dirty submodule; local preview requires
`--no-require-clean`.
