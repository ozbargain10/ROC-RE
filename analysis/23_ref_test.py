#!/usr/bin/env python3
"""Is the 3x556x354 normalisation reference the same picture as nkscan's output?

Host-only, 2026-12-29 15:40+ AEDT.

ref    = roc-re/live24/dbg24_ref.bin (3 x 556 rows x 354 cols, f32, VST domain)
inlut  = roc-re/live24/dbg23_inlut.bin (3 x 65536 f32, the VST LUT of the same scan)
prescan= /tmp/nk_p285_*.npy (281 x 425 u16, nkscan frame 0 at 285 dpi)
scan   = /tmp/nk_full_*.npy (3946 x 5959 u16, nkscan frame 0 at 4000 dpi)

Normalised cross-correlation (Pearson r) via FFT over every valid position of the
template in the image (valid offsets only), for raw / VST (inlut) / log1p / sqrt,
and with the image transposed too.
"""
import numpy as np
from PIL import Image

LIVE = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/live24/'
CH = ['red', 'green', 'blue']


def resize(a, h, w):
    im = Image.fromarray(np.ascontiguousarray(a, dtype=np.float32), mode='F')
    return np.asarray(im.resize((w, h), Image.BILINEAR))


def boxsum(a, h, w):
    """sum over every h x w window (valid positions)."""
    c = np.zeros((a.shape[0] + 1, a.shape[1] + 1), dtype=np.float64)
    c[1:, 1:] = np.cumsum(np.cumsum(a.astype(np.float64), 0), 1)
    return c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]


def ncc(I, T):
    """Pearson r of T (h,w) against I (H,W) at every valid offset. Returns (rmax, dy, dx)."""
    T = T.astype(np.float64); I = I.astype(np.float64)
    h, w = T.shape
    H, W = I.shape
    N = h * w
    t = T - T.mean()
    tn = np.sqrt((t * t).sum())
    # cross-correlation
    from scipy.signal import fftconvolve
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


def vst_form(a, lut):
    return lut[a.astype(np.int32)]


def transforms(p):
    return (('raw', p.astype(np.float32)),
            ('log', np.log1p(p.astype(np.float32))),
            ('sqrt', np.sqrt(p.astype(np.float32), dtype=np.float32)))


def main():
    ref = np.fromfile(LIVE + 'dbg24_ref.bin', dtype='<f4').reshape(3, 556, 354)
    inlut = np.fromfile(LIVE + 'dbg23_inlut.bin', dtype='<f4').reshape(3, 65536)
    p285 = {c: np.load('/tmp/nk_p285_%s.npy' % c) for c in CH}
    full = {c: np.load('/tmp/nk_full_%s.npy' % c) for c in CH}

    print('== ref planes ==')
    for i in range(3):
        print('  ch%d mean %.4f min %.4f max %.4f' % (i, ref[i].mean(), ref[i].min(), ref[i].max()))

    print()
    print('== Test A: 285 dpi prescan, whole 281x425 -> 354x556, every pairing/mode/orientation ==')
    best = []
    for i in range(3):
        for nm in CH:
            p = p285[nm]
            modes = list(transforms(p)) + [
                ('vst', vst_form(p, inlut[i])),
                ('log_vst', np.log1p(vst_form(p, inlut[i]))),
                ('sqrt_vst', np.sqrt(vst_form(p, inlut[i])))]
            for mode, x in modes:
                for tr in (False, True):
                    xx = x.T if tr else x
                    img = resize(xx, 556, 354)
                    pad = np.pad(img, 30, mode='edge')
                    r, dy, dx = ncc(pad, ref[i])
                    best.append((r, mode, nm, i, tr, dy - 30, dx - 30))
    best.sort(reverse=True)
    for t in best[:12]:
        print('   r=%+.3f %-8s prescan.%-5s ref ch%d %s dy=%d dx=%d' % (t[0], t[1], t[2], t[3], 'T' if t[4] else ' ', t[5], t[6]))
    print('  --- worst ---')
    for t in best[-3:]:
        print('   r=%+.3f %-8s prescan.%-5s ref ch%d %s dy=%d dx=%d' % (t[0], t[1], t[2], t[3], 'T' if t[4] else ' ', t[5], t[6]))

    print()
    print('== Test B: 4000 dpi whole frame -> 354x556, best pairing ==')
    for mode in ('raw', 'vst'):
        rows = []
        for i in range(3):
            for nm in CH:
                a = full[nm]
                # 4x block mean first (float), then resize to the ref grid (cheap, robust)
                a4 = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3)).astype(np.float32)
                if mode == 'vst':
                    # VST on the raw values, then average
                    a = vst_form(a, inlut[i])
                    a4 = a.reshape(a.shape[0] // 2, 2, a.shape[1] // 2, 2).mean((1, 3))
                img = resize(a4, 556, 354)
                pad = np.pad(img, 30, mode='edge')
                r, dy, dx = ncc(pad, ref[i])
                rows.append((r, 'ref ch%d vs %s' % (i, nm), dy - 30, dx - 30))
        rows.sort(reverse=True)
        for q in rows[:4]:
            print('  %-3s r=%+.3f  %-22s dy=%d dx=%d' % (mode, *q))

    print()
    print('== Test C: slide the 556x354 ref over the scan downscaled by ~4.11 (1449x966) ==')
    for mode in ('raw', 'vst'):
        for i in range(3):
            for nm in CH:
                a = full[nm] if mode == 'raw' else vst_form(full[nm], inlut[i])
                H, W = a.shape
                H4, W4 = (H // 4) * 4, (W // 4) * 4
                b = a[:H4, :W4].reshape(H4 // 4, 4, W4 // 4, 4).mean((1, 3)).astype(np.float32)
                img = resize(b, 966, 1449)
                r, dy, dx = ncc(img, ref[i])
                print('  %-3s ref ch%d vs %-5s r=%+.3f  offset (%d,%d) in 1449x966 -> scan px x=%d y=%d'
                      % (mode, i, nm, r, dx, dy, dx * 4, dy * 4))


if __name__ == '__main__':
    main()
