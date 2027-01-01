#!/usr/bin/env python3
# 33_prep_src16.py - extract the 1469x2275 crop from the 16-bit 4000 dpi scan
# (/tmp/nk_full_*.npy) as the interleaved-u16 source the Wine harness expects,
# so the DLL's op06 runs on the REAL 16-bit raw input (not the 8-bit saved TIFF).
import numpy as np
R=np.load('/tmp/nk_full_red.npy')     # (3946,5959) rows=h, cols=w, u16
G=np.load('/tmp/nk_full_green.npy')
B=np.load('/tmp/nk_full_blue.npy')
y0,x0,y1,x1 = 350,252,2625,1721       # crop g_y0..g_y0+g_h, g_x0..g_x0+g_w
# g_src[sy][sx] interleaved RGB, sy in 0..g_h (rows), sx in 0..g_w (cols): (2275,1469)
out=np.empty((y1-y0, x1-x0, 3),dtype=np.uint16)
for c,arr in enumerate((R,G,B)):
    out[:,:,c]=arr[y0:y1, x0:x1]
out.tofile('/tmp/src_p120.bin')
print("wrote /tmp/src_p120.bin", out.size*2, "bytes, min",out.min(),"max",out.max())
# also write a copy into the drag dir
import shutil
shutil.copy('/tmp/src_p120.bin','/home/dylan/AIWorkspace/PROJECTS/Coolscan/gem-re/wine32/drive_c/drag/src_p120.bin')
print("copied to drag dir")
