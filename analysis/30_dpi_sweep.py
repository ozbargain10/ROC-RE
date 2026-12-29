#!/usr/bin/env python3
"""Test B: is the 3x556x354 normalisation reference matched by a scan at the
reference's own sampling density (about 360 dpi) instead of a downscale?

Host-only, 2026-12-29 17:35+ AEDT.

  scan phase   : frame 0 of the loaded holder, full frame (42, 0, 6001, 3946),
                 scan_frame(dpi=d) for d in 330..400 step 5, raw u16 planes to
                 OUT/scan_<req>_<ch>.npy and OUT/sweep.json
                 (the unit rounds to its own ladder, so `reported` is the
                 dpi that matters; duplicates are kept, the caller can dedupe)
  correlate    : each plane resized to 354 x 556 (plain and rotated 90/270),
                 raw / log1p / sqrt, Pearson r against the reference channels
                 (ro c-re/live24/dbg24_ref.bin, 3 x 556 x 354 f32)

Usage: 30_dpi_sweep.py scan [OUT]      (needs the scanner on /dev/sg0)
       30_dpi_sweep.py correlate [OUT]
"""
import json
import os
import sys
import time

import numpy as np

LIVE = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/live24/'
FRAME = (42, 0, 6001, 3946)
CH = ['red', 'green', 'blue']
DPIS = list(range(330, 405, 5))
RH, RW = 556, 354


def scan(outdir):
    import nkscan
    os.makedirs(outdir, exist_ok=True)
    meta = []
    with nkscan.Session('/dev/sg0') as s:
        for dpi in DPIS:
            t0 = time.time()
            try:
                r = s.scan_frame(FRAME, dpi=dpi)
            except Exception as e:  # keep the sweep going, record the refusal
                print('dpi %d: FAILED %r' % (dpi, e), flush=True)
                meta.append({'requested': dpi, 'error': repr(e)})
                continue
            dt = time.time() - t0
            for ch, a in r.colors.items():
                np.save(os.path.join(outdir, 'scan_%03d_%s.npy' % (dpi, ch)), a)
            m = {'requested': dpi, 'reported': r.dpi, 'rows': r.rows,
                 'cols': r.cols, 'complete': bool(r.complete),
                 'blocks': int(r.blocks), 'exposures': dict(r.exposures),
                 'secs': round(dt, 1)}
            print(m, flush=True)
            meta.append(m)
    json.dump(meta, open(os.path.join(outdir, 'sweep.json'), 'w'), indent=1)


def resize(a, h, w):
    from PIL import Image
    im = Image.fromarray(np.ascontiguousarray(a, dtype=np.float32), mode='F')
    return np.asarray(im.resize((w, h), Image.BILINEAR))


def pearson(x, y):
    x = x.astype(np.float64).ravel()
    y = y.astype(np.float64).ravel()
    x = x - x.mean()
    y = y - y.mean()
    d = np.sqrt((x * x).sum() * (y * y).sum())
    return float((x * y).sum() / d) if d > 0 else float('nan')


def vst_planes(outdir, d):
    """Per-scan VST transforms (the DLL noise-table inlut, f9^2 = 1)."""
    import sys
    sys.path.insert(0, '/home/dylan/AIWorkspace/PROJECTS/Coolscan/nkscan-film')
    from nkfilm import dllmeasure as dm
    chans = [np.load(os.path.join(outdir, 'scan_%03d_%s.npy' % (d, c)))
             for c in CH]
    rgb = np.stack(chans, axis=-1)
    luts, _, _ = dm.frame_inlut(rgb, 1.0)
    return [luts[i][chans[i].astype(np.int32)].astype(np.float32) for i in range(3)]


def correlate(outdir):
    ref = np.fromfile(LIVE + 'dbg24_ref.bin', dtype='<f4').reshape(3, RH, RW)
    meta = json.load(open(os.path.join(outdir, 'sweep.json')))
    orients = (('asis', lambda a: a), ('rot90', np.rot90),
               ('rot270', lambda a: np.rot90(a, 3)))
    rows = []
    vst = {}
    print('%3s %5s %-6s %-4s | %s | best' % ('req', 'rep', 'orient', 'tf',
                                             '  '.join('ref ch%d' % i for i in range(3))))
    for m in meta:
        if 'error' in m:
            continue
        d = m['requested']
        planes = {c: np.load(os.path.join(outdir, 'scan_%03d_%s.npy' % (d, c)))
                  for c in CH}
        vst[d] = vst_planes(outdir, d)
        for onm, ofn in orients:
            for tnm in ('raw', 'log', 'sqrt', 'vst'):
                r = []
                for i in range(3):
                    best = (-2.0, '')
                    for ci, ch in enumerate(CH):
                        p = planes[ch]
                        if tnm == 'vst':
                            q = vst[d][ci]
                        else:
                            q = p.astype(np.float32)
                            if tnm == 'log':
                                q = np.log1p(q)
                            elif tnm == 'sqrt':
                                q = np.sqrt(q)
                        q = resize(ofn(q), RH, RW)
                        v = pearson(q, ref[i])
                        if v > best[0]:
                            best = (v, ch)
                    r.append(best)
                print('%3d %5d %-6s %-4s | %s | %s' % (
                    d, m['reported'], onm, tnm,
                    '  '.join('%+.3f (%s)' % (v, c) for v, c in r),
                    max(v for v, _ in r)), flush=True)
                rows.append({'requested': d, 'reported': m['reported'],
                             'orient': onm, 'tf': tnm,
                             'r': [v for v, _ in r], 'chan': [c for _, c in r],
                             'max': max(v for v, _ in r)})
    json.dump(rows, open(os.path.join(outdir, 'corr.json'), 'w'), indent=1)
    best = max(rows, key=lambda x: x['max']) if rows else None
    if best:
        print('BEST', best)


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'correlate'
    out = sys.argv[2] if len(sys.argv) > 2 else '/tmp/dpi_sweep'
    {'scan': scan, 'correlate': correlate}[cmd](out)
