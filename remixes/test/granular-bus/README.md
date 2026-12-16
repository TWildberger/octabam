# GRANULAR with octabam-bus

This optional preset derives from `octabam-bus`, replacing the mutually exclusive OCTA303 and CX OSC source modules with `GRANULAR` and `MACHINES` (and dropping CX OSC's `ilia.cxosc` setting). The standard `octabam-bus` preset is unchanged. All other settings, hidden/locked FX2 hosts and FX1 rows are preserved.

It carries BRAIN/STORE, KITS, MIDI scenes, page-2 scenes/locks and CCs, USB tracks/MAIN/CUE, the recorder/bug fixes and core utilities. BusDelay is T1 FX2, BusVerb T5 FX2, and SEND occupies the other FX2 slots except stock DELAY on T8. FX1 offers SPECTRUM, CHARACTER, MODULATION and ten stock effects. The three stock reverbs have no chooser row; BusVerb replaces their bus role.

See [`modules/granular/README.md`](../../../modules/granular/README.md) for controls, live `R1`–`R8` recorder buffer behavior, Hann windowing, and resource limits. GRANULAR can share an image with DRUMMER through `MACHINES`, and excludes SYNTH MACHINE, OCTA303, WAVE CF, SAWWW, BLACKPYRAMIDS_303, ANALOG BD, CX OSC and USB MIDI TRACKS because they share FLEX source hooks or `MACHINES` sites.
