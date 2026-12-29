#!/usr/bin/env python3
"""attachdbg24 host check: the chain on 229 live 16-bit block pairs.

Inputs (gem-re/up/):
  dbg24_ins.bin     NSAMP x 768 u16  (in_block at FUN_10016830 entry, ch-major)
  dbg24_outs.bin    NSAMP x 768 f32  (out_block at FUN_100156a0's exit)
  dbg24_samples.txt slot index ins_got outs_got
  dbg23_inlut.bin   3 x 65536 f32    (ctx+0x2940, the live input LUT)
  dbg22_levellut.bin 3 x 65536 f32   (ctx+0x659c, the live level LUT)
  dbg22_sum.txt     six k, ramp (ctx+0x2950..295c)

For every sample:
  y = inlut[in]                       (u16 -> VST float)
  o = unmix(y, k)                     (FUN_10016830)
  out = level(o, levellut, rmin, rmax) (FUN_100156a0: floor + linear interp)
compare with the dumped out_block (round and unrounded).
"""
import re
import numpy as np

UP = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
NSAMP = 229


def parse_summary():
    t = open(UP + 'dbg22_sum.txt', errors='replace').read().replace('\r', '')
    k = [float(x) for x in re.search(r'six k\): (.+)', t).group(1).split()]
    rmin = [float(x) for x in re.search(r'ramp ctx\+0x2950 min\[3\]: (.+)', t).group(1).split()]
    rmax = [float(x) for x in re.search(r'ramp ctx\+0x295c max\[3\]: (.+)', t).group(1).split()]
    return np.array(k), np.array(rmin), np.array(rmax)


def unmix(y, k):
    k0, k1, k2, k3, k4, k5 = k
    nR = 1 / np.sqrt(1 - k4 ** 2 - k0 ** 2)
    nG = 1 / np.sqrt(1 - k3 ** 2 - k2 ** 2)
    nB = 1 / np.sqrt(1 - k5 ** 2 - k1 ** 2)
    return ((y[0] - k4 * y[2] - k0 * y[1]) * nR,
            (y[1] - k3 * y[0] - k2 * y[2]) * nG,
            (y[2] - k5 * y[1] - k1 * y[0]) * nB)


def level(o, lut, rmin, rmax):
    out = []
    for c in range(3):
        t = (o[c] - rmin[c]) * (65535.0 / (rmax[c] - rmin[c]))
        tc = np.clip(t, 0, 65535)
        i0 = np.floor(tc).astype(int)
        i1 = np.minimum(i0 + 1, 65535)
        f = tc - i0
        v = lut[c][i0] * (1 - f) + lut[c][i1] * f
        v = np.where(t <= 0, lut[c][0], v)
        v = np.where(t >= 65535, lut[c][65535], v)
        out.append(v)
    return np.stack(out)


def main():
    ins = np.fromfile(UP + 'dbg24_ins.bin', dtype='<u2').reshape(NSAMP, 3, 256).astype(np.int64)
    outs = np.fromfile(UP + 'dbg24_outs.bin', dtype='<f4').reshape(NSAMP, 3, 256).astype(np.float64)
    inlut = np.fromfile(UP + 'dbg23_inlut.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
    lev = np.fromfile(UP + 'dbg22_levellut.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
    k, rmin, rmax = parse_summary()
    print('k   ', k)
    print('rmin', rmin, 'rmax', rmax)

    # saturated = any of the three input channels at 65535 (or out at 65535)
    sat = ((ins == 65535).any(axis=(1, 2)) | (outs >= 65535.0).any(axis=(1, 2)))
    print('saturated samples: %d of %d' % (int(sat.sum()), NSAMP))

    for use_sat in (False, True):
        sel = np.ones(NSAMP, bool) if use_sat else ~sat
        if sel.sum() == 0:
            continue
        errs = []
        ex = 0
        tot = 0
        for c in range(3):
            e = []
            for i in np.where(sel)[0]:
                y = inlut[c][ins[i, c]]
                yy = [inlut[cc][ins[i, cc]] for cc in range(3)]
                o = unmix(yy, k)
                v = level(np.stack(o), lev, rmin, rmax)
                e.append(np.abs(np.round(v[c]) - outs[i, c]).max())
            e = np.array(e)
            errs.append((e.max(), e.mean()))
            tot += e.size
            ex += int((e == 0).sum())
        print('%s: n=%d   round(chain) vs out_block  max|d| per ch %s  mean %s  exact %d/%d'
              % ('ALL' if use_sat else 'non-saturated', int(sel.sum()),
                 ['%.3g' % m for m, _ in errs], ['%.3g' % a for _, a in errs], ex, tot))

    # detail on the worst non-saturated sample
    i = int(np.argmax([np.abs(np.round(level(np.stack(unmix(
        [inlut[cc][ins[i, cc]] for cc in range(3)], k)), lev, rmin, rmax)) - outs[i]).max()
        for i in range(NSAMP)]))
    yy = [inlut[cc][ins[i, cc]] for cc in range(3)]
    v = level(np.stack(unmix(yy, k)), lev, rmin, rmax)
    print('worst sample slot %d: max|d| %.4g' % (i, np.abs(np.round(v) - outs[i]).max()))
    for c in range(3):
        print('  ch%d in[0:6] %s out[0:6] %s model[0:6] %s'
              % (c, ins[i, c, :6], outs[i, c, :6].round(1), v[c, :6].round(1)))


if __name__ == '__main__':
    main()
