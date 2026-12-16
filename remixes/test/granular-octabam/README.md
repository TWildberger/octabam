# GRANULAR with standard octabam

This optional preset derives from `octabam`, replacing the mutually exclusive OCTA303, WAVE CF and CX OSC source modules with `GRANULAR` and `MACHINES` (and dropping CX OSC's `ilia.cxosc` setting). The standard `octabam` preset is unchanged. Every other selection, USB setting, demand-loader home, reverb guard and FX1 chooser is preserved.

It includes BRAIN/STORE, KITS, MIDI scenes, page-2 scenes/locks and CCs, USB tracks/MAIN/CUE, the recorder/bug fixes and standard utility modules. Stock effects remain, with MODULATION, SPECTRUM, CHARACTER, SHATTER and the sidechain compressor loaded on demand as in the base.

See [`modules/granular/README.md`](../../../modules/granular/README.md) for controls, live `R1`–`R8` recorder buffer behavior, Hann windowing, and resource limits. GRANULAR can share an image with DRUMMER through `MACHINES`, and excludes SYNTH MACHINE, OCTA303, WAVE CF, SAWWW, BLACKPYRAMIDS_303, ANALOG BD, CX OSC and USB MIDI TRACKS because they share FLEX source hooks or `MACHINES` sites.
