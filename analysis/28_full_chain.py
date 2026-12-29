#!/usr/bin/env python3
"""Records -> stat -> noise table -> inlut, checked against the probe119 dumps.

  1. FUN_100199e0 binning of p119_records_measure.bin vs p119_n2d_measure.bin
  2. FUN_10017140 (17_f17140_model.noise_table) vs p119_noisetab2.bin
  3. FUN_100183a0 (19_build_lut.build_inlut) vs p119_invst_rebuilt.bin
"""
import numpy as np
import importlib.util

DRAG = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'


def mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


m17 = mod('m17', '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/analysis/17_f17140_model.py')
m19 = mod('m19', '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/analysis/19_build_lut.py')

# ctx from the p119m6.log
CTX40, CTX44, CTX48 = 24423.748, 60236.082, 409.741943


def binning(rec):
    """FUN_100199e0: 3 x 256 x 256 stat."""
    inv44 = 1.0 / ((CTX44 - CTX48) * (1.0 / 255.0))
    inv40 = 1.0 / (CTX40 * (1.0 / 255.0))
    stat = np.zeros((3, 256, 256), dtype=np.float32)
    ok = rec[:, :, 0] != 0
    k, c = np.nonzero(ok)
    X = (((rec[k, c, 1] - CTX48) * inv44 + 0.5).astype(np.int32)) & 0xffff
    Y = ((rec[k, c, 2] * inv40 + 0.5).astype(np.int32)) & 0xffff
    np.add.at(stat, (c, Y, X), rec[k, c, 5].astype(np.float32))
    for ch in range(3):
        m = stat[ch].max()
        if m > 0:
            stat[ch] /= m
    return stat


def main():
    rec = np.fromfile(DRAG + 'p119_records_measure.bin', dtype='<f4').reshape(-1, 3, 6)
    n2d = np.fromfile(DRAG + 'p119_n2d_measure.bin', dtype='<f4').reshape(3, 256, 256)
    stat = binning(rec)
    d = np.abs(stat - n2d)
    print('(1) stat rebuilt vs p119_n2d_measure: max|diff| %.6g  cells differ %d of %d'
          % (d.max(), int((d > 1e-6).sum()), d.size))
    for ch in range(3):
        print('    ch%d total %.3f  nonzero %d' % (ch, n2d[ch].sum(), int((n2d[ch] > 0).sum())))

    nt = m17.noise_table(n2d)
    nt_ref = np.fromfile(DRAG + 'p119_noisetab2.bin', dtype='<f4').reshape(3, 256)
    d = np.abs(nt - nt_ref)
    print('(2) noise table model vs p119_noisetab2: max|diff| %.6g  differing %d of 768'
          % (d.max(), int((d > 1e-6).sum())))

    lut, tail = m19.build_inlut(nt_ref, CTX40, CTX44, CTX48, 1.0)
    ref = np.fromfile(DRAG + 'p119_invst_rebuilt.bin', dtype='<f4').reshape(3, 65536)
    for ch in range(3):
        a = lut[ch].astype(np.float64)
        b = ref[ch].astype(np.float64)
        m = b > 0
        r = a[m] / b[m]
        print('(3) ch%d inlut model/ref (f9=1): median %.6f min %.6f max %.6f'
              % (ch, np.median(r), r.min(), r.max()))
    print('    tail ctx+0x58 at f9=1:', tail)


if __name__ == '__main__':
    main()
