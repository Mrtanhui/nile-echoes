"""Fit the folded linen to the skiff seat in all four authored rowing clips.

Read original packed poses. Only the cloth section is eligible for offsets,
always relative to the source clip, in the *new* independent content root.
Check the resulting shell against the visible body through projected triangles.
"""
from pathlib import Path
import numpy as np, json, sys
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT.parent/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data/old'
DEST=ROOT/'Game/Content/River/Data/old'
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0,1)
    return t*t*(3-2*t)
def basin(points):
    x,y,z=points.T
    return (1-smooth(-.105,-.04,x))*(1-smooth(.117,.175,abs(y)))*smooth(.425,.537,z)*(1-smooth(.617,.694,z))
def gap(pos,fc,fr):
    # Raycast at indexed skin vertices and face centroids, along the skiff x axis.
    q=pos[np.unique(fr.ravel())]
    q=np.concatenate([q,pos[fr].mean(axis=1)])
    q=q[(q[:,0]<-.072)&(abs(q[:,1])<.132)&(q[:,2]>.46)&(q[:,2]<.68)]
    if not len(q):return np.empty((0,4))
    cloth=pos[fc]
    cloth=cloth[(cloth[:,:,0].min(axis=1)<-.068)&(cloth[:,:,2].min(axis=1)<.69)&(cloth[:,:,2].max(axis=1)>.45)]
    a,b,c=cloth.transpose(1,0,2)
    b=b-a;c=c-a
    det=b[:,1]*c[:,2]-b[:,2]*c[:,1]
    det[np.abs(det)<1.e-11]=np.nan
    byy=q[:,1:2]-a[:,1];bzz=q[:,2:3]-a[:,2]
    u=(byy*c[:,2]-bzz*c[:,1])/det; v=(bzz*b[:,1]-byy*b[:,2])/det
    dx=np.where((u>=-.0001)&(v>=-.0001)&(u+v<=1.0001),a[:,0]+u*b[:,0]+v*c[:,0],np.inf).min(axis=1)
    valid=np.isfinite(dx)
    return np.column_stack((q[valid],(q[:,0]-dx)[valid]))
def run():
    apply='--apply' in sys.argv
    assert not (BASE/'motion.raw').samefile(DEST/'motion.raw')
    data=json.loads((BASE/'world.json').read_text())
    dtype='3f2,2u1'
    source=np.memmap(BASE/'motion.raw',mode='r',dtype=dtype)
    faces=np.memmap(BASE/'faces.raw',mode='r',dtype='u4')
    if apply: out=np.memmap(DEST/'motion.raw',mode='r+',dtype=dtype)
    report=[]
    for actor in [o for o in data['objects'] if o.get('roleMode')=='boat' and 'avatar' in o]:
        m=data['meshes'][actor['mesh']]
        s,n=m['sections']['膝上百褶'];b,c=m['sections']['面部与肢体']
        begin=m['pose']; assert m['ns']==16
        count=m['count'];a,t=m['ranges'][0];f=faces[a:a+t].reshape(-1,3)
        fc=f[((f>=s)&(f<s+n)).all(axis=1)]
        fr=f[((f>=b)&(f<b+c)).all(axis=1)]
        original=source['f0'][begin:begin+16*count].reshape(16,count,3)
        pos=original.astype('f4')
        raw=np.concatenate([gap(frame,fc,fr) for frame in pos])
        stray=raw[raw[:,3]<0]
        print(actor['name'],len(raw),'checks',len(stray),'outside',float(raw[:,3].min()) if len(raw) else None)
        if len(stray)>0:print('  range',stray.min(axis=0),stray.max(axis=0))
        cloth=pos[:,s:s+n,:]
        if len(stray):
            # Leave other costumes untouched. A soft 13 mm allowance preserves the seam at the belt.
            for frame in cloth: frame[:,0]-=.013*basin(frame)
        quantized=pos.astype('f2').astype('f4')
        after=np.concatenate([gap(frame,fc,fr) for frame in quantized])
        moved=np.count_nonzero(np.any(quantized!=original,axis=2))
        stats=dict(actor=actor['name'],poses=16,vertices=int(moved),checks=len(raw),before=int(len(stray)),after=int(np.sum(after[:,3]<0)),
                   clearance_mm=round(float(after[:,3].min()*1000.),2) if len(after) else None)
        print(stats)
        report.append(stats)
        if apply and moved:
            assert stats['after']==0
            out['f0'][begin:begin+16*count].reshape(16,count,3)[:,s:s+n]=cloth
    if apply:
        out.flush()
        assert len(report)==4
        (ROOT/'Reports'/'linen.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=='__main__':run()
