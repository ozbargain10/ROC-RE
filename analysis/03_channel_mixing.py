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
    print('#### mixing test %s -> %s'%(a,b))
    for c,cn in enumerate('RGB'):
        o=[i for i in range(3) if i!=c]
        xc=x[:,:,c]; yc=y[:,:,c]
        lut=lutfit(xc,yc)
        res=yc-lut[np.clip(np.rint(xc),0,255).astype(np.int32)]
        # correlation of residual with the other channels (and with own channel)
        xo1=x[:,:,o[0]]; xo2=x[:,:,o[1]]
        def corr(u,v):
            u=u.ravel().astype(np.float64); v=v.ravel().astype(np.float64)
            u=u-u.mean(); v=v-v.mean()
            return float((u*v).sum()/np.sqrt((u*u).sum()*(v*v).sum()))
        print('  %s: corr(res, own)=%.3f  corr(res, %s)=%.3f  corr(res, %s)=%.3f'%(cn,corr(res,xc),'RGB'[o[0]],corr(res,xo1),'RGB'[o[1]],corr(res,xo2)))
        # conditional medians of out_c at fixed x_c bin across quartiles of mean(other channels)
        other=(xo1+xo2)/2.0
        for v in [48,64,80,96,112,128,144,160,176]:
            m=(np.rint(xc)==v)
            if m.sum()<3000: continue
            ov=other[m]; yv=yc[m]
            qs=np.percentile(ov,[25,50,75])
            grp=np.digitize(ov,qs)
            meds=[float(np.median(yv[grp==k])) for k in range(4)]
            spread=max(meds)-min(meds)
            print('     %s=%3d n=%6d  median out by other-quartile: %s  spread=%.1f'%(cn,v,m.sum(),' '.join('%.1f'%t for t in meds),spread))
    print()
