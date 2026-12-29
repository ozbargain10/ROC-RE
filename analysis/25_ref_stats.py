import numpy as np

ref = np.fromfile('/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/live24/dbg24_ref.bin', dtype='<f4').reshape(3, 556, 354)
inlut = np.fromfile('/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/live24/dbg23_inlut.bin', dtype='<f4').reshape(3, 65536)
full = {c: np.load('/tmp/nk_full_%s.npy' % c) for c in ('red', 'green', 'blue')}
names = ['red', 'green', 'blue']
for i in range(3):
    a = full[names[i]][60:-60, 60:-60]
    v = inlut[i][a.astype(np.int32)]
    r = ref[i]
    print('ch%d scan VST inner: mean %.3f p1 %.3f p50 %.3f p99 %.3f max %.3f | ref mean %.3f p1 %.3f p50 %.3f p99 %.3f'
          % (i, v.mean(), np.percentile(v, 1), np.percentile(v, 50), np.percentile(v, 99), v.max(),
             r.mean(), np.percentile(r, 1), np.percentile(r, 50), np.percentile(r, 99)))
