#!/usr/bin/env python3
"""The live scan of 14:54-15:00 (attachdbg23) - the whole chain on its own numbers.

Inputs (roc-re/live23/):
  dbg23_stat.bin     the 3 x 256 x 256 level x deviation stat at FUN_10017140 entry
  dbg23_noise.bin    the 3 x 256 noise table after FUN_10017140  (base+0x327860)
  dbg23_inlut.bin    the 3 x 65536 inlut after FUN_100183a0      (ctx+0x2940)
  dbg22_levellut.bin the 3 x 65536 level LUT                     (ctx+0x659c..)
  dbg22_sum.txt      the LEV dump text: six k, ramp, gain, mode
  rocD.tif           the image saved from the same scan (Save As)

Checks:
  (1) FUN_10017140 model (17_f17140_model.py) on the live stat -> the live noise table
  (2) FUN_100183a0 model (19_build_lut.py, with the per-channel f9) -> the live inlut
  (3) the chain on the live inlut + live k + live level LUT vs the saved image
"""
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None

LIVE = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/live23/'
ROC = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/captures/rocpair/rocD.tif'
X0, Y0, W, H = 252, 350, 1456, 2272

# from dbg22_sum.txt (the LEV hit of the same scan)
K = np.array([0.0828425363, 0.0688930675, 0.070859842, 0.0932595059,
              0.0530174784, 0.0817931518])
RMIN, RMAX = 0.940877259, 5.21336412
CTX40, CTX44, CTX48, CTX2C = 22795.123, 65416.1445, 8404.10352, 17.7420769
F9_INTS = (259, 288, 286)       # solved from the live inlut (see the note)
F32 = np.float32


def unmix(y, k):
    k0, k1, k2, k3, k4, k5 = k
    nR = 1 / np.sqrt(1 - k4 ** 2 - k0 ** 2)
    nG = 1 / np.sqrt(1 - k3 ** 2 - k2 ** 2)
    nB = 1 / np.sqrt(1 - k5 ** 2 - k1 ** 2)
    return ((y[0] - k4 * y[2] - k0 * y[1]) * nR,
            (y[1] - k3 * y[0] - k2 * y[2]) * nG,
            (y[2] - k5 * y[1] - k1 * y[0]) * nB)


def level(o, lvllut, rmin, rmax):
    idx = np.clip((o - rmin) * 65535.0 / (rmax - rmin), 0, 65535)
    i0 = np.floor(idx).astype(int)
    f = idx - i0
    i1 = np.minimum(i0 + 1, 65535)
    out = []
    for c in range(3):
        out.append(lvllut[c][i0[c]] * (1 - f[c]) + lvllut[c][i1[c]] * f[c])
    return np.stack(out)


def chain(img8, inlut, k, lvllut, rmin, rmax, mult=257):
    raw = img8.astype(np.int64) * mult
    y = np.stack([inlut[c][np.clip(raw[..., c], 0, 65535)] for c in range(3)]).astype(np.float64)
    o = np.stack(unmix(y, k))
    return (level(o, lvllut, rmin, rmax) / 257.0).reshape(3, -1).T


def build_inlut_x87(noise, f9_ints, ctx40, ctx44, ctx48, ctx2c):
    """FUN_100183a0 as the asm does it: f9^2 = f32((int * f32(1/499) * sqrt(0.4f*ctx2c))^2),
    accumulator and prev rounded to f32 at every step."""
    inv255 = float(F32(1.0 / 255.0))
    s = np.sqrt(float(F32(0.4)) * float(F32(ctx2c)))
    out = np.zeros((3, 65536), dtype=np.float32)
    for ch in range(3):
        P = f9_ints[ch] * float(F32(1.0 / 499.0)) * s
        f92 = float(F32(P * P))

        def noise_at(x, ch=ch):
            xc = min(max(x, ctx48), ctx44)
            t = 255.0 * (xc - ctx48) / (ctx44 - ctx48)
            i0 = int(t)
            i1 = min(i0 + 1, 255)
            frac = t - i0
            n0 = float(noise[ch][i0])
            n1 = float(noise[ch][i1])
            return (n0 * (1.0 - frac) + n1 * frac) * inv255 * ctx40

        n0 = noise_at(0.0) * f92
        prev = float(F32(1.0 / n0 if n0 else 1.0))
        acc = 0.0
        for v in range(1, 65536):
            n = noise_at(float(v)) * f92
            f = 1.0 if n == 0 else 1.0 / n
            acc = float(F32((prev + f) * 0.5 + acc))
            out[ch, v] = acc
            prev = float(F32(f))
    return out


def main():
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'm17', '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/analysis/17_f17140_model.py')
    m17 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m17)

    stat = np.fromfile(LIVE + 'dbg23_stat.bin', dtype='<f4').reshape(3, 256, 256)
    noise_live = np.fromfile(LIVE + 'dbg23_noise.bin', dtype='<f4').reshape(3, 256)
    inlut_live = np.fromfile(LIVE + 'dbg23_inlut.bin', dtype='<f4').reshape(3, 65536)
    lev_live = np.fromfile(LIVE + 'dbg22_levellut.bin', dtype='<f4').reshape(3, 65536)

    # (1) stat -> noise table
    got = m17.noise_table(stat)
    d = np.abs(got - noise_live)
    print('(1) FUN_10017140 on the live stat: max|diff| %.6g  cells differing %d of %d'
          % (d.max(), int((d > 0).sum()), d.size))

    # (2) noise table -> inlut
    lut = build_inlut_x87(noise_live, F9_INTS, CTX40, CTX44, CTX48, CTX2C)
    d = np.abs(lut.astype(np.float64) - inlut_live.astype(np.float64))
    print('(2) FUN_100183a0 on the live noise table (f9 ints %s): max|diff| %.6g  exact %d of %d'
          % (F9_INTS, d.max(), int((d == 0).sum()), d.size))

    # (3) chain on the live numbers vs the saved image
    img = np.asarray(Image.open(ROC))[Y0:Y0 + H, X0:X0 + W]
    tgt = img.reshape(-1, 3).astype(np.float64)
    out = chain(img, inlut_live, K, lev_live, RMIN, RMAX)
    dd = out - tgt
    print('(3) chain on rocD (live inlut + live k + live level LUT) vs rocD itself')
    print('    rocD mean %6.2f %6.2f %6.2f' % tuple(tgt.mean(0)))
    print('    out  mean %6.2f %6.2f %6.2f' % tuple(out.mean(0)))
    print('    RMS %6.2f %6.2f %6.2f   meanabs %6.2f %6.2f %6.2f   exact %.2f%%'
          % (*np.sqrt((dd ** 2).mean(0)), *np.abs(dd).mean(0), 100.0 * (dd == 0).all(1).mean()))
    for c, name in enumerate('RGB'):
        q = np.percentile(tgt[:, c], [10, 30, 50, 70, 90])
        print('    %s decile tgt -> out:' % name,
              ' | '.join('%d->%d' % (q[i], out[:, c][np.abs(tgt[:, c] - q[i]) < 3].mean())
                         for i in range(5)))


if __name__ == '__main__':
    main()
