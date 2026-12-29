"""No scene writes. Export only artist-keyed static decoration, in source metres."""
from pathlib import Path
import json,math,os,tempfile

ROOT=Path(__file__).resolve().parent.parent
ALLOWED=json.loads((ROOT/'WorkshopAllowed.json').read_text(encoding='utf-8'))
ERA={'modern':1,'old':0}

def baseline(era):
    path=ROOT/'Records'/(era+'.json')
    objects=json.loads(path.read_text(encoding='utf-8'))['chunks']
    result={o['editable']:(o['pivot'],o['asset']) for o in objects if o['editable']>=0}
    if sorted(result)!=ALLOWED[era]:raise ValueError('场景版本与可调整物件清单不一致')
    return result

def validate(row):
    if not isinstance(row,dict) or set(row)!={'era','id','offset'}:raise ValueError('物件字段不完整')
    era=row.get('era');index=row.get('id');delta=row.get('offset')
    if type(era)!=int or era not in (0,1) or type(index)!=int or index not in ALLOWED['modern' if era else 'old']:
        raise ValueError(f'原始物件编号不在允许范围（{era}, {index}）')
    if not isinstance(delta,list) or len(delta)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>8.0 for x in delta):
        raise ValueError(f'物件 {index} 超过单轴 8 米限制，或位置无效')
    return row

def build(era,states,previous=None):
    n=ERA[era]
    ref=baseline(era);seen=set();rows=[]
    if previous is not None:
        if not isinstance(previous,dict) or set(previous)!={'version','objects'} or type(previous['version'])!=int or previous['version']!=1 or not isinstance(previous['objects'],list):
            raise ValueError('已有偏移文件的格式不兼容，未覆盖')
        prior=set()
        for v in previous['objects']:
            row=validate(v)
            pair=(row['era'],row['id'])
            if pair in prior:raise ValueError(f'重复记录 {pair}')
            prior.add(pair)
            if row['era']!=n:rows.append(row)
    for index,center,rot,scale,mesh in states:
        if index not in ref or index in seen:raise ValueError(f'非法或重复物件 {index}')
        seen.add(index)
        pivot,name=ref[index]
        if mesh!=name:raise ValueError(f'物件 {index} 的网格已替换，不能仅导出位置')
        if any(not math.isfinite(x) or abs(x)>1.e-3 for x in rot) or any(not math.isfinite(x) or abs(x-1)>1.e-5 for x in scale):
            raise ValueError(f'物件 {index} 已旋转或缩放，本工具只回传平移')
        off=[round((b-a)*s,5) for a,b,s in zip(pivot,center,(.01,-.01,.01))]
        row=validate({'era':n,'id':index,'offset':off})
        if any(abs(x)>.00005 for x in off):rows.append(row)
    if set(ref)!=seen:raise ValueError(f'场景缺少可调整物件 {sorted(set(ref)-seen)}')
    return {'version':1,'objects':sorted(rows,key=lambda a:(a['era'],a['id']))}

def collect(era):
    import unreal as u
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    level=world.get_path_name().split('.')[0]
    expected='/Game/NileWorkshop/Maps/'+('NileModern' if era=='modern' else 'NileAncient')
    if level!=expected:raise RuntimeError('请打开需要导出的尼罗河工作坊关卡')
    actors=u.get_editor_subsystem(u.EditorActorSubsystem)
    for a in actors.get_all_level_actors():
        tags=[str(t) for t in a.get_editor_property('tags') if str(t).startswith('NileOffset_')]
        if not tags:continue
        if len(tags)!=1:raise ValueError('场景中存在重复导出标记')
        _,t,oid=tags[0].split('_')
        if t!=era:raise ValueError('请勿把两时代的可调整物件混在同一关卡')
        m=a.get_component_by_class(u.StaticMeshComponent).get_editor_property('static_mesh')
        directory='/Game/NileWorkshop/Meshes/'+('Cairo/' if era=='modern' else 'Giza/')
        if not m or not m.get_path_name().startswith(directory):raise ValueError(f'物件 {oid} 未使用工作坊的原始网格')
        p=a.get_actor_location();rot=a.get_actor_rotation();s=a.get_actor_scale3d()
        yield int(oid),(p.x,p.y,p.z),(rot.roll,rot.pitch,rot.yaw),(s.x,s.y,s.z),m.get_name()

def write(era,output):
    output=Path(output)
    if output.is_symlink():raise ValueError('请选择独立的输出文件')
    prior=output
    if not output.exists() and output==ROOT/'Export/Workshop.json':
        prior=ROOT.parent/'Game/Content/River/Workshop.json'
    previous=json.loads(prior.read_text(encoding='utf-8')) if prior.is_file() else None
    data=build(era,collect(era),previous)
    output.parent.mkdir(exist_ok=True,parents=True)
    tmp=None
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf8',dir=output.parent,prefix='.nile-offset-',delete=False) as f:
            tmp=Path(f.name)
            json.dump(data,f,indent=2,ensure_ascii=False,allow_nan=False)
            f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(tmp,output)
    finally:
        if tmp and tmp.exists():tmp.unlink()
    return data

if __name__=='__main__':
    import unreal as u
    world=u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    era={'NileModern':'modern','NileAncient':'old'}.get(world.get_name())
    if not era:raise RuntimeError('请打开 NileModern 或 NileAncient，再执行此脚本。')
    target=ROOT/'Export'/'Workshop.json'
    doc=write(era,target)
    u.log('已合并两时代物件位移，共计 '+str(len(doc['objects']))+' 项，保存在 '+str(target))
