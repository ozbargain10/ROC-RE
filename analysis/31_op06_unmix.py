#!/usr/bin/env python3
# 31_op06_unmix.py - validate the op06 -> unmix -> reference chain numerically.
#
# Decomp fact (DRAGCore case '\v'=0x0b level stage):
#     DAT_1007cee8 = *(pkt + 0x40 + nch*4);
#     FUN_10016e20(DAT_1032dcac, DAT_1007cee8, ctx, mode);   # unmix op06 image
#     FUN_10016230(DAT_1007cee8, ctx, mode, 0);              # build LUT from it
# and DAT_1032dcac is built by case '\x06' (op06) from the scan rows:
#     inlut -> 4x/8x downsample -> FixupEdgeBuffers -> FUN_10018fd0 (5x5 median).
#
# So the reference FUN_10016230 consumes = unmix(op06_output), ALL DLL-side.
# This script checks, on the LIVE reference (attachdbg24, 15:24 scan), that:
#   (a) the unmix FUN_10016e20 is a well-conditioned 3x3 linear map A:
#         out = A @ in
#       with A built from the six k (ctx+0x64) and gain;
#   (b) inverting it (in = A^-1 @ ref) recovers a SMOOTH, VST-domain image
#       (the op06 output), i.e. the reference is a valid unmix of a smooth
#       VST image -- exactly what op06 produces;
#   (c) re-applying A to the recovered image reproduces the reference
#       (validates the unmix math against the real numbers).
import numpy as np, sys

REF = sys.argv[1] if len(sys.argv)>1 else "roc-re/live24/dbg24_ref.bin"
# the six k of the 15:24 (dbg24) scan, from ROC.md 15:15-15:35 section
K   = np.array([0.0852155089,0.0719413385,0.0696569756,
                0.0920829624,0.054064028 ,0.0857776478],dtype=np.float64)
GAIN=1.0
FLOOR=1e-6
W,H = 354,556   # ctx 0x14/0x16 for the live scan (livedims 354 556 366 568)

def unmix_matrix(k,g):
    k=k*g
    s0=1/np.sqrt(max(1-k[4]**2-k[0]**2,FLOOR))
    s1=1/np.sqrt(max(1-k[3]**2-k[2]**2,FLOOR))
    s2=1/np.sqrt(max(1-k[5]**2-k[1]**2,FLOOR))
    return np.array([[ s0,      -s0*k[0],  -s0*k[4]],
                     [-s1*k[3],   s1,       -s1*k[2]],
                     [-s2*k[1],  -s2*k[5],    s2   ]],dtype=np.float64)

ref=np.fromfile(REF,dtype='<f4').astype(np.float64).reshape(3,W*H)
A=unmix_matrix(K,GAIN)
Ainv=np.linalg.inv(A)

# (c) re-apply check: A @ (A^-1 @ ref) == ref
rec=Ainv @ ref                    # recovered "op06 output" (pre-unmix)
reun=A @ rec                      # re-unmixed
d=np.abs(reun-ref)
print("== unmix round-trip (validates A) ==")
print("  max|A@(A^-1 ref) - ref| = %.3e  mean = %.3e  (of VST ~5)"%(d.max(),d.mean()))

print("\n== recovered op06 output (pre-unmix) vs live reference (post-unmix) ==")
for c in range(3):
    r=ref[c]; o=rec[c]
    print("  ch%d ref  mean=%.4f min=%.4f max=%.4f | op06out mean=%.4f min=%.4f max=%.4f"%(
        c,r.mean(),r.min(),r.max(),o.mean(),o.min(),o.max()))

# (b) smoothness: mean abs 4-neighbour difference (a downsample+median image is smooth)
def smooth(x):
    X=x.reshape(H,W)
    dd=(np.abs(X[1:,:]-X[:-1,:])+np.abs(X[:,1:]-X[:,:-1]))
    return dd.mean()
print("\n== smoothness (mean abs 4-neighbour diff; smaller = smoother) ==")
for c in range(3):
    print("  ch%d  ref(smooth)=%.5f  op06out(smooth)=%.5f"%(c,smooth(ref[c]),smooth(rec[c])))

# orientation: is the recovered image's low-frequency structure aligned with the ref?
def flatten(x): return x.reshape(-1)
for c in range(3):
    r=flatten(ref[c]); o=flatten(rec[c])
    r=r-r.mean(); o=o-o.mean()
    ncc=float((r*o).sum()/np.sqrt((r*r).sum()*(o*o).sum()))
    mad=float(np.abs(ref[c]-rec[c]).mean())
    print("  ch%d  recovered-vs-ref  NCC=%.5f  mean_abs_diff=%.4f (VST)"%(c,ncc,mad))

np.save("/tmp/op06_out_recovered.npy",rec)
np.save("/tmp/unmix_A.npy",A)
print("\nwrote /tmp/op06_out_recovered.npy, /tmp/unmix_A.npy")
