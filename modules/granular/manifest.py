"""Four-grain sample machine and FLEX source engine using the stock sample pool."""
from remix.schema import Category, Detour, Evidence, Gate, Kind, Level, Linked, Module, SymbolRef

_ARENA = (("ARENA_BASE", 0x40A955E0),)

MODULE = Module(
    name="granular",
    key="GRANULAR",
    kind=Kind.CF_PATCH,
    requires=("MEMORY", "MACHINES"),
    category=Category.MACHINES,
    author="TWildberger",
    author_url="https://github.com/TWildberger",
    doc="Four-grain sample machine on any FLEX slot or R1-R8 recorder buffer, with Hann grain windowing and reverse grain/scan controls (also on FLEX GRAN* samples).",
    evidence=(
        Evidence(
            Level.UNIT,
            unit="MKII",
            who="TWildberger",
            image="OCTABAMG1",
            date="2026-11-28",
            ref="#982",
            commit="34eae0d9cb09d52f95d2965001a7d1c6c58eecbe",
            note=(
                "Flashed OCTATRACK_OCTABAMG1.bin "
                "(SHA-256 b4da81bb27aa561f62246c8686d70d97f41bb5de9459952fbea900c44b2c9cb9) "
                "on the author's MKII: GRAN* FLEX playback page and four-grain engine confirmed on the unit."
            ),
        ),
        Evidence(
            Level.EMULATOR,
            ref="tools/verify/verify_granular_port.py",
            note=(
                "Linked ABI/arithmetic, Hann partition-of-unity windowing, reverse grain/scan, MACHINES "
                "client signing ('G','R',1), live R1-R8 recorder buffers and serialized initialization "
                "(verify_granular.py), actual DRAM boot, and 31-case generated-project firmware audio "
                "under the ColdFire port: musical pitch, mono/stereo 16/24-bit pools, live R1 capture, "
                "signed non-GRAN FLEX samples, reverse grain/scan, pitch locks/scenes/LFO, retrigger/Stop, "
                "stock identity and unclipped four-reference MAIN output."
            ),
        ),
    ),
    linked=(
        Linked(
            "gr_engine",
            "modules/granular/granular.s",
            dram=True,
            defsyms=_ARENA,
            boot_mutable=(
                ("gr_state", 8 * (13 * 4 + 4 * 9 * 4)),
                ("gr_page_descriptor", 0x192),
                ("gr_page_ready", 4),
            ),
        ),
        Linked("gr_hooks", "modules/granular/hooks.s", dram=True),
    ),
    symbol_refs=(
        SymbolRef(
            0x400D6438,
            0x40004008,
            "gr_engine",
            "gr_render",
            note="FLEX source renderer: GRANULAR machine tracks and GRAN*-named samples use the granular engine",
        ),
    ),
    detours=(
        Detour(
            0x40031ECE,
            bytes.fromhex("20300c006002"),
            "gr_hooks",
            "gr_page",
            "FLEX playback page resolver: clone and relabel the controls for GRAN* samples on unsigned FLEX tracks",
            kind="jmp",
        ),
    ),
    conflicts=(
        ("SYNTH MACHINE", "both replace the FLEX renderer and playback-page resolver"),
        ("OCTA303", "both replace the FLEX renderer and playback-page resolver"),
        ("WAVE CF", "both replace the FLEX renderer and playback-page resolver"),
        ("SAWWW", "both replace the FLEX renderer and playback-page resolver"),
        ("ANALOG BD", "both replace the FLEX renderer"),
        ("BLACKPYRAMIDS_303", "both replace the FLEX renderer and playback-page resolver"),
        ("CX OSC", "both replace the FLEX renderer and playback-page resolver"),
        ("USB MIDI TRACKS", "both replace the FLEX renderer"),
    ),
    gates=(
        Gate("tools/verify/verify_granular.py", remix_arg=False, venv=True),
        Gate("tools/verify/verify_granular_port.py", stage="image", venv=True),
    ),
)
