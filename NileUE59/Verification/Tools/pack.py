"""Convert game snapshots to bounded static mesh chunks. Run using the bundled Blender Python (numpy)."""
from pathlib import Path
from collections import Counter, defaultdict
from allowed import D,RES,SHOTS,read,dump,key
import numpy as np
import struct,math,time,sys,json
from dataclasses import dataclass
CACHE=D/'Intermediate'
CACHE.mkdir(exist_ok=True)
VERT=np.dtype('3f4,4u1,2f2,u2,u1,u1')
POSE=np.dtype('3f2,2u1')
PACK=np.dtype([('p','3f4'),('n','3f4'),('t','3f4'),('s','f4'),('uv','2f4'),('aux','2f4'),('pbr','2f4'),('glow','2f4'),('rgb','4u1')])
assert VERT.itemsize==24 and POSE.itemsize==8 and PACK.itemsize==76
FLIP=np.asarray([1,-1,1],np.float32)
def mem(path,fmt):
    return np.memmap(path,mode='r',dtype=fmt)
def norm(v):
    return v / np.maximum(np.sqrt(np.sum(v*v,axis=-1,keepdims=True)),1.e-9)
def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def dot(a,b):
    return np.sum(a*b,axis=1)
def decode(a):
    xy=a['f1'].astype('f4')*(2./255)-1.
    z=1.-np.abs(xy).sum(1)
    xy-=np.where(xy>=0,1.,-1.)*np.clip(-z,0.,1.)[:,None]
    return norm(np.column_stack((xy,z)))
def rotate_neck(p,n,gesture):
    q=p-np.array(gesture[:3],dtype='f4')
    k=gesture[3]; axis=np.array(gesture[4:6],dtype='f4')
    weight=smooth((q[:,2]*k+.103)/.146)*(1-smooth((np.linalg.norm(q[:,:2],axis=1)*k-.154)/.118))
    a=gesture[6]*weight;b=gesture[7]*weight
    ca,sa,cb,sb=np.cos(a),np.sin(a),np.cos(b),np.sin(b)
    def rot(v):
        f=v[:,:2]@axis
        planar=v[:,:2]+(f*(cb-1)-v[:,2]*sb)[:,None]*axis
        return np.column_stack((planar[:,0]*ca-planar[:,1]*sa,planar[:,1]*ca+planar[:,0]*sa,v[:,2]*cb+f*sb))
    return rot(q)+gesture[:3],rot(n)
def tangent(p,n,uv,indices):
    a,b,c=indices.T
    e1=p[b]-p[a];e2=p[c]-p[a];u1=uv[b]-uv[a];u2=uv[c]-uv[a]
    det=u1[:,0]*u2[:,1]-u1[:,1]*u2[:,0]
    neg=np.where(det<0,-1.,1.).astype('f4')[:,None]
    tx=(e1*u2[:,1:2]-e2*u1[:,1:2])*neg
    ty=(e2*u1[:,:1]-e1*u2[:,:1])*neg
    # Bounded memory: triangles meeting a smooth vertex share that vertex's texture chart.
    t=np.zeros_like(n);bit=np.zeros_like(n)
    idx=np.abs(det)>1.e-13
    for ix in (a,b,c):
        t[ix[idx]]=tx[idx];bit[ix[idx]]=ty[idx]
    t-=n*dot(t,n)[:,None]; bad=dot(t,t)<1.e-16
    if np.any(bad):
        b=n[bad]
        base=np.zeros_like(b);base[:,0]=1.
        base[np.abs(b[:,0])>.9]=[0.,1.,0.]
        t[bad]=base-b*dot(base,b)[:,None]
    t=norm(t)
    s=np.where(dot(np.cross(n,t),bit)<0,-1.,1.).astype('f4')
    return t,s

def detail_color(mat,raw,anchor,era):
    flags=mat[:,10].astype('i4')
    scale=mat[:,9].copy()
    rgb=(mat[:,:3]+mat[:,4:7])*.5
    layer=mat[:,8].copy()
    rough=mat[:,3].copy()
    metal=mat[:,7].copy()
    ao=raw['f1'][:,3].astype('f4')/255.
    shade=raw['f4'].astype('f4')/128.
    skin=(flags&16)!=0
    shade[skin]=np.clip(shade[skin],.63,1.16)
    rgb*=shade[:,None]
    bump=mat[:,12].copy()
    mix=np.where((layer>=0)&(layer<36),.72,.0).astype('f4')
    # Rebuild the neutral grain multipliers in the game's mixed procedural and scanned shaders.
    stone=(flags&4096)!=0
    rgb[stone]*=[1.27,1.57,1.92]
    land=(flags&8192)!=0
    rgb[land]*=[1.32,1.08,.88]
    road=(flags&256)!=0
    rgb[road]*=[1.24,1.26,1.37];bump[road]*=.74
    clay=(flags&4)!=0
    rgb[clay]*=[.87,.82,.72]
    linen=(flags&2)!=0
    rgb[linen]*=[2.89,2.4,1.8]
    hand=(flags&8388608)!=0
    # Warp and fill, painted plaster and timber are matched to scans already shipped with this game.
    materials=((hand&(mat[:,11]==3),3,.53,[3.1,2.4,1.58],.21),
               (hand&((mat[:,11]==1)|(mat[:,11]==2)),4,1.85,[5.53,6.13,6.75],.51),
               (((flags&65536)!=0)&(rough>.61),7,2.64,[5.8,8.8,17.8],.47))
    for mask,d,s,col,g in materials:
        cut=mask&(layer<0)
        rgb[cut]*=col; layer[cut]=d; scale[cut]=s; bump[cut]=g;mix[cut]=.32
    # The original portraits mix a second skin tone. Retain the dominant scanned layer at each surface.
    mixskin=skin&(mat[:,11]>=0)&(mat[:,15]>=.5)
    layer[mixskin]=mat[mixskin,11]
    # Per-object grain and ambient tint are stored separately so changing the lights in UE remains possible.
    glint=(flags&512)!=0
    metal[glint]=.51
    rough[glint]=.119
    rgb[glint]=[.115,.18,.208]
    emission=np.where((flags&16384)!=0,2.8,0.).astype('f4')
    # Save squares in 8-bit vertex colour, retain fine tones and headroom for texture multipliers.
    rgb=np.rint(255*np.sqrt(np.clip(rgb/5.,0.,1.))).astype('u1')
    return rgb,np.rint(255*np.clip(ao,.08,1)).astype('u1'),np.column_stack((rough,metal)),np.column_stack((layer,bump)),np.column_stack((emission,mix)),scale

@dataclass
class Placement:
    src:int
    mesh:int
    lod:int
    count:int
    dist:float
    group:str
    key:str
    editable:int
    oid:int
    centre:np.ndarray
class Snapshot:
    def __init__(self,era):
        self.era=era
        self.cfg=read(SHOTS/('street.json' if era=='modern' else 'river.json'))
        self.base=RES/'Data'/era
        self.db=read(self.base/'world.json')
        assert self.cfg['revision']==self.db['workshop']['revision']
        self.models=self.db['meshes']
        self.allowed=read(D/'WorkshopAllowed.json')[era]
        self.static={key(o['mesh'],o['x']):i for i,o in enumerate(self.db['objects']) if o['group']==-1 and 'runtime only' not in o['coll']}
        self.gesture={i:g for i,*g in self.cfg.get('gesture',[])}
        self.banks=[(mem(self.base/'world.raw',VERT),mem(self.base/'faces.raw','u4'))]
        self.pose=[mem(self.base/'motion.raw',POSE),mem(RES/('Cast.'+era+'.raw'),POSE),mem(RES/('Driving.raw' if era=='modern' else 'Equipment.raw'),POSE)]
        if era=='old':
            self.banks.append((mem(RES/'West.raw',VERT),mem(RES/'West.idx','u4')))
            for x in read(RES/'West.json'):
                self.models.append(dict(name=x['name'],kind='prop',lo=x['lo'],hi=x['hi'],begin=x['begin'],count=x['count'],bank=1,ranges=[[x['start'],x['count']]]*3))
        district=D.parent/'Art/Runtime/District'
        baseline=read(RES/f'Detail-{era}.json')
        pack=read(district/f'Detail-{era}.json')
        assert baseline['parts']==pack['parts'][:len(baseline['parts'])]
        assert baseline['materials']==pack['materials'][:len(baseline['materials'])]
        self.source_count=len(self.cfg['items'])
        for j in range(len(baseline['parts']),len(pack['parts'])):
            self.cfg['items'].append([len(self.models)+j,1,0,0,0,0,1,0,0,0,0,1,0])
        assert len(self.db['materials'])==pack['base']
        self.mats=np.asarray([m['v'] for m in self.db['materials']]+pack['materials'],dtype='f4')
        self.banks.append((mem(district/f'Detail-{era}.raw',VERT),mem(district/f'Detail-{era}.idx','u4')))
        for x in pack['parts']:
            self.models.append(dict(name=x['title'],kind='green' if x['kind']==5 else 'prop',lo=x['lo'],hi=x['hi'],begin=x['begin'],count=x['count'],bank=len(self.banks)-1,ranges=[[x['start'],x['length']]]*3))
        self.focus=np.array([[336,-231],[340,-230],[366,-220],[354,-242]] if era=='modern' else [[358,-228],[362,-224],[354,-240],[330,-236]],float)
    def build_list(self):
        rows=[]
        mapping={'bird':'Riverbanks','land':'Terrain','sphinx':'Sphinx','pyramid':'Pyramids','river':'River','floor':'Streets','structure':'Facades','prop':'Details','green':'Gardens','tyre':'Traffic','auto':'Traffic','boat':'Sailboats','actor':'Residents','sign':'Signs'}
        for i,e in enumerate(self.cfg['items']):
            m=self.models[e[0]];k=m['kind']
            a=np.array(e[1:13],float).reshape(3,4)
            centre=a[:,:3]@((np.array(m['lo'])+np.array(m['hi']))*.5)+a[:,3]
            d=float(np.min(np.linalg.norm(self.focus-centre[:2],axis=1)))
            oid=self.static.get(key(e[0],e[1:13]),-1)
            edit=oid if oid in self.allowed else -1
            lod=2 if d>33. else 1 if d>9. else 0
            if k=='actor':
                lod=0 if d<6.5 else 1 if d<16.5 else 2
            if k=='land':lod=1
            if k=='river':lod=1
            if k=='floor' and m['count']>200000:lod=1
            if edit>=0:lod=0
            if m['ranges'][lod][1]==0:lod=0
            count=m['ranges'][lod][1]//3
            assert count>0 and len(e) in [13,16],(i,m['name'],count,len(e))
            group=mapping[k]
            step=32 if d<80 else 100 if d<210 else 450
            tile='%s_%d_%d'%(group,math.floor(centre[0]/step),math.floor(centre[1]/step))
            if i>=self.source_count:
                group='Blender';tile=f'District_{i:04}'
            elif edit>=0:
                group='Adjust';tile=f'Prop_{edit:04}'
            elif k in ('land','river'):
                tile=group
            elif k in ('structure','sign') and d<31 and count>8000:
                tile=f'{group}_{i:04}'
            elif k=='actor' and (('相馆 · ' in m['name']) or '旅人' in m['name'] or count>22000 and d<4):
                group='Lead';tile=f'Lead_{i:04}'
            rows.append(Placement(i,e[0],lod,count,d,group,tile,edit,oid,centre))
        assert sorted(r.editable for r in rows if r.editable>=0)==self.allowed
        return rows
    def pose_slice(self,start,n):
        for source in self.pose:
            if start<len(source):
                assert start>=0 and start+n<=len(source)
                return source[start:start+n]
            start-=len(source)
        raise ValueError('Missing pose range')
    def geometry(self,row):
        e=self.cfg['items'][row.src]; m=self.models[row.mesh]
        vbank,ibank=self.banks[m.get('bank',0)]
        first,count=m['ranges'][row.lod]
        v=vbank[m['begin']:m['begin']+m['count']]
        idx=ibank[first:first+count].reshape(-1,3).astype('i4')
        assert len(v)==m['count'] and len(idx)==row.count and idx.min()>=0 and idx.max()<len(v)
        a=np.asarray(e[1:13],dtype='f8').reshape(3,4)
        mtx=a[:,:3]
        if len(e)>13:
            from_pose=self.pose_slice(e[13],len(v));to_pose=self.pose_slice(e[14],len(v))
            p=from_pose['f0'].astype('f4')*(1.-e[15])+to_pose['f0'].astype('f4')*e[15]
            n=norm(decode(from_pose)*(1.-e[15])+decode(to_pose)*e[15])
        else:
            p=v['f0'];n=norm(v['f1'][:,:3].astype('f4')*(2./255)-1.)
        # Keep pose-space UV projection for people and vehicles. Static objects use source world coordinates.
        coords=p@mtx.T+a[:,3]
        normals=norm(n@np.linalg.inv(mtx))
        anchored=m['kind'] in ('actor','boat','auto','tyre') or len(e)>13
        anchor=p if anchored else coords
        if row.src in self.gesture:
            coords,normals=rotate_neck(coords,normals,self.gesture[row.src])
        if np.linalg.det(mtx)<0:idx=idx[:,[0,2,1]]
        tri=coords[idx]
        cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        keep=dot(cross,cross)>1.e-21
        idx=idx[keep]
        if not len(idx):return None
        flags=self.mats[v['f3'][idx[:,0]],10].astype('i4')
        q=anchor[idx]
        local=np.abs(norm(np.cross(q[:,1]-q[:,0],q[:,2]-q[:,0])))
        chart=np.where(flags&1,3,np.where(local[:,2]>.595,2,np.where(local[:,0]>local[:,1],0,1)))
        unique,ii=np.unique((idx+chart[:,None]*len(v)).reshape(-1),return_inverse=True)
        uu=unique%len(v);chart=unique//len(v)
        idx=ii.reshape(-1,3).astype('u4')
        vv=v[uu]; ca=anchor[uu]; mat=self.mats[vv['f3']]
        if getattr(self,'record_photos',False):
            photos=((mat[:,10].astype('i4')&8388608)!=0)&(mat[:,11]==9)
            self.print_slots=np.where(photos,mat[:,13]+1,0).astype('u1')
        rgb,ao,pr,aux,glow,sc=detail_color(mat,vv,ca,self.era)
        uv=vv['f2'].astype('f4')
        for k,pair in enumerate(((1,2),(0,2),(0,1))):
            q=chart==k
            uv[q]=ca[q][:,pair]/np.maximum(.2,sc[q,None])
        out=np.zeros(len(uu),dtype=PACK)
        ue=coords[uu]*FLIP*100.
        out['p']=ue
        out['n']=norm(normals[uu]*FLIP)
        out['t'],out['s']=tangent((ue-ue[0]).astype('f4'),out['n'],uv,idx)
        out['uv']=uv;out['pbr']=pr;out['glow']=glow;out['aux']=aux
        out['rgb'][:,:3]=rgb;out['rgb'][:,3]=ao
        assert np.isfinite(out.view('f4').reshape(-1,19)[:,:18]).all(),(row.src,m['name'])
        return out,idx
    def export(self):
        start=time.monotonic()
        rows=self.build_list()
        dest=CACHE/self.era;dest.mkdir(parents=True,exist_ok=True)
        pack=defaultdict(list)
        for x in rows:pack[x.key].append(x)
        series=[]
        for k,group in sorted(pack.items()):
            group.sort(key=lambda r:(r.dist,r.src))
            n=0; batch=[]
            for row in group:
                if n+row.count>61000 and batch:
                    series.append(batch);batch=[];n=0
                batch.append(row);n+=row.count
            if batch:series.append(batch)
        series.sort(key=lambda b:(b[0].group not in ['Terrain','River','Lead'],round(b[0].dist/10),b[0].group,b[0].key))
        info={'era':self.era,'name':'NileModern' if self.era=='modern' else 'NileAncient','source':self.cfg['name'],'revision':self.cfg['revision'],'instances':len(rows),'snapshot_instances':self.source_count,'added':len(rows)-self.source_count,'chunks':[],'skipped':[]}
        print('Preparing',self.era,len(rows),'instances',sum(r.count for r in rows),'triangles',len(series),'batches',flush=True)
        for j,batch in enumerate(series):
            first=batch[0]
            name='SM_'+self.era.title()+'_'+first.group+'_'+('%04d'%(first.editable if first.editable>=0 else j))
            vs=[];fs=[];total=0;ids=[]
            for b in batch:
                g=self.geometry(b)
                if g is None:
                    info['skipped'].append(b.src);continue
                v,i=g; vs.append(v);fs.append(i+total);total+=len(v);ids.append(b.src)
            if not vs:continue
            vs=np.concatenate(vs);fs=np.concatenate(fs).astype('<u4')
            pivot=np.round((vs['p'].min(0).astype('f8')+vs['p'].max(0))*.5,3)
            vs['p']-=pivot
            path=dest/(name+'.nile')
            with path.open('wb') as f:
                f.write(struct.pack('<4I',0x344c494e,len(vs),len(fs),PACK.itemsize));vs.tofile(f);fs.tofile(f)
            desc=self.db['objects'][first.editable]['name'] if first.editable>=0 else self.models[first.mesh]['name'] if len(batch)==1 else ''
            info['chunks'].append(dict(asset=name,group=first.group,editable=first.editable,label=desc,pivot=pivot.tolist(),vertices=len(vs),triangles=len(fs),instances=ids))
            if j%48==0:
                print(f'  {j+1}/{len(series)} · {time.monotonic()-start:.1f}s',flush=True)
        info['source_lods']=dict(Counter(r.lod for r in rows))
        info['triangles']=sum(x['triangles'] for x in info['chunks'])
        info['vertices']=sum(x['vertices'] for x in info['chunks'])
        info['groups']=dict(Counter(x['group'] for x in info['chunks']))
        dump(D/'Records'/(self.era+'.json'),info)
        print('DONE',self.era,'chunks',len(info['chunks']),'triangles',info['triangles'],'skipped',info['skipped'],f'{time.monotonic()-start:.1f}s',flush=True)

if __name__=='__main__':
    for era in sys.argv[1:] or ['modern','old']:
        assert era in ('modern','old')
        Snapshot(era).export()
