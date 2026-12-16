# Granular source gate

This test remix carries the `GRANULAR` sample machine (`MACHINES` client `'G','R',1`, `slot=True`) and the fourteen stock effects. Choose `GRANULAR` from a track's machine list and press `RIGHT` in `SRC SETUP` to pick any FLEX pool slot (`1`–`128`) or track recorder buffer (`R1`–`R8`, slots `128`–`135`), or assign a `GRAN*`-named FLEX sample on an unsigned FLEX track.

The playback page exposes `PTCH`, `SCAN`, `SIZE`, `SPEED`, `DENS`, and `SCAT`, while `SRC SETUP` adds `REV` (reverse grains) and `SREV` (reverse scan) beside `LOOP`. Each sequencer trigger starts a stream of up to four overlapping Hann-windowed grains through the stock page-aware pool walker (`0x4009499c`), tracking growing `R1`–`R8` recordings live across tracks and cores. All other FLEX tracks keep the stock renderer and page.

See [`modules/granular/README.md`](../../../modules/granular/README.md) for control mappings, envelope normalization, live recorder buffer behavior, and resource claims.

## Reproduce

```bash
python3 modules/granular/generate.py --check
make bus REMIX=granular
.venv/bin/python3 tools/verify/module_gates.py --shared granular --modules GRANULAR
REMIX=granular .venv/bin/python3 tools/verify/verify_dram_boot.py --existing-image
.venv/bin/python3 tools/verify/module_gates.py granular --stage image --modules GRANULAR
```

No firmware image or sample data is committed.
