"""Editable UE-native physically based materials for authored Nile Echoes snapshots."""
import unreal as u
from pathlib import Path
ROOT='/Game/NileWorkshop'
LIB=u.EditorAssetLibrary
ML=u.MaterialEditingLibrary
MP=u.MaterialProperty
H=u.NileWorkshopHost

def node(m,name,x,y,**kw):
    n=ML.create_material_expression(m,getattr(u,'MaterialExpression'+name),x,y)
    assert n,name
    for p,v in kw.items():n.set_editor_property(p,v)
    return n

def texture(m,asset,sampler,x,y):
    tex=LIB.load_asset(ROOT+'/Textures/'+asset);assert tex,asset
    return node(m,'TextureObject',x,y,texture=tex,sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))

def shader(m,description,code,out_type,x,y,**links):
    params=[]
    for name in links:
        inp=u.CustomInput();inp.set_editor_property('input_name',name);params.append(inp)
    n=node(m,'Custom',x,y,description=description,inputs=params,code=code,
        output_type=getattr(u.CustomMaterialOutputType,'CMOT_FLOAT'+str(out_type)))
    for key,item in links.items():
        src,out=item if isinstance(item,tuple) else (item,'')
        assert ML.connect_material_expressions(src,out,n,key),(key,out,description)
    return n

def root(n,slot):
    assert ML.connect_material_property(n,'',getattr(MP,'MP_'+slot)),slot

def material(name,style='surface'):
    path=ROOT+'/Materials/'+name
    if LIB.does_asset_exist(path):
        m=LIB.load_asset(path);ML.delete_all_material_expressions(m)
    else:
        m=u.AssetToolsHelpers.get_asset_tools().create_asset(name,ROOT+'/Materials',u.Material,u.MaterialFactoryNew())
    assert m
    m.set_editor_property('two_sided',True)
    if style=='sky':
        m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property('is_sky',True)
    elif style=='glass':
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT)
        m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_UNLIT)
    elif style=='surface':
        m.set_editor_property('blend_mode',u.BlendMode.BLEND_MASKED)
        m.set_editor_property('opacity_mask_clip_value',.33)
    return m

def finish(m):
    if "-nullrhi" not in u.SystemLibrary.get_command_line(): ML.recompile_material(m)
    H.wait_for_builds()
    assert LIB.save_loaded_asset(m,False)
    u.log('NILE_WORKSHOP MATERIAL '+m.get_name())
    return m

def surface():
    m=material('M_NileSurface')
    paint=texture(m,'T_NilePaint','COLOR',-1760,-620)
    detail=texture(m,'T_NileDetail','MASKS',-1760,-190)
    vert=node(m,'VertexColor',-1740,290)
    uv,ch,pr,g=[node(m,'TextureCoordinate',-1300,-570+i*225,coordinate_index=i) for i in range(4)]
    a=shader(m,'Paint • 57 source layers','''
const float k = clamp(floor(Levels.x+0.5),0.0,56.0);
float4 p=Texture2DArraySample(Scan,ScanSampler,float3(Mapping,k));
float3 c=Levels.x<-.5?float3(1.,1.,1.):p.rgb;
// UE's static mesh builder converts linear vertex color into an sRGB byte.
float3 linearTint=lerp(Tint/12.92,pow((max(Tint,0.)+0.055)/1.055,2.4),step(.04045,Tint));
float3 dye=linearTint*linearTint*5.0;
// The Nile shirt uses the fabric's normal, with the authored solid dye rather than a printed pattern.
if(k==50. && dye.x<.075 && dye.z>.055 && dye.z>3.*dye.x)c=float3(1.,1.,1.);
float3 color=c*dye;
return clamp(color,0.001,0.96);''',3,-725,-670,Scan=paint,Mapping=uv,Levels=ch,Tint=vert)
    root(a,'BASE_COLOR')
    r=shader(m,'Roughness • mix pigment and microfacet scan','''
float k=clamp(floor(Levels.x+0.5),0.0,56.0);
float v=Texture2DArraySample(Details,DetailsSampler,float3(Mapping,k)).b;
return clamp(lerp(Pbr.x,v,Weather.y),0.06,0.98);''',1,-725,-250,Details=detail,Mapping=uv,Levels=ch,Pbr=pr,Weather=g)
    root(r,'ROUGHNESS')
    metal=shader(m,'Metal coverage','return saturate(Pbr.y);',1,-360,-445,Pbr=pr)
    root(metal,'METALLIC')
    em=shader(m,'Lamp filaments','return Pigment*Weather.x;',3,-335,-75,Pigment=a,Weather=g)
    root(em,'EMISSIVE_COLOR')
    mask=shader(m,'Thin strands','''
float k=clamp(floor(Levels.x+0.5),0.0,56.0);
float alpha=Texture2DArraySample(Scan,ScanSampler,float3(Mapping,k)).a;
return (k>=37.0 && k<=41.0)?alpha:1.0;''',1,-720,165,Scan=paint,Mapping=uv,Levels=ch)
    root(mask,'OPACITY_MASK')
    no=shader(m,'Tangent space • normal XY','''
float k=clamp(floor(Levels.x+0.5),0.0,56.0);
float2 n=(Texture2DArraySample(Details,DetailsSampler,float3(Mapping,k)).rg*2.-1.)*Levels.y;
if(Levels.x<-.5)n=float2(0.,0.);
return normalize(float3(n,sqrt(max(.04,1.-dot(n,n)))));''',3,-720,490,Details=detail,Mapping=uv,Levels=ch)
    root(no,'NORMAL')
    ao=shader(m,'Vertex and scan occlusion','''
float k=clamp(floor(Levels.x+0.5),0.,56.);
float occ=Texture2DArraySample(Details,DetailsSampler,float3(Mapping,k)).a;
return saturate(Ambient*(Levels.x<-.5?1.:occ));''',1,-305,760,Details=detail,Mapping=uv,Levels=ch,Ambient=(vert,'A'))
    root(ao,'AMBIENT_OCCLUSION')
    return finish(m)

def sky(day):
    m=material(f'M_West{day}','sky')
    t=texture(m,f'T_West{day}','LINEAR_COLOR',-1170,-250)
    eye=node(m,'CameraVectorWS',-1170,240)
    sun=['float3(.63,.474,.71)','float3(-.946,.289,.17)','float3(-.42,.59,.415)'][day]
    edge=['float3(2.16,2.21,2.22)','float3(2.31,1.12,.671)','float3(.107,.141,.232)'][day]
    tint=['float3(3.68,3.38,2.93)','float3(4.2,1.88,.705)','float3(.091,.14,.22)'][day]
    out=shader(m,'Cycles hemisphere • world space',f'''
float3 dir=normalize(float3(-Look.x,Look.y,-Look.z));
float2 coord=float2(0.5+atan2(dir.x,dir.y)*.159154943,asin(saturate(dir.z))*.63661977);
float3 clr=Texture2DSample(Dome,DomeSampler,coord).rgb;
float p=max(max(clr.x,clr.y),clr.z);
float e=max(0.,p-1.83);
clr*=(p-e+e/(1.+.414*e))/max(.0001,p);
float3 c=lerp({edge},clr,smoothstep(.002,.135,dir.z));
float mu=saturate(dot(dir,normalize({sun})));
c+=({tint})*(.075*pow(mu,22.)+.46*pow(mu,106.)+9.*smoothstep(.99991,.999953,mu));
return c;''',3,-555,-130,Dome=t,Look=eye)
    root(out,'EMISSIVE_COLOR')
    return finish(m)

def reflection(m,glass=False):
    t=node(m,'ScalarParameter',-1950,870,parameter_name='NileTime',default_value=0.,use_custom_primitive_data=True,primitive_data_index=0)
    skies=[texture(m,'T_West'+str(i),'LINEAR_COLOR',-1950,1110+i*256) for i in range(3)]
    eye=node(m,'CameraVectorWS',-1330,900)
    no=node(m,'PixelNormalWS',-1330,1120)
    common='''
float3 view=normalize(Eye);
float3 n=normalize(NormalDir);
float nv=saturate(abs(dot(view,n)));
float3 r=reflect(-view,n);
r=float3(r.x,-r.y,abs(r.z));
float2 at=float2(.5+atan2(r.x,r.y)*.159154943,asin(saturate(r.z))*.63661977);
float3 sky;
if(TOD<.5)sky=Texture2DSampleLevel(DaySky,DaySkySampler,at,2.35).rgb;
else if(TOD<1.5)sky=Texture2DSampleLevel(DuskSky,DuskSkySampler,at,2.35).rgb;
else sky=Texture2DSampleLevel(NightSky,NightSkySampler,at,2.35).rgb;
float3 edge=TOD<.5?float3(1.11,1.33,1.62):(TOD<1.5?float3(1.25,.593,.252):float3(.048,.069,.106));
sky=lerp(edge,sky,smoothstep(0.,.22,r.z));
sky/=1.+.23*max(max(sky.r,sky.g),sky.b);
'''
    if glass:
        suffix='''
float3 tint=float3(.063,.15,.21)*(TOD<.5?1.0:(TOD<1.5?.37:.093));
return tint+sky*float3(.11,.18,.26)*(.3+.8*smoothstep(.01,.64,r.z));'''
        op=shader(m,'Glass • grazing opacity','return .252+.574*pow(1.-saturate(abs(dot(normalize(Eye),normalize(NormalDir)))),2.7);',1,-500,1270,Eye=eye,NormalDir=no)
        root(op,'OPACITY')
    else:
        suffix='''
float3 sun=normalize(TOD<.5?float3(.63,.474,.71):(TOD<1.5?float3(-.946,.289,.17):float3(-.42,.59,.415)));
float3 glow=TOD<.5?float3(5.1,4.6,3.82):(TOD<1.5?float3(8.8,3.8,1.72):float3(.22,.42,.613));
float mu=saturate(dot(r,sun));
float fresnel=.046+.88*pow(1.-nv,4.65);
float deep=TOD<.5?1.:(TOD<1.5?.47:.114);
return (.41*fresnel+.043)*sky+deep*float3(.008,.049,.048)+glow*(.11*pow(mu,107.)+1.41*pow(mu,1200.));'''
    spec=shader(m,'Cycles reflection • three skies',common+suffix,3,-575,745,Eye=eye,NormalDir=no,TOD=t,DaySky=skies[0],DuskSky=skies[1],NightSky=skies[2])
    root(spec,'EMISSIVE_COLOR')

def river():
    m=material('M_NileWater','river')
    uv=node(m,'TextureCoordinate',-1740,-200,coordinate_index=0)
    clock=node(m,'Time',-1740,135)
    w=shader(m,'Wind ripples and eddies','''
float2 p=Mapping;
float t=Seconds;
float ripple=sin(.63*p.x+1.28*p.y+t*.77)+.47*sin(1.7*p.y-.912*p.x-t);
float2 q=p+float2(.43*sin(.47*p.y+t*.6),.32*cos(.53*p.x-.73*t));
float2 slope=float2(0.,0.);
float2 ray=float2(.924,.383);
float k=1.2, a=.016;
[unroll] for(int i=0;i<9;i++){
  float phase=dot(q,ray)*k+t*sqrt(9.81*k)+ripple*.39;
  float steep=a*rsqrt(1.+k*k*dot(fwidth(q),fwidth(q))*.63);
  slope+=steep*cos(phase)*ray;
  q+=ray*(sin(phase)*.09);
  ray=float2(ray.x*.335-ray.y*.942,ray.x*.942+ray.y*.335);
  k*=1.64;a*=.974;
}
return normalize(float3(-slope,1.));''',3,-1120,260,Mapping=uv,Seconds=clock)
    root(w,'NORMAL')
    tint=shader(m,'Shallows • mineral tint','''
float f=sin(Mapping.x*.173+sin(Mapping.y*.327)*.89);
return lerp(float3(.013,.062,.069),float3(.028,.105,.116),.5+.5*f);''',3,-1100,-255,Mapping=uv)
    root(tint,'BASE_COLOR')
    root(node(m,'Constant',-430,-100,r=.163),'ROUGHNESS')
    root(node(m,'Constant',-430,100,r=.247),'SPECULAR')
    reflection(m)
    return finish(m)

def glass():
    m=material('M_NileGlass','glass')
    reflection(m,True)
    return finish(m)

def generate():
    surface();river();glass()
    for i in range(3):sky(i)
