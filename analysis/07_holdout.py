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
def fit_models(xc,yc):
    xi=np.clip(np.rint(xc).astype(np.int32),0,255); yi=np.clip(np.rint(yc).astype(np.int32),0,255)
    H=np.bincount(xi.ravel()*256+yi.ravel(), minlength=65536).reshape(256,256).astype(np.float64)
    N=H.sum(); rx=H.sum(1); ry=H.sum(0)
    def err(T):
        d=V[None,:]-T[:,None]; return np.sqrt((H*d*d).sum()/N)
    m={}
    # cond median LUT
    lut=np.zeros(256)
    for v in range(256):
        if rx[v]>0:
            c=np.cumsum(H[v]); lut[v]=np.searchsorted(c,c[-1]/2.0)
    m['LUT']=lut
    cx=np.cumsum(rx)/N; cy=np.cumsum(ry)/N
    m['hist_match']=np.searchsorted(cy,cx,side='left').clip(0,255).astype(float)
    best=None
    for lo in range(0,120,2):
        for hi in range(120,256,2):
            base=np.clip((V-lo)/(hi-lo),0,1)
            for g in np.arange(0.3,2.01,0.05):
                T=255*base**g; e=err(T)
                if best is None or e<best[0]: best=(e,lo,hi,g)
    e,lo,hi,g=best
    m['levels+gamma']=255*np.clip((V-lo)/(hi-lo),0,1)**g
    least=None
    for gg in np.arange(0.2,1.6,0.002):
        T=255*(V/255)**gg; e=err(T)
        if least is None or e<least[0]: least=(e,gg)
    m['gamma']=255*(V/255)**least[1]
    mx=(rx*V).sum()/N; my=(ry*V).sum()/N; vx=(rx*(V-mx)**2).sum()/N; cov=(H*((V[:,None]-mx)*(V[None,:]-my))).sum()/N
    a=cov/vx; b=my-a*mx; m['linear']=np.clip(a*V+b,0,255)
    m['identity']=V.copy()
    return m,(lo,hi,g,least[1],a,b)
for a,b in [('gem0','gx0'),('gem0b','gx0')]:
    x,y=aligned(a,b)
    print('#### held-out (fit rows 0:1000, test rows 1000:2000) %s -> %s'%(a,b))
    for c,cn in enumerate('RGB'):
        m,par=fit_models(x[:1000,:,c], y[:1000,:,c])
        yt=y[1000:,:,c]; xt=np.clip(np.rint(x[1000:,:,c]).astype(np.int32),0,255)
        s=[]
        for k,T in m.items():
            pred=T[xt]; s.append((np.sqrt(((yt-pred)**2).mean()), k))
        s.sort()
        print('  %s params levels+gamma=(lo %d hi %d g %.2f) gamma=%.3f linear=(%.4f,%.2f)'%(cn, par[0],par[1],par[2], par[3], par[4],par[5]))
        print('     held-out RMSE: '+'  '.join('%s %.2f'%(k,v) for v,k in s))
