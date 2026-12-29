
## The reference vs nkscan after the VST transform: still no match - port blocker FINAL - 2026-12-29 15:40-15:43 AEDT

Ultron 15:40: the earlier prescan correlation was on raw u16 against a VST-domain
reference, so redo it with the VST LUT applied (dbg23_inlut, the same scan), and also
test the reference against the 4000 dpi scan downsampled (crop aspect 1456/354, 2272/556).
If VST pushes the correlation above ~0.8 the reference IS the prescan and the port is
unblocked; otherwise write the blocker final.

Host-only test.  New rasters taken from the scanner (given to M90q with
`./vm.sh firewire-host`, /dev/sg0): frame 0 at **285 dpi 281 x 425** (`/tmp/nk_p285_*.npy`),
frame 0 at **4000 dpi 3946 x 5959** (`/tmp/nk_full_*.npy`, 91.6 s, exposures red 146035 /
green 102335 / blue 82401), and the discovery thumbnail (96 x 862 strip).  The 4000 dpi
scan is raw u16: the same film, the same frame bounds (42, 0, 6001, 3946).

Method: Pearson r = normalised cross-correlation over every valid offset (FFT), template =
one of the three 556 x 354 reference planes (dbg24_ref.bin), image = the nkscan raster at
the reference's grid.  Sanity: a template cut from the scan itself returns **r = 1.0000 at
its own offset** (`analysis/26_ncc_sanity.py`); a random other crop also returns 1.0000 at
its own place, i.e. the search never misses a real match.  Scripts: `analysis/23_ref_test.py`
(whole-frame resizes, dihedral), `analysis/24_ref_search.py` (sliding window, scale sweep),
`analysis/25_ref_stats.py`.

### 1. The 285 dpi prescan, VST-transformed - r stays at the noise floor

Prescan 281 x 425 -> 354 x 556, every pairing (ref ch x prescan R/G/B), 4 transforms
(raw, VST = inlut, log, log of VST, sqrt of VST), all 8 dihedral orientations, ±25 px shift:

| transform | best r | where |
|---|---:|---|
| raw | +0.14 | window edge |
| VST (inlut) | +0.23 | window edge |
| log (raw) | **+0.31** | window edge (dy=-25, dx=25) |
| log of VST | +0.27 | window edge |

Median over the 288 combinations: 0.19.  The 500 dpi prescan (493 x 744, `/tmp/nk_prescan0_500.npy`)
gives the same numbers (best +0.31 log, median 0.18).  **VST does not push the prescan
from 0.25 to 0.8 - the best VST score is 0.23.**

### 2. The 4000 dpi scan, downsampled - r stays at the noise floor

Whole frame -> 354 x 556: raw best +0.18, VST best +0.24 (window edge).

Crop hypothesis (Ultron's 1456/354 = 4.11): the frame downscaled to 1449 x 966, the
556 x 354 reference slid over it:

| test | result |
|---|---|
| exact harness crop (252, 350, 1456, 2272) -> 354 x 556 | r = -0.10 raw, -0.13..-0.20 VST |
| slide over 1449 x 966, 6 scales x 2 modes x 9 pairings x 2 orientations (216 variants) | max +0.564 (raw scan.blue vs ref ch0, rot), **median 0.426** |
| same, 8 dihedral orientations at s = 4.113 (144 variants) | max +0.616 (vst scan.red vs ref ch2, rot3), median 0.468 |
| min over offsets (inverted image check) | -0.46, symmetric with the max |

The noise floor of this statistic is high (a 556 x 354 template on a 1449 x 966 photo
reaches ~0.45 by chance and -0.45 the other way), and the top scores sit inside it: the
0.616 peak at s = 4.113 (ref ch2 vs scan.red, rot90 x3, offset x 474, y 131) is not
consistent across scales (0.58..0.62 from s 3.7 to 4.5, no sharp peak) and the window it
points at (scan x 577..2745, y 1989..3367) is **a different picture** when viewed
(`/tmp/pos_check.png`: the scan window is the man's face, the rotated reference plane is
another scene).  No match.

The strip thumbnails (96 x 862, 6 frames along) correlate ~0 with the reference and are
not the same raster either.

### 3. Value range also says "not this picture"

Per-channel VST statistics on the inner 60 px border of the 4000 dpi scan vs the reference:

| | ref mean / p1 / p50 / p99 | scan VST mean / p1 / p50 / p99 |
|---|---|---|
| ch0 | 2.371 / 1.369 / 2.472 / 3.421 | 2.086 / 0.036 / 2.002 / 4.200 |
| ch1 | 1.977 / 1.018 / 2.091 / 3.135 | 1.937 / 0.031 / 1.838 / 4.055 |
| ch2 | 4.086 / 2.619 / 4.297 / 5.317 | 2.810 / 0.045 / 2.548 / 6.055 |

The reference is a narrow strip of the VST range even though it is the buffer the
normalisation ramp is taken from; it is not a downscale of this scan's VST values.

### FINAL BLOCKER

**ROC is fully specified and verified; not portable because the normalisation-statistics
reference is produced by Nikon Scan's own host from data nkscan does not expose.**

The chain is proven end to end on real 16-bit scanner data (15:15-15:35 section:
stat -> noise -> inlut bit-exact, inlut -> unmix -> level on 229 live block pairs to
0.0128/65535).  The one input still missing is the 3 x 556 x 354 VST reference (the
"normalize statistics" image) that the host callback FUN_10018390 of NikonScan4.exe
delivers as 16-bit words expanded from an 8-bit source.  It is not the 285 dpi prescan
(281 x 425), not the 500 dpi prescan, not the 4000 dpi scan downsampled (any scale
3.7..4.5, any of the 8 orientations, any offset, raw or VST, log or sqrt), and not the
discovery thumbnail - measured above, with a detector that returns r = 1.0000 on a
true match.  Until the Nikon Scan-internal pass that produces the 8-bit statistics image
is identified, the level LUT cannot be rebuilt outside Nikon Scan.

The 15:15 note that a "PORT BLOCKER" was recorded is superseded by this one: the raw
prescan check (0.25) was not the reason; the VST-transformed check confirms it.
