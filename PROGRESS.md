# Digital ROC - progress and restart point

Goal: a complete, exact description of Nikon Scan's Digital ROC that a
non-Nikon host could implement. Everything here was measured; the DLL, the VM
and Nikon Scan are test oracles only.

This file is the restart point. The full record, in date order with every
measurement and every dead end, is [ROC.md](ROC.md).

## Status

**The algorithm is fully specified and verified against the live DLL, and it
is portable.** The level stage's reference image is built inside the DLL from
the scan rows: DRAGCore opcode 6 (inlut -> 4x/8x downsample -> 6-px edge fix ->
5x5 median) produces the statistics buffer, and `FUN_10016e20` unmixes it into
the 3 x 556 x 352 VST reference `FUN_10016230` consumes. Confirmed 2027-01-01
00:25-00:30 (ROC.md, "opcode 6 vs the reference: CONFIRMED"); no Nikon Scan in
the path.

## Verified

| step | function | evidence | data |
|---|---|---|---|
| statistic -> noise table | `FUN_10017140` | 0 of 768 cells differ | `live23/dbg23_stat.bin` -> `dbg23_noise.bin`, model `analysis/17_f17140_model.py` |
| noise table -> VST inlut | `FUN_100183a0` | 196608 / 196608 floats identical | `live23/dbg23_noise.bin` -> `dbg23_inlut.bin`, model `analysis/19_build_lut.py` |
| reference -> level LUT | `FUN_10016230` | identical, all 196608 floats | `live24/dbg24_ref.bin` -> `live23/dbg22_levellut.bin` (modelled in the harness, probe114) |
| the chain on real blocks | inlut -> unmix -> level LUT | max error 0.013 of 65535 on 229 live 16-bit block pairs | `live24/dbg24_ins.bin`, `dbg24_outs.bin`, check `analysis/22_blk_compare.py` |
| the unmix on a live row | `FUN_10016830` | exact to 3.7e-7 | `analysis/21_chain_live23.py` |
| per-block record (level, noise, weight) | `FUN_1001a600` | ratio 1.0000 on live data | `analysis/27_record_model.py` |
| the level of a block from its 16x16 pixels | `FUN_10012980` | worst 0.002 over 330 records | `analysis/20_level_model.py` |

Numbers for the two scans in `live23/` and `live24/`: mode word 6, gain 1 at
slider 5, six coefficients in the low 0.07-0.10 range, ramp 0.94..5.21 and
0.98..5.47, inlut[65535] 4.175 / 4.097 / 5.779.

Other established facts:

- **Gain** `SetROCAdjustment(v)` is a single store to `0x1032ae44`; the
  coefficients scale by `v`; **gain = slider / 5** (3 -> 0.6, 5 -> 1.0,
  10 -> 2.0). Slider 0 does not call the setter at all - a fresh process
  starts at 0.
- **The fade stage** `FUN_100192f0` (opcode 5) computes the six leakage
  coefficients from the frame's own statistics and runs **only on a full scan**,
  never on a preview. That is why a preview shows the level LUT alone.
- **VST inlut**: `f = 1/(noise(v) * f9 * f9)` accumulated as a float32
  trapezoid; `f9 = n_int * (1/499) * sqrt(0.4 * ctx[0x2c])` with `n_int` the
  integer from the label table at `0x100bf520`. The accumulator must be float32
  at every step.
- **Reference layout**: 3 planes of 556 rows x 354 floats, packed (stride =
  width), VST domain. Not 366-strided, not 352 wide.
- **The controlled pair** (same scan session, GEM 0, ROC 0 then ROC 5):
  means R 134.65 / 120.00 / 126.93 (ROC 0) -> 128.24 / 127.60 / 129.94
  (ROC 5): R -4.8 %, G +6.3 %, B +2.4 %; blacks crushed to about 16, mids
  lifted, highs trimmed. Preview `docs/rocpair_preview.jpg`.
- **The 25 Dec `gem0` -> `gx0` "ROC oracle" is not ROC.** `gem0` is the first
  scan of its session; the difference is first-scan state, auto-exposure or
  level settings.

## Ruled out

- The reference is not any raster nkscan can produce: 285 dpi prescan (r
  0.02..0.11; nkscan patched to dump its metering planes), 500 dpi, the 4000
  dpi frame downscaled (0.24), a sliding search over 216 scale/orientation
  variants (best 0.56, no peak), the unit's own dpi ladder 333/363/400 (0.12).
- Not the scanner read-out records 80h / 8Ch / 8Dh - none carries a raster.
- The level stage is not a closed form: not levels+gamma, not grey-world, not
  histogram matching, and not a function of the frame alone.
- The unmix is not what makes the strong colour change; at gain 1 it is about
  a percent.

## Where the reference comes from

`DRAGSetStatisticsImageInfo`, called from `CDRAGProcessCommand` vtable slot 7,
takes an `IStratoDataSource` whose concrete class is made by the
`IStratoManager` factory: Nikon Scan's own preview image
(`CFrescoPreviewMaidImage` / `CFrescoMaidImage`, notification code 0x8001).
The class lives in `STRATO3.DLL`. The host copies rows through `FUN_10018390`.

## Still open

The ways to obtain the reference outside Nikon Scan, in the order worth
trying:

1. ~~SCSI trace of Nikon Scan's own scan~~ - TRIED, CLOSED. The StorPort
   provider logs nothing for a FireWire device; the SBP2 provider
   {6710597f-...} captures 1516 events for Preview and 6238 for Scan, but
   only fixed-shape WPP records (16/20/40 bytes) with no CDB, LBA or
   transfer length. See ROC.md, Test A.
2. **STRATO3.DLL** - decompile the producer of the Maid image; it may be a
   plain downscale of data the scanner already sends.
3. **Replay scanner** - a fake SCSI target replaying a recorded session so
   Nikon Scan runs as a black-box oracle on arbitrary frames.
4. Otherwise, the approximate ROC in `nkfilm/roc.py` is what ships.

## Where things are on the machine this was done on

- `~/AIWorkspace/roc-re/` - this repository.
- `~/AIWorkspace/GEM-RE/harness/` - the Wine probes (`probe107`-`probe119`)
  and the live attach debuggers (`attachdbg14`-`attachdbg24`, `clickwin*`).
- `~/AIWorkspace/gem-re/wine32/drive_c/drag/` - harness outputs
  (`records_measure.bin`, `n2d_measure.bin`, `noisetab2.bin`,
  `invst_rebuilt.bin`, `src_seen.bin`, logs `p1xx*.log`).
- `~/AIWorkspace/gem-re/up/` - the live dumps (`dbg17`..`dbg24_*`),
  `dbg19_inlut.bin`, `dbg23_*`.
- `~/AIWorkspace/gem-re/win7vm.qcow2` - the Win7 VM with Nikon Scan 4.0.3
  (snapshot `after-nikonscan-install` is the clean one).
- `~/AIWorkspace/nkscan-film/nkfilm/roc.py` - the approximate ROC,
  `dllmeasure.py` - the `f9`/`f92` helpers.

The 70 MB TIFF captures (rocA-rocE) were deleted after the work; their sha256
and the way they were captured are in ROC.md (the rocA/rocB pair section,
11:14-12:22 AEDT).
