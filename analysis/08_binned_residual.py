import sys; sys.path.insert(0,'/tmp/np')
import numpy as np
from PIL import Image
from scipy import ndimage
G='/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/gem_pairs/'
def load(n): return np.asarray(Image.open(G+n+'.tif'))
A={n:load(n) for n in ['gem0','gem0b','gx0','rep1_gem1','rep2_gem1']}
R0,R1,C0,C1=1000,3000,1000,3000
def xcorr_shift(x,y):
    x=x.astype(np.float64); y=y.astype(np.float64); x=x-x.mean(); y=y-y.mean()
    F=np.fft.rfft2(x); Gg=np.fft.rfft2(y); r=np.fft.irfft2(F*np.conj(Gg), s=x.shape)
    p=np.unravel_index(np.argmax(r), r.shape); iy,ix=p; H,W=r.shape
    def sub(a,b,c):
        den=(a-2*b+c); return (a-c)/(2*den) if den!=0 else 0.0
    dy=iy+sub(r[(iy-1)%H,ix], r[iy,ix], r[(iy+1)%H,ix]); dx=ix+sub(r[iy,(ix-1)%W], r[iy,ix], r[iy,(ix+1)%W])
    if dy>H/2: dy-=H
    if dx>W/2: dx-=W
    return dy,dx
def aligned(a,b):
    xc=A[a][R0:R1,C0:C1,1].astype(np.float64); yc=A[b][R0:R1,C0:C1,1].astype(np.float64)
    dy,dx=xcorr_shift(xc,yc)
    out=np.stack([ndimage.shift(A[a][:,:,c].astype(np.float32), (-dy,-dx), order=3, mode='nearest')[R0:R1,C0:C1] for c in range(3)],axis=2)
    return out, A[b][R0:R1,C0:C1].astype(np.float32)
V=np.arange(256,dtype=np.float64)
def lutfit(xc,yc):
    xi=np.clip(np.rint(xc).astype(np.int32),0,255); cnt=np.bincount(xi.ravel(),minlength=256)
    order=np.argsort(xi.ravel(),kind='stable'); ys=yc.ravel()[order]; start=np.concatenate([[0],np.cumsum(cnt)])
    lut=np.full(256,np.nan)
    for v in range(256):
        if cnt[v]>0: lut[v]=np.median(ys[start[v]:start[v+1]])
    good=~np.isnan(lut); return np.interp(V, V[good], lut[good]), cnt
for a,b in [('gem0','gx0'),('gem0b','gx0'),('rep1_gem1','rep2_gem1')]:
    x,y=aligned(a,b)
    print('#### binned residual %s -> %s'%(a,b))
    for c,cn in enumerate('RGB'):
        lut,cnt=lutfit(x[:,:,c],y[:,:,c])
        xi=np.clip(np.rint(x[:,:,c]).astype(np.int32),0,255)
        res=y[:,:,c]-lut[xi]
        row=[]
        for v in [16,32,48,64,80,96,112,128,144,160,176,192,208,224]:
            m=(xi==v)
            if m.sum()<200: row.append('%d:na'%v); continue
            row.append('%d:%.1f(n=%d)'%(v,res[m].std(),m.sum()))
        print('  %s res std by input bin: %s'%(cn,' '.join(row)))
