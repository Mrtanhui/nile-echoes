"""Native static environment workflow, run by editor.py inside UE 5.9."""
import unreal as u
import sys,os,time,math,gc
from pathlib import Path
from allowed import D,RES,SHOTS,read,dump
ROOT='/Game/NileWorkshop'
LIB=u.EditorAssetLibrary
H=u.NileWorkshopHost
worlds=u.get_editor_subsystem(u.UnrealEditorSubsystem)
actors=u.get_editor_subsystem(u.EditorActorSubsystem)
levels=u.get_editor_subsystem(u.LevelEditorSubsystem)

def info(*args): u.log('NILE_WORKSHOP '+' '.join(map(str,args)))
def path(era,chunk):
    return ROOT+'/Meshes/'+('Cairo' if era=='modern' else 'Giza')+'/'+chunk['asset']
def mapname(era):
    return ROOT+'/Maps/'+('NileModern' if era=='modern' else 'NileAncient')
def collect():
    H.wait_for_builds()
    gc.collect();u.SystemLibrary.collect_garbage()

def meshes(era,manifest):
    t0=time.monotonic()
    data=read(D/'Records'/(era+'.json'))
    candidates=data['chunks'][:]
    if era=='modern':
        cast=read(D/'Records/characters.json')
        candidates.extend([cast['hero'],cast['night']])
    todo=[c for c in candidates if not LIB.does_asset_exist(path(era,c))]
    s=LIB.load_asset(ROOT+'/Materials/M_NileSurface')
    water=LIB.load_asset(ROOT+'/Materials/M_NileWater')
    assert s and water
    total=0;out=manifest.setdefault('meshes',{})
    out[era]=dict(queued=len(todo),built=0,triangles=0)
    for i,c in enumerate(todo):
        package=path(era,c)
        b=D/'Intermediate'/era/(c['asset']+'.nile')
        m=H.make_mesh(package,str(b),water if c['group']=='River' else s)
        assert m,package
        assert LIB.save_loaded_asset(m,False),package
        H.wait_for_builds()
        n=H.mesh_triangles(m)
        assert n>0,(package,n)
        total+=n
        out[era].update(built=i+1,triangles=total)
        del m
        if i%24==0 or i==len(todo)-1:
            info(era,i+1,'/',len(todo),total,'triangles',f'{time.monotonic()-t0:.1f}s')
            collect()
    out[era]['elapsed_s']=round(time.monotonic()-t0,2)
    collect()

def run(stage,manifest):
    if stage in ['assets','build','modern','old']:
        for era in ([stage] if stage in ('modern','old') else ['modern','old']):
            meshes(era,manifest)
    if stage=='assets':return
    from native import process
    process(stage,manifest)
