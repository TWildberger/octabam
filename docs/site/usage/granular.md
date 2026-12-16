Play any FLEX sample or live recorder buffer (`RECORDING1`–`RECORDING8`) as a cloud of four overlapping Hann-windowed grains.

## Access

Choose **GRANULAR** from a track's machine list (or in **SRC SETUP**), then press **RIGHT** in **SRC SETUP** to pick any loaded FLEX slot (`1`–`128`) or track recorder buffer (`RECORDING1`–`RECORDING8`). Selecting **GRANULAR** for the first time initializes the track's controls to musical starting defaults (`PTCH 64, SCAN 0, SIZE 48, SPEED 64, DENS 80, SCAT 0`).

For backwards compatibility with existing projects, an ordinary FLEX track whose sample name begins `GRAN` (case-insensitive, for example `GRAN-PAD.wav`) also engages the granular playback page and engine without changing the track's machine row.

The standard `octabam` and `octabam-bus` selections are unchanged; optional presets are `granular`, `granular-octabam` (replacing OCTA303, WAVE CF and CX OSC), and `granular-bus` (replacing OCTA303 and CX OSC). GRANULAR can share a selection with DRUMMER through the shared machine list, and cannot share a selection with SYNTH MACHINE, OCTA303, WAVE CF, SAWWW, BLACKPYRAMIDS_303, ANALOG BD, CX OSC or USB MIDI TRACKS.

## Operation

| knob | page | does |
|---|---|---|
| PTCH | PLAYBACK A | Stock FLEX pitch, -12 to +12 semitones; one octave is half or double the grain rate |
| SCAN | PLAYBACK B | Initial scan position at the next trigger (`0` = start when scanning forward, end when `SREV` is `ON`) |
| SIZE | PLAYBACK C | Grain length, 64 to 8,192 samples (about 1.45 to 185.76 ms at 44.1 kHz) |
| SPEED | PLAYBACK D | Scan rate magnitude; `0` frozen, `64` unity, `127` about 1.98x |
| DENS | PLAYBACK E | One to four overlapping Hann-windowed grains |
| SCAT | PLAYBACK F | Random start offset, up to one eighth of the sample length either side |
| LOOP | SRC SETUP A | Carrier voice loop (`OFF`, `AUTO`, `ON`, `PIPO`), sustaining grain spawning after one sample length |
| REV | SRC SETUP D | Reverse grain playback (`OFF` forward, `ON` each grain reads backwards) |
| SREV | SRC SETUP E | Reverse scan direction (`OFF` forward from `SCAN`, `ON` backward toward start) |

A trig starts the scan. Grains continue to spawn while the underlying FLEX voice plays; grains already started finish their raised-cosine Hann fade-out after the voice stops, with a tail bounded by 8,192 samples plus transport latency. Parameter locks, scenes and LFOs drive the six PLAYBACK controls (and LFO SETUP names them `PTCH`, `SCAN`, `SIZE`, `SPEED`, `DENS`, `SCAT` on a signed GRANULAR track). `SCAN` applies at the next trig, while `PTCH`, `SCAT` and `REV` apply to newly spawned grains rather than retuning grains already playing.

When a GRANULAR track selects `RECORDING1`–`RECORDING8`, it tracks the recorder's live recorded length frame by frame, allowing one track to sample live external inputs or internal tracks while the same or another track granularizes that buffer in real time. Keep `SPEED` below unity or delay the playback trig slightly behind the recorder trig when following a first-pass live recording so grains stay behind the recording write head.

## Limits

- Up to four overlapping grains per track, read from the FLEX RAM pool (`1`–`128` and `RECORDING1`–`RECORDING8`); CF-streamed STATIC slots are not used.
- Mono and stereo 16- and 24-bit pool layouts are accepted; interpolation uses signed 16-bit precision.
- The addressable window is the first 16,777,215 frames (about 6 minutes 20 seconds at 44.1 kHz); longer pool buffers are cropped to that window.
- Each active grain track adds ColdFire rendering work on top of the carrier voice; dense multi-track clouds share the ColdFire frame budget with other active modules.
