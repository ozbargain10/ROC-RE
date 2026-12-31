#!/usr/bin/env python3
# 34_compare.py - numerical comparison of the op06->unmix->reference chain.
#
# Files:
#   drag/p120op6_unmix_ref.bin : harness op06(src_p120, 16-bit 15:40 scan) -> unmix -> 3 x (556x352)
#   drag/p120op6_lvllut.bin    : LUT built by FUN_10016230 from that reference (3 x 65536)
#   drag/op06_ptr0.bin         : the op06 output buffer (DAT_1032dcac) for src_p120 (665760 f)
#   roc-re/live24/dbg24_ref.bin: LIVE reference (attachdbg24, 15:24 scan) 3 x (556x354)
#   roc-re/live24/dbg22_levellut.bin : LIVE level LUT (15:24 scan) 3 x 65536
#   roc-re/live24/dbg23_inlut.bin    : LIVE inlut (15:24) 3 x 65536
import numpy as np, os
D='gem-re/wine32/drive_c/drag/'
def f32(p): return np.fromfile(p,dtype='<f4').astype(np.float64)

# geometry
W6,H6 = 352,556   # harness op06 active (ctx 0x14/0x16)
WL,HL = 354,556   # live  (ctx 0x14/0x16)
Wp,Hp = 364,568   # padded
base=(Wp*3+3)*8
plane=Hp*Wp

# ---- harness outputs ----
hun=f32(D+'p120op6_unmix_ref.bin').reshape(3,H6,W6)
hlu=f32(D+'p120op6_lvllut.bin').reshape(3,65536)
op06=f32(D+'op06_ptr0.bin')
# op06 planes (base offset, 3 planes of Hp*Wp, active W6xH6)
op06pl=[op06[base+c*plane: base+(c+1)*plane].reshape(Hp,Wp)[:H6,:W6] for c in range(3)]

# ---- live outputs ----
lref=f32('roc-re/live24/dbg24_ref.bin').reshape(3,HL,WL)
llut=f32('roc-re/live24/dbg22_levellut.bin').reshape(3,65536)
ilut=f32('roc-re/live24/dbg23_inlut.bin').reshape(3,65536)
K=np.array([0.0852155089,0.0719413385,0.0696569756,0.0920829624,0.054064028,0.0857776478])

def A_of(k,g=1.0):
    k=k*g
    s0=np.sqrt(max(1-k[4]**2-k[0]**2,1e-12)); s1=np.sqrt(max(1-k[3]**2-k[2]**2,1e-12)); s2=np.sqrt(max(1-k[5]**2-k[1]**2,1e-12))
    return np.array([[1/s0,  -k[0]/s0, -k[4]/s0],
                     [-k[3]/s1,1/s1,   -k[2]/s1],
                     [-k[5]/s2,-k[1]/s2,1/s2 ]])

def smooth(x):  # mean abs 4-neighbour difference (HxW): x is (H,W)
    H,W=x.shape
    d=(np.abs(x[1:,:]-x[:-1,:]).sum()+np.abs(x[:,1:]-x[:,:-1]).sum())
    return d/((H-1)*W+(H)*(W-1))

def ncc(a,b):
    a=a-a.mean(); b=b-b.mean()
    d=np.sqrt((a*a).sum()*(b*b).sum())
    return float((a*b).sum()/d) if d>0 else float('nan')

print("="*72)
print("1. HARNESS op06(src_p120, 16-bit 15:40) -> unmix vs LIVE ref (15:24)")
print("   (different scans; measures mechanism, not pixel match)")
print("="*72)
# crop live to 556x352 for common region
lref_c=lref[:,:,:W6]
for c in range(3):
    print("  ch%d  harness-unmix mean=%.3f  live mean=%.3f   NCC=%.4f  mad=%.4f"%(
        c, hun[c].mean(), lref_c[c].mean(), ncc(hun[c],lref_c[c]), np.abs(hun[c]-lref_c[c]).mean()))

print("\n" + "="*72)
print("2. LUT: harness (from unmix(op06)) vs LIVE (15:24)  [full scale 65535]")
print("="*72)
for c in range(3):
    d=np.abs(hlu[c]-llut[c])
    print("  ch%d  max=%.3f mean=%.3f rms=%.3f  >1: %d"%(c,d.max(),d.mean(),np.sqrt((d*d).mean()),(d>1).sum()))
    # key points
    for i in (0,1024,4096,16384,32768,65535):
        pass
    print("       harness[0,4096,16384,32768,65535]=%.1f %.1f %.1f %.1f %.1f"%(hlu[c,0],hlu[c,4096],hlu[c,16384],hlu[c,32768],hlu[c,65535]))
    print("       live   [0,4096,16384,32768,65535]=%.1f %.1f %.1f %.1f %.1f"%(llut[c,0],llut[c,4096],llut[c,16384],llut[c,32768],llut[c,65535]))

print("\n" + "="*72)
print("3. INVERT the unmix on the LIVE reference (15:24 k, gain=1)")
print("   -> the implied op06 output (DAT_1032dcac).  If it is a smooth 3-ch")
print("   VST image at 556x354, the live reference IS the unmix of an op06-style image.")
print("="*72)
Ainv=np.linalg.inv(A_of(K,1.0))
rec=np.zeros((3,HL,WL))
for c in range(3):
    # Ainv: in = Ainv @ out  (per pixel)
    out=lref[:,:,c]  # note: lref is stored plane-major (3,HL,WL); out here = ref channel c
# do it properly: stack channels
ref3=lref  # (3,HL,WL)
in3=np.zeros_like(ref3)
for c in range(3):
    # in[c] = sum_j Ainv[c,j] * ref[j]
    in3[c]=sum(Ainv[c,j]*ref3[j] for j in range(3))
for c in range(3):
    print("  ch%d  implied-op06 mean=%.3f min=%.3f max=%.3f  smooth=%.5f  |  live-ref smooth=%.5f"%(
        c, in3[c].mean(), in3[c].min(), in3[c].max(), smooth(in3[c]), smooth(ref3[c])))
# round-trip
rt=np.zeros_like(ref3)
for c in range(3):
    rt[c]=sum(A_of(K,1.0)[c,j]*in3[j] for j in range(3))
d=np.abs(rt-ref3)
print("  round-trip max|A@(A^-1 ref)-ref| = %.3e  mean = %.3e"%(d.max(),d.mean()))

print("\n" + "="*72)
print("4. HARNESS op06 output (DAT_1032dcac for src_p120) - smoothness + range")
print("   (this is the actual op06 buffer the DLL produced from the scan rows)")
print("="*72)
for c in range(3):
    print("  ch%d  op06 mean=%.3f min=%.3f max=%.3f  smooth=%.5f  (inlut-domain, pre-unmix)"%(
        c, op06pl[c].mean(), op06pl[c].min(), op06pl[c].max(), smooth(op06pl[c])))

print("\n" + "="*72)
print("5. VST-domain sanity: live inlut (15:24) maps 16-bit -> VST")
print("   ref ch means (live):  R=%.3f G=%.3f B=%.3f  (VST range)"%(lref[0].mean(),lref[1].mean(),lref[2].mean()))
print("   inlut[0,65535] per ch:", [float(ilut[c,0]) for c in range(3)], [float(ilut[c,65535]) for c in range(3)])
print("="*72)
