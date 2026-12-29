"""Install exported deltas into the local development project only, with exact-byte backups."""
import hashlib,json,os,stat,sys,tempfile,time,secrets
from pathlib import Path
from offsets import ALLOWED,validate,ROOT

def parse(data):
    if len(data)>4*1024*1024:raise ValueError('偏移文件过大')
    obj=json.loads(data.decode('utf-8'));seen=set()
    if not isinstance(obj,dict) or set(obj)!={'version','objects'} or type(obj['version']) is not int or obj['version']!=1 or not isinstance(obj['objects'],list):
        raise ValueError('偏移文件格式不匹配')
    for x in obj['objects']:
        if not isinstance(x,dict) or set(x)!={'id','era','offset'}:raise ValueError('物件字段不完整')
        row=validate(x);pair=row['era'],row['id']
        if pair in seen:raise ValueError('偏移文件含重复物件')
        seen.add(pair)
    return obj

def regular(file):
    if not file.exists() or file.is_symlink() or not stat.S_ISREG(file.lstat().st_mode) or file.stat().st_size>4*1024*1024:
        raise ValueError('文件缺失、内容过大或并非普通文件 '+str(file))
    return file.read_bytes()

def atomic(dest,blob):
    fd,fp=tempfile.mkstemp(dir=dest.parent,prefix='.workshop-')
    try:
        with os.fdopen(fd,'wb') as h:
            h.write(blob);h.flush();os.fsync(h.fileno())
        os.replace(fp,dest)
    finally:
        if os.path.exists(fp):os.unlink(fp)

def digest(b):return hashlib.sha256(b).hexdigest()
def apply_folder(game,output,restore=False):
    game=Path(game).absolute();output=Path(output).absolute()
    if game.resolve()!=game or output.resolve()!=output:raise ValueError('请勿使用链接目录')
    if json.loads(regular(game/'WorkshopAllowed.json'))!=ALLOWED:raise ValueError('游戏中的场景白名单与工作坊不一致')
    dest=game/'Workshop.json';current=regular(dest)
    parse(current)
    if dest.stat().st_nlink>1:raise ValueError('目标文件有多个链接，未覆盖')
    history=output/'History'
    if history.resolve()!=history:raise ValueError('备份目录不可是符号链接')
    history.mkdir(exist_ok=True,parents=True)
    if restore:
        entries=sorted(history.glob('*.change'))
        if not entries:raise ValueError('没有可用的备份')
        log=json.loads(regular(entries[-1]))
        payload=regular(entries[-1].with_suffix('.json'))
        if digest(current)!=log['after'] or digest(payload)!=log['before']:
            raise ValueError('文件在上次写入后有其他改动，未覆盖。请先核对备份。')
    else:
        payload=regular(output/'Workshop.json')
    obj=parse(payload)
    if parse(current)==obj:return {'changed':False,'objects':len(obj['objects'])}
    stamp=f'{time.time_ns():020d}-{secrets.token_hex(3)}'
    backup=history/(stamp+'.json')
    with backup.open('xb') as h:h.write(current)
    if regular(backup)!=current or regular(dest)!=current:raise RuntimeError('写入前校验未通过')
    meta={'before':digest(current),'after':digest(payload),'restore':restore}
    atomic(backup.with_suffix('.change'),json.dumps(meta,sort_keys=True).encode('utf8'))
    atomic(dest,payload)
    assert regular(dest)==payload
    return {'changed':True,'objects':len(obj['objects']),'backup':str(backup)}

def install(restore=False):
    game=ROOT.parent/'Game/Content/River'
    for era in ('modern','old'):
        model=json.loads((game/'Data'/era/'world.json').read_text(encoding='utf-8'))
        expected=json.loads((ROOT/'Records'/(era+'.json')).read_text(encoding='utf-8'))
        if model['workshop']['revision']!=expected['revision']:
            raise ValueError('游戏模型版本已经改变，请重建对应的工作坊关卡')
    result=apply_folder(game,ROOT/'Export',restore)
    if not result['changed']:print('开发工程中的陈设与目标文件相同，未改动。')
    else:print('已写入本地开发工程，偏移记录 '+str(result['objects'])+' 项。重启开发版后生效。原偏移文件备份 '+result['backup'])
