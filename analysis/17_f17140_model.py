#!/usr/bin/env python3
"""FUN_10017140 model: 256x256 level x deviation stat -> 256/ch noise table.

Literal transcription of the disassembly of 0x10017140 (DRAGNKL1.dll);
control flow follows the asm labels one-to-one.  Constants from the image:

  0x10059488 = 0.0            0x10069200 = 0.1   (float)
  0x10059b84 = 0.5  (float)   0x10059c68 = 1.2   (float)
  0x10059c60 = 0.9  (double)  0x10059c58 = 1.1   (double)
  0x10059c50 = 0.02 (double)  0x1006921c = 0x01  (byte mark)

Usage: 17_f17140_model.py [n2d.bin] [noisetab.bin] [out.bin]
"""
import sys
import numpy as np

F32 = np.float32


def noise_table(n2d):
    nch = n2d.shape[0]
    out = np.zeros((nch, 256), dtype=np.float32)
    for ch in range(nch):
        T = n2d[ch].astype(np.float64)
        colsum = np.zeros(256, dtype=np.float64)
        total = 0.0
        for j in range(256):
            s = float(T[:, j].sum())
            colsum[j] = float(F32(s))     # fsts -> float32
            total += s                     # faddp of the extended sum
        first = 0
        while first < 256 and not (colsum[first] > 0):
            first += 1
        last = 255
        while last >= 0 and not (colsum[last] > 0):
            last -= 1
        lo = float(F32(0.1 * total * 0.5))       # fsts 0x18
        hi = float(F32(0.1 * total * 0.5 * 1.2))  # fstps 0x10
        left = [0] * 256
        right = [0] * 256
        if first <= last:
            for j in range(first, last + 1):
                X = colsum[j]
                Y = colsum[j]
                l = j
                r = j
                edi = 0
                ecx = 0
                # ---- 0x10017255 window state machine
                while True:
                    if l == first:
                        edi = 1
                    if r == last:
                        ecx = 1
                    if edi:
                        if ecx:
                            break                      # 0x10017375 -> 0x100173d5
                        # 0x1001731c: left done; grow right
                        if 0.9 * X >= Y:
                            pass                       # -> 17344
                        else:
                            if 1.1 * X > Y:            # 1732f -> 17370
                                ecx = 1
                                break
                        if Y > X:                      # 17344 -> 1735a
                            if Y <= X:                 # 1735a test 0x4100 jne 17375
                                if edi:
                                    break
                                continue
                            Y -= colsum[r]
                            r -= 1
                            ecx = 1
                            if not ecx:                # 17370 sets ecx=1 -> 17375
                                pass
                            break                      # edi=1 and ecx=1 -> store
                        r += 1
                        Y += colsum[r]
                        if ecx == 0:
                            continue
                        break
                    if ecx:
                        # 0x10017381: right done; grow left
                        if 0.9 * Y >= X:
                            pass
                        else:
                            if 1.1 * Y > X:
                                edi = 1
                                break
                        if X > Y:                      # 173a9 (jp when X > Y)
                            if X <= Y:
                                continue
                            X -= colsum[l]
                            l += 1
                            edi = 1
                            break
                        l -= 1
                        X += colsum[l]
                        continue
                    # ---- neither side done
                    if Y > X:
                        # 0x100172d7 left growth
                        l -= 1
                        X += colsum[l]
                        if X < lo:
                            continue          # 172fb: X<hi -> 17255
                        if X < hi:
                            edi = 1           # 172e9..172f4 -> 1731c
                            continue
                        # 172fb second half: X >= hi -> undo one step
                        X -= colsum[l]
                        l += 1
                        edi = 1
                        continue
                    else:
                        # 0x10017286 right growth
                        r += 1
                        Y += colsum[r]
                        if Y < lo:
                            if Y < hi:
                                continue
                            Y -= colsum[r]
                            r -= 1
                            ecx = 1
                            continue
                        if Y < hi:
                            ecx = 1
                            continue
                        Y -= colsum[r]
                        r -= 1
                        ecx = 1
                        continue
                left[j] = l
                right[j] = r
        # ---- 0x100173fc: marking pass
        label = np.zeros((256, 256), dtype=np.uint8)   # [row][col]
        mincol = 0xff
        minrow = 0
        maxcol = 0
        maxrow = 0
        if first <= last:
            for j in range(first, last + 1):
                l = left[j]
                r = right[j]
                S = 0.0
                for c in range(l, r + 1):
                    S += colsum[c]
                if l == first or r == last:
                    if 0.02 * total > S:
                        continue
                moment = 0.0
                for row in range(256):
                    v = float(T[row, l:r + 1].sum())
                    moment += row * v
                if S > 0:
                    eax = int(moment / S)
                    if eax == 0:
                        eax = 1
                else:
                    eax = 1
                label[eax, j] = 1
                if j < mincol:
                    mincol = j
                    minrow = eax
                if j > maxcol:
                    maxcol = j
                    maxrow = eax
        else:
            maxcol = 0
                # 0x10017542 with eax = maxcol(0)
        if maxcol < 0xff:
            for c in range(maxcol + 1, 256):
                label[maxrow, c] = 1
        if mincol >= 2:
            for c in range(0, mincol):
                label[minrow, c] = 1
        elif mincol > 0:
            label[minrow, 0] = 1
        # ---- 0x10017608 readout: first marked row per column
        for j in range(256):
            rows = np.nonzero(label[:, j])[0]
            if rows.size:
                out[ch, j] = np.float32(rows[0])
    return out


if __name__ == '__main__':
    drag = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
    n2df = sys.argv[1] if len(sys.argv) > 1 else drag + 'n2d_measure.bin'
    reff = sys.argv[2] if len(sys.argv) > 2 else drag + 'noisetab2.bin'
    n2d = np.fromfile(n2df, dtype='<f4').reshape(3, 256, 256)
    got = noise_table(n2d)
    ref = np.fromfile(reff, dtype='<f4').reshape(3, 256)
    d = np.abs(got - ref)
    print('model vs %s: max|diff| %.6g  cells differing %d of %d'
          % (reff, d.max(), int((d > 1e-6).sum()), d.size))
    for k in range(3):
        bad = np.nonzero(d[k] > 1e-6)[0]
        print(' ch%d max %.1f  bad %d %s' % (k, d[k].max(), bad.size, bad[:12].tolist()))
    print('model ch0 [:12]', got[0, :12].astype(int).tolist())
    print('ref   ch0 [:12]', ref[0, :12].astype(int).tolist())
    if len(sys.argv) > 3:
        got.tofile(sys.argv[3])
