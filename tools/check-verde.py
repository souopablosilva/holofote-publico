
import glob, colorsys, os, numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
tot=0
for f in sorted(glob.glob(os.path.join(ROOT, 'shots', '*.png'))):
    if '/atual-' in f: continue
    a=np.asarray(Image.open(f).convert('RGB')).astype(float)/255
    mx=a.max(2); mn=a.min(2); d=mx-mn
    s=np.where(mx>0,d/np.maximum(mx,1e-9),0)
    r,g,b=a[...,0],a[...,1],a[...,2]
    h=np.zeros_like(mx)
    m=d>0
    h=np.where((mx==r)&m,((g-b)/np.maximum(d,1e-9))%6,h)
    h=np.where((mx==g)&m,(b-r)/np.maximum(d,1e-9)+2,h)
    h=np.where((mx==b)&m,(r-g)/np.maximum(d,1e-9)+4,h)
    h=h*60
    verde=(h>=70)&(h<=190)&(s>0.12)&(mx>0.15)
    n=int(verde.sum()); tot+=n
    extra=''
    if n: 
        ys,xs=np.nonzero(verde); cols={}
        for y,x in zip(ys[:5000],xs[:5000]):
            c=tuple((a[y,x]*255).astype(int)); cols[c]=cols.get(c,0)+1
        extra=' '+str(sorted(cols.items(),key=lambda kv:-kv[1])[:3])
    print(f.split('/')[-1], a.shape[1], 'pixels verdes:', n, extra)
print('TOTAL', tot)
