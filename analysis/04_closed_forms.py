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
V=np.arange(256,dtype=np.float64)
def joint(xc,yc):
    xi=np.clip(np.rint(xc).astype(np.int32),0,255)
    yi=np.clip(np.rint(yc).astype(np.int32),0,255)
    return np.bincount(xi.ravel()*256+yi.ravel(), minlength=65536).reshape(256,256).astype(np.float64)
def err(H,T):
    d=V[None,:]-T[:,None]
    return np.sqrt((H*d*d).sum()/H.sum()), (H*np.abs(d)).sum()/H.sum()
def fit_all(H):
    N=H.sum(); rx=H.sum(1); ry=H.sum(0)
    out={}
    out['identity']=(*err(H,V), None)
    mx=(rx*V).sum()/N; my=(ry*V).sum()/N
    vx=(rx*(V-mx)**2).sum()/N; cov=(H*((V[:,None]-mx)*(V[None,:]-my))).sum()/N
    a=cov/vx; b=my-a*mx
    out['linear']=(*err(H,np.clip(a*V+b,0,255)), (round(float(a),4),round(float(b),2)))
    s=my/mx
    out['greyworld_gain']=(*err(H,np.clip(s*V,0,255)), round(float(s),4))
    s2=(H*(V[:,None]*V[None,:])).sum()/(H*(V[:,None]**2)).sum()
    out['gain_lsq']=(*err(H,np.clip(s2*V,0,255)), round(float(s2),4))
    best=None
    for g in np.arange(0.20,1.601,0.002):
        e=err(H,255*(V/255)**g)[0]
        if best is None or e<best[0]: best=(e,g)
    out['gamma']=(*err(H,255*(V/255)**best[1]), round(float(best[1]),3))
    best=None
    for lo in range(0,120,2):
        for hi in range(120,256,2):
            e=err(H,np.clip((V-lo)/(hi-lo)*255,0,255))[0]
            if best is None or e<best[0]: best=(e,lo,hi)
    out['levels']=(*err(H,np.clip((V-best[1])/(best[2]-best[1])*255,0,255)), (best[1],best[2]))
    lo0,hi0=best[1],best[2]; best2=None
    for lo in range(max(0,lo0-8),lo0+9,2):
        for hi in range(max(lo+1,hi0-8),min(255,hi0+8)+1,2):
            base=np.clip((V-lo)/(hi-lo),0,1)
            for g in np.arange(0.3,2.01,0.05):
                e=err(H,255*base**g)[0]
                if best2 is None or e<best2[0]: best2=(e,lo,hi,g)
    e,lo,hi,g=best2
    out['levels+gamma']=(*err(H,255*np.clip((V-lo)/(hi-lo),0,1)**g),(lo,hi,round(float(g),2)))
    cx=np.cumsum(rx)/N; cy=np.cumsum(ry)/N
    T=np.searchsorted(cy,cx,side='left').clip(0,255).astype(float)
    out['hist_match']=(*err(H,T), None)
    lut=np.zeros(256)
    for v in range(256):
        if rx[v]>0:
            c=np.cumsum(H[v]); lut[v]=np.searchsorted(c, c[-1]/2.0)
    out['cond_median_LUT']=(*err(H,lut), None)
    return out
for a,b in [('gem0','gx0'),('gem0b','gx0'),('rep1_gem1','rep2_gem1')]:
    x,y=aligned(a,b)
    print('#### models %s -> %s'%(a,b))
    for c,cn in enumerate('RGB'):
        H=joint(x[:,:,c],y[:,:,c])
        out=fit_all(H)
        print('  %s (n=%d) xmean %.1f ymean %.1f'%(cn,int(H.sum()), x[:,:,c].mean(), y[:,:,c].mean()))
        for k,v in sorted(out.items(), key=lambda kv: kv[1][0]):
            print('     %-18s RMSE %6.2f  MAE %5.2f  params %s'%(k, v[0], v[1], v[2]))
