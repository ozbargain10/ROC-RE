#!/usr/bin/env python3
"""Build the DLL inlut from a frame's own pixels (noise table path) and report
the median block |F| and the equivalent sigma_v per channel.

Usage: 29_dll_lut_eval.py measure  -> write /tmp/{g0,f1}_noise.npy, _ctx.json
       29_dll_lut_eval.py report   -> |F| at f9^2 = 1 and the f9^2 that lands on
                                      the shipped / DLL reference |F| values.
"""
import sys
import json
import numpy as np
from PIL import Image

sys.path.insert(0, '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/analysis')
import dll_measure as dm

Image.MAX_IMAGE_PIXELS = None
UP = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
CROPS = {'g0': [(600, 600), (1400, 1600), (2200, 2400)],
         'f1': [(500, 500), (2000, 1500), (1400, 3800), (2600, 2200)]}


def load16(tag):
    a = np.asarray(Image.open(UP + tag + '.tif'))
    if a.dtype == np.uint8:
        return (a.astype(np.uint16) * 257), 8
    return a.astype(np.uint16), 16


def med_block_F(plane, r0, c0, size=1000):
    sub = plane[r0:r0 + size, c0:c0 + size]
    nh = (sub.shape[0] - 16) // 8 + 1
    nw = (sub.shape[1] - 16) // 8 + 1
    m = []
    for i in range(nh):
        for j in range(nw):
            b = sub[i * 8:i * 8 + 16, j * 8:j * 8 + 16]
            F = np.fft.rfft2(b - b.mean())
            m.append(np.median(np.abs(F)))
    return float(np.median(m))


def measure(tag):
    rgb16, bits = load16(tag)
    valid = dm.mask6(hi=False)
    r = dm.records(rgb16, valid)
    ctx = dm.ctx_from_records(r)
    stat = dm.stat_from_records(r, ctx)
    nt = dm.noise_table(stat)
    np.save('/tmp/%s_noise.npy' % tag, nt)
    json.dump({str(k): float(v) for k, v in ctx.items()},
              open('/tmp/%s_ctx.json' % tag, 'w'))
    print(tag, 'blocks', len(r['level']), 'flags %.3f' % r['flag'].mean(),
          'ctx 0x40 %.1f 0x44 %.1f 0x48 %.1f' % (ctx[0x40], ctx[0x44], ctx[0x48]))
    for c in range(3):
        print('   noise ch%d at [0,32,64,96,128,160,192,224,255]:' % c,
              nt[c][[0, 32, 64, 96, 128, 160, 192, 224, 255]].astype(int).tolist())


def report(tag):
    rgb16, bits = load16(tag)
    nt = np.load('/tmp/%s_noise.npy' % tag)
    ctx = {int(k): v for k, v in json.load(open('/tmp/%s_ctx.json' % tag)).items()
           if k.lstrip('-').isdigit()}
    print('=== %s (%d-bit source) ===' % (tag, bits))
    for c, nm in enumerate('RGB'):
        # f(v) trapezoid with f9^2 = 1 (16-bit code units)
        lut = dm.build_inlut(nt, ctx[0x40], ctx[0x44], ctx[0x48], 1.0)
        p16 = rgb16[:, :, c]
        lat = lut[c][np.clip(p16, 0, 65535)]
        # |F| in 8-bit code units (the 16-bit plane / 257 in both cases)
        F0 = [med_block_F(lat, r, cc) / 257.0 for (r, cc) in CROPS[tag]]
        # histogram-weighted median of noise(v) over the image
        h = np.bincount(np.clip(p16, 0, 65535).astype(np.int32).ravel(), minlength=65536)
        nvec = np.array([dm.noise_at(nt, c, float(v), ctx[0x40], ctx[0x44], ctx[0x48])
                         for v in range(65536)])
        order = np.argsort(nvec)
        cw = np.cumsum(h[order].astype(np.float64)) / h.sum()
        n_med = nvec[order][min(len(nvec) - 1, int(np.searchsorted(cw, 0.5)))]
        print('%s: noise mid (hist) %.1f 16-bit codes  |F| at f9^2=1: %s  mean %.3f'
              % (nm, n_med, ' '.join('%.1f' % x for x in F0), np.mean(F0)))
        # f9^2 that would land on the DLL reference |F| for this channel
        ref = [1.930, 1.848, 1.719] if tag == 'g0' else [0.608, 0.421, 0.206]
        f92 = np.mean(F0) / ref[c]
        print('   to match DLL |F| %.3f: f9^2 %.4f -> noise*f9^2 at mid = %.1f (16-bit), %.2f in 8-bit codes'
              % (ref[c], f92, n_med * f92, n_med * f92 / 257.0))


if __name__ == '__main__':
    if sys.argv[1] == 'measure':
        for t in ('g0', 'f1'):
            measure(t)
    else:
        for t in ('g0', 'f1'):
            report(t)
