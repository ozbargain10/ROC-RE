import sys; sys.path.insert(0,'/tmp/np')
import numpy as np
from PIL import Image
G='/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/gem_pairs/'
names=['gem0','gem0b','gem1','gem2','gem3','gem4','gx0','gx1','gx2','gx3','gx4','rep1_gem1','rep2_gem1']
R0,R1,C0,C1=1000,3000,1000,3000
for n in names:
    im=Image.open(G+n+'.tif')
    a=np.asarray(im)
    dt=im.tag_v2.get(306)
    g=a[:,:,1].astype(np.float32)
    c=g[R0:R1,C0:C1]
    # laplacian variance on full green
    lap=(4*g[1:-1,1:-1]-g[:-2,1:-1]-g[2:,1:-1]-g[1:-1,:-2]-g[1:-1,2:])
    # hi-freq FFT power green 2000x2000 crop
    x=c-c.mean()
    w=np.hanning(x.shape[0])[:,None]*np.hanning(x.shape[1])[None,:]
    F=np.fft.rfft2(x*w); P=np.abs(F)**2
    fy=np.fft.fftfreq(x.shape[0])[:,None]; fx=np.fft.rfftfreq(x.shape[1])[None,:]
    rad=np.sqrt(fy**2+fx**2)
    hi=P[(rad>0.05)&(rad<0.15)].sum(); vhi=P[(rad>0.15)&(rad<0.25)].sum()
    print('%-10s date=%s  meanRGB %6.2f %6.2f %6.2f  stdG %5.2f  lapvar %8.2f  hi %.3e vhi %.3e'%(
        n, dt, a[:,:,0].mean(), a[:,:,1].mean(), a[:,:,2].mean(), g.std(), lap.var(), hi, vhi))
