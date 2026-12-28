# Digital ROC - state of knowledge, plan (NOT STARTED)

Set up 2026-12-28 19:45 AEDT.  Nothing here has been analysed yet; this
file is the starting point for the ROC work.

## What ROC is

Digital ROC (Recover Original Colour, Applied Science Fiction / ASF, shipped
in Nikon Scan 4 as "Digital ROC") is a film-fading correction: it estimates
the original density curve of a faded film from the scan itself and rebuilds
the tone/colour.  It is the sibling of Digital GEM (grain) and Digital ICE
(dust), and like them it is a NIKON-SIDE post-process, not something the
scanner firmware does.  ROC is disabled unless Digital ICE is on (PROGRESS.md
note, 2026-12-2x) - remember that when capturing reference pairs.

## What is known (from the GEM work)

* `DRAGNKL1.dll` exports `SetROCAdjustment @ 0x1000daf0`; it just stores its
  argument to `_DAT_1032ae44`, and nothing in the DLL reads that address.
  So the exported setter is a stub in this build (or ROC is driven elsewhere).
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
| Windows 4.0.3 installer | `~/AIWorkspace/gem-re/NikonScan403.iso` | ISO 9660 (Windows 4.0.3) + HFS (Mac 4.0.2) hybrid, 313 MB |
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

## Open questions

* Is ROC implemented in DRAGNKL1.dll (a stage program) or in the host?
  The SetROCAdjustment stub and the stage-4 string pull both ways.
* Is the knob an 8-bit "ROC strength" 0-5 like GEM (the UI shows a slider)?
* Does ROC depend on the measured film dye curves (host colour tables) or
  on per-image statistics?
