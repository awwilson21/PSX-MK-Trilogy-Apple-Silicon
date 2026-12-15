# Mortal Kombat Trilogy — Apple Silicon Recomp

A macOS Apple Silicon–focused fork of the [Mortal Kombat Trilogy recompilation](https://github.com/Alexbeav/mortal-kombat-trilogy-recomp), built on the [PSXRecomp](https://github.com/mstan/psxrecomp) static-recompilation framework and the [recomp-ui](https://github.com/mstan/recomp-ui) launcher.

This is a **static recompilation**, not an emulator and not game source code. The original PlayStation executable is translated ahead of time into native ARM64 C, then linked against a shared PlayStation hardware runtime. Timing-sensitive hardware, CD access, GPU commands, audio, and input are provided by the runtime. The game binary itself is never redistributed.

> **This is a personal fork, not an official release.** The upstream project is the reference implementation. Features validated upstream are not automatically validated here. Treat package and gameplay claims as fork-local until reproduced.

---

## Table of contents

- [What this fork adds](#what-this-fork-adds)
- [Feature overview](#feature-overview)
- [Requirements](#requirements)
- [Disc and BIOS requirements](#disc-and-bios-requirements)
- [Building from source](#building-from-source)
- [Optional Xcode workflow](#optional-xcode-workflow)
- [Running the game](#running-the-game)
- [Runtime files and directories](#runtime-files-and-directories)
- [Enhancements and mods](#enhancements-and-mods)
- [Fighter and morph cache](#fighter-and-morph-cache)
- [Overlay precompilation](#overlay-precompilation)
- [Performance tuning](#performance-tuning)
- [Project layout](#project-layout)
- [Source distribution](#source-distribution)
- [Testing and validation](#testing-and-validation)
- [Troubleshooting](#troubleshooting)
- [FAQ](#faq)
- [Contributing](#contributing)
- [Status and limitations](#status-and-limitations)
- [Legal](#legal)
- [Credits](#credits)

---

## What this fork adds

| Change | Description |
|---|---|
| Apple Silicon build workflow | Native arm64 macOS builds, cleaned-up local path handling, and Xcode/build-output ignores. |
| Instant Fighter & Morph Cache | `mkt_fighter_cache.c` plus the `mkt.enhancement.fighter-cache` preloaded mod. Reads fighter sprite, code, stance, and sound banks from **your own disc** into host RAM so Shang Tsung morphs and fighter loads do not wait on CD seeks. |
| 8 MB main RAM | `codegen_setup.c` enables the runtime's 8 MB main-RAM option on startup. |
| Overlay precompilation | An `extract-disc-overlays` CMake target extracts streamed code overlays from the local disc and compiles native shards into a local `overlay_cache/`. |
| Overlay region floor | `game.toml` sets `overlay_region_floor = "0x00134000"` so streamed overlay capture starts above the main executable region. |
| Source and release hygiene | Generated game code, disc images, saves, BIOS dumps, logs, caches, and local launch helpers are excluded from version control and from the clean source archive. |

The fighter cache and overlay outputs are generated locally from the user's disc. **No game data, compiled retail code, or disc assets are stored in this repository.**

## Feature overview

| Area | What this build provides |
|---|---|
| Recompiled game code | Native ARM64 executable generated from the user's SLUS-00330 disc. |
| Launcher | recomp-ui dashboard, settings, controller mapping, mod manager, and first-run setup wizard. |
| Rendering | OpenGL renderer by default; optional Vulkan when the SDK is available. Internal resolution from 1x to 32x and supersampling from 1.0x to 4.0x through the shared enhancement catalog. |
| Loading | Title-owned fighter/code cache, plus CD Speed and Fast Loading compatibility mods enabled by default. |
| Memory | 8 MB main RAM enabled in `codegen_setup.c`. |
| Saves | Standard PS1 memory cards under the configured `saves/` directory. |
| Players | Single-player configuration (`players = 1`, `MAX_PLAYERS 1`); netplay is disabled in this build. |
| Platforms | macOS Apple Silicon is the focus of this fork. The underlying CMake project is cross-platform, but macOS is the tested path here. |

## Requirements

### Host

- macOS 13 or newer on Apple Silicon
- Xcode Command Line Tools:
  ```sh
  xcode-select --install
  ```
- CMake 3.20 or newer
- Ninja
- Python 3.9 or newer
- `pkg-config`
- Git

With Homebrew:

```sh
brew install cmake ninja pkg-config
```

The recompiler is C++20; the runtime is C99 plus C++17. Apple Clang from the Command Line Tools is sufficient.

### Optional

- **Vulkan SDK** if you want to build and use the Vulkan renderer. Without it, the build skips Vulkan and the OpenGL renderer remains available.
- **Vulkan `glslc`** for shader compilation.
- **`ccache`** for faster rebuilds; CMake detects it automatically.

### Retail inputs

- A legally obtained **Mortal Kombat Trilogy (USA) (Rev 1)** CUE/BIN dump, SLUS-00330.
- A legally obtained **SCPH-1001 (USA)** BIOS dump.

Neither is included with this repository or its releases.

## Disc and BIOS requirements

### BIOS

| Property | Value |
|---|---|
| Profile | SCPH-1001 (USA) |
| Size | 524288 bytes |
| SHA-256 | `71af94d1e47a68c11e8fdb9f8368040601514a42a5a399cda48c7d3bff1e99d3` |
| Expected path for source builds | `psxrecomp/bios/SCPH1001.BIN` |

The runtime does not use OpenBIOS for this title (`openbios = false` in `game.toml`). A BIOS with the wrong size or hash is rejected during setup.

### Disc

`game.toml` requires a single-disc USA image and a CUE that references all 30 tracks.

```text
disc/
├── Mortal Kombat Trilogy (USA) (Rev 1).cue
├── Mortal Kombat Trilogy (USA) (Rev 1) (Track 01).bin
├── Mortal Kombat Trilogy (USA) (Rev 1) (Track 02).bin
└── ... through Track 30.bin
```

| Property | Value |
|---|---|
| Serial | SLUS-00330 |
| Region | USA |
| Disc count | 1 |
| Required tracks | 30 |
| CUE required | Yes |
| TOC fingerprint | `485400a9e35f1fc4da5541a31e76c3b840aed7cc8cb46ddce7e1351d746204ca` |

`game.toml` accepts two known dump identities:

| Known size | MD5 | SHA-1 | CRC32 |
|---:|---|---|---|
| 70,755,216 bytes | `12131037d60bdfcbc870c84b97e70a35` | `aa9b7e1716bd8790bca25d651c280f7a2a48b884` | `a3e7f67a` |
| 577,190,208 bytes | `19f1c07f6a3dace9b074deb71b5d36b0` | `b1f8cf90914b65632bbb7f5494a51b9a494837a2` | `2b32e271` |

Exact track hashes are recorded in `disc_identity.json`. A dump that does not match is rejected rather than run with incorrect data. Keep the CUE and every referenced BIN file together; moving the CUE without its tracks will fail verification.

## Building from source

### 1. Clone with submodules

```sh
git clone --recurse-submodules https://github.com/awwilson21/PSX-MK-Trilogy-Apple-Silicon.git
cd PSX-MK-Trilogy-Apple-Silicon
```

If you already cloned without submodules:

```sh
git submodule update --init --recursive
```

Submodule revisions are pinned in `framework_pins.txt`:

| Component | Pin |
|---|---|
| `psxrecomp` | `578bd3bedd48e2403a5d3de1cdc3eb260065ed7d` |
| `recomp-ui` | `5302f1fc0823afb1a9c4554036902bb5b48fd896` |
| `recomp-net` | `e53059306824edf4f0aec4aae5ae65151b18535f` |
| `retcomm-rbengine` | `b29bdde642bc087f21303b827fadba40496b502d` |

### 2. Provide the retail inputs

Place the CUE and all tracks under `disc/` using the names in `game.toml`, and place the BIOS at `psxrecomp/bios/SCPH1001.BIN`.

### 3. Verify the disc

```sh
python3 psxrecomp/psxrecomp_cli.py verify-disc \
  --disc "disc/Mortal Kombat Trilogy (USA) (Rev 1).cue"
```

This checks the dump against the identities in `game.toml`.

### 4. Generate native game code

```sh
python3 psxrecomp/psxrecomp_cli.py generate
```

`generate` does the following:

1. Ensures the recompiler emitters exist, building them if necessary.
2. Prepares the working disc from the CUE.
3. Regenerates the BIOS backend.
4. Writes the game C under `generated/`.

`generated/` is ignored by Git. It is required for a runtime build; a fresh clone does not contain it.

Useful flags:

| Flag | Purpose |
|---|---|
| `--no-toolchain-download` | Never download a portable toolchain; rely on host CMake/Ninja. |
| `--force-emitters` | Rebuild `psxrecomp-game`/`psxrecomp-bios` even if they already exist. |
| `--force-bios` | Regenerate the BIOS backend. |
| `--force-prepare` | Re-prepare the disc even when the current copy looks valid. |
| `--no-aot-static` | Skip the static overlay shard declared by the title. |

If CMake or Ninja is missing on a non-Windows host, install them with Homebrew first. The `ensure-toolchain` subcommand can resolve a portable toolchain if needed:

```sh
python3 psxrecomp/psxrecomp_cli.py ensure-toolchain
```

### 5. Build the runtime

```sh
python3 psxrecomp/psxrecomp_cli.py rebuild --build-dir build
```

Or use CMake directly:

```sh
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --config Release
```

The first build compiles the runtime and all vendored dependencies and can take several minutes.

### 6. Launch

With Ninja, the executable is typically:

```text
build/Mortal_Kombat_Trilogy_Recompiled
```

With the setup wizard or an Xcode build, it may live under `build-release/` or `build-xcode/Release/`. Run the executable directly, or launch it from Xcode if you generated an Xcode project.

### Rebuilding after changes

| Change | Command |
|---|---|
| C/C++ runtime or title plugin only | `cmake --build build --config Release` |
| `game.toml`, seeds, disc, or BIOS changed | Re-run `generate`, then rebuild |
| Overlay cache changed | Rebuild the `extract-disc-overlays` target |
| Stale generated state | `scripts/clear_generated.sh`, then `generate` |

## Optional Xcode workflow

The project can be generated as an Xcode project if you prefer the IDE:

```sh
python3 psxrecomp/psxrecomp_cli.py generate

cmake -S . -B build-xcode -G Xcode -DCMAKE_BUILD_TYPE=Release
cmake --build build-xcode --config Release --target psx-runtime
open build-xcode/Mortal_Kombat_Trilogy_Recompiled.xcodeproj
```

Select the `psx-runtime` scheme and build the `Release` configuration. The generated executable and staged assets appear under `build-xcode/Release/`.

Xcode user state (`xcuserdata/`, `*.xcuserstate`) and the entire `build-xcode/` tree are ignored by Git. Do not commit them.

## Running the game

On first launch, the recomp-ui launcher and setup flow present the game dashboard, settings, controller, and mod pages.

Typical first run:

1. Start `Mortal_Kombat_Trilogy_Recompiled`.
2. Select the CUE file when prompted.
3. Select the SCPH-1001 BIOS when prompted.
4. Choose **Generate & rebuild** if the build has not been generated yet.
5. Wait for generation and compilation to finish, then launch the game.

The launcher can reopen settings and mods later. Key runtime configuration:

| File | Purpose |
|---|---|
| `game.toml` | Title identity, disc paths, codegen seeds, renderer, overlay settings. |
| `settings.toml` | Launcher/runtime video and emulation settings. |
| `input.ini` | Controller and keyboard input configuration. |
| `keybinds.ini` | Hotkey bindings. |
| `launcher-window.ini` | Launcher window placement and size. |
| `bios.cfg` | BIOS path selected locally. |
| `disc.cfg` | Disc path selected locally. |
| `saves/` | Memory-card files (`card1.mcd`, `card2.mcd`). |
| `mods/state.toml` | Enabled mods and per-mod option values. |

These are local machine files. They are ignored by Git and excluded from release/source archives.

## Runtime files and directories

After a build, the runtime directory contains the executable plus staged assets and local state:

```text
build/  (or build-xcode/Release/, build-release/)
├── Mortal_Kombat_Trilogy_Recompiled
├── game.toml
├── assets/
├── disc/                    # staged user disc files
├── saves/                   # memory cards
├── mods/
│   ├── bundled/             # build output; wiped and re-staged on every build
│   ├── installed/           # user-installed .psxmod packages
│   ├── state.toml           # user mod selections
│   └── README.md
├── overlay_cache/           # compiled overlay shards (optional)
├── overlay_captures*.json   # captured overlay metadata (optional)
├── settings.toml
├── input.ini
├── keybinds.ini
└── psx_last_run_report.json # last-run diagnostics
```

`mods/bundled/` is build output. Never place personal files there; the next build deletes and re-stages it. Put user-installed packages under `mods/installed/` through the launcher.

## Enhancements and mods

The shared recomp-ui catalog is available through the launcher's **Mods** page. This title ships three preloaded packages under `mods/preloaded/packages/`:

| Package | Default | What it does |
|---|---|---|
| `mkt.enhancement.fighter-cache` | Enabled | Caches fighter, stance, code, and sound banks in RAM for instant morphs and fighter loads. |
| `psx.enhancement.cd-speed` | Enabled | Shortens emulated CD sector delivery without speeding up game logic. Defaults to the bounded instant scheduler at 32 sectors per frame. |
| `psx.enhancement.fast-loading` | Enabled | Accelerates host pacing when a generic loading heuristic fires. Defaults to uncapped. |

The framework also supplies shared enhancements, including:

- Internal Resolution (1x–32x; 4x default)
- Supersampling (1.0x–4.0x)
- PGXP precision
- HD texture packs
- CRT filter
- Image filtering
- Enhanced audio
- Rewind
- Bezel artwork
- 8 MB main RAM (already forced on by this title)

Availability, defaults, and interactions can differ per title. Change settings in the launcher rather than editing `mods/bundled/`. Player choices are stored in `mods/state.toml`; installed packages live in `mods/installed/` and shadow bundled packages with the same ID.

### Disabling an enhancement

Open **Mods** in the launcher and toggle the feature off. For timing-sensitive issues, disable `CD Speed`, `Fast Loading`, and the fighter cache one at a time to isolate the cause. Disabling the fighter cache does not modify memory cards or save states (`save_compatibility = "shared"`).

## Fighter and morph cache

`mkt_fighter_cache.c` is compiled into the title's codegen setup sources by `CMakeLists.txt`. It registers three runtime hooks:

1. A **session-reset plugin** that frees all cached buffers.
2. A **VBlank plugin** that pre-warms the cache once the game has started.
3. A **function override** at guest address `0x8009B370` (`mkt_load_disc_file_override`) that serves cached files instead of issuing a CD read.

Before installing the override, the plugin checks four expected instruction words at the target address. If they do not match, the override is not installed and the original load path runs. This keeps the cache from applying to an unexpected executable revision.

Cached file IDs:

| Range | Contents |
|---|---|
| 1–26 | `CHARS1/*.DAT` fighter sprite banks |
| 27–52 | `CHARS2/*.DAT` alternate costume/sprite banks |
| 53–78 | `CHARS3/*.DAT` additional fighter banks |
| 79 | `STANCES.DAT` stance data |
| 80–105 | `CODE/*.BIN` per-fighter executable overlays |
| 202–227 | `SOUND/*.DAT` fighter voice/effect banks |
| 228–237 | `SOUNDB/*.DAT` background and arena audio |
| 238–258 | `SOUND2/*.DAT` additional fighter audio banks |

At startup the plugin pre-caches the fighter sprite banks, stances, code overlays, and sound banks, then logs a line like:

```text
mkt.fighter-cache: pre-cached 110 fighter/code/sound banks in RAM
```

Practical notes:

- The first fight after boot may pause briefly while the banks are read from your disc.
- The cache is host RAM only; it does not write extracted game data to disk.
- If a disc file is missing or unreadable, the plugin falls back to the original load path.
- A different disc revision can change the file table or instruction signature; the override then declines to install rather than serve incorrect data.
- Disable the mod if you are debugging load behavior or comparing against original timing.

## Overlay precompilation

Some game code is streamed from the disc as overlays rather than present in the main executable. `game.toml` enables `overlay_cache = true` and sets `overlay_region_floor = "0x00134000"`.

After placing your disc under `disc/`, build the extraction target:

```sh
cmake --build build --config Release --target extract-disc-overlays
```

The target:

1. Runs `psxrecomp/tools/aot_overlay_spike/extract_generic.py` to capture overlays from the local disc.
2. Runs `psxrecomp/tools/compile_overlays.py` to compile native shards.
3. Writes `overlay_captures.json` and `overlay_cache/` into the runtime output directory.

The recompiler binary is expected at:

```text
psxrecomp/recompiler/build/psxrecomp-game
```

Override it at configure time if yours lives elsewhere:

```sh
cmake -S . -B build -DPSXRECOMP_RECOMPILER_EXE=/path/to/psxrecomp-game
```

`extract-disc-overlays` is not part of the default build. Re-run it after changing the disc, overlay region floor, or codegen recipe. All outputs stay under the build directory and are ignored by Git.

## Performance tuning

| Setting | Effect | Suggested starting point |
|---|---|---|
| Internal Resolution | Renders 3D geometry at a higher internal scale before display. | 4x on Apple Silicon; drop to 2x or 1x if GPU-bound. |
| Supersampling | MSAA-style sample count for smoother edges. | 1.0x for performance, 2.0x–4.0x for image quality. |
| CD Speed | Delivers emulated CD sectors sooner. High values can expose timing bugs. | Instant + 32 sectors/frame default; lower the budget if a load stalls. |
| Fast Loading | Speeds host pacing during detected loads. | Uncapped default; disable if transitions misbehave. |
| Fighter Cache | Removes disc seeks for fighter banks and overlays. | Leave enabled for normal play. |
| Renderer | OpenGL is the configured default; Vulkan is optional. | OpenGL unless you have a specific reason to test Vulkan. |

Apple Silicon GPUs generally handle 4x internal resolution comfortably. Memory pressure and display resolution still matter, and the runtime may reduce the effective scale when hardware limits require it.

## Project layout

| Path | Purpose |
|---|---|
| `CMakeLists.txt` | Defines the `psx-runtime` target, stages configs, and adds `extract-disc-overlays`. |
| `game.toml` | Title identity, disc paths and digests, codegen seeds, runtime, video, controller, and netplay settings. |
| `codegen_setup.c` / `.h` | Host-side codegen configuration and mod defaults (8 MB RAM). |
| `mkt_fighter_cache.c` | Fighter bank/overlay cache plugin. |
| `disc_identity.json` | Redump-style per-track identities for the supported disc set. |
| `catalog_identity.json` | Launcher-facing game identity and supported data-track hashes. |
| `project-manifest.toml` | Project version, framework pins, BIOS policy, and validation status. |
| `framework_pins.txt` | Exact submodule revisions. |
| `mods/preloaded/` | Title-owned mod packages staged into the runtime on every build. |
| `seeds/ghidra_funcs.txt` | Function address seeds used by the codegen recipe. |
| `generated/` | Generated game and BIOS C; created by `generate`, ignored by Git. |
| `scripts/` | Source packaging, source auditing, setup packaging, and generated-file cleanup. |
| `tests/` | Source-distribution and setup-name checks. |
| `docs/` | Feasibility, resolution scaling, source distribution, and development notes. |
| `psxrecomp/`, `recomp-ui/` | Pinned framework and launcher submodules. |
| `disc/`, `saves/`, `build*/`, `dist/` | Local inputs and outputs; ignored by Git. |

## Source distribution

The source archive is built from an explicit allowlist, never from a working-tree copy. It excludes disc images, BIOS dumps, saves, generated retail code, build output, logs, private fixtures, and local helper scripts.

```sh
# from a clean checkout:
python3 scripts/package_source_release.py

# preview uncommitted work locally:
python3 scripts/package_source_release.py --no-require-clean

# audit an existing archive:
python3 scripts/verify_source_distribution.py \
  dist/mortal-kombat-trilogy-0.1.1-source.zip --require-manifest
```

What is included:

- Title source listed in `scripts/source_allowlist.txt`.
- `psxrecomp` and `recomp-ui` exported from their pinned commits, filtered the same way as the setup-host packager.
- `psxrecomp/bios/openbios.bin` as the single permitted `.bin` image; OpenBIOS is open source and carries its license.
- `seeds/ghidra_funcs.txt`, which contains function addresses only, not game code or disc data.

What is never included:

- `disc/`, `saves/`, and `generated/` game C
- Retail BIOS dumps and `psxrecomp/generated/` retail-BIOS recompilation C
- Per-machine `mods/state.toml`, installed mods, and local configs (`bios.cfg`, `disc.cfg`, `settings.toml`)
- Build directories, crash/runtime reports, logs, backups, and local launch helpers

`SOURCE_MANIFEST.json` records the exact file list and SHA-256 hashes inside the archive and beside it as `<archive>.manifest.json`. Clean-checkout mode refuses uncommitted root changes, a submodule HEAD that differs from its gitlink, or a dirty submodule.

See [`docs/SOURCE_DISTRIBUTION.md`](docs/SOURCE_DISTRIBUTION.md) for the full policy.

## Testing and validation

Run the repository checks directly:

```sh
python3 tests/test_source_distribution.py
python3 tests/test_setup_exe_name.py
```

Validate the generated source archive:

```sh
python3 scripts/verify_source_distribution.py \
  dist/mortal-kombat-trilogy-0.1.1-source.zip --require-manifest
```

For a build smoke test:

```sh
python3 psxrecomp/psxrecomp_cli.py rebuild --build-dir build
```

A successful build does not by itself establish gameplay support. Validate boot, menus, a short fight, a Shang Tsung morph, and a save/load cycle separately, and report the exact disc identity and mod configuration used.

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `PSXRecomp runtime is missing: .../runtime/runtime.cmake` | Submodules not initialized. | `git submodule update --init --recursive` |
| CMake cannot find generated C | `generate` was never run, or `generated/` was cleared. | Run `generate`, then rebuild. |
| `Cannot find source file .../generated/OpenBIOS_full.c` | BIOS backend not generated. | Run `generate` or `bash psxrecomp/tools/regen_bios.sh --config psxrecomp/bios/OpenBIOS.toml`. |
| BIOS rejected | Wrong region, size, or hash. | Use a 524288-byte SCPH-1001 dump with the SHA-256 listed above. |
| Disc verification fails | Wrong revision, missing tracks, or a CUE pointing at moved files. | Keep the CUE with all 30 tracks and run `verify-disc`. |
| CMake cannot find SDL3 | SDL3 is not installed and the fetch failed. | Install SDL3 or allow CMake to fetch the pinned release; check network/proxy settings. |
| Loads stall after raising CD Speed | Timing-sensitive code dislikes burst delivery. | Lower the instant sector budget or switch to a multiplier. |
| Fighter cache has no effect | Mod disabled, disc file table mismatch, or override signature mismatch. | Check the launcher Mods page and the runtime log for `mkt.fighter-cache` messages. |
| `extract-disc-overlays` cannot find the recompiler | Default path is wrong. | Configure with `-DPSXRECOMP_RECOMPILER_EXE=/path/to/psxrecomp-game`. |
| macOS refuses to open the app | Quarantine on a locally built or downloaded binary. | For a binary you trust: `xattr -dr com.apple.quarantine <path>`. |
| Build works in Xcode but not Ninja | Different generators/build trees. | Use one build directory consistently and re-run `generate` if inputs changed. |
| Stale behavior after editing codegen | Old emitters or generated C. | `--force-emitters`, `--force-bios`, or `scripts/clear_generated.sh` followed by `generate`. |

When reporting a problem, include:

- macOS version and chip (`sw_vers`, `uname -m`)
- Renderer and resolution settings
- Disc identity reported by `verify-disc`
- Enabled mods and option values
- `psx_last_run_report.json`
- The exact command used to build and run

## FAQ

**Does this repository include the game or BIOS?**
No. It contains recompilation code, configuration, and tooling only. You must supply your own disc and BIOS dump.

**Which disc revision is supported?**
The USA Rev 1 set identified in `game.toml` and `disc_identity.json`, with 30 tracks. Other revisions are not claimed even if they happen to boot.

**Can I use a CHD or ISO instead of CUE/BIN?**
This title's configuration expects a CUE with 30 referenced tracks. Convert to CUE/BIN and verify the hashes before reporting issues.

**Does the fighter cache modify the game or my saves?**
No. It changes where file bytes come from (host RAM instead of the emulated CD), not game logic. Saves are standard memory-card files. Disabling the mod returns to normal disc reads.

**Why is 8 MB RAM always on?**
`codegen_setup.c` enables it for this title. It is a runtime memory-size option, not a saved game change.

**Is multiplayer supported?**
This build is configured for one player and netplay is off. Local versus/netplay is not claimed.

**Does it run on Intel Macs, Windows, or Linux?**
The underlying project is cross-platform and upstream supports other hosts, but this fork is developed and tested around Apple Silicon macOS. Other paths are unvalidated here.

**Why does first boot take longer than later boots?**
Generation and compilation happen once, and the fighter cache pre-warms banks on first fight. Later launches reuse the built executable and cache files.

**Can I delete `generated/`?**
Yes, but you must run `generate` again before rebuilding. `generated/` is not tracked.

**Can I commit my built app or overlay cache?**
No. Build trees, generated C, overlay caches, disc data, saves, and local configs are intentionally ignored and excluded from source archives.

## Contributing

This fork tracks a specific upstream framework pin. Keep changes scoped and reproducible:

1. Do not commit disc images, BIOS dumps, saves, generated game code, build trees, logs, or local machine configs.
2. Keep `game.toml`, `project-manifest.toml`, and `framework_pins.txt` consistent when changing dependencies.
3. Re-run `generate` and a clean build after changing codegen inputs.
4. Run the repository tests and the source-archive verifier.
5. Describe gameplay validation separately from build validation, and state the exact disc identity and mod configuration.
6. Prefer upstream fixes in `psxrecomp`/`recomp-ui` when the issue is framework-wide; keep title-specific behavior in this repository.

Changes to the fighter cache, overlay floor, or codegen defaults should be validated against a short route that includes a Shang Tsung morph and at least one fighter load.

## Status and limitations

- This fork tracks version `0.1.1` in `VERSION` and `project-manifest.toml`.
- The project state is a release candidate, not a finished port.
- Build and source-packaging checks pass locally on macOS Apple Silicon.
- Full-game completion, audio fidelity, multiplayer, and long-session stability are **not claimed**.
- The fighter cache depends on the exact disc file table and a four-instruction signature; unexpected revisions fall back to normal loading.
- CD Speed and Fast Loading can expose timing bugs at aggressive settings.
- Vulkan is built when available but OpenGL is the configured default and the better-tested path here.
- Upstream release notes and validation do not automatically apply to this fork.

## Legal

Mortal Kombat Trilogy and related trademarks belong to their respective owners. This project contains no game disc data, retail BIOS, generated retail game code, or saved games. You must supply your own legally obtained disc and BIOS dump.

The project license is in [`LICENSE`](LICENSE) (PolyForm Noncommercial 1.0.0 for project files). Framework and launcher notices are in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md). Submodule licenses remain in their respective directories. Files derived from the psxrecomp scaffold remain under the psxrecomp license.

## Credits

- Upstream title project: [Alexbeav / mortal-kombat-trilogy-recomp](https://github.com/Alexbeav/mortal-kombat-trilogy-recomp)
- Recompilation framework: [PSXRecomp](https://github.com/mstan/psxrecomp) by Matthew Stanley and contributors, now part of [RetroPortingToolkit](https://retroportingtoolkit.com/)
- Launcher: [recomp-ui](https://github.com/mstan/recomp-ui)
- Original game and trademarks: their respective owners

This fork's changes were developed with AI assistance. The maintainer makes release decisions and is responsible for gameplay testing; validation statements describe only checks actually performed.
