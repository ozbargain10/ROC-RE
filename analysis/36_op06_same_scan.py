#!/usr/bin/env python3
# 32_op06_same_scan.py - does the op06 chain (inlut -> 8x downsample -> median -> unmix)
# on the 4000 dpi 16-bit scan reproduce the live reference (dbg24, 15:24 scan)?
#
# Mechanism under test (from decomp):
#   op06 out = median8x( inlut( scan_rows ) )        # DAT_1032dcac / ptr0
#   reference = unmix( op06 out )                    # DAT_1007cee8 -> FUN_10016230
# We build op06 out in numpy from /tmp/nk_full_{r,g,b}.npy (4000 dpi 16-bit, 15:40 re-scan
# of the same film) + the 15:24 live inlut (dbg23_inlut), then unmix with the 15:24 six k,
# and NCC-match the resulting 354x556 planes against dbg24_ref over all orientations/scales.
import numpy as np, sys

R=np.load('/tmp/nk_full_red.npy').astype(np.float32)   # (3946,5959) rows,cols
G=np.load('/tmp/nk_full_green.npy').astype(np.float32)
B=np.load('/tmp/nk_full_blue.npy').astype(np.float32)
il=np.fromfile('roc-re/live24/dbg23_inlut.bin',dtype='<f4').reshape(3,65536)
K=np.array([0.0852155089,0.0719413385,0.0696569756,0.0920829624,0.054064028,0.0857776478])
GAIN=1.0
ref=np.fromfile('roc-re/live24/dbg24_ref.bin',dtype='<f4').astype(np.float32).reshape(3,556,354)

def inlut(x, il):
    x=np.clip(x,0,65535)
    xi=np.floor(x).astype(np.int32); xf=(x-xi); xn=np.clip(xi+1,0,65535)
    return (il[xi]*(1-xf)+il[xn]*xf)

# 8x box downsample of inlut'd 16-bit (the >=4000 dpi branch)
def box8(x):
    # 8x8 mean, crop to multiple of 8
    h,w=x.shape; hh=w//8*8; w2=h//8*8
    s=x[:h2:=h//8*8,:w2:=w//8*8].reshape(h//8,8,w//8,8)
    return s.mean(axis=(1,3))

print("frame R",R.shape,"inlut'd VST means R,G,B",
      [round(float(inlut(c,il[i]).mean()),3) for i,c in enumerate([R,G,B])])

def unmix(op6):
    k=K*GAIN
    s0=1/np.sqrt(max(1-k[4]**2-k[0]**2,1e-9)); s1=1/np.sqrt(max(1-k[3]**2-k[2]**2,1e-9)); s2=1/np.sqrt(max(1-k[5]**2-k[1]**2,1e-9))
    r,g,b=op6
    return np.stack([
        (r - s0*k[0]*g - s0*k[4]*b)*s0,
        (g - s1*k[3]*r - s1*k[2]*b)*s1,
        (b - s2*k[1]*g - s2*k[5]*r)*s2])

# Build candidate reference images: op06 = box8(inlut(scan)) then unmix.
def median5(x):
    from scipy import ndimage
    return ndimage.median_filter(x, size=5, mode='reflect')

import scipy.ndimage as nd
scan8=box8(np.stack([inlut(R,il[0]),inlut(G,il[1]),inlut(B,il[2])]))
print("scan8 (8x downsample of inlut 16-bit) shape",scan8.shape,"(expect ~493x744)")

# The reference is 556x354 (rows,cols). The 8x-downsampled 16-bit frame is 493x744
# (rows,cols) -> transposed it is 744x493. So the reference 556x354 is a CROP of the
# 744x493 (transposed) plane. Slide a 556x354 window over the 744x493 and NCC vs ref.
base=np.transpose(scan8, (1,0,2))  # (744,493,3)
print("base (transposed) shape",base.shape)

from numpy.fft import rfft2, irfft2
def ncc2d(img, tmpl):
    # img (H,W), tmpl (th,tw)
    H,W=img.shape; th,tw=tmpl.shape
    if H<th or W<tw: return -9,0,0
    F=rfft2(img-pad(img,tmpl)); T=rfft2(tmpl-pad(tmpl,tmpl))
    num=irfft2(F*np.conj(T)*T.conjugated()*0)  # placeholder
    return None

# simpler: brute-force NCC on the (small) candidate via sliding via correlation
def crosscorr_max(img, tmpl):
    H,W=img.shape; th,tw=tmpl.shape
    # use scipy signal.fftconvolve for speed
    from scipy.signal import fftconvolve
    t=tmpl-tmpl.mean()
    # normalized: compute over all offsets
    corr=fftconvolve(img, t[::-1,::-1], mode='valid')
    # local std of img over the window (approx via moving) - just use global for ranking
    return corr.max()

# To keep it exact+fast, do a proper NCC with fft for each channel/orientation on the
# 556x354 ref vs the 744x493 base (transposed) - 4 orientations of ref.
print("\n=== NCC: unmix(op06(scan)) vs live ref, over all ref orientations (crop slide) ===")
from scipy.signal import fftconvolve
def ncc_map(img, tmpl):
    # returns max normalized cross-correlation over all valid offsets
    H,W=img.shape; th,tw=tmpl.shape
    t=tmpl-tmpl.mean()
    # sliding mean/std of img via box filter
    from scipy.ndimage import uniform_filter
    m=uniform_filter(img, (th,tw), mode='constant')  # only valid region aligned
    sq=uniform_filter(img*img,(th,tw),mode='constant')
    var=np.clip(sq-m*m,0,None); sd=np.sqrt(var*tw*th)
    num=fftconvolve(img-tmean if False else img, t[::-1,::-1], mode='valid')
    # subtract tmpl.sum()*local mean
    num=num - t.sum()*m[:H-th+1,:W-tw+1]
    den=(sd*np.sqrt((t*t).sum()))
    den[den==0]=1e-9
    c=num/den
    return c.max()

def tmean(x): return x

ops=unmix(scan8)
opsT=np.transpose(ops,(1,0,2))  # (493,744,3) -> wait scan8 is (493,744,3)? box8 gives (h//8,w//8)=(493,744). yes.
# reference is 556x354. base plane (rows,cols) should be 744x493. So transpose ops:
print("ops shape",ops.shape,"opsT",opsT.shape)
best=(-9,)
for oc in range(3):
    for rc in range(3):
        # try each orientation of the ref
        for k in range(4):
            tmpl=np.rot90(ref[rc],k)
            for plane in (opsT,):
                for pc in range(3):
                    if plane.shape[0]<tmpl.shape[0] or plane.shape[1]<tmpl.shape[1]: continue
                    try:
                        c=ncc_map(plane[pc], tmpl)
                    except Exception as e:
                        continue
                    if c>best[0]:
                        best=(c,oc,rc,k,pc)
print("best NCC (unmix op06) = %.4f  (ref_ch=%d scan_ch=%d rot=%d plane=%d)"%(best[0],best[1],best[2],best[3],best[4]))

# Also: without unmix (raw op06 out) for comparison
best2=(-9,)
for rc in range(3):
    for k in range(4):
        tmpl=np.rot90(ref[rc],k)
        for pc in range(3):
            if opsT.shape[0]<tmpl.shape[0] or opsT.shape[1]<tmpl.shape[1]: continue
            c=ncc_map(opsT[pc],tmpl)
            if c>best2[0]: best2=(c,rc,k,pc)
print("best NCC (raw op06, no unmix) = %.4f (ref_ch=%d scan_ch=%d rot=%d plane=%d)"%(best2[0],best2[1],best2[2],best2[3]))
print("\n(no-unmix should be lower; unmix is the step that produces the reference domain)")
