import numpy as np, importlib.util
spec = importlib.util.spec_from_file_location('m', '/home/dylan/AIWorkspace/PROJECTS/Coolscan/roc-re/analysis/23_ref_test.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

# Sanity: template taken from the scan itself must give r ~ 1 at its own offset.
full = {c: np.load('/tmp/nk_full_%s.npy' % c) for c in ('red', 'green', 'blue')}
a = full['red'].astype(np.float32)
H, W = a.shape
H4, W4 = H // 4 * 4, W // 4 * 4
v = a[:H4, :W4].reshape(H4 // 4, 4, W4 // 4, 4).mean((1, 3)).astype(np.float32)
img = m.resize(v, int(round(3946 / 4.113)), int(round(5959 / 4.113)))
T = img[100:100 + 354, 200:200 + 556].copy()
r, dy, dx = m.ncc(img, T)
print('sanity (self): r=%.4f at (%d,%d) expected (100,200)' % (r, dy, dx))

# Noise floor: same-size random crop from the scan against a random other crop
T2 = img[500:500 + 354, 600:600 + 556].copy()
r2, dy2, dx2 = m.ncc(img, T2)
print('sanity (other crop): r=%.4f at (%d,%d) expected (500,600)' % (r2, dy2, dx2))
