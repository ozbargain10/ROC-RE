import sys; sys.path.insert(0,'/tmp/np')
import numpy as np
from PIL import Image
from scipy import ndimage
G='/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/gem_pairs/'
A={n:np.asarray(Image.open(G+n+'.tif')) for n in ['gem0','gx0']}
R0,R1,C0,C1=1000,3000,1000,3000
# use the integer-aligned crop for CDF/LUT comparison: shift gem0 content (-1,+5) => sample rows R0+1, cols C0-5
x=A['gem0'][R0+1:R1+1, C0-5:C1-5].astype(np.float64)
y=A['gx0'][R0:R1,C0:C1].astype(np.float64)
V=np.arange(256,dtype=np.float64)
for c,cn in enumerate('RGB'):
    xc=x[:,:,c]; yc=y[:,:,c]
    hx=np.bincount(xc.astype(np.int32).ravel(), minlength=256).astype(float); hy=np.bincount(yc.astype(np.int32).ravel(), minlength=256).astype(float)
    cx=np.cumsum(hx)/hx.sum(); cy=np.cumsum(hy)/hy.sum()
    T_hm=np.searchsorted(cy, cx, side='left').clip(0,255).astype(float)
    # empirical conditional-median LUT
    lut=np.zeros(256)
    for v in range(256):
        m=(xc==v)
        if m.sum()>0: lut[v]=np.median(yc[m])
    d=np.abs(T_hm-lut)
    # also CDF distance of y after applying LUT vs y actual
    print('%s: hist_match LUT vs empirical LUT: mean |d| %.2f  max %.0f at v=%d   (d>8 at %d of 256 bins)'%(cn, d.mean(), d.max(), int(d.argmax()), int((d>8).sum())))
    print('   LUT_hm  at 32,64,96,128,160,192,224: '+' '.join('%d:%d'%(v,T_hm[v]) for v in (32,64,96,128,160,192,224)))
    print('   LUT_emp at 32,64,96,128,160,192,224: '+' '.join('%d:%d'%(v,lut[v]) for v in (32,64,96,128,160,192,224)))
    # percentile table of CDFs
    for p in (1,5,25,50,75,95,99):
        print('    p%02d: gem0 %.0f  gx0 %.0f'%(p, np.searchsorted(cx,p/100), np.searchsorted(cy,p/100)), end=';')
    print()
