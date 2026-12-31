#!/usr/bin/env python3
# 35_final.py - consolidated final numbers for the ROC.md section.
import numpy as np, json
D='gem-re/wine32/drive_c/drag/'
def f32(p): return np.fromfile(p,dtype='<f4').astype(np.float64)
Wp,Hp,W,H=364,568,352,556            # harness op06 padded/active (ctx 0x14/0x16/0x18/0x1a)
WL,HLL=354,556                       # live reference active
base=((Wp*3+3)*8)//4                 # header = (Wp*3+3)*8 BYTES
plane=Wp*Hp
op06=f32(D+'op06_ptr0.bin')
P=np.stack([op06[base+c*plane: base+(c+1)*plane].reshape(Hp,Wp)[:H,:W] for c in range(3)])
dll=f32(D+'p120op6_unmix_ref.bin').reshape(3,H*W)
lref=f32('roc-re/live24/dbg24_ref.bin').reshape(3,HLL,WL)
llut=f32('roc-re/live24/dbg22_levellut.bin').reshape(3,65536)
K=np.array([0.0852155089,0.0719413385,0.0696569756,0.0920829624,0.054064028,0.0857776478]); g=1.0
k=K*g
s0=1/np.sqrt(max(1-k[4]**2-k[0]**2,1e-12)); s1=1/np.sqrt(max(1-k[3]**2-k[2]**2,1e-12)); s2=1/np.sqrt(max(1-k[5]**2-k[1]**2,1e-12))
A=np.array([[s0,-s0*k[0],-s0*k[4]],[-s1*k[3],s1,-s1*k[2]],[-s2*k[1],-s2*k[5],s2]])
def md(a,b): return float(np.abs(a-b).mean())
def sm(x):
    H,W=x.shape; return (np.abs(x[1:,:]-x[:-1,:]).sum()+np.abs(x[:,1:]-x[:,:-1]).sum())/((H-1)*W+H*(W-1))
out={}
out['op06_plane_means']=[round(float(P[c].mean()),4) for c in range(3)]
out['op06_plane_smooth']=[round(float(sm(P[c])),5) for c in range(3)]
out['unmix_py_vs_dll_max']=[float(np.abs((A@P.reshape(3,-1))[c]-dll[c].reshape(-1)).max()) for c in range(3)]
Ainv=np.linalg.inv(A)
imp=(Ainv@lref.reshape(3,-1)).reshape(3,HLL,WL)
out['implied_op06_means']=[round(float(imp[c].mean()),4) for c in range(3)]
out['implied_op06_smooth']=[round(float(sm(imp[c])),5) for c in range(3)]
out['live_ref_smooth']=[round(float(sm(lref[c])),5) for c in range(3)]
LR=lref.reshape(3,-1)
out['roundtrip']=[float(np.abs((A@LR)[c]-LR[c]).max()) for c in range(3)]
out['live_ref_ch_means']=[round(float(lref[c].mean()),4) for c in range(3)]
out['live_ref_range']=[round(float(lref.min()),4),round(float(lref.max()),4)]
out['implied_op06_range']=[round(float(imp.min()),4),round(float(imp.max()),4)]
print(json.dumps(out,indent=1))
