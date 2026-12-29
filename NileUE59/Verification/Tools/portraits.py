"""Additional character geometry from the two close-up job snapshots."""
from allowed import D,RES,SHOTS,read,dump
from pack import Snapshot,CACHE,PACK
import numpy as np,struct,sys,hashlib
def pack_roles(audit=False):
    rows=read(D/'Records/modern.json')['chunks']
    lead=next(c for c in rows if '卡里姆' in c['label'])
    variants={'street':lead}
    for shot,mid,tag in [('hero',2241,'Maya'),('night',2239,'Noor')]:
        world=Snapshot('modern')
        frame=read(SHOTS/(shot+'.json'))
        assert frame['revision']==world.cfg['revision']
        world.cfg=frame
        world.gesture={i:g for i,*g in frame['gesture']}
        row=next(x for x in world.build_list() if x.mesh==mid)
        row.lod=0;row.count=world.models[mid]['ranges'][0][1]//3
        v,f=world.geometry(row)
        pivot=np.round((v['p'].min(0).astype('f8')+v['p'].max(0))*.5,3)
        v['p']-=pivot
        name='SM_Cast_'+tag
        file=CACHE/'modern'/(name+'.nile')
        header=struct.pack('<4I',0x344c494e,len(v),len(f),PACK.itemsize)
        if audit:
            if file.exists():
                computed=hashlib.sha256(header+v.tobytes()+f.tobytes()).hexdigest()
                assert hashlib.sha256(file.read_bytes()).hexdigest()==computed,name
        else:
            with file.open('wb') as stream:
                stream.write(header);v.tofile(stream);f.tofile(stream)
        variants[shot]=dict(asset=name,group='Lead',editable=-1,label=world.models[mid]['name'],pivot=pivot.tolist(),vertices=len(v),triangles=len(f),instances=[row.src])
    if audit:
        assert variants==read(D/'Records/characters.json')
    else:dump(D/'Records/characters.json',variants)
    print([(k,c['label'],c['triangles']) for k,c in variants.items()])
if __name__=='__main__':pack_roles('--audit' in sys.argv)
