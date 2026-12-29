"""Build linear PBR atlas layers. No changes to the source game.
Run with Blender 5.3's bundled Python. Output is independent of NumPy at runtime.
"""
from pathlib import Path
import argparse, hashlib, json, math, struct, zlib
import numpy as np
A=Path(__file__).resolve().parents[1]
R=A.parents[1]/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data'
RT=A/'Runtime'
RAW=RT/'Layers'
PNG=A/'PBR'
RAW.mkdir(parents=True,exist_ok=True)
PNG.mkdir(parents=True,exist_ok=True)
at=json.loads((R/'atlas.json').read_text())
W=H=at['res'];N=len(at['layers'])
assert W==1024 and N==57
D=np.memmap(R/'detail.raw','u1','r').reshape(N,H,W,4)
P=np.memmap(R/'paint.raw','u1','r').reshape(N,H,W,4)
hashbytes=lambda data: hashlib.sha256(data).hexdigest()
def png(path,data):
    assert data.dtype=='u1' and data.shape==(H,W,3)
    def chunk(tag,payload):
        return struct.pack('>I',len(payload))+tag+payload+struct.pack('>I',zlib.crc32(tag+payload))
    payload=bytearray()
    for line in data:
        payload.append(0)
        payload.extend(line.tobytes())
    # No gAMA or sRGB chunks. These are packed linear data textures.
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>2I5B',W,H,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(payload,5))+chunk(b'IEND',b''))
def norm(x):
    return (x-x.mean())/max(float(x.std()),.000001)
def gauss(x,rad,axis=None):
    # Wrapping binomial low pass, to preserve repeat sampling at mip boundaries.
    for _ in range(rad):
        for i in ([axis] if axis is not None else [1,0]):
            x=.5*x+.25*(np.roll(x,1,axis=i)+np.roll(x,-1,axis=i))
    return x
def diff(x,i):
    return .5*(np.roll(x,1,axis=i)-np.roll(x,-1,axis=i))
def periodic(rng,n,m=None):
    m=m or n
    a=rng.standard_normal(size=(m,n),dtype='f4')
    for i,steps in enumerate((m,n)):
        u=(np.arange(W,dtype='f4')*steps/W)
        j=u.astype('i4');t=u-j
        t=(t*t*(3.-2.*t)).astype('f4').reshape((-1,1) if i==0 else (1,-1))
        a=np.take(a,j,axis=i)*(1-t)+np.take(a,(j+1)%steps,axis=i)*t
    return norm(a)
def stats(data):
    flat=data.reshape(-1,4)
    return dict(mean=flat.mean(0).round(3).tolist(),stdev=flat.std(0).round(3).tolist(),minima=flat.min(0).tolist(),maxima=flat.max(0).tolist())
# Each profile describes normal slope gain, high-frequency damping, albedo
# gradient influence, mean roughness, roughness contrast, weathering and origin.
profiles={
    0:(1.10,.29,.021,.82,1.0,.022,'silt and sand'),
    1:(1.05,.31,.019,.80,1.0,.029,'rocky trail'),
    2:(1.13,.15,.015,.69,1.0,.036,'clay and silt'),
    3:(.92,.28,.009,.745,.81,.014,'sailcloth threads'),
    4:(1.34,.09,.019,.545,1.22,.032,'acacia grain'),
    5:(1.18,.11,.013,.63,1.19,.032,'pier planks'),
    6:(1.09,.21,.016,.836,1.02,.027,'palm bark'),
    7:(1.12,.23,.012,.828,1.07,.028,'limewash'),
    8:(1.15,.19,.021,.808,1.06,.032,'limestone rind'),
    9:(1.15,.21,.022,.738,1.06,.029,'dressed limestone'),
    10:(1.22,.14,.028,.697,1.22,.032,'earthen floor'),
    11:(1.10,.27,.042,.701,1.14,.040,'asphalt aggregate'),
    12:(1.19,.16,.026,.548,1.23,.037,'paving and thresholds'),
    13:(1.10,.21,.019,.761,1.20,.037,'scuffed concrete'),
    14:(1.09,.24,.015,.628,1.06,.038,'brickwork'),
    16:(1.08,.17,.008,.484,1.24,.039,'oxidized iron'),
    17:(0,.0,.133,.695,.0,.045,'sandstone blocks'),
    18:(0,.0,.154,.740,.0,.049,'rock shelf'),
    19:(0,.0,.058,.792,.0,.027,'windblown dune'),
    20:(0,.0,.144,.714,.0,.052,'sandstone ashlar'),
    21:(0,.0,.119,.690,.0,.053,'aged paving'),
    **{k:(0,0,.048,.501,0,.018,'pores') for k in (42,43,46,47)},
    **{k:(0,0,.083,.686,0,.032,'cloth') for k in (48,49,50,51)},
}
parser=argparse.ArgumentParser()
parser.add_argument('--png',action='store_true',help='Also write RGB tangent normals and ORM textures in the original game UV convention.')
args=parser.parse_args()
def build(k):
    rng=np.random.default_rng(72194+109*k)
    a=P[k,:,:,:3].astype('f4')@np.array([.249,.684,.067],'f4')
    src=D[k].astype('f4')/255.
    gain,damp,relief,rough,contrast,weather,category=profiles[k]
    patina=periodic(rng,7)
    grain=periodic(rng,165)
    fine=periodic(rng,384)
    mid=periodic(rng,38)
    pits=norm(np.clip(grain+.53*fine-1.22,0,2.6))
    tint=np.clip(norm(gauss(a,2)),-2.35,2.35)
    cracks=norm(np.clip(.34*grain-.81*tint+.43*mid-.65,0.,2.2))
    feature=np.clip(norm(a-gauss(a,6)),-2.8,2.8)
    if category=='pores':
        # Periodic noise only. Never derive a face normal from skin colour,
        # eyes, facial hair, UV-chart edges or the subject's pigmentation.
        h=.56*fine-.35*pits+.27*grain
        variance=.68*mid+.51*grain+.27*fine
    elif category=='cloth':
        x,y=np.meshgrid(np.arange(W,dtype='f4')/W,np.arange(H,dtype='f4')/H)
        u=np.sin(math.tau*(134*x+28*y)+.22*mid+.08*grain)
        v=np.sin(math.tau*(152*y-21*x)+.71*patina+.093*fine)
        h=.48*(u+v)+.36*grain+.28*fine
        variance=.36*mid+.3*grain+.266*fine+.45*u*v
    elif k in (4,5):
        grooves=periodic(rng,37,278)
        h=.65*feature+.33*grooves+.22*grain
        variance=.35*grooves+.41*mid+.57*patina+.28*grain
    elif k in (17,18,19,20,21):
        # The originals have a constant (128,128,167,255) detail plane.
        # Keep relief derivatives local. Broad colour shifts do not shear a wall.
        h=.39*feature+.35*tint-.26*cracks+.29*grain+.26*fine-.14*pits
        variance=.33*mid+.37*grain+.39*patina+.23*cracks+.28*pits-.24*feature
    elif k in (11,12):
        h=.51*feature-.34*cracks+.34*grain-.21*pits
        variance=.44*mid+.64*patina+.21*grain+.22*cracks-.27*tint
    else:
        h=.47*feature-.22*cracks+.28*grain+.29*fine
        variance=.56*mid+.36*patina+.43*grain+.22*cracks
    nx,ny=[(2*src[:,:,i]-1.) for i in range(2)]
    for i,plane in enumerate((nx,ny)):
        plane[:]=gain*((1-damp)*plane+damp*gauss(plane,1))+relief*diff(h,1-i)
    # Limit grazing slopes before automatic mip generation. Existing scans
    # already contain the full gradient pair, so no extra texture fetch is needed.
    cap=np.sqrt(np.maximum(1.,(nx**2+ny**2)/(.947**2)))
    nx/=cap;ny/=cap
    r=np.clip(rough+contrast*(src[:,:,2]-src[:,:,2].mean())+weather*variance,.218,.978)
    detail=np.empty_like(D[k])
    for i,s in enumerate([.5+.5*nx,.5+.5*ny,r]):
        detail[:,:,i]=np.rint(255*np.clip(s,0,1)).astype('u1')
    # Preserve the authored AO byte-for-byte, including intentionally white AO.
    detail[:,:,3]=D[k,:,:,3]
    return detail
def emit_ue(k,data,stem):
    # Input row 0 is v=0. Original V coordinates can be sampled directly by the
    # Unreal shader. When importing a Blender UV set, account for its flipped V.
    xy=data[:,:,:2].astype('f4')/127.5-1.
    z=np.sqrt(np.clip(1.-(xy**2).sum(-1),0.,1.))
    normal=np.dstack([data[:,:,:2],np.rint((z+1.)*127.5).astype('u1')])
    orm=np.dstack([data[:,:,3],data[:,:,2],np.zeros((H,W),'u1')])
    for suffix,channels in [('Normal',normal),('ORM',orm)]:
        path=PNG/(stem+'_'+suffix+'.png')
        png(path,channels)
        assert path.stat().st_size>1024
hashcheck=hashlib.sha256()
layers=[]
for k,name in enumerate(at['layers']):
    if k not in profiles:
        hashcheck.update(D[k])
        continue
    stem=f'{k:02}-{name}'
    raw=RAW/(stem+'.raw')
    layer=build(k)
    raw.write_bytes(layer.tobytes())
    assert np.array_equal(D[k,:,:,3],layer[:,:,3])
    assert np.isfinite(layer).all()
    assert raw.stat().st_size==4194304
    diff_ratio=(D[k]!=layer).any(-1).mean()
    assert diff_ratio>.65
    entry=dict(index=k,name=name,profile=profiles[k][-1],file=str(raw.relative_to(RT)),sha256=hashbytes(layer),source=stats(D[k]),output=stats(layer),changed_texel_fraction=round(float(diff_ratio),6))
    layers.append(entry)
    hashcheck.update(layer)
    print(k,name,entry['source']['mean'],entry['output']['mean'],entry['output']['stdev'],flush=True)
    if args.png: emit_ue(k,layer,stem)
manifest=dict(version='NE59-01',size=[W,H],layer_count=N,format='RGBA8_UNORM',channels=['normal.x * 0.5 + 0.5','normal.y * 0.5 + 0.5','roughness','ambient_occlusion'],row_zero='V = 0, original game UV',source_sha256=hashbytes(D),patched_sha256=hashcheck.hexdigest(),layers=layers)
(RT/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
print('VERIFIED',len(layers),manifest['patched_sha256'],flush=True)
