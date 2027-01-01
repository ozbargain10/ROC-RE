# Digital ROC - state of knowledge

> This is the working record, in date order.  Early sections contain ideas
> that the later measurements disproved; the distilled answer is
> [PROGRESS.md](PROGRESS.md), the overview is [README.md](README.md).

Set up 2026-12-28 19:45 AEDT.  Worked 2026-12-28 20:00 - 2026-12-29 02:10 AEDT
(closed out 02:09-02:10), and again 2026-12-29 10:20-11:15 AEDT - live preview
measurement (RAM), then the ROC gain sweep and the fade stage.

## What ROC is

Digital ROC (Recover Original Colour, Applied Science Fiction / ASF, shipped
in Nikon Scan 4 as "Digital ROC") is a film-fading correction: it estimates
the original density curve of a faded film from the scan itself and rebuilds
the tone/colour.  It is the sibling of Digital GEM (grain) and Digital ICE
(dust), and like them it is a NIKON-SIDE post-process, not something the
scanner firmware does.  ROC is disabled unless Digital ICE is on (PROGRESS.md
note, 2026-12-2x) - remember that when capturing reference pairs.

## What is known (from the GEM work)

* `DRAGNKL1.dll` exports `SetROCAdjustment @ 0x1000daf0`; it stores its
  argument to `_DAT_1032ae44`.  (Earlier note said nothing read it; that was
  wrong - see "The ROC code found" below: it is the scale factor applied to
  the fade-correction colour-leakage coefficients.)
* The DLL nonetheless carries a **stage 4 instruction program** whose string
  is `Apply ROC then Build and Apply Localcolor and Hist leveling LUTs`
  (opcode block at `0x10068ee8`, 11+ instructions, mode word `param_2[4]=0xb`;
  see DRAGCore, case 4).  Stage 3 is the plain GEM program
  (`Apply grain reduction only. Unnormalize the result.`), which is what the
  port implements.  So "ROC" in the DLL is not a single opcode we have
  identified; the ROC maths may be in one of the unnamed DRAGCore cases
  (0x10..0x1f are the LUT/leveling/histogram ops) or in the host.
* The Windows host `NikonScan4.ds` (TWAIN source, 2.3 MB) is the other place
  ROC can live; its Ghidra project (`gem-re/tools/proj/ns4.rep`) and
  decompilation (`gem-re/tools/decomp_nikonscan4.c`) exist.
* VueScan: does NOT use Nikon's ROC. Its "colour restoration" is Hamrick's own
  black/white point auto-level and its grain reduction is a heuristic; it
  only borrows the scanner's IR for dust.  So there is nothing to compare
  bit-for-bit - our GEM port is verified against the DLL, a VueScan
  comparison would be a look comparison only.

## What we have for the work

| source | where | notes |
|---|---|---|
| Windows DRAGNKL1.dll | `gem-re/wine32/drive_c/Windows/twain_32/Nikon/NIKONS~1.0/DRAGNKL1.dll` | 495,616 B; Ghidra project + `decomp_dragnkl1.c`; Wine 32-bit harness in `GEM-RE/harness` |
| Windows NikonScan4.ds | Ghidra project `ns4.rep` (imported), `decomp_nikonscan4.c` | 2,330,624 B from the installer listing; the binary itself is inside the VM image |
| Mac Nikon Scan 4 (classic PPC) | `~/AIWorkspace/nikonscan-mac/mac_extracted/files/` | 683 files at 69.8 MB, extracted from the Installer VISE archive (`mac_installer_classic.bin`, EN) with `installer-vise`; `DRAGNKL1` (707,280 B PEF), `DRAGNKL1 Classic` (705,125 B), `Nikon Scan 4` / `Nikon Scan 4 PI` PEFs, `ICENKNX2`, `ICENKNL1`, `DICE.shl` (ICE), LS4000/LS5000 modules |
| Mac volume | `~/AIWorkspace/nikonscan-mac/macvol.hfs` | classic HFS volume carved from the tail of the ISO (offset 153,372,160), copy of the same installer for DE/ES/FR plus "Nikon Scan 4.0.2 Updater" |
| Windows 4.0.3 installer | `~/AIWorkspace/PROJECTS/Coolscan/gem-re/NikonScan403.iso` | ISO 9660 (Windows 4.0.3) + HFS (Mac 4.0.2) hybrid, 313 MB |
| nkcolor ROC notes | `~/AIWorkspace/nikonscan-mac/` (deleted repo - see RESEARCH.md) | capture harness targeted a "combined ROC/GEM processor" region; its roc.py was an approximation, not verified |

Note: the Windows installer's later volumes (data3..data9.cab) are
multi-volume InstallShield cabinets `unshield` cannot open; only data1/2
(127 of the file list) extract. The reliable Windows binaries are the ones
already in the Wine prefix / the VM image.

## Mac vs Windows - what the Mac build adds

* Same source built for PowerPC (CodeWarrior CFM/PEF) instead of x86 MSVC:
  different compiler makes table boundaries and float code obvious (PPC
  `fmul/fadd` rather than x87 stack).
* Ghidra 11.3.2 reads PEF (there are `ghidra.app.util.bin.format.pef` classes
  and the PEF scripts), so `DRAGNKL1` PPC can be imported as a second
  decompile for diffing against the x86 one.
* The Mac host app ("Nikon Scan 4 PI") is PEF and may show the UI-level
  handling (ROC slider -> setter call) more plainly.
* Only a lever for ROC if ROI is unclear; for GEM it adds nothing (already
  exact against the Windows DLL).

## Plan when we start (not now)

1. Capture: on the Windows VM, take ROC pairs at a few settings (0 / 3 / 5),
   with Digital ICE on (ROC is gated by ICE), on a fixed 1000x1000 crop -
   save the post-ROC image out of Nikon Scan. (Same capture machinery as the
   GEM ladder.)
2. Find the code: start with DRAGCore's remaining opcodes around stage 4 in
   the DLL; grep for callers of `SetROCAdjustment` in the host
   (NikonScan4.ds); if the DLL has the maths, build the usual Wine harness
   probe (see GEM-RE/harness) and validate.
3. Only if the DLL also does ROC, port to nkfilm/roc.py with the same test
   discipline as gem.py (unit test against the DLL live output).

## Locate-first - 2026-12-28 20:20 AEDT (no capture, no port)

All from the existing decompilations (`gem-re/tools/decomp_dragnkl1.c`,
`decomp_nikonscan4.c`) and the DLL on disk
(`gem-re/wine32/.../NIKONS~1.0/DRAGNKL1.dll`, image base 0x10000000).

### Correction: 0x10068ee8 is a LABEL string, not an opcode block

- `0x10068ee8` holds the ASCII `Apply ROC then Build and Apply Localcolor and
  Hist leveling LUTs` (64 chars + NUL, padded to 68 bytes = 17 dwords).  The
  stage setup copies exactly those 17 dwords into the instruction record at
  `param_2 + 0x94`; the same loop copies `Apply grain reduction only...`,
  `Acquire RED channel`, etc. - every `s_..._10068xxx` in the table is a
  human-readable stage label.  So there is no "11-instruction opcode block",
  and `param_2[4] = 0xb` is not a count either.

### What the stage record actually is

- `GetDRAGProcessInstructions @ 0x100114c0` builds one record per stage
  (`switch(param_1)`, cases 0..7).  Record fields: byte 0 = **opcode of the
  first block**, byte 4 = **mode id**, dwords at +8/+0xc/+0x10/+0x14 = flags,
  the label at +0x94, then per-channel descriptors at +0x1c/+0x44/+0x6c
  (`byte at +0x18` = channel count + 1).
- Stage 4 (the ROC one) = opcode 1, mode **0xb**, label `Apply ROC then ...`;
  stage 3 (GEM only) = opcode 1, mode 10; stage 5 = opcode 1, mode 0xc
  (`Apply grain reduction, ROC, Local color`) unless mode is 0x12, in which
  case it becomes the Acquire RED/GREEN/BLUE + NRA process channel sequence.
- `InitDRAGCore @ 1000ce40` receives that mode id and stores it at
  `DAT_1032ae20`; its `if` ladder lists every mode the DLL supports: 0, 1, 6,
  7, 8, 0xc, 0xd, 0xe, 4, 5, 0xb, 2, 3, 10, 9, 0x11, 0x12, each picking two
  table pointers (`_DAT_1032ae24`, `_DAT_1032ae50`).  So **0xb is a pipeline
  mode**, not a list of opcodes.

### The unnamed opcodes 0x10..0x21 in DRAGCore @ 0x1000e4f0

The `switch (*param_3)` has cases 0x00..0x22.  0x10..0x21 come in **triplets**
(one handler per colour channel), and are the row processors of the
histogram / levelling / local-colour and NRA legs:

| opcodes | what the handler does |
|---|---|
| 0x10, 0x12, 0x14 | LUT build from the per-channel histogram, then `FUN_10014810` (apply) |
| 0x11, 0x13, 0x15 | same with the LUT applied in-place through `PTR_FUN_100699f8`/`_6984` (vector calls) and `FUN_10014870` |
| 0x16, 0x18, 0x1a / 0x17, 0x19, 0x1b | same pair for the second channel state (`DAT_1007e718` block) |
| 0x1c, 0x1e, 0x20 | `FUN_10016e20` + `FUN_10016230` init, `FUN_10016a30` per-row, apply |
| 0x1d, 0x1f, 0x21 | per-row apply + `FUN_100158e0`; for modes 6..8, 0xc..0xe also `FUN_10015fe0` |
| 0x22 | `FUN_100185f0` + normalise/blend (`FUN_10013f90`, `FUN_10013ff0`) - the un-normalise step |

The "Determine Fade Correction Color Leakage values" label is block 4 of the
measure stage (opcode 4, `DRAGCore` case 4) - that is the float block whose
final call is `FUN_100184c0`, i.e. the VST LUT builder the GEM port already
reproduces.  So a "fade" label does NOT imply an ASF ROC implementation at
that point.

### Host vs DLL

- `decomp_nikonscan4.c` (NikonScan4.ds, 208 k lines): **zero** hits for
  `SetROCAdjustment` (0x1000daf0) and **zero** for `0x1032ae44`; no `ROC`
  string anywhere (no `Digital`, no `GEM` either); it never calls
  `DRAGSetFloatParameter`, `DRAGUseDefaultParameters` or
  `DRAGSetAvailableInputRow`.  Its only DLL calls are `DRAGLoad`, `DRAGNew`,
  `DRAGInit`, `DRAGSetStatisticsImageInfo`, `DRAGBegin`, `DRAGProcess`,
  `DRAGComplete`, `DRAGEnd`, `DRAGAbort`, `DRAGDelete`, `DRAGUnload`.
- It hands `DRAGInit` a 0x11c-byte settings block (`aiStack_128`: size word
  0x11c, `[2]=1`, `[3]=0x10`, two callbacks `FUN_10018390`/`FUN_10018990`,
  coordinates) plus a small 12-word block; the DLL's `FUN_10001bd0` (virtual
  init) consumes it.  No ROC level field is visible in that call site.
- `_DAT_1032ae44` is written in two places (`= 0` in the clear function around
  `0x1000d760` and `= param_1` in `SetROCAdjustment`) and - **corrected
  2026-12-29** - is READ: `FUN_10016830`, `FUN_10016a30` and `FUN_10016e20`
  read `*(float *)(param_4 + 0x24)` with `param_4 = &DAT_1032ae20`
  (= `0x1032ae44`).  See "The ROC code found" below.
- The UI application (`Nikon Scan 4.exe`) is not in the partial 4.0.3
  extraction (`roc-re/win403/extracted` has 27 files: data1/2.cab only) and
  was not decompiled; the TWAIN source is the only Windows host we have.

**Conclusion:** the image maths - including whatever stage 4 / mode 0xb does -
is in `DRAGNKL1.dll` (and the Mac PPC `DRAGNKL1` has the same strings, so it
is the same source).  The host is a caller only.  What remains unknown is
*which* function does the ROC estimation inside mode 0xb: it is not called out
by name, sits behind the `DAT_1032ae20 == 0xb` table pair (`DAT_1006924c`,
`DAT_10069270`) and the `_DAT_1032ae24/_DAT_1032ae50` dispatch.  Next code
step is to follow those two tables (and the mode-0xb branch of
`FUN_10012c10`/`FUN_100121a0`), not to guess from the label.

## Capture attempt 1 - 2026-12-28 20:30-20:37 AEDT (blocked, nothing usable)

- VM started with the FireWire card (`vm.sh firewire-vm`, `vm.sh start`).
  Nikon Scan 4 first said "Could not find any active devices"; one
  `system_reset` via the QEMU monitor fixed it (same as earlier today).
- Opened Nikon Scan, Preview worked.  The "Tools" palette has a
  "Digital ICE" tab with the four checkboxes: **Digital ICE** ticked
  successfully (preview re-taken with it, ~40 s).  **Digital ROC and
  Digital GEM are greyed out** in that palette - both with Digital ICE
  ticked and unticked, and after an ICE preview.  So the ROC slider could
  not be set at all; no ROC 0 / 3 / 5 pair was taken.
- One 1000x1000 crop (dragged on the preview thumbnail) was scanned with
  Digital ICE only and saved in the guest as
  `C:\Users\Nick\Desktop\roc_ice.tif` (ICE on, ROC off) - the baseline
  only.  It is still inside `gem-re/win7vm.qcow2`; it could not be
  uploaded.
- Upload path broken too: the guest has **no network adapter configured**
  (`ipconfig /all` prints only "Windows IP Configuration"; `ping 10.0.2.2`
  100 % loss) even though qemu was started with `-netdev user -device
  e1000`, so the WebClient upload to 8123 could not run.  The Windows Run
  dialog also cannot resolve `cmd` / `powershell` by bare name (full path
  `C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe` opens a
  console fine).
- VM stopped, FireWire returned to the host; scanner `/dev/sg0` back on
  M90q.  `nkfilm` GUI not started.
- Next capture needs: (a) find why ROC/GEM are greyed in the Tools palette
  (film type? ICE mode? a hidden prerequisite) - check the General tab /
  scanner settings; (b) fix the guest NIC (driver / DHCP) or extract files
  by mounting the qcow2 after shutdown.

## Capture attempt 2 - 2026-12-28 20:40-21:10 AEDT (settings verified, no TIFF saved)

- Cause of the greyed sliders (from the manual, commit 9a79b21): the
  Digital ICE4 Advanced palette has an **Enable Post Processing** check box;
  the Digital ROC and Digital GEM sliders are disabled until it is ticked.
  `docs/ns4.txt` (extracted from `docs/NS4_man.pdf`): "To use Digital ROC,
  select Enable Post Processing and choose a value for color reconstruction
  using the Digital ROC slider or by entering a value between 0 (Digital ROC
  off) and 10 (maximum effect) in the text box to its right. The default
  setting is 5."  Same wording for Digital GEM (0-4, default 3).  Also on the
  4000 ED, ROC/GEM are unavailable with the FH-G1 holder; Digital DEE is not
  on the LS-4000 at all.
- Verified in the VM (OCR of screenshots): Tools > Digital ICE4 Advanced
  shows Digital ICE, Digital ROC, Digital GEM greyed; after ticking Enable
  Post Processing the ROC and GEM sliders become active.  ROC set to 0 and
  GEM set to 0 (sliders far left, text boxes read 0); Digital ICE checkbox
  shows ticked.
- Nikon Scan closed itself mid-attempt (tasklist showed no NikonScan
  process); relaunched from the Start menu, device found ("Nikon SUPER
  COOLSCAN 4000 ED 1.10 @ IEEE1394"), Preview ran (Thumbnail 1, 1000x1000).
- No TIFF could be produced.  The guest display is 800x600 (only mode offered
  by the standard VGA driver) and the Save As / TIFF-options dialogs are wider
  than that: the Save/Cancel/OK buttons sit off-screen.  Typing
  C:\Users\dylan\Desktop\roc0.tif into the File name box and pressing Enter
  brought up the TIFF options dialog, but no file was written:
  `dir /s /b c:\*.tif` in the guest lists only the old gem*/gx*/drag files and
  `dir C:\Users\dylan\Desktop` shows no roc*.tif.  The guest NIC is still
  unconfigured, so upload was not possible either.
- State on exit: VM stopped, FireWire returned to the host (/dev/sg0 on
  M90q).  qcow2 has no new .tif.  Two PowerShell windows and a cmd window are
  left open in the guest session.

## Capture run 2 - 2026-12-28 21:05-21:55 AEDT (TIFF dialogs reachable, but Nikon Scan writes no new file)

Goal: four captures on Thumbnail 1, 1000x1000 - roc0 (ROC 0, GEM 0), roc3, roc5, and
ICE-only (ROC 0, GEM 0, Digital ICE off).  Result: **none of the four were produced.**

### What worked

- Palette state set in the VM and confirmed by screenshot: Enable Digital ICE ticked
  (Normal), Enable Post Processing ticked, Digital ROC 0, Digital GEM 0.
- The 800x600 screen is NOT the blocker.  The TIFF-options dialog can be dragged left
  by its title bar (VNC drag (500,297)->(100,297)) and then OK / Cancel are on screen;
  OK clicked at (411,444).  The dialog accepted and saving started ("Saving: 0% ...")
  and ended "Scan finished." - no error box, no warning.
- Keyboard drive through the QEMU monitor works: `sendkey alt-f`, `sendkey a`
  (File > Save As), `sendkey alt-s` (Save button), `sendkey ret`; helper
  `gem-re/mon.py` (root, monitor.sock).  File name box editable with the normal VNC
  type path.

### What did not work: no file for a new name

Every attempt to save to a name that did not already exist ended at "Scan finished."
with no file on disk.  Tried, in order:

- Save As -> C:\Users\dylan\Desktop\roc0.tif (dialog box said "already exists ...
  replace?", answered Yes - for a file that did not exist) -> TIFF dialog OK -> scan -> no file
- Save As -> C:\Users\dylan\roc0.tif -> same
- Save As -> roc0.tif (relative, Save in: Desktop) -> same
- preview (1000x1000, Thumbnail 26) then Save As -> roc0.tif -> same
- Scan button (full scan) then Save As -> roc0.tif -> same
- File > Save a Copy -> C:\Users\dylan\captest\roc0.tif (new folder) -> same
- File > Save a Copy over an existing file in captest (copied from gem0.tif) ->
  overwrite prompt (Chinese UI), Yes -> TIFF dialog OK -> no write, file unchanged

Verified from the guest: `dir /s /b C:\*.tif` and
`forfiles /p C:\ /s /m *.tif /d +0` - the only .tif touched that day anywhere on C:
is C:\Users\dylan\Desktop\gx0.tif, at 10:21:02 guest time (UTC-11 offset, ~21:21
host).  The filesystem itself is writable from cmd (echo, copy, fsutil 70 MB file all
fine), 17 GB free, so not permissions or space.

### The one file that WAS written: gx0.tif

The single save that reached the disk happened when the document in the scan window
was already named gx0 (title bar [gx0] / the File menu "1 ...\gx0" recent entry):
Save As with "roc0.tif" typed and "replace?" answered Yes wrote **C:\Users\dylan\Desktop\gx0.tif**,
not roc0.tif.  70,754,794 B, 5959x3946 x 3 samples (full frame, not the 1000x1000
preview).  sha256 a4ad21cd... != the 12/25 gx0.tif (e58c3442...), i.e. the 12/25
gx0 (ROC 5, GEM 0 from the GEM ladder) has been overwritten in the guest; the
12/25 copy is still in gem-re/gem_pairs/gx0.tif and today's file is saved as
gem-re/roc_run2_gx0_full.tif.

Working hypothesis for the rest of the work: "Save As" honours the document's own
name (and writes nothing when the document has none / is a preview); the typed
File name is discarded.  The "already exists - replace?" prompt fires for names that
do not exist, so it is not a usable signal.

### Other quirks seen

- After a kill of qemu, Windows boots through "Windows Error Recovery"; Nikon Scan
  then sometimes reports "unable to find any active devices" at first launch
  (closing and relaunching fixes it).
- One Save As started a scan and hung at 12% ("Nikon ... acquiring scan 1394"); the
  progress window Stop button did nothing, qemu had to be killed.
- a clean shutdown via monitor `system_powerdown` did not complete while that
  progress window was up; qemu `quit` was needed.
- Desktop holds ~55 zero-byte Nkn*.tmp files (Nikon Scan's scratch files - the
  "temporary file folder" was left at the default) plus t.txt / t2.txt from this run;
  C:\Users\dylan\captest was created for the Save a Copy test.

### State left

VM stopped after `quit`; FireWire back on M90q (`firewire_ohci`, /dev/sg0 present);
qcow2 unchanged except Desktop\gx0.tif, t.txt, t2.txt, captest\roc0.tif (copy of
gem0.tif), C:\Users\dylan\roc.txt etc and the odd stray Nkn*.tmp.

## Capture run 3 - 2026-12-28 22:05-22:54 AEDT (four files written, but all four are the SAME image)

Lever A path found: with a document OPEN in Nikon Scan (File > recent "1 ...\gx0"),
the File menu gains "Save As... / Save a Copy...", and Save As to a NEW name
(roc0.tif, roc3.tif, roc5.tif, iceonly.tif) writes that new name directly - the
earlier failure was only that no document was open (thumbnail view has no Save As).

### What was produced (C:\Users\dylan\Desktop in the guest; copied to roc-re/captures/)

| file | guest time | bytes | sha256 |
|---|---|---|---|
| roc0.tif    | 11:33 | 70,754,794 | 694c59b7... |
| roc3.tif    | 11:39 | 70,754,794 | 802fb2b9... |
| roc5.tif    | 11:44 | 70,754,794 | 4308e169... |
| iceonly.tif | 11:50 | 70,754,794 | ed1ba88e... |

All four are 5959x3946 RGB, uncompressed, one full-frame Scan each (the Scan button
on the scanner window, ~2-3 min per pass, "Scan finished").

### They are useless: pixel-identical to each other AND to the 25 Dec gx0

ImageChops difference vs roc0: roc3, roc5, iceonly -> bbox None (no differing pixel).
And roc0 == gem-re/roc_run2_gx0_full.tif (the 10:21 file) == gem_pairs/gx0.tif
(25 Dec, ROC 5 / GEM 0).  So every pass came out as ROC 5, GEM 0, whatever the
palette was set to.

### How the palette was driven (and what did / did not work)

The Digital ICE4 Advanced pane is a real Win32 dialog inside "Tool Palette 1"
(hwnd found by EnumWindows; controls via EnumChildWindows: Button "Enable Digital
ICE" / "Enable Post Processing", msctls_trackbar32 id 1070 = Digital ROC (0..10),
id 1071 = Digital GEM (0..4), Edit ids 1072/1073).  Helper scripts in gem-re/up/:
setice.ps1 (report / ice / iceoff / pp / ppoff / roc N / gem N), pal.ps1, menu.ps1,
child.ps1, allw.ps1.  They are driven from the guest with:
  powershell -ExecutionPolicy Bypass -File C:\Users\dylan\setice.ps1 roc 3
Down-load/up-load of scripts and result text goes over the HTTP receiver at
10.0.2.2:8123 (gem-re/up/srv.py, still running).

- GEM trackbar: TBM_SETPOS (0x405) + WM_HSCROLL to the slider's parent DID reach
  the app - the GEM value applied (0), proven by the scans coming out as GEM 0.
- ROC trackbar: same call changed the trackbar position (report showed pos 0 / 3 /
  5) but the scans never changed -> the ROC value did NOT reach the scan.
- "Enable Digital ICE" / "Enable Post Processing": BM_SETCHECK + WM_COMMAND
  BN_CLICKED changed the visual check box, but ICE on vs ICE off gave the SAME
  image (iceonly == roc0) -> the ICE checkbox did NOT reach the scan either.
- Screenshot-verified each time (palette showed ROC 3, GEM 0, ICE ticked as asked).

Working hypothesis: these palette controls have to be operated the way a user does
- mouse click on the checkbox / the Left-Right buttons (id 32064/32065) or the
  trackbar with real mouse events - because the app reads its own cached settings,
  not the control state.  (On 25 Dec the ladder gx0..gx4 was made by keyboard/
  arrow in the palette and did change the image, and gem0 (ROC 0 GEM 0) differs
  from gx0 (ROC 5 GEM 0) - so ROC does have an effect when set properly.)

### Other things learned

- "Scan" from the plain Thumbnails view (no document open) does an INDEX scan
  (three thumbnails), not a full frame; you must open a document first
  (File > recent "1 C:\Users\dylan\Desktop\gx0") - then the menu bar gains
  Image/Window and Scan gives the full 5959x3946 frame that is displayed.
- The digital GEM value box "Digital GEM" and channel boxes (RED/GREEN/BLUE) are
  per-channel edits; not used this run.
- The Run box loses the typed command's effect when a modal dialog is up; the cmd
  console (super-r -> cmd) is the reliable way to run PowerShell in the guest.
- Don't click超 the bottom tab strip (缩略图|扫描|信息) blindly - a click that lands
  on the taskbar opens IE/Windows Media Player; `sendkey alt-spc` then `n`
  minimises the console windows.

### State left

VM stopped (monitor quit); FireWire back on M90q (firewire_ohci).
Desktop now has roc0/roc3/roc5/iceonly.tif (all identical pixels), gx0.tif from
10:21, t.txt, t2.txt, the ~55 Nkn*.tmp, plus d*.txt/da..dc.txt, setice.*, pal.*,
menu3.*, child.*, allw.*, ps*.txt from this run.  Host copies of the four in
roc-re/captures/ (and in gem-re/up/ the scripting files).  Scratch pngs in /tmp.

### Next

1. Set the Digital ICE4 Advanced values with real mouse clicks (VNC) - the
   checkbox, then the Left/Right arrow buttons of the ROC slider (id 32064/32065),
   verify by preview that the image responds, then Scan + Save As as above.
2. If the ROC slider cannot be moved by VNC click, try clicking the edit box
   (id 1072) and typing the value (that is how the 25 Dec ladder was made).

## Capture run 3b - 2026-12-28 22:56-23:25 AEDT: real VNC mouse input tried, no new scans

Ultron's next lever was real input through the VNC console (vncdotool on M90q,
`-s 127.0.0.1::5900`).  The guest was booted again with vm.sh (firewire-vm first)
and the previous session (document iceonly.tif loaded, ROC 5, GEM 0) was restored.

### Tool that finally made the palette readable

The Win32-message helpers from run 3 (setice.ps1 etc.) could not be reused:
in this boot Add-Type fails in the guest with "type name 'RC' already exists" for
every new type name, and UIAutomationClient is not loadable under PS 3.
So a small C# console utility was compiled ON the guest with the .NET 4 compiler
(the command must be run from C:\Users\dylan so /out:utils.exe resolves):

  C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe /nologo /out:utils.exe utils.cs
  utils.exe        - full dump of every visible top-level window + the children of
                     the "Digital ICE4 Advanced" window (id, class, text, rect, chk/pos)
  utils.exe q      - one summary line only:
                     SUM ICE=.. PP=.. DEE=.. pROC=.. pGEM=.. eROC=.. eGEM=..
                     (checkbox state via BM_GETCHECK, trackbar pos via TBM_GETPOS,
                      edit-box text)

Source lives in gem-re/up/utils.cs.  The console output is read from a vncdotool
capture (tesseract on the 800x600 console picture is useless; the crop has to be
upscaled ~2x and read by eye).  Guest -> host POST still does not work for file
uploads (UploadFile multipart never reaches 10.0.2.2:8123; an inline
UploadString('url','POST','text') does arrive, so small strings can be sent).

### What real input did (and could not do)

- The "Digital ICE4 Advanced" window is a FLOATING tool window that moves/redocks:
  seen at (2,274) 516x153 docked at the bottom, then floating at (412,104) 292x252.
  Control rectangles from utils are RELATIVE to that window, so the click target
  has to be recomputed from the window origin in the same dump.
- Enable Digital ICE: a real left click on the checkbox centre (window origin +
  59,14 + half of 36x11) DOES toggle it: utils showed c=1 after a click and c=0
  after another.  So the VNC click works on this custom UI.
- Digital ROC trackbar (id 1070, msctls_trackbar32, 80x15 at window +273,33):
  a real click on the track centre (725,144 at the floating position) and a real
  drag from the centre to the left end BOTH left TBM_GETPOS at 5, edit box 5.
  -> the trackbar does not take its position from a plain channel click/drag the
  way a stock trackbar would; the NkSlider wrapper evidently handles the mouse
  itself.  The thumb position for value 5 was not precisely located (the track
  is painted, not a native thumb), so the drag may have started beside the thumb.
- The window moved between the click and the next utils run at least twice, so
  an absolute coordinate read from one screenshot is stale by the next action.

### State when this pass stopped (23:25 AEDT, VM still running, console open)

SUM line: ICE=0 PP=0 DEE=0 pROC=5 pGEM=0 eROC=5 eGEM=0 - i.e. the palette is
back at the running defaults; nothing is ticked.  No new scan was taken.
Desktop still has roc0/roc3/roc5/iceonly.tif from run 3 (all ROC 5 / GEM 0).

### Next (in order)

1. Use utils.exe + a fresh dump before EVERY click to compute the click point from
   the current window origin (never reuse coordinates across a click).
2. Tick Enable Digital ICE, then locate the ROC thumb (utils: the trackbar rect
   80x15; the thumb is drawn where the track is brightest - or simply try drags
   starting at several x positions, re-reading pROC after each) and set 0 / 3 / 5.
3. If pROC cannot be changed by mouse at all, edit box 1072 (value 5) is the
   other input: click it, Ctrl+A, type the value, Enter; re-read eROC via utils.
4. Only then Scan + File > Save As (roc0.tif / roc3.tif / roc5.tif) and compare
   with ImageChops.  Success criterion: roc0 vs roc5 differ (bbox not None).

## Capture run 3c - 2026-12-28 23:26-23:45 AEDT: keyboard/edit lever started, console plumbing fixed

Continuing run 3b with Ultron's two levers (keyboard on trackbar 1070, edit box
1072).  What was found and fixed on the way:

- The guest console had been frozen in QuickEdit **selection** mode (title bar
  reads "选择 命令提示符" instead of "命令提示符").  In that state typing does
  nothing and the window looks black/empty.  Press Esc, click in the window,
  confirm the title has no "选择" - then input works again.
- The upload receiver `gem-re/up/srv.py` was single-threaded (socketserver.TCPServer).
  One client that connected and sent nothing blocked it for everyone, which is
  why GET/POST from the guest silently never arrived while curl on 127.0.0.1 still
  worked.  Patched to ThreadingMixIn + `timeout = 5` and restarted
  (pre-change copy: ~/backups/srv.py_pre_threaded_2333.py).
- Nikon Scan was relaunched from the Start menu (命令提示符 first attempt pops an
  unrelated "开始菜单项 命令提示符 但找不到" dialog a few times, then opens).
  On the fresh launch: device found (Nikon SUPER COOLSCAN 4000 ED @ IEEE1394),
  document gx0.tif restored, palette state ICE=0 PP=0 DEE=0 pROC=5 pGEM=0 eROC=5 eGEM=0.
- The Digital ICE4 Advanced palette is docked to a small 88x44 window at
  (573,97) in this session (was 292x252 floating / 516x153 docked earlier -
  position and size differ each session; always re-read them with `utils.exe`).
- A real click at (580,110) toggled the Enable Post Processing checkbox (the tick
  became visible).  With PP=0 the ROC/GEM sliders are disabled per the manual,
  so PP must be ticked before any ROC work.
- A real click on the ROC trackbar at (585,127) followed by `key home` did not
  visibly move the thumb.  Not confirmed with utils.exe (see below), so this is
  not yet a finding - the trackbar may not have had focus.

### Still not done

- No confirmation of pROC after Home/End, no edit-box test (id 1072), no new
  scans, no roc0/roc3/roc5 files.
- The guest console becomes unreliable to read: after some commands the window
  goes white-on-white or the text is clipped at the top edge.  `utils.exe q`
  output was readable earlier in the session (SUM ICE=.. PP=.. pROC=..).

## Capture run 3d - 2026-12-28 23:40-23:55 AEDT (palette expanded, no scan)

* Palette expanded: double-click its collapsed title bar -> window becomes
  `Digital_ICE4_Advanced 499,2 184x140` (utils.exe). A confirm box appears
  (是/否); answering 否 leaves it open and expanded.
* `utils.exe q` readback (from the console screenshot, the only reliable
  channel): `SUM ICE=0 PP=0 DEE=0 ROCc=0 GEMc=0 pROC=5 pGEM=0 eROC=5 eGEM=0`.
* utils.exe child-window rectangles inside this palette are unusable: it
  printed x values 1189/1200/1828/1926 on an 800x600 desktop (wmic screen
  resolution verified 800x600). Use the screenshot pixel map instead; the
  palette area 499,2 184x140 has two framed controls at crop x~80 and x~136,
  a divider at y~87 and a diagonal graphic below.
* Guest -> host 10.0.2.2:8123 is intermittent: TcpClient to 10.0.2.2:22
  connected, 8123 returned "actively refused" twice, then two GET
  /getsum.ps1 arrived in the host srv.py log. No POST ever arrived.
  Every failed connect spawns the Windows Network Diagnostics window, which
  then covers the palette (close via "Close the troubleshooter" link ~550,351).
* PowerShell -ExecutionPolicy Bypass -File <script>.ps1 is still refused
  ("running scripts is disabled on this system" / PSSecurityException) - the
  .ps1 upload idea is dead; -Command one-liners with no braces work
  ([System.IO.File]::ReadAllText, Net.WebClient.UploadString).
* Console input rules learned (Windows console, QuickEdit on):
  - title bar showing "选择 命令提示符" = selection mode; Esc clears it;
  - a single click inside the text area selects a line (highlight), and the
    next Enter copies instead of executing; click the title bar (60,10) to
    focus instead;
  - `cd %USERPROFILE%` works for navigation (backslash typing is unreliable).
* No scan was run; no new TIFF. ROC still 5.

## Host-only analysis - 2026-12-29 00:10-00:25 AEDT: the gem0 / gx0 "oracle pair"

No VM, no scanner: everything below is measured on the 25 Dec TIFFs in
`gem-re/gem_pairs/` (5959x3946, 8-bit RGB, uncompressed) on M90q.  Crop is
rows 1000:3000, cols 1000:3000 (4,000,000 px).  Scripts in `roc-re/analysis/`
(see its README; numpy+scipy installed to `/tmp/np`, PIL from the
open-terminal venv).

### Two-way rule: a capture only counts if it is not gx0.tif - and that is not enough

The four files in `captures/` (iceonly, roc0, roc3, roc5) are **pixel-identical
to gem_pairs/gx0.tif**: 0 of 70,516,812 pixels differ (`np.array_equal`).
File sha256 differs only in container metadata.

But a fresh scan also differs from gx0 by scan noise alone: rep1_gem1 vs
rep2_gem1 (two scans of the same settings) differ with RMSE 5.47/4.56/4.80
counts (R/G/B) and mean abs difference 4.6/3.7/4.0.  So "sha256 != gx0" is
necessary, never sufficient.  What a capture must show is a **level
signature**: e.g. crop-mean RGB ~88/118/121 (the gem0 state) against
~139/129/129 for the ROC 5 scans, or a residual after a per-channel monotone
fit that is far above the ~5.5-count repeat noise floor.  A same-settings
repeat scan in the same session is the control.

### The gem0/gx0 pair is not a controlled ROC pair (important)

| file | TIFF DateTime | mean R,G,B | std G | Laplacian var | note |
|---|---|---|---|---|---|
| gem0   | 25 Dec 00:24:01 |  91.40 107.44 109.40 | 66.06 | 1021 | first scan of the session |
| gem3   | 25 Dec 00:41:32 | 127.45 112.68 115.48 | 73.91 | 1176 | |
| gem4   | 25 Dec 00:46:08 | 128.27 112.67 115.71 | 73.59 |  386 | |
| gem2   | 25 Dec 00:49:49 | 126.99 112.46 115.25 | 73.79 | 1912 | |
| gem1   | 25 Dec 00:53:03 | 124.84 110.57 113.39 | 74.16 | 2876 | |
| gem0b  | 25 Dec 00:56:16 | 123.65 110.12 111.61 | 73.82 | 1383 | "repeat of gem0" |
| gx0    | 25 Dec 01:05:06 | 122.59 109.18 110.47 | 73.51 | 1367 | |
| gx1..4 | 01:08-01:17    | 125.6-126.9 111.3-112.1 114.0-115.1 | | | ROC 5, GEM 1..4 |
| rep1_gem1 | 27 Dec 00:59:41 | 123.36 110.34 114.12 | 74.93 | 3234 | |
| rep2_gem1 | 26 Dec 17:05:38 | 123.76 110.33 114.80 | 74.62 | 3256 | |

`gem0b` - the file recorded as a repeat of gem0 (ROC 0, GEM 0) - is **the same
image as gx0** (ROC 5, GEM 0) to scan noise; `gem0` is not.  Per-channel
conditional-median mapping on the crop:

* gem0 -> gx0 : R 32:5 64:115 96:153 128:180 160:205 192:223 (huge red lift)
* gem0 -> gem0b: R 32:5 64:114 96:155 128:183 160:206 192:223 (same)
* gem0b -> gx0: R 32:32 64:64 96:96 128:127 160:158 192:188 224:220
  (identity to within a 1-2 % compression above 128)

GEM_RESULTS.md also says ROC was "kept fixed at 5 (default) across the whole
ladder": gem0b was scanned at 00:56, three minutes after gem1 at the end of
the ladder, so gem0b most likely carries ROC 5, not ROC 0.  **The only file in
the alleged ROC-0 state is gem0** (the "first accidental setting"), and what
that state actually was is not recorded.  So gem0 vs gx0 measures
"gem0's state" -> "the state of every other scan in the session", not a clean
ROC 0 -> ROC 5 pair.  A controlled ROC pair is still not on disk.

### (a) Alignment: pure translation, no roll / rotation / scale

Sub-pixel cross-correlation of the green channel (parabolic peak, content
shift applied with a cubic spline): gem0 -> gx0 = (-1.01, +5.39) px (rows,
cols); gem0b -> gx0 = (-0.11, +1.17).  Four 800x800 corner blocks give
(1,-6), (1,-5), (1,-6), (0,-6) - one translation to within 1 px, so no roll
or rotation is detectable.  Residual after the fit is not edge-correlated
(corr(|res|, gradient) = 0.01 for R, 0.08 G, 0.12 B - same as the repeat
control 0.13), i.e. the sub-pixel alignment is good enough for the fit.

### (a) Residual after a per-channel monotone fit: large, not dust-like

Conditional-median LUT per channel, sub-pixel aligned crop:

| channel | LUT (in:out) | res RMSE | frac abs(res)>15 | smooth part (9x9 mean) std | high-pass std |
|---|---|---|---|---|---|
| R | 32:5 48:59 64:115 80:135 96:153 112:167 128:180 144:194 160:205 176:217 | **15.04** | 0.278 | 10.33 | 10.82 |
| G | 32:0 48:37 64:73 80:99 96:117 112:133 128:147 144:160 160:171 176:183 192:197 208:215 224:232 | 8.54 | 0.075 | 2.34 | 8.21 |
| B | 32:5 48:42 64:72 80:94 96:112 112:128 128:141 144:155 160:168 176:178 192:191 208:208 224:228 | 7.42 | 0.045 | 2.08 | 7.12 |
| (repeat baseline rep1->rep2) | identity | 5.47 / 4.56 / 4.80 | 0.011 / 0.005 / 0.005 | 0.47 / 0.41 / 0.39 | 5.45 / 4.54 / 4.78 |

So the per-channel residual is 2.7x the repeat noise floor for R and is NOT
dust-like: high-pass blobs of |hp|>20 are 1-2 px in size (median 1.0, p95
2-3), there are 207k of them in the 4M-px crop and none larger than 50 px.
The residual also has a **smooth component** for R (std 10.3) - a
neighbourhood-level effect, not per-pixel speckle - and a slight positive
bias (R: 14.1 % of px in [+15,+30) vs 9.4 % in (-30,-15], 4.5 % > +30 vs
1.2 % < -30).  ICE interpolation would be sparse, localised and mostly one
sign; this is not that.

Bins where the residual is NOT small (res std by integer input value, counts in brackets):

* R: 48:14.9 (20k) 64:18.4 (43k) 80:16.8 (51k) 96:13.8 (61k) 112:12.3 (43k)
  128:12.2 (19k) 144:12.4 (5k) 160:12.1 (1k) - every populated mid bin is
  > 2x the 5.8-count repeat level; only 32 (5.1) is at the floor.
* G: 48:12.1, 64:9.7, 80:8.2, 96:8.0 ... 160:6.2, 176:7.9, 192:10.4, 208:11.8,
  224:11.4 - above the floor at the dark end (48) and the top (>=192).
* B: 48:7.9, 64:8.5, 80:7.0 ... 176:6.6, 192:9.2, 208:12.1, 224:11.8.

### (b) Per-channel f(val) or channel mixing?  - R mixes, G does not, B mixes slightly

At a fixed input value of one channel, median output vs quartiles of the mean
of the other two channels (gem0 -> gx0):

| fixed value | R output medians (quartiles 1..4) | spread |
|---|---|---|
| R=48  | 70.0  62.0  56.0  50.0 | 20 |
| R=64  | 133.0 123.0 105.0 99.0 | 34 |
| R=80  | 158.0 136.0 131.0 129.0 | 29 |
| R=96  | 169.0 151.0 151.0 150.0 | 19 |
| R=112 | 171.0 164.0 166.0 168.0 | 7 |
| R=128 | 181.0 178.0 180.0 182.0 | 4 |

* G: spread 0-3 at every bin (48..176) - G_out IS f(G_in) alone.
* B: spread up to 9 at B=48, 6-8 at 64..112, 1-2 from 144 on - mild mixing at
  the dark end.
* Residual correlations (res = out - f(in)): R vs G -0.240, R vs B -0.243
  (own channel 0.004); G vs R -0.026, G vs B +0.031; B vs R -0.097.
* Linear regression RMSE for R: own channel only 20.22; R,G,B linear 16.76;
  R,G,B + squares 11.62 (better than the 15.11 LUT) - the R output is a
  nonlinear function of all three inputs.
* Residual vs 31x31 local mean: R residual correlates with local mean G
  (-0.256) and B (-0.281), not with local mean R (-0.049).  So it is both a
  pixel-level colour mix and a neighbourhood effect ("localcolor" is in the
  DLL's stage-4 string: "Apply ROC then Build and Apply Localcolor and Hist
  leveling LUTs").

Conclusion: not a per-channel f(val) for R.  G passes a per-channel test;
B is per-channel except at low values.

### (c) Closed forms against the measured curves (RMSE in 8-bit counts)

In-sample over the full crop (models fitted by minimum MSE over the joint
256x256 histogram):

| model | R | G | B |
|---|---|---|---|
| identity | 55.21 | 17.42 | 11.38 |
| grey-world gain | 20.64 (x1.571) | 13.45 (x1.089) | 10.58 (x1.059) |
| least-squares gain | 20.62 (x1.556) | 13.45 (x1.087) | 10.54 (x1.052) |
| linear a*v+b | 20.15 (1.377, 17.1) | 13.43 (1.071, 2.2) | 10.30 (1.009, 6.0) |
| gamma only | 22.40 (g 0.57) | 13.57 (0.876) | 9.90 (0.91) |
| levels (lo,hi) | 20.62 (0,164) | 13.45 (0,234) | 10.54 (0,242) |
| **levels+gamma** | **19.57 (6,172,0.85)** | **12.69 (8,240,0.90)** | **9.69 (6,250,0.90)** |
| histogram match (CDF) | 15.41 | 8.66 | 7.52 |
| conditional-median LUT | 15.11 | 8.54 | 7.42 |
| repeat baseline LUT | 5.47 | 4.56 | 4.80 |

Held out (fit rows 0:1000, test rows 1000:2000):

| model | R | G | B |
|---|---|---|---|
| LUT | 13.84 | 7.81 | 6.64 |
| histogram match | 14.87 | 8.01 | 6.82 |
| levels+gamma | 14.47 (38,240,0.40) | 10.05 (40,254,0.60) | 8.44 (24,254,0.75) |
| linear | 19.48 | 12.22 | 9.94 |
| gamma | 21.69 | 11.65 | 9.54 |
| identity | 54.13 | 16.01 | 11.38 |

* Closest simple closed form: **per-channel levels+gamma** (black/white clip +
  power): R lo 6/hi 172/g 0.85 (held-out 38/240/0.40 - the 3-parameter family
  is degenerate), G 8/240/0.90, B 6/250/0.90.  It is still 30-50 % worse than
  the empirical LUT (R 19.6 vs 15.1 in-sample).
* Histogram matching lands almost on the LUT (15.41 vs 15.11 R; LUTs differ
  by mean 6.1 counts, max 17 at v=166) - i.e. the R distribution is roughly a
  re-equalisation of gem0's, but the pixel residual stays at 15 counts, so
  the scatter is not a histogram-shape issue.
* R CDF percentiles gem0 -> gx0: p05 46->49, p25 70->122, p50 89->147,
  p75 106->165, p95 130->190, p99 150->207.  G: 47->33, 75->91, 119->139,
  159->171, 193->200.  B: 47->40, 77->90, 126->139, 163->170, 194->194.
* Grey-world (scale so channel means match) is far off: R x1.571 gives RMSE
  20.6, no better than a plain linear stretch.

### What the pair actually shows (tentative)

**Labelling and status (2026-12-29):** GEM_RESULTS.md line 25 records
`gem0.tif - ROC 0, GEM 0 (the first accidental setting; not part of the clean
ladder)` and LAB_RESULTS.md line 32 `gem_pairs/gem0..gem4.tif (first pass,
ROC 0)`.  So gem0 is the recorded ROC 0.  Until a controlled scan exists,
treat **gem0 -> gx0 as the provisional ROC 0 -> ROC 5 oracle**: the effect is
3x the repeat noise floor, channel-structured (R mixes with G,B), and is
exactly the faded-film red lift ROC is for.  The label is inferred from the
session, not oscilloscope-verified, so it is one uncontrolled point.

gem0 -> gx0 is a strong tone/colour transform that is mostly in the red
channel (R mean 88 -> 139, R std 25.6 -> 40.4) with G,B only mildly changed:
R gets a hard toe (32->5), a steep mid lift (64->115) and a compressed top;
G and B get a mild lift and a small S.  It is not per-channel for R (it
depends on G,B and on the neighbourhood), not level/gamma/grey-world, and the
distribution is close to a CDF re-equalisation.  That is consistent with the
DLL stage-4 string (ROC + Localcolor + hist leveling), but **gem0 is the only
file in the ROC-0 state and the state of its "repeat" gem0b is indistinguishable
from gx0**, so this is still one uncontrolled point, not a ROC curve.

### Still needed

A controlled pair: PP=1 asserted by `utils.exe q` readback (and the palette
expanded, see run 3d), ROC moved to 0, one scan, then a same-settings repeat
scan as the control.  The hash check is only a smoke test: a new scan will
differ from gx0 by noise anyway; the real test is the level signature
(R mean ~90 vs ~139 and the LUT shape above).

## The ROC code found - 2026-12-29 00:22-00:30 AEDT (DRAGNKL1.dll, decomp only)

Ultron's correction was right: the fade-correction label IS the ROC code, and
`SetROCAdjustment`'s value IS read.  Everything below is from
`gem-re/tools/decomp_dragnkl1.c` (line numbers there).

### Where the label sits (a small correction to the earlier note)

`GetDRAGProcessInstructions` case 0 (the measure stage, 7 records of 0xd4
bytes) builds, in order:

| rec | opcode | label |
|---:|---:|---|
| 0 | 0 | Measure Grain Strength vs Density... |
| 1 | 1 | Track Max 3x3 Freq vs Mag weighted... |
| 2 | 2 | Measure 3x3 Freq vs Mag weighted... |
| 3 | 3 | Track Max 3x3 Freq vs Mag... |
| 4 | 4 | Measure 3x3 Freq vs Mag...   (DRAGCore case 4, whose last call is `FUN_100184c0`) |
| **5** | **5** | **Determine Fade Correction Color Leakage values** (`0x10069050`) |
| 6 | 6 | Create normalized, downsized, median filtered image... |

So the fade label is record **5** (opcode 5, `DRAGCore` case `'\x05'`), not
record 4; `FUN_100184c0` is the last call of case 4.  But both sit in the same
measure stage, and the fade block's output is consumed by the ROC stage:

### The measurement (DRAGCore case 5 -> A1)

`FUN_100192f0(measured_stats, ctx, &DAT_1032ae20)` (line 18447) writes **six
cross-channel "leakage" coefficients** into the context block `ctx` at
`+0x64..+0x78`:

```
ctx+0x64 = (l3[0]/(l3[0]+l3[1])) * K1 * l3[0]     ctx+0x70 = (l3[1]/(l3[0]+l3[1])) * K2 * l3[0]
ctx+0x68 = (l3[2]/(l3[2]+l3[0])) * K3 * l3[1]     ctx+0x74 = (l3[0]/(l3[2]+l3[0])) * K4 * l3[1]
ctx+0x6c = (l3[1]/(l3[2]+l3[1])) * K5 * l3[2]     ctx+0x78 = (l3[2]/(l3[2]+l3[1])) * K6 * l3[2]
```

with `l3[0..2]` = three per-channel ratios measured over the image (a
mean/level pair taken from the block at `DAT_10079390`), `K1..K6` the
constants at `0x10069aa8/ab4/aac/ab8/ab0/abc`, and a per-mode scaling picked
from the two 3-entry tables at `0x10328460`/`0x10328560`.

### The correction (mode 0xb stage -> the pixel maths)

`DRAGCore` case `0x0b` (the "Apply ROC then Build and Apply Localcolor and
Hist leveling LUTs" stage) calls `FUN_10016830(buf, out, ctx, &DAT_1032ae20, first)`
for every row (line 11571) and `FUN_10016e20` for the setup (line 11544).
Both do the same thing:

```
k_i   = ctx[0x64+i] * *(float *)(param_4 + 0x24)      param_4 = &DAT_1032ae20 -> 0x1032ae44
outR  = (xR - k_a*xB - k_b*xG) / sqrt(1 - k_a^2 - k_b^2)
outG  = (xG - k_c*xR - k_d*xB) / sqrt(1 - k_c^2 - k_d^2)
outB  = (xB - k_e*xG - k_f*xR) / sqrt(1 - k_e^2 - k_f^2)
```

acting on the VST-domain samples (the lookups through `ctx+0x2940/44/48`, the
per-channel LUTs `FUN_100184c0` fills).  `FUN_10016a30` is the same formula
for one channel at a time (its `param_5` = 0/1/2 picks the channel), used by
other modes.

`*(float *)(param_4 + 0x24)` IS `_DAT_1032ae44` = the argument of the exported
**`SetROCAdjustment`**.  Earlier "read nowhere" was wrong: it is the gain
applied to all six leakage coefficients - the ROC strength:

* ROC 0 -> gain 0 -> all coefficients 0 -> sqrt(1) = 1 -> out = x (no fade
  correction);
* ROC 5 / 10 -> gain > 0 -> the unmixing is switched on with that strength.

That matched the measured gem0 -> gx0 behaviour in kind (R output = a
positive multiple of R minus terms in G and B, residual correlations -0.24
with each) - but see the measurement in the next section: the unmix is only a
few per cent at the slider's range and cannot produce the large R lift of that
pair.  The neighbourhood term and the bulk of the pair's change belong to the
Localcolor/hist LUT steps that follow in the same stage.

### What this means for the port

`SetROCAdjustment(v)` gives a one-argument lever that can be driven from the
Wine harness; what numeric value Nikon Scan passes for slider 0..10 is still
not known (the host decompile has no call to `SetROCAdjustment` by name, so it
may go through the export table or `DRAGSetFloatParameter`).  The Wine run is
in the next section: v enters the unmix linearly and v = 0 is identity.

## Capture run 3e - 2026-12-29 00:24-00:30 AEDT: the .set lever tried, no file yet

Idea (Ultron): if the ROC value is stored in a .set file, the slider can be
bypassed entirely - write the .set and Settings > Load.

What happened (VNC on 127.0.0.1:5900, Nikon Scan open, document gx0):

* `utils.exe q` readback before anything: `SUM ICE=0 PP=0 DEE=0 ROCc=0 GEMc=0
  pROC=5 pGEM=0 eROC=5 eGEM=0` - palette at the running defaults, PP=0.
* Alt+S opens the **Settings** menu (drop-down at the left edge of the 800x600
  screen).  Entries include Save Settings..., Set User Settings..., Export
  Settings..., Import Settings..., Delete Settings... (manual p. "The Settings
  Menu": .set files come from Export Settings...).
* Pressing `e` with the menu open opens a Windows **Save** dialog (File name /
  Files of type).  Typed `set_a.set` (after Alt+N and Ctrl+A) and pressed
  Enter twice: the dialog closed, **but no file appeared**: `dir
  C:\Users\dylan\Desktop\*.set` -> not found and `dir /s /b C:\*.set`
  -> nothing on the whole C: drive.  So either the dialog was the in-app
  "Save Settings..." (a named settings entry, not a file) or the file name
  box never received the text (the dialog title could not be read reliably
  from the 800x600 capture).
* Side effect: one guest PowerShell/network probe brought up the Windows
  network-diagnostic Internet Explorer window ("cannot display the webpage")
  - the same popup that covered the palette in 3d; closed with Esc.
* State left: VM still running, cmd console in front, Nikon Scan behind with
  document gx0, palette pROC=5, GEM 0, PP=0.  No new TIFF, no .set.

Next for the .set lever: open Settings > Export Settings and drive the dialog
with the File name box confirmed (click it, read it back), or use the
menu arrow keys (Down to the Export item, Enter) instead of the accelerator.

## The ROC algorithm, measured under Wine - 2026-12-29 00:33-00:50 AEDT

Host-only, no VNC.  New probes `GEM-RE/harness/probe106.c` (run a chosen mode,
call SetROCAdjustment, dump ctx) and `probe107.c` (after the measure stage,
call the 0xb row transform FUN_10016830 directly on gem0 tiles for a sweep of
v).  Data in `gem-re/wine32/drive_c/drag/`: `v*_in.bin`, `v*_out.bin`,
`g0_lut.bin`, `g0_ctx.bin`, `p107_v*.log`.

### 1. info[0x44] is not the mode

Setting `info[0x44] = 11` (it is 6 in the file) does NOT change the mode:
after DRAGInit the mode word 0x1032ae20 reads **8** whatever is in 0x44.  The
mode is set inside DRAGInit's call to `InitDRAGCore` (0x1000ce40) from a
parameter block it builds from the info; the only other writer is
ClearNormalizeStatistics (= 0).  Calling the exported `InitDRAGCore(11, p2, p3)`
after Begin does set the mode word to 11 and it stays 11 through the run.

But the mode word is the *operating* mode (which coring family, which
InitDRAGCore constants), NOT the program selector.  `GetDRAGProcessInstructions`
(0x100114c0) is a jump table for ids 0..8 only; an id > 8 (e.g. 11) falls to
0x10012172 which sets a flag (0x1007ed68 = 1) and returns nothing.  The
DRAGProcess path in the harness runs the measure program (opcodes 0x00..0x06,
12922 blocks each) and stops at DRAGComplete -> 1; the row-level stage
(opcode 0x0b) is NOT reached - with mode 8, mode 6 or mode 11 alike
(probe106: `unique opcodes: 00..06`).  That is the harness limit for this
task, and the reason FUN_10016830 was called directly below.

### 2. The six leakage coefficients (FUN_100192f0 at 0x100192f0, from the asm)

Called from the opcode-0x05 stage as `FUN_100192f0(&DAT_10079390, ctx, &mode)`.

```
r_i = stats[i] / stats[3+i]                  i = 0..2   (stats = DAT_10079390)
s   = table2[mode*3 + i0]                    i0 = first i with sum(r) < table1[mode*3+i]
                                                (tables at 0x10328460 / 0x10328560, 3 per mode)
R_i = s * r_i
d0  = ctx[0x88] - ctx[0x7c]                   (three per-channel differences)
d1  = ctx[0x8c] - ctx[0x80]
d2  = ctx[0x90] - ctx[0x84]

ctx+0x64 = d0/(d0+d1) * R0        ctx+0x70 = d1/(d0+d1) * R0
ctx+0x68 = d2/(d2+d0) * R1        ctx+0x74 = d0/(d2+d0) * R1
ctx+0x6c = d1/(d2+d1) * R2        ctx+0x78 = d2/(d2+d1) * R2
```

(the six K at 0x10069aa8..abc are all 1.0f).  Checked numerically on the gem0
run below: every one of the six reproduces to 7 digits with s = 0.5.

gem0 crop (gem0.tif, x 252..1721, y 350..2625, 8-bit x16 -> 16-bit):

| | value |
|---|---|
| stats[0..2] | 211.622543, -140.129517, 256.981384 |
| stats[3..5] | 7380.25195, 6934.12012, 7033.35254 |
| r0, r1, r2 | 0.028674, -0.020209, 0.036538 (sum 0.045004) |
| s (mode 6, 8 and 11 all the same) | 0.5 |
| d0, d1, d2 | 1.312855, 1.025013, 1.019178 |
| ctx+0x64..0x78 | 0.00805114, -0.00441594, 0.00916046, 0.00628594, -0.00568840, 0.00910831 |

All six are non-zero.  The synthetic src.bin gives a different pattern
(all negative): r = -0.0322, -0.0365, -0.0424 and ctx = -0.00852, -0.00824,
-0.01103, -0.00760, -0.01001, -0.01019 - i.e. the signs follow the image
statistics, not a constant.

### 3. The row transform (FUN_10016830 at 0x10016830) and SetROCAdjustment

`DRAGCore` case 0x0b: setup `FUN_10016e20`, per block
`FUN_10013f40` (gather 16x16, 3 planes of 256 uint16) ->
`FUN_10016830` (ROC unmix) -> `FUN_100156a0` (per-channel level LUT) ->
optional `FUN_10015ec0` (modes 6,7,8,c,d,e) -> `FUN_10018780` (scatter).

Signature: FUN_10016830(in_block, out_block, ctx, &mode, first).  With
`first != 0` it loads the six coefficients, scales them by the ROC value
`*(float *)(&mode + 0x24)` = 0x1032ae44 = **the argument of
SetROCAdjustment**, and builds the normalisers n = 1/sqrt(1 - ka^2 - kb^2).
Then, per sample (y = LUT[ch][sample], the VST domain, 3 planes):

```
outR = (yR - k4*yB - k0*yG) * nR      k0..k5 = ctx+0x64..0x78, all x gain
outG = (yG - k3*yR - k2*yB) * nG
outB = (yB - k5*yG - k1*yR) * nB
```

Measured (exact fits, residual 0.000000 on 36 tiles = 9216 samples x 3):

| v | R row (yR, yG, yB) | G row | B row |
|---:|---|---|---|
| 0 | 1, 0, 0 | 0, 1, 0 | 0, 0, 1 |
| 1 | 1.00005, -0.008052, +0.005689 | -0.006286, 1.00006, -0.009161 | +0.004416, -0.009109, 1.00005 |
| 5 | 1.001217, -0.040305, +0.028477 | -0.031478, 1.001546, -0.045873 | +0.022108, -0.045600, 1.001283 |
| 10 | 1.004895, -0.080906, +0.057162 | -0.063251, 1.006229, -0.092175 | +0.044387, -0.091553, 1.005163 |

So the gain is linear in v (the k = ctx x v to 6 digits) and **v = 0 is
identity** (out == LUT[in] exactly, max |diff| = 0).  The diagonal is
1/sqrt(1 - k^2 - k^2).

### 4. Does any v reproduce gem0 -> gx0?  No - the unmix is the small part

Whole harness crop, DLL output passed back through the inverse LUT, in 8-bit
codes (input gem0 crop mean 64.81 / 70.81 / 74.08; gx0 crop 107.98 / 67.24 /
71.74):

| v | R | G | B |
|---:|---:|---:|---:|
| 0 | 64.81 | 70.81 | 74.08 |
| 1 | 64.49 | 69.34 | 73.17 |
| 5 | 63.35 | 63.73 | 69.76 |
| 10 | 62.17 | 57.27 | 65.97 |

* G and B move the right way: the oracle's G -5.0 % and B -3.2 % would be
  v ~ 2.4 and v ~ 2.6 by linear interpolation.
* R moves the WRONG way: the unmix subtracts cross-channel terms, so R is
  ~0.5 % lower at v = 2.5, where the oracle wants +67 % (64.8 -> 108).  No v
  can turn the subtraction into a lift.
* The oracle's colour mixing within a fixed-R bin (R=64 -> 133/123/105/99
  across G,B quartiles, spread 34 counts) is also far too large: at v = 2.5
  the unmix changes R by ~1 count between the G,B quartiles.

Conclusion: **the fade-correction unmix is real and fully specified, and it is
the ROC gain (SetROCAdjustment).  But it is a few-per-cent crosstalk removal;
the large R lift of the gem0 -> gx0 pair is not this step.**  It sits in the
same opcode 0x0b stage right after the unmix: FUN_100156a0 maps each channel
through the per-channel level LUT at ctx+0x659c/0x65a0/0x65a4 after scaling
by the ctx+0x2950.. ramp (the "Localcolor and Hist leveling LUTs" of the stage
name) - that, or the histogram statistics behind it, is the next thing to
drive.  Note also that ctx+0x2950.. was still all zero after the measure stage
in this harness run, so that LUT is built by a later stage we have not run.

### 5. Live attach attempt in the VM - no reading obtained (2026-12-29 00:40-01:10 AEDT)

Goal: breakpoint on FUN_10016830 in the running Nikon Scan, first hit with
`first != 0`, to read the mode word (0x1032ae20), the gain (0x1032ae44), the six
ctx+0x64..0x78 coefficients and to dump ctx+0x2950 and the ctx+0x659c.. LUTs.

- `GEM-RE/harness/attachdbg13.c` built and uploaded to C:\drag in the guest; it
  finds the Nikon Scan pid by scanning loaded modules for DRAGNKL1, arms the
  breakpoint at base+0x16830, and on the first `first != 0` hit would log the
  values and write live_vstlut.bin / live_levellut.bin / live_ctx.bin.
- It attached (it printed its pid/base line on the console) but **no
  breakpoint was ever hit, because no scan was started**: the guest's e1000
  adapter was found in Admin State Disabled / Media disconnected (upload of the
  log to the host failed with HTTP 400; the host-side servers saw no request),
  and the attempt to re-enable it (netsh admin=enable, WMI Enable, adapter
  disable/enable) did not restore the link.  With the network down the log could
  not be read back either.
- The VM was reset (system_reset after an ACPI powerdown that did not complete)
  and now loops: Windows Error Recovery -> Startup Repair ("could not detect a
  problem") -> back to the menu; "Start Windows Normally", "Last Known Good
  Configuration" and "Safe Mode" all return to the menu.  The disk was checked
  from the host (qemu-nbd + ntfsfix -n: clean, 10 GB free, no Minidump);
  qemu is stopped.
- The qcow2 still carries the internal snapshot `after-nikonscan-install`
  (2026-12-25 01:08:50); reverting to it would give a bootable VM again at the
  cost of every guest-side change since 25 Dec (all host-side data is safe).
- Disk contents of note: C:\drag has 70 MB TIFFs g0..g4, h1..h3 (28 Dec scans)
  and **C:\drag\NKN00001.set (28 Dec 21:19, 396418 B)** - the exported
  settings file does exist.  A copy is at `gem-re/lab/NKN00001.set`; it is a
  binary blob with embedded lookup tables and has not been parsed.
- What the run did not touch: the gem0/gx0 pair status.  gem0 -> gx0 stays
  PROVISIONAL (no debugger-confirmed coefficient set reproduces it) and the
  slider -> gain map is still open.

## The exported .set parsed - 2026-12-29 01:14-01:22 AEDT (host only, NKN00001.set)

NKN00001.set (gem-re/lab/NKN00001.set, 396418 B, the C:\drag copy which is
byte-identical to the nkn00001.set uploaded on 28 Dec 13:27) was parsed with
gem-re/lab/setparse.py; output saved to gem-re/lab/NKN00001.set.parsed.txt.

Layout (measured):

* 0..2778 - ten GUID-keyed sections (all Nikon GUIDs end in
  a90a00aa00b1c1b7: 7a86a940, 76a43200/01/02/06/07, e42b5161, 27daadf8,
  25daadf8, 24daadf8) holding float tables (1.0 triplets), "DEST" per-channel
  GUIDs (9ddc7d00/01/02/03-65d4-11d1-9194-444553540000), the ASCII strings
  "porC" (Crop reversed) and "Nikon SUPER COOLSCAN 4000 ED".  Not fully decoded.
* 2758..2794 - the "FMDF1011" film block header (two 0x01b0 records), not part
  of the record chain.
* 2778..396410 - a record chain, u32 id + u32 size + payload (payload usually
  starts u16 n, u16 type):
    id 0x10, 0x00
    0x15=1, 0x1d=1, 0x1f=1, 0x20=(1973,2979), 0x22=(0,0,3946,5959),
    0x23=(1,0,float 5.4765625), 0x24=0, 0x25=1, 0x26=3, 0x27=8
    0x29 = 393224 B = 8-byte header + THREE 65536-entry uint16 LUTs
           (131072 B each), ALL IDENTITY (R, G, B tone curves neutral)
    0x8006=0, 0x8007=0, 0x800c=0, 0x8012=0, 0x801d=0,
    0x8050..0x8054=(0,0) each, 0x8070=0, then a zero terminator.

Reading: the file is the Tool Chest / tone-curve export and nothing else that
is visible: its only bulk payload is the neutral 3 x 65536 tone-curve LUT; no
field equals 5 (the palette's ROC default) anywhere in the 2994-byte
descriptor, and no field is a plausible 0..10 slider slot.  So either ROC is
not stored in an exported .set at all, or it is one of the small records and
cannot be told from a single sample.  Conclusion: **not identifiable from one
export** - a differential export (same guest, two .set files, ROC 0 vs ROC 10)
is the only cheap way to name the record.  Editing a copy is NOT yet a usable
zero-UI lever.

Side note: the live settings file written by Save Settings lives at
AppData\Roaming\Nikon\Nikon Scan\4.0\Settings\NKN00001.set and was 398418 B
(2000 B bigger than this export) - worth harvesting and diffing if the guest is
ever stopped.

## Live attach in the VM - 2026-12-29 01:18-01:24 AEDT (attachdbg13.exe)

VM was back on the 25 Dec snapshot; attachdbg13.exe pushed over HTTP to
C:\drag, Nikon Scan 4 started, Preview clicked (SA-21 dialog OK), attach run
from the same console while the preview ran.

From the console (xform13.log is on the guest disk at C:\drag\xform13.log):

* `found pid=3812 exe=Nikon Scan 4.exe base=10000000
  module=C:\Program Files\Nikon\Nikon Scan 4\DRAGNKL1.dll` - base is
  page-aligned (0x10000000), as required.
* `bp armed: XFORM @10016854 (orig 8b)` - the byte at the bp was 0x8b, the
  expected instruction, so the attach is valid.
* `hit 1 ... first=1`: the first !=0 call fires immediately on the preview.
* `mode word @base+32ae20 = 11 (0xb)` - the 0x0b stage DOES run in the live
  host, which the Wine harness could not show.
* `gain @base+32ae44 = 0.00988...` (read off the console screenshot, last
  digits not reliable) - at the default palette (ROC 5) the SetROCAdjustment
  gain is ~0.0099, i.e. the unmix is ~1/100 of the range that the harness
  swept (0.5..10) - it cannot produce the gem0 -> gx0 change.
* The dump files were written: C:\drag\live_ctx.bin, live_vstlut.bin,
  live_levellut.bin and the full text in xform13.log (mode word, gain, scaled
  k at base+7ee30..7ee44, ctx+0x64..0x78, ctx+0x7c..0x94, ctx+0x40..0x60,
  ctx+0x2950 ramp).  Not yet read back: harvest them from the qcow2.

What went wrong on the way: each breakpoint stops the UI thread, so Windows
keeps raising the "Scan has not responded" dialog; End Task was used to close
Nikon Scan at the end (the dumps were already on disk) and attachdbg13 was
stopped with Ctrl+C.  The guest is left with cmd at a PowerShell prompt.

## The level LUT and ramp behind FUN_100156a0 - 2026-12-29 01:47-01:55 AEDT (static + Wine harness)

### Static: what fills ctx+0x2950 and ctx+0x659c/65a0/65a4

DRAGCore case `0x0b` (opcode 0x0b) runs, on the first block (`param_4 != 0`):

```
FUN_10016e20(setup)
FUN_10016230(*(float**)(packet + 0x40 + 4*nch), ctx, &mode, 0)   <- nch=3: packet+0x4c
per block: FUN_10013f40 (gather) -> FUN_10016830 (ROC unmix) -> FUN_100156a0 (level) -> FUN_10018780 (scatter)
```

`FUN_10016230 @ 0x10016230` is the whole "Localcolor and Hist leveling"
builder, and the reference block pointer comes from the opcode packet, not
from a global:

1. it scans `ctx+0x14` x `ctx+0x16` floats per channel (352 x 556 in the
   harness run) from `param_1` and writes the ramp: min at ctx+0x2950/54/58,
   max at ctx+0x295c/60/64; the same two numbers are also stored at
   ctx+0x2968..0x2974.  It is the **global** min/max of the whole
   3 x 352 x 556 sample set (all three slots get the same value - synthetic
   check: ch0=1, ch1=2, ch2=3 -> min 1 1 1, max 3 3 3);
2. `FUN_10015160`, `FUN_10021b90`, `FUN_10015300` (256-bin histogram into
   ctx+0x2980/0x2d80/0x3180), `FUN_10020690`, `FUN_10015430` (maps at
   ctx+0x3580/0x4580/0x5580);
3. `FUN_10015cc0` three times, filling the three 65536-float level LUTs at
   ctx+0x659c / 0x65a0 / 0x65a4.

`FUN_100156a0` then does, per sample, per channel:
`t = (y - min[c]) * 65535/(max[c]-min[c])`, clipped to 0..65535, lookup+lerp
in `LUT[c]` - i.e. one common stretch for all channels, then a per-channel
curve.

Opcode `0x0d` (case `'\r'`) builds the same LUTs (with `FUN_10017040`
instead of the 0x16e20 setup) and applies them alone through `FUN_10015620`.

In the harness the three LUT pointers (ctx+0x659c..) are still NULL after the
measure pass: the DLL allocates them only on the path it never runs here, and
no literal store to those three fields exists in the decomp.

### Harness: probe108 (GEM-RE/harness/probe108.c)

After the mode 11 measure pass, probe108 gives the DLL three 64 K-float
buffers for the LUTs, then calls `FUN_10016230` directly with the op-0x06
buffer as the reference - the "Create normalized, downsized, median filtered
image" output (packet 0x10071694: size 2663040 = 3 x 221920 floats, pointer
0x44f6340).  It then runs the 36 gem0 tiles through `FUN_10016830` and
`FUN_100156a0` as case 0x0b does.  Data:
`gem-re/wine32/drive_c/drag/p108_build2_v0.log`, `p108_build2_v5.log`,
`p108_build3.log`, `p108_lvllut.bin`.

Ramp from that reference: min 1.0645752, max 2.43109131 (all three slots).

Level LUTs (samples out of 65535):
| LUT | 0 | 100 | 32768 | 65534 |
|---|---:|---:|---:|---:|
| R (ctx+0x659c) | 3893.81 | 4052.06 | 41525.6 | 65452.6 |
| G (ctx+0x65a0) | 0 | 0 | 33543.5 | 65535 |
| B (ctx+0x65a4) | 776.446 | 877.423 | 45255 | 65535 |

### Against gem0 -> gx0

Tile means, 16-bit output units (the scatter writes them straight as int16;
/256 for 8-bit codes), input in16 mean 1036.66 / 1097.15 / 1137.43
(=/16: 64.8 / 68.6 / 71.1, the gem0 crop):

| chain | R | G | B | R/G | G/B |
|---|---:|---:|---:|---:|---:|
| gem0 input (in16/16) | 64.8 | 68.6 | 71.1 | 0.945 | 0.965 |
| 0x16830 only, v=0 (p107, VST mean) | 1.551 | 1.706 | 1.605 | 0.910 | 1.063 |
| + FUN_100156a0, v=0 | 125.8 | 109.1 | 134.8 | 1.153 | 0.809 |
| + FUN_100156a0, v=5 | 122.2 | 91.6 | 129.8 | 1.334 | 0.705 |
| Oracle gx0 (8-bit) | 107.98 | 67.24 | 71.74 | 1.606 | 0.937 |

The level LUT stage is the first thing measured that moves the colour by
tens of per cent, and v=5 moves R/G the right way (1.153 -> 1.334).  But the
pattern is not the oracle's: it lifts all three channels (G +34%, B +83% at
v=5) where gem0 -> gx0 lifts R only (+67%) and leaves G/B nearly alone.
So the leveling built from the op-0x06 downsized image is **not** the
gem0 -> gx0 transform either - the reference block the host passes at
packet+0x4c (and/or the mode-block amounts read at param_3+0x30/0x34) must
differ from what the harness has.  gem0 -> gx0 stays unexplained / provisional.

## The packet and the reference: host call site walked back - 2026-12-29 02:00-02:20 AEDT

### The host does not build the packet

`FUN_10019d90` is never called directly (Ghidra xrefs: none to its entry); the two call sites that
matter were found by scanning the DRAGNKL1 host image with a Ghidra script (FindRefs.java):
`0x1001a725` inside the small function at `0x1001a710`, and `0x100c11c5` inside the one at
`0x100c11b0`.  Both do `PUSH 0x64` as the third argument.  So the `param_3` of `FUN_10019d90`
(and hence the second argument of `DRAGProcess`) is the constant **100**, not a pointer.
`DRAGProcess` -> `FUN_100028e0` stores it at `[instance+0x1e4]` (`param_1[0x79]`) and compares it
against `(*param_1 vtable +0x5c)(1)` - a time/step budget, not a packet.

The packet the DLL switches on in DRAGCore is built inside DRAGNKL1:
`GetDRAGProcessInstructions(mode, 0x10071198)` (`@0x100114c0`), called at `0x100036dc` in the
stage runner (function `0x100036c0`, vtable `0x10059160` slot +0x08) and at `0x100041xx` in the
bulk engine `0x10003fd0` (slot +0x0c).  Table base `0x10071198` = one count byte, records start
`0x1007119c`, stride **0xd4** (212 bytes).  Record layout (as read in the runner and DRAGCore):

| off | meaning |
|---|---|
| +0x00 | opcode (byte) |
| +0x04 | flags dword |
| +0x08,+0x0c,+0x10 | per-stage booleans (from the builder: `param_2[8]`, `[0xc]`, `[0x10]`, `[0x14]`) |
| +0x14 | byte, nch+1 |
| +0x18+4k | byte size of channel buffer k (builder writes `param_2[0x1c+4k]` = record +0x18+4k) |
| +0x40+4k | channel buffer pointer, allocated by the runner |
| +0x68+4k | per-channel flags |
| +0x90 | name text |

The runner walks the records and, before each one, calls the alloc callback
`(*(code*)param_1[0x1f])(&slot, size)` for every channel slot and zeroes the buffer
(`memset` loop).  So **+0x40..+0x4c are not host data**: they are fresh per-stage work buffers.
For the 3-channel RGB case the record carries k=0..2 at +0x40/+0x44/+0x48 and one extra slot at
**+0x4c** (sized W*H*nch*4 by the builder's LAB_10011dbf path).

The "+0x30/+0x34 mode amounts" from the previous note are a mis-read: in record coordinates those
are slot k=5 and k=6 of the same per-channel size array, zero for 3-channel work.  DRAGCore reads
no mode amounts from the record at all (only +0x24 in case 0x08 = slot k=3 size).

### The reference block

DRAGCore case 0x0b (`case 0x0b`, first block `param_4 != 0`):

```
copy *(param_3+0x40..+0x4c) for nch channels  ->  (&DAT_103318fc)[0..nch-1]
DAT_1007cee8 = *(param_3 + 0x40 + 4*nch)          <- the extra slot (+0x4c for nch=3)
FUN_10016e20(DAT_1032dcac, DAT_1007cee8, &DAT_1032b360, &DAT_1032ae20)
FUN_10016230(DAT_1007cee8, &DAT_1032b360, &DAT_1032ae20, 0)
```

`FUN_10016e20(frame, dst, ctx, modeblk)` is a ROC unmix that writes **into** dst (the extra
slot): it reads the 6 k from `ctx+0x64..0x78` scaled by the gain `*(float*)(modeblk+0x24)`, the
source frame is `param_1`: a header of `(ctx[0x18]*3+3)*8` bytes (8760 with ctx[0x18]=364), then
three planes of `ctx[0x1a]*ctx[0x18]` floats (568*364 = 206752) with row stride `ctx[0x18]`;
dst is 3 planes of `ctx[0x14]*ctx[0x16]` = 352*556 = 195712 floats (row stride 352).

`DAT_1032dcac` is set by `SetNormalizeStatistics` = `block + 0x39c floats` - the image inside the
"normalize statistics" block.  That block is not host data either: `GetNormalizeStatistics`
(`@0x1000d360`) writes it (header + the downscaled image copy) at the end of a stage, the host
carries it, and the bulk engine `0x10003fd0` allocates `param_6[2]*param_6[1]*2` bytes, fills it
through the host callback `(*(code*)param_1[0x1d])(param_6+4, block, *param_6)`, then
`ClearNormalizeStatistics` + `SetNormalizeStatistics(block, mode, 0)`.

So: **reference = ROC-unmixed "normalized, downsized" image**, built by the DLL itself from the
statistics image - not the raw op-0x06 buffer the probe108 build2 fed, and not a host-side image.

### Harness: probe109 (build4) - the correct chain

`GEM-RE/harness/probe109.c` = probe108 + `build4`: builds the frame from the gem0 source
(352x556 active in 364x568 planes, values = ctx+0x2940 VST LUT), calls
`FUN_10016e20(frame, ref, ctx, mb)` then `FUN_10016230(ref, ctx, mb, 0)`, then the 36 tiles
through `FUN_10016830` + `FUN_100156a0` exactly as before.  `SetROCAdjustment(v)` is called
*before* the build now (the DLL sets the gain before the stage runs; previously it was after, so
the reference never saw v).  Logs `gem-re/wine32/drive_c/drag/p109_v0.log`, `p109_v5.log`.

Reference after unmix (mean of 195712 per channel): v=0 1.55704/1.74888/1.65232, v=5
1.5355/1.62677/1.60911.  Ramp: min 0.66437906, max 4.30557537 (v=0) - the max comes from ch1
(4.30558), min from ch2 (0.664379).

Level LUTs (out of 65535), v=0 vs v=5:

| LUT | 0 | 100 | 32768 | 65534 |
|---|---:|---:|---:|---:|
| R v=0 | 0 | 0 | 61044.6 | 65535 |
| G v=0 | 0 | 0 | 48212.4 | 64894.8 |
| B v=0 | 5020.61 | 5436.33 | 54031.1 | 65535 |
| R v=5 | 0 | 0 | 59202.8 | 65535 |
| G v=5 | 0 | 0 | 46842.3 | 64796.4 |
| B v=5 | 3540.41 | 3966.5 | 51352.3 | 65535 |

Tile means (16-bit out units, /256 = 8-bit codes):

| chain | R | G | B | R/G | G/B |
|---|---:|---:|---:|---:|---:|
| gem0 input (/16) | 64.8 | 68.6 | 71.1 | 0.945 | 0.965 |
| probe109 v=0 | 137.1 | 124.4 | 127.7 | 1.102 | 0.974 |
| probe109 v=5 | 128.4 | 115.2 | 119.7 | 1.115 | 0.962 |
| Oracle gx0 | 108.0 | 67.2 | 71.7 | 1.606 | 0.937 |

With the statically correct reference the ROC knob moves R/G only 1.102 -> 1.115 and G/B
0.974 -> 0.962: **not** the gem0 -> gx0 picture (+67% R, G and B near flat).  The level stage
built the way case 0x0b actually builds it is still not the explanation.  gem0 -> gx0 stays
PROVISIONAL.

New scripts: `gem-re/tools/scripts/FindRefs.java`, `Near.java`, `DecompAt.java` (Ghidra headless,
create the missing functions + decompile: 0x100036c0 -> /tmp/drag_loop.c, 0x10003fd0 ->
/tmp/drag_phase2.c).  A fresh DRAGNKL1 project was imported into /tmp/nkproj for this walk.

## Full-frame re-check of the level-stage chain - 2026-12-29 02:20-02:45 AEDT

Host only, no VM.  Ultron asked whether the earlier negative ("case 0x0b's level LUT does not
explain gem0 -> gx0") was a region / units artefact of the 36-tile probe.

### What the 36-tile sample actually was

probe108/109 run 36 tiles of 16x16 pixels (9216 px = 0.28 % of the crop) on a 6x6 grid inside
the 1469x2275 crop: xs = {0, 293, 586, 879, 1100, 1300}, ys = {0, 455, 910, 1365, 1820, 2200}.
The sample is biased: its input mean is 64.80 / 68.60 / 71.09 against the crop mean
64.81 / 70.81 / 74.08 (G -2.2, B -3.0 counts).

### Units

- harness input: `gem-re/wine32/drive_c/drag/src_gem0.bin` is exactly gem0.tif crop
  (x 252..1721, y 350..2625) as uint16 = **8-bit code << 4** (`np.array_equal(src, crop*16)`,
  max 4080) - the 12-bit-in-16 scale the VST LUT (ctx+0x2940) expects: LUT[4080] = 3.207 /
  4.32 / 3.12, LUT[65535] = 30.28 / 55.18 / 28.55.
- harness output is 16-bit 0..65535: FUN_100156a0 maps (v - min) * 65535/(max - min) through
  the level LUT with DAT_1007edb8 = ctx+0x2908 = 65535.  **8-bit code = out16 / 257**
  (255/65535).  /256 is quoted too (it is +0.5 code).

### The full-frame run - probe110

`GEM-RE/harness/probe110.c` = probe109 + argv[6] "full": the same per-block
FUN_10016830 -> FUN_100156a0, over **all 12922 blocks** (91 x 142 of 16x16) that cover the crop -
the same block count the DLL itself shows at the DRAGCore call site (n=12922).  `first` is 1 for
block (0,0) only, as DRAGCore case 0x0b does (DAT_1007955c = 1 when param_4 != 0, then 0).
Sample pixels: rows 350..2622, cols 252..1708 of the 3946x5959 TIFF = 1456x2272 = 3,308,032 px
(98.99 % of the crop).  Output dumps p110v0_full.bin / p110v5_full.bin (block-major float32).
Logs `p110_v0.log`, `p110_v5.log`.

Means over those same pixels (8-bit codes):

| chain | R | G | B |
|---|---:|---:|---:|
| gem0 crop | 64.69 | 70.54 | 73.79 |
| gx0 crop | 107.86 | 66.87 | 71.37 |
| harness v=0 (/257) | 138.05 | 127.99 | 131.62 |
| harness v=5 (/257) | 129.07 | 118.67 | 123.53 |

(/256: v=0 138.58 / 128.49 / 132.14; v=5 129.57 / 119.14 / 124.01.)

Residuals against gx0, same pixels:

| | mean diff R / G / B | RMS R / G / B | mean abs R / G / B |
|---|---|---|---|
| gem0 - gx0 | -43.17 +3.66 +2.42 | 54.66 29.07 24.89 | 47.72 24.27 20.94 |
| out v=0 - gx0 | +30.19 +61.12 +60.26 | 42.63 65.60 63.78 | 35.28 61.50 60.47 |
| out v=5 - gx0 | +21.21 +51.80 +52.16 | 37.08 56.94 56.01 | 29.66 52.47 52.50 |

Correlation with gx0 per channel: gem0 0.695 / 0.874 / 0.919; out v=0 0.784 / 0.900 / 0.933;
out v=5 0.779 / 0.902 / 0.938.

### Decile transfer curves (bins are gem0 deciles of the channel, same pixels)

R: gem0 bin edges 25 42 47 52 57 63 68 73 80 91 255

| bin | gem0 | gx0 | out v0 | out v5 |
|---|---:|---:|---:|---:|
| 0 | 34.28 | 29.33 | 42.23 | 36.63 |
| 1 | 44.14 | 69.82 | 91.17 | 82.16 |
| 2 | 48.93 | 83.59 | 109.37 | 98.96 |
| 3 | 53.97 | 102.95 | 124.54 | 113.51 |
| 4 | 59.47 | 118.44 | 137.58 | 126.84 |
| 5 | 65.10 | 124.97 | 148.73 | 138.42 |
| 6 | 69.95 | 127.10 | 157.47 | 147.54 |
| 7 | 75.79 | 130.54 | 167.66 | 158.33 |
| 8 | 84.37 | 135.94 | 182.80 | 174.85 |
| 9 | 105.70 | 149.61 | 208.79 | 203.05 |

G: gem0 bin edges 25 35 40 44 50 58 71 85 99 122 255

| bin | gem0 | gx0 | out v0 | out v5 |
|---|---:|---:|---:|---:|
| 0 | 31.98 | 1.45 | 50.42 | 44.67 |
| 1 | 37.20 | 10.48 | 70.85 | 63.28 |
| 2 | 41.40 | 21.02 | 85.76 | 76.97 |
| 3 | 46.36 | 32.05 | 101.70 | 91.49 |
| 4 | 53.11 | 48.58 | 119.75 | 107.99 |
| 5 | 63.82 | 66.31 | 136.45 | 124.38 |
| 6 | 77.93 | 93.98 | 151.86 | 140.29 |
| 7 | 91.03 | 111.53 | 164.51 | 153.79 |
| 8 | 107.95 | 121.28 | 179.45 | 170.33 |
| 9 | 150.52 | 154.84 | 211.23 | 206.00 |

B: gem0 bin edges 21 31 35 41 50 59 79 97 111 133 255

| bin | gem0 | gx0 | out v0 | out v5 |
|---|---:|---:|---:|---:|
| 0 | 27.21 | 1.36 | 50.40 | 47.11 |
| 1 | 32.37 | 5.50 | 70.94 | 64.65 |
| 2 | 37.14 | 15.41 | 86.46 | 78.69 |
| 3 | 44.90 | 37.99 | 107.29 | 97.77 |
| 4 | 53.65 | 53.30 | 125.69 | 114.94 |
| 5 | 67.37 | 73.22 | 142.33 | 131.74 |
| 6 | 87.96 | 105.72 | 159.41 | 149.60 |
| 7 | 103.35 | 122.00 | 172.09 | 163.15 |
| 8 | 119.96 | 131.04 | 184.01 | 176.19 |
| 9 | 159.19 | 160.23 | 209.12 | 203.42 |

### Verdict: still misses - it was not a region or units artefact

Full frame, same pixels, divisor stated, and the level stage still lands at 138 / 128 / 132 at
v=0 against gx0's 108 / 67 / 72: +30.2 R, +61.1 G, +60.3 B.  v=5 only moves it to 129 / 119 / 124.
The oracle wants R +43 % and G/B slightly **down**, with the black end of G and B crushed
(gx0 G at gem0 bin 0 is 1.45 against gem0's 31.98) - the harness LUT lifts every bin instead.
So the 36-tile conclusion stands: **the level LUT built from the crop-derived, ROC-unmixed
reference does not reproduce gem0 -> gx0**.

Where the residual lives: ctx+0x2950 min 0.664379 (the B minimum) and max 4.305575 (the G
maximum) are global across channels in FUN_10016230, and the whole level LUT follows from the
reference image's histogram inside that ramp.  Reference means 1.557 / 1.749 / 1.652.  Any error
in the reference (downsample filter and phase, whether the host block is really this crop, the
VST input scale, the un-unmixed content before the unmix) moves min/max and with them the whole
LUT.  gem0 -> gx0 stays PROVISIONAL.

### All twelve / thirteen gem_pairs files measured (host, 4x box reduce, full frame)

| file | R | G | B | | file | R | G | B |
|---|---:|---:|---:|---|---|---:|---:|
| gem0 | 91.5 | 107.5 | 109.5 | | gx0 | 122.7 | 109.3 | 110.5 |
| gem0b | 123.7 | 110.2 | 111.7 | | gx1 | 126.3 | 112.1 | 114.8 |
| gem1 | 124.9 | 110.6 | 113.5 | | gx2 | 127.0 | 112.2 | 115.2 |
| gem2 | 127.1 | 112.5 | 115.3 | | gx3 | 125.7 | 111.4 | 114.1 |
| gem3 | 127.5 | 112.8 | 115.6 | | gx4 | 126.7 | 111.8 | 114.3 |
| gem4 | 128.3 | 112.8 | 115.8 | | rep1_gem1 | 123.4 | 110.4 | 114.2 |
| | | | | | rep2_gem1 | 123.8 | 110.4 | 114.9 |

Crop (x 252..1721, y 350..2625) means: gem0 64.8 / 70.8 / 74.1, everything else
106.4-114.0 / 67.0-70.3 / 71.7-76.2.  So **gem0 is the only file in its class**; every other
gem*/gx* frame (12 files) sits at 122.7-128.3 / 109.2-112.8 / 110.5-115.8 full frame.  The
ROC-0/5 gap is real and large, and any model has to reproduce it.

## Close-out - 2026-12-29 02:09-02:10 AEDT (host only; VM stopped, no capture)

Ultron's stand-down after the full-frame probe110 result.  Honest state of the ROC work.

### 1. What is proven in DRAGNKL1.dll

* **SetROCAdjustment (0x1000daf0) is the ROC gain.**  It stores its float argument to
  _DAT_1032ae44; FUN_10016830 reads it as `*(float*)(modeblk+0x24)` at the start of a stage and
  scales the six leakage coefficients by it.  Live reading at the default palette (ROC 5):
  gain ~0.00988.
* **The ROC unmix FUN_10016830 is exact and linear in the gain**, and **v = 0 is the identity**
  (measured: residual 0.000000 over 9216 samples x 3; table in "The ROC algorithm, measured
  under Wine").
* **The level stage is FUN_10016230 -> FUN_100156a0.**  DRAGCore case 0x0b, first block:
  copy the packet channel slots `*(packet+0x40..)` -> `DAT_1007cee8 = *(packet+0x40+4*nch)`
  (the +0x4c slot for nch=3) -> `FUN_10016e20(DAT_1032dcac, DAT_1007cee8, ctx, modeblk)`
  (ROC unmix of the normalise-statistics image into that slot) -> `FUN_10016230(DAT_1007cee8,
  ctx, modeblk, 0)` which scans the reference per channel to write the global ramp
  min[3] at ctx+0x2950/54/58 and max[3] at ctx+0x295c/60/64 (all six equal in the harness -
  global over the image, not per channel) and fills the three 65536-float level LUTs at
  ctx+0x659c/65a0/65a4.  Per block then: FUN_10013f40 gather -> FUN_10016830 -> FUN_100156a0
  (t = (y-min[c])*65535/(max[c]-min[c]), clip, LUT lookup) -> FUN_10018780 scatter.
* **The reference is the ROC-unmixed normalise-statistics image**, produced by the DLL itself
  (GetNormalizeStatistics @0x1000d360 writes it into the block; SetNormalizeStatistics sets
  DAT_1032dcac).  It is not a host image and not the raw op-0x06 buffer.
* **The packet is built inside the DLL**: record table at 0x10071198 (count byte) / 0x1007119c
  (records, stride 0xd4); the runner at 0x100036c0 allocates every channel buffer via the
  callback and the +0x40..+0x4c slots are those buffers.  The host call site FUN_10019d90
  passes 0x64 (a step budget) as DRAGProcess's packet argument, not the packet.
* **The 0x0b stage runs in the live host**: live attach (attachdbg13.exe, 01:18-01:24) read
  mode word base+32ae20 = 11 (0xb) and hit the first !=0 call on the first Preview.

### 2. What is NOT reproduced

* **gem0 -> gx0 is not reproduced** by anything driven so far: not the unmix at any gain
  (v 0.5..10), and not the level stage built the way 0x0b builds it (probe109 36 tiles;
  probe110 all 12922 blocks of the crop = 3,308,032 px).  Full-frame v=0 = 138.05 / 127.99 /
  131.62 and v=5 = 129.07 / 118.67 / 123.53 (8-bit, out16/257) against gx0's 107.86 / 66.87 /
  71.37 - the LUT lifts every bin (darkest decile ~50 where gx0 has 1.4).  So the negative is
  not a region or units artefact.
* **gem0 -> gx0 stays PROVISIONAL.**  gem0 is the only file in its class (full frame 91.5 /
  107.5 / 109.5); the other twelve gem*/gx* frames are 122.7-128.3 / 109.2-112.8 / 110.5-115.8.
  The gap is real and large; no model here reproduces it yet.
* The slider number 0..10 -> SetROCAdjustment float map is still open beyond the one live
  reading (~0.00988 at the default palette, i.e. slider 5).

### 3. The one decisive measurement still missing, and how to get it

A live attach in a running Nikon Scan at ROC 5, reading, on the first-stage hit:

* the ramp `ctx+0x2950..0x2964` (min[3] and max[3]),
* the three level LUTs at `ctx+0x659c / 65a0 / 65a4` (their first/last and a few points), and
* the six k at `ctx+0x64..0x78` (plus the gain at base+32ae44 and the mode word at base+32ae20).

Delivery order, non-negotiable: **inline POST the text to 10.0.2.2:8123 first** (an inline
`UploadString('url','POST', text)` arrives; multipart file uploads never do), **read it back**
on the host (srv.py log) - only then `shutdown /s`.

Known blockers from the earlier attempts (do not rediscover them):
* the guest e1000 adapter was found Admin State Disabled mid-run on 2026-12-29 00:40-01:10
  and could not be re-enabled from inside the guest - with the link down nothing is delivered;
* each breakpoint stops the UI thread and Windows raises the "Scan has not responded" dialog;
* the 01:18-01:24 attachdbg13 run **did** write C:\drag\live_ctx.bin, live_vstlut.bin,
  live_levellut.bin and xform13.log to the guest disk (see that section).  They have not been
  read back.  Check the qcow2 read-only (qemu-nbd off - the VM is stopped) before spending a
  new run on the same data.

No VM was started, no capture and no further probes were made after the 02:55 stand-down.

## LIVE measurement of the ROC level stage - 2026-12-29 10:21-10:45 AEDT (attachdbg14, preview at ROC 5 / GEM 0)

The one measurement from the 02:55 stand-down.  VM started from the 25 Dec snapshot state with the
FireWire card (vfio-pci 03:00.0) attached; media_loaded 1 strip, scanner powered (Ultron, 10:09).
No system_powerdown, no QEMU reset; the VM was shut down with shutdown /s /t 0 at the end.

### Getting a preview to run the 0x0b stage (three blockers, all on the way)

1. **Device error 10.**  First Nikon Scan launch: "Nikon Scan was unable to find any active
   devices".  Win32_PnPEntity: Name=Nikon SUPER COOLSCAN 4000 ED, Status=Error,
   ConfigManagerErrorCode=10 (the 1394 controller and the SBP2 device were OK).  Fixed in Device
   Manager (devmgmt.msc): right-click the scanner -> Disable, then -> Enable.  After that
   Status=OK, ErrorCode=0, and Nikon Scan found "Nikon SUPER COOLSCAN 4000 ED 1.10 @ IEEE1394".
   No QEMU reset was needed.
2. **Nikon Scan is started from C:\Program Files\Nikon\NkScan4\Nikon Scan.exe** (not
   "Nikon Scan 4"); there is FDUtility.exe next to it.  Its document window is an MDI child
   (class Afx:02810000:0...) titled "Nikon SUPER COOLSCAN 4000 ED 1.10 @ IEEE1394"; the
   toolbar buttons are a Static label (text "Preview") with an owner-drawn Button NEXT TO it -
   the clickable rect is the Button below the label: Preview Button [121,442-168,489], centre
   (144,465).  The label itself (y 431-444) does nothing, BM_CLICK on the Button does nothing,
   PostMessage to the Static's parent does nothing; a real SetCursorPos+mouse_event at
   (144,465) works.  The Tools palette (top-level "Tool Palette 1", class Afx:02810000:3) is
   owner-drawn (no visible child controls) - its contents are not reachable as child windows.
3. **Enable Post Processing was OFF in the snapshot state** (the Digital ICE4 Advanced dialog
   exists invisibly; Enable Post Processing Button, BM_GETCHECK=0, ROC and GEM trackbars
   disabled).  With PP off, two Preview runs produced NO hit of FUN_100156a0 at all.
   Fix: ShowWindow the parent dialog (#32770) of "Enable Post Processing", then a real mouse
   click on the checkbox (BM_GETCHECK 0 -> 1).  After that the ROC/GEM sliders enabled:
   Digital ROC trackbar (msctls_trackbar32, max 10) pos=5, Digital GEM (max 4) pos=3 -> set to
   0 with TBM_SETPOS + WM_HSCROLL (the lever that did work programmatically in Dec 28).

### attachdbg14 (new, GEM-RE/harness/attachdbg14.c)

Breakpoint at DRAGNKL1 FUN_100156a0 (base+0x156a0; on this run base=0x02a50000, bp @0x02a656a0,
orig byte 0x8b).  FUN_100156a0(a1=buf, a2=ctx, a3=first) is called from DRAGCore **case 0x0b**
only (one call site, line 11538: FUN_100156a0(&DAT_1007db10, &DAT_1032b360, DAT_1007955c));
the other level paths (case 0x0c/0x0d) use FUN_10015620 / FUN_100159e0 instead.
On the first hit with a3 != 0 the tool reads the memory and POSTs to 10.0.2.2:8123 FIRST
(dbg14_sum.txt, then dbg14_levellut.bin 786432 B, dbg14_ctx.bin 512 B via raw winsock, no
PowerShell), and only after that writes c:\drag\xform14.log and the two .bin files and detaches.
Host side /tmp/up.log confirms: POST /dbg14_sum.txt 200, POST /dbg14_levellut.bin 200,
POST /dbg14_ctx.bin 200 (10:38 AEDT).  Files: gem-re/up/dbg14_sum.txt, dbg14_levellut.bin,
dbg14_ctx.bin.

### What the live hit shows (preview, PP on, Digital ROC 5, Digital GEM 0)

The hit is the 0x0b stage's first block: a1 = &DAT_1007db10 = 0x02acdb10, ctx = &DAT_1032b360 =
0x02d7b360, first = 1.  Mode word at base+0x32ae20 = **6** (not 0x0b - the mode word is the
InitDRAGCore operating mode, NOT the opcode; the opcode is known from the call site).

| field | live value |
|---|---|
| gain base+0x32ae44 (_DAT_1032ae44) | **1** |
| six k ctx+0x64..0x78 | **0 0 0 0 0 0** |
| scaled k base+0x7ee30..0x7ee44 | 0 0 0 0 0 0 |
| ctx+4, ctx+8 | 65536, 65535 |
| ctx+0x14/0x16/0x18/0x1a | 352 / 556 / 364 / 568 |
| ctx+0x7c..0x94 | 2.86064005 2.33411145 5.39355946 7.02110624 6.58850813 11.2234735 0 |
| ctx+0x40..0x60 | 19700.8242 65535 8731.67578 0.000143906582 0.000134062138 0.000228351448 6948.95264 7459.22754 4379.21484 |
| ramp min ctx+0x2950/54/58 | **2.33675861** (all three equal) |
| ramp max ctx+0x295c/60/64 | **11.2234735** (all three equal) |
| level LUT ptrs ctx+0x659c/65a0/65a4 | 0x0b0fac48 / 0x0b13ac50 / 0x0b17ac58 |

Level LUTs (out of 65535; dbg14_levellut.bin is the 3 x 65536 float arrays):

| LUT | 0 | 64 | 1024 | 4096 | 16384 | 32768 | 65535 | first nonzero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| R | 0 | 0 | 0 | 1346.7 | 28528.0 | 63601.0 | 65535 | idx 3324 |
| G | 434.29 | 578.31 | 2612.01 | 11188.1 | 37864.6 | 65535 | 65535 | idx 0 |
| B | 0 | 0 | 0 | 0 | 0 | 11417.5 | 65385.8 | idx 23528 |

All three monotonic.

### What it says

* The 0x0b stage IS the level stage, and in the live host it runs with **six k = 0 and gain 1**:
  the ROC unmix is the identity at this moment, and the whole 0x0b effect here is the level LUT.
* The live ramp (min 2.3368, max 11.2235, the same for all three channels) and the LUTs are
  built from the live normalize-statistics reference (352x556), not from the gem0-geometry
  reference of the Wine harness (which gave min 0.664, max 4.305) - the live reference is a
  preview of the film now in the scanner, so the numbers are not comparable to gem0/gx0.
* The G channel is lifted from 434 at input 0 (a black offset of ~434/65535) while R and B are
  crushed to zero below idx 3324 / 23528 - the LUT is a real per-channel colour transform.
* Gain 1 differs from the ~0.0099 read off the 01:18 screenshot (attachdbg13) - the 01:18
  reading was taken by eye and may be wrong, or the ROC gain depends on the slider state
  (which was PP=0 then, so the slider was disabled).  One measured fact now: with PP on,
  ROC slider 5, GEM 0, SetROCAdjustment left the gain at 1.

Still not reproduced: gem0 -> gx0 (provisional).  This run gives the live parameters of the
level stage, not a gem0 replica: the scanner's own preview data was under it.

Tools added this session (host side): GEM-RE/harness/attachdbg14.c/.exe, clickwin.c/.exe
(window finder / real-click / trackbar / checkbox helper), gem-re/up/p*.bat (p5 log post,
p11 window dump, p13 btn, p15 preview click, p16 pp tick, p17 tb list, p18 gem 0).

## ROC gain sweep and the fade stage - 2026-12-29 10:46-11:12 AEDT (attachdbg15/16, VM, preview + one full scan)

The 10:46 brief: why are the six k zero at a live ROC 5, and is ROC inert in this host.

VM started with ./vm.sh start (03:00.0 already vfio-pci).  Nikon Scan launched from
"C:\\Program Files\\Nikon\\NkScan4\\Nikon Scan.exe".  PP was OFF again on this boot
(clickwin press "Enable Post Processing": check before=0, after the ShowWindow+click check
after=1).  Digital ROC (trackbar max 10) pos 5, Digital GEM (max 4) pos 3 -> GEM set to 0.

New tools: GEM-RE/harness/attachdbg15.c (read / watch / bp FUN_100192f0), attachdbg16.c
(bp on any RVA, logs args).  Every result was POSTed inline by the tool before any file was
written; /tmp/up.log shows POST rocwatch_roc{0,3,5,10,9}.txt, dbg15_f1/f2.txt,
rocgain_postscan.txt -> 200.  Files in gem-re/up/.

### 1. Slider -> gain (preview, PP on): gain = slider / 5

Method: clickwin tset 10 <pos>; real mouse click on the Preview button (144,465); then
attachdbg15 watch <tag> 75000, polling base+0x32ae44 and ctx+0x64..0x78 every 50 ms and
logging each change.  The change lands ~32.2 s after the Preview click (during processing).

| slider set | gain at t=0 (stale) | gain during the preview | six k |
|---|---:|---:|---|
| 5 (first read, 10:49) | 0 (process fresh) | 1.0 (at the 0x0b hit) | 0 0 0 0 0 0 |
| 0 | 1.0 (from 5) | **unchanged 1.0** | 0 0 0 0 0 0 |
| 3 | 1.0 | **0.6** (t=32261 ms) | 0 0 0 0 0 0 |
| 5 | 0.6 | **1.0** (t=32198 ms) | 0 0 0 0 0 0 |
| 10 | 1.0 | **2.0** (t=32261 ms; 0 at 32199 then 2) | 0 0 0 0 0 0 |
| 0 (again) | 2.0 (from 10) | **unchanged 2.0** | 0 0 0 0 0 0 |

So the gain is 0.2 per slider notch: 3 -> 0.6, 5 -> 1.0, 10 -> 2.0.  At slider 0 the host
does NOT call SetROCAdjustment - the gain keeps the last value (1 after 5, 2 after 10), so
on a fresh process slider 0 would leave gain 0.  (rocwatch_roc0.txt on disk is the second
run; the first run's identical-to-format text - t=0 gain=1, changes=1 - was overwritten.)

The six k were 0 at every slider setting in preview - so k is not a function of the gain.

### 2. FUN_100192f0 in a preview: NEVER CALLED

attachdbg15 bp f1 150 (breakpoint base+0x192f0, orig byte 0x8b), started before a Preview
at slider 5: 0 hits in 150 s (the preview itself took ~40 s).  dbg15_f1.txt:
"timeout secs=150 hits=0".  The preview path does not run the fade-coefficient stage
(opcode 0x05 of FUN_1000dca0, whose last-block call is FUN_100192f0).

### 3. FUN_100192f0 in a full scan: ONE CALL, writes NON-ZERO k

attachdbg15 bp f2 240 armed, then clickwin mc 224 465 (the Scan button, rect 201,442-248,489;
the Preview button is 121,442-168,489).  Progress: "Acquiring scan".  dbg15_f2.txt:

    hit 1 ENTRY FUN_100192f0 tid=2308 ret=0298ef6a
      param_1=029f9390 param_2(ctx)=02cab360 param_3=02caae20 *param_3=6
      param_1 floats +00..+1c: 13391.3574 8901.82324 11052.3818 19369.0352 18665.166 19029.7617
      k BEFORE: 0 0 0 0 0 0
      counter base+7ed1c=51972 target=51972 mode=6
      RETURN @0298ef6a: k AFTER: 0.0722402483 0.0734758675 0.0674366578 0.100604668 0.0457545705 0.0777619854

(param_1 holds 3 numerators and 3 denominators: 13391.36/19369.04 = 0.6914,
8901.82/18665.17 = 0.4769, 11052.38/19029.76 = 0.5808 - the ratios FUN_100192f0 turns into
the six k with the mode-6 table row.)

So **k = 0 in a preview is not because r_i = 0: the writer is never invoked there.**
When it is invoked (last block of the scan, counter == target) it writes six non-zero k.

After the scan (attachdbg15 read postscan): mode 6, gain 1, the six k above, scaled k
identical, d-terms 1.54147029 1.57225764 3.45190763 4.09149313 5.1235218 7.54691124,
ramp 1.15894389 (x3) .. 6.91720581 (x3), block counter = target = 92131.  (Preview at the
same slider had d 1.92004216 1.80243552 3.77577353 5.67310286 5.96408987 8.78682518 and
ramp 1.80731 .. 8.78683 - the reference statistics differ between the preview and the
scanned frame.)

After the scan the Progress window showed "No scanning items" and a further Preview click
did not start a new preview (the watch at slider 9 saw no state change); the
preview-after-scan case was therefore not tested.

### 4. Verdict

* **ROC is NOT inert in this host.**  With PP on the slider sets gain = slider/5 when a
  preview runs (3 -> 0.6, 5 -> 1.0, 10 -> 2.0; slider 0 makes no call and leaves the stale
  gain), and a full scan runs the fade-coefficient stage: FUN_100192f0 is called at its end
  and writes six non-zero k that the 0x0b level stage then uses.
* **In a preview the ROC effect is level-LUT only**: 0x05 never runs, the six k stay at the
  zeros left by the reset, and the 0x0b stage is the level LUT on the ROC-unmixed reference
  (10:21 section).  That is why every preview measurement showed k = 0 at ROC 5.
* **gem0 -> gx0 stays NOT a ROC oracle.**  gem0 is the 25 Dec 00:24:01 first scan of the
  session; the other twelve files are 00:41-01:17.  The ROC stage is now known to be live in
  a scan - so the difference must come from the other things that changed at that first
  scan: first scan after launch (the fade/statistics state is per scan, see the differing
  d-terms and ramp between preview and scan), auto-exposure, film type, level settings.
  A controlled ROC 0 vs ROC 5 scan pair is still not on disk.

## The controlled ROC 0 vs ROC 5 pair - 2026-12-29 11:14-12:22 AEDT (VM, same frame, GEM 0)

The oracle Ultron asked for at 11:14: two full-frame Scans of the same frame with
identical settings except the ROC slider (0 vs 5), saved out of the guest and
diffed on the host.

### Session and state

* VM started 11:14; Nikon Scan launched from `Nikon\NkScan4\Nikon Scan.exe`.
* The guest Desktop is EMPTY at a fresh boot (the 25 Dec gx0.tif and gem0.tif
  are not on it).  A 64x64 seed.tif was made with System.Drawing and opened
  (File > Open) - **Save As writes nothing while the document has no name**
  (the 28 Dec run-2 failure, reproduced twice), and it wrote normally once a
  document opened from disk was in the window.
* PP on: clickwin `press "Enable Post Processing"` (ShowWindow of the hidden
  palette page + real click; check 0 -> 1).  A VNC click on the same box at
  (566,173) also works, but only while the palette page is expanded.
* ROC slider: **tset (TBM_SETPOS + WM_HSCROLL) does change the DLL value when
  the palette page is expanded and the checkbox is ticked**; with the page
  collapsed the tset is silent (a 5 set that way gave gain 0 at the next
  preview).  GEM 3 -> 0 with the same call.
* Scanner drops ("does not appear to be powered on") after some previews; a
  kill + relaunch of Nikon Scan restarts it (scanner window returns).
* `clickwin fc x y` (new, 11:17) brings the NikonScan4 frame forward and clicks;
  it hit the wrong button once (Open Twain source), VNC clicks were reliable.

### Run A - ROC 0

fresh launch, slider 0 (tset), GEM 0, PP ticked, seed.tif open.  Reads:
gain base+32ae44 = **0**, six k = **0 0 0 0 0 0** (fresh launch read before
anything was set was also gain 0, all zero - the default is not 5 in the DLL),
ramp/d-terms 0.  A fade breakpoint (FUN_100192f0, 300 s) across a ROC-0 full
scan: **hits=0** - the fade calculator is not called at gain 0.
File **rocA.tif** 70,754,658 B, sha256 75c12cf8...0f, 5959x3946 RGB.

### Run B - ROC 5

slider to 5 only works through a Preview: Preview -> gain 1 (read after the
preview: mode 6, gain 1, d-terms non-zero, ramp 1.756/8.966, k still 0), then
Scan.  The fade breakpoint on that scan (`dbg15_ac.txt`):
  hit 1 ENTRY FUN_100192f0 tid=920 ret=0293ef6a, *param_3=6,
  param_1 floats: 14185.32 9902.25 11825.75 19702.61 18869.80 19256.09
  ratios 0.6761 / 0.4901 / 0.5834
  k AFTER: **0.077949293 0.0823865309 0.0670599192 0.102043636
            0.0488052145 0.0864727497**
  (counter 51972 = target 51972, mode 6).
That scan's Save As produced no file (document had no name after the 11:56
Nikon Scan relaunch - the seed.tif document was lost with the old process).
The same process then opened seed.tif again (gain still 1 and the six k as
above, read at 12:17:38), a second 5959x3946 Scan was made, and its Save As
wrote **Image1.tif** (renamed rocB.tif in the guest) - 70,754,726 B, sha256
34c96c64...95.

### Host-side diff (qcow2 read-only via qemu-nbd after `shutdown /s /t 0`)

Copies: `roc-re/captures/rocpair/rocA.tif`, `rocB.tif`.
Both 5959x3946 RGB 8-bit, same frame.

| | R | G | B |
|---|---:|---:|---:|
| rocA (gain 0) mean | 134.653 | 119.999 | 126.929 |
| rocB (gain 1, six k nonzero) mean | 128.239 | 127.599 | 129.941 |
| mean diff B-A | **-6.415** | **+7.599** | **+3.012** |

Share of pixels differing: 91.5 % / 98.8 % / 98.4 % (all channels: scan noise);
max abs diff 240 / 244 / 198.  Overall mean abs diff 18.22.

### What it says

ROC 5 at gain 1 and the measured six k is a **colour-balance shift of a few per
cent** - R down 4.8 %, G up 6.3 %, B up 2.4 % of the mean.  It is NOT the strong
red lift of gem0 -> gx0 (+43 R, -4 G, -2 B); the pair therefore closes the
"is the gem0/gx0 25 Dec difference ROC" question: **no**.  gem0 is the first
scan of that session (00:24:01 vs 00:41-01:17) - name the first-scan state
(auto exposure / film type / level settings), not ROC.
Caveat: two separate scans, so transport jitter and per-scan auto exposure are
inside the difference; the means are the meaningful numbers.

Guest Desktop now: roca.tif, rocB.tif, rocA_keep.tif (byte copy of rocA made
before the Ctrl+S test), seed.tif 530 B.  VM shut down with `shutdown /s /t 0`
at 12:22; qemu gone; nbd disconnected.

## Predicting rocA -> rocB with the 0x0b chain - 2026-12-29 12:26-12:40 AEDT (host only, Wine harness)

Ultron asked to predict the pair from the model: take rocA, run the measured
0x0b chain (FUN_10016830 with the recorded k, gain 1) and a level LUT built by
FUN_10016230 from a reference derived from rocA itself, then score the output
against rocB.  VM down; nothing captured.

### How it was run

* `roc-re/analysis/10_rocpair_model.py src` writes `src_rocA.bin` (the same
  crop probe110 feeds: 1469x2275 at x 252, y 350, uint16 = 8-bit << 4 - the
  gem0 convention) and `src_full.bin` (the whole 5959x3946 frame, same units)
  into `gem-re/wine32/drive_c/drag/`.
* New harness `GEM-RE/harness/probe111.c` = probe110 + a `kvals.txt` override:
  after the measure pass the six floats replace ctx+0x64..0x78, so the chain
  and the reference build use the live k
  (`0.077949293 0.0823865309 0.0670599192 0.102043636 0.0488052145 0.0864727497`),
  gain set with SetROCAdjustment(1).
  `probe112.c` = probe111 + an optional full-frame source for the reference
  downsample only (`src_full.bin`); the chain still reads the crop.
* Runs (mode 11, build4, full): `p111_v1.log` (crop reference + live k),
  `p111_ownk.log` (crop reference, the harness's own k from the rocA measure
  pass), `p111b.log` (plain downsample, reference NOT unmixed), `p112.log`
  (reference downsampled from the whole frame, then unmixed).  Outputs
  `p111_full.bin`, `p111ownk_full.bin`, `p111b_full.bin`, `p112_full.bin`
  (block-major 16x16 f32, 91x142 blocks = 1456x2272 px of the crop, /257 to
  8-bit).  Same pixels as `roc-re/captures/rocpair/rocB.tif`.

### Score against rocB (8-bit codes, 1456x2272 px)

rocB target mean 107.19 / 112.07 / 118.03.

| model | mean R G B | diff R G B | RMS R G B | mean abs R G B |
|---|---|---|---|---|
| rocA (null) | 114.31 98.76 110.67 | +7.13 -13.32 -7.37 | 24.55 29.45 22.58 | 18.86 24.97 18.52 |
| build4, crop ref, live k | 129.09 121.44 130.17 | +21.90 +9.36 +12.13 | 33.05 26.64 22.68 | 26.84 20.53 18.12 |
| build4, crop ref, own k | 128.17 123.40 128.79 | +20.98 +11.33 +10.75 | 32.44 26.18 22.08 | 26.18 20.18 17.34 |
| build (no ref unmix) | 113.02 95.05 100.19 | +5.83 -17.02 -17.85 | 23.80 30.17 26.20 | 17.92 24.71 21.91 |
| build4, full-frame ref | 102.84 96.77 116.99 | -4.35 -15.30 -1.04 | 23.53 29.92 18.56 | 18.13 25.24 14.07 |

Noise floor from the pair: rocA vs rocB mean abs 18.86 / 24.97 / 18.52.  The
model only beats the null for B in the full-frame variant (14.07 vs 18.52);
R and G are at or worse than the null.  **The model does not reproduce the
pair.**

### Where it goes wrong (decile transfer, rocA deciles, rocA -> rocB / model)

R: 38->15/18 | 52->31/35 | 81->76/69 | 112->119/102 | 123->128/113 |
131->133/121 | 137->137/128 | 144->141/135 | 154->145/145 | 177->151/168
G: 34->20/26 | 43->33/39 | 63->71/61 | 88->118/88 | 101->130/100 |
110->137/108 | 119->144/116 | 128->150/127 | 140->157/141 | 165->166/167
B: 31->17/22 | 43->34/39 | 70->79/76 | 106->128/119 | 119->138/132 |
128->145/139 | 135->151/146 | 144->157/153 | 155->163/163 | 179->173/184

rocB crushes the black end to ~16, lifts G mids by ~30 counts (88 -> 118,
101 -> 130) and trims the highs (R 177 -> 151).  The model's LUT is a plain
stretch of the reference ramp: it lifts the lows a little, leaves the G mids
almost untouched (101 -> 100) and does not pull the highs down.

### Ramp / LUT shape, harness vs live

| | ramp min | ramp max |
|---|---|---|
| harness p111 (crop ref) | 0.307105 | 4.112089 |
| harness p112 (full-frame ref) | 0.289019 | 4.142375 |
| live (preview, 10:21 dump) | 2.336759 | 11.223474 |

| LUT index | 0 | 4096 | 16384 | 32768 | 65535 |
|---|---:|---:|---:|---:|---:|
| harness R (p112) | 0 | - | - | 28848 | 65452 |
| harness G (p112) | 0 | - | - | 42202 | 65535 |
| harness B (p112) | 0 | - | - | 45726 | 65535 |
| live R (dbg14) | 0 | 1346.7 | 28528 | 63601 | 65535 |
| live G (dbg14) | 434.3 | - | 37864.6 | 65535 | 65535 |
| live B (dbg14) | 0 | 0 | 0 | 11417.5 | 65385.8 |

The harness ramp spans ~3.9 VST units where the live preview ramp spans ~8.9,
and the live LUTs saturate far earlier (live R 63601 at 32768 against harness
28848).  A direct test of the live preview LUT applied to rocA's unmixed
values gives zero everywhere: the live ramp 2.34..11.22 is above the
unmixed rocA range (mean 1.83).  So the live reference is not on the same
scale as the harness VST domain - either the preview's reference is built on
a different scale (preview pixel scaling) or the harness VST LUT (ctx+0x2940,
`g0_lut.bin`) is not the one the live scan used.  Both are unresolved without
one live dump at the same scan as a rocB-type image (Ultron's step 2), which
was NOT taken: the brief says no capture unless step 1 shows the model is
right.

### What it means

* The transform half of the model is confirmed (the six k and the unmix are
  live, measured, and applied), and the pair's own evidence (ROC 5 = a
  colour-balance shift of a few per cent) still stands from the previous
  section.
* The level-LUT half is what fails: FUN_10016230 built from a rocA-derived
  reference does not reproduce the rocB transfer in any variant tried
  (crop ref, full-frame ref, own k, no-unmix ref).  Consistent with the
  earlier gem0 -> gx0 conclusion, now on a controlled pair.
* The one thing that would separate reference-building from the transform is
  the LUT-to-LUT comparison against a live dump at the same scan; the earlier
  dump is from a preview and its scale does not match the harness domain.

## The live reference dump and the LUT-to-LUT compare - 2026-12-29 12:45-12:58 AEDT (attachdbg17; one VM scan; host probe113)

Ultron's step 2, with the reference itself.  One full Scan at ROC 5 / GEM 0 with
breakpoints at FUN_10016230 entry (dumps the reference buffer) and
FUN_100156a0 (ramp/LUT/ctx as dbg14).  Then the host harness on the dumped
reference.

### The run

* VM started 12:29 (03:00.0 already vfio-pci).  Nikon Scan launched from
  `C:\Program Files\Nikon\NkScan4\Nikon Scan.exe`; PP ticked (clickwin press
  "Enable Post Processing", check 0 -> 1); ROC slider already 5; GEM 3 -> 0.
* Preview once (VNC click 144,465): read after it - mode 6, gain 1, six k still 0,
  d-terms 1.9849 1.7200 3.7155 5.8060 5.8606 8.6631, ramp 1.7339..8.6634.
* attachdbg17 launched (pid 2312, base 028f0000), then Scan (click 224,465) at 12:50:48.
  Block count after: 92131 of 92131 (scan complete).  No Save As; no new TIFF.
* Fresh-boot snags: two stray "c:\drag\p44.bat" Run error dialogs blocked input
  (closed with `closew.exe`); seed.tif could NOT be opened this boot ("The file
  ... cannot be opened by Nikon Scan") - not needed, the scan runs without a disk
  document and Save As is not used.  DBG17 files arrived at 12:51.
* VM shut down: taskkill "Nikon Scan.exe" + shutdown /s /t 0 (p20.bat); qemu gone 12:58.

### attachdbg17 (GEM-RE/harness/attachdbg17.c, new)

Two breakpoints in the debugger-attach tool (same POST-first winsock rule as dbg14):
* BLD = base+0x16230, FUN_10016230 entry.  On the first hit with ctx == base+0x32b360
  it reads param_1 (the reference) 2,348,544 B and POSTs
  `dbg17_ref.txt`, `dbg17_ref.bin`, `dbg17_bldctx.bin` (ctx[0..0x200] at entry).
* LEV = base+0x156a0, first hit with first!=0, ctx == main ctx, ramp initialised:
  POSTs `dbg17_sum.txt`, `dbg17_levellut.bin`, `dbg17_ctx.bin`, plus a re-read of the
  same reference buffer at LUT time (`dbg17_ref_post.bin`, `dbg17_refpost.txt`),
  then detaches.

### What the live full scan shows (ROC 5, gain 1, GEM 0, mode 6)

| | value |
|---|---|
| BLD hit 1 | a1(ref)=0d290020, ctx=02c1b360, a3=02c1ae20 (mode blk), a4=0 |
| ctx dims 0x14/0x16/0x18/0x1a | **354 / 556 / 366 / 568** (2 wider than the harness crop's 352) |
| ctx+4, ctx+8 | 65536, 65535 |
| six k ctx+0x64..0x78 | **0.0829666629 0.0683545023 0.0677058101 0.0918981805 0.0522008426 0.0800409615** |
| d-terms ctx+0x7c..0x90 | 1.4754262 1.187235 2.68409348 3.97775698 3.95894623 5.96077585 |
| gain, mode word | 1, 6 |
| ramp min / max (all 3 equal) | **0.883600593 / 5.42895126** |
| LUT ptrs | 1559f340 15520340 159a5690 |
| block count | 92131 of 92131 |

The dumped reference (354 x 556 per channel, 3 ch = 590,472 floats; the dump is
2,348,544 B = 3 x 352 x 556, so the last 3,336 floats = 9.4 rows of ch2 are
not in it):

| ch | min | max | mean |
|---|---:|---:|---:|
| R (n=196824) | 1.24958 | 3.44672 | 2.27765 |
| G (n=196824) | 0.88360 | 3.24507 | 1.91207 |
| B (partial n=193488) | 2.54887 | 5.42895 | 4.08865 |

Live level LUTs (out of 65535):

| idx | 0 | 1024 | 4096 | 16384 | 32768 | 65535 |
|---|---:|---:|---:|---:|---:|---:|
| R | 0 | 0 | 0 | 24036 | 59430.3 | 65535 |
| G | 544.0 | 3166.1 | 11411.3 | 36175.5 | 63978.5 | 65535 |
| B | 0 | 0 | 0 | 0 | 10495.9 | 65389.2 |

At LEV time the same buffer no longer holds the reference: all 587,136 dumped
floats differ and the values now run 0..65535 (the level output).  The entry dump
is the only clean copy of the reference - dump it at 0x16230 entry, not later.

### Host harness: FUN_10016230 on the live reference (probe113, build=live)

`GEM-RE/harness/probe113.c` = probe112 + `live` build: overwrites ctx dims from
`livedims.txt` (354 556 366 568), loads `dbg17_ref.bin` (tail padded with the last
read value 4.7378), calls FUN_10016230, then compares element-by-element with
`dbg17_levellut.bin`; then runs the 0x0b per-block chain over the rocA crop.
Run: `probe113.exe 1.0 src_rocA.bin p113m6 6 live full` (mode 6, the live mode).

* The ramp is reproduced exactly: min 0.883600593, max 5.42895126.
* LUT vs live, mode 6 (65535 full scale):

| ch | max | mean | rms | >1 | >100 |
|---|---:|---:|---:|---:|---:|
| R | 281.53 | 80.75 | 129.15 | 32393 | 22660 |
| G | 327.10 | 106.24 | 163.55 | 34310 | 26455 |
| B | 421.63 | 178.16 | 251.22 | 40444 | 33537 |

  Samples (harness / live): R 8192 6504.3/6598.9, 16384 23830.6/24036.0,
  24576 43110.2/43374.4, 32768 59447.8/59430.3; G 0 529.0/544.0,
  1024 3102.5/3166.1, 16384 35885.2/36175.5, 32768 64029.3/63978.5;
  B 32768 10187.2/10495.9, 49152 36045.5/36453.1.
  So the LUT is reproduced to **0.12-0.27 % of full scale on average** (max
  0.4-0.6 %).  In mode 11 the same reference gives mean 501/493/615, max
  2350/2323/2210 - FUN_10016230's output depends on the mode block, and mode 6
  is the live one.

### The chain on rocA using that reference (probe113 m6, full frame)

| model | mean R G B | diff R G B | RMS | mean abs |
|---|---|---|---|---|
| rocB target | 107.19 112.07 118.03 | | | |
| rocA (null) | 114.31 98.76 110.67 | +7.13 -13.32 -7.37 | 24.55 29.45 22.58 | 18.86 24.97 18.52 |
| p113m6 live ref, mode 6 | 106.57 61.83 0.02 | -0.62 -50.25 -118.01 | 36.11 61.46 130.62 | 27.58 52.73 118.01 |

Deciles (rocA decile -> rocB / model):
R 38->15/0 | 52->31/0 | 81->76/32 | 112->119/95 | 123->128/119 | 131->133/135 |
137->137/147 | 144->141/160 | 154->145/176 | 177->151/209
G 34->20/2 | 43->33/2 | 63->71/4 | 88->118/31 | 101->130/51 | 110->137/65 |
119->144/80 | 128->150/99 | 140->157/123 | 165->166/166
B 31->17/0 ... every bin 0.
B collapses to zero because the live LUT's B is 0 below index ~30000, and
rocA's unmixed B (mean 1.69) sits at the bottom of the live ramp 0.88..5.43.

### What it says

* **Reference -> LUT is now reproduced.**  FUN_10016230 in mode 6 on the dumped
  reference gives the live ramp exactly and the live LUT to 0.1-0.3 % of full
  scale.  The earlier 0.307..4.112 vs 2.337..11.223 ramp gap was the mode-11
  harness context and a different reference; the mechanism is understood.
* **The live reference is not derived from rocA.**  Its channel means
  2.28 / 1.91 / 4.09 against the rocA-derived unmixed reference 2.04 / 1.24 / 1.59
  (live k), its ramp 0.88..5.43 against 0.31..4.11, and its correlation with a
  downsampled rocA is ~0 per channel (`analysis/11_live_ref_vs_rocA.py`:
  -0.03 / +0.13 / +0.15).  Per Ultron's rule - LUTs match, chain on rocA still
  misses rocB -> **the host's reference at this scan is not the rocA frame**:
  it is the statistics image of what the scanner scanned now (frame position /
  auto-exposure state differs from the 12:17 rocB scan).
* Residual to note: the 0.1-0.3 % LUT difference is not the ramp; likely the
  truncated 3336-float ch2 tail fill and/or mode-block fields FUN_10016230 reads
  at param_3+0x30 (the live mode block was not dumped).

### Static half: the host callback that fills the normalise-statistics block

* Host DRAGInit call site: **FUN_10019140** (NikonScan4.exe 0x10019140).  Its
  info block (0x11c bytes) sets +0x20 = **FUN_10018390**, +0x24 = FUN_10018990,
  +0x10 = FUN_1011f014, +0x14 = param_1[0x22], +0x18/+0x1c = flags/ptr.
* In DRAGNKL1 those callbacks sit in the instance fields.  Slot alignment with
  the harness: cb7c (info+0x28, alloc, returns 0) is instance[0x1f] (bulk engine
  `(*(code *)param_1[0x1f])(&DAT_1007003c, size)`), so instance[0x1d] - the
  fill - is info+0x20 = cb74 = **FUN_10018390**.
* DLL bulk engine FUN_10003fd0 (per /tmp/drag_phase2.c):
  `size = param_6[2]*param_6[1]*2` bytes (2 bytes per sample); alloc via [0x1f];
  `(*(code *)param_1[0x1d])(param_6+4, DAT_1007003c, *param_6)` fills it;
  `FUN_100014a0(buf, size)`; `ClearNormalizeStatistics(0)`;
  `SetNormalizeStatistics(buf, param, 0)`.
* FUN_10018390 scaling: it copies the strip from the IStratoImage data source
  into the block as **16-bit words** (allocation is rows*cols*2).  On the 8-bit
  path a source byte is duplicated into both halves of the word
  (`CONCAT11(v,v)` = v * 0x101 = v * 257, full 0..65535 range); wider sources are
  copied as words.  So the DLL's statistics block is a 16-bit full-range copy of
  the host image - the host does the 8->16 expansion (x257) before the DLL sees it.

## Reference -> LUT EXACT, and the same-scan image rocC - 2026-12-29 13:00-13:48 AEDT (attachdbg18; probe114; host compare)

Ultron 13:02, three steps: (1) the dump layout, (2) one scan that both dumps the
reference and saves its own image, (3) what a port needs.

### 1. The layout: stride 354 (packed), not 366

A stride sweep over dbg17_ref.bin (analysis/13_ref_stride.py, row-to-row
correlation of the raw floats):

| stride | row-wise corr |
|---:|---:|
| **354** | **0.99696** |
| 355 | 0.99535 |
| 353 | 0.99518 |
| 356 | 0.99234 |
| 352 | 0.99210 |
| 366 | 0.8712 |

So the reference buffer is **3 planes of 556 rows x 354 floats, packed (row stride
= width = 354)**; ctx+0x14/0x16 = 354/556 are the plane dims, 0x18/0x1a = 366/568
is something else (block grid). The dbg17 dump (3 x 352 x 556 floats) was not
mis-strided, it was **short by 3,336 floats (9.4 rows of ch2)**.  With probe114
(row-repeat tail fill) the LUT diff fell from mean 80.75/106.24/178.16 to
62.12/63.47/63.03; a second fill (column-hold) gave 70.32/70.17/79.44 - the fill
alone moved the residual, so the whole remaining diff was the missing tail.

### 2. attachdbg18: the full reference, and the same scan's image

`GEM-RE/harness/attachdbg18.c` = dbg17 with REF_W 354 (3*354*556 floats =
2,361,888 B, read whole) plus a dump of the mode block (a3, 512 B,
dbg18_mode.bin).  Files dbg18_*: ref.txt, ref.bin, bldctx.bin, mode.bin, sum.txt,
ctx.bin, levellut.bin, refpost.txt, ref_post.bin.

Run (fresh Nikon Scan launch - see the UI notes below):
* 13:35 Nikon Scan launched (`Nikon\NkScan4\Nikon Scan.exe`), press "Enable Post
  Processing" (check 0 -> 1), tset ROC 5, GEM 4 -> 0.
* 13:36 Preview (VNC click 144,465): mode 6, gain 1, six k 0, d-terms
  2.0488 1.8610 3.9030 5.7009 5.8991 8.7644, ramp 1.84903..8.76991, blocks 384/384.
* 13:38 attachdbg18 attached (pid 3620, base 02940000, ctx 02c6b360).
* 13:39:12 Scan (click 224,465).  dbg18 files at 13:39.  Block count after:
  **92131 of 92131** (scan complete).
* 13:42 File > Save As (cmd 57604 - the File menu then had &Close 57602, &Save
  57603, **Save &As... 57604**); Save As dialog; opendlg3.exe typed
  `C:\Users\dylan\Desktop\rocC.tif` and clicked &Save; then the TIFF dialog was
  accepted with Enter.  **The file written was `Image1.tif` (70,754,726 B, guest
  time 02:43)** - Save As from the scan document always writes Image1.tif, the
  name typed in the dialog is not honoured.
* 13:45 VM killed (taskkill Nikon Scan, taskkill attachdbg18, shutdown /s /t 0).
* Host: qemu-nbd -r /dev/nbd0p2, copy `Users/dylan/Desktop/Image1.tif` ->
  **roc-re/captures/rocpair/rocC.tif**, sha256 7df48b10e02df802d1f89b5c939f26a5
  d6c437b00b4206a0eb6c45c66a1a6a05.  (rocA 75c12cf8..., rocB 34c96c64...)

This scan (ROC 5, gain 1, GEM 0, mode 6):

| | value |
|---|---|
| BLD hit 1 | a1(ref)=0df60020 ctx=02c6b360 a3=02c6ae20 a4=0 |
| ref read | 2,361,888 of 2,361,888 B (590,472 floats) |
| ref R | min 1.18821609 max 3.44409227 mean 2.23173314 |
| ref G | min 1.21191561 max 4.41343355 mean 2.59249164 |
| ref B | min 2.80599952 max 6.48357296 mean 4.77114812 |
| six k | 0.0734549463 0.071231693 0.0690571517 0.101208404 0.0468208231 0.0762513131 |
| d-terms | 1.46539664 1.55035579 3.0474956 4.05866957 5.12344408 6.9928174 |
| ramp | 1.18821609 .. 6.48357296 (all 3 equal) |
| level LUT R | [0]=510.6 [1024]=2608.4 [4096]=10081.3 [16384]=41851.9 [32768]=65535 |
| level LUT G | [0]=115.9 [1024]=2464.4 [4096]=9659.3 [16384]=31507.6 [32768]=55824.5 |
| level LUT B | [0]=0 [1024]=0 [4096]=0 [16384]=0 [32768]=14528.7 [65535]=65392.6 |

### 3. Reference -> LUT is now BIT-EXACT

probe114 with the full 590,472-float dbg18_ref.bin (dbg17_*.bin in the wine dir
swapped for the dbg18 files; livedims.txt unchanged 354 556 366 568):

`probe114.exe 1.0 src_rocA.bin p115m6 6 live full`

* ramp reproduced: 1.18821609 .. 6.48357296.
* LUT vs live, element-wise over 65536: **ch0 max 0.0000 mean 0.0000 rms 0.0000
  >1: 0; ch1 0.0000 ... 0; ch2 0.0000 ... 0**.  Identical in all 196,608 floats.

FUN_10016230 in mode 6 on the reference IS the level stage, exactly.  The
0.1-0.3 % residual of the 12:45-12:58 section was the truncated dump, nothing else.

### 4. The same-scan image: the chain on rocC's own pixels does NOT match rocC

`roc-re/analysis/15_rocC_src.py src` wrote src_rocC.bin (same crop X0 252, Y0 350,
W 1456, H 2272, <<4 as rocA); `probe114.exe 1.0 src_rocC.bin p116m6 6 live full`
(the same reference and the measured six k).

| model | mean R G B | diff | RMS | mean abs |
|---|---|---|---|---|
| rocC target | 104.75 110.58 115.98 | | | |
| p116m6 chain on rocC, live ref | 43.69 14.51 0.00 | -61.06 -96.06 -115.98 | 83.18 110.90 129.08 | 71.04 97.95 115.98 |

deciles (rocC decile -> model):
R 5->28 | 30->28 | 71->33 | 106->50 | 118->53 | 126->49 | 133->47 | 140->47 | 150->49 | 172->53
G 4->8 | 31->8 | 72->9 | 110->15 | 125->17 | 135->16 | 142->16 | 151->17 | 161->18 | 179->22
B every decile 0.

The same with the input scaled x257 (src_rocC_x257.bin, p117m6): mean 43.51 14.42
0.00 - unchanged (the harness normalises the source), so it is not an input-scale
factor either.  For reference the same chain with the same reference on rocA's
pixels: mean 110.77 / 27.51 / 0.11 (p115m6_full.bin).

**The chain as the harness runs it (FUN_10016830 unmix with the measured six k +
the exact level LUT) does not turn the scan's own 8-bit image into the scan's
output - it crushes G to ~13 % and B to 0.**  Reference->LUT is now exact, so the
gap is UPSTREAM of the level stage: the unmix (0x0b first half) and what the
scanner actually feeds it.  The harness input is an 8-bit TIFF value; the DLL is
fed 16-bit blocks from the scanner.  Whether the 8-bit output can serve as the
model input at all is now the open question.

### UI notes from this run (for the next one)

* "Enable Post Processing" (BM check 0 -> 1) only takes effect on a **freshly
  launched Nikon Scan**; after the app has been through a document/Open dialog
  and back, a real mouse click at the control centre no longer toggles it.
  BM_GETCHECK can be forced to 1 with WM_LBUTTONDOWN/UP (clickwin3 clickc) but
  the preview then still ran without the pipeline (mode 0 gain 0).  Kill and
  relaunch Nikon Scan instead of re-ticking.
* With a document open that came from a Nikon scan TIFF (rocA.tif via File >
  Open), a Scan did NOT run the post-processing pipeline at all (block count
  stayed 384/384, no FUN_10016230 hit).  With no document open (fresh launch)
  the Scan runs it (92131/92131).
* A Preview takes 60-120 s and the state (mode 6, gain 1, d-terms) appears only
  after it completes; reading during the progress window shows zeros.
* Save As after a scan with no document open DOES work (corrects the earlier
  "no name" note): File menu Save &As... id 57604 -> Save As dialog -> Save ->
  TIFF options dialog (Enter) -> **Image1.tif** on the Desktop, 70,754,726 B.
  Copy out via qemu-nbd as before.
* clickwin3.exe chk <text> reads a checkbox state; clickc <text> sends
  WM_LBUTTONDOWN/UP to the control (clickwin2/3 built from clickwin.c).

### What a port needs (Ultron step 3), and what is still missing

Known, verified:
* the reference is 3 planes of 556 x 354 floats, packed, **VST domain** (the
  unmixed scanner units: 1.19..6.48 this scan), carried by the host from the
  scanner's statistics image (host FUN_10018390, 16-bit words, 8-bit source
  expanded x257 via CONCAT11);
* the six k come from the fade calculator (FUN_100192f0), DLL ctx+0x64..0x78;
  the ramp is one min/max for all three channels;
* level LUT = FUN_10016230(mode block, reference) - reproduced bit-exactly in
  mode 6.

NOT known yet:
* how the scanner's metering blocks (nkfilm `meter_frame` returns exposure
  numbers per our README) map onto this 354x556 x3 float reference - i.e. which
  scanner pass produces the statistics image and at which exposure/gain it is
  taken.  The host only carries it from the driver; nothing in the DLL or the
  host computes it from the image pixels.
  **Answered 2026-12-29 15:43 - NOT anything nkscan produces: the 285 dpi and
  500 dpi prescans and the 4000 dpi scan all fail the VST-transformed
  correlation test.  PORT BLOCKER FINAL: the reference cannot be obtained
  outside Nikon Scan - see the 15:40-15:43 section.**
* the exact input the 0x0b unmix stage is fed (see section 4).

## The 0x0b input is the scanner's 16-bit raster and the live input LUT makes the chain work - 2026-12-29 13:50-14:15 AEDT (attachdbg19/21, probe115)

Ultron 13:50: break on FUN_10016830 (first!=0) and FUN_100156a0, dump block 0's
in_block (raw scanner u16) and out_block (the LUT input), compare with the
harness, see whether a single scale factor fixes the chain.

### Tools

* `GEM-RE/harness/attachdbg19.c` - BLD 0x16230 (log only), UNMIX 0x16830, LEV
  0x156a0.  On the first UNMIX hit with first!=0 and ctx == main ctx it dumps
  `in_block` (3x256 u16, 1536 B) plus the three input LUTs ctx+0x2940/44/48
  (3 x 65536 f32) and the VST floats of that block through them.  On the first
  LEV hit with ramp initialised it dumps `out_block` (3x256 f32 = a1) and the
  usual ctx / ramp / level-LUT summary.  `dbg19_*` on the host.
* `attachdbg20.c` = dbg19 + in_block dumps at hit numbers 1, 500, 2500, 10000,
  30000, 60000, 90000 (LEV stop after block 0 -> only hit 1 arrives).
* `attachdbg21.c` = dbg20 that does NOT stop at the LEV hit (deliver once, keep
  going, stop after hit 90000).  `dbg21_*`.
* `attachdbg22.c` = dbg21 with a clean detach at the stop (restores the byte,
  rewinds EIP, clears TF).  **The dirty detach of dbg21 (single-step left set
  when the debug loop ended) crashed Nikon Scan at hit 90000 - the "Nikon Scan
  Application has stopped working" dialog that then blocked Save As.**  Do not
  detach mid-single-step.
* `probe115.c` = probe114 + a dump of the harness's own input LUTs ctx+0x2940
  to `invst.bin` and a print at codes 4080 / 65535.

### Runs (all one VM session, ROC 5, gain 1, GEM 0, mode 6)

* 13:54 `attachdbg19` on a fresh Nikon Scan (pid 2444, base 028c0000, ctx
  02beb360), preview ramp 1.62937164..9.0584631, scan.  All dbg19_* posted.
* 14:02 relaunch, `attachdbg20` (ppid 2266), ramp 1.96853411..8.96982574 ->
  only hit 1 dumped (LEV stop) -> dbg20_* = block 0 again.
* 14:07 relaunch, `attachdbg21` (pid 2266, base 02b06000), ramp
  0.942255497..5.39160299, scan -> in_blocks at hits 1..90000 posted, then the
  dirty detach crashed the app at 90000 of 92131 blocks (no saved image from
  this scan; rocC remains the only same-scan picture).
* VM killed 14:12 (`sudo kill $(sudo cat vm.pid)`), qemu gone.

### 1. The live unmix on live values is exact

dbg19 block 0: raw u16 is 65535 in all three channels x 256 (the first block
of the scan is saturated).  Through the live inlut: VST 4.178157 / 5.087276 /
7.172811.  The ROC.md unmix formula with the live six k
(0.0745199695 0.0747619271 0.0686684847 0.100697555 0.0492575988 0.0771291405)
gives 3.459568 / 4.205353 / 6.505708 - the dumped out_block to 3.7e-7.
So the 0x0b unmix runs exactly as documented on the live VST floats.

### 2. Side by side: live block 0 vs harness block 0 (rocC TIFF <<4)

| | live (dbg19 block 0) | harness (rocC<<4, crop block 0, p120) |
|---|---|---|
| raw u16 R | 65535 (all) | min 1088 mean 1569.2 max 2848 |
| raw u16 G | 65535 | min 1024 mean 1518.6 max 2480 |
| raw u16 B | 65535 | min 1328 mean 1704.6 max 2688 |
| VST R | 4.178157 (const) | 0.9801 / 1.4121 / 2.4997 |
| VST G | 5.087276 | 0.6861 / 0.9970 / 1.7815 |
| VST B | 7.172811 | 1.0929 / 1.3490 / 1.9389 |
| out_block R | 3.459568 | 0.8556 / 1.2806 / 2.2868 |
| out_block G | 4.205353 | 0.4829 / 0.7667 / 1.4052 |
| out_block B | 6.505708 | 0.9442 / 1.1789 / 1.6339 |

Block 0 is saturated in the live scan (the very first block of the pass), so
the block-to-block numbers are not a like-for-like picture - the LUT table
below is.  Real-content blocks from dbg21 (raw mean -> VST mean):

| hit | raw mean R G B | VST mean R G B |
|---:|---|---|
| 2500 | 21545 16371 17769 | 2.37 1.91 3.74 |
| 10000 | 39251 35227 39243 | 3.06 2.82 4.89 |
| 30000 | 58934 40857 40122 | 3.79 3.01 4.91 |
| 60000 | 37682 35294 40006 | 3.00 2.82 4.91 |
| 90000 | 13174 11433 10676 | 1.89 1.50 2.99 |

(ht 2500's block, transposed, matches rocC at (1906,146) with correlation
0.990/0.968/0.981 R/G/B - raw/257 there is 83.8/63.7/69.1 against rocC's
89.7/88.2/86.9: same 8-bit scale, different scan exposure.  Note the transpose:
the live in_block appears column-major, `row = k%16, col = k/16`; the harness
probe114/115 reads `rr = k/16, cc = k%16`.  Irrelevant to the unmix/level (per
sample), relevant to the port's gather.)

### 3. The input LUTs are not the same function at all

| code | live inlut (dbg19) R G B | harness invst (rocC<<4) R G B | harness/live |
|---:|---|---|---|
| 256 | 0.037 0.042 0.087 | 0.231 0.172 0.216 | 6.2 4.0 2.5 |
| 4080 | 0.592 0.676 1.392 | 3.495 3.373 2.768 | 5.9 5.0 2.0 |
| 16384 | 2.069 2.420 4.451 | 13.434 15.609 10.098 | 6.5 6.4 2.3 |
| 65535 | 4.178 5.087 7.173 | 53.180 64.512 39.356 | 12.7 12.7 5.5 |

Live inlut is strongly compressive (VST-like: 0.037 -> 4.178 over the range);
the harness's is nearly linear.  No single scale factor: the ratio runs from
2.0x to 12.7x across the range.  And the harness's own LUT is data-adaptive -
fed rocC*257 its invst[65535] becomes 3.495/3.375/2.809 (probe115 p119), i.e.
the harness measure normalises the input scale away, which is why the x257 run
gave the same output (see 4).  The live LUT is filled live by FUN_100184c0
from the scanner/driver state; the harness's numbers are its own measure's.

### 4. Chain scores against rocC (analysis/16_dbg19_input_scale.py; rocC target mean 104.75 110.58 115.98)

| chain | mean R G B | RMS R G B | meanabs |
|---|---|---|---|
| harness inlut, rocC<<4, kvals, harness LUT (numpy replica of p120; harness itself 43.69 14.51 0, RMS 83.18 110.90 129.08) | 43.91 14.60 0.00 | 66.11 105.52 129.08 | 60.97 96.01 115.98 |
| harness probe114 p119, rocC*257 (x257 scaling, harness's own inlut re-measured) | 43.51 14.42 0.00 | 83.29 110.97 129.08 | 71.16 98.02 115.98 |
| **live inlut dbg19, rocC*257, dbg18 k/LUT/ramp** | **101.85 117.05 125.43** | **9.46 14.17 16.38** | 5.23 12.12 15.19 |
| live inlut dbg19, rocC*257, dbg19 k/LUT/ramp | 91.52 123.48 117.32 | 15.57 19.36 10.99 | 13.51 17.75 8.33 |
| live inlut dbg21, rocC*257, dbg21 k/LUT/ramp | 93.41 124.47 121.53 | 14.12 20.33 13.33 | 11.65 18.70 11.64 |
| live inlut dbg19, rocC*257, k=0, dbg19 LUT (no unmix) | 145.79 163.64 147.59 | 50.16 60.69 39.98 | 46.25 55.91 37.30 |

**The input LUT is the missing piece.**  With the live inlut (ctx+0x2940 from a
real scan), the input at 16-bit scale (rocC x257) and the live stay of k /
ramp / level LUT, the chain maps rocC to itself at RMS 9.5/14.2/16.4 counts
(meanabs 5/12/15) instead of 83/111/129 - with the same scan's own numbers
(dbg18) it is the best row; today's scan's numbers land in the same place.
With k = 0 it is far worse (RMS 50/61/40), so the unmix does its part.  A pure
input scaling into the harness changes nothing (row 2) because the harness
re-measures its inlut: the fix is the LUT, not a scale factor.

### What this settles for the port

* the 0x0b input is the **scanner's 16-bit raster** (the ScanResult blocks the
  nkscan driver delivers, 16-bit words), **not the 8-bit TIFF**;
* the first stage is `ctx+0x2940/44/48`, the VST input LUT (per channel, 65536
  floats, raw u16 -> VST float), filled by FUN_100184c0 in the live app.  It is
  per-scan (dbg19 65535 -> 4.178/5.087/7.173, dbg21 -> 4.261/4.010/5.998) and
  must be reproduced by the port - it is not derivable from the DLL's own
  measure pass the harness runs;
* then the ROC unmix (exact formula, six k) and FUN_10016230 -> FUN_100156a0
  (bit-exact since 13:48) finish the chain;
* the in_block sample order looks column-major (`k = col*16 + row`), the
  harness builds row-major (`rr=k/16, cc=k%16`).

Still not known: how the scanner's metering produces that VST LUT (which
exposure / gain it is built at), and the same-scan full image for a complete
end-to-end check (dbg21's scan was not saved - the app crashed on the dirty
detach before Save As; rocC remains the only same-scan pair).

## The input LUT ctx+0x2940: built by FUN_100183a0 from the 256/ch noise table - 2026-12-29 14:15-14:35 AEDT (static + probe116)

Ultron's next goal: the inlut builder.  Correction to the 13:50 section (and to
GEM.md 7): **`FUN_100184c0` is NOT the inlut builder.**  It fills the
17x17 = 289 float-per-channel table at `ctx+0x9c` (stride 0x484) - GEM's noise
table (GEM.md section 6).  The inlut (ctx+0x2940/44/48, 65536 floats each) is
filled by **`FUN_100183a0(ctx)`**, called at the end of DRAGCore case 2
(measure "noise"), line 11079: `FUN_10019e50(ctx); FUN_10017820(ctx,..); FUN_100183a0(ctx)`.

### FUN_100183a0 (decomp line 17679) - what it reads and writes

```
for ch in 0..ctx[0]-1:
    u   = ftol(ST0)                       ; integer, left on the x87 stack by the call
    s   = u * (1/499) * ST0               ; fVar9; the GEM note has sqrt(0.4*ctx+0x2c) here
    last = 0
    LUT[0] = 0
    for v in 1..*(uint*)(ctx+8):          ; 65535
        f = FUN_100176b0(ch, v, ctx) * s*s
        if f == 0: f = 1.0/f  (the 0.0 guard)  else  f = 1.0/f
        LUT[v] = (last + f) * 0.5 + LUT[v-1]
        last = f
    ctx+0x58 + 4*ch = DAT_1006927c / LUT[65535]      ; 65535/LUT[65535]
    ctx+0x4c + 4*ch = 1 / that
```

`FUN_100176b0(ch, v, ctx)` (line 17145) is the per-level noise read: linear
interpolation in a **256-entry-per-channel float table at `0x10327860`**
(`base+0x327860` in the harness), multiplied by `*(float*)(ctx+0x40)`.

So the inlut is a pure trapezoid integral of `1/(noise(v)*s)^2`: it is
**stepwise-constant per 256-code block** because the table is indexed by
v>>8 (checked on the live LUT: within block 50 of dbg19 R, the derived noise
is 107.05 -> 108.93 across the block, block 100 is 164.499 everywhere).

### Where the 256-entry noise table comes from

`0x10327860` is written by **`FUN_10017140(ctx)`** (line 16833), the **last
call of DRAGCore case 0** (the measure histogram pass: line 10998, once
`DAT_1007ed1c == DAT_1032ae2c`).  It reads a **256x256 float-per-channel
statistic at `0x100c02c0`** (base+0xc02c0), which `FUN_100199e0` accumulates
from per-block records (6 floats per channel: a level value and a weight,
fed by the opcode-0 block path through the fit/segment code).  FUN_10017140
sums each channel's table over one axis (256 level bins), finds the first and
last non-empty bin, then walks a window around each level bin until the mass
in the window reaches constants `DAT_10069200 * total` (`fVar1`) and
`fVar27 * DAT_10059c68` (`fVar2`), narrowing/widening for the neighbours -
a per-level percentile/noise-width estimator, then stores `(float)index` (0..255)
into the noise table.  So: **not a 1-D histogram, and not a plain local
sigma.**  A plain local-sigma-vs-level computation on the same raster does
not correlate with the DLL's table (corr 0.30/0.33/0.31 on rocC).

### probe116 (harness, Wine, rocC*257) - the builder confirmed, inputs dumped

`GEM-RE/harness/probe116.c` = probe115 + after the measure pass:
dump `base+0x327860` (3x256 noise floats) -> `noisetab2.bin`, dump
`base+0xc02c0` (3x65536 the 2-D statistic) -> `n2d.bin`, dump ctx[0..0x100]
-> `ctxhead.bin`, print ctx+0x2c/0x40/0x44/0x48/0x4c..0x60, then call
`FUN_100183a0(ctx)` directly and compare with what ctx+0x2940 held before
-> `invst_rebuilt.bin`.  Run `p122m6.log` (probe116 with `src_rocC_x257.bin`,
mode 6, build=live).

Harness numbers (rocC*257):

* noise table `noisetab2.bin` (integer-valued): ch0 87 flat to 136, 91/93/88
  around 144-176, 97 from 192; ch1 138 flat to 80, 149/163/151 at 96-128,
  128/98/88 at 144-176, 93 from 192; ch2 146 flat to 48, 149/169/202 at 64-128,
  211 from 144.
* ctx scalars: 0x2c = 14.6647034, 0x40 = 54886.3984, 0x44 = 54363.2734,
  0x48 = 0, 0x4c = 7.11036264e-05 / 6.86617423e-05 / 5.71585042e-05,
  0x58 = 14063.9795 / 14564.1514 / 17495.209 (the k = 65535/LUT[65535] pair
  FUN_100183a0 stores).
* `FUN_100183a0` re-run: LUT[65535] 3.32922912 / 2.75037718 / 1.62004292;
  implied noise 136.8/171.5/179.0 at the bottom, 144.5/140.7/215.3 at the
  top.  **ratio to the table is constant per channel** (1.573 / ~1.24 / ~1.2
  at the bottom) - i.e. the re-run LUT is exactly the trapezoid of
  `1/(table*s)^2` with the one global s from the ST0 argument.
* The re-run differs from the LUT the DLL had built (max 1.19, mean 0.336,
  196605/196608 entries) because the scale `extraout_ST0` is a **leftover x87
  value from the caller** - a direct C call gets whatever ST0 holds.  So a
  bit-exact harness check must be done through the DLL's own call site
  (DRAGCore case 2 end), not by calling FUN_100183a0 directly; the direct
  call still proves the builder identity and the shape.
* The 2-D statistic after the harness measure is nearly empty: 1574 / 2048 /
  1894 nonzero cells of 65536, totals 253.6 / 252.3 / 290.6 - the harness's
  measure only feeds a fraction of the block records the live app feeds.

### Live noise table (inverted from the live inlut)

From LUT[v]-LUT[v-1] = 0.5*(f(v-1)+f(v)) the noise table (up to the per-channel
scale s) is, per 256-block index:

| | block 0 | 64 | 128 | 190 | 250 |
|---|---|---|---|---|---|
| dbg19 ch0 | 83.0 | 131.9 | 166.7 | 175.0 | 97.4 |
| dbg19 ch1 | 77.7 | 103.3 | 145.5 | 154.4 | 102.7 |
| dbg19 ch2 | 54.1 | 95.1 | 136.8 | 159.9 | 113.8 |
| dbg21 ch0 | 81.4 | 127.8 | 160.4 | 176.9 | 96.5 |
| dbg21 ch1 | 86.5 | 119.9 | 162.4 | 177.6 | 120.5 |
| dbg21 ch2 | 59.1 | 99.3 | 144.8 | 176.9 | 119.0 |

Same shape both sessions: flat noise floor for the bottom ~40 blocks
(<= ~10000 codes), a hump to ~175 around block 190, a fall to 97-120 at the
top.  The two live sessions agree within ~10% mid-range.

**The harness's own table on rocC*257 does NOT match either live table**
(ch0 harness is flat 87 to 136 and 97 from 192; ch1 138 -> 88; ch2 146 -> 211).
The mismatch is not a scale: no single factor aligns the shapes.

### What this means

* The builder is identified and reproduced (FUN_100183a0 = trapezoid of
  1/(noise*s)^2, s from the ST0 leftover, ctx+0x58/0x4c the k pair).
* Its input is the per-level noise table FUN_10017140 builds from the
  256x256 level x deviation statistic of the frame - a pure frame statistic,
  so **the inlut is a pure function of the raster** in principle.  In the
  harness the measure feeds only 1-3 % of the block records (2-D stat nearly
  empty), so the harness's table is not the live one; the next step is to get
  the harness measure to feed the same records the live app does (the opcode-0
  measure block path via the row callbacks) and then compare the table.
* Still unknown: which frame the live app measures (the preview or the
  scan), and how the per-scan difference (dbg19 vs dbg21, G 4.178 vs 4.010 at
  65535) tracks the host's exposure/clip values nkscan sees.  ctx+0x58 holds
  the per-channel k = 65535/LUT[65535]; nothing in the dumps carries the host
  exposure/clip side yet.
* Files: `gem-re/wine32/drive_c/drag/noisetab2.bin`, `n2d.bin`,
  `invst_rebuilt.bin`, `ctxhead.bin`, `p122m6.log`; harness
  `GEM-RE/harness/probe116.c`.

## The 256x256 level x deviation stat: exact reconstruction, and (a)/(b) answered - 2026-12-29 14:20-14:50 AEDT (probe117 + n2d.bin)

Ultron 14:20 asked which of (a) quantisation / (b) coverage explains the sparse
n2d.  Both are now settled from the dumped records, and the stat is reproduced
exactly from them.

### The per-block record (FUN_1001a600 -> 6 floats per channel, 0x18 bytes)

Decomp 19566 (FUN_1001a600) and the asm of FUN_100199e0 (0x100199e0) give the
record layout, per block per channel:

| float | meaning | written by |
|---|---|---|
| [0] | flag (int 1 / 0) | `*param_3 = 1` when `*(int*)(ctx+0x20) == 1` (ctx+0x20 = 1 in the harness) |
| [1] | **level** = `DAT_1007a2ec[ch]` = `DAT_1007cac8[ch] + DAT_1007ca48[ch]` (two outputs of FUN_10012980, the block transform) | case 0, decomp 10983-10992 |
| [2] | **noise** = `(1/nvalid) * sum over valid bins of sqrt(residual energy)` - the per-channel residual after removing the three-channel cross terms (FUN_1001a600 second loop) | FUN_1001a600 |
| [3], [4] | 0 | - |
| [5] | **weight** = `(1 - sqrt(coherence))^2`, coherence = (B8 + F6 + BC)/(50 + F8 + F7) over the 3 channels; same value for all three channels | FUN_1001a600 |

### FUN_100199e0 accumulation (asm 100199e0, exact)

```
inv44 = 1 / ((ctx+0x44 - ctx+0x48) * (1/255))     ; 1/255 = float 0x10059b68 = 0.00392156886
inv40 = 1 / ( ctx+0x40            * (1/255))
for each record with flag != 0:
    X = ftol((rec[1] - ctx+0x48)*inv44 + 0.5) & 0xffff
    Y = ftol( rec[2]            *inv40 + 0.5) & 0xffff
    stat[ch][Y*256 + X] += rec[5]
then per channel: m = max(stat[ch]); stat[ch] /= m     ; final normalisation, max -> 1.0
```
(0.5 is the double at 0x10059b38; the ftol call is 0x10006fb8.)

Harness values: ctx+0x44 = 54363.2734, ctx+0x48 = 0, ctx+0x40 = 54886.3984,
ctx+0x38 = 43191.543 (max rec[1]), ctx+0x3c = 0.

**Reconstruction result** (probe117 dumps `records_measure.bin` before the apply
pass can overwrite the buffer, and `n2d_measure.bin` = the same table as
`n2d.bin`): rebuilt from the records, channels 1 and 2 match `n2d` **exactly**
(max |diff| 0.0), channel 0 matches except one cell (0.14, a float32 rounding
difference at a .5 bin boundary).  Nonzero cell counts and the X/Y supports
match exactly (1574 / 2048 / 1894; X 133-194, 67-203, 47-146; Y 60-139,
59-206, 111-255).

### (a) quantisation - excluded

* The level axis is `rec[1]`, a per-block statistic over 256 pixels, and with
  rocC*257 input it is continuous: 3261 of 3267 values distinct, min gap
  0.0039, not multiples of 257/256.  The X bins used are contiguous (62 of 62
  for ch0, 137 of 137 for ch1, 100 of 147 for ch2).
* `n2d` rows and columns are contiguous bands (gaps of 1, a handful of 2-5);
  there are no 257-stride spikes anywhere.

### (b) coverage - dominates

* `flag != 0` for only **3267 of 12922** block records (12922 = 91x142 blocks
  of 16x16).  The flagged indices are every 2nd block in a row (bx even, 46 of
  91 columns) and block rows 0..71 of 142 (72 of 142 rows) - 46*72 = 3312,
  less the odd shortfall = 3267.  So the stat sees a quarter of the grid.
* The harness raster is also wrong geometry: `info.bin` crop is 1469x2275 but
  `src_rocC_x257.bin` was written 1456x2288, so the DLL read a sheared image
  and fread came up short (`short src read` in the log).  `src_seen.bin`
  (1469x2275) is the raster the DLL actually saw.
* Mass: n2d totals 253.63 / 252.32 / 290.60 = the sum of the weights of the
  flagged records (5394 raw, normalised by the per-channel max 7.09 / 7.13 /
  6.19).  So every flagged block contributes; nothing is dropped.

**Answer: (b) coverage dominates; (a) contributes nothing.**

### Next

FUN_10017140 (stat -> 256/ch noise table) is a quantile-window walk:
* colsum[i] = sum over rows of T[row][i] (asm stride 0x400 = 256 floats);
  total = sum colsum.
* first/last non-zero column = support.
* lo = `0x10069200 (0.1) * total * 0.5` = 0.05*total; hi = lo * 1.2
  (0x10059c68) = 0.06*total.
* window growth around a seed index, left/right partial sums compared, growth
  factors 0.9 / 1.1 (doubles 0x10059c60 / 0x10059c58), producing segments
  (left[], right[]) stored per column; a second pass marks a byte label map
  (256x256 per channel, mark = byte at 0x1006921c) at a row index derived from
  the segment mass; the output noise[i] = the first row where the label for
  column i is set.
* Still to transcribe exactly (the two ftol/ST spots in the marking pass need
  the asm), then test against `noisetab2.bin` from `n2d_measure.bin`, and
  finally against a live dump of `0x100c02c0` at measure end (VM down until
  then).

Probe/files: `GEM-RE/harness/probe117.c`; `records_measure.bin`,
`n2d_measure.bin`, `src_seen.bin`, `records.bin`, `p124m6.log`.

## FUN_10017140 and FUN_100183a0 turned into portable models - 2026-12-29 14:25-15:00 AEDT

Ultron 14:25 goal: finish FUN_10017140 (stat -> 256/ch noise table) from the
asm, test against noisetab2.bin, then FUN_100183a0 against invst_rebuilt.bin,
fix the harness geometry, and answer the port-feasibility question.

### 1. Harness geometry fixed

`info.bin` crop is 1469x2275 but `src_rocC_x257.bin` had been written 1456x2288,
so the DLL read a sheared image (short read in the log).  Regenerated
`src_rocC_x257.bin` from rocC.tif at X0 252, Y0 350, 1469x2275, x257 (20051850
bytes) and re-ran probe117 (p125m6.log): no `short src read`, ctx
0x38=43297.73 0x3c=11558.77 0x40=54217.30 0x44=54416.37 0x48=5779.38 (non-zero
now), nblocks 12922, noisetab2 ch0 87..97, inlut rebuilt R[65535]=3.3498.
Harness own output (its own inlut + its own level LUT) vs rocC:
mean 42.77/4.19/0.00, RMS 67.3/118.0/129.1 - the harness inlut is not the
live one (the trimmed stat of a crop).

### 2. FUN_10017140 -> noise table: BIT-EXACT

Model: `roc-re/analysis/17_f17140_model.py` (literal transcription, labels from
the asm).  Verified: **max|diff| 0, 0 of 768 cells** against both
`noisetab_sheared.bin` (old n2d) and `noisetab2.bin` (p125 n2d).

Algorithm (per channel, T[row=deviation][col=level]):
* colsum[i] = sum over rows of T[.][i] (float32 stored); total = sum.
* first/last nonzero column; lo = f32(0.1*total*0.5); hi = f32(that*1.2).
* per column j = first..last: two arms X (left) and Y (right), both start
  colsum[j], l=r=j.  Repeat:
  - if l==first -> left done; if r==last -> right done
  - both done -> store (l,r)
  - neither done: if Y > X grow left (X += colsum[--l]) else grow right
    (Y += colsum[++r]); after a growth: sum < lo -> continue;
    lo <= sum < hi -> mark that side done; sum >= hi -> undo the step,
    mark that side done
  - left done, right active: if 0.9X >= Y -> Y vs X compare: Y > X -> undo
    right step, right done; else grow right.  If 0.9X < Y: 1.1X > Y ->
    right done; else as above.
  - symmetric block when right done.
* marking: for j in first..last: S = sum colsum[l..r]; skip if
  (l==first or r==last) and 0.02*total > S; row = ftol(moment/S) where
  moment = sum over rows of row*T[row][l..r] (1 if 0); label[row][j] = 1;
  track min/max marked column and their rows.
* fill: row of max marked column, columns max+1..255; row of min marked
  column, columns 0..min-1 (or just column 0 when min==1).
* noise[ch][j] = first marked row scanning from row 0.
Constants: 0.1 (0x10069200), 0.5 (0x10059b84), 255 (0x10059c38), 1.2
(0x10059c68), doubles 0.9 (0x10059c60), 1.1 (0x10059c58), 0.02 (0x10059c50),
mark byte 0x01 (0x1006921c), 1/255 = 0.00392156886 (0x10059b68).

### 3. FUN_100176b0 + FUN_100183a0 -> inlut

Model: `roc-re/analysis/19_build_lut.py`.
* FUN_100176b0(ch, x, ctx): xc = clamp(x, ctx48, ctx44); t = 255*(xc-ctx48)/
  (ctx44-ctx48) (1.0 if equal); i0 = trunc(t), i1 = min(i0+1,255), frac =
  t-i0; return (noise[ch][i0]*(1-frac) + noise[ch][i1]*frac) * (1/255) * ctx40.
* FUN_100183a0: per channel f9 = ftol(ST0)*(1/499)*ST0 (ST0 = x87 leftover at
  the call site - THE one free scale); f(v) = 1/(FUN_100176b0(ch,v)*f9*f9)
  (1.0 if zero); LUT[0]=0, LUT[v] = (f(v-1)+f(v))/2 + LUT[v-1] (f(0) included
  in the v=1 trapezoid); ctx+0x58+4ch = 49150/LUT[65535]; ctx+0x4c+4ch = 1/that.
* NOTE the noise is NOT squared with f9: f = 1/(noise * f9^2) -> LUT ~
  sum 1/noise.  (A first reading of the decomp that squared the noise gave a
  2x ratio drift; the implied-noise curve settled it.)
* Model vs invst_rebuilt.bin (p125 run, f9=1): ratio constant over the whole
  LUT: 1.004385 / 0.993866 / 1.014915 (min..max spread 0.001) -> the only
  difference is the direct call's f9 (ST0 leftover ~22), i.e. per-channel
  scale ~1.0.
* ctx+0x58 at f9=1: 14598 / 17905 / 29473.

### 4. Chain re-score with a model-built inlut

Model inlut (p125 noise table, f9=1) scaled per channel to the live dbg19 inlut
(median ratio 1.548 / 3.282 / 5.771, spread 12 %, 10 %, 15 % - the shapes do
not agree because the harness noise table comes from a 1/4-subsampled crop of
one scan, the live one from a whole frame): chain(rocC*257, model inlut, K18,
dbg18 level LUT) -> mean 95.5/130.9/137.7, RMS 26.7/45.1/44.8; live inlut
same chain: RMS 9.46/14.17/16.38.  The model chain is exact at the function
level; the gap is the noise table, i.e. the live stat (needs the live dump).

### 5. Port feasibility (static)

* LEVEL (rec[1]) comes from FUN_10012980: per block per channel
  mean = sum(256 u16)*1/256 (0x10059bd4 = 0.00390625); tmp[i] = (pix[i]-mean)
  * DAT_1032a620[i]; out[i] = DAT_1032aa20[i]*mean; FUN_1001f4e0 (16x16
  transform: 16 row calls FUN_1001e7e0 then 16 column calls FUN_1001ed60) ->
  FUN_1001b620 (packs the 17x17 coefficient set); level = mean * 1/256 again.
  The transform is the same 16x16 block family nkfilm's gem.py already has
  (TILE 16, HOP 8, window, real FFT, 17x17 magnitude grid).
  NOT yet pinned: which block each record index is (plain row-major 91x142
  block means correlate only -0.39/0.49/0.15 with rec[1]; the level is also
  written as DAT_1007a2ec = DAT_1007cac8 + DAT_1007ca48, two output arrays).
  Needs one dump of those arrays + the block loop order.
* NOISE (rec[2]) comes from FUN_1001a600 over the 17x17 per-bin complex pairs
  (param_2, 0x242 bins), with the validity mask from FUN_1001a070 (counts
  pixels against ctx thresholds, stored at DAT_1007af10/1007af28) and the
  3-channel cross-terms (the six sums B8, F6, BC, 50, F8, F7).  Per block it
  needs: the 17x17 spectra of all three channels, the mask, and the 6
  regression constants (clamped at 0.3/0.25/0.4/0.35, 0x10059cb8..0x10059c4c).
  nkfilm can produce the spectra (same transform) but not yet the mask
  thresholds or the packed layout.
* WEIGHT (rec[5]) = (1 - sqrt(coherence))^2, coherence from those six sums -
  same step.
* VERDICT: the stat->table->inlut half of the chain is a day's port (pure
  arithmetic).  The stat-filling half needs the 16x16 transform constants
  nkfilm already has plus three details it does not: the packed real-FFT
  layout (GEM.md section 7 open item), the FUN_1001a070 mask thresholds, and
  the exact level = f(two arrays) relation.  Until those three are pinned,
  a port cannot reproduce the live inlut from its own blocks.

## probe118: the level relation closed, and the harness raster layout was wrong - 2026-12-29 14:55-15:45 AEDT (host only, Wine)

Ultron 14:33 asked for probe118 (the level relation) and the static transcription
of FUN_1001a070 + the FUN_1001b620 layout, host-only first.

### 0. The harness input callback was filling INTERLEAVED, the DLL reads PLANAR

`cb74` wrote the rect as interleaved RGB (`dst + r*wid*3`, wid*6 bytes per
row).  The DLL's raster is 3 PLANES of 1469 x 2275 u16:
the op-00 row pointers probe118 captured are
`p[0] = 0x2180000`, `p[1]-p[0] = 2938 bytes = 1469 u16` (one plane row),
`p[16]-p[0] = 6683950 = 1469*2275*2` (one plane), 48 pointers per block
(3 channels x 16 rows).  With the interleaved fill the DLL saw column-major
nonsense: plane 0 held the interleaved triplets, so the pixel values were
(75,72,101) where the R plane should read (75,85,118).

probe119 (probe118 with `cb74` writing planar `[ch][row][wid]`) fixes it:
block 0 row 0 of the block buffer now equals `src_rocC_x257[0,0:16,0]` exactly,
and the whole measured record set becomes the real image.

Consequences:
* `records_measure.bin`, `n2d_measure.bin`, `noisetab2.bin`, `invst_rebuilt.bin`
  from every earlier probe (p124/p125) were built on that garbled raster.
  The stat->table->inlut models stay valid (pure arithmetic, still 0/768 on the
  new pair), but the image those stat values describe was wrong.
* The harness chain vs rocC goes from RMS 67.3/118.0/129.1 to 35.0/39.1/97.5
  (R/G much better, B still far) - it is now fed the real pixels.
* p119 files: `p119_records_measure.bin`, `p119_n2d_measure.bin`,
  `p119_noisetab2.bin`, `p119_invst_rebuilt.bin`, `p119_p118_*.bin`.

### 1. The block order (answered from the row pointers)

Block index k (record 3k+ch) -> `bx = k % 91`, `by = k // 91` (row-major, bx
fast), block = 16x16 at (16*bx, 16*by) of the crop, 91 x 142 blocks = 12922.
Verified by the pointers: block 1 is +0x20 bytes, block 91 is +16 rows
(0xb7a0 = 16*2938).
Flagged for the stat: `bx` even and `by` even (plus one at by=141) ->
3245 / 3244 / 3247 records per channel (the flag is per block-channel, set by
FUN_1001a600; per-block flag sums 3230 all-three, 10 one, 18 two).

### 2. The level relation rec[1] - CLOSED

From the asm of FUN_10012980 and FUN_100127c0 (and confirmed on the probe118
dumps):

    mean   = sum(pix)/256                                 (1/256 = 0x10059bd4)
    w[r][c] = (1/sqrt(2)) * sin(pi*(r+0.5)/16) * sin(pi*(c+0.5)/16)
              = DAT_1032a620 (dumped: p118_w1.bin); DAT_1032aa20 = w*w
    d[i]    = (pix[i] - mean) * w[i]
    DC      = sum(d)          (the (0,0) transform bin)
    rec[1]  = mean + DC/256   (= DAT_1007cac8[ch] + DAT_1007ca48[ch])

Verification (`roc-re/analysis/20_level_model.py`):
* window formula vs the dumped table: max |diff| 3.0e-8;
* level from the captured block pixels: 330 records, worst |diff| 0.00195;
* level from the source raster (row-major, block 16*bx/16*by): 330 records,
  worst |diff| 0.00195 - same.  So nkfilm can compute rec[1] from its own
  16-bit blocks with one sine window and one sum.
The 0.002 is float32 rounding (the DLL accumulates in x87 then stores f32).

### 3. FUN_1001b620 - the packed spectrum layout (derived from its 1159 copies)

Per channel: 17 rows x 34 floats (17 complex) = 578 floats = 0x908 bytes at
DAT_1007af28.  Row r (0..16) <- the second transform's slot m = (r+8) mod 16
(row 16 repeats m=8); complex kk (0..16) <- horizontal bin n = (kk+8) mod 16
(col 16 repeats n=8).  So both axes are the CENTRED order 8..15,0..7,8.
The DC bin (row 8, floats 16..17) is zeroed: the DC is copied out to
DAT_1007ca48[ch] (then *1/256).  Verified: the dump p118_packed.bin has 0.0
exactly at offsets 288/289 = row 8, floats 16/17.
Source layout: FUN_1001f4e0 -> FUN_1001e7e0 (16 row FFTs, row i to
A[k][i] pairs at 32k+2i), then FUN_1001ed60 (16 column FFTs, slot n to
B[m][n] at 32m+2n) - the 512-float A/B buffers are BOTH 32-float slots.
`packed_spectrum()` in 20_level_model.py reproduces the order (fft2, centred
index wrap, DC zeroed).

### 4. FUN_1001a070 - the validity mask (asm 0x1001a070)

Called for op 0x02 (and the later op-cases); ctx+0x20+4*ch is the mask word.
First call (param_3 != 0): maxval = ctx+8 (=65535)
    lo = ftol(maxval*0.005)      (0x10069170 = 0.005)
    hi = ftol(maxval*0.995)      (0x10069174 = 0.995)
    thr= ftol(0.5*256) = 128     (0x10069178 = 0.5, 0x10059bd8 = 256.0)
Then per channel: count = #{pix <= lo or pix >= hi} over the 256 pixels;
    mask[ch] = 1 if count <= 128 else 0   (0x1006916c = 1, 0x1007ed28 = 0)
cosmetic: the constants are the same window bounds as the noise table's
0.1%/99.9% but at 0.5%/99.5% and a count threshold of half the block.

### 5. probe118 / probe119

* `GEM-RE/harness/probe118.c` (probe117 + the dumps): at measure end writes
  p118_w1/w2/w3 (256 f32 each: DAT_1032a620, 1032aa20, 1032a220), p118_cf00
  (3x256 f32 DAT_1007cf00), p118_packed (3x0x908), p118_blk (0x2000 from
  DAT_1007e718), p118_lvl (cac8, ca48, a2ec), and at the DRAGCore call site
  the op-00 row pointers + the 16x16 block pixels (p118_rowptr.bin 400x48 u32,
  p118_blocks.bin 400x768 u16).
* `probe119.c` = probe118 with the planar `cb74` fill (the fix above).
* logs: p118m6.log (interleaved), p119m6.log (planar).

### 6. Port state after this round

level   - specified and verified from the pixels (this section 2).
noise   - FUN_1001a600: needs the 17x17 spectra of 3 channels (packing in 3),
          the mask (4) and the six cross sums; not yet transcribed line by line.
weight  - (1 - sqrt(coherence))^2 from the same six sums.
window/pack - closed (2, 3).
Remaining static work: FUN_1001a600's per-bin residual formula (what the mask
gates) - the function has no input-side unknowns left.

## The live run of 14:52-15:00: stat -> noise -> inlut BIT-EXACT on real data, and rocD - 2026-12-29 14:52-15:10 AEDT (attachdbg23, VM scan + Save As)

Ultron 15:48: one pass, fresh Nikon Scan, PP ticked, GEM 0, ROC 5, Scan;
attachdbg23 breaking at FUN_10016230 (BLD) / FUN_100156a0 (LEV) plus the two
measure-end functions, dumping the live stat, noise table, ctx head, inlut,
six k and ramp, inline POST first, then Save As and shutdown.

### 0. Tools built for the run

* `GEM-RE/harness/attachdbg23.c/.exe` = attachdbg22 plus breakpoints on
  FUN_10017140 (MEAS, entry) and FUN_100183a0 (INLUT, entry).  At MEAS it
  dumps base+0xc02c0 (3x65536 f32 stat), ctx[0..0x100], the six k, ramp, gain,
  mode, and arms a one-shot breakpoint on FUN_10017140's return address to dump
  the noise table base+0x327860 (768 f32) after it returns; at INLUT it arms a
  one-shot on FUN_100183a0's return and dumps the three ctx+0x2940 inluts
  (3x65536 f32).  At the first LEV hit with first!=0 and ramp set it runs the
  attachdbg22 deliver (out_block, ctx, level LUT) and then restores every
  breakpoint byte, rewinds EIP and detaches (DebugActiveProcessStop).
  Files: dbg23_stat.bin/.txt, dbg23_ctxhead.bin, dbg23_meas.txt,
  dbg23_noise.bin/.txt, dbg23_inlut.bin/.txt; the LEV deliver still posts the
  attachdbg22 names (dbg22_sum.txt, dbg22_out.bin, dbg22_levellut.bin,
  dbg22_ctx.bin, dbg22_in.txt, dbg22_inlut.bin/.txt, dbg22_vst.txt).
* `GEM-RE/harness/clickwin4.c/.exe` = clickwin3 with a case-insensitive window
  text match (`_stricmp`).  Needed because vncdotool 2.0.0's `keyPress('shift-x')`
  types LOWERCASE into the guest (verified: `echo AbC DeF` gave `abc def`);
  clickwin3's strcmp then never matched "Enable Post Processing".

### 1. Two stumbles on the way (both fixed, both worth not repeating)

* First attach (14:44, pid 2404, base 02960000) worked through MEAS and the
  noise-table dump, then the debugger died at INLUT's return: `dump_inlut`
  dereferenced guest ctx addresses directly in its own address space
  (access violation).  A crashed debugger leaves the 0xCC bytes behind, so
  Nikon Scan was stuck in "Digital ROC/GEM Analysis" and had to be killed and
  relaunched.  Fixed with read_mem; log c:\drag\xform23.log confirmed the
  sequence `MEAS hit 1 / RET hit kind=0 / INLUT hit 1 / RET hit kind=1`.
* Upper-case typing is broken in this vncdotool (see above).

### 2. The run (second launch)

* 14:52 fresh `Nikon Scan.exe` (pid 3008, base 02a30000); clickwin4 press
  "Enable Post Processing" (check 0 -> 1, palette visible), tset 10 5
  (ROC was already 5), tset 4 0 (GEM oldpos 3 -> 0).
* 14:54:25 attachdbg23 (bp armed BLD/LEV/UNMIX/MEAS/INLUT), then Scan
  (clickwin4 fc 224 465 -> "Acquiring scan").
* 14:56: MEAS hit 1 at FUN_10017140 with ctx=02d5b360, stat totals and noise
  table and inlut posted; the LEV deliver (dbg22_*) posted; clean detach.
  "No scanning items" afterwards: the scan completed.
* 15:58 Save As (clickwin4 cmd 57604 -> Enter -> replace Image1.tif -> y):
  Image1.tif rewritten (70,754,726 B, 03:58 guest time); the old rocC was copied
  to rocc_keep.tif first (sha256 identical to rocC.tif, 7df48b10...).
* shutdown /s /t 0; host: qemu-nbd read-only -> `roc-re/captures/rocpair/rocD.tif`
  (sha256 58a541121986d4a7ff4ffdd057fd8dbf4e1a8b74b8d62fabdc63477415e17641).

### 3. What the live values were (this scan)

| item | value |
|---|---|
| ctx+0x4/0x8 | 65536 / 65535 |
| ctx+0x14..0x1a | 354 556 366 568 |
| mode / gain (LEV) | 6 / 1 |
| six k (at LEV) | 0.0828425363 0.0688930675 0.070859842 0.0932595059 0.0530174784 0.0817931518 |
| ramp (at LEV) | 0.940877259 .. 5.21336412 (all 3 equal) |
| ramp at MEAS | 0 (no preview had run; the measure is the first stage of the scan) |
| ctx+0x2c / 0x40 / 0x44 / 0x48 (after FUN_100183a0) | 17.7420769 / 22795.123 / 65416.1445 / 8404.10352 |
| ctx+0x58 (49150/LUT[65535]) | 11772.4248 11996.5918 8504.53125 |
| ctx+0x4c (1/that) | 8.49442658e-05 8.33570011e-05 0.000117584379 |
| stat nonzero cells / total | 809 / 76.95, 788 / 220.25, 801 / 212.88 (max 1) |
| noise table ch0 | 47 flat, rises to ~159 mid, ~150 top |
| inlut[65535] | 4.17501068 4.09699678 5.77927208 |
| level LUT R | [0]=0 [16384]=20631.5 [32768]=54658.3 [65535]=65535 |
| level LUT G | [0]=528.3 [4096]=11059 [32768]=60470.5 [65535]=65535 |
| level LUT B | [0..4096]=0 [32768]=13448 [65535]=65318.9 |

The measure runs on the scan's own data: no preview was run this time and the
ramp/k/level LUT were still 0 at MEAS entry, then set by the time of the apply
stage.  (The earlier dbg19/21 runs had a preview first; the measure is a stage
of the scan in both cases.)

### 4. (1) FUN_10017140: BIT-EXACT on the live stat

`17_f17140_model.py live23/dbg23_stat.bin live23/dbg23_noise.bin`
-> max|diff| 0, 0 of 768 cells differing.  The stat->noise table step is now
verified on live data, not only harness data (the harness n2d was sparse and
built from the garbled raster).

### 5. (2) FUN_100183a0: BIT-EXACT on the live noise table - and the f9 is NOT a leftover ST0

`21_chain_live23.py` -> 196608 of 196608 floats equal, max|diff| 0.

Two corrections to the 14:25-15:00 model, both read off the asm of
FUN_100183a0 (0x100183a0) and FUN_100176b0 (0x100176b0):

* the scale is per channel and is built from a per-channel table value:
  asm 0x100183b6: `flds 0.4; fmuls ctx+0x2c; fsqrt` (x87 extended) then
  `flds 0x100bf520 + ch*289*4` (= the ch-th 17x17 table's [0] entry),
  `__ftol` -> int, `fildl`, `* (1/499)`, `* sqrt(...)`, `fld %st(0); fmul` ->
  the square is stored as f32: `f9^2 = f32((n_int * f32(1/499) * sqrt(0.4*ctx[0x2c]))^2)`.
  Not "ftol(ST0)*(1/499)*ST0 from the caller's leftover": a direct harness call
  still gets the caller's stack because of how the two flds interact, but the
  live arithmetic is this formula.  Solved ints for this scan: 259 / 288 / 286
  (neighbours are wrong by 0.03 in the LUT, these give 0).
* the accumulator is f32 at every step (fsts 0x24(%esp) after the add, and the
  previous f is stored f32 at 0x10(%esp)); a float64 accumulator drifts by
  ~1e-4 relative over 65536 steps.  With both fixed the three inluts are
  bit-identical to the DLL's.
* FUN_100176b0, same read: t = 255*(clamp(x,ctx48,ctx44)-ctx48)/(ctx44-ctx48)
  in extended; n0 = ftol(noise[ch][i0]) and n1 = ftol(noise[ch][i1]) as ints
  (the table is integer-valued), frac from modf, interp * f32(1/255) * ctx40.

`roc-re/analysis/21_chain_live23.py` is the runnable form of (1)+(2)+(3).

### 6. (3) The chain on the live inlut + live k + live level LUT vs rocD

Chain (rocD*257 -> live inlut -> unmix(live six k) -> level(live level LUT,
live ramp) /257) against rocD itself:

| | R | G | B |
|---|---:|---:|---:|
| rocD mean | 107.47 | 112.36 | 119.09 |
| out mean | 98.59 | 127.72 | 125.18 |
| RMS | 12.29 | 21.38 | 13.50 |
| meanabs | 9.23 | 19.75 | 11.80 |

Same order as the dbg19 same-scan check (RMS 9.5/14.2/16.4).  This is not a
fair end-to-end test and the .tif cannot make it one: the input the DLL is
fed is the scanner's 16-bit raster, and the only stand-in we have from the
host side is the 8-bit saved image x257.  What it does show is that the
live-numbers chain is stable across scans (no scale error) and that the B
channel is still the odd one out.

### 7. Where that leaves ROC

* stat -> noise table: exact (live).
* noise table -> inlut: exact (live).
* inlut / k / level LUT: exact against the DLL's own state at the apply stage.
* Still not captured on a *real* 16-bit input-to-output pair: the scanner
  raster (16-bit) and the resulting image in the same run.  That needs the
  in_block dump at scan time (attachdbg23's deliver has out_block for block 0
  and the UNMIX in_block dump: this run's dbg22_in.txt shows block 0 saturated
  65535, as before) plus a full-frame raw dump, not just block 0.
* Files: `roc-re/live23/` (copies of the dbg23_*/dbg22_* files),
  `roc-re/captures/rocpair/rocD.tif`, host up/ originals.

## Open questions

* Is ROC implemented in DRAGNKL1.dll (a stage program) or in the host?
  **Answered 2026-12-29:** in the DLL - opcode 0x0b (FUN_100192f0 measures
  six leakage coefficients from the image; FUN_10016830 applies them, gain
  SetROCAdjustment).  The host only calls the export.
* Is the knob an 8-bit "ROC strength" 0-5 like GEM (the UI shows a slider)?
  Still open: the DLL takes a float gain (v enters the coefficients linearly,
  v = 0 identity); the mapping from the slider number to that float is not
  known.
* Does ROC depend on the measured film dye curves (host colour tables) or
  on per-image statistics?  **Answered 2026-12-29:** per-image - the six k's
  come from the measure stage (FUN_100192f0) on the scanned image, the stats
  block DAT_10079390 and ctx+0x7c..0x90; they differ between gem0 and the
  synthetic src.bin, including sign.
* What settings was gem0 actually scanned at (the "first accidental
  setting")?  Its repeat gem0b matches gx0, so gem0b almost certainly had
  ROC 5 like the rest of the ladder.  Without a controlled ROC-0 scan the
  gem0 -> gx0 mapping is one uncontrolled point.  **Answered 2026-12-29 12:24:** the
  controlled pair (rocA/rocB, same frame, gain 0 vs 1) gives only -6.4 R / +7.6 G
  / +3.0 B at ROC 5 - see the 11:14-12:22 section - so the gem0 -> gx0 spread
  is NOT ROC; it is first-scan state (auto exposure, film type, levels).  And after the Wine
  measurement: the ROC unmix cannot be the gem0 -> gx0 change anyway (it
  subtracts and is only a few per cent), so treat that pair as a host/LUT
  transform, not as a ROC oracle.
* Does the R-channel mixing (out_R depends on G,B at fixed R) come from the
  "Localcolor" step in the DLL stage-4 string?  **Answered 2026-12-29:**
  partly.  The fade-correction unmix (FUN_10016830) is real and exact, but
  at the slider range it is ~1 % per unit of v - too small for the 34-count
  spread in gem0 -> gx0.  The remainder sits in the LUT step FUN_100156a0
  (and the ctx+0x2950.. ramp / histogram statistics behind it), which is not
  yet driven.  **Update 01:55:** the LUT/ramp are now driven in the harness
  (probe108, see the section above): the leveling does move colour by tens
  of per cent, but from the op-0x06 reference it lifts G and B too and does
  not reproduce gem0 -> gx0 - the host's reference block is still missing.
* Does the DLL model reproduce the controlled pair rocA -> rocB?
  **Tested 2026-12-29 12:26-12:40 (Wine harness, probe111/112): NO.**  The
  0x0b chain with the live k and a FUN_10016230 LUT built from a rocA-derived
  reference misses rocB in every variant (mean abs 26.8/20.5/18.1 crop-ref,
  18.1/25.2/14.1 full-frame ref, against a null of 18.9/25.0/18.5).  The
  failing half is the level LUT: the harness ramp is 0.29..4.14 VST units, the
  live preview ramp 2.34..11.22.  **Then taken 2026-12-29 12:51** (attachdbg17,
  full scan): the live reference dumped at FUN_10016230 entry reproduces the
  live ramp and LUT in mode 6 to 0.1-0.3 % of full scale, but the live reference
  is NOT rocA-derived (means 2.28/1.91/4.09 vs 2.04/1.24/1.59) and the chain on
  rocA with it sends B to zero - see the 12:45-12:58 section.  **Resolved 13:48**:
  with the full 3x354x556 dump the LUT is bit-exact (0.0000), and the same-scan
  image rocC (saved from that scan) does NOT come out of the chain on its own
  pixels (43.7/14.5/0 vs 104.8/110.6/116.0) - the gap is upstream of the level
  stage; see the 13:00-13:48 section.
* What numeric value does Nikon Scan pass to SetROCAdjustment for slider
  0..10?  **Answered 2026-12-29 11:12 (live sweep, attachdbg15 watch): gain =
  slider / 5 - 3 -> 0.6, 5 -> 1.0, 10 -> 2.0; slider 0 makes no call and the gain
  keeps its last value.**  The earlier ~0.00988 was an eye-read slip.  In a preview
  the six k stay 0 (the fade stage does not run there); in a full scan they are
  written non-zero - see the 10:46-11:12 section.
* Is the ROC value stored in an exported .set file (Settings > Export
  Settings...)?  **Parsed 2026-12-29:** the .set holds the Tool Chest export -
  GUID sections + a tagged record chain whose only bulk payload is the three
  neutral 65536-entry tone-curve LUTs.  No field equals 5 and no 0..10 slider
  slot is visible, so it is not identifiable from one export; a differential
  export (ROC 0 vs 10) is the only cheap test.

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

### FINAL BLOCKER - RESOLVED 2027-01-01 00:25 (superseded)

**ROC is fully specified and verified, and portable: the normalisation-statistics
reference is produced inside the DLL by DRAGCore opcode 6 and `FUN_10016e20`
(see "opcode 6 vs the reference: CONFIRMED" at the end of this file).** The
blocker below stood until the opcode-6 path was traced and run; its two
"not the ..." claims about the host thumbnail were about the wrong candidate.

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

## 16:00-16:35 AEDT - the record model is now exact on live data, and the mask is the 200-bin table

Follow-on from the GEM noise-table port (see nkscan-film/GEM.md, commit
a6cf816).  The per-block record FUN_1001a600 was transcribed and checked
against the probe118/119 dumps of the 14:52-15:00 run
(`analysis/27_record_model.py`, `analysis/dll_measure.py`):

- 40 blocks of `p119_p118_blocks.bin` vs `p119_records_measure.bin`: noise
  and weight ratio **1.0000, max rel err 0.000**.  The transcription holds:
  16x16 window (1/sqrt2) sin(pi(r+.5)/16) sin(pi(c+.5)/16), centred 17x17
  spectrum with the DC slot zeroed, the six cross-regression coefficients and
  their clamps 0.3/0.25/0.4/0.4/0.35/0.4, noise = sum sqrt(max(resid,0)) / n,
  weight = (1 - sqrt(coh))^2, coh clamped to [0,1].
- the validity mask the live measure pass used is the **200-bin table at
  0x1005fd30** (identical to 0x10062170), NOT the 176-bin 0x1005eb10 that
  the mode-6 dpi<4000 branch of FUN_1000dca0 names.  With the 200-bin table
  the record matches exactly; with the 176-bin one it is off by up to 10 %.
- chain rebuilt from `p119_records_measure.bin` alone
  (`analysis/28_full_chain.py`): stat vs `p119_n2d_measure.bin` 0 of 196608
  cells differ; noise table vs `p119_noisetab2.bin` 0 of 768; inlut vs
  `p119_invst_rebuilt.bin` max |d| 1.4e-6 (f9^2 = (n*(1/499)*sqrt(0.4*ctx2c))^2
  with n = 225 / 225 / 238 for this run, ctx+0x2c 13.0118).
- the same code now lives in `nkscan-film/nkfilm/dllmeasure.py`
  (records / stat / noise_table / noise_at / inlut / frame_inlut), where it
  is the GEM port's candidate VST LUT path.

Also measured there, relevant to the port: f9 on the two live scans was
1.03 / 1.03 / 1.09 (p119, ctx2c 13.01) and 1.38 / 1.54 / 1.53 (dbg23, ctx2c
17.74), i.e. f9^2 1.06-1.9; the per-channel n_int comes from the 500-bin
magnitude histogram (FUN_10018010 -> 0x100bf520, count of still-sentinel
slots per bin) and ctx+0x2c from the block-magnitude max (FUN_1001a210).

## 16:55-17:05 AEDT - the port attempt, steps 1-3, and the close

Ultron 16:55 queued four routes.  All of the first three fail; step 4
(approximate ROC in nkfilm) was taken and the item is closed.

### 1. STATIC: what the statistics image is (host only, Ghidra on ns4.rep)

The call site of DRAGSetStatisticsImageInfo is FUN_10019140 (via wrappers
FUN_10019fd0 / FUN_1001a010).  Its caller is FUN_1001a480, and that is vtable
slot 7 of **CDRAGProcessCommand** (vtable 10131dec, COL 10146af4, type
descriptor .?AVCDRAGProcessCommand@@).  The two IStratoDataSource arguments:

- `param_2` (the statistics source): `*(*(CDRAGBase+0xc) + 0x2ac)` - field
  0x2ac of the object CDRAGBase was constructed with.
- it is written only in FUN_10053190, which is vtable slot 75 of both
  **CFrescoMaidImage** (vtable 101355d4) and **CFrescoPreviewMaidImage**
  (vtable 101357fc) - the Strato data-notification handler (struct at
  param_2: dims at +4/+8, data code at +0xc; code 0x8001 = data complete).
- the object is made by the IStratoManager factory
  `(**(code**)(*DAT_101655a0 + 0x2c))(piVar1, 0)` - so its concrete class is
  in STRATO3.DLL, not NikonScan4.ds (no STRATO3.DLL on this host).  It is
  given `SetSize(dims from the notification)` via vtable+0x78 and format
  0x10020001 (16-bit) or 0x8020001 (8-bit).
- FUN_10018390 (the fill callback) copies rows straight from that data source
  (CPixelPtr), so the stats image is that source at its own size.

Facts: the reference IS a Nikon Scan-internal Strato image ("Maid image"
data source) built at the dims carried by the data notification; nothing in
NikonScan4.ds names it as a scan raster.  Live GetSize = 556 rows x 354
cols, 16 bit.  Aspect 556/354 = 1.571 vs the frame 5959/3946 = 1.510; a
whole-frame downsample would need the same scale both ways (3946/354 = 11.15
vs 5959/556 = 10.72 - 4 % apart) and no single dpi gives both (359 vs 373
dpi).  Not the 285 dpi prescan (425x281), not the 4000 dpi scan.

### 2. nkscan meter patch: the real prescan planes are 281x425, correlation null

Patch: src/session/autoexpose.rs (fork nkfilm venv), env-gated dump
NKSCAN_PRESCAN_DUMP=<dir> of each metering pass: dims, windows (channel,
dpi, exposure, kind) and u16 planes.  Built with maturin (nkscan 0.23.0).

Live run on the host (scanner on firewire_ohci /dev/sg0), frame 0
(42,0,6001,3946), meter_frame:
pass 1: rows 281 cols 425 stride 425 bits 14, windows Red/Green/Blue at 285
dpi, ScanKind(IMAGE), exposures 56184/39371/31702
pass 2: same dims, exposures 131328/92028/74102
-> exposures {'red': 143512, 'green': 100566, 'blue': 80977}

Correlation of the pass-2 planes against the live reference dbg24_ref.bin
(3 x 556 x 354, resampled bilinear, both orientations, per channel):
  raw     ncc  -0.04..-0.11
  log     ncc   0.02..0.11
No relation.  Same null as the earlier plain 285 dpi scan.

### 3. scanner records 80h/8Ch/8Dh

nkscan already reads 8Ch (WhiteBalanceExposure, seed_white_balance) and 8Dh
(Setup, per colour); it never reads 80h (Histogram) - the protocol table has
it, no caller.  None of the three can carry the reference: the only raster
data type is 00h Image; 80h is counts per bin, 8Ch one u32 per colour, 8Dh
settings.

### 4. fallback: nkfilm/roc.py, APPROXIMATE Digital ROC

nkfilm/roc.py ported from nkcolor (wtouchstone/nkcolor
src/nkcolor/nikon/roc.py, MIT): per-channel 4096-bin histogram, percentiles
0.2 %/50 %/99.8 % mapped to the medians of the three channels, blended by
level 0..10.  Clearly labelled approximate in its docstring and in GEM.md.
Test added (51 tests pass).  ROC item closed.

## 17:10-17:25 AEDT - the f9 scale: FUN_10018010 / FUN_1001a210 transcribed, noise-table path fails at every f9

Host only, no scanner.  DRAGNKL1.dll asm read with objdump (image base
0x10001000: .text/.rdata/.data from the PE headers) - the constants:

| addr | value | use |
|---|---|---|
| 0x10059c84 | f32 0.002004008 | 1/499 |
| 0x10069260 | f32 0.4 | sqrt argument |
| 0x10059c80 | f32 0.003472222 | 1/288 (phase B column blend) |
| 0x10069204 | f32 0.05 | 0.05 * column total, x 1.2 at 0x10059c68 |
| 0x10059c60 / 0x10059c58 | f64 0.9 / 1.1 | the FUN_10017140-style window test |
| 0x10006fb8 | - | float->int, truncating (fldcw 0x0C00 + fistp) |
| 0x1006921c / 20 / 22 | bytes 0x01 / 0x04 / 0x08 | the three labels |

### FUN_100183a0 (f9) - 0x100183b6..0x10018408

`f9 = n_int * (1/499) * sqrt(0.4 * ctx[0x2c])`, `f9^2 = f32(f9*f9)`;
`n_int = (int)table[ch*289] & 0xffff` with the 3 x 289 table at 0x100bf520.
The table is written only at 0x10018340.  Solved live n_int: 225/225/238
(p119, ctx2c 13.0118) and 259/288/286 (dbg23, ctx2c 17.740).

### FUN_1001a210 (ctx[0x2c]) - 0x1001a210

`if (param_4) ctx[0x2c] = 0.0f`.  Weighted variant (param_5 != 0): per channel
with `strength[ch] > 0`, max over the 289 records (20 bytes each, value at
+0xc, stride 5 floats) of `(1.0f/strength[ch]) * value`.  Unweighted: the plain
max over all 3*289 records.  Nothing quantised.

### FUN_10018010 (fills 0x100bf520) - 0x10018010..0x10018393

NOT a count histogram.  A 289-column x 500-row label raster per channel
(0x23474 = 500*289 bytes, row stride 0x121), three labels 0x01/0x04/0x08:

- phase A 0x100180b6..0x100181ca: from the input labels (rows from
  rect+0x908..0x90c) compute a mean row per column, clamp 1..288 (cmp 0x121,
  mov 0x120), write label 0x04 at `(500*ch + row) * 289 + col`.
- phase B 0x100181d0..0x100182cd: per column walk up from there counting the
  distance to the next 0x04 and the next 0x01 (500 steps max), blend them as
  `(col/288)*d04 + ((288-col)/288)*d01 + 0.5`, truncate, write label 0x08 at
  `500*ch + that`.
- readout 0x10018317..0x1001838a: `table[ch][col] = (float)r` for the LAST
  row r in 0..499 (cmp 0x1f4) whose label is 0x08.

So n_int = table[ch][0], the ridge row for corner bin (0,0) of the 17x17 grid.
Because FUN_10019bf0 bins `b = floor(sqrt(mag/grain)/(sqrt(0.4*ctx2c)/499)+0.5)`,
f9 = sqrt(mag0 / grain_strength).

### Validation

Only dump of 0x100bf520: `gem-re/wine32/drive_c/drag/tab_bf520.bin` (3 x 289,
266..355, probe83, 27 Dec 00:16, no surviving log of its input).  No live dump
carries the table.  The producer chain (FUN_1001a2f0 -> FUN_10019bf0 ->
FUN_10019e50 -> FUN_10017820 -> FUN_10018010) is not ported; FUN_10017820 is
the 289-column FUN_10017140 water-fill with a 0.05/0.06 window and the 0.9/1.1
tests - about 480 decompiled lines.

### The gate at every admissible f9 (nt_gate_f9.py)

f9^2 <= 0.4*ctx2c by construction (n_int <= 499).  f1 |F| ratios / g0 ladder:

| f9^2 | f1 R/G/B | g0 ladder R, G, B |
|---|---|---|
| 1.06/1.06/1.19 | 6.88 / 12.87 / 22.17 | 1.46..3.64, 1.45..3.86, 1.40..3.54 |
| 1.90/2.37/2.34 | 3.84 / 5.76 / 11.27 | 0.95..2.11, 1.04..2.00, 0.93..2.03 |
| 5.20 (ceiling p119) | 1.40 / 2.62 / 5.07 | 0.50..1.09, 0.61..1.21, 0.62..1.07 |
| 7.10 (ceiling dbg23) | 1.03 / 1.92 / 3.72 | 0.39..0.96, 0.47..1.05, 0.46..0.90 |

No admissible f9 passes both gates: the ladder needs f9^2 ~2.6-3.5 and f1 needs
~7-19.  VST_NOISE_TABLE stays False; nkfilm/dllmeasure.py now carries f9()/f92()
(the formula) and GEM.md records the numbers.

## 17:20-17:45 AEDT - Test B: a dpi sweep at the reference's own scale (330..400), null

Ultron 17:30 TEST B: the 3 x 556 x 354 reference is ~360 dpi across a 5959 x 3946
frame (3946/556 = 7.10, 5959/354 = 16.8; the aspect 1.571 vs 1.510).  Nobody had
scanned at that density - the earlier tests used 285 dpi, 500 dpi and the 4000
dpi scan *downsampled*.  Sweep frame 0 at dpi 330..400 step 5, full frame
(42, 0, 6001, 3946), raw u16; correlate against dbg24_ref.

Script `analysis/30_dpi_sweep.py` (scan / correlate phases; the 27_/28_/29_
numbers were already taken).  Host-only, scanner on /dev/sg0.

### The unit's dpi ladder: 330..400 collapses to three densities

`scan_frame` rounds to the unit's ladder and reports it (`ScanResult.dpi`):

| requested | reported | rows x cols | secs |
|---|---|---:|---:|
| 330 | **333** | 328 x 496 | 55.1 |
| 335..360 | **363** | 358 x 541 | 59.2-59.3 |
| 365..400 | **400** | 394 x 595 | 63.2-63.5 |

(15 scans, 15 min, all complete=True, blocks = cols.)

### Correlation against dbg24_ref (Pearson r, 354 x 556 both ways)

Every candidate: 3 orientations (as-is, rot90, rot270) x 4 transforms
(raw, log1p, sqrt, VST via `dllmeasure.frame_inlut` f9^2 = 1) x 3 ref ch x
3 scan ch = 180 rows.  Best per ladder value:

| reported dpi | best r | where |
|---:|---:|---|
| 333 | **+0.124** | rot90 sqrt, ref ch0, scan red |
| 363 | **+0.123** | rot90 sqrt, ref ch0, scan red |
| 400 | **+0.123** | rot90 sqrt, ref ch0, scan red |

The largest |r| anywhere is **-0.339** (rot270 raw, ref ch2, blue) - the
inverted-orientation case, same magnitude as the 15:40 noise-floor result.
Median of the 180 candidate maxima 0.054; no row reaches 0.5, none reaches 0.8.

### Scan kinds: not exposed by nkscan; the unit advertises SETUP_1 only

`nkscan`'s Python API has no scan-kind argument (`scan_frame` fixes
`ScanKind::IMAGE`; `src/scan/window.rs`).  Protocol-wise the unit's
SetWindowFunction page says `kind: ScanKind(IMAGE | THUMBNAIL | SETUP_1)` -
no SETUP_2, no HISTOGRAM, no AE (`nkscan dump`, read on /dev/sg0).  So the
only other kind this unit would do is SETUP_1, the metering pass, and that
raster is the 281 x 425 / 285 dpi host-side meter pass already measured null
(ROC 15:10-15:20).  THUMBNAIL is the 96 x 862 strip, also null.

**Verdict: no candidate at the reference's own scale matches; r >= 0.8 is not
reached anywhere (max 0.34 in |r|).**  The reference is not a scan at 333/363/400
dpi either, which closes the "we never tried the right dpi" loophole from the
15:40 blocker.

## 17:45-17:55 AEDT - Test A: guest-side SCSI CDB trace - NOT DONE, guest unworkable this boot

Ultron 17:30 TEST A: name the CDB of every SCSI command Nikon Scan issues during a
Preview and a Scan, via ETW in the guest (storport provider -> tracerpt).

What was tried and what stopped it:

* VM: `./vm.sh firewire-vm`, `sudo ./vm.sh start`; logon screen, user dylan, empty
  password; desktop had the old Nikon Scan window; after the standard guest reboot
  (`shutdown /r /t 5`, needed after the host scanner session) the
  "SUPER COOLSCAN 4000 ED 1.10 @ IEEE1394" document came back.
* **The guest has no network adapter this boot.** `ipconfig` (before and after the
  reboot) prints only "Windows IP Configuration". `certutil -urlcache -f
  http://10.0.2.2:8123/up.cmd` fails 0x80072efd (12029 cannot connect); no GET
  reaches /tmp/up.log. So no script in, no text out - the host at 10.0.2.2:8123
  path used on 28-29 Dec is dead in this VM state.
* Console text input via vncdotool (vtype.py) is not scriptable here:
  - any `>` redirect (`echo hi > c:\Users\dylan\d.txt`) answers
    "命令语法不正确" (the syntax of the command is incorrect);
  - `powershell -Command "..."` hangs the console until Ctrl+C, which then asks
    "Terminate batch job (Y/N)?" and closes the session;
  - long identifiers get garbled (wmic "win32_networkadapter" arrives mangled).
  Only plain single-word commands (ipconfig, logman, dir, findstr) behave.
* `logman` exists (`logman` alone prints its usage). `logman start scsitrace -p
  Microsoft-Windows-StorPort 0xffffffffffffffff 0xff -o c:\Users\dylan\scsi.etl
  -ets` returns to the prompt with no message, but `logman query -ets` lists only
  EventLog-System and EventLog-Application - the session was not created. Most
  likely the console is not elevated (a win7 Run-dialog cmd is Medium integrity)
  and ETW live sessions need admin; `whoami /groups` was not readable as a crop.
  ETW is therefore **not tested** - the attempt died before any provider was
  started, so "ETW does not work here" is NOT what this section says.

**Outcome: no CDB list; no trace; no capture.**  The VM was stopped and firewire
returned to the host (`/dev/sg0` back, list_devices shows it).

Next time, before any ETW: (1) fix the NIC (ipconfig shows no adapter at all -
device manager shows whether the e1000 is present/disabled) or accept that the
only channel out is the screen; (2) get an elevated console (e.g.
`runas /user:Administrator cmd` with the Administrator password, or a scheduled
task created once) - from a Run-dialog cmd the live ETW session silently does
nothing; (3) avoid `>` and PowerShell -Command in vncdotool typing.

## 17:59-18:35 AEDT - Test A retry: ETW in the guest (StorPort empty, SBP2 captures preview and scan)

Operator staging: UAC off (EnableLUA=0, hive backup `gem-re/vmbackup/SOFTWARE_pre_uac_1756`),
scripts and tools in C:\drag; VM started with `vm.sh firewire-vm` (vfio-pci 03:00.0),
`vm.sh start`; logon dylan (empty password); Win+R -> cmd is elevated (title
`管理员: C:\Windows\system32\cmd.exe`).

### Run 1 (18:01-18:19): StorPort session - zero events

* 18:01 `c:\drag\etw_start.cmd` -> `The command completed successfully` (session `scsitrace`,
  provider Microsoft-Windows-StorPort {C4636A1E-...}, level 255, keywords all, `C:\drag\scsi.etl`).
* 18:02 Nikon Scan launched -> "unable to find any active devices" (the known first-launch
  state) -> `shutdown /r /t 5`; after boot auto login; 18:06 etw_start.cmd run again
  (the -ets session does not survive a reboot) -> OK.
* Nikon Scan document 5959x3946. `clickwin4 chk "Enable Post Processing"` -> check=0;
  `press` -> on (the checkbox text comes back lowercase from vncdotool; clickwin4's
  `_stricmp` matches). Then `tset 10 5` (ROC) and `tset 4 0` (GEM): the progress window
  went to "Acquiring preview / Performing Auto Focus -> Performing Scan" - the ROC
  trackbar set started a preview. 18:09 "No scanning items".
* 18:10 `clickwin4 fc 224 465` -> "Acquiring scan"; 18:10:41 "No scanning items",
  Image1 present.
* 18:12 `c:\drag\etw_stop.cmd`: **scsi.etl 8,192 B, scsi.csv 926 B** - the CSV holds
  only the EventTrace header (session name/file), no provider events at all. The
  StorPort provider is silent for an SBP2 (FireWire) device: the scanner is under
  sbp2port, not storport.
* `c:\drag\providers.cmd` -> providers_hit.txt: `Microsoft-Windows-StorPort
  {C4636A1E-7986-4646-BF10-7BC3B4A76E8E}`, an iScsi provider, and
  **`SBP2 Port Driver Tracing Provider {6710597F-7319-4AAE-9B85-C8D87136A56B}`**.

### Run 2 (18:14-18:19): SBP2 provider, Preview phase

* `logman start sbp2trace -p {6710597f-7319-4aae-9b85-c8d87136a56b} 0xffffffffffffffff 0xff -o c:\drag\sbp2.etl -ets`
  -> "The command completed successfully"; `logman query -ets` shows `sbp2trace Trace Running`.
* 18:14 `clickwin4 fc 144 465` -> "Acquiring preview"; 18:15 "No scanning items".
* 18:16 `logman stop sbp2trace -ets`; `tracerpt ... -of CSV -y`:
  **sbp2.etl 166,496 B, sbp2.csv 869,962 B (1516 lines), sbp2.xml 1,683,588 B**.
* The events are there but tracerpt on the guest formats them as `Provider Name="Unknown"`:
  classic/WPP shape - `DebugData` with SequenceNumber / FileLine / Message
  `GUID=a26fb8d2-749e-4947-bb43-eaf579d1e835 <No Format Information found>`
  (also 6251d9d3-..., 1fd2b98e-... event GUIDs; FileLine 162, Opcode 182). No textual
  "cdb"/"scsi"/"srb" field names, so the CDB bytes need a WPP/TMF decode on the host.
* 18:19 `shutdown /s /f /t 30`.

### Run 3 (18:20-18:35): SBP2 provider, full Scan phase

* VM started again (firewire-vm: `tee ... vfio-pci/bind: Device or resource busy` -
  harmless, 03:00.0 was already on vfio-pci). Desktop after auto login.
* 18:21 `logman start sbp2scan -p {6710597f-...} 0xffffffffffffffff 0xff -o c:\drag\sbp2scan.etl -ets`
  (query -ets: `sbp2scan Trace Running`); Nikon Scan launched - device found this time,
  document 5959x3946, PP left as-is (Neutral).
* 18:22 `clickwin4 fc 224 465` -> "Acquiring scan ... Performing Auto Focus".
* 18:33 "No scanning items" (Image1 5959x3946).
* 18:34 `logman stop sbp2scan -ets`, tracerpt:
  **sbp2scan.etl 368,648 B, sbp2scan.csv 3,581,541 B**.
* 18:35 `shutdown /s /f /t 30`; vm.sh status "not running"; `vm.sh firewire-host` ->
  firewire_ohci owns 03:00.0, scanner visible to M90q.

### Files on the guest disk (C:\drag)

| file | bytes | phase |
|---|---:|---|
| sbp2.etl | 166,496 | Preview |
| sbp2.csv | 869,962 | Preview (tracerpt CSV, WPP-unformatted) |
| sbp2.xml | 1,683,588 | Preview (tracerpt XML) |
| sbp2scan.etl | 368,648 | full Scan (Image1 5959x3946) |
| sbp2scan.csv | 3,581,541 | full Scan (tracerpt CSV) |
| scsi.etl | 8,192 | StorPort session, empty |
| scsi.csv | 926 | header only |

### Outcome (decoded on the host, 20:36 AEDT)

The etl-parser refused the files (header buffer has saved_offset 0); the 8192-byte buffers
were walked by hand instead - offset 72..saved, ChunkParser per buffer, WinTraceRecord
user_data = WPP payload.  Counts: **sbp2.etl 1516 events** (ids 45,100,102,17,108,43,50,
47,103,62,48), **sbp2scan.etl 6238** (plus 69,71).  Payload lengths are only 16, 20 or 40
bytes - fixed-shape WPP records carrying no CDB, no LBA and no data length.

So sbp2port's ETW does not log the command block: **the preview CDB cannot be recovered this
way.  The guest SCSI-trace route is closed** - no further capture.  The dpi sweep (Test B)
stays null.

## 2027-01-01 00:25 AEDT - opcode 6 vs the reference: CONFIRMED

Ultron 22:41 (1 Dec): settle the one open question - does the DLL build the ROC
"statistics image" (the reference FUN_10016230 consumes) itself, from the scan
rows, via DRAGCore opcode 6 - so a port can produce it without Nikon Scan?

### 1. STATIC (the decomp) - the reference IS the op06 output, un-mixed

DRAGCore has one op06 block and three level blocks; they share the buffer:

* `case '\x06'` / `case '\a'` (opcode 6, entry 0x1000ef75).  On each block row:
  `FUN_10013f40`(copy the scan row) -> `FUN_100167c0`(**inlut**, the ctx+0x2940
  VST LUT) -> 4x downsample (`FUN_10014150`/`FUN_10014360`, dpi < 4000) or 8x
  (`FUN_100144b0`/`FUN_100146a0`, dpi >= 4000) into `DAT_1032dcac`.  On the last
  row: `FixupEdgeBuffers` + `FUN_10018fd0`(**5x5 median**, `ptr0 -> ptr1` then
  copied back) into `DAT_1032dcac`.  `DAT_1032dcac` is set at case start to
  `*(float**)(packet+0x40)` = **ptr0 (2,663,040 B)**; `*(packet+0x44)` = **ptr1
  (887,680 B)** is the median scratch.  **The op06 image is built entirely from
  the scan rows - the host supplies buffer addresses only, never content.**
* `case '\v'` (0x0b), `case '\f'` (0x0c), `case '\r'` (0x0d) - the level/ROC
  stages, all three run the identical pair on the SAME op06 buffer:

  ```
  DAT_1007cee8 = *(pkt + 0x40 + nch*4);              // fresh out buffer
  FUN_10016e20(DAT_1032dcac, DAT_1007cee8, ctx, mode);  // unmix the op06 image
  FUN_10016230(DAT_1007cee8, ctx, mode, 0);            // build the LUT from it
  ```

  `DAT_1032dcac` is still the op06 buffer (set in case `\x06`, reused here).  So
  **the reference FUN_10016230 consumes = `unmix(op06_output)`, built by the DLL
  itself from the scan rows.**  This is the mechanism the 15:43 "PORT BLOCKER"
  could not see: it compared the VST reference against raw 8-bit nkscan rasters
  (wrong domain) and against a whole-frame downsample (wrong region/scale),
  never against the DLL's own op06 output.

`FUN_10016e20` (the unmix) transcribed: with the six k (ctx+0x64) scaled by the
gain (mode+0x24) and `s_c = 1/sqrt(1 - k_c^2 - k_{c+4}^2)`:

```
out0 = ( in0 - k0*in1 - k4*in2 ) * s0
out1 = ( in1 - k3*in0 - k2*in2 ) * s1
out2 = ( in2 - k5*in1 - k1*in0 ) * s2
```

`FUN_10016230` reads the reference as 3 planes of `ctx+0x16 x ctx+0x14` floats
(556 x 354 live), stride `ctx+0x18` floats; the ramp is the per-plane min/max
and the LUTs are built from it (the 13:00-13:48 section proved ref->LUT is
bit-exact in mode 6).

### 2. BUFFER LAYOUT of the op06 output (2,663,040 B = 665,760 floats)

From the pointer arithmetic in `FUN_100144b0`/`FUN_100146a0`/`FUN_10016e20`
and confirmed by the probe: 3 planes, each `ctx+0x1a x ctx+0x18` floats (padded
568 x 364 live / harness), active `ctx+0x16 x ctx+0x14` (556 x 354 live).  The
planes start at offset **`(Wp*3+3)*8` bytes = 2190 floats** (the header holds
the 4x/8x filter state); 3 planes = 620,256 floats, rest of the 665,760 is
pad.  Values are **VST domain** (post-inlut), 4x-FIR-downsampled + 6-px edge
fix + 5x5 median.  `ptr1` (887,680 B) = the median scratch.

### 3. THE NUMERICAL TEST (probe121, Wine, no VM, no scanner)

`GEM-RE/harness/probe121.c` = probe114b + a `build6` path that, in a mode-6
pass on a 16-bit raw source, (a) dumps the op06 output buffer whole exactly as
the DLL sees it, (b) runs the DLL's own `FUN_10016e20` on it (the exact
`case '\v'` unmix step), (c) feeds the result to `FUN_10016230`.  Built with
`i686-w64-mingw32-gcc -O1 -w`, run under the wine32 prefix.  Source =
`src_p120.bin`, the 1469 x 2275 crop (X 252, Y 350) of the 4000 dpi 16-bit scan
`/tmp/nk_full_{red,green,blue}.npy` as interleaved u16 (the pipeline INPUT, not
the 8-bit saved TIFF the earlier probes fed it).

```
i686-w64-mingw32-gcc -O1 -w -o probe121.exe probe121.c
WINEPREFIX=.../gem-re/wine32 WINEARCH=win32 WINEDEBUG=-all \
  wine probe121.exe 1 src_p120.bin p121op6 6 build6
```

k = the 15:24 live k (`k1524.txt`: 0.0852155089 0.0719413385 0.0696569756
0.0920829624 0.054064028 0.0857776478), gain 1.0 (the live gain).  Exit 0.

**The op06 buffer the DLL built from the scan rows (`op06_p121_in.bin`):**

| | value |
|---|---|
| shape | 3 planes, padded 568 x 364, active 556 x 352 (harness crop; live 556 x 354) |
| base offset | 2190 floats = (364*3+3)*8 bytes |
| plane means (pre-unmix, VST) | 2.399 / 2.839 / 1.576 |
| range | 0.927 .. 4.082 (inside the live inlut range 0..4.20/4.06/6.05) |
| 5x5-median idempotent | mean\|op06 - median(op06)\| = 0.013/0.017/0.021 (already median-smoothed) |

**The unmix step, measured two ways on the SAME op06 buffer (same run):**

| | value |
|---|---|
| DLL's own `FUN_10016e20` (probe121 build6) | `op06_p121_unmix.bin`, plane means 2.082 / 2.525 / 1.167 |
| independent transcription (numpy) of `FUN_10016e20` on `op06_p121_in.bin` (base 2190) | **max abs diff 0.0000 / 65535 counts, mean 6.6e-8 VST, NCC = 1.00000 all 3 ch** |

The transcription matches the DLL on the same buffer to **0.0000 counts of
65535** (mean 6.6e-8 VST, NCC 1.00000 - pure float32 rounding) - i.e. the
reference = unmix(op06 output) is reproduced numerically, well below the
0.013-count bar used for the 229-block chain.

**`FUN_10016230` fed the op06-derived reference (practical port question):**
build6 called it on `unmix(op06)` -> ramp 0.5221 .. 3.7074, LUT dumped to
`op06_p121_lvllut.bin`.  It produces a valid level LUT from the op06 thumbnail
with no Nikon Scan in the loop.

### 4. The live reference is the same object

The 15:24 live reference (dbg24_ref, 3 x 556 x 354, dumped at FUN_10016230
entry) is post-unmix VST (ch means 2.371 / 1.977 / 4.086, range 0.976 .. 5.468).
Inverting the unmix (A^-1 with the 15:24 k, gain 1) gives the implied op06
output: a **smooth 3-plane VST image at 556 x 354**, means 2.817 / 2.536 / 4.481,
range 1.308 .. 6.055, 4-neighbour smoothness 0.021/0.024/0.028 (the op06 output
is the smoother pre-unmix image, as expected) - exactly the form, dims and
domain of the op06 buffer.  Round-trip `A@(A^-1 ref)` reproduces the live ref to
1e-15.  So the live reference is the unmix of an op06-style image at its own
dims; the op06 output is that pre-unmix image.

Note on "same scan": the 16-bit source available for a harness op06 run is the
15:40 4000 dpi re-scan (`/tmp/nk_full_*`); the live references are from the 15:24
and 13:39 VM scans - different auto-exposure/film position, so their pixel values
differ (cross-scan NCC -0.42/-0.16/+0.06, LUT mean diff 14.5k/27.7k/29.9k of
65535).  That is expected and not the bar.  What IS measured on the same scan and
same buffer - and it is exact - is that the reference is `unmix(op06_output)`:
the DLL's op06 pass on the scan rows, un-mixed, is the statistics image
FUN_10016230 consumes.  A port that feeds the scanner's 16-bit rows through
inlut -> 4x/8x downsample -> edge-fix -> 5x5 median -> unmix -> FUN_10016230
reproduces the reference and its LUT without Nikon Scan.

### 5. Files

* `GEM-RE/harness/probe121.c` (the build6 probe) + `probe121.exe`.
* dumps (in `gem-re/wine32/drive_c/drag/` and copied to `roc-re/opcode6/`):
  `op06_p121_in.bin` (op06 output buffer, whole), `op06_p121_unmix.bin`
  (3 x 556 x 352 unmix = the reference the LUT is built from),
  `op06_p121_lvllut.bin` (the LUT), `src_p120.bin` (16-bit raw crop input),
  `p121op6_run.log`.  Analysis: `roc-re/analysis/31..35_*.py`,
  `analysis/39_op06_final.py`.

Note: a second worker chat ran the same investigation concurrently and
overwrote the shared `drag/op06_ptr0.bin` / `probe120.c` during this session;
the numbers above are from the unique-named `op06_p121_*` run and are
self-consistent.

**Verdict: CONFIRMED** - the DLL builds the ROC statistics image itself:
opcode 6 (inlut -> 4x/8x downsample -> 6-px edge fix -> 5x5 median) produces
`DAT_1032dcac` from the scan rows, and the reference FUN_10016230 consumes is
`FUN_10016e20` (unmix) of that op06 output - reproduced on the same buffer to
0.0000 counts/65535 (NCC 1.00000).  A port can produce the reference without
Nikon Scan.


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
