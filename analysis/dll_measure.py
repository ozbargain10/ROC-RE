#!/usr/bin/env python3
"""The DLL's per-frame measurement, from pixels: FUN_10012980 level,
FUN_1001a070 mask, FUN_1001a600 record, FUN_100199e0 stat, FUN_10017140 noise
table, FUN_100176b0 + FUN_100183a0 inlut.

Prototype for the same functions ported into nkfilm/gem.py (2026-12-29).
Verified against the probe119 dumps: records exact with the mode-8 <4000 dpi
validity mask (200 bins), stat exact, noise table exact (28_full_chain.py).
"""
import numpy as np

F32 = np.float32

W16 = (1.0 / np.sqrt(2.0)) * np.outer(np.sin(np.pi * (np.arange(16) + 0.5) / 16.0),
                                      np.sin(np.pi * (np.arange(16) + 0.5) / 16.0))
_IDX = np.array([(k + 8) % 16 for k in range(17)])

# static validity masks from the DLL image (0x1005eb10 mode 6 <4000 dpi, 200 bins;
# 0x1005f420 mode 6 >=4000 dpi, 256 bins; 0x1005fd30 mode 8 <4000 dpi, 200 bins)
MASK_ZEROS_6_LO = [0, 1, 2, 8, 14, 15, 16, 17, 18, 25, 32, 33, 34, 50, 58, 59, 60, 74, 75,
                   76, 77, 78, 90, 91, 92, 93, 94, 95, 96, 106, 107, 108, 109, 110, 111,
                   112, 113, 114, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 132,
                   136, 137, 142, 143, 144, 145, 146, 151, 152, 160, 161, 162, 178, 255,
                   263, 271, 272, 273, 280, 287, 288]
MASK_ZEROS_6_HI = [0, 1, 8, 15, 16, 17, 25, 33, 110, 126, 127, 128, 136, 137, 142, 143,
                   144, 145, 146, 151, 152, 160, 161, 162, 178, 255, 263, 271, 272, 273,
                   280, 287, 288]
MASK_ZEROS_8_LO = None      # 200 bins, filled in by the eval script from the DLL
MASK_ZEROS_8_HI = None


def mask6(hi=None):
    z = MASK_ZEROS_6_HI if hi else MASK_ZEROS_6_LO
    m = np.ones(289, dtype=bool)
    m[z] = False
    return m


def records(rgb, valid, maxval=65535, block_step=2):
    """rgb: (H,W,3) uint16.  Returns dict of per-block arrays on the DLL grid."""
    H, W = rgb.shape[:2]
    nbx, nby = W // 16, H // 16
    bxs = np.arange(0, nbx, block_step)
    bys = np.arange(0, nby, block_step)
    lo = int(maxval * 0.005)
    hi = int(maxval * 0.995)
    n = len(bxs) * len(bys)
    out = dict(flag=np.zeros((n, 3), dtype=bool), level=np.zeros((n, 3)),
               noise=np.zeros((n, 3)), weight=np.zeros(n), bx=np.zeros(n, int),
               by=np.zeros(n, int), pmin=np.zeros((n, 3)), pmax=np.zeros((n, 3)))
    Gf = None
    k = 0
    for by in bys:
        y0 = 16 * by
        for bx in bxs:
            x0 = 16 * bx
            b = rgb[y0:y0 + 16, x0:x0 + 16, :3].astype(np.float64).transpose(2, 0, 1)
            cnt = ((b <= lo) | (b >= hi)).reshape(3, -1).sum(-1)
            flag = cnt <= 128
            mean = b.reshape(3, -1).sum(-1) / 256.0
            d = (b - mean[:, None, None]) * W16
            lvl = mean + d.reshape(3, -1).sum(-1) / 256.0
            F = np.fft.fft2(d)
            G = F[:, _IDX, :][:, :, _IDX].copy()
            G[:, 8, 8] = 0.0
            g = G.reshape(3, 289)
            A, B, C = g[0][valid], g[1][valid], g[2][valid]
            AA = float((A.real ** 2 + A.imag ** 2).sum())
            BB = float((B.real ** 2 + B.imag ** 2).sum())
            CC = float((C.real ** 2 + C.imag ** 2).sum())
            BA = float((B.real * A.real + B.imag * A.imag).sum())
            CA = float((C.real * A.real + C.imag * A.imag).sum())
            BC = float((B.real * C.real + B.imag * C.imag).sum())
            BA = 1e-4 if BA == 0 else BA
            CA = 1e-4 if CA == 0 else CA
            BC = 1e-4 if BC == 0 else BC
            d0 = 1.0 / (2.0 * BC)
            d4 = CA * d0
            d0 = d0 * BA
            c8 = 1.0 / (2.0 * CA)
            cc = c8 * BC
            c8 = c8 * BA
            c0 = 1.0 / (2.0 * BA)
            c4 = c0 * BC
            c0 = c0 * CA
            d4 = min(max(d4, 0.0), 0.30)
            d0 = min(max(d0, 0.0), 0.25)
            cc = min(max(cc, 0.0), 0.40)
            c8 = min(max(c8, 0.0), 0.40)
            c4 = min(max(c4, 0.0), 0.35)
            c0 = min(max(c0, 0.0), 0.40)
            rA = (A * np.conj(A - (C * d0 + B * d4))).real
            rB = (B * np.conj(B - (C * c8 + A * cc))).real
            rC = (C * np.conj(C - (A * c4 + B * c0))).real
            nv = float(valid.sum())
            noise = np.array([np.sqrt(np.maximum(r, 0.0)).sum() / nv for r in (rA, rB, rC)])
            tot = AA + BB + CC
            w = 0.0
            if tot > 0.0:
                coh = (CA + BC + BA) / tot
                if coh < 0.0:
                    w = 1.0
                elif 1.0 <= coh:
                    w = 0.0
                else:
                    w = 1.0 - np.sqrt(coh)
            out['flag'][k] = flag
            out['level'][k] = lvl
            out['noise'][k] = noise
            out['weight'][k] = w * w
            out['bx'][k] = bx
            out['by'][k] = by
            out['pmin'][k] = b.reshape(3, -1).min(-1)
            out['pmax'][k] = b.reshape(3, -1).max(-1)
            k += 1
    return out


def ctx_from_records(r):
    """ctx+0x30/0x34 (pixel min/max over the same blocks), 0x38/0x3c level min/max,
    0x40 noise max, and the derived 0x44/0x48."""
    ctx = {}
    ctx['pmax'] = float(r['pmax'].max())
    ctx['pmin'] = float(r['pmin'].min())
    ctx['lmax'] = float(r['level'].max())
    ctx['lmin'] = float(r['level'].min())
    ctx['nmax'] = float(r['noise'].max())
    ctx[0x44] = 0.5 * (ctx['pmax'] + ctx['lmax'])
    ctx[0x48] = 0.5 * (ctx['pmin'] + ctx['lmin'])
    ctx[0x40] = ctx['nmax']
    return ctx


def stat_from_records(r, ctx):
    inv44 = 1.0 / ((ctx[0x44] - ctx[0x48]) * float(F32(1.0 / 255.0)))
    inv40 = 1.0 / (ctx[0x40] * float(F32(1.0 / 255.0)))
    stat = np.zeros((3, 256, 256), dtype=np.float32)
    for ch in range(3):
        m = r['flag'][:, ch]
        if not m.any():
            continue
        X = (((r['level'][m, ch] - ctx[0x48]) * inv44 + 0.5).astype(np.int32)) & 0xffff
        Y = (((r['noise'][m, ch] * inv40 + 0.5).astype(np.int32))) & 0xffff
        np.add.at(stat[ch], (Y, X), r['weight'][m].astype(np.float32))
        mx = stat[ch].max()
        if mx > 0:
            stat[ch] /= mx
    return stat


def noise_table(stat):
    """FUN_10017140 (transcription verified bit-exact; see 17_f17140_model.py)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        'm17', '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/analysis/17_f17140_model.py')
    m17 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m17)
    return m17.noise_table(stat)


def noise_at(noise, ch, x, ctx40, ctx44, ctx48):
    xc = min(max(x, ctx48), ctx44)
    t = 1.0 if ctx44 == ctx48 else 255.0 * (xc - ctx48) / (ctx44 - ctx48)
    i0 = int(t)
    i1 = min(i0 + 1, 255)
    frac = t - i0
    return (float(noise[ch][i0]) * (1.0 - frac) + float(noise[ch][i1]) * frac) \
        * float(F32(1.0 / 255.0)) * ctx40


def build_inlut(noise, ctx40, ctx44, ctx48, f92):
    """FUN_100183a0 with the per-channel scale already squared (f92 = f9^2)."""
    out = np.zeros((3, 65536), dtype=np.float32)
    for ch in range(3):
        n = noise_at(noise, ch, 0.0, ctx40, ctx44, ctx48) * f92
        prev = float(F32(1.0 / n if n else 1.0))
        acc = 0.0
        for v in range(1, 65536):
            n = noise_at(noise, ch, float(v), ctx40, ctx44, ctx48) * f92
            f = 1.0 if n == 0 else 1.0 / n
            acc = float(F32((prev + f) * 0.5 + acc))
            out[ch, v] = acc
            prev = float(F32(f))
    return out
