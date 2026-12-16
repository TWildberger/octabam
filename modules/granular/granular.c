#include <stdint.h>

typedef struct {
    uint32_t position;
    uint32_t step;
    uint32_t phase;
    uint32_t phase_step;
    uint32_t remaining;
    uint32_t cache_start;
    uint32_t cache_frames;
    uint32_t cache_data;
    uint32_t subposition;
} GrGrain;

typedef struct {
    uint32_t active;
    uint32_t slot;
    uint32_t sample_frames;
    uint32_t bytes_per_frame;
    uint32_t scan_position;
    uint32_t scan_step;
    uint32_t grain_frames;
    uint32_t hop_frames;
    uint32_t density;
    uint32_t scatter_frames;
    uint32_t until_spawn;
    uint32_t next_grain;
    uint32_t random;
    GrGrain grains[4];
} GrTrack;

#define TRACKS 8
#define GRAIN_COUNT 4
#define TOTAL_SLOTS 136u
#define RECORDER_SLOT_BASE 128u
#define VOICE_BASE 0x800049d8u
#define VOICE_STRIDE 0xa8u
#define FP_POINTER 0x800062a8u
#define SETUP_RECORD_OFFSET 0x18u
#define CURSOR_POINTER 0x80001c80u
#define NIBBLE_BASE 0x46104d0cu
#define BANK_POINTER 0x46c82456u
#define PART_INDEX 0x100b14cfu
#define PART_OFFSET 0x8ed80u
#define PART_MACHINE_OFFSET 0x22u
#define PART_SIG_OFFSET 0x3cu
#define PART_SIZE 6322u
#define SLOT_OFFSET 0x8f04bu
#define SETTINGS_BASE 0x100b14f0u
#define SETTINGS_STRIDE 0x448u
#define POOL_STATE 0x46c922c4u
#define POOL_STATE_STRIDE 44u
#define POOL_PAGE_TABLE_PTR 0x80006914u
#define POOL_ROW_TABLE_PTR 0x80006918u
#define ARENA_PAGE_BYTES 6144u
#define REC_BANK_BITS 0x80004f18u
#define REC_STATE_BASE 0x80004f1cu
#define REC_STATE_STRIDE 84u
#define REC_BANK_STRIDE 672u
#define RENDER_STATE_POINTER 0x800062a4u
#define POSITION_SHIFT 8u
#define POSITION_ONE (1u << POSITION_SHIFT)
#define PHASE_CYCLE (1u << 24)
#define GRAIN_REVERSE_BIT 0x80000000u
#define TRACK_GRAIN_REV_BIT 0x100u
#define TRACK_SCAN_REV_BIT 0x200u
#define SCAN_STOPPED 0xffffffffu
#define FLEX_PLAYBACK 0x400d31aeu
#define FLEX_PLAYBACK_SIZE 0x192u
#define PAGE_TITLE_OFFSET 0x009u
#define PAGE_NAMES_OFFSET 0x016u
#define PAGE_DEFAULTS_OFFSET 0x05eu
#define PAGE_MIN_OFFSET 0x06au
#define PAGE_COUNT_OFFSET 0x09au
#define PAGE_FORMATTERS_OFFSET 0x0cau
#define PAGE_WIDGETS_OFFSET 0x0fau
#define PAGE_HANDLERS_OFFSET 0x12au
#define TOGGLE_FORMATTER 0x4003c14cu
#define TOGGLE_WIDGET 0x40046f10u
#define STOCK_RENDERER 0x40004008u
#define PITCH_MIN 4u
#define PITCH_MAX 124u

extern const uint8_t ARENA_BASE[];

/* Q16 rates: stock FLEX uses five raw units per semitone, centred on 64. */
static const uint32_t gr_pitch_steps[PITCH_MAX - PITCH_MIN + 1u] = {
    32768u, 33149u, 33534u, 33924u, 34318u, 34716u, 35120u, 35528u,
    35941u, 36358u, 36781u, 37208u, 37641u, 38078u, 38520u, 38968u,
    39421u, 39879u, 40342u, 40811u, 41285u, 41765u, 42250u, 42741u,
    43238u, 43740u, 44248u, 44762u, 45283u, 45809u, 46341u, 46879u,
    47424u, 47975u, 48533u, 49097u, 49667u, 50244u, 50828u, 51419u,
    52016u, 52620u, 53232u, 53850u, 54476u, 55109u, 55749u, 56397u,
    57052u, 57715u, 58386u, 59064u, 59751u, 60445u, 61147u, 61858u,
    62576u, 63304u, 64039u, 64783u, 65536u, 66297u, 67068u, 67847u,
    68635u, 69433u, 70240u, 71056u, 71882u, 72717u, 73562u, 74416u,
    75281u, 76156u, 77041u, 77936u, 78841u, 79758u, 80684u, 81622u,
    82570u, 83530u, 84500u, 85482u, 86475u, 87480u, 88497u, 89525u,
    90565u, 91617u, 92682u, 93759u, 94848u, 95950u, 97065u, 98193u,
    99334u, 100488u, 101656u, 102837u, 104032u, 105241u, 106464u, 107701u,
    108952u, 110218u, 111499u, 112794u, 114105u, 115431u, 116772u, 118129u,
    119501u, 120890u, 122295u, 123715u, 125153u, 126607u, 128078u, 129567u,
    131072u,
};

/* Raised-cosine Hann grain window (0..256): exact partition of unity for 2 and 4 grains. */
static const uint16_t gr_hann_table[1024] = {
    0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 1u,
    1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 2u, 2u, 2u, 2u, 2u, 2u, 2u,
    2u, 3u, 3u, 3u, 3u, 3u, 3u, 4u, 4u, 4u, 4u, 4u, 5u, 5u, 5u, 5u,
    6u, 6u, 6u, 6u, 6u, 7u, 7u, 7u, 7u, 8u, 8u, 8u, 9u, 9u, 9u, 9u,
    10u, 10u, 10u, 11u, 11u, 11u, 12u, 12u, 12u, 13u, 13u, 13u, 14u, 14u, 14u, 15u,
    15u, 15u, 16u, 16u, 17u, 17u, 17u, 18u, 18u, 19u, 19u, 19u, 20u, 20u, 21u, 21u,
    22u, 22u, 22u, 23u, 23u, 24u, 24u, 25u, 25u, 26u, 26u, 27u, 27u, 28u, 28u, 29u,
    29u, 30u, 30u, 31u, 31u, 32u, 32u, 33u, 33u, 34u, 34u, 35u, 35u, 36u, 36u, 37u,
    37u, 38u, 39u, 39u, 40u, 40u, 41u, 41u, 42u, 43u, 43u, 44u, 44u, 45u, 46u, 46u,
    47u, 47u, 48u, 49u, 49u, 50u, 50u, 51u, 52u, 52u, 53u, 54u, 54u, 55u, 56u, 56u,
    57u, 58u, 58u, 59u, 60u, 60u, 61u, 62u, 62u, 63u, 64u, 64u, 65u, 66u, 66u, 67u,
    68u, 68u, 69u, 70u, 70u, 71u, 72u, 73u, 73u, 74u, 75u, 75u, 76u, 77u, 78u, 78u,
    79u, 80u, 80u, 81u, 82u, 83u, 83u, 84u, 85u, 86u, 86u, 87u, 88u, 89u, 89u, 90u,
    91u, 92u, 92u, 93u, 94u, 95u, 95u, 96u, 97u, 98u, 98u, 99u, 100u, 101u, 101u, 102u,
    103u, 104u, 105u, 105u, 106u, 107u, 108u, 108u, 109u, 110u, 111u, 112u, 112u, 113u, 114u, 115u,
    115u, 116u, 117u, 118u, 119u, 119u, 120u, 121u, 122u, 123u, 123u, 124u, 125u, 126u, 126u, 127u,
    128u, 129u, 130u, 130u, 131u, 132u, 133u, 133u, 134u, 135u, 136u, 137u, 137u, 138u, 139u, 140u,
    141u, 141u, 142u, 143u, 144u, 144u, 145u, 146u, 147u, 148u, 148u, 149u, 150u, 151u, 151u, 152u,
    153u, 154u, 155u, 155u, 156u, 157u, 158u, 158u, 159u, 160u, 161u, 161u, 162u, 163u, 164u, 164u,
    165u, 166u, 167u, 167u, 168u, 169u, 170u, 170u, 171u, 172u, 173u, 173u, 174u, 175u, 176u, 176u,
    177u, 178u, 178u, 179u, 180u, 181u, 181u, 182u, 183u, 183u, 184u, 185u, 186u, 186u, 187u, 188u,
    188u, 189u, 190u, 190u, 191u, 192u, 192u, 193u, 194u, 194u, 195u, 196u, 196u, 197u, 198u, 198u,
    199u, 200u, 200u, 201u, 202u, 202u, 203u, 204u, 204u, 205u, 206u, 206u, 207u, 207u, 208u, 209u,
    209u, 210u, 210u, 211u, 212u, 212u, 213u, 213u, 214u, 215u, 215u, 216u, 216u, 217u, 217u, 218u,
    219u, 219u, 220u, 220u, 221u, 221u, 222u, 222u, 223u, 223u, 224u, 224u, 225u, 225u, 226u, 226u,
    227u, 227u, 228u, 228u, 229u, 229u, 230u, 230u, 231u, 231u, 232u, 232u, 233u, 233u, 234u, 234u,
    234u, 235u, 235u, 236u, 236u, 237u, 237u, 237u, 238u, 238u, 239u, 239u, 239u, 240u, 240u, 241u,
    241u, 241u, 242u, 242u, 242u, 243u, 243u, 243u, 244u, 244u, 244u, 245u, 245u, 245u, 246u, 246u,
    246u, 247u, 247u, 247u, 247u, 248u, 248u, 248u, 249u, 249u, 249u, 249u, 250u, 250u, 250u, 250u,
    250u, 251u, 251u, 251u, 251u, 252u, 252u, 252u, 252u, 252u, 253u, 253u, 253u, 253u, 253u, 253u,
    254u, 254u, 254u, 254u, 254u, 254u, 254u, 254u, 255u, 255u, 255u, 255u, 255u, 255u, 255u, 255u,
    255u, 255u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u,
    256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 256u, 255u,
    255u, 255u, 255u, 255u, 255u, 255u, 255u, 255u, 255u, 254u, 254u, 254u, 254u, 254u, 254u, 254u,
    254u, 253u, 253u, 253u, 253u, 253u, 253u, 252u, 252u, 252u, 252u, 252u, 251u, 251u, 251u, 251u,
    250u, 250u, 250u, 250u, 250u, 249u, 249u, 249u, 249u, 248u, 248u, 248u, 247u, 247u, 247u, 247u,
    246u, 246u, 246u, 245u, 245u, 245u, 244u, 244u, 244u, 243u, 243u, 243u, 242u, 242u, 242u, 241u,
    241u, 241u, 240u, 240u, 239u, 239u, 239u, 238u, 238u, 237u, 237u, 237u, 236u, 236u, 235u, 235u,
    234u, 234u, 234u, 233u, 233u, 232u, 232u, 231u, 231u, 230u, 230u, 229u, 229u, 228u, 228u, 227u,
    227u, 226u, 226u, 225u, 225u, 224u, 224u, 223u, 223u, 222u, 222u, 221u, 221u, 220u, 220u, 219u,
    219u, 218u, 217u, 217u, 216u, 216u, 215u, 215u, 214u, 213u, 213u, 212u, 212u, 211u, 210u, 210u,
    209u, 209u, 208u, 207u, 207u, 206u, 206u, 205u, 204u, 204u, 203u, 202u, 202u, 201u, 200u, 200u,
    199u, 198u, 198u, 197u, 196u, 196u, 195u, 194u, 194u, 193u, 192u, 192u, 191u, 190u, 190u, 189u,
    188u, 188u, 187u, 186u, 186u, 185u, 184u, 183u, 183u, 182u, 181u, 181u, 180u, 179u, 178u, 178u,
    177u, 176u, 176u, 175u, 174u, 173u, 173u, 172u, 171u, 170u, 170u, 169u, 168u, 167u, 167u, 166u,
    165u, 164u, 164u, 163u, 162u, 161u, 161u, 160u, 159u, 158u, 158u, 157u, 156u, 155u, 155u, 154u,
    153u, 152u, 151u, 151u, 150u, 149u, 148u, 148u, 147u, 146u, 145u, 144u, 144u, 143u, 142u, 141u,
    141u, 140u, 139u, 138u, 137u, 137u, 136u, 135u, 134u, 133u, 133u, 132u, 131u, 130u, 130u, 129u,
    128u, 127u, 126u, 126u, 125u, 124u, 123u, 123u, 122u, 121u, 120u, 119u, 119u, 118u, 117u, 116u,
    115u, 115u, 114u, 113u, 112u, 112u, 111u, 110u, 109u, 108u, 108u, 107u, 106u, 105u, 105u, 104u,
    103u, 102u, 101u, 101u, 100u, 99u, 98u, 98u, 97u, 96u, 95u, 95u, 94u, 93u, 92u, 92u,
    91u, 90u, 89u, 89u, 88u, 87u, 86u, 86u, 85u, 84u, 83u, 83u, 82u, 81u, 80u, 80u,
    79u, 78u, 78u, 77u, 76u, 75u, 75u, 74u, 73u, 73u, 72u, 71u, 70u, 70u, 69u, 68u,
    68u, 67u, 66u, 66u, 65u, 64u, 64u, 63u, 62u, 62u, 61u, 60u, 60u, 59u, 58u, 58u,
    57u, 56u, 56u, 55u, 54u, 54u, 53u, 52u, 52u, 51u, 50u, 50u, 49u, 49u, 48u, 47u,
    47u, 46u, 46u, 45u, 44u, 44u, 43u, 43u, 42u, 41u, 41u, 40u, 40u, 39u, 39u, 38u,
    37u, 37u, 36u, 36u, 35u, 35u, 34u, 34u, 33u, 33u, 32u, 32u, 31u, 31u, 30u, 30u,
    29u, 29u, 28u, 28u, 27u, 27u, 26u, 26u, 25u, 25u, 24u, 24u, 23u, 23u, 22u, 22u,
    22u, 21u, 21u, 20u, 20u, 19u, 19u, 19u, 18u, 18u, 17u, 17u, 17u, 16u, 16u, 15u,
    15u, 15u, 14u, 14u, 14u, 13u, 13u, 13u, 12u, 12u, 12u, 11u, 11u, 11u, 10u, 10u,
    10u, 9u, 9u, 9u, 9u, 8u, 8u, 8u, 7u, 7u, 7u, 7u, 6u, 6u, 6u, 6u,
    6u, 5u, 5u, 5u, 5u, 4u, 4u, 4u, 4u, 4u, 3u, 3u, 3u, 3u, 3u, 3u,
    2u, 2u, 2u, 2u, 2u, 2u, 2u, 2u, 1u, 1u, 1u, 1u, 1u, 1u, 1u, 1u,
    1u, 1u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u, 0u,
};

const uint8_t gr_mc_defaults[12] = {
    64u, 0u, 48u, 64u, 80u, 0u,
    2u, 0u, 0u, 0u, 0u, 64u
};

GrTrack gr_state[TRACKS] = {0};
uint8_t gr_page_descriptor[FLEX_PLAYBACK_SIZE] = {0};
uint32_t gr_page_ready = 0;

void gr_pool_read(uint32_t slot, uint32_t frame, uint32_t *data, uint32_t *frames);

static uint32_t gr_slot_for(uint32_t bank, uint32_t part, uint32_t track)
{
    uint32_t offset = part * PART_SIZE + SLOT_OFFSET + track * 5u;
    if (bank == 0u || part >= 16u || track >= TRACKS)
        return 0xffu;
    return *(volatile uint8_t *)(bank + offset);
}

static int gr_is_signed(uint32_t bank, uint32_t part, uint32_t track)
{
    volatile uint8_t *base;
    volatile uint8_t *sig;

    if (bank == 0u || part >= 16u || track >= TRACKS)
        return 0;
    base = (volatile uint8_t *)(bank + part * PART_SIZE + PART_OFFSET);
    if (base[PART_MACHINE_OFFSET + track] != 1u)
        return 0;
    sig = base + PART_SIG_OFFSET + track * 30u;
    return sig[0] == 'G' && sig[1] == 'R' && sig[2] == 1u;
}

static int gr_name_matches(uint32_t slot)
{
    volatile uint8_t *name;
    volatile uint8_t *base;
    uint32_t i;
    uint32_t c;

    if (slot >= TOTAL_SLOTS)
        return 0;
    name = (volatile uint8_t *)(SETTINGS_BASE + slot * SETTINGS_STRIDE);
    base = name;
    for (i = 0; i < 255u && name[i] != 0; ++i)
        if (name[i] == '/')
            base = name + i + 1u;
    for (i = 0; i < 4u; ++i) {
        c = base[i];
        if (c == 0u)
            return 0;
        if (c >= 'a' && c <= 'z')
            c -= 'a' - 'A';
        if (c != (uint32_t)"GRAN"[i])
            return 0;
    }
    return 1;
}

static int gr_track_is_granular(uint32_t bank, uint32_t part,
                                uint32_t track, uint32_t slot)
{
    if (slot >= TOTAL_SLOTS)
        return 0;
    if (gr_is_signed(bank, part, track))
        return 1;
    return gr_name_matches(slot);
}

static uint32_t gr_build_page(void)
{
    static const uint8_t names[36] = {
        'P','T','C','H',0,0, 'S','C','A','N',0,0,
        'S','I','Z','E',0,0, 'S','P','E','E','D',0,
        'D','E','N','S',0,0, 'S','C','A','T',0,0
    };
    static const uint8_t setup_names[12] = {
        'R','E','V',0,0,0, 'S','R','E','V',0,0
    };
    volatile uint8_t *descriptor;
    volatile uint8_t copied_byte;
    volatile uint32_t *words;
    uint32_t i;

    if (!gr_page_ready) {
        descriptor = (volatile uint8_t *)gr_page_descriptor;
        for (i = 0; i < FLEX_PLAYBACK_SIZE; ++i) {
            copied_byte = ((volatile uint8_t *)FLEX_PLAYBACK)[i];
            descriptor[i] = copied_byte;
        }

        descriptor = (volatile uint8_t *)gr_page_descriptor;
        descriptor[PAGE_TITLE_OFFSET + 0] = 'G';
        descriptor[PAGE_TITLE_OFFSET + 1] = 'R';
        descriptor[PAGE_TITLE_OFFSET + 2] = 'A';
        descriptor[PAGE_TITLE_OFFSET + 3] = 'N';
        descriptor[PAGE_TITLE_OFFSET + 4] = 'U';
        descriptor[PAGE_TITLE_OFFSET + 5] = 'L';
        descriptor[PAGE_TITLE_OFFSET + 6] = 'A';
        descriptor[PAGE_TITLE_OFFSET + 7] = 'R';
        descriptor[PAGE_TITLE_OFFSET + 8] = 0;
        for (i = 0; i < sizeof(names); ++i) {
            copied_byte = names[i];
            descriptor[PAGE_NAMES_OFFSET + i] = copied_byte;
        }
        for (i = 0; i < sizeof(setup_names); ++i) {
            copied_byte = setup_names[i];
            descriptor[PAGE_NAMES_OFFSET + 9u * 6u + i] = copied_byte;
        }
        for (i = 0; i < 6u; ++i) {
            copied_byte = gr_mc_defaults[i];
            descriptor[PAGE_DEFAULTS_OFFSET + i] = copied_byte;
        }
        descriptor[PAGE_DEFAULTS_OFFSET + 9u] = 0u;
        descriptor[PAGE_DEFAULTS_OFFSET + 10u] = 0u;
        for (i = 0; i < 6u; ++i) {
            words = (volatile uint32_t *)(descriptor + PAGE_MIN_OFFSET + i * 4u);
            *words = i == 0u ? PITCH_MIN : 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_COUNT_OFFSET + i * 4u);
            *words = i == 0u ? PITCH_MAX - PITCH_MIN + 1u : 128u;
            words = (volatile uint32_t *)(descriptor + PAGE_FORMATTERS_OFFSET + i * 4u);
            if (i != 0u)
                *words = 0;
            words = (volatile uint32_t *)(descriptor + PAGE_WIDGETS_OFFSET + i * 4u);
            *words = 0;
            words = (volatile uint32_t *)(descriptor + PAGE_HANDLERS_OFFSET + i * 4u);
            if (i != 0u)
                *words = 0;
        }
        for (i = 9u; i <= 10u; ++i) {
            words = (volatile uint32_t *)(descriptor + PAGE_MIN_OFFSET + i * 4u);
            *words = 0u;
            words = (volatile uint32_t *)(descriptor + PAGE_COUNT_OFFSET + i * 4u);
            *words = 2u;
            words = (volatile uint32_t *)(descriptor + PAGE_FORMATTERS_OFFSET + i * 4u);
            *words = TOGGLE_FORMATTER;
            words = (volatile uint32_t *)(descriptor + PAGE_WIDGETS_OFFSET + i * 4u);
            *words = TOGGLE_WIDGET;
        }
        gr_page_ready = 1u;
    }
    return (uint32_t)gr_page_descriptor;
}

uint32_t gr_mc_page(const volatile uint8_t *type_ptr)
{
    (void)type_ptr;
    return gr_build_page();
}

uint32_t gr_resolve_page(uint32_t stock, uint32_t bank, uint32_t part,
                         uint32_t track)
{
    uint32_t slot;

    if (stock != FLEX_PLAYBACK || track >= TRACKS)
        return stock;
    slot = gr_slot_for(bank, part, track);
    if (!gr_track_is_granular(bank, part, track, slot))
        return stock;
    return gr_build_page();
}

static uint32_t gr_param(uint32_t parameters, uint32_t index)
{
    return (*(volatile uint16_t *)(parameters + index * 2u) >> 8) & 127u;
}

static uint32_t gr_setup_param(uint32_t parameters, uint32_t index)
{
    return *(volatile uint8_t *)(parameters + SETUP_RECORD_OFFSET + index) & 127u;
}

static uint32_t gr_pitch_step(uint32_t pitch)
{
    if (pitch < PITCH_MIN)
        pitch = PITCH_MIN;
    if (pitch > PITCH_MAX)
        pitch = PITCH_MAX;
    return gr_pitch_steps[pitch - PITCH_MIN];
}

static uint32_t gr_hann_weight(uint32_t phase)
{
    return gr_hann_table[(phase >> 14) & 1023u];
}

static int32_t gr_normalize(int32_t sum, uint32_t density)
{
    if (density <= 2u)
        return sum >> 8;
    if (density == 4u)
        return sum >> 9;
    return ((sum >> 7) * 21845) >> 16;
}

static uint32_t gr_sample_meta(GrTrack *state, uint32_t slot)
{
    volatile uint32_t *record;
    uint32_t flags;
    uint32_t frames;

    if (slot >= TOTAL_SLOTS) {
        state->sample_frames = 0u;
        return 0u;
    }
    record = (volatile uint32_t *)(POOL_STATE + slot * POOL_STATE_STRIDE);
    flags = record[0];
    frames = record[4];
    if (slot >= RECORDER_SLOT_BASE) {
        uint32_t rec = slot - RECORDER_SLOT_BASE;
        uint32_t bank_bit = (*(volatile uint32_t *)REC_BANK_BITS >> rec) & 1u;
        uint32_t base = REC_STATE_BASE + bank_bit * REC_BANK_STRIDE +
                        rec * REC_STATE_STRIDE;
        if (*(volatile int8_t *)(base + 2u) > 0) {
            uint32_t live_pos = *(volatile uint32_t *)(base + 24u);
            uint32_t prev_len = *(volatile uint32_t *)(base + 32u);
            uint32_t avail = prev_len != 0u ? prev_len : live_pos;
            if (avail != 0u && (frames == 0u || avail < frames))
                frames = avail;
        }
    }
    if (frames > 0x00ffffffu)
        frames = 0x00ffffffu;
    state->sample_frames = frames;
    state->bytes_per_frame = ((flags & 2u) ? 2u : 3u) * ((flags & 1u) ? 2u : 1u);
    return frames != 0u;
}

static void gr_pool_fetch(GrTrack *state, uint32_t query,
                          uint32_t *data, uint32_t *frames)
{
    gr_pool_read(state->slot, query, data, frames);
    if ((*data == 0u || *frames == 0u) &&
        state->slot >= RECORDER_SLOT_BASE && state->slot < TOTAL_SLOTS &&
        query < state->sample_frames && state->bytes_per_frame != 0u) {
        uint32_t row_table = *(volatile uint32_t *)POOL_ROW_TABLE_PTR;
        uint32_t page_table = *(volatile uint32_t *)POOL_PAGE_TABLE_PTR;
        if (row_table != 0u && page_table != 0u) {
            uint32_t frames_per_page = ARENA_PAGE_BYTES / state->bytes_per_frame;
            uint32_t page_index = query / frames_per_page;
            uint32_t in_page = query % frames_per_page;
            uint32_t row_base = ((volatile uint32_t *)row_table)[state->slot];
            uint32_t block = ((volatile uint16_t *)page_table)[row_base + page_index];
            if (block != 0u) {
                uint32_t arena_base = (uint32_t)(uintptr_t)ARENA_BASE;
                uint32_t avail_page = frames_per_page - in_page;
                uint32_t avail_end = state->sample_frames - query;
                *data = arena_base + block * ARENA_PAGE_BYTES +
                        in_page * state->bytes_per_frame;
                *frames = avail_page < avail_end ? avail_page : avail_end;
            }
        }
    }
}

static uint32_t gr_read_sample(GrTrack *state, GrGrain *grain, uint32_t frame)
{
    uint32_t data;
    uint32_t frames;
    uint32_t bytes_per_sample;
    uint32_t byte_offset;
    volatile uint8_t *sample;
    uint32_t left;
    uint32_t right;

    if (frame >= state->sample_frames)
        return 0;
    if (frame < grain->cache_start ||
        frame - grain->cache_start >= grain->cache_frames) {
        uint32_t query = frame;
        if (grain->subposition & GRAIN_REVERSE_BIT)
            query = frame & ~255u;
        gr_pool_fetch(state, query, &data, &frames);
        if ((data == 0u || frames == 0u || frame - query >= frames) &&
            query != frame) {
            query = frame & ~7u;
            gr_pool_fetch(state, query, &data, &frames);
            if ((data == 0u || frames == 0u || frame - query >= frames) &&
                query != frame) {
                query = frame;
                gr_pool_fetch(state, query, &data, &frames);
            }
        }
        if (data == 0u || frames == 0u || frame - query >= frames)
            return 0;
        grain->cache_start = query;
        grain->cache_frames = frames;
        grain->cache_data = data;
    }

    byte_offset = (frame - grain->cache_start) * state->bytes_per_frame;
    sample = (volatile uint8_t *)(grain->cache_data + byte_offset);
    /* Both pool formats are big-endian; interpolation uses their top 16 bits. */
    left = ((uint32_t)sample[0] << 8) | sample[1];
    if (state->bytes_per_frame < 4u)
        return (left << 16) | left;
    bytes_per_sample = state->bytes_per_frame / 2u;
    right = ((uint32_t)sample[bytes_per_sample] << 8) |
            sample[bytes_per_sample + 1u];
    return (left << 16) | right;
}

static void gr_spawn(GrTrack *state, GrGrain *grain,
                     uint32_t grain_frames, uint32_t pitch,
                     uint32_t scatter_flags)
{
    uint32_t scatter = scatter_flags & 127u;
    uint32_t grain_rev = scatter_flags & TRACK_GRAIN_REV_BIT;
    uint32_t span;
    int32_t random_offset;
    int32_t start;
    uint32_t max_start;
    uint32_t first_frame;

    state->random = state->random * 1664525u + 1013904223u;
    span = state->sample_frames / 1016u * scatter;
    span += state->sample_frames % 1016u * scatter / 1016u;
    random_offset = span ? (int32_t)(state->random % (span * 2u + 1u)) -
                           (int32_t)span : 0;
    start = (int32_t)(state->scan_position >> POSITION_SHIFT) + random_offset;
    if (start < 0)
        start = 0;
    max_start = state->sample_frames > grain_frames ?
                state->sample_frames - grain_frames : 0u;
    if ((uint32_t)start > max_start)
        start = (int32_t)max_start;

    first_frame = (uint32_t)start;
    if (grain_rev) {
        first_frame += grain_frames - 1u;
        if (first_frame >= state->sample_frames)
            first_frame = state->sample_frames - 1u;
    }

    grain->position = first_frame << POSITION_SHIFT;
    grain->step = pitch;
    grain->subposition = grain_rev ? GRAIN_REVERSE_BIT : 0u;
    grain->phase = 0u;
    grain->phase_step = PHASE_CYCLE / grain_frames;
    grain->remaining = grain_frames;
    grain->cache_frames = 0u;
}

static void gr_configure(GrTrack *state, uint32_t parameters)
{
    uint32_t size = gr_param(parameters, 2u);
    uint32_t speed = gr_param(parameters, 3u);
    uint32_t density = gr_param(parameters, 4u);
    uint32_t scatter = gr_param(parameters, 5u);
    uint32_t grain_rev = gr_setup_param(parameters, 3u) != 0u ? TRACK_GRAIN_REV_BIT : 0u;
    uint32_t scan_rev = gr_setup_param(parameters, 4u) != 0u ? TRACK_SCAN_REV_BIT : 0u;

    state->grain_frames = 64u + size * 8128u / 127u;
    state->density = 1u + density * 4u / 128u;
    state->hop_frames = state->grain_frames / state->density;
    if (state->hop_frames == 0u)
        state->hop_frames = 1u;
    state->scan_step = speed * 4u;
    state->scatter_frames = scatter | grain_rev | scan_rev;
}

static void gr_begin(GrTrack *state, uint32_t slot, uint32_t parameters,
                     uint32_t track)
{
    uint32_t start;
    uint32_t scan_limit;
    uint32_t offset;
    uint32_t i;

    state->active = 0u;
    state->slot = slot;
    if (!gr_sample_meta(state, slot))
        return;

    gr_configure(state, parameters);
    start = gr_param(parameters, 1u);
    scan_limit = state->sample_frames > state->grain_frames ?
                 state->sample_frames - state->grain_frames : 0u;
    offset = scan_limit / 127u * start + scan_limit % 127u * start / 127u;
    if (state->scatter_frames & TRACK_SCAN_REV_BIT)
        state->scan_position = (scan_limit - offset) << POSITION_SHIFT;
    else
        state->scan_position = offset << POSITION_SHIFT;
    state->random = 0x9e3779b9u ^ slot ^ (track * 0x45d9f3bu);
    state->until_spawn = 0u;
    state->next_grain = 0u;
    for (i = 0; i < GRAIN_COUNT; ++i)
        state->grains[i].remaining = 0u;
    state->active = 1u;
}

static int32_t gr_interpolate(int16_t first, int16_t second, uint32_t fraction)
{
    int32_t difference = (int32_t)second - first;
    return (int32_t)first + ((difference * (int32_t)fraction) >> 8);
}

static void gr_mix(GrTrack *state, uint32_t parameters,
                   uint32_t track, uint32_t cursor)
{
    uint32_t count;
    uint32_t voice;
    uint32_t pitch = gr_pitch_step(gr_param(parameters, 0u));
    uint32_t scan_rev;
    uint32_t i;

    if (state->slot >= RECORDER_SLOT_BASE)
        (void)gr_sample_meta(state, state->slot);
    gr_configure(state, parameters);
    if (cursor == 0u)
        return;
    scan_rev = state->scatter_frames & TRACK_SCAN_REV_BIT;
    count = *(volatile uint8_t *)(cursor + 3u);
    voice = VOICE_BASE + track * VOICE_STRIDE;
    for (i = 0; i < count; ++i) {
        uint32_t active_any = 0u;
        int32_t left_sum = 0;
        int32_t right_sum = 0;
        uint32_t g;
        int32_t left;
        int32_t right;

        if (*(volatile uint8_t *)voice != 0u && state->sample_frames != 0u) {
            uint32_t can_spawn = scan_rev ?
                (state->scan_position != SCAN_STOPPED) :
                (state->scan_position < (state->sample_frames << POSITION_SHIFT));
            if (state->until_spawn == 0u && can_spawn) {
                gr_spawn(state, &state->grains[state->next_grain],
                         state->grain_frames, pitch, state->scatter_frames);
                state->next_grain = (state->next_grain + 1u) & 3u;
                state->until_spawn = state->hop_frames;
            }
            if (state->until_spawn != 0u)
                --state->until_spawn;
            if (scan_rev) {
                if (state->scan_step != 0u && state->scan_position != SCAN_STOPPED) {
                    if (state->scan_step > state->scan_position)
                        state->scan_position = SCAN_STOPPED;
                    else
                        state->scan_position -= state->scan_step;
                }
            } else if (state->scan_position < (state->sample_frames << POSITION_SHIFT)) {
                uint32_t remaining =
                    (state->sample_frames << POSITION_SHIFT) - state->scan_position;
                state->scan_position += state->scan_step < remaining ?
                                       state->scan_step : remaining;
            }
        }

        for (g = 0; g < GRAIN_COUNT; ++g) {
            GrGrain *grain = &state->grains[g];
            uint32_t frame;
            uint32_t fraction;
            uint32_t weight;
            uint32_t rev;
            uint32_t advance;
            uint32_t first;
            uint32_t second;
            int16_t l0;
            int16_t l1;
            int16_t r0;
            int16_t r1;

            if (grain->remaining == 0u)
                continue;
            active_any = 1u;
            frame = grain->position >> POSITION_SHIFT;
            fraction = grain->position & (POSITION_ONE - 1u);
            first = gr_read_sample(state, grain, frame);
            second = fraction != 0u ?
                     gr_read_sample(state, grain, frame + 1u) : first;
            l0 = (int16_t)(first >> 16);
            r0 = (int16_t)first;
            l1 = (int16_t)(second >> 16);
            r1 = (int16_t)second;
            left = gr_interpolate(l0, l1, fraction);
            right = gr_interpolate(r0, r1, fraction);
            weight = gr_hann_weight(grain->phase);
            left_sum += left * (int32_t)weight;
            right_sum += right * (int32_t)weight;
            rev = grain->subposition & GRAIN_REVERSE_BIT;
            advance = (grain->subposition & 255u) + grain->step;
            grain->subposition = rev | (advance & 255u);
            advance >>= 8;
            grain->phase += grain->phase_step;
            --grain->remaining;
            if (rev) {
                if (advance > grain->position)
                    grain->remaining = 0u;
                else
                    grain->position -= advance;
            } else {
                if (advance >= (state->sample_frames << POSITION_SHIFT) - grain->position)
                    grain->remaining = 0u;
                else
                    grain->position += advance;
            }
        }

        left = active_any ? gr_normalize(left_sum, state->density) : 0;
        right = active_any ? gr_normalize(right_sum, state->density) : 0;
        {
            volatile uint32_t *out =
                (volatile uint32_t *)(cursor + 16u + i * 8u);
            out[0] = (uint32_t)(int32_t)(left * 65536);
            out[1] = (uint32_t)(int32_t)(right * 65536);
        }
    }
}

int32_t gr_render(uint32_t track, uint32_t ping, uint32_t start, uint32_t end)
{
    typedef int32_t (*Renderer)(uint32_t, uint32_t, uint32_t, uint32_t);
    Renderer stock = (Renderer)STOCK_RENDERER;
    uint32_t bank;
    uint32_t part;
    uint32_t slot;
    uint32_t parameters;
    uint32_t is_granular;
    uint32_t event;
    uint16_t saved[6];
    uint8_t saved_rev = 0u;
    uint8_t saved_srev = 0u;
    uint16_t *parameter_words = (uint16_t *)0;
    uint32_t i;
    uint32_t result;
    uint32_t render_state;
    uint32_t cursor;
    GrTrack *state;

    if (track >= TRACKS)
        return stock(track, ping, start, end);

    state = &gr_state[track];
    bank = *(volatile uint32_t *)BANK_POINTER;
    part = *(volatile uint8_t *)PART_INDEX;
    slot = gr_slot_for(bank, part, track);
    is_granular = gr_track_is_granular(bank, part, track, slot);
    event = *(volatile uint8_t *)(NIBBLE_BASE + track);
    parameters = *(volatile uint32_t *)FP_POINTER;
    cursor = *(volatile uint32_t *)CURSOR_POINTER;

    if (end == 16u && (event & 0x10u)) {
        if (is_granular && parameters != 0u) {
            gr_begin(state, slot, parameters, track);
            render_state = *(volatile uint32_t *)RENDER_STATE_POINTER;
            if (render_state != 0u)
                *(volatile uint32_t *)(render_state + 4u) = 0u;
        } else {
            state->active = 0u;
        }
    }

    if (state->active && parameters != 0u) {
        volatile uint8_t *setup = (volatile uint8_t *)(parameters + SETUP_RECORD_OFFSET);
        uint32_t voice = VOICE_BASE + track * VOICE_STRIDE;
        if (state->slot >= RECORDER_SLOT_BASE) {
            (void)gr_sample_meta(state, state->slot);
            if (*(volatile uint8_t *)voice != 0u &&
                *(volatile uint32_t *)(voice + 100u) < state->sample_frames) {
                *(volatile uint32_t *)(voice + 100u) = state->sample_frames;
            }
        }
        parameter_words = (uint16_t *)parameters;
        for (i = 0; i < 6u; ++i)
            saved[i] = parameter_words[i];
        saved_rev = setup[3];
        saved_srev = setup[4];
        parameter_words[0] = 0x4000u;
        parameter_words[1] = 0u;
        parameter_words[2] = 0x7f00u;
        parameter_words[3] = 0x7f00u;
        parameter_words[4] = 0u;
        parameter_words[5] = 0u;
        setup[3] = 0u;
        setup[4] = 0u;
    }

    result = stock(track, ping, start, end);

    if (state->active && parameters != 0u) {
        volatile uint8_t *setup = (volatile uint8_t *)(parameters + SETUP_RECORD_OFFSET);
        render_state = *(volatile uint32_t *)RENDER_STATE_POINTER;
        if (render_state != 0u)
            *(volatile uint32_t *)(render_state + 4u) = 0u;
        for (i = 0; i < 6u; ++i)
            parameter_words[i] = saved[i];
        setup[3] = saved_rev;
        setup[4] = saved_srev;
        gr_mix(state, parameters, track, cursor);
    }
    return (int32_t)result;
}
