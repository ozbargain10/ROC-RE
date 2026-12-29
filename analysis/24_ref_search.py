#!/usr/bin/env python3
"""Sliding-window correlation of the 3x556x354 reference over the 4000 dpi scan,
at a range of downscale factors and both 0/90 orientations, raw and VST.

Host-only (2026-12-29 15:40+ AEDT).  Companion to 23_ref_test.py.
"""
import numpy as np
from PIL import Image

LIVE = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/live24/'
CH = ['red', 'green', 'blue']


def resize(a, h, w):
    im = Image.fromarray(np.ascontiguousarray(a, dtype=np.float32), mode='F')
    return np.asarray(im.resize((w, h), Image.BILINEAR))


def boxsum(a, h, w):
    c = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.float64)
    c[1:, 1:] = np.cumsum(np.cumsum(a.astype(np.float64), 0), 1)
    return c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]


def ncc(I, T):
    from scipy.signal import fftconvolve
    T = T.astype(np.float64); I = I.astype(np.float64)
    h, w = T.shape
    N = h * w
    t = T - T.mean()
    tn = np.sqrt((t * t).sum())
    cc = fftconvolve(I, t[::-1, ::-1], mode='valid')
    sI = boxsum(I, h, w)
    sI2 = boxsum(I * I, h, w)
    var = sI2 - sI * sI / N
    var[var < 0] = 0
    den = np.sqrt(var) * tn
    den[den <= 0] = np.inf
    r = cc / den
    i = np.unravel_index(np.nanargmax(r), r.shape)
    return float(r[i]), int(i[0]), int(i[1])


def main():
    ref = np.fromfile(LIVE + 'dbg24_ref.bin', dtype='<f4').reshape(3, 556, 354)
    inlut = np.fromfile(LIVE + 'dbg23_inlut.bin', dtype='<f4').reshape(3, 65536)
    full = {c: np.load('/tmp/nk_full_%s.npy' % c) for c in CH}

    # pre-downsample x4 block means (raw and VST), so the resizes below are 0.9..1.1
    pre = {}
    for nm in CH:
        a = full[nm]
        H, W = a.shape
        H4, W4 = H // 4 * 4, W // 4 * 4
        pre[(nm, 'raw')] = a[:H4, :W4].reshape(H4 // 4, 4, W4 // 4, 4).mean((1, 3)).astype(np.float32)
        for i in range(3):
            v = inlut[i][a[:H4, :W4].astype(np.int32)]
            pre[(nm, 'vst', i)] = v.reshape(H4 // 4, 4, W4 // 4, 4).mean((1, 3)).astype(np.float32)

    results = []
    for s in (3.6, 3.8, 4.0, 4.113, 4.2, 4.4):
        Hd = int(round(3946 / s)); Wd = int(round(5959 / s))
        for mode in ('raw', 'vst'):
            for nm in CH:
                for i in range(3):
                    src = pre[(nm, mode)] if mode == 'raw' else pre[(nm, 'vst', i)]
                    img = resize(src, Hd, Wd)
                    for ang in (0, 1):
                        T = ref[i] if ang == 0 else np.rot90(ref[i], 1)
                        if img.shape[0] < T.shape[0] or img.shape[1] < T.shape[1]:
                            continue
                        r, dy, dx = ncc(img, T)
                        results.append((r, s, mode, nm, i, ang, dy, dx))
    results.sort(reverse=True)
    for t in results[:20]:
        r, s, mode, nm, i, ang, dy, dx = t
        print('r=%+.3f  s=%.3f %-3s scan.%-5s refch%d rot%d  offset (%d,%d) -> scan px (%d,%d)'
              % (r, s, mode, nm, i, ang, dx, dy, int(dx * s), int(dy * s)))
    print('median of all %d: %+.3f' % (len(results), np.median([t[0] for t in results])))


if __name__ == '__main__':
    main()
