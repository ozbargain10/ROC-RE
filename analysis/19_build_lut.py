#!/usr/bin/env python3
"""FUN_100176b0 (noise lookup) + FUN_100183a0 (inlut builder) model.

FUN_100176b0(ch, x, ctx) from asm 0x100176b0:
    xc = clamp(x, ctx[0x48], ctx[0x44])
    t  = 255 * (xc - ctx[0x48]) / (ctx[0x44] - ctx[0x48])   (1.0 if the two are equal)
    i0 = trunc(t); i1 = min(i0+1, 255); frac = t - i0
    return (noise[ch][i0]*(1-frac) + noise[ch][i1]*frac) * (1/255) * ctx[0x40]

FUN_100183a0(ctx) from decomp 17679 / asm 0x100183a0:
    per channel:  f9 = ftol(ST0) * (1/499) * ST0        (ST0 = x87 leftover at the call)
                  f(v) = 1 / (FUN_100176b0(ch, v, ctx) * f9 * f9)   (1.0 if zero)
                  LUT[0] = 0; LUT[v] = (f(v-1)+f(v))/2 + LUT[v-1]
                  ctx[0x58+4ch] = 49150 / LUT[65535];  ctx[0x4c+4ch] = 1 / that

NOTE: the noise term is multiplied by f9*f9, NOT squared with it:
      f = 1/(noise * f9^2)  ->  LUT(v) ~ C * sum 1/noise.
"""
import sys
import numpy as np

F32 = np.float32


def noise_at(noise, ch, x, ctx40, ctx44, ctx48):
    xc = min(max(x, ctx48), ctx44)
    if ctx44 == ctx48:
        t = 1.0
    else:
        t = 255.0 * (xc - ctx48) / (ctx44 - ctx48)
    i0 = int(t)
    i1 = i0 + 1
    if i1 > 255:
        i1 = 255
    frac = t - i0
    n0 = float(noise[ch][i0 & 0xffff])
    n1 = float(noise[ch][i1 & 0xffff])
    return (n0 * (1.0 - frac) + n1 * frac) * float(F32(1.0 / 255.0)) * ctx40


def build_inlut(noise, ctx40, ctx44, ctx48, f9=1.0):
    """returns LUT (3,65536) float32 and the ctx 0x58 values"""
    out = np.zeros((3, 65536), dtype=np.float32)
    tail = np.zeros(3, dtype=np.float32)
    f92 = float(F32(f9 * f9))
    for ch in range(3):
        acc = 0.0
        out[ch, 0] = 0.0
        # f(0) is computed too and kept in local_10 for the v=1 trapezoid
        n = noise_at(noise, ch, 0.0, ctx40, ctx44, ctx48) * f92
        prev = 1.0 if n == 0.0 else 1.0 / n
        for v in range(1, 65536):
            n = noise_at(noise, ch, float(v), ctx40, ctx44, ctx48) * f92
            if n == 0.0:
                f = 1.0
            else:
                f = 1.0 / n
            acc = (prev + f) * 0.5 + acc
            out[ch, v] = float(F32(acc))
            prev = f
        tail[ch] = float(F32(49150.0 / out[ch, 65535]))
    return out, tail


if __name__ == '__main__':
    drag = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
    noise = np.fromfile(drag + 'noisetab2.bin', dtype='<f4').reshape(3, 256)
    ctx40, ctx44, ctx48 = 54217.2969, 54416.3672, 5779.38281
    lut, tail = build_inlut(noise, ctx40, ctx44, ctx48, 1.0)
    ref = np.fromfile(drag + 'invst_rebuilt.bin', dtype='<f4').reshape(3, 65536)
    print('tail (ctx+0x58) at f9=1:', tail)
    for ch in range(3):
        a = lut[ch].astype(np.float64)
        b = ref[ch].astype(np.float64)
        m = b > 0
        ratio = a[m] / b[m]
        print('ch%d  model/ref: median %.6f  min %.6f  max %.6f' % (ch, np.median(ratio), ratio.min(), ratio.max()))
