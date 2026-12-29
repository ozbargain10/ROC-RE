#!/usr/bin/env python3
"""dbg19/dbg20/dbg21 - the input the 0x0b stage is fed (Ultron 13:50).

Reads
  gem-re/up/dbg19_in.bin      live block 0 in_block (3x256 u16, scanner raster)
  gem-re/up/dbg19_inlut.bin   live ctx+0x2940 (3 x 65536 f32: raw u16 -> VST)
  gem-re/up/dbg19_out.bin     live block 0 out_block (3x256 f32, the LUT input)
  gem-re/up/dbg19_levellut.bin live level LUT
  gem-re/up/dbg21_in_*.bin    in_blocks at hits 1..90000 (second scan, real content)
  gem-re/wine32/drive_c/drag/p118m6_in.bin, invst_rocC_shl4.bin, p120m6_lvllut.bin
  roc-re/captures/rocpair/rocC.tif

Prints: live vs harness side by side, live inlut vs harness inlut, chain scores.
Usage: 16_dbg19_input_scale.py
"""
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
UP = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
DRAG = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
ROC = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/captures/rocpair/'
X0, Y0, W, H = 252, 350, 1456, 2272

K18 = np.array([0.0734549463, 0.071231693, 0.0690571517, 0.101208404, 0.0468208231, 0.0762513131])  # dbg18 (rocC scan)
K19 = np.array([0.0745199695, 0.0747619271, 0.0686684847, 0.100697555, 0.0492575988, 0.0771291405])  # dbg19
K21 = np.array([0.0894810632, 0.0758773461, 0.0694598556, 0.0930245593, 0.0578134619, 0.0876900852])  # dbg21
KV = np.array([0.0829666629, 0.0683545023, 0.0677058101, 0.0918981805, 0.0522008426, 0.0800409615])  # kvals.txt (harness)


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
    i0 = np.floor(idx).astype(int); f = idx - i0; i1 = np.minimum(i0 + 1, 65535)
    out = []
    for c in range(3):
        out.append(lvllut[c][i0[c]] * (1 - f[c]) + lvllut[c][i1[c]] * f[c])
    return np.stack(out)


def chain(roc, inlut, k, lvllut, rmin, rmax, mult):
    raw = roc.astype(np.int64) * mult
    y = np.stack([inlut[c][np.clip(raw[..., c], 0, 65535)] for c in range(3)]).astype(np.float64)
    o = np.stack(unmix(y, k))
    return (level(o, lvllut, rmin, rmax) / 257.0).reshape(3, -1).T


def main():
    il19 = np.fromfile(UP + 'dbg19_inlut.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
    lo19 = np.fromfile(UP + 'dbg19_out.bin', dtype='<f4').reshape(3, 256).astype(np.float64)
    ib19 = np.fromfile(UP + 'dbg19_in.bin', dtype='<u2').reshape(3, 256)

    # --- 1. live block 0 -> VST -> unmix == live out_block ?
    y = np.stack([il19[c][ib19[c]] for c in range(3)]).astype(np.float64)
    o = np.stack(unmix(y, K19))
    print('live block 0 raw u16:', [(int(ib19[c].min()), int(ib19[c].max())) for c in range(3)])
    print('live block 0 VST:', [round(float(y[c].mean()), 6) for c in range(3)])
    print('live block 0 out_block:', [round(float(lo19[c].mean()), 6) for c in range(3)])
    print('unmix formula on live VST, max abs diff vs live out_block: %.2e' % np.abs(o - lo19).max())

    # --- 2. harness block 0 (rocC <<4) from probe115 p120
    inv = np.fromfile(DRAG + 'invst_rocC_shl4.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
    hin = np.fromfile(DRAG + 'p120m6_in.bin', dtype='<u2')[:768].reshape(3, 256).astype(int)
    hv = np.stack([inv[c][hin[c]] for c in range(3)]).astype(np.float64)
    ho = np.stack(unmix(hv, K18))
    print('harness block 0 raw u16 min/mean/max:',
          [(int(hin[c].min()), round(float(hin[c].mean()), 1), int(hin[c].max())) for c in range(3)])
    print('harness block 0 VST min/mean/max:',
          [(round(float(hv[c].min()), 4), round(float(hv[c].mean()), 4), round(float(hv[c].max()), 4)) for c in range(3)])
    print('harness block 0 out_block min/mean/max:',
          [(round(float(ho[c].min()), 4), round(float(ho[c].mean()), 4), round(float(ho[c].max()), 4)) for c in range(3)])

    # --- 3. inlut vs inlut
    print('code  live inlut (R G B)          harness invst (R G B)       harness/live')
    for code in (256, 1024, 4080, 8192, 16384, 32768, 65535):
        lv = [il19[c][code] for c in range(3)]
        hh = [inv[c][code] for c in range(3)]
        print('%5d  %s  %s  %s' % (code,
              ' '.join('%7.3f' % v for v in lv), ' '.join('%7.3f' % v for v in hh),
              ' '.join('%5.1f' % (h / max(l, 1e-9)) for l, h in zip(lv, hh))))

    # --- 4. real-content live blocks (dbg21)
    il21 = np.fromfile(UP + 'dbg21_inlut.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
    print('live inlut[65535] dbg19: %.3f %.3f %.3f   dbg21: %.3f %.3f %.3f' % (
        il19[0][65535], il19[1][65535], il19[2][65535],
        il21[0][65535], il21[1][65535], il21[2][65535]))
    for h in (1, 500, 2500, 10000, 30000, 60000, 90000):
        b = np.fromfile(UP + 'dbg21_in_%d.bin' % h, dtype='<u2').reshape(3, 256).astype(int)
        v = np.stack([il21[c][b[c]] for c in range(3)])
        print('hit %5d raw mean %s  VST mean %s' % (h,
              [round(float(b[c].mean())) for c in range(3)], [round(float(v[c].mean()), 2) for c in range(3)]))

    # --- 5. chain scores vs rocC
    roc = np.asarray(Image.open(ROC + 'rocC.tif'))[Y0:Y0 + H, X0:X0 + W].astype(np.float64)
    tgt = roc.reshape(-1, 3)
    ll18 = np.fromfile(UP + 'dbg18_levellut.bin', dtype='<f4').reshape(3, 65536)
    ll19 = np.fromfile(UP + 'dbg19_levellut.bin', dtype='<f4').reshape(3, 65536)
    ll21 = np.fromfile(UP + 'dbg21_levellut.bin', dtype='<f4').reshape(3, 65536)
    runs = [
        ('harness inlut, rocC<<4, kvals, harness LUT', inv, KV, np.fromfile(DRAG + 'p120m6_lvllut.bin', dtype='<f4').reshape(3, 65536), 1.18821609, 6.48357296, 16),
        ('live inlut dbg19, rocC*257, dbg18 k/LUT/ramp', il19, K18, ll18, 1.18821609, 6.48357296, 257),
        ('live inlut dbg19, rocC*257, dbg19 k/LUT/ramp', il19, K19, ll19, 1.18361676, 6.53243351, 257),
        ('live inlut dbg21, rocC*257, dbg21 k/LUT/ramp', il21, K21, ll21, 0.942255497, 5.39160299, 257),
        ('live inlut dbg19, rocC*257, k=0, dbg19 LUT', il19, np.zeros(6), ll19, 1.18361676, 6.53243351, 257),
    ]
    print('rocC target mean', np.round(tgt.mean(0), 2))
    for tag, il, k, ll, a, b, m in runs:
        out = chain(roc, il, k, ll, a, b, m)
        d = out - tgt
        print('%-46s mean %6.2f %6.2f %6.2f | RMS %6.2f %6.2f %6.2f | meanabs %6.2f %6.2f %6.2f' % (
            tag, *out.mean(0), *np.sqrt((d ** 2).mean(0)), *np.abs(d).mean(0)))


if __name__ == '__main__':
    main()
