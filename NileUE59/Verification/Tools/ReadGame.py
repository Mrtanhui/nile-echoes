"""Apply a development snapshot to a clean set of workshop props as a single undoable transaction."""
from pathlib import Path
import runpy,json
import unreal as u
TOOLS=Path(__file__).resolve().parent
D=TOOLS.parent
OFFSET=runpy.run_path(str(TOOLS/'offsets.py'))
def preview(path=None):
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    era={'NileModern':'modern','NileAncient':'old'}.get(world.get_name())
    if not era:raise ValueError('请先打开工作坊的现代或古代场景')
    states=list(OFFSET['collect'](era))
    current=OFFSET['build'](era,states)
    if current['objects']:raise ValueError('当前关卡中已有位移，未覆盖。请在初始关卡中读入。')
    path=Path(path) if path else D.parent/'Game/Content/River/Workshop.json'
    document=json.loads(path.read_text(encoding='utf-8'))
    if document.get('version')!=1 or not isinstance(document.get('objects'),list):raise ValueError('开发版偏移格式不兼容')
    rows={};seen=set()
    for row in document['objects']:
        OFFSET['validate'](row)
        pair=row['era'],row['id']
        if pair in seen:raise ValueError('重复陈设编号')
        seen.add(pair)
        if row['era']==OFFSET['ERA'][era]:rows[row['id']]=row['offset']
    actors=u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    tags={str(t):o for o in actors for t in o.get_editor_property('tags') if str(t).startswith('NileOffset_')}
    targets=[]
    for i,delta in rows.items():
        o=tags[f'NileOffset_{era}_{i}']
        targets.append((o,o.get_actor_location(),u.Vector(delta[0]*100.,-delta[1]*100.,delta[2]*100.)))
    if targets:
        with u.ScopedEditorTransaction('尼罗河回声 · 读入开发版位移'):
            try:
                for o,p,delta in targets:
                    o.modify()
                    o.get_component_by_class(u.StaticMeshComponent).modify()
                    if not o.set_actor_location(p+delta,False,True):raise RuntimeError(o.get_actor_label())
                expected=OFFSET['build'](era,OFFSET['collect'](era))
                actual={row['id']:row['offset'] for row in expected['objects']}
                for key,values in rows.items():
                    if any(abs(a-b)>.00006 for a,b in zip(actual.get(key,[0,0,0]),values)):
                        raise ValueError('位移校验失败')
            except BaseException:
                for o,p,_ in targets:o.set_actor_location(p,False,True)
                raise
    u.log('本时代开发版位移 '+str(len(targets))+' 项，未保存关卡。')
    return len(targets)
if __name__=='__main__':preview()
