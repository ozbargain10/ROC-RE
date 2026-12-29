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
    F=np.fft.rfft2(x); Gg=np.fft.rfft2(y)
    r=np.fft.irfft2(F*np.conj(Gg), s=x.shape)
    p=np.unravel_index(np.argmax(r), r.shape); iy,ix=p; H,W=r.shape
    def sub(a,b,c):
        den=(a-2*b+c); return (a-c)/(2*den) if den!=0 else 0.0
    dy=iy+sub(r[(iy-1)%H,ix], r[iy,ix], r[(iy+1)%H,ix])
    dx=ix+sub(r[iy,(ix-1)%W], r[iy,ix], r[iy,(ix+1)%W])
    if dy>H/2: dy-=H
    if dx>W/2: dx-=W
    return dy,dx
def aligned(a,b):
    xc=A[a][R0:R1,C0:C1,1].astype(np.float64); yc=A[b][R0:R1,C0:C1,1].astype(np.float64)
    dy,dx=xcorr_shift(xc,yc)
    out=np.stack([ndimage.shift(A[a][:,:,c].astype(np.float32), (-dy,-dx), order=3, mode='nearest')[R0:R1,C0:C1] for c in range(3)],axis=2)
    return out, A[b][R0:R1,C0:C1].astype(np.float32)
def lutfit(xc,yc):
    xi=np.clip(np.rint(xc).astype(np.int32),0,255)
    cnt=np.bincount(xi.ravel(), minlength=256)
    order=np.argsort(xi.ravel(), kind='stable'); ys=yc.ravel()[order]
    start=np.concatenate([[0],np.cumsum(cnt)])
    lut=np.full(256,np.nan)
    for v in range(256):
        if cnt[v]>0: lut[v]=np.median(ys[start[v]:start[v+1]])
    good=~np.isnan(lut)
    return np.interp(np.arange(256), np.arange(256)[good], lut[good])
for a,b in [('gem0','gx0'),('gem0b','gx0'),('rep1_gem1','rep2_gem1')]:
    x,y=aligned(a,b)
    print('#### residual structure %s -> %s'%(a,b))
    for c,cn in enumerate('RGB'):
        xc=x[:,:,c]; yc=y[:,:,c]
        lut=lutfit(xc,yc)
        res=(yc-lut[np.clip(np.rint(xc),0,255).astype(np.int32)]).astype(np.float32)
        # high-pass: subtract local mean 9x9
        sm=ndimage.uniform_filter(res, 9)
        hp=res-sm
        # gradient magnitude of input
        gy,gx_=np.gradient(xc)
        gm=np.sqrt(gy*gy+gx_*gx_)
        frac_out=(np.abs(res)>15).mean()
        frac_hp=(np.abs(hp)>15).mean()
        # blobs on |hp|>20
        m=(np.abs(hp)>20)
        lab,n=ndimage.label(m)
        sizes=ndimage.sum(m,lab,range(1,n+1)) if n else np.array([0])
        print('  %s: res std %.2f  local-mean(smooth) std %.2f  highpass std %.2f | frac|res|>15 %.4f frac|hp|>15 %.4f'%(cn,res.std(),sm.std(),hp.std(),frac_out,frac_hp))
        print('     corr(res, gradmag)=%.3f corr(|res|, gradmag)=%.3f   hp blobs(|hp|>20): n=%d  median size %.1f  p95 %.1f  >50px %d'%(
            np.corrcoef(res.ravel(),gm.ravel())[0,1], np.corrcoef(np.abs(res).ravel(),gm.ravel())[0,1], n, np.median(sizes), np.percentile(sizes,95), int((sizes>50).sum())))
        # sign bias of large residuals
        for lo,hi in [(-999,-30),(-30,-15),(15,30),(30,999)]:
            print('       res in [%s,%s]: frac %.4f'%(lo,hi, ((res>=lo)&(res<hi)).mean()))
