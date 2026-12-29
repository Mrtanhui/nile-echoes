"""Turn the local UE capture records into an offline comparison viewer."""
from allowed import D,read
import json
ev=read(D/'Records/Evidence.json')
views={
 'modern':[
   (['0_street','1_street'],'商业街','日光','黄昏'),
   (['0_street','0_street_shift'],'横移机位','原机位','向右 85 cm'),
   (['0_bazar','2_bazar'],'商铺街角','日光','月夜'),
   (['0_hero'],'玛雅','近景'),
   (['0_inset31'],'照相馆内部','室内'),
   (['2_night'],'照相馆街口','月夜')],
 'old':[
   (['0_river','2_river'],'古代码头','日光','月夜'),
   (['0_river','0_river_shift'],'横移机位','原机位','向右 85 cm'),
   (['0_market'],'集市与作坊','日光'),
   (['1_waterfront'],'驳岸','黄昏'),
   (['1_dusk'],'河面与远山','黄昏'),
   (['0_front'],'狮身人面像','日光'),
   (['0_gi'],'胡夫金字塔','日光')]}
data={}
for era,items in views.items():
    report=ev[era]
    pics={q['shot']:q for q in report['renders']}
    groups=[]
    for names,title,*labels in items:
        frames=[]
        for name,label in zip(names,labels):
            p=pics[era+'_'+name+'.png']
            frames.append(dict(src='Captures/'+p['shot'],label=label,fov=round(p['fov'],2),eye_m=[round(x*.01,2) for x in p['eye_cm']]))
        groups.append(dict(title=title,frames=frames,shift=names[-1].endswith('_shift')))
    data[era]=dict(groups=groups,map=report['reopened']['path'].split('/')[-1],objects=report['source_objects'],mesh=report['reopened']['meshes'],cameras=report['reopened']['actors']['NileCamera'],depth=report['depth_changes'],points=report['depth_points'])
out=D/'场景核对.html'
source=(D/'Tools/gallery.html').read_text(encoding='utf8')
out.write_text(source.replace('__NILE_PROOF__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')),encoding='utf8')
print(out)
