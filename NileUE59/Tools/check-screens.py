"""QA live keyboard sequences in the shipped executable, with separate saves."""
from pathlib import Path
import math,csv,json,sys,plistlib
from PIL import Image,ImageStat
ROOT=Path(__file__).resolve().parents[1]
name=sys.argv[1]
output=ROOT/'Reports'/name
output.mkdir(exist_ok=True)
stats={}
files={'input':16,'lens':11,'cast':8,'stills':4,'extra':6,'gallery':22,'portrait':12,'lighting':11}
views=json.loads((ROOT/'Tools/reference_views.json').read_text())
def read(f):
    with f.open() as h:return list(csv.DictReader(h))
def values(rows,key):return [int(r[key])for r in rows]
def series(rows,key):
    y=values(rows,key);return [v for j,v in enumerate(y) if j==0 or v!=y[j-1]]
def require(flag,msg):
    if not flag:raise RuntimeError(msg)
def validate(path):
    with Image.open(path) as img:
        w,h=img.size
        require(w>=1280 and h>=720,(str(path),w,h))
        img.thumbnail((290,168))
        std=ImageStat.Stat(img.convert('L')).stddev[0]
        require(std>7,(str(path),std))
        return [w,h,round(std,2)]
def handle(tag):
    p=ROOT/'Reports'/(name+'-'+tag)
    require((p/'exit.txt').read_text().strip()=='0',tag)
    rows=[x for x in read(p/'checkpoints.csv') if x['shot']!='boot']
    expected=[x['name'] for x in views] if tag=='stills' else [('route' if tag=='extra' else tag)+f'-{i:02d}'for i in range(files[tag])]
    require([x['shot'] for x in rows]==expected,(tag,[x['shot'] for x in rows]))
    images={x:validate(p/(x+'.png')) for x in expected}
    require(all(b>a for a,b in zip(values(rows,'submitted'),values(rows,'submitted')[1:])),tag+' submissions')
    data=dict(checkpoints=len(rows),screens=images,states=str((p/'checkpoints.csv').relative_to(ROOT)))
    if tag=='input':
        require(series(rows,'page')==[0,13,2,1,5,12,1,0,1],('opening',series(rows,'page')))
        require(values(rows,'mode')[4:10]==[0,1,1,0,3,3],'vehicles')
        require(values(rows,'first_person')[4:10]==[0,0,1,0,0,1],'POV input')
        require(int(rows[13]['mode'])==4,'mounted cart')
        require(int(rows[-1]['story'])==1,'resume story')
        slots={file:plistlib.loads((p/'TestProfile'/(file+'.plist')).read_bytes()) for file in ('Journey','Explore')}
        require(slots['Journey']['era']==1 and slots['Explore']['era']==0,'timeline')
        require(all(q['schema']==3 for q in slots.values()),'save compatibility')
        data['saves']={k:{f:r[f] for f in ('era','stage','hero','mode')} for k,r in slots.items()}
    if tag=='cast':
        require(values(rows,'hero')==list(range(4))*2,'four heroes')
        require(values(rows,'era')==[1]*4+[0]*4,'costumes')
        require(values(rows,'portrait')==[1]*8 and values(rows,'clean')==[1]*8,'cast sequence')
    if tag=='lens':
        require(values(rows,'portrait')==[1,1,1,1,1,0,1,1,0,0,0],'portrait on foot only')
        require(values(rows,'gaze')[:4]==[1,1,0,1],'gaze')
        require(values(rows,'clean')[:4]==[0,1,1,1],'clean')
        require(len({r['game_seconds'] for r in rows[:5]})==1,'story frozen')
        require(float(rows[4]['fov'])<float(rows[3]['fov']),'wheel')
        require(len(set(r['aperture'] for r in rows[:5]))==3,'aperture')
        shots=list((p/'TestProfile/Blender 相册/实机截图').glob('*.png'))
        require(len(shots)==1,'player screenshot')
        data['F10']=validate(shots[0])
    if tag=='stills':
        checks=[]
        for row,want in zip(rows,views):
            xyz=[float(row['eye_'+c])for c in 'xyz']
            direct=[float(row['aim_'+c])for c in 'xyz']
            axis=[a-b for a,b in zip(want['target'],want['eye'])]
            eye=math.dist(xyz,want['eye'])
            drift=math.dist(direct,[n/math.sqrt(sum(t*t for t in axis)) for n in axis])
            require(eye<.00016 and drift<.00001 and abs(float(row['fov'])-want['fov'])<.002,(row['shot'],eye,drift))
            require(int(row['day'])==want['day'] and int(row['era'])==want['era'],'solar state')
            checks.append(dict(view=row['shot'],max_eye_error_m=eye,axis_difference=drift))
        data['registered_cameras']=checks
    if tag=='gallery':
        require(values(rows,'page')[:10]==[15]*10 and series(rows,'quality')==[1,2,0,1],('gallery and presets',series(rows,'quality')))
        require(values(rows,'slot')[:10]==[0,0,1,1,1,2,2,3,3,3],'four viewpoints')
        require(series(rows,'target_fps')==[60,40,30,60],('rate menu',series(rows,'target_fps')))
        require(set(values(rows,'gallery')[:10])=={0,1,2},'three display modes')
        require(rows[-1]['stats']=='1','meter')
        data['frame_caps']=series(rows,'target_fps')
        require(series(rows,'photo_index')==[1,2,0,1],('print presets',series(rows,'photo_index')))
        data['photo_presets']=series(rows,'photo_index')
        require(plistlib.loads((p/'TestProfile/Options.plist').read_bytes())['photoSize']==1,'photo preferences')
    if tag=='lighting':
        require(values(rows,'day')[:5]==[0,1,2,2,2],'headlights')
        require(series(rows,'mode')==[1,3] and values(rows,'first_person')[4]==1,'rowing')
        require(rows[-1]['stats']=='0' and rows[-2]['stats']=='1' and float(rows[-1]['grade'])==0,'grading')
    if tag=='portrait':
        require(values(rows,'page')[:7]==[13]*7,'traveller album')
        require(values(rows,'clean')[5]==1,'full portrait')
        require(values(rows,'first_person')[8:]==[1]*4,'inside car')
    if tag=='extra':
        require(values(rows,'mode')==[1,5,4,0,0,3],('extended routes',values(rows,'mode')))
        require(values(rows,'era')==[1,0,0,1,0,0],'both worlds')
        require(min(values(rows,'scene_w'))==1920 and min(values(rows,'scene_h'))==1080,'full resolution')
    stats[tag]=data
    print('PASS',tag,len(rows))
for tag in sys.argv[2:] or files:handle(tag)
print('UE GAME CHECKPOINTS',sum(r['checkpoints']for r in stats.values()))
(output/'screens.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
