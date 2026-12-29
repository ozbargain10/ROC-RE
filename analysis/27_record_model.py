#!/usr/bin/env python3
"""FUN_1001a600 per-block record (flag, level, noise, weight) from the pixels.

Transcribed from the decomp 0x1001a600 + the static mode-6 mask table
(0x1005f420, dpi >= 4000) in DRAGNKL1.dll.  Checked against the probe118/119
dumps of a real measure pass (planar run, rocC*257 1469x2275).

Per block (16x16, row-major bx fast: bx = k % 91, by = k // 91), per channel:
    mean  = sum(pix)/256
    d     = (pix - mean) * w16        w16 = (1/sqrt2) sin(pi(r+.5)/16) sin(pi(c+.5)/16)
    level = mean + sum(d)/256
    F     = fft2(d) centred 17x17 ((i+8)%16), DC bin (8,8) zeroed
    mask  = #{pix <= 327 or pix >= 65207} <= 128
    noise = (1/nvalid) * sum over valid bins of sqrt(max(resid, 0))
    weight= (1 - sqrt(coh))^2  with coh = (CA + BC + BA)/(AA + BB + CC)

The three cross-regression coefficients and their caps (0.3 / 0.25 / 0.4 /
0.4 / 0.35 / 0.4) are from the asm-level clamps in 0x1001a600.
"""
import numpy as np

W16 = (1.0 / np.sqrt(2.0)) * np.outer(np.sin(np.pi * (np.arange(16) + 0.5) / 16.0),
                                      np.sin(np.pi * (np.arange(16) + 0.5) / 16.0))

MASK_ZEROS = [0, 1, 8, 15, 16, 17, 25, 33, 110, 126, 127, 128, 136, 137, 142, 143,
              144, 145, 146, 151, 152, 160, 161, 162, 178, 255, 263, 271, 272,
              273, 280, 287, 288]


def mask_table():
    m = np.ones(289, dtype=bool)
    m[MASK_ZEROS] = False
    return m


def level_of(pix):
    p = pix.astype(np.float64)
    mean = p.sum(-1).sum(-1) / 256.0
    d = (p - mean[..., None, None]) * W16
    return mean + d.sum(-1).sum(-1) / 256.0, d


def spectrum(d):
    """Centred 17x17 complex spectrum, DC slot zeroed: (..., 17, 17)."""
    F = np.fft.fft2(d)
    idx = [(k + 8) % 16 for k in range(17)]
    G = F[..., idx, :][..., :, idx]
    # G[i, j] = F[(i+8)%16, (j+8)%16]
    G = G.copy()
    G[..., 8, 8] = 0.0
    return G


def record(G, valid, masks):
    """G: (3, 17, 17) complex; valid: (289,) bool; masks: (3,) bool.
    Returns level-independent parts: noise (3,), weight () ."""
    Gf = G.reshape(3, -1)
    A, B, C = Gf[0][valid], Gf[1][valid], Gf[2][valid]
    AA = float((A.real ** 2 + A.imag ** 2).sum())
    BB = float((B.real ** 2 + B.imag ** 2).sum())
    CC = float((C.real ** 2 + C.imag ** 2).sum())
    BA = float((B.real * A.real + B.imag * A.imag).sum())
    CA = float((C.real * A.real + C.imag * A.imag).sum())
    BC = float((B.real * C.real + B.imag * C.imag).sum())
    if BA == 0.0:
        BA = 1e-4
    if CA == 0.0:
        CA = 1e-4
    if BC == 0.0:
        BC = 1e-4
    d0 = 1.0 / (2.0 * BC)
    d4 = CA * d0
    d0 = d0 * BA
    c8 = 1.0 / (2.0 * CA)
    cc = c8 * BC
    c8 = c8 * BA
    c0 = 1.0 / (2.0 * BA)
    c4 = c0 * BC
    c0 = c0 * CA
    # caps (asm bounds: 0.3 / 0.25 / 0.4 / 0.4 / 0.35 / 0.4)
    d4 = min(max(d4, 0.0), 0.30)
    d0 = min(max(d0, 0.0), 0.25)
    cc = min(max(cc, 0.0), 0.40)
    c8 = min(max(c8, 0.0), 0.40)
    c4 = min(max(c4, 0.0), 0.35)
    c0 = min(max(c0, 0.0), 0.40)
    rA = (A * np.conj(A - (C * d0 + B * d4))).real
    rB = (B * np.conj(B - (C * c8 + A * cc))).real
    rC = (C * np.conj(C - (A * c4 + B * c0))).real
    n = float(valid.sum())
    noise = np.array([np.sqrt(np.maximum(r, 0.0)).sum() / n for r in (rA, rB, rC)])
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
    weight = w * w
    return noise, weight


def main():
    DRAG = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
    W, H = 1469, 2275
    nbx, nby = W // 16, H // 16          # 91 x 142
    nb = nbx * nby
    print('blocks', nbx, nby, nb)
    src = np.fromfile(DRAG + 'src_seen.bin', dtype='<u2').reshape(3, H, W)
    rec = np.fromfile(DRAG + 'p119_records_measure.bin', dtype='<f4').reshape(nb, 3, 6)
    valid = mask_table()
    print('valid bins', int(valid.sum()))

    # per-block work, batched over all blocks
    p = src[:, :nby * 16, :nbx * 16].reshape(3, nby, 16, nbx, 16)
    p = p.transpose(0, 1, 3, 2, 4).reshape(3, nb, 16, 16).astype(np.float64)  # (3, nb, 16,16)
    # pixel mask per block, per channel
    pm = ((p <= 327) | (p >= 65207)).reshape(3, nb, -1).sum(-1)
    masks = (pm <= 128)
    print('masked-out channel-blocks:', int((~masks).sum()), 'of', masks.size)
    mean = p.reshape(3, nb, -1).sum(-1) / 256.0
    d = (p - mean[..., None, None]) * W16
    level = mean + d.reshape(3, nb, -1).sum(-1) / 256.0
    F = np.fft.fft2(d)
    idx = [(k + 8) % 16 for k in range(17)]
    G = F[:, :, idx, :][:, :, :, idx].copy()
    G[:, :, 8, 8] = 0.0
    np.save('/tmp/p119_G.npy', G.astype(np.complex64))
    np.save('/tmp/p119_level.npy', level)

    # records
    got = np.zeros((nb, 3, 6), dtype=np.float64)
    got[:, :, 0] = masks.T.astype(np.float64)          # flag
    got[:, :, 1] = level.T                              # level
    for k in range(nb):
        n, w = record(G[:, k], valid, masks[:, k])
        got[k, :, 2] = n
        got[k, :, 5] = w
    np.save('/tmp/p119_got.npy', got.astype(np.float32))

    ref = rec.astype(np.float64)
    print('flag  exact: %d of %d' % (int((got[:, :, 0] == ref[:, :, 0]).sum()), ref[:, :, 0].size))
    dl = np.abs(got[:, :, 1] - ref[:, :, 1])
    print('level max|diff| %.6g  mean %.3g' % (dl.max(), dl.mean()))
    dn = np.abs(got[:, :, 2] - ref[:, :, 2])
    print('noise max|diff| %.6g  mean %.6g  rel-median %.3g'
          % (dn.max(), dn.mean(), np.median(dn / np.maximum(ref[:, :, 2], 1e-9))))
    for c in range(3):
        print('   ch%d noise max %.4g  mean %.4g' % (c, dn[:, c].max(), dn[:, c].mean()))
    dw = np.abs(got[:, :, 5] - ref[:, :, 5])
    print('weight max|diff| %.6g  mean %.3g' % (dw.max(), dw.mean()))
    print('sample ref rec 0..3:')
    for k in range(4):
        print('  ', ref[k].round(3).tolist())
    print('sample got rec 0..3:')
    for k in range(4):
        print('  ', got[k].round(3).tolist())


if __name__ == '__main__':
    main()
