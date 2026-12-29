"""Bake small, animation-bound hair guides for the eight portrait costumes.

The source of the guide directions is the set of four Blender portraits
(Art/Tools/cast.py). A root stores its triangle and barycentric coordinates,
never screen coordinates. Only the optional portrait lens draws the ribbons.
"""
from pathlib import Path
import numpy as np, json, hashlib,struct
ROOT=Path(__file__).resolve().parents[1]
DST=ROOT/'Game/Content/River'
HEADS=('卡里姆','努尔','萨米尔','玛雅')
PROFILE=(
    ((338,339,340,341),(530,531,532,533),(),(562,554,555)),
    ((557,558,559,560),(715,716,717,718),(151,),(166,737,738)))
STRAND=np.dtype([('indices','<u4',3),('weights','<f2',2),('albedo','<f2',4),('normal','<f2',4),('curve','<f2',(6,4))])
assert STRAND.itemsize==80
def normalized(x):return x/np.maximum(1e-10,np.linalg.norm(x,axis=1,keepdims=True))
def build(era):
    which=int(era=='modern')
    p=DST/'Data'/era
    meshes=json.loads((p/'world.json').read_text())['meshes']
    vs=np.memmap(p/'world.raw',dtype='3f4,4u1,2f2,u2,u1,u1',mode='r')
    fs=np.memmap(p/'faces.raw',dtype='<u4',mode='r')
    atlas=np.memmap(DST/'Data/paint.raw',dtype=np.uint8,mode='r').reshape(-1,1024,1024,4)
    entire=[];table=[];info=[];start=0
    for lead,name in enumerate(HEADS):
        rng=np.random.default_rng(5493216+which*4+lead)
        mid,mesh=next((i,m) for i,m in enumerate(meshes) if name in m['name'] and '行走与表演' in m['name'])
        begin=mesh['begin'];vertices=vs[begin:begin+mesh['count']]
        xyz=vertices['f0'].astype('f8')
        first,count=mesh['ranges'][0]
        faces=fs[first:first+count].reshape((-1,3))
        mat=vertices['f3'][faces[:,0]]
        def section(n):
            s,c=mesh['sections'][n]
            return xyz[s:s+c].mean(axis=0)
        eye=.5*(section('虹膜 0')+section('虹膜 1'))
        xaxis=np.array([1.,0.,0.]);zaxis=np.array([0.,0.,1.])
        scalp=eye-.092*xaxis+.022*zaxis
        details={}
        def sample(ids,n,limit=None):
            tri=faces[np.isin(mat,ids)]
            if limit is not None:
                centers=xyz[tri].mean(axis=1)-eye
                tri=tri[(centers[:,2]>-limit)&(centers[:,2]<-.011)&(centers[:,0]>-.083)]
            pts=xyz[tri]
            normals=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
            area=np.linalg.norm(normals,axis=-1)
            assert area.sum()>0
            index=rng.choice(len(tri),size=n,p=area/area.sum())
            weights=rng.dirichlet([1.,1.,1.],size=n)
            points=(pts[index]*weights[:,:,None]).sum(axis=1)
            outward=normalized(points-scalp)
            nr=normalized(normals[index])
            nr*=np.where((outward*nr).sum(1,keepdims=True)<0,-1.,1.)
            return tri[index],weights,points,nr,outward
        def add(label,triangle,weight,N,paths,tint,thickness,amount):
            rows=np.zeros(len(triangle),dtype=STRAND)
            rows['indices']=triangle+begin;rows['weights']=weight[:,:2]
            rows['normal'][:,:3]=N
            rows['albedo'][:,:3]=np.array(tint)*rng.uniform(.62,1.52,(len(rows),1))
            rows['albedo'][:,3]=amount
            rows['curve'][:,:,:3]=paths
            rows['curve'][:,:,3]=thickness*rng.uniform(.65,1.28,(len(rows),1))*np.array([.88,1.,.94,.74,.48,.095])
            assert rows['indices'].min()>=begin and rows['indices'].max()<begin+mesh['count']
            assert np.isfinite(rows['curve']).all() and np.abs(paths).max()<.05
            details[label]=len(rows);entire.append(rows)
        def along(direction,n):
            return normalized(direction-(n*direction).sum(axis=1,keepdims=True)*n)
        t=np.linspace(0.,1.,6)[None,:,None]
        if PROFILE[which][lead]:
            n=(21800,17700,14500,19800)[lead]
            tri,w,pos,nr,outward=sample(PROFILE[which][lead],n)
            x,y,z=(pos-eye).T
            N=normalized(.34*nr+.66*outward if lead in (0,2) else .77*nr+.23*outward)
            def r(lo,hi):return rng.uniform(lo,hi,(n,1,1))
            if lead in (0,2):
                direction=along(np.array([-.95,.28,.52]),N)
                side=normalized(np.cross(direction,N))
                angle=r(0.,np.pi*2)+t*np.pi*2*(r(.73,1.41) if lead==0 else r(.25,.55))
                reach=r(.0012,.003) if lead==0 else r(.00018,.00075)
                rise=r(.0026,.0077) if lead==0 else r(.001,.0041)
                stroke=N[:,None,:]*(-.00027+t*rise+reach*(1.-np.cos(angle))*np.sin(np.pi*t))
                stroke+=direction[:,None,:]*(t*r(.004,.012)+t*reach*np.cos(angle)*.68)
                stroke+=side[:,None,:]*reach*np.sin(angle)
                add('卷发' if lead==0 else '鬓发',tri,w,N,stroke,(.014,.0074,.0046),.00037 if lead==0 else .00028,.88)
            else:
                flow=np.stack([-np.ones(n),-.18*np.sign(y),16.*(x+.10)],1)
                if lead==1:
                    sel=(x<-.087)&(z>.045)
                    flow[sel]=np.stack([-.52*y,x+.139,np.full(n,.033)],1)[sel]
                else:flow[(x<-.155)&(z<.061)]=[-.16,0.,-1.]
                flow[(x>-.089)&(z<.036)&(abs(y)>.042)]=[.085,0.,-1.]
                heading=along(normalized(flow),N)
                side=normalized(np.cross(heading,N))
                scale=r(.00034,.00204)
                scale[rng.random(n)<.023]*=2.2
                path=heading[:,None,:]*t*r(.006,.023)
                path+=N[:,None,:]*(-.00026+scale*np.sin(2.46*t)+.00052*t)
                path+=side[:,None,:]*r(-.0014,.0014)*np.sin(np.pi*t*r(.81,1.24))
                add('盘发' if lead==1 else '马尾',tri,w,N,path,(.026,.012,.007),.00026,.77)
                # Soft wisps at the transition to the forehead and temples.
                sel=(x>-.056)&(x<.014)&(z>.008)&(z<.116)&(abs(y)<.083)
                edge=N[:,None,:]*(-.0002+r(.00062,.00216)*np.sin(t*2.67)+.0005*t)
                edge-=heading[:,None,:]*t*r(.0035,.0128)
                edge+=side[:,None,:]*np.sin(t*2.7)*r(-.003,.003)
                add('发际',tri[sel],w[sel],N[sel],edge[sel],(.028,.012,.007),.00019,.58)
        tri,w,pos,nr,outward=sample((135,538) if which else (74,329),2650)
        uv=(vertices['f2'][tri]*w[:,:,None]).sum(axis=1)
        u,v=(np.floor(uv*1024).astype('i4')%1024).T
        valid=atlas[37,v,u,3]>93
        x,y,z=(pos-eye).T
        vdir=normalized(np.stack([-.21*np.ones(len(y)),np.sign(y),np.clip(.91-abs(y)*18.,-.32,.90)],1))
        direction=along(vdir,outward)
        arch=direction[:,None,:]*t*rng.uniform(.0026,.0054,(len(y),1,1))
        arch+=outward[:,None,:]*(.00038+.0009*np.sin(np.pi*t))
        arch+=zaxis*rng.uniform(-.00061,.0019,(len(y),1,1))*t
        add('眉形',tri[valid],w[valid],outward[valid],arch[valid],(.019,.010,.006),.00021,.81)
        if lead in (0,2):
            # The blade of each clipped hair grows out from the changing jaw
            # surface. Distribute by area, not by the number of facial vertices.
            face_id=((509,538),(696,723))[which][lead//2]
            tri,w,pos,nr,outward=sample([face_id],20500,.13)
            x,y,z=(pos-eye).T
            width=np.abs(y);lip=-.0686 if lead==0 else -.0703
            def bell(v):return np.exp(-np.minimum(48.,np.square(v)))
            jaw=(z<-.046+.53*(width-.043))&(z>-.12)&(width>.025)
            chin=bell((width-.007)/.030)*bell((z-lip+.025)/.015)
            upper=bell((width-.012)/.013)*bell((z-lip-.0115)/.0044)
            density=np.maximum(.78*jaw,np.maximum(chin,.91*upper))
            density[(x<-.064)|(width>.078)|(z<-.123)|(z>-.018)|((width<.026)&(abs(z-lip)<.008))]=0
            keep=rng.random(len(x))<density
            tri,w,nr,outward=tri[keep],w[keep],nr[keep],outward[keep]
            n=len(tri);assert n>500
            normal=normalized(.63*nr+.37*outward)
            fall=along(np.broadcast_to(np.array([-.43,0.,-1.]),normal.shape),normal)
            blade=normalized(fall+rng.normal(0,.27,(n,3))+.68*normal)
            length=rng.uniform(.00073,.00252 if lead==0 else .00195,(n,1,1))
            blade=blade[:,None,:]*t*length+normal[:,None,:]*(.000004+.000126*np.sin(np.pi*t))
            add('短须',tri,w,normal,blade,(.018,.011,.008),.000119,.6)
        total=sum(details.values())
        table.append((mid,begin,start,total));start+=total
        info.append(dict(actor=name,model=mid,strands=details,count=total))
    buf=np.concatenate(entire)
    assert len(buf)==start
    packed=struct.pack('<4I',0x52494148,1,STRAND.itemsize,len(buf))+b''.join(struct.pack('<4I',*r)for r in table)+buf.tobytes()
    (DST/('Groom-'+era+'.raw')).write_bytes(packed)
    return dict(total=len(buf),size=len(packed),actors=info,sha256=hashlib.sha256(packed).hexdigest())
if __name__=='__main__':
    report={era:build(era) for era in ('modern','old')}
    (ROOT/'Reports/groom.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print({k:v['total'] for k,v in report.items()})
