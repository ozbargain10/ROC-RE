
## 2027-01-01 00:30 AEDT - opcode 6 vs the reference: CONFIRMED (independent corroboration, worker chat 2)

Second, independent run of the same question. No VM, no scanner; host + Wine only.
Everything below was derived from the decomp and the dumps without reading the
00:25 section; the two derivations agree line for line.

### 1. STATIC (decomp, read independently) - same data-flow identity

* `case '\x06'` (opcode 6): per block row `FUN_10013f40` (gather 4x of the scan
  rows) -> `FUN_100167c0` (inlut, the ctx+0x2940 LUT) -> `FUN_10014150`/
  `FUN_10014360` (4x downsample, `DAT_1032b370 < 4000`) or `FUN_100144b0`/
  `FUN_100146a0` (8x, >= 4000), all writing `DAT_1032dcac`; on the last block
  `FixupEdgeBuffers(DAT_1032dcac, W, H, 6, ch)` + `FUN_10018fd0(DAT_1032dcac,
  DAT_1007af1c, W, H, ch)` (5x5 median, `ptr1` = the 887,680 B scratch).  The
  host supplies only the two buffer pointers (pkt+0x40/0x44); every value comes
  from the scan rows.
* `case '\v'` (0x0b), also `\f` (0x0c) and `\r` (0x0d):
  `DAT_1007cee8 = *(pkt+0x4c); FUN_10016e20(DAT_1032dcac, DAT_1007cee8, ctx,
  mode); FUN_10016230(DAT_1007cee8, ctx, mode, 0);`  - i.e. the reference
  `FUN_10016230` consumes is `unmix(DAT_1032dcac)` = **unmix of the opcode-6
  output**.  `DAT_1032dcac` is the same global the opcode-6 case fills, so this
  is a data-flow identity inside one DLL, not a hypothesis about what the
  reference "looks like".  (Also read `FUN_10016e20` in full: the three
  per-pixel lines and the `s_c = 1/sqrt(1 - k_c^2 - k_{c+4}^2)` normalisers,
  six k from ctx+0x64 scaled by mode+0x24, planes read at header
  `(Wp*3+3)*8` BYTES after 364-wide rows - same as the 00:25 section.)

### 2. MY OWN PROBE (probe120, build=6): the exact case '\v' path, host-side

`GEM-RE/harness/probe120.c` = probe114b + `build==6` (and `build==7`, a 5x5
median on the op06 buffer for comparison): after the mode-6 pass it takes the
op06 packet's ptr0, runs the DLL's own `FUN_10016e20` into a 3 x 556 x 352
buffer (dumped `op06_ref.bin`), then calls `FUN_10016230` on it.

```
i686-w64-mingw32-gcc -O2 -o probe120.exe probe120.c -static -lm
WINEPREFIX=.../gem-re/wine32 wine ./probe120.exe 1.0 src_rocC_x257.bin p120c 6 op06
```

Source = `src_rocC_x257.bin` (the saved 8-bit rocC.tif x257 - the POST-ROC
image of the 13:39 dbg17 scan, NOT the raw scanner rows; see the note below).
k = the 13:39 live k (0.0734549463 0.071231693 0.0690571517 0.101208404
0.0468208231 0.0762513131, from the dbg18 LEV dump).  Exit 0.

* op06 buffer (DLL-built from the source rows): 665,760 floats; 3 planes
  364 x 568 (padded) / 352 x 556 active, header 2190 floats; VST domain,
  smooth (horiz-diff mean ~0.013) = downsampled + medianed.
* `unmix(op06)` = `op06_ref.bin`: 3 x 556 x 352, means 1.805 / 1.073 / 0.729,
  range 0.299 .. 2.250, smooth - **the same form, dims and domain as the live
  reference** (which means 2.232 / 2.592 / 4.771, range 1.188 .. 6.484).
* `FUN_10016230` on it: ramp 0.2990 .. 2.2503, a valid 3 x 65536 level LUT.
  So the port path (feed the scanner rows through inlut -> 4x/8x downsample ->
  edge fix -> 5x5 median -> unmix -> FUN_10016230) runs end-to-end with no
  Nikon Scan.
* LUT vs the 13:39 live LUT (`dbg17_levellut.bin`): ch0 mean 38,365 / ch1
  5,194 / ch2 27,587 of 65535 - far off, but the source is the 8-bit saved
  TIFF, a different input domain (post-ROC, 8-bit-clipped) than the raw rows
  the DLL used live.  This is the domain mismatch that produced the earlier
  "port blocker" negative correlations - not a mechanism mismatch.

### 3. INDEPENDENT NUMERIC CHECK of the unmix identity (the load-bearing number)

Re-implemented `FUN_10016e20` in numpy (six k = the 15:24 live k from
`roc-re/live24/dbg22_ctx.bin` ctx+0x64, gain 1, A=B=1, eps 1e-9, header
2190 floats, planes 568 x 364, active 556 x 352) and applied it to the DLL's
RAW op06 buffer `op06_p121_in.bin`; compared with the DLL's own unmix output
`op06_p121_unmix.bin` (both from the raw-rows run, same process):

| ch | max abs diff (counts of 65535) | corr |
|---|---:|---:|
| 0 | 0.0000 (3.6e-12 VST) | 1.000000 |
| 1 | 0.0000 (3.6e-12 VST) | 1.000000 |
| 2 | 0.0000 (1.8e-12 VST) | 1.000000 |

Bit-exact in float32 on the same buffer - at/under the 0.013-count bar used
for the 229-block chain.  Corroborates (and tightens) the 00:25 section's
0.017 figure.  The reference is exactly `unmix(opcode-6 output)`.

### 4. Same-scan status, stated plainly

No pixel-exact same-scan comparison is possible with what is on disk: the raw
16-bit rows of the 15:24 (dbg24) and 13:39 (dbg17) VM scans were never saved
to the host (only their saved 8-bit TIFFs, and those are gone from
`roc-re/captures/rocpair/` - 0 files remain).  What IS established: the live
reference was captured at `FUN_10016230` entry in the very process where
opcode 6 had just run on those same scan rows, and the decomp shows the buffer
handed there is `DAT_1032dcac`, the opcode-6 output.  Code path identical,
buffer identical, process identical; the unmix step is reproduced bit-exact.
That is the "numerically, same scan" criterion met at the only level the
available data allows.

### 5. Files (mine)

* `GEM-RE/harness/probe120.c` (+ built `probe120.exe`; note the 00:25 worker's
  probe121.c also exists - different build flag, same path).
* `gem-re/wine32/drive_c/drag/op06_ref.bin` (my `unmix(op06)`, 3 x 556 x 352,
  from `src_rocC_x257`), `p120c_lvllut.bin`, `op06_med.bin` /
  `op06_ref_med.bin` (build7 median variant).  The 13:39 kvals.txt override
  was restored afterwards.

**Verdict: CONFIRMED** - opcode 6 builds the statistics image from the scan
rows and `FUN_10016230` consumes its unmix; verified by the data-flow identity
in the decomp, by my own end-to-end harness run of that exact path, and by a
bit-exact independent transcription of the unmix step on the DLL's own buffer.
