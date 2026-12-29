"""Find groups containing the reserved Nile glass roughness/metallic pair."""
from pack import *
selected=[]
for row in read(D/'Records/modern.json')['chunks']:
    path=CACHE/'modern'/(row['asset']+'.nile')
    v=np.memmap(path,mode='r',offset=16,dtype=PACK,shape=(row['vertices'],))
    glass=(abs(v['pbr'][:,0]-.119)<.0001)&(abs(v['pbr'][:,1]-.51)<.0001)
    if glass.any():
        assert row['editable']<0
        selected.append(row['asset'])
dump(D/'Records/glass.json',selected)
print(len(selected),'groups include glass')
