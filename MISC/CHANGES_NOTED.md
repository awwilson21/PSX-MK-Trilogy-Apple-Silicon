# Mortal Kombat Trilogy Recompiled - Changes Noted

**Note**: This document tracks changes that have been discussed or planned but not yet implemented. This project is an emulator/recompiler toolchain, NOT actual MK3 source code.

## Project Nature Clarification

| What It's NOT | What It IS |
|--------------|-------------|
| Actual MK3 game source code | PSXRecomp framework for recompiling PS1 games to native x86_64 |
| Decompiled C code | Modern cross-platform launcher (recomp-ui) with modern UI |
| Game mechanics implementation | Recompilation of original PS1 binary + modern enhancements |

### Framework Components

- **Main Launcher**: `Mortal_Kombat_Trilogy_Recompiled/` - Game setup and disc loading
- **PS1 Repcompiler**: `psxrecomp/recompiler/` - Native x86_64 PS1 code recompile using mstan/psxrecomp
- **UI Launcher**: `recomp-ui/` - Modern game launcher with menus, console bindings

## Pending Feature: Enhanced Rendering

**Status**: Not yet implemented - pending user decision on approach

### User Requirements
The user has requested:
1. Render at native display resolution (max display resolution)
2. Upscale all textures and UI elements to maintain aspect ratio ("math")
3. Add 2x supersampling option
4. Add 4x supersampling option

### Technical Considerations

Given this is a **recompiler**, the rendering approach would need to work within:
- PSXRecomp's output buffer limitations
- Modern GPU capabilities for upscaling
- Maintaining the retro aesthetic vs. modern clarity

**Questions to clarify before implementation:**

1. **"Math" interpretation**: Does "math" mean maintaining 1:1 aspect ratio from original MK3, or does it mean preserving the source game's resolution characteristics?

2. **Upscaling quality**: Should upscaling use:
   - Simple bilinear filtering
   - Nearest-neighbor (retro)
   - Lanczos or high-quality filtering
   - Custom shader-based interpolation?

3. **Native resolution baseline**: What is the original MK3's native resolution? This will determine whether we target 640x480, 720x480, or other settings.

4. **Performance trade-off**: Supersampling at 4x will significantly impact FPS. Is this acceptable for MK3 (which was already a demanding PS1 title)?

## Related Projects Mentioned

### psxrecomp library subprojects
- `psxrecomp/lib/recomp-net` - Network reimplementation
- `psxrecomp/lib/retcomm-rbengine` - Rendering communication engine
- Various performance documentation in `/docs/performance/`

### Codegen files
- `codegen_setup.h` / `.c` - Game configuration setup
- Multiple `SLUS_003.30_*` files - Disc loading and dispatch handlers

## Next Steps Required

Before implementing rendering enhancements:
1. Clar user's intent on "max display resolution" vs original game resolution
2. Determine quality settings for upscaling (retro vs modern)
3. Assess performance requirements for 4x supersampling on target platforms
4. Review PSXRecomp output capabilities before writing code
