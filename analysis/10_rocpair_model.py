#!/usr/bin/env python3
"""The 0x0b chain model against the controlled rocA -> rocB pair (2026-12-29).

Inputs: roc-re/captures/rocpair/rocA.tif, rocB.tif, and the probe111/112 outputs
        in gem-re/wine32/drive_c/drag/ (p111_full.bin, p111ownk_full.bin,
        p111b_full.bin, p112_full.bin) - block-major 16x16 f32 from
        FUN_10016830 + FUN_100156a0, as DRAGCore case 0x0b runs them.

Usage: 10_rocpair_model.py src      -> write src_rocA.bin (crop) and src_full.bin (whole frame)
       10_rocpair_model.py compare  -> mean / RMS / mean-abs / decile transfer vs rocB
"""
import sys
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROCP = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/captures/rocpair/'
DRAG = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
X0, Y0, W, H = 252, 350, 1456, 2272     # the chain geometry probe110 runs (91x142 blocks of 16x16)


def src():
    a = np.asarray(Image.open(ROCP + 'rocA.tif'))
    (a[Y0:Y0 + H + 16, X0:X0 + W].astype(np.uint16) << 4).astype('<u2').tofile(DRAG + 'src_rocA.bin')
    (a.astype(np.uint16) << 4).astype('<u2').tofile(DRAG + 'src_full.bin')
    print('written src_rocA.bin (1469x2275 crop) and src_full.bin (5959x3946)')


def load(name):
    raw = np.fromfile(DRAG + name, dtype='<f4')
    return raw.reshape(142, 91, 3, 16, 16).transpose(0, 3, 1, 4, 2).reshape(H, W, 3) / 257.0


def compare():
    a = np.asarray(Image.open(ROCP + 'rocA.tif'))[Y0:Y0 + H, X0:X0 + W].astype(np.float64)
    b = np.asarray(Image.open(ROCP + 'rocB.tif'))[Y0:Y0 + H, X0:X0 + W].astype(np.float64)
    print('rocB target           mean %7.2f %7.2f %7.2f' % tuple(b.reshape(-1, 3).mean(0)))

    def stats(tag, x):
        d = x - b
        print(f'{tag:22s} mean {x[...,0].mean():7.2f} {x[...,1].mean():7.2f} {x[...,2].mean():7.2f}'
              f' | diff {d[...,0].mean():+7.2f} {d[...,1].mean():+7.2f} {d[...,2].mean():+7.2f}'
              f' | RMS {np.sqrt((d[...,0]**2).mean()):6.2f} {np.sqrt((d[...,1]**2).mean()):6.2f} {np.sqrt((d[...,2]**2).mean()):6.2f}'
              f' | meanabs {np.abs(d[...,0]).mean():6.2f} {np.abs(d[...,1]).mean():6.2f} {np.abs(d[...,2]).mean():6.2f}')

    stats('rocA (null model)', a)
    for tag, f in (('build4 crop ref +k', 'p111_full.bin'), ('build4 own k', 'p111ownk_full.bin'),
                   ('build (no ref unmix)', 'p111b_full.bin'), ('build4 full-frame ref', 'p112_full.bin')):
        stats(tag, load(f))
    m = load('p112_full.bin')
    for c, nm in enumerate('RGB'):
        edges = np.percentile(a[..., c], np.arange(10, 100, 10))
        row = []
        for i in range(10):
            lo = edges[i - 1] if i > 0 else -1e9
            hi = edges[i] if i < 9 else 1e9
            sel = (a[..., c] > lo) & (a[..., c] <= hi)
            row.append(f'{a[...,c][sel].mean():.0f}->{b[...,c][sel].mean():.0f}/{m[...,c][sel].mean():.0f}')
        print(nm, 'rocA decile -> rocB / model(p112):', ' | '.join(row))


if __name__ == '__main__':
    (src if sys.argv[1] == 'src' else compare)()
