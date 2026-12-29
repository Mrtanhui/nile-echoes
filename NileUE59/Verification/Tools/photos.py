"""Convert the studio's three print atlases and bind the paper sections to the native meshes."""
import unreal as u
from allowed import D,read
from workshop_levels import ROOT,LIB,H,collect,info
from materials import material,texture,node,shader,root,finish

def album(manifest):
    folder=D/'Intermediate/Prints'
    path=ROOT+'/Textures/T_NileAlbum'
    if not LIB.does_asset_exist(path):
        tex=H.make_atlas(path,str(folder/'Album.rgba'),False)
        assert tex
        H.wait_for_builds()
        assert LIB.save_loaded_asset(tex,False)
    m=material('M_NilePhoto','paper')
    photos=texture(m,'T_NileAlbum','COLOR',-1240,-500)
    uv=node(m,'TextureCoordinate',-1250,-120,coordinate_index=0)
    index=node(m,'TextureCoordinate',-1250,130,coordinate_index=1)
    paper=shader(m,'Studio prints • original paper and proof negatives','''
float sheet=clamp(floor(PrintIndex.x+.5),0.,2.);
float2 bleed=float2(.5/1600.,.5/1066.);
float2 pos=clamp(Mapping,bleed,1.-bleed);
float3 ink=Texture2DArraySample(Photos,PhotosSampler,float3(pos,sheet)).rgb;
return pow(max(ink,.00005),1.09)*.831;''',3,-710,-380,Photos=photos,Mapping=uv,PrintIndex=index)
    root(paper,'BASE_COLOR')
    root(node(m,'Constant',-425,150,r=.353),'ROUGHNESS')
    root(node(m,'Constant',-425,360,r=.305),'SPECULAR')
    root(shader(m,'Dim counter light','return Paper*.019;',3,-450,-120,Paper=paper),'EMISSIVE_COLOR')
    finish(m)
    manifest['album']={'width':1600,'height':1066,'layers':3}

def assign(manifest):
    paper=LIB.load_asset(ROOT+'/Materials/M_NilePhoto')
    assert paper
    records=read(D/'Records/photos.json')
    manifest['paper']={}
    for i,(name,metadata) in enumerate(records.items()):
        m=LIB.load_asset(ROOT+'/Meshes/Cairo/'+name)
        assert m
        H.wait_for_builds()
        total=H.separate_prints(m,paper,str(D/'Intermediate/Prints'/(name+'.slots')))
        assert total in (0,metadata['triangles']),(name,total,metadata)
        if total>0:
            H.wait_for_builds()
            assert LIB.save_loaded_asset(m,False)
        manifest['paper'][name]=total
        del m
        if i%8==0:
            info('PAPER',i+1,'/',len(records))
            collect()
    collect()
