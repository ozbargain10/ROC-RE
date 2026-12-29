import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None
U = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
R = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/captures/rocpair/'
live = np.fromfile(U + 'dbg17_ref.bin', dtype='<f4')
arr = np.zeros(3 * 354 * 556, dtype=np.float32)
arr[:live.size] = live
L = arr.reshape(3, 556, 354)
a = np.asarray(Image.open(R + 'rocA.tif'))
x0, y0, w, h = 252, 350, 1469, 2275
cr = a[y0:y0 + h, x0:x0 + w]
for c in range(3):
    d = np.asarray(Image.fromarray(cr[..., c]).resize((354, 556), Image.BILINEAR)).astype(np.float64)
    l = L[c].astype(np.float64)
    print('ch', c, 'corr with rocA downsample %.4f' % np.corrcoef(d.ravel(), l.ravel())[0, 1],
          'mean d %.2f l %.2f' % (d.mean(), l.mean()))
