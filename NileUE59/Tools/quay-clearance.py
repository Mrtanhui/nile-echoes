"""Find navigation cells belonging to low finger-quay posts, never buildings.

Bake conservative top bounds for camera obstruction checks. Treat every
triangle's whole XY bounding box as occupied, with 12 cm extra clearance
outside the cell. Keep ordinary walls if other geometry is overhead.
No modification to the map's walk, boat or collision data.
"""
from pathlib import Path
import json,struct,sys,math,hashlib
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
r=ROOT/'Game/Content/River';directory=r/'Data/old'
navigation=(r/'oldtown.nav').read_bytes()
w,h,x0,y0,step=struct.unpack('<IIfff',navigation[:20])
wall=np.frombuffer(navigation,'u1',w*h,20+4*w*h).reshape(h,w)
assert (w,h,x0,y0,step)==(1536,1152,205.,-328.,.15625)
grid_y,grid_x=np.nonzero(wall)
x=x0+grid_x*step;y=y0+grid_y*step
scene=json.loads((directory/'world.json').read_text())
keys=set();membership={}
for o in scene['objects']:
    if 'Finger quay' not in o['name']:continue
    assert o['group']==-1 and o['x']==[1,0,0,0,0,1,0,0,0,0,1,0]
    mesh=scene['meshes'][o['mesh']]
    a,b=mesh['lo'],mesh['hi']
    sel=np.flatnonzero((x>a[0]-.13)&(x<b[0]+.13)&(y>a[1]-.13)&(y<b[1]+.13))
    keys.update(sel)
    membership[o['name'].split()[-1]]=list(sel)
assert len(membership)==8
loc=sorted(keys);grid=grid_x[loc]+w*grid_y[loc]
centres=np.column_stack((x[loc],y[loc]));margin=.12+step*.5
height=np.full(len(loc),-np.inf)
nearby=np.zeros(len(loc),'i4')
tried=0
def region(low,high):
    return np.flatnonzero(np.all((centres>=low[:2]-margin)&(centres<=high[:2]+margin),axis=1))
vertices=np.memmap(directory/'world.raw',mode='r',dtype='3f4,4u1,2f2,u2,u1,u1')['f0']
faces=np.memmap(directory/'faces.raw',mode='r',dtype='u4')
for subject in scene['objects']:
    if subject['group']!=-1:continue
    entry=scene['meshes'][subject['mesh']]
    mat=np.asarray(subject['x']).reshape((3,4))
    lo=np.asarray(entry['lo']);hi=np.asarray(entry['hi'])
    mid=mat[:,:3]@((hi+lo)*.5)+mat[:,3]
    rad=np.abs(mat[:,:3])@((hi-lo)*.5)
    candidates=region(mid-rad,mid+rad)
    if not len(candidates):continue
    begin=entry['begin'];count=entry['count']
    point=vertices[begin:begin+count]@mat[:,:3].T+mat[:,3]
    # Include all authored detail levels. An animated object with only an
    # envelope is excluded from the allow list throughout its bounds.
    if entry['pose']>=0:
        height[candidates]=np.maximum(height[candidates],(mid+rad)[2])
        continue
    for a,n in {tuple(q) for q in entry['ranges']}:
        if not n:continue
        triangles=point[faces[a:a+n].reshape(-1,3)]
        bottom=triangles.min(axis=1)
        top=triangles.max(axis=1)
        valid=(top[:,0]>=centres[:,0].min()-margin)&(bottom[:,0]<=centres[:,0].max()+margin)&(top[:,1]>=centres[:,1].min()-margin)&(bottom[:,1]<=centres[:,1].max()+margin)
        top=top[valid];bottom=bottom[valid]
        if not len(top):continue
        tried+=len(top)
        for j in candidates:
            overlap=np.all((bottom[:,:2]<=centres[j]+margin)&(top[:,:2]>=centres[j]-margin),axis=1)
            if overlap.any():
                height[j]=max(height[j],float(top[overlap,2].max()))
                if 'Finger quay' in subject['name']:nearby[j]+=1
# Also keep the normal camera block in any cell touched by higher added
# scenery. A whole batch bound is a conservative estimate for these details.
for layer in (json.loads((r/'West.json').read_text()),json.loads((r/'Detail-old.json').read_text())['parts']):
    for part in layer:
        low=np.asarray(part['lo']);high=np.asarray(part['hi'])
        candidates=region(low,high)
        if len(candidates):height[candidates]=np.maximum(height[candidates],high[2])
mask=(height>=1.75)&(height<2.5)&(nearby>0)
kept=grid[mask]
# For a camera above 2.8 m there is over 30 cm of unobstructed headroom.
assert len(kept)>0
groups={}
for name,inds in membership.items():
    chosen=[j for j,v in enumerate(loc)if v in inds and mask[j]]
    groups[name]=dict(marked=len(inds),cleared=len(chosen),
        highest=round(float(height[chosen].max()),4)if chosen else None)
result=dict(candidates=len(loc),excluded=int((~mask).sum()),eligible=len(kept),tested_triangle_bounds=tried,
    max_obstruction=float(np.max(height[mask])),minimum_camera_z=2.8,margin=margin,
    nav_sha256=hashlib.sha256(navigation).hexdigest(),piers=groups)
print(json.dumps(result))
assert groups['362']['cleared']>=4
out=ROOT/'Reports/quay-geometry.json'
header=ROOT/'Bridge/Core/QuayCells.inl'
body='// Derived only from the original ancient walkway grid and static geometry.\n'
body+='// Sorted grid indices. Regenerate with Tools/quay-clearance.py after scene edits.\n'
body+='\n'.join('    '+','.join(str(x)for x in kept[i:i+14])+',' for i in range(0,len(kept),14))+'\n'
if '--write'in sys.argv:
    header.write_text(body);out.write_text(json.dumps(result,indent=2))
elif '--check'in sys.argv:
    assert body==header.read_text() and result==json.loads(out.read_text())
