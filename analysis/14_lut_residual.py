import numpy as np
D = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/'
U = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
H = np.fromfile(D + 'p114m6_lvllut.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
L = np.fromfile(U + 'dbg17_levellut.bin', dtype='<f4').reshape(3, 65536).astype(np.float64)
for c in range(3):
    h, l = H[c], L[c]
    d = h - l
    print('ch', c, 'max %.2f at %d  mean %.2f' % (np.abs(d).max(), np.abs(d).argmax(), d.mean()))
    # fractional value of live LUT at the index of max diff - is the diff a step edge?
    # test horizontal shift: find shift s minimising mean|h[i+s]-l[i]|
    best = (1e18, 0)
    for s in range(-8, 9):
        if s >= 0:
            e = np.abs(h[s:65536] - l[:65536 - s]).mean()
        else:
            e = np.abs(h[:65536 + s] - l[-s:]).mean()
        if e < best[0]:
            best = (e, s)
    print('   best horizontal shift %d -> mean|d| %.3f (unshifted %.3f)' % (best[1], best[0], np.abs(d).mean()))
    # is the difference a vertical scaling?  ratio where h,l > 100 and < 65000
    m = (h > 500) & (h < 60000) & (l > 500) & (l < 60000)
    print('   ratio live/harness in mid range: mean %.6f  std %.6f' % ((l[m] / h[m]).mean(), (l[m] / h[m]).std()))
    # where is the diff concentrated: index ranges
    for lo, hi in ((0, 8192), (8192, 32768), (32768, 49152), (49152, 65536)):
        s = slice(lo, hi)
        print('   idx %5d..%5d mean|d| %.2f max %.2f' % (lo, hi, np.abs(d[s]).mean(), np.abs(d[s]).max()))
