# analysis/ - host-only measurements

Every number quoted in [../ROC.md](../ROC.md) comes from a script in this
folder. They were written in the scratch tree the work was done in
(`~/AIWorkspace`), and the mid-range scripts read their inputs from fixed
paths there (`~/AIWorkspace/gem-re/up/`, `.../wine32/drive_c/drag/`,
`~/AIWorkspace/roc-re/live23/`); the last block below lists those inputs.
So they are a record of what was computed, not a turnkey package.

Python 3 with numpy and scipy:

    pip3 install --quiet --target /tmp/np numpy scipy
    /opt/open-terminal/venv/bin/python3 analysis/02_align_and_lut.py

(scripts do `sys.path.insert(0, '/tmp/np')`; PIL comes from the venv)

## 01-09: the gem0 -> gx0 pair (25 Dec TIFFs, later shown not to be a ROC pair)

| script | what it measures |
|---|---|
| 01_scan_stats.py | TIFF DateTime, mean/std, Laplacian variance, hi/vhi FFT power for all gem_pairs files |
| 02_align_and_lut.py | sub-pixel cross-correlation alignment, per-channel conditional-median LUT, residual stats |
| 03_channel_mixing.py | does out_c depend on the other channels at fixed in_c (quartile medians, residual correlations) |
| 04_closed_forms.py | identity / linear / gain / gamma / levels / levels+gamma / histogram-match / LUT RMSE and params |
| 05_residual_structure.py | residual smooth vs high-pass split, blob sizes, sign fractions, gradient correlation |
| 06_regress_and_local.py | linear regression on RGB (+squares) vs own channel; residual vs 31x31 local means |
| 07_holdout.py | fit on rows 0:1000, test on rows 1000:2000 (fair model comparison) |
| 08_binned_residual.py | residual std per input value bin |
| 09_cdf_compare.py | CDF percentiles and hist-match LUT vs empirical LUT |

## 10-22: the live ROC model

| script | what it measures |
|---|---|
| 10_rocpair_model.py | the 0x0b chain (inlut -> unmix -> level LUT) against the controlled rocA -> rocB pair, with the live k |
| 11_live_ref_vs_rocA.py | the live reference buffer against rocA: layout, correlation |
| 12_ref_layout.py | the reference dump layout: 3 planes x 556 x 354 packed (a row-correlation check) |
| 13_ref_stride.py | stride sweep over the reference dump (354 wins, 366 loses) |
| 14_lut_residual.py | harness-built LUT vs the live LUT; where the residual is |
| 15_rocC_src.py | rocC: the same scan that produced the reference |
| 16_dbg19_input_scale.py | with the live VST inlut (ctx+0x2940) the whole chain matches rocC |
| 17_f17140_model.py | `FUN_10017140`: the 256x256 level-by-deviation statistic -> the 256/ch noise table; bit-exact |
| 18_run_f17140.py | an x87 mini-emulator for `FUN_10017140` (for the float rounding) |
| 19_build_lut.py | `FUN_100176b0` (noise lookup) + `FUN_100183a0` (the VST inlut builder), bit-exact |
| 20_level_model.py | the per-block level (record field 1) from the 16x16 pixels, and the packed spectrum layout |
| 21_chain_live23.py | the 14:52-15:00 scan: stat -> noise -> inlut -> unmix -> level LUT vs that scan's own output |
| 22_blk_compare.py | the chain on the 229 real 16-bit block pairs of dbg24 (max error 0.013 of 65535) |

## 23-30: the reference and the later checks

| script | what it measures |
|---|---|
| 23_ref_test.py | is the 3x556x354 reference the same picture as an nkscan scan? (metering prescan, 4000 dpi downscales) |
| 24_ref_search.py | sliding-window correlation over the 4000 dpi frame, 216 scale/orientation variants |
| 25_ref_stats.py | reference per-channel statistics (percentiles, value range) |
| 26_ncc_sanity.py | the NCC sanity check: a template cut from a scan must return r = 1 at its own offset |
| 27_record_model.py | `FUN_1001a600`: the per-block record (flag, level, noise, weight) from the pixels |
| 28_full_chain.py | records -> statistic -> noise table -> inlut against the probe119 dumps |
| 29_dll_lut_eval.py | build the DLL inlut from a frame's own pixels and report median block \|F\| and the equivalent sigma_v |
| 30_dpi_sweep.py | the dpi sweep 330..400 against the reference (the unit's ladder is 333/363/400) - null |

`dll_measure.py` is the shared model module: level, mask, record, statistic,
noise table and inlut, plus the `f9` / `f92` helpers.

## 32-34: complete clean-room ROC models (no DLL / Wine dependency)

These three scripts use repo-relative paths and require only Python 3 + NumPy:

| script | what it models |
|---|---|
| 32_opcode5_model.py | Opcodes 3-5 (`FUN_100184c0` spectral whitening, `FUN_100194b0` mask2 flatness weight, `FUN_100195b0` mask1 phase coherence, `FUN_100192f0` `S < 1.5/2.0` gain steps and range split) + `FUN_10016830` unmix (`0.35` floor) + all 6 Nikon scanner profiles |
| 33_f16230_model.py | `FUN_10016230` level LUT builder (`0x10015160` global min/max, `0x10021b90` Local Color with priors `R=0.0, G=-0.2, B=+0.6`, `0x10020e30` 6th-power neutral Red/Blue alignment, `0x10021610`/`0x10021940` damped histogram leveling, `0x10015cc0` LUT composition); verified against `live24/dbg24_ref.bin` -> `live24/dbg22_levellut.bin` (`r = 0.9991..0.9993`, `MAE = 4.2..6.1 / 255`) |
| 34_roc_standalone.py | End-to-end pure-Python Digital ROC (`inlut` + Opcodes 3-5 + Opcode 6 4x/8x thumbnail & 5x5 median `0x10018fd0` + `FUN_10016230` + `FUN_100156a0`) with built-in `live23`/`live24` self-checks |

## 36-39: the opcode 6 reference, settled (2027-01-01 00:25)

| script | what it measures |
|---|---|
| 31_op06_unmix.py | `FUN_10016e20` unmix of the opcode-6 buffer (probe120/121) against the 3x556x354 VST reference |
| 36_op06_same_scan.py | the same scan through the opcode 6 builder: thumbnail vs the live `dbg24_ref.bin` |
| 37_op06_prep_src16.py | cuts the 1456x2272 4000 dpi crop the harness probe is fed |
| 38_op06_compare.py | the numeric comparison tables for the CONFIRMED section of ROC.md |
| 39_op06_final.py | the final write-up numbers (unmix match 0.0000 counts, level LUT ramp) |

## Inputs the later scripts expect

| path | what |
|---|---|
| `live23/`, `live24/` (in this repository) | the live dumps: statistic, noise table, inlut, level LUT, context, reference, block pairs |
| `gem-re/up/dbg17_ref.bin`, `dbg18_ref.bin`, `dbg19_inlut.bin` | the reference and inlut dumps (not committed; see ROC.md for their format and sizes) |
| `gem-re/wine32/drive_c/drag/*.bin` | the Wine harness outputs: `records_measure.bin`, `n2d_measure.bin`, `noisetab2.bin`, `invst_rebuilt.bin`, `src_seen.bin` |
| `gem-re/gem_pairs/*.tif` | the 25 Dec gem0..gx4 scans (for 01-09) |
| `/tmp/dpi_sweep/` | the 30_dpi_sweep.py scan outputs |
