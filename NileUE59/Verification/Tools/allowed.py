"""Only author-selected decoration. Reject gameplay geometry, fixtures, signs with dependencies and moving props."""
from pathlib import Path
from collections import Counter
import json
D=Path(__file__).resolve().parent.parent
SOURCE=D.parents[1]/'Nile-光影试玩-01'
RES=SOURCE/'试玩/尼罗河回声·光影试玩.app/Contents/Resources'
SHOTS=SOURCE/'Blender-写实试渲/机位'

def dump(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))
def key(m,x):
    return m,*(round(v,5) for v in x)
def get(era):
    w=read(RES/'Data'/era/'world.json')
    job=read(SHOTS/('street.json' if era=='modern' else 'river.json'))
    assert job['revision']==w['workshop']['revision']
    def choose(i,t):
        if t.get('collision')!='off' or t['group']!=-1 or 'runtime only' in t['coll']:return False
        m=w['meshes'][t['mesh']]
        if m['kind'] not in ('prop','green','sign') or m['pose']>=0:return False
        if era=='old':
            return (i in [1104,1263,1265,1267,1269,1345,1369,1412,1420,1435,1436,1445,1446,1481,1482]
              or 1320<=i<=1325 or 1384<=i<=1387 or 1426<=i<=1432 or 2263<=i<=2275 or 2704<=i<=2709)
        return (i in [2161,2162,2163,2164,2165,2166,2167,2183,2291,2292,2293,2298,2299,2417,2418,2441,3236,3240,3243]
             or 2300<=i<=2305 or 2341<=i<=2346 or 2425<=i<=2427 or 2437<=i<=2440 or '· 海报 ' in t['name'])
    counts=Counter(key(e[0],e[1:13]) for e in job['items'])
    ids=[i for i,t in enumerate(w['objects']) if choose(i,t)]
    for i in ids:
        o=w['objects'][i]
        assert counts[key(o['mesh'],o['x'])]==1,(i,o['name'])
    return ids
if __name__=='__main__':
    allowed={k:get(k) for k in ('modern','old')}
    dump(D/'WorkshopAllowed.json',allowed)
    print({k:len(v) for k,v in allowed.items()})
