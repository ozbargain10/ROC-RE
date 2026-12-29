#!/usr/bin/env python3
"""The per-block LEVEL (record field [1]) from the 16x16 pixels.

FUN_10012980 (asm 0x10012980) + FUN_100127c0 (window) + FUN_1001e7e0/1001ed60
(the 16x16 real transform) + FUN_1001b620 (the packed 17x17 layout).

Per block, per channel, on the 16x16 u16 pixels (the DLL's block buffer
DAT_1007e718, filled by FUN_10013f40 from 48 row pointers = 3 channels x 16):

    mean = sum(pix)/256                       (1/256 = 0x10059bd4)
    d[r][c] = (pix[r][c] - mean) * w[r][c]
    w[r][c] = (1/sqrt(2)) * sin(pi*(r+0.5)/16) * sin(pi*(c+0.5)/16)
              (FUN_100127c0, the array DAT_1032a620 dumped by probe118)
    DC = sum(d)                               (the k=0,k=0 transform bin)
    rec[1] = mean + DC/256                    (DAT_1007cac8 + DAT_1007ca48)

The rest of the transform (FUN_1001f4e0 -> 16 row FFTs FUN_1001e7e0 into
A[k][row], then 16 column FFTs FUN_1001ed60 into B[m][n]) and the packing
(FUN_1001b620) are modelled by `packed_spectrum` below:

    packed[r][kk], r=0..16, kk=0..16  (complex, 34 floats per row)
        r  -> vertical   bin m = (r+8) mod 16     (row 16 repeats m=8)
        kk -> horizontal bin n = (kk+8) mod 16    (col 16 repeats n=8)
        packed[8][16] (the DC bin) is zeroed - the DC goes to DAT_1007ca48.
    17 rows x 34 floats = 578 floats = 0x908 bytes per channel.

Also FUN_1001a070 (validity mask): with ctx[8] = maxval (65535):
    lo = int(maxval*0.005), hi = int(maxval*0.995)          (0x10069170/74)
    count = #{pix <= lo or pix >= hi}
    mask[ch] = 1 if count <= int(0.5*256) else 0            (0x10069178*256)

Usage: 20_level_model.py    (reads the p119 probe118 dumps in drag/)
"""
import numpy as np

DRAG = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
W_INV = 256.0


def window16():
    r = np.arange(16)
    s = np.sin(np.pi * (r + 0.5) / 16.0)
    return (1.0 / np.sqrt(2.0)) * np.outer(s, s)


def level_of_block(pix16):
    pix = pix16.astype(np.float64)
    m = pix.sum() / 256.0
    w = window16()
    d = (pix - m) * w
    return m + d.sum() / 256.0


def packed_spectrum(pix16):
    """17x17 centred complex spectrum in FUN_1001b620's order (34 floats/row)."""
    pix = pix16.astype(np.float64)
    m = pix.sum() / 256.0
    d = (pix - m) * window16()
    F = np.fft.fft2(d)
    idx = [(k + 8) % 16 for k in range(17)]
    G = F[np.ix_(idx, idx)]
    out = np.stack([G.real, G.imag], axis=-1).reshape(17, 34)
    out[8, 16:18] = 0.0        # the DC bin is stored in DAT_1007ca48 instead
    return out


def mask_of_block(pix16, maxval=65535):
    lo = int(maxval * 0.005)
    hi = int(maxval * 0.995)
    p = pix16.astype(np.int64)
    cnt = int(((p <= lo) | (p >= hi)).sum())
    return 1 if cnt <= int(0.5 * 256) else 0


if __name__ == '__main__':
    blk = np.fromfile(DRAG + 'p118_blocks.bin', dtype='<u2').reshape(-1, 3, 16, 16)
    rec = np.fromfile(DRAG + 'records_measure.bin', dtype='<f4').reshape(-1, 6)
    w = np.fromfile(DRAG + 'p118_w1.bin', dtype='<f4').reshape(16, 16)
    print('window formula vs p118_w1.bin: max|diff| %.3g' % np.abs(window16() - w).max())
    worst = 0.0
    n = 0
    for k in range(blk.shape[0]):
        for c in range(3):
            r = rec[k * 3 + c, 1]
            if r == 0:
                continue
            d = abs(level_of_block(blk[k, c]) - r)
            worst = max(worst, d)
            n += 1
    print('level vs rec[1]: %d records, worst |diff| %.6f' % (n, worst))
    # the mask counts
    for k in (0, 1, 50):
        print('mask blk %d ch0..2:' % k, [mask_of_block(blk[k, c]) for c in range(3)],
              ' flags:', rec[k * 3:k * 3 + 3, 0].astype(int).tolist())
    # the packed spectrum: zero at the DC slot (row 8, floats 16..17)
    P = packed_spectrum(blk[0, 0])
    print('packed[8,16:18] =', P[8, 16:18].tolist(), ' shape', P.shape)
