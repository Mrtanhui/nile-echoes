"""Recover original print layer indices at the same vertex positions as the workshop meshes."""
from pack import *
def main():
    w=Snapshot('modern')
    rows={r.src:r for r in w.build_list()}
    w.record_photos=True
    ids=set(np.flatnonzero(((w.mats[:,10].astype('i4')&8388608)!=0)&(w.mats[:,11]==9)).tolist())
    affected=set()
    for i,r in rows.items():
        m=w.models[r.mesh]
        if m['kind'] not in ['prop','sign','structure']:continue
        bank=w.banks[m.get('bank',0)][0]
        if set(np.unique(bank[m['begin']:m['begin']+m['count']]['f3']).tolist())&ids:
            affected.add(i)
    folder=CACHE/'Prints'
    folder.mkdir(exist_ok=True)
    sheets=[RES/'Data/modern/sheet00.rgba',RES/'Data/modern/sheet01.rgba',RES/'Prints.rgba']
    assert all(p.stat().st_size==1600*1066*4 for p in sheets)
    with (folder/'Album.rgba').open('wb') as f:
        for p in sheets:f.write(p.read_bytes())
    groups={}
    for chunk in read(D/'Records/modern.json')['chunks']:
        if not (set(chunk['instances'])&affected):continue
        values=[];positions=[]
        for idx in chunk['instances']:
            verts,faces=w.geometry(rows[idx])
            values.append(w.print_slots)
            positions.append(verts['p'])
        slots=np.concatenate(values);coords=np.concatenate(positions)
        coords-=np.array(chunk['pivot'])
        assert len(slots)==chunk['vertices'] and slots.max()<=3
        name=chunk['asset'];path=CACHE/'modern'/(name+'.nile')
        base=np.memmap(path,mode='r',dtype=PACK,offset=16,shape=(chunk['vertices'],))
        assert np.allclose(coords,base['p'],atol=.0001,rtol=0.),name
        faces=np.memmap(path,mode='r',dtype='u4',offset=16+PACK.itemsize*len(slots),shape=(chunk['triangles'],3))
        sides=slots[faces]
        assert np.all(sides[:,0]==sides[:,1]) and np.all(sides[:,0]==sides[:,2])
        photo_faces=sides[:,0];count=int(np.count_nonzero(photo_faces))
        if not count:continue
        assert np.all(abs(base['pbr'][slots>0,0]-np.where(slots[slots>0]==3,.381,.336))<.0001)
        slots.tofile(folder/(name+'.slots'))
        groups[name]=dict(vertices=len(slots),triangles=count,layers=sorted(set(photo_faces.tolist())-{0}))
    dump(D/'Records/photos.json',groups)
    print(len(groups),'meshes',sum(v['triangles'] for v in groups.values()),'print triangles')
if __name__=='__main__':main()
