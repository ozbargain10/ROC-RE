import numpy as np
U = '/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/up/'
raw = np.fromfile(U + 'dbg17_ref.bin', dtype='<f4')
best = []
for S in range(330, 400):
    rows = raw.size // S
    X = raw[:rows * S].reshape(rows, S)
    c = np.corrcoef(X[:-1].ravel(), X[1:].ravel())[0, 1]
    best.append((c, S))
best.sort(reverse=True)
for c, S in best[:8]:
    print('stride %3d rowwise corr %.5f' % (S, c))
for c, S in best[-3:]:
    print('worst stride %3d rowwise corr %.5f' % (S, c))
print('single-row horizontal continuity: corr(x[i], x[i+1]) within the first row for candidate strides')
for S in (352, 354, 366):
    X = raw[: (raw.size // S) * S].reshape(-1, S)
    print(' S', S, 'hcorr %.5f' % np.corrcoef(X[:, :-1].ravel(), X[:, 1:].ravel())[0, 1])
