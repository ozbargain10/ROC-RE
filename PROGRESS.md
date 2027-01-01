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
| opcodes 3-5 whitening & crosstalk estimator (clean-room Python) | `0x100184c0`, `0x100192f0` | synthetic sweep + `live24` unmix 0.0130 / 65535 | `analysis/32_opcode5_model.py` |
| reference -> level LUT (pure Python, no Wine) | `FUN_10016230` | exact ramp `[0.976238, 5.467726]`, r = 0.9991..0.9993, MAE 4.2..6.1 / 255 | `live24/dbg24_ref.bin` -> `dbg22_levellut.bin`, model `analysis/33_f16230_model.py` |
| standalone end-to-end pure-Python ROC | Opcodes 0-6 + 11 | `live23` bit-exact + `live24` r >= 0.9991 + synthetic smoke test | `analysis/34_roc_standalone.py` |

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
- **Forced gamma 2.2 in 16-bit mode:** in Nikon Scan's `DetermineDownloadGamma`,
  16-bit scans download at gamma `1.0` when ROC/GEM are off (unless a global CMS
  pref is set), **but enabling ROC or GEM forces download gamma `2.2`**.
- **Scanner codes (`DRAGNew` ID -> internal `params+0x00`):** LS-8000 `2->8`,
  LS-4000 `5->6`, LS-IV `6->7`, LS-9000 `7->14`, LS-5000 `8->12`, LS-V `9->13`
  (all use weight floor `0.3162 = 1/sqrt(10)` and `shadow_lift = 0.0`).
- **Negatives / Kodachrome:** negative inversion, orange-mask removal and
  Kodachrome calibration happen in the MAID driver before ROC runs; polarity
  (`params+0x28`) is hardcoded to `0` by the host and its only reader
  (`0x10022be0`) returns identical constants either way.
- **Post-ROC `_R` ICC profile swap:** when Nikon Scan CMS is enabled and ROC has
  run, the scanner input ICC profile is swapped from the film-specific profile
  (`_P`, `_N`, `_K`, `_MN`) to the `_R` variant (e.g. `NKLS4000LS40_R.icm`),
  regardless of film type. Nikon's `.icm` files use a non-standard `nkpf`
  device class that must be patched to `scnr` in memory for standard ICC engines.
- **Original ASF bugs in `DRAGNKL1.dll`:**
  1. `0x100192f0`: all six `k_ij` zero-range guards check `d[0] + d[1] == 0`
     instead of `d[i] + d[j] == 0`.
  2. `0x10019306`: `R[i]` is left uninitialised if `acc[i+3] == 0`.
  3. `0x10021610`: if alignment overflows the 64-bin headroom on extreme crops,
     a negative histogram count hits `pow(neg, 0.2) = NaN` -> solid black output.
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

Resolved 2027-01-01 00:25 (ROC.md, "opcode 6 vs the reference: CONFIRMED"):
DRAGCore opcode 6 builds the statistics image inside `DRAGNKL1.dll` from the
scan rows (inlut, 4x/8x downsample, 6-px edge fix, 5x5 median) and
`FUN_10016e20` unmixes it into the 3 x 556 x 352 VST reference `FUN_10016230`
consumes. The host's `DRAGSetStatisticsImageInfo` source (`STRATO3.DLL`
`CFrescoPreviewMaidImage`) is not needed for a port.

## Still open

- A same-scan check against a real Nikon Scan ROC output: the port is
  validated against the DLL's own dumps (bit-exact records/inlut/unmix, level
  LUT r = 0.999) and runs end to end through Perf4000 (`perf4000 scan --roc 5`),
  but no scan compared against a real Nikon ROC-on TIFF exists.

## Where things are on the machine this was done on

- `~/AIWorkspace/PROJECTS/Coolscan/roc-re/` - this repository.
- `~/AIWorkspace/GEM-RE/harness/` - the Wine probes (`probe107`-`probe119`)
  and the live attach debuggers (`attachdbg14`-`attachdbg24`, `clickwin*`).
- `~/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/` - harness outputs
  (`records_measure.bin`, `n2d_measure.bin`, `noisetab2.bin`,
  `invst_rebuilt.bin`, `src_seen.bin`, logs `p1xx*.log`).
- `~/AIWorkspace/PROJECTS/Coolscan/gem-re/up/` - the live dumps (`dbg17`..`dbg24_*`),
  `dbg19_inlut.bin`, `dbg23_*`.
- `~/AIWorkspace/PROJECTS/Coolscan/gem-re/win7vm.qcow2` - the Win7 VM with Nikon Scan 4.0.3
  (snapshot `after-nikonscan-install` is the clean one).
- `~/AIWorkspace/PROJECTS/Coolscan/nkscan-film/perf4000/roc.py` and
  `roc_models.py` - the ported ROC chain; `dllmeasure.py` - the `f9`/`f92`
  helpers.

The 70 MB TIFF captures (rocA-rocE) were deleted after the work; their sha256
and the way they were captured are in ROC.md (the rocA/rocB pair section,
11:14-12:22 AEDT).
