# PSXRecomp Resolution & Upscaling Configuration

This document details PSXRecomp's resolution/upscaling configuration options and implementation for custom display resolution support across 1x-32x scale factors with supersampling controls.

## Table of Contents

1. [Configuration Options](#configuration-options)
2. [Scale Factor Support](#scale-factor-support)
3. [SDL/Vulkan Swapchain Configuration](#sdlvulkan-swapchain-configuration)
4. [Ascorbim Letterboxing Implementation](#ascorbim-letterboxing-implementation)
5. [Renderer-Specific Implementations](#renderer-specific-implementations)

---

## Configuration Options

### Command-Line Flags

| Flag | Description | Default |
|------|-------------|---------|
| `--video.renderer` | Select render backend (software/opengl/vulkan) | Auto-detect |
| `--video.supersample` | Supersampling multiplier (1.0 - 4.0) | 1.0 |

### Configuration File (game.toml) Keys

#### video Section

| Key | Type | Range | Description |
|-----|------|-------|-------------|
| `renderer` | string | `"software" \| "opengl" \| "vulkan"` | Backend to use for rendering |
| `supersample` | float | 1.0 - 4.0 | Supersampling multiplier (e.g., 2.0 = 2x MSAA) |

### Internal Constants

#### Scale Factor Presets (PSX_IR_SCALE(n))

Defined in `internal_resolution.h`:

| Scale Name | Factor | Use Case |
|------------|--------|----------|
| PSX_IR_SCALE_1X | 1.0 | Native display resolution |
| PSX_IR_SCALE_2X | 2.0 | Standard upscaling |
| PSX_IR_SCALE_4X | 4.0 | High detail upsampling |
| ... | ... | ... |
| PSX_IR_SCALE_32X | 32.0 | Maximum scalable resolution |

---

## Scale Factor Support

### Supported Range: 1x - 32x

PSXRecomp supports the full range of internal scale factors defined by `PSX_IR_SCALE(n)`:

- **1x**: Renders at native PSX resolution (640x480), scaled to display
- **2x-8x**: Common upscaling targets for modern displays
- **32x**: Maximum supported scale factor for 4K+ displays at native PSX resolution

The scale factor `S = s_scale` is used in swapchain creation across all renderers.

---

## SDL/Vulkan Swapchain Configuration

### Vulkan Renderer (gpu_vk_renderer.c)

#### Swapchain Creation Parameters

In `create_swapchain()`:
- **Image format**: Set to scaled VRAM dimensions
- **Extent.width & height**: Computed as `s_scale * native_resolution`
- **Sample count**: Controlled by `s_supersample` parameter

```c
// Scale factor used for swapchain dimensions
void* s_scale = internal_scale_get(s_scale_factor);
uint32_t width = s_scale * PSX_RESOLUTION_WIDTH;
uint32_t height = s_scale * PSX_RESOLUTION_HEIGHT;
```

#### Supersampling Implementation

The `s_supersample` parameter is passed to Vulkan device extension APIs:

```c
// Create sample count based on supersampling factor
uint32_t samples = roundf(s_supersample);
vkCreateSwapchainKHR(..., &samples, ...);
```

#### Letterboxing Implementation

For aspect ratio correction, `letterbox()` function is used:

```c
// Letterbox function for scaling with black borders
void letterbox(float* dst, const float* src, int w, int h) {
    int bw = (w - h / src->aspect + 1) * src->aspect;
    // Apply black borders to fit aspect within target
}
```

#### Viewport Configuration

Viewport is configured at **scaled VRAM dimensions**:
- Target render target size: `s_scale * native_resolution`
- Color attachment formats set for scaled dimensions

### OpenGL Renderer (gpu_gl_renderer.c)

#### Scale Factor Usage

Similar to Vulkan, `s_scale` is used for framebuffer allocation:
- Framebuffer width/height: `s_scale * native_resolution`
- Sample count from `s_supersample` parameter

#### Clamping Behavior

GL renderer includes scale clamp tracking via `PSX_GL_SCALE_*` mask:
```c
if (current_scale > MAX_CLAMPED_SCALE) {
    PSX_GL_CLAMP_TRACK(current, prev);
}
```

---

## Ascorbim Letterboxing Implementation

### Letterbox Function

The `letterbox()` function performs aspect ratio correction with black borders:

**Input**: Target display aspect ratio
**Output**: Scaled resolution letterboxed to match target

Algorithm:
1. Calculate required width for source aspect: `W_target = H * aspect_source`
2. Compare with `W_display`: If smaller, scale down and fill; else, crop top/bottom
3. Apply black borders (or custom overlay) accordingly

### Supersampling Benefits

Using supersampling at high resolutions provides:
- Smoother anti-aliasing for edges
- Reduced moire patterns on textures
- Better detail preservation when scaling down

---

## Renderer-Specific Implementations

### Software Renderer

**Location**: `gpu_render.c`

```c
// Renderer selection and display
fprintf(stdout, "psxrecomp: renderer = software\n");
```

### OpenGL Renderer

**Location**: `gpu_gl_renderer.c`

- Scale tracking with `PSX_GL_SCALE_*` mask
- Allocation retry counters for performance monitoring

### Vulkan Renderer

**Location**: `gpu_vk_renderer.c`

Key features:
- Swapchain dimensions controlled by `s_scale` variable
- Supersampling via separate `s_supersample` parameter
- Letterboxing for aspect correction
- Viewport configuration at scaled dimensions

---

## Summary Table

| Component | Location | Key Variable/Function | Implementation Details |
|-----------|----------|----------------------|------------------------|
| Scale Presets | `internal_resolution.h` | PSX_IR_SCALE(n) | 1x-32x scale factor definitions |
| Configuration Parsing | `config_loader.cpp` | video.renderer, video.supersample | Config file parsing for renderer and supersampling |
| Vulkan Swapchain | `gpu_vk_renderer.c` | s_scale, s_supersample | Scale factor for VRAM dimensions |
| Letterboxing | Various | letterbox() function | Aspect ratio correction with black borders |
| GL Clamping | `gpu_gl_renderer.c` | PSX_GL_SCALE_* mask | Scale clamp tracking and allocation retries |
