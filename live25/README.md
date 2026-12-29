# live25 - ETW trace of the SBP2 port driver (guest, 2026-12-29)

Purpose: find out which SCSI CDB Nikon Scan issues for its preview raster
(the `CFrescoPreviewMaidImage` reference, see ../PROGRESS.md).  Result: the
SBP2 port driver's ETW provider logs driver-level WPP events only; it does not
log the CDB, so the command remains unnamed.

## Files

| file | what |
|---|---|
| `sbp2.etl` | ETW session `sbp2trace` on provider `{6710597F-7319-4AAE-9B85-C8D87136A56B}` (SBP2 Port Driver Tracing Provider) during a **Preview** on the Coolscan 4000 ED |
| `sbp2scan.etl` | the same provider during a **full scan** (5959x3946) |
| `sbp2.csv`, `sbp2scan.csv`, `sbp2.xml` | `tracerpt` output from the guest (metadata only - provider GUIDs show as "Unknown", no payload is rendered without the WPP TMF) |
| `scsi.csv` | the StorPort session, header only: StorPort does not see the FireWire/SBP2 device |

`tracerpt` CSV/XML are derived; only the two `.etl` files matter.

## How it was captured (guest, Win7 VM)

```
logman start sbp2trace -ets -p {6710597f-7319-4aae-9b85-c8d87136a56b} 0xffffffffffffffff 0xff -o C:\drag\sbp2.etl
  ... Nikon Scan preview ...
logman stop sbp2trace -ets
```

Needed elevation: `EnableLUA=0` was written into the guest SOFTWARE hive
offline so a plain cmd is elevated.  The trace is `xperf`-style WPP; the
provider GUIDs in `sbp2.csv` were resolved with `logman query providers`.

## Decode (host)

```
/tmp/etlenv/bin/python analysis/31_etw_sbp2.py live25/sbp2.etl live25/sbp2scan.etl
```

* `sbp2.etl` - 1516 events; ids 45, 100, 102, 17, 108, 43, 50, 47, 103, 62, 48
* `sbp2scan.etl` - 6238 events; same ids plus 69, 71
* payload lengths 16, 20 or 40 bytes - every one a fixed-shape WPP record
  (thread id / counters / a small struct); **no CDB bytes, no data length, no
  LBA anywhere**

Sample (id 103, 40 B payload, the longest there is):

```
0d000000 00000000 00000000 e020a285  00000000 02000000 04000000 01000000 02000000 58020000
```

So the CDB route via ETW ends here.  The alternatives that remain are named in
../PROGRESS.md ("the reference").
