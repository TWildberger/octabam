# GRANULAR

A four-grain ColdFire sample machine (`MACHINES` client `'G','R',1`, `slot=True`) and FLEX source renderer.

Choose **GRANULAR** from a track's machine list (or in **SRC SETUP**), then press **RIGHT** in **SRC SETUP** to pick any loaded FLEX sample (`1`–`128`) or live track recorder buffer (`RECORDING1`–`RECORDING8`, pool slots `128`–`135`). Selecting **GRANULAR** for the first time stamps musical starting defaults (`PTCH 64, SCAN 0, SIZE 48, SPEED 64, DENS 80, SCAT 0`, `LOOP ON`). For backwards compatibility with existing projects, an unsigned FLEX track whose sample or buffer name starts with `GRAN` (case-insensitive) also engages the granular page and renderer. Other FLEX tracks use the stock renderer and page.

Each trigger starts a grain stream. Up to four overlapping Hann-windowed grains read the selected pool slot or recorder buffer; `PTCH` sets grain playback rate, `SCAN` sets the initial scan position, `SPEED` moves the scan cursor independently of `PTCH`, `SIZE` sets grain length, `DENS` sets overlap density, and `SCAT` randomizes each grain's start around the scan cursor. On `SRC SETUP`, `REV` plays each grain backwards and `SREV` reverses the scan direction. Grains continue to spawn while the underlying FLEX carrier voice is active, and already started grains finish their raised-cosine fade-out after the voice stops. Stock FLEX parameter storage feeds locks, LFOs, and scenes; `LFO SETUP` shows `GRANULAR`'s control names on signed tracks.

## Controls and precision

| Control | Page | Mapping |
|---|---|---|
| `PTCH` | PLAYBACK A | Stock FLEX pitch: five raw units per semitone, raw `64` neutral, raw `4` / `124` one octave down / up (`0.5x` to `2x`) |
| `SCAN` | PLAYBACK B | Initial scan position at the next trigger (`0` = start when `SREV` is `OFF`, end when `SREV` is `ON`) |
| `SIZE` | PLAYBACK C | `64` to `8,192` samples, about `1.45` to `185.76` ms at `44.1` kHz |
| `SPEED` | PLAYBACK D | Scan rate magnitude: raw `0` frozen, `64` unity, `127` about `1.98x` |
| `DENS` | PLAYBACK E | One to four overlapping grains; hop = grain length / density |
| `SCAT` | PLAYBACK F | Bounded random offset, up to one eighth of the buffer length either side |
| `LOOP` | SRC SETUP A | Carrier voice loop (`OFF`, `AUTO`, `ON`, `PIPO`), sustaining grain spawning across buffer wraps |
| `REV` | SRC SETUP D | Reverse grain playback (`OFF` forward, `ON` backward from `start + grain_frames - 1`) |
| `SREV` | SRC SETUP E | Reverse scan direction (`OFF` forward toward end, `ON` backward toward frame `0`) |

The renderer accepts the stock pool's mono and stereo 16-bit and 24-bit sample layouts and reads across 6,144-byte arena page boundaries. **24-bit samples are reduced to signed 16-bit before linear interpolation.** Pitch coefficients use Q16 with Q8 fractional carry; positions and sample interpolation use Q8. `SCAN` is latched at trigger time. `SIZE`, `SPEED`, `DENS`, and `SREV` update at each 16-sample render boundary; `PTCH`, `SCAT`, and `REV` apply to newly spawned grains.

## Hann grain window and normalization

Each grain applies a 1,024-entry Q24 raised-cosine Hann window $w(\phi) = 128(1 - \cos(2\pi\phi))$ with zero value and zero slope at both grain endpoints, eliminating single-grain, attack, and stop-tail boundary clicks. Overlapping Hann windows form an exact partition of unity for two grains ($\sum w = 256$, normalized by `>> 8`) and four grains ($\sum w = 512$, normalized by `>> 9`), and a constant three-grain sum ($\sum w = 384$, normalized by fixed-point reciprocal multiply without runtime hardware division).

Reverse grains (`REV = ON`) align backward pool-page cache queries to 256-frame boundaries (with 8-frame fallback for tiny synthetic pages), keeping per-grain page caching active during reverse traversal.

## Live recorder buffers (`R1`–`R8`)

Pool slots `128`–`135` correspond to the eight track recorder buffers (`RECORDING1`–`RECORDING8`). When a `GRANULAR` track selects `R1`–`R8`:

- `gr_sample_meta` refreshes the available frame count at every 16-sample frame boundary, bounding Pass-1 active recordings (`0x80004f1c`) to the live write head (`pos`) and sound-on-sound overdubs to the previous pass length (`len`).
- Before calling the stock FLEX carrier (`0x40004008`), `gr_render` advances the carrier voice's recorder write-head limit (`voice + 100`) to `sample_frames` so stock's Pass-1 sound-on-sound guard (`0x40008722`) does not silence the carrier voice while the first take is still recording.
- If stock's pool walker (`0x4009499c`) returns zero frames during cross-track live recording (stock `0x40005f54` indexes `0x80004f1c` by `UI_TRACK` `0x100b14cc` rather than the recorder index), `gr_pool_fetch` resolves the 6,144-byte arena page directly from `0x80006918`, `0x80006914`, and the relocated `ARENA_BASE`.

The addressable window is the first `16,777,215` frames (about `6` minutes `20` seconds at `44.1` kHz); larger pool buffers are cropped to that window. CF-streamed `STATIC` slots are not used. The module uses zero DSP program or data words, paying only for the ColdFire grain loop alongside the stock FLEX carrier voice.

## Coexistence

`GRANULAR` registers with [`MACHINES`](../machines/README.md) as client `'G','R',1` (`base=FLEX`, `slot=True`), keeping its `0x40031ece` page-resolver detour downstream of `mc_resolve_pb` (`0x40031e74`) so unsigned `FLEX` tracks with `GRAN*` filenames continue to resolve the granular page.

- **Compatible machine modules:** `DRUMMER` (shares the scrolling machine list via `MACHINES`; `DRUMMER` hooks voice start `0x400d6458` while `GRANULAR` claims the FLEX renderer entry `0x400d6438`).
- **Mutually exclusive modules:** `SYNTH MACHINE`, `OCTA303`, `WAVE CF`, `SAWWW`, `BLACKPYRAMIDS_303`, `ANALOG BD`, `CX OSC`, and `USB MIDI TRACKS` (shared FLEX renderer entry `0x400d6438` and/or `HOOKS` `machine_rows` chooser sites).

Optional presets `remixes/test/granular`, `remixes/test/granular-octabam`, and `remixes/test/granular-bus` carry `GRANULAR` with `MACHINES`; standard `octabam` and `octabam-bus` are unchanged.

## Gates

```bash
python3 modules/granular/generate.py --check
make bus REMIX=granular
.venv/bin/python3 tools/verify/module_gates.py --shared granular --modules GRANULAR
REMIX=granular .venv/bin/python3 tools/verify/verify_dram_boot.py --existing-image
.venv/bin/python3 tools/verify/module_gates.py granular --stage image --modules GRANULAR
```

- `tools/verify/verify_granular.py` exercises serialized zero-initialized boot state, `MACHINES` client exports (`gr_mc_defaults`, `gr_mc_page`, `gr_mc_row`), signed `'G','R',1` and `GRAN*` page routing, `REV`/`SREV` toggles, 1,024-entry Hann partition-of-unity windowing, reverse grain caching and underflow bounds, reverse scan termination, live `R1` growing frame heads and cross-track arena fallback, mono/stereo 16-/24-bit pool interpolation, and the `16,777,215`-frame position guard under Unicorn.
- `tools/verify/verify_granular_port.py` generates a project through the firmware and exercises 31 cases through the actual FLEX pool, track recorder, sequencer, both DSP cores, and `MAIN` L/R under `ot_emu`, including signed non-`GRAN` FLEX playback, cross-core Pass-1 live `R1` granularization (`--audio-in tones`), reverse grains, reverse scan, pitch ratios, formats, locks/scenes/LFO, retrigger/Stop, bit-identical stock passthrough, multi-track tone residuals, and active effects.
