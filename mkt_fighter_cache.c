#include "psx_runtime.h"
#include "mod_plugins.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    MKT_LOAD_DISC_FILE_ADDR  = 0x8009B370u,
    MKT_FILE_SIZE_TABLE_ADDR = 0x80024CC8u,
    MKT_MAX_CACHED_FILE_ID   = 258u
};

static const uint32_t kExpectedLoadDiscFileWords[4] = {
    0x27BDFFC8u, /* addiu $sp, $sp, -56 */
    0xAFB00018u, /* sw    $s0, 24($sp)  */
    0x00808021u, /* addu  $s0, $a0, $zero */
    0xAFB30024u  /* sw    $s3, 36($sp)  */
};

static const char* const kDiscPaths[MKT_MAX_CACHED_FILE_ID + 1] = {
    [0] = "FLUFF.BIN",
    [1] = "CHARS1/KANO.DAT",
    [2] = "CHARS1/SONYA.DAT",
    [3] = "CHARS1/JAX.DAT",
    [4] = "CHARS1/INDIAN.DAT",
    [5] = "CHARS1/SUBZERO.DAT",
    [6] = "CHARS1/STRYKER.DAT",
    [7] = "CHARS1/SINDEL.DAT",
    [8] = "CHARS1/ROBOT.DAT",
    [9] = "CHARS1/KUNGLAO.DAT",
    [10] = "CHARS1/KABAL.DAT",
    [11] = "CHARS1/SHEEVA.DAT",
    [12] = "CHARS1/SHANG.DAT",
    [13] = "CHARS1/LIUKANG.DAT",
    [14] = "CHARS1/MOTARO.DAT",
    [15] = "CHARS1/SHAOKAHN.DAT",
    [16] = "CHARS1/NINJA.DAT",
    [17] = "CHARS1/FNINJA.DAT",
    [18] = "CHARS1/RAIDEN.DAT",
    [19] = "CHARS1/BARAKA.DAT",
    [20] = "CHARS1/KINTARO.DAT",
    [21] = "CHARS1/CAGE.DAT",
    [22] = "CHARS1/GORO.DAT",
    [23] = "CHARS1/HATHEAD.DAT",
    [24] = "CHARS1/OLDJAX.DAT",
    [25] = "CHARS1/OLDRAID.DAT",
    [26] = "CHARS1/OLDKANO.DAT",
    [27] = "CHARS2/KANOBQ.DAT",
    [28] = "CHARS2/SONYABQ.DAT",
    [29] = "CHARS2/JAXBQ.DAT",
    [30] = "CHARS2/INDIANBQ.DAT",
    [31] = "CHARS2/TURKBQ.DAT",
    [32] = "CHARS2/SWATBQ.DAT",
    [33] = "CHARS2/LIABQ.DAT",
    [34] = "CHARS2/ROBOTBQ.DAT",
    [35] = "CHARS2/KUNGBQ.DAT",
    [36] = "CHARS2/KABALBQ.DAT",
    [37] = "CHARS2/SHEBQ.DAT",
    [38] = "CHARS2/SHANGBQ.DAT",
    [39] = "CHARS2/LIUBQ.DAT",
    [40] = "CHARS2/MOTABQ.DAT",
    [41] = "CHARS2/SHAOKBQ.DAT",
    [42] = "CHARS2/NINJABQ.DAT",
    [43] = "CHARS2/FNINJABQ.DAT",
    [44] = "CHARS2/RAIDENBQ.DAT",
    [45] = "CHARS2/UGMOBQ.DAT",
    [46] = "CHARS2/KINTBQ.DAT",
    [47] = "CHARS2/CAGEBQ.DAT",
    [48] = "CHARS2/GOROBQ.DAT",
    [49] = "CHARS2/HHBQ.DAT",
    [50] = "CHARS2/OLDJAXBQ.DAT",
    [51] = "CHARS2/ORADBQ.DAT",
    [52] = "CHARS2/OKANOBQ.DAT",
    [53] = "CHARS3/KANOFAT.DAT",
    [54] = "CHARS3/SONYAFAT.DAT",
    [55] = "CHARS3/JAXFAT.DAT",
    [56] = "CHARS3/INDFAT.DAT",
    [57] = "CHARS3/SUBZFAT.DAT",
    [58] = "CHARS3/SWATFAT.DAT",
    [59] = "CHARS3/LIAFAT.DAT",
    [60] = "CHARS3/ROBOFAT.DAT",
    [61] = "CHARS3/KUNGFAT.DAT",
    [62] = "CHARS3/KABALFAT.DAT",
    [63] = "CHARS3/SGFAT.DAT",
    [64] = "CHARS3/SHANGFAT.DAT",
    [65] = "CHARS3/LIUFAT.DAT",
    [66] = "CHARS3/MOTARO.DAT",
    [67] = "CHARS3/SHAOFAT.DAT",
    [68] = "CHARS3/NINJAFAT.DAT",
    [69] = "CHARS3/FNINJFAT.DAT",
    [70] = "CHARS3/RAIDFAT.DAT",
    [71] = "CHARS3/UGMOFAT.DAT",
    [72] = "CHARS3/KINTARO.DAT",
    [73] = "CHARS3/CAGEFAT.DAT",
    [74] = "CHARS3/GORO.DAT",
    [75] = "CHARS3/HHFAT.DAT",
    [76] = "CHARS3/OLDJFAT.DAT",
    [77] = "CHARS3/ORADFAT.DAT",
    [78] = "CHARS3/OKANOFAT.DAT",
    [79] = "STANCES.DAT",
    [80] = "CODE/KANO.BIN",
    [81] = "CODE/SONYA.BIN",
    [82] = "CODE/JAX.BIN",
    [83] = "CODE/INDIAN.BIN",
    [84] = "CODE/SUBZERO.BIN",
    [85] = "CODE/STRYKER.BIN",
    [86] = "CODE/SINDEL.BIN",
    [87] = "CODE/ROBOT.BIN",
    [88] = "CODE/KUNGLAO.BIN",
    [89] = "CODE/KABAL.BIN",
    [90] = "CODE/SHEEVA.BIN",
    [91] = "CODE/SHANG.BIN",
    [92] = "CODE/LIUKANG.BIN",
    [93] = "CODE/MOTARO.BIN",
    [94] = "CODE/SHAOKAHN.BIN",
    [95] = "CODE/NINJA.BIN",
    [96] = "CODE/FNINJA.BIN",
    [97] = "CODE/RAIDEN.BIN",
    [98] = "CODE/BARAKA.BIN",
    [99] = "CODE/KINTARO.BIN",
    [100] = "CODE/CAGE.BIN",
    [101] = "CODE/GORO.BIN",
    [102] = "CODE/HATHEAD.BIN",
    [103] = "CODE/OLDJAX.BIN",
    [104] = "CODE/OLDRAID.BIN",
    [105] = "CODE/OLDKANO.BIN",
    [106] = "VERSUS.DAT",
    [107] = "LOGO.DAT",
    [108] = "PSELECT.DAT",
    [109] = "MISC.DAT",
    [110] = "TEXT.DAT",
    [111] = "OPTIONBQ.DAT",
    [112] = "BGND/HADES.DAT",
    [113] = "BGND/SUBWAY.DAT",
    [114] = "BGND/BELL.DAT",
    [115] = "BGND/BRIDGE.DAT",
    [116] = "BGND/DESERT.DAT",
    [117] = "BGND/GRAVE.DAT",
    [118] = "BGND/SOUL.DAT",
    [119] = "BGND/TEMPLE.DAT",
    [120] = "BGND/WATER.DAT",
    [121] = "BGND/LOST.DAT",
    [122] = "BGND/BANK.DAT",
    [123] = "BGND/ARMORY.DAT",
    [124] = "BGND/ARENA.DAT",
    [125] = "BGND/BATTLE.DAT",
    [126] = "BGND/FOREST.DAT",
    [127] = "BGND/SPIRAL.DAT",
    [128] = "BGND/TOMB.DAT",
    [129] = "BGND/TOWER.DAT",
    [130] = "BGND/THRONE.DAT",
    [131] = "BGND/POOL.DAT",
    [132] = "BGND/MK2BRIG.DAT",
    [133] = "BGND/KUNGFU2.DAT",
    [134] = "BGND/GOROBGND.DAT",
    [135] = "BGND/KUNGFU5.DAT",
    [136] = "BGND/PITCITY.DAT",
    [137] = "BGND/LADDER.DAT",
    [138] = "BGND/STEEL.DAT",
    [139] = "BGND/DOOR.DAT",
    [140] = "BGND2/ENDSTONE.DAT",
    [141] = "BGND2/HADES2.DAT",
    [142] = "BGND2/CAVE2.DAT",
    [143] = "BGND2/SUBWAY2.DAT",
    [144] = "BGND2/STREET2.DAT",
    [145] = "BGND2/SOUL2.DAT",
    [146] = "BGND2/BALC2.DAT",
    [147] = "BGND2/BANK2.DAT",
    [148] = "BGND2/ROOF2.DAT",
    [149] = "MAPS/HADES.MAP",
    [150] = "MAPS/SUBWAY.MAP",
    [151] = "MAPS/BELL.MAP",
    [152] = "MAPS/BRIDGE.MAP",
    [153] = "MAPS/DESERT.MAP",
    [154] = "MAPS/GRAVE.MAP",
    [155] = "MAPS/SOUL.MAP",
    [156] = "MAPS/TEMPLE.MAP",
    [157] = "MAPS/WATER.MAP",
    [158] = "MAPS/LOST.MAP",
    [159] = "MAPS/BANK.MAP",
    [160] = "MAPS/ARMORY.MAP",
    [161] = "MAPS/ARENA.MAP",
    [162] = "MAPS/BATTLE.MAP",
    [163] = "MAPS/FOREST.MAP",
    [164] = "MAPS/SPIRAL.MAP",
    [165] = "MAPS/TOMB.MAP",
    [166] = "MAPS/TOWER.MAP",
    [167] = "MAPS/THRONE.MAP",
    [168] = "MAPS/POOL.MAP",
    [169] = "MAPS/MK2BRIG.MAP",
    [170] = "MAPS/KUNGFU2.MAP",
    [171] = "MAPS/GORO.MAP",
    [172] = "MAPS/KUNGFU5.MAP",
    [173] = "MAPS/LADDER.MAP",
    [174] = "MAPS/STEEL.MAP",
    [175] = "MAPS/DOOR.MAP",
    [176] = "MAPS/PITCITY.MAP",
    [177] = "MAPS/ENDSTONE.MAP",
    [202] = "SOUND/COMMON.DAT",
    [203] = "SOUND/FEMALE.DAT",
    [204] = "SOUND/MALE1.DAT",
    [205] = "SOUND/MALE2.DAT",
    [206] = "SOUND/MALE3.DAT",
    [207] = "SOUND/MALE4.DAT",
    [208] = "SOUND/KANO.DAT",
    [209] = "SOUND/SONYA.DAT",
    [210] = "SOUND/JAX.DAT",
    [211] = "SOUND/SUBZERO.DAT",
    [212] = "SOUND/STRYKER.DAT",
    [213] = "SOUND/INDIAN.DAT",
    [214] = "SOUND/SINDEL.DAT",
    [215] = "SOUND/KLAO.DAT",
    [216] = "SOUND/KABAL.DAT",
    [217] = "SOUND/SHEEVA.DAT",
    [218] = "SOUND/SHANG.DAT",
    [219] = "SOUND/LKANG.DAT",
    [220] = "SOUND/MOTARO.DAT",
    [221] = "SOUND/ROBOT.DAT",
    [222] = "SOUND/SHAOKAHN.DAT",
    [223] = "SOUND/NINJAS.DAT",
    [224] = "SOUND/FNINJAS.DAT",
    [225] = "SOUND/RAIDEN.DAT",
    [226] = "SOUND/BARAKA.DAT",
    [227] = "SOUND/GORO.DAT",
    [228] = "SOUNDB/STARTUP.DAT",
    [229] = "SOUNDB/HELL.DAT",
    [230] = "SOUNDB/SUBWAYBG.DAT",
    [231] = "SOUNDB/MISCFLF.DAT",
    [232] = "SOUNDB/PIT3.DAT",
    [233] = "SOUNDB/POOL.DAT",
    [234] = "SOUNDB/TOMB.DAT",
    [235] = "SOUNDB/FOREST.DAT",
    [236] = "SOUNDB/SKDEATH.DAT",
    [237] = "SOUNDB/JONCAGE.DAT",
    [238] = "SOUND2/COMMON.DAT",
    [239] = "SOUND2/FEMALE.DAT",
    [240] = "SOUND2/MALE3.DAT",
    [241] = "SOUND2/KANO.DAT",
    [242] = "SOUND2/SONYA.DAT",
    [243] = "SOUND2/JAX.DAT",
    [244] = "SOUND2/SUBZERO.DAT",
    [245] = "SOUND2/STRYKER.DAT",
    [246] = "SOUND2/INDIAN.DAT",
    [247] = "SOUND2/SINDEL.DAT",
    [248] = "SOUND2/KLAO.DAT",
    [249] = "SOUND2/KABAL.DAT",
    [250] = "SOUND2/SHEEVA.DAT",
    [251] = "SOUND2/SHANG.DAT",
    [252] = "SOUND2/LKANG.DAT",
    [253] = "SOUND2/MOTARO.DAT",
    [254] = "SOUND2/ROBOT.DAT",
    [255] = "SOUND2/SHAOKAHN.DAT",
    [256] = "SOUND2/NINJAS.DAT",
    [257] = "SOUND2/FNINJAS.DAT",
    [258] = "SOUND2/RAIDEN.DAT"
};

typedef struct {
    uint8_t* data;
    uint32_t size;
    uint32_t lba;
    int tried;
} MKTCachedFile;

static MKTCachedFile s_cache[MKT_MAX_CACHED_FILE_ID + 1];
static int s_prewarmed = 0;

static void mkt_cache_reset(void) {
    for (uint32_t i = 0; i <= MKT_MAX_CACHED_FILE_ID; ++i) {
        free(s_cache[i].data);
        s_cache[i].data = NULL;
        s_cache[i].size = 0;
        s_cache[i].lba = 0;
        s_cache[i].tried = 0;
    }
    s_prewarmed = 0;
}

static const MKTCachedFile* mkt_get_or_load(uint32_t file_id) {
    if (file_id > MKT_MAX_CACHED_FILE_ID) return NULL;
    MKTCachedFile* entry = &s_cache[file_id];
    if (entry->data != NULL) return entry;
    if (entry->tried) return NULL;
    entry->tried = 1;

    const char* path = kDiscPaths[file_id];
    if (!path) return NULL;

    uint32_t lba = 0;
    uint32_t ext_size = 0;
    if (!psx_mod_disc_file_extent(path, &lba, &ext_size) || ext_size == 0) {
        return NULL;
    }

    uint32_t aligned = (ext_size + 3u) & ~3u;
    uint8_t* buf = (uint8_t*)calloc(1, aligned);
    if (!buf) return NULL;

    uint32_t read_size = 0;
    if (!psx_mod_read_disc_file(path, buf, ext_size, &read_size) || read_size == 0) {
        free(buf);
        return NULL;
    }

    entry->data = buf;
    entry->size = read_size;
    entry->lba = lba;
    return entry;
}

static void mkt_prewarm_fighters(void) {
    if (s_prewarmed || !psx_mod_game_started()) return;
    s_prewarmed = 1;
    uint32_t loaded = 0;
    for (uint32_t id = 1; id <= 26; ++id) {
        if (mkt_get_or_load(id)) loaded++;
    }
    if (mkt_get_or_load(79)) loaded++;
    for (uint32_t id = 80; id <= 105; ++id) {
        if (mkt_get_or_load(id)) loaded++;
    }
    for (uint32_t id = 202; id <= 258; ++id) {
        if (mkt_get_or_load(id)) loaded++;
    }
    fprintf(stderr, "mkt.fighter-cache: pre-cached %u fighter/code/sound banks in RAM\n", loaded);
}

static int mkt_load_disc_file_override(CPUState* cpu) {
uint32_t file_id = cpu->gpr[4]; /* $a0 */
uint32_t dst_buf = cpu->gpr[5]; /* $a1 */
if (file_id == 0 || file_id > MKT_MAX_CACHED_FILE_ID) {
return 0;
}
mkt_prewarm_fighters();
const MKTCachedFile* entry = mkt_get_or_load(file_id);
if (!entry || !entry->data) {
return 0;
}
uint32_t expected_size = psx_mod_read_word(MKT_FILE_SIZE_TABLE_ADDR + file_id * 4u);
uint32_t copy_size = (expected_size > 0 && expected_size <= entry->size) ? expected_size : entry->size;
uint32_t aligned_size = (copy_size + 3u) & ~3u;
if (!psx_mod_dma_write_ram(dst_buf, entry->data, aligned_size, (int)entry->lba)) {
return 0;
}
psx_mod_counter_add("mkt.fighter-cache.hit", 1u);
cpu->gpr[2] = 0u;
return 1;
}
PSX_MOD_CONSTRUCTOR(register_mkt_fighter_cache) {
(void)psx_mod_register_session_reset_plugin("mkt.fighter-cache", mkt_cache_reset);
(void)psx_mod_register_vblank_plugin("mkt.fighter-cache", mkt_prewarm_fighters);
(void)psx_mod_register_function_override(
"mkt.fighter-cache",
MKT_LOAD_DISC_FILE_ADDR,
mkt_load_disc_file_override,
kExpectedLoadDiscFileWords,
4,
0);
}
