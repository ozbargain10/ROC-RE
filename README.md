# ROC-RE

Reverse engineering notes for **Digital ROC** (Recover Original Colour), the
film-fading correction in Nikon Scan 4.

Digital ROC is one of the three ASF filters Nikon Scan 4 applies host-side:
Digital ICE (dust), Digital GEM (grain) and Digital ROC (fading colour). The
maths is not documented and the software is long discontinued. This repository
records what `DRAGNKL1.dll` and its host actually do, measured against a
running Nikon Scan and a real LS-4000 - the sibling repository
[GEM-RE](https://github.com/ozbargain10/GEM-RE) does the same for Digital GEM,
and the DLL, the Wine harness and the VM described there are the tools used
here.

| | |
|---|---|
| Target | `DRAGNKL1.dll` 4.0.3 (Windows x86) and the host `NikonScan4.ds`; scanner Nikon LS-4000 ED (IEEE 1394) |
| Method | objdump and Ghidra 11.3.2; a Wine 32-bit harness calling the DLL's own functions; a Windows 7 VM with Nikon Scan and the scanner passed through, with an attach debugger that dumps the DLL's buffers at chosen call sites |
| Status | **ROC is fully specified and verified** against the live DLL: the whole chain reproduces a real 16-bit scan to 0.013 of 65535. It is **portable**: the level stage's normalisation reference is built inside the DLL from the scan rows, by DRAGCore opcode 6 and the `FUN_10016e20` unmix (confirmed 2027-01-01 00:25, ROC.md "opcode 6 vs the reference: CONFIRMED"). Implemented in [Perf4000](https://github.com/ozbargain10/Perf4000) as `perf4000/roc.py` + `perf4000/roc_models.py` (it is host-side post-processing, so it lives there, not in the nkscan driver) |

## What is here

- **[ROC.md](ROC.md)** - the working record, in date order: every measurement,
  every dead end, with the address, the function and the numbers. The final
  state is in the sections dated 12:45 onwards on 29 Dec; the distilled answer
  is [PROGRESS.md](PROGRESS.md).
- **[PROGRESS.md](PROGRESS.md)** - the restart point: what is verified, where
  the live data for each claim is, what was ruled out, what is still open.
- **[analysis/](analysis/)** - the host-only scripts (39 of them) that measure
  the pair, rebuild the DLL models and check them against the live dumps.
  [analysis/README.md](analysis/README.md) lists them; 32-34 are the complete
  clean-room models (pure NumPy, no DLL or Wine).
- **[live23/](live23/), [live24/](live24/), [live25/](live25/)** - live dumps
  from Nikon Scan scans: the 256x256 statistic, the 256/channel noise table,
  the VST inlut, the level LUT and context, the 3 x 556 x 354 normalisation
  reference, and 229 raw 16-bit block pairs with the DLL's own output for each.
- **[opcode6/](opcode6/)** - the opcode-6 probe run that settled where the
  reference comes from: the input buffer, the unmix, the level LUT, the logs.
- **[docs/](docs/)** - the Nikon Scan 4 Reference Manual (the pages on the
  Digital ICE4 palette: the ROC slider, the Enable Post Processing gate, the
  per-scanner options), and `rocpair_preview.jpg`: the controlled ROC 0 /
  ROC 5 pair (rocA | rocB | difference x2).
- The harness and the VM are in [GEM-RE](https://github.com/ozbargain10/GEM-RE):
  `harness/probe108.c`-`probe119.c` drive the level and inlut functions,
  `probe120.c`/`probe121.c` drive opcode 6, and `attachdbg14.c`-`attachdbg24.c`
  are the live probes.

## The short version

ROC is a per-scan **film-fade correction**, not a fixed filter. The DLL's
opcode 0x0b stage (`Apply ROC then Build and Apply Localcolor and Hist leveling
LUTs` in its own stage name) runs three transforms in sequence: a VST input
curve, a cross-channel unmix, and a per-channel auto-level keyed to a
reference image.

1. **Input curve.** Each 16-bit value goes through a VST LUT at `ctx+0x2940`,
   built by `FUN_100183a0` as a trapezoid integral of `1/(noise(v) * f9^2)`
   from a 256-value per-channel noise table. The noise table is
   `FUN_10017140` over a 256 x 256 level-by-deviation statistic, which
   `FUN_100199e0` accumulates from the per-block measure records
   (`FUN_1001a600`: level = `FUN_10012980`, a 16x16 sine-windowed sum; weight
   `(1 - sqrt(coherence))^2`).
2. **Unmix.** `FUN_10016830` removes colour leakage between channels with six
   coefficients `ctx+0x64..0x78`: `outR = (yR - k4*yB - k0*yG) * nR`, likewise
   G and B, on the VST-domain value. The coefficients come from the fade stage
   `FUN_100192f0` (opcode 5, "Determine Fade Correction Color Leakage
   Values"), which runs **only on a full scan, never on a preview**.
3. **Gain.** The slider is `SetROCAdjustment(v)` (`0x1000daf0`), a single
   store to `0x1032ae44`; the coefficients scale by `v`, and **gain = slider /
   5** (slider 3 -> 0.6, 5 -> 1.0, 10 -> 2.0). Slider 0 does not call the
   setter at all, so a fresh process starts at 0.
4. **Level.** `FUN_10016230` builds a global ramp (min, max) and three 65536
   entry LUTs from a reference image - 3 x 556 x 354 floats in VST domain -
   supplied by the host; `FUN_100156a0` maps a value to
   `t = (y - min) * 65535 / (max - min)`, clips, and interpolates.

Verified, on live data from a real scan:

| what | result |
|---|---|
| statistic -> noise table (`FUN_10017140`) | 0 of 768 cells differ |
| noise table -> inlut (`FUN_100183a0`) | 196608 of 196608 floats identical |
| reference -> level LUT (`FUN_10016230`) | identical on all 196608 floats |
| the whole chain on 229 real 16-bit block pairs, with the DLL's own output | max error 0.013 of 65535 |
| the unmix on a live row | exact to 3.7e-7 |

The controlled pair (one frame, GEM 0, ROC 0 vs ROC 5, same session) is a
modest colour shift, not the strong lift an earlier two-scan comparison
suggested: R -4.8 %, G +6.3 %, B +2.4 %, with blacks crushed to about 16 and
the highlights trimmed - an auto-levels curve with the unmix folded in. The
earlier "ROC oracle" (`gem0` -> `gx0` of 25 Dec) turned out to be first-scan
state, not ROC.

## Where the algorithm runs

The level stage's reference image turned out to be a function of the scan
after all: DRAGCore opcode 6 builds it inside `DRAGNKL1.dll` from the scan rows
(inlut, 4x or 8x downsample, 6-px edge fix, 5x5 median), and `FUN_10016e20`
unmixes it into the 3 x 556 x 352 VST reference `FUN_10016230` consumes. That
is the CONFIRMED result of 2027-01-01 00:25-00:30 (ROC.md, "opcode 6 vs the
reference: CONFIRMED"), so no Nikon Scan host and no STRATO3 data source are
needed.

The chain is implemented in [Perf4000](https://github.com/ozbargain10/Perf4000)
(`perf4000/roc_models.py` is the ported chain, `perf4000/roc.py` wraps it in
the positive gamma-2.2 domain Nikon Scan uses and row-tiles it over a full
4000 dpi frame). It is not in nkscan: nkscan is the driver, ROC is host-side
post-processing, so it belongs in the application that scans with it.

What is verified: records, statistic, noise table, inlut, crosstalk and unmix
bit-exact against the live DLL dumps, the level LUT r = 0.999 against the live
capture, and the whole chain end to end on the real scanner through Perf4000
(`perf4000 scan --roc 5`). The steep, dark part of the curve is the DLL's own
level LUT (its live output crushes R and B below about 8000) — a flash frame
comes out dark with about 30 % below black, in the port as in the DLL.

## Not included

No Nikon code, no binaries, no decompiler output. The addresses and function
names quoted in the notes are from our own disassembly; nothing from the
binaries is redistributed.

## Related

- [Perf4000](https://github.com/ozbargain10/Perf4000) - the scanner app; carries
  this chain as the Digital ROC implementation.
- [GEM-RE](https://github.com/ozbargain10/GEM-RE) - Digital GEM, the grain
  reduction; the harness, the VM setup and the DLL analysis machinery.
- [nkscan](https://github.com/activexray/nkscan) - the open-source Coolscan
  driver the scanner is driven with on Linux.

## Licence

MIT. See [LICENSE](LICENSE).
