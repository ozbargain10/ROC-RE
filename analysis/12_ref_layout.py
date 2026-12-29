import numpy as np
U = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
raw = np.fromfile(U + 'dbg17_ref.bin', dtype='<f4')
print('floats', raw.size)
# hypothesis A (what the dump assumed): 3 planes of 556 rows x 352 packed
A = raw.reshape(-1)[:3 * 352 * 556].reshape(3, 556, 352)
# hypothesis B: 3 planes of 556 rows x 366 stride, only the first 587136 floats present
S = 366
n = raw.size
full_rows = n // S
B = raw[:full_rows * S].reshape(full_rows, S)
print('rows of 366 present:', full_rows, '(need 3*556=%d)' % (3 * 556))
# plane row/col mapping for B
r = np.arange(full_rows)
print('B tail row (last, partial):', raw[full_rows * S:full_rows * S + 10])
# look at column statistics of B per column: padding cols 354..365 should be visibly
# different (constant / zero) from data columns
colmean = B.mean(0)
colstd = B.std(0)
for c in list(range(0, 6)) + list(range(348, 366)):
    print('col %3d mean %10.3f std %10.3f' % (c, colmean[c], colstd[c]))
# within-plane row continuity: for a photo raster neighbouring rows correlate strongly
# at the same column.  Compare correlation row r vs r+1 for both hypotheses.
for name, X in (('A packed352', A[0]),):
    c = np.corrcoef(X[:-1].ravel(), X[1:].ravel())[0, 1]
    print(name, 'row-to-row corr ch0 %.4f' % c)
P = B[:556]
print('B stride366 ch0 row-to-row corr %.4f' % np.corrcoef(P[:-1, :354].ravel(), P[1:, :354].ravel())[0, 1])
print('B stride366 ch0 row-to-row corr incl pad %.4f' % np.corrcoef(P[:-1].ravel(), P[1:].ravel())[0, 1])
