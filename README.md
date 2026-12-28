# roc-re - Digital ROC reverse-engineering workspace (set up 2026-12-28)

Read `ROC.md` first: what is known, what is on disk, the plan.  Nothing has
been started.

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
