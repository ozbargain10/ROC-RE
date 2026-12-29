
## 15:15-15:35 AEDT - attachdbg24: the live reference, and the chain on 229 real 16-bit block pairs

Ultron 15:15: (1) the reference. Dump the 3 x 556 x 354 reference (BLD arg)
together with what nkscan's metering blocks see for the same scan; if that
cannot be lined up, record the port blocker. (2) the 16-bit in->out proof:
~200 non-saturated blocks, raw 3x256 u16 at FUN_10016830 entry and the
16-bit output at FUN_100156a0's exit, against the live inlut/k/levellut.

### 1. Tools

* `GEM-RE/harness/attachdbg24.c/.exe` = attachdbg23 plus:
  * at BLD (FUN_10016230 entry, a1 = the reference) it dumps the
    reference 3 x 556 x 354 f32 (2,361,888 B) once -> dbg24_ref.bin/.txt;
  * at UNMIX (FUN_10016830 entry) every hit h with 400 <= h <= 91600 and
    h % 400 == 0 (slot h/400-1, NSAMP 229) it stores the 3x256 u16 in_block;
  * at LEV (FUN_100156a0 entry) the same slot arms a one-shot on the return
    address; the hole reads the 3x256 f32 out_block (the level LUT output)
    at FUN_100156a0's exit;
  * when all 229 slots are in: POST dbg24_samples.txt, dbg24_ins.bin
    (229 x 768 u16 = 351,744 B), dbg24_outs.bin (229 x 768 f32 = 703,488 B),
    restore every breakpoint byte and detach.
  The MEAS/RET/INLUT dumps of attachdbg23 are unchanged (dbg23_stat/noise/
  inlut/meas, dbg22_sum/levellut/ctx).
* `roc-re/analysis/22_blk_compare.py` = the host chain on the pairs.

### 2. The VM run (two stumbles, both recorded so they are not repeated)

* After the host-side nkscan work of 15:05-15:09 the firewire controller was
  given back with `./vm.sh firewire-vm` and the VM started, but Nikon Scan
  said **"unable to find any active devices"** and the "Enable Post
  Processing" checkbox was disabled (`en=0`).  Relaunching did not help.
  What fixed it: **restart the guest** (`shutdown /r /t 5` from Run) with the
  VM process still running - after the reboot the device document
  "Nikon SUPER COOLSCAN 4000 ED 1.10 @ IEEE1394" appeared and PP went
  0 -> 1 on the first press.  Rule: always reboot the guest after a
  firewire-host session.
* The first launch after boot (15:13) failed the same way; the second
  launch (15:14, before the reboot) also had PP disabled.  So the reboot,
  not the relaunch, is what mattered.

Run: 15:20 shot the guest (desktop), 15:23 Nikon Scan 4.0 with the
COOLSCAN document; 15:24 `clickwin4 press "Enable Post Processing"`
(0 -> 1), `tset 10 5` (ROC already 5), `tset 4 0` (GEM 3 -> 0);
15:24 attachdbg24 (pid 2344, base 02bd0000, ctx 02efb360), `fc 224 465`;
15:26 MEAS/RET/INLUT dumps, 15:26 dbg24_ref, 15:27 the 229 pairs, detach;
15:28 scan complete ("No scanning items", Image1 5959x3946);
15:29 File > Save As (cmd 57604), opendlg3 save C:\Users\dylan\Desktop\Image1.tif,
Confirm Save As -> y, Image1.tif 70,754,726 B (guest 04:30);
15:31 shutdown; qemu-nbd -r -> **roc-re/captures/rocpair/rocE.tif**
(sha256 dcdabb41528c788ac9c85f0aa7df1900c6e94164b35a710d8216d8a030217035).

Dumps copied to `roc-re/live24/` (dbg24_*, dbg23_*, dbg22_sum/levellut/ctx,
xform24.log: 229 "sample in slot", 229 "sample out slot", no gaps).

### 3. The live numbers of this scan

| item | value |
|---|---|
| ctx+0x14..0x1a | 354 556 366 568 |
| six k (at LEV) | 0.0852155089 0.0719413385 0.0696569756 0.0920829624 0.054064028 0.0857776478 |
| ramp (ctx+0x2950/0x295c) | 0.976237535 .. 5.46772575 (all 3 equal) |
| mode / gain | 6 / 1 |
| level LUT R | [0..4096]=0 [16384]=24039.9 [32768]=58625 [65535]=65535 |
| level LUT G | [0]=568.765 [4096]=11939.4 [32768]=64329.9 [65535]=65535 |
| level LUT B | [0..16384]=0 [32768]=13160.1 [65535]=65298.8 |
| reference ch0 | min 1.30596 max 3.53967 mean 2.37095 |
| reference ch1 | min 0.976238 max 3.28672 mean 1.97740 |
| reference ch2 | min 2.45374 max 5.46773 mean 4.08605 |

(Reference dumped at BLD a1=0x0d2a0020; the ramp equals the reference
min/max as before.)

### 4. (2) The 16-bit in -> out chain on 229 real blocks: MATCHES to 0.013 count

`22_blk_compare.py`: in_block -> inlut[c][v] -> unmix(k) -> level LUT
(t = clip((o-rmin)*65535/(rmax-rmin)), floor + linear interpolation) vs
out_block at FUN_100156a0's exit, as float (no rounding):

| | value |
|---|---|
| samples | 229 (hit 400..91600 step 400, block columns/rows spread over the frame) |
| saturated (any ch at 65535 or out >= 65535) | 47 |
| **non-saturated n = 182** | |
| max abs diff, all channels | **0.0128** of 65535 |
| per channel max | R 0.0101, G 0.0066, B 0.0128 |
| mean abs diff | 0.0069 |
| ALL 229 incl. saturated | max 0.0130 |

So on real scanner 16-bit inputs the whole 0x0b stage chain is reproduced
to ~1/100 of a count.  The residual is float32 rounding in the DLL's own
arithmetic (the model is float64), not a missing step.  **ROC is proven end
to end on real scanner data: inlut (FUN_100183a0) -> unmix (FUN_10016830)
-> level LUT (FUN_100156a0).**

### 5. (1) The reference vs nkscan's metering raster: NOT the same image -> port blocker

Host-side, with the scanner given to M90q (`./vm.sh firewire-host`, the
device reappears as /dev/sg0 after a few seconds):

* `nkscan list` -> Nikon LS-4000 ED /dev/sg0 (the unit is an LS-4000,
  caps optical 4000, thumbnail_dpi (97,97), framing perforation,
  hardware_metering False).
* `discover_frames()` -> 6 frames, frame 0 = (42, 0, 6001, 3946), thumbnail
  96 x 863 per 6 frames.  `meter_frame(frame0)` = 41 s, exposures
  {blue 80747, red 143105, green 100280}.
* the metering prescan raster is 4000/14 = 285 dpi -> `scan_frame(dpi=285)`
  gives **281 rows x 425 cols**; at 500 dpi **493 x 744**.  Neither is the
  reference's 556 x 354 (and 556 is taller than the whole 500 dpi frame,
  so no crop of a frame-scale scan yields it either).
* content: correlation of the reference (dbg18_ref, the 13:39 scan) with
  the 285 dpi prescan crop (metering area x 36..245, y 50..375, resized to
  354 x 556): 0.25 / 0.16 / 0.14; best over a shift search 0.36 (offset
  24,48); with the 285 dpi full frame resized: -0.02 .. 0.006; with the
  500 dpi frame resized direct/transposed: -0.12 .. 0.006; and the open
  question's older check vs a downsampled rocA: ~0.  The pixels are not
  the same scene at all (the reference is a different exposure and/or pass
  - the values are VST domain, 1.3..5.5, and do not track the image).

**PORT BLOCKER recorded: the reference cannot be obtained outside Nikon
Scan.**  The 3 x 556 x 354 VST reference is handed to the DLL by the host
(callback FUN_10018390 of NikonScan4.exe, from the scanner's statistics
image); nkscan's metering pass (meter_frame / the 285 dpi prescan) does not
produce that raster - wrong geometry (281x425 vs 556x354) and uncorrelated
content.  Until the scanner pass / exposure that produces the statistics
image is identified (or the reference is built some other way), the level
LUT cannot be rebuilt in nkfilm from its own blocks; the rest of the chain
(stat->noise->inlut, inlut->unmix->level) is proven.
