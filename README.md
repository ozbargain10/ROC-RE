# roc-re - Digital ROC reverse-engineering workspace (set up 2026-12-28)

Read `ROC.md` first: what is known, what is on disk, the plan.

Status (2026-12-29): the ROC maths is fully specified and verified against the
live DLL (gain, six cross-channel coefficients, unmix, VST inlut builder,
level LUT builder - the chain reproduces a real 16-bit scan to 0.013 of 65535).
It is **not portable**: the level LUT is built from a per-scan normalisation
reference that Nikon Scan's host produces from its own internal preview image
(`CFrescoPreviewMaidImage`, Strato), which nkscan cannot obtain.  `nkfilm`
ships an approximate ROC (`nkfilm/roc.py`) instead.  `docs/rocpair_preview.jpg`
shows the controlled ROC 0 / ROC 5 pair (rocA | rocB | difference x2).

The live machine dumps the analysis scripts use are in `live23/` and `live24/`;
`captures/` (the 70 MB TIFFs) was deleted after the work - see ROC.md for their
sha256 and how they were captured.

Contents:
- `ROC.md`             state of knowledge + plan
- `win403/`            Windows 4.0.3 installer, EN user, partial extraction
  - `Nikon Scan 4/EN/Disk1..8`, `data*.cab` / `data*.hdr`  (InstallShield)
  - `extracted/`, `ex1/`  data1.cab payloads (unshield; the later volumes
    cannot be opened by unshield - multi-volume cabinet)
  The binaries to work with are NOT here: they are in the Wine prefix
  (`gem-re/wine32/.../DRAGNKL1.dll`) and the Ghidra project for
  `NikonScan4.ds`.

Related directories:
- `~/AIWorkspace/nikonscan-mac/`   Mac build recovered 2026-12-28 19:43
  - `macvol.hfs`                   HFS volume carved from the ISO tail
  - `mac_installer_classic.bin`    the Mac Installer VISE archive (EN)
  - `mac_extracted/files/`         683 files: `DRAGNKL1` (PPC PEF, 707 KB),
                                   `Nikon Scan 4 PI`, `ICENKNX2`, `DICE.shl`, ...
  - `NS4.dsk` / `dsk/`             the classic installer disk image
  - `hfsenv/`                      venv with machfs + installer-vise
- `~/AIWorkspace/gem-re/`          GEM workspace (Ghidra, Wine, scans)
- `~/AIWorkspace/gem-re/NikonScan403.iso`  Win 4.0.3 (ISO 9660) + Mac 4.0.2
                                   (HFS, tail at 153,372,160)
- `~/AIWorkspace/nkscan-film/`     the port; `GEM.md` has the GEM record
