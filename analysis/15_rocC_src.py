#!/usr/bin/env python3
"""Decisive run (Ultron 13:02 step 2): the scan whose reference we dumped
(dbg18) also saved its own image, rocC.tif (guest Desktop\\Image1.tif).
This script writes the chain input from rocC's own pixels in the same geometry
as src_rocA.bin (X0,Y0,W,H crop, <<4) and compares a harness output against it.
"""
import sys
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROCP = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/captures/rocpair/'
DRAG = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
X0, Y0, W, H = 252, 350, 1456, 2272


def src():
    a = np.asarray(Image.open(ROCP + 'rocC.tif'))
    (a[Y0:Y0 + H + 16, X0:X0 + W].astype(np.uint16) << 4).astype('<u2').tofile(DRAG + 'src_rocC.bin')
    print('written src_rocC.bin (%dx%d crop)' % (W, H + 16))


def load(name):
    raw = np.fromfile(DRAG + name, dtype='<f4')
    return raw.reshape(142, 91, 3, 16, 16).transpose(0, 3, 1, 4, 2).reshape(H, W, 3) / 257.0


def compare():
    c = np.asarray(Image.open(ROCP + 'rocC.tif'))[Y0:Y0 + H, X0:X0 + W].astype(np.float64)
    print('rocC target          mean %7.2f %7.2f %7.2f' % tuple(c.reshape(-1, 3).mean(0)))
    for name in sys.argv[2:]:
        x = load(name)
        d = x - c
        print(f'{name:24s} mean {x[...,0].mean():7.2f} {x[...,1].mean():7.2f} {x[...,2].mean():7.2f}'
              f' | diff {d[...,0].mean():+7.2f} {d[...,1].mean():+7.2f} {d[...,2].mean():+7.2f}'
              f' | RMS {np.sqrt((d[...,0]**2).mean()):6.2f} {np.sqrt((d[...,1]**2).mean()):6.2f} {np.sqrt((d[...,2]**2).mean()):6.2f}'
              f' | meanabs {np.abs(d[...,0]).mean():6.2f} {np.abs(d[...,1]).mean():6.2f} {np.abs(d[...,2]).mean():6.2f}'
              f' | exact {np.mean(x == c)*100:.2f}%')
    # deciles of rocC -> target/model
    for name in sys.argv[2:]:
        x = load(name)
        for ch, nm in enumerate('RGB'):
            edges = np.percentile(c[..., ch], np.arange(10, 100, 10))
            row = []
            for i in range(10):
                lo = edges[i - 1] if i > 0 else -1e9
                hi = edges[i] if i < 9 else 1e9
                sel = (c[..., ch] > lo) & (c[..., ch] <= hi)
                row.append(f'{c[..., ch][sel].mean():.0f}->{x[..., ch][sel].mean():.0f}')
            print(name, nm, 'rocC decile -> model:', ' | '.join(row))


if __name__ == '__main__':
    (src if sys.argv[1] == 'src' else compare)()
