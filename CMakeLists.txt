cmake_minimum_required(VERSION 3.20)
set(PSXRECOMP_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/psxrecomp" CACHE PATH
    "Path to psxrecomp")
if(NOT EXISTS "${PSXRECOMP_ROOT}/runtime/runtime.cmake")
    message(FATAL_ERROR
        "PSXRecomp runtime is missing: ${PSXRECOMP_ROOT}/runtime/runtime.cmake\n"
        "This project expects the psxrecomp framework checkout at ${PSXRECOMP_ROOT}.\n"
        "Run: git submodule update --init --recursive\n"
        "If psxrecomp/ is not a submodule, set -DPSXRECOMP_ROOT=<path-to-psxrecomp>.")
endif()

project(Mortal_Kombat_Trilogy_Recompiled LANGUAGES C CXX)

# --- Opt-in product surfaces (OFF by default in the framework) -------------
# Scaffold prompts / flags fill these. Without recomp-ui, PSX_RECOMP_UI is OFF.
# Setup-host CI requires WIZARD_CMAKE_BLOCK / ENABLE_SETUP_WIZARD (FORCE_SETUP_HOST
# alone does not open first-run / Generate & rebuild).
set(PSX_RECOMP_UI ON CACHE BOOL "Shared launcher" FORCE)
set(PSX_DEBUG_TOOLS OFF CACHE BOOL "Production build")
set(PSX_STATIC_RUNTIME ON CACHE BOOL "Portable runtime" FORCE)
set(PSX_ENABLE_VULKAN ON CACHE BOOL "Vulkan renderer" FORCE)
set(PSX_NETPLAY OFF CACHE BOOL "Accepted offline release" FORCE)
set(PSX_SETUP_WIZARD ON CACHE BOOL "First-run setup" FORCE)
set(PSXRECOMP_BIOS_STEMS "SCPH1001" CACHE STRING "Accepted BIOS" FORCE)
set(PSXRECOMP_BIOS_STEM "SCPH1001" CACHE STRING "Accepted BIOS" FORCE)
set(PSXRECOMP_BIOS_PROFILE "${PSXRECOMP_ROOT}/bios/SCPH1001.toml" CACHE FILEPATH "Accepted BIOS" FORCE)
include("${PSXRECOMP_ROOT}/runtime/runtime.cmake")

psxrecomp_add_game_runtime(psx-runtime


    ENABLE_SETUP_WIZARD
    EXE_NAME "Mortal_Kombat_Trilogy_Recompiled"
    WINDOW_TITLE "Mortal Kombat Trilogy Recompiled"
    DEFAULT_GAME_CONFIG_PATH "game.toml"
    MAX_PLAYERS 1


    GEN_MARKER "generated/SLUS_003.30_dispatch.c"
    GEN_FULL_GLOB "generated/SLUS_003.30_full_*.c"
    CODEGEN_SETUP_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/codegen_setup.c" "${CMAKE_CURRENT_SOURCE_DIR}/mkt_fighter_cache.c"
    PRELOADED_MODS_DIR "${CMAKE_CURRENT_SOURCE_DIR}/mods/preloaded"
)

# Stage runtime configs next to the exe for direct build/ launches. Only copy
# files that exist — never fail POST_BUILD when game_options.toml is absent.
foreach(_PSX_RUNTIME_CONFIG game.toml game_options.toml)
    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/${_PSX_RUNTIME_CONFIG}")
        add_custom_command(TARGET psx-runtime POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "${CMAKE_CURRENT_SOURCE_DIR}/${_PSX_RUNTIME_CONFIG}"
                "$<TARGET_FILE_DIR:psx-runtime>/${_PSX_RUNTIME_CONFIG}"
            COMMENT "Staging ${_PSX_RUNTIME_CONFIG}"
            VERBATIM)
    endif()
endforeach()

# --- Local overlay precompilation from user-supplied disc -------------------
# Extracts code overlays (e.g., fighter/morph overlays) from the local disc
# into the build output directory and compiles native shards into overlay_cache.
# All outputs remain under build*/ and are excluded from version control.
find_package(Python3 COMPONENTS Interpreter)
set(PSXRECOMP_RECOMPILER_EXE "${PSXRECOMP_ROOT}/recompiler/build/psxrecomp-game${CMAKE_EXECUTABLE_SUFFIX}"
    CACHE FILEPATH "Path to psxrecomp-game recompiler binary")

if(Python3_FOUND)
    add_custom_target(extract-disc-overlays
        COMMAND "${Python3_EXECUTABLE}"
            "${PSXRECOMP_ROOT}/tools/aot_overlay_spike/extract_generic.py"
            --game-toml "${CMAKE_CURRENT_SOURCE_DIR}/game.toml"
            --recompiler "${PSXRECOMP_RECOMPILER_EXE}"
            --project-root "${PSXRECOMP_ROOT}"
            --out "$<TARGET_FILE_DIR:psx-runtime>/overlay_captures.json"
        COMMAND "${Python3_EXECUTABLE}"
            "${PSXRECOMP_ROOT}/tools/compile_overlays.py"
            --captures "$<TARGET_FILE_DIR:psx-runtime>/overlay_captures.json"
            --game-toml "${CMAKE_CURRENT_SOURCE_DIR}/game.toml"
            --recompiler "${PSXRECOMP_RECOMPILER_EXE}"
            --runtime-include "${PSXRECOMP_ROOT}/runtime/include"
            --project-root "${PSXRECOMP_ROOT}"
            --out-dir "$<TARGET_FILE_DIR:psx-runtime>/overlay_cache"
            --gcc "${CMAKE_C_COMPILER}"
        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}"
        COMMENT "Extracting and compiling overlays from local disc into $<TARGET_FILE_DIR:psx-runtime>/overlay_cache"
        VERBATIM
    )
endif()
