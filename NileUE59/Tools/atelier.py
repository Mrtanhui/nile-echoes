"""Transfer the four local portrait studies to moving geometry.

The first four mipmapped tiles are measured relative to each original iris
centre. They hold RGB surface response and a sub-mm facial height field. The
last two tiles store folds attached to the rest garment and a repeating
thread sample. There is no face image, screen-space mask or billboard.
A second pass fits the base of each modern neck to its open shirt. Fit the
rigid transformation of the collar separately in each motion frame.
"""
from pathlib import Path
import hashlib,json,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
ORIGINAL=ROOT.parent/'Nile-光影试玩-01/试玩/尼罗河回声·光影试玩.app/Contents/Resources/Data'
TARGET=ROOT/'Game/Content/River'
N=512
grid=(np.arange(N,dtype='f8')+.5)/N
u,v=np.meshgrid(grid,grid,indexing='xy')
def smooth(a,b,x):
    t=np.clip((x-a)/(b-a),0.,1.)
    return t*t*(3.-2.*t)
def square(x):return x*x
def encode(image):return np.uint8(np.clip(np.rint(image),0,255))
def complexion(k):
    y=(u-.5)*.218;z=v*.251-.132
    w=np.abs(y)
    front=smooth(.092,.065,w)*smooth(-.128,-.098,z)*smooth(.099,.068,z)
    rng=np.random.default_rng(7621+k)
    def mask(c,h,dx,dz): return np.exp(-square((w-c)/dx)-square((z-h)/dz))*front
    age=(.82,.43,1.1,.55)[k]
    mouth=(-.0686,-.0616,-.0703,-.0625)[k]
    tone=np.ones((N,N,3))
    def tint(f,delta):tone[:]+=f[:,:,None]*np.array(delta)
    cheek=mask(.044,-.035,.024,.021)
    nose=mask(.003,-.037,.0135,.011)
    nostril=mask(.011,-.043,.0048,.0031)
    brow=mask(.032,.012,.022,.0088)
    eyelid=mask(.032,-.003,.022,.011)
    lip=mask(.005,mouth+.0019*square(w/.022),.0168,.0069)
    lip*=smooth(.025,.017,w)*smooth(.010,.006,np.abs(z-mouth))
    tint(cheek,(.078,-.036,-.028));tint(nose,(.081,-.049,-.041))
    tint(nostril,(-.29,-.39,-.336));tint(brow,(-.083,-.098,-.084))
    tint(eyelid,(-.11,-.152,-.12));tint(lip,(.137,-.23,-.16) if k in (1,3) else (.117,-.18,-.105))
    tint(mask(.022,mouth+.002,.0039,.0049),(-.16,-.21,-.166))
    def groove(x,d):return np.exp(-square(x/d))-.412*np.exp(-square((x+.0013)/(1.32*d)))
    edge=groove(w-.0158+.431*(z+.042)-.00056*np.tanh(y*146.),.00226)*smooth(-.033,-.047,z)*smooth(-.085,-.059,z)
    fold=groove(z+.0116-8.9*square(w-.029)+.00048*np.tanh(y*131.),.00136)*np.exp(-square((w-.032)/.0168))
    wing=groove(w-.0116-.23*(z+.04),.00155)*np.exp(-square((z+.04)/.0058))
    crow=(groove(z+.003+.47*(w-.046),.0011)+.5*groove(z-.00046+.17*(w-.046),.00128))*np.exp(-square((w-.052)/.0062))
    forehead=sum((.75-.1*i)*groove(z-a-.00131*np.sin(133*y+.3*i)-.55*y*y,.00096) for i,a in enumerate((.031,.041,.049)))
    relief=(.65+.35*age)*(.00048*edge+.00025*fold+.00028*wing)+age*(.00011*forehead*smooth(.041,.006,w)+.000136*crow)
    relief*=front
    tone*=1.-np.clip(relief*192.,-.052,.102)[:,:,None]
    if k in (0,2):
        # Short clipped beard, denser on the jaw. Keep lips out of the mask.
        jaw=smooth(-.027,-.044,z+.38*(w-.044))*smooth(-.122,-.081,z)*smooth(.012,.04,w)
        chin=mask(.006,mouth-.026,.031,.017)
        moustache=mask(.010,mouth+.011,.011,.0057)
        beard=np.maximum.reduce([.73*jaw,chin,.86*moustache])*(1.-lip)*front
        tint(beard,(-.32,-.217,-.131) if k==0 else (-.24,-.191,-.146))
    tint((rng.random((N,N))-.5)*front,(.068,.079,.083))
    return encode(np.dstack((tone*150.,128.-relief*162000.)))
def dress():
    y=(u-.5)*.704;z=v*.87-.885
    w=np.abs(y)
    band=smooth(-.115,-.23,z)*smooth(-.82,-.57,z)
    arm=smooth(.118,.24,w)
    alpha=band*(.43+.51*smooth(.055,.188,w)+.22*arm)
    pull=np.sin(97*z+w*21+2*np.sin(35*w+6*z)+.55*np.tanh(25*y))
    ripple=np.sin(151*z-w*48+1.7*np.sin(28*w-7*z))
    sleeve=np.maximum(0.,-np.sin(71*z+19*w+3.*np.sin(23*w+16*z)))**2
    twist=(.00246*pull+.00107*ripple+.00106*sleeve)*alpha
    placket=np.exp(-square((w-.0105)/.00165))*smooth(-.255,-.345,z)
    join=w-.179+.067*(z+.221)-.009*np.cos(z*15.)
    seam=np.exp(-square(join/.0024))*smooth(-.136,-.204,z)*smooth(-.56,-.381,z)
    thread=seam*smooth(.02,.58,np.sin(z*1000.))
    hem=np.exp(-square((join-.0038)/.0018))*smooth(-.163,-.218,z)*smooth(-.48,-.347,z)
    wrinkle=.8*twist+.00082*placket+.00111*seam-.00041*hem
    shading=1.+twist*28.-.063*band*sleeve-.094*hem+.17*thread+.046*placket
    # A softer, taut centre below the placket. Let the sides remain looser.
    pinch=smooth(-.244,-.321,z)*smooth(.11,.009,w)*np.exp(-square(np.sin(36.5*(z+.297)+8.*w)/.29))
    return encode(np.stack([shading*150.,128.+wrinkle*24800.,128.+104*thread,128.-27*pinch],axis=-1))
def linen():
    rng=np.random.default_rng(3779)
    pi=np.pi*2.
    # Integral frequencies give a seamless 22.4 cm sample.
    a=u*146.*pi+.163*np.sin(v*6.*pi)+.088*np.cos(v*17.*pi)
    b=v*96.*pi+.115*np.cos(u*9.*pi)-.193*np.sin(u*19.*pi)
    warp=.53*np.cos(a)+.38*np.sin(b)+.24*np.sin(.5*(a+b))
    fluff=.56*rng.normal(size=a.shape)+.29*rng.normal(size=(N,1))+.34*rng.normal(size=(1,N))
    group=.56*np.sin(7.*pi*u+.41*np.sin(11.*pi*v))+.36*np.sin(10.*pi*v+.67*np.sin(4.*pi*u))
    slub=smooth(.92,1.68,fluff+.54*np.cos(a)+.27*group)
    return encode(np.stack([128+warp*42+fluff*19+slub*46,128+group*38+fluff*18,128+warp*82+slub*35,128.+fluff*69],axis=-1))
def fit_neck(apply):
    d=TARGET/'Data/modern'
    source=ORIGINAL/'modern'
    assert not (d/'motion.raw').samefile(source/'motion.raw')
    info=json.loads((d/'world.json').read_text())
    bind=np.memmap(d/'world.raw',mode='r',dtype='3f4,4u1,2f2,u2,u1,u1')
    poses=np.memmap(source/'motion.raw',mode='r',dtype='3f2,2u1')
    if apply:dest=np.memmap(d/'motion.raw',mode='r+',dtype='3f2,2u1')
    report=[]
    for k,name in enumerate(('卡里姆','努尔','萨米尔','玛雅')):
        m=next(m for m in info['meshes'] if name in m['name'] and '行走与表演'in m['name'])
        vs=bind[m['begin']:m['begin']+m['count']]
        pos=vs['f0'].astype('f8')
        eye=np.mean([pos[m['sections']['虹膜 '+str(j)][0]+320] for j in (0,1)],axis=0)
        x,y,h=pos.T;z=eye[2]-h
        cutoff=(.2205,.207,.227,.210)[k]
        under=smooth(cutoff-.034,cutoff,z)*smooth(cutoff+.046,cutoff+.015,z)*smooth(.094,.034,np.abs(y))*smooth(.025,.082,x)
        under[m['sections']['面部与肢体'][1]:]=0.
        neck=np.where(under>.0001)[0];assert len(neck)>10
        refs=np.where((z>.13)&(z<.27)&(abs(y)<.084)&(np.arange(len(x))<m['sections']['面部与肢体'][1]))[0]
        near=pos[refs]-np.mean(pos[refs],axis=0)
        r=m['pose'];count=m['count'];ns=m['ns'];q=r+count*ns
        src=poses[r:q].reshape(ns,count)
        output=src.copy()
        original=src['f0'][:,neck].astype('f8')
        target=src['f0'][:,refs].astype('f8')
        target-=np.mean(target,axis=1,keepdims=True)
        # Least-squares proper rotation of the collar. The same rest offsets
        # are rotated into each pose, including leaning and crouching poses.
        a,b,c=np.linalg.svd(near.T@target)
        reflect=np.linalg.det(a@c)<0
        a[reflect,:,-1]*=-1
        rot=a@c
        assert np.allclose(np.linalg.det(rot),1)
        delta=under[neck,None]*np.array([.026,0,-.052])
        output['f0'][:,neck]=original+delta@rot
        steps=output['f0'][:,neck].astype('f8')-original
        assert np.isfinite(steps).all() and np.max(np.linalg.norm(steps,axis=2))<.061
        if apply:
            dest['f0'][r:q].reshape(ns,count,3)[:,neck,:]=output['f0'][:,neck,:]
            assert np.array_equal(dest[r:q].reshape(ns,count),output)
        report.append(dict(actor=name,poses=ns,vertices=len(neck),eye=eye.tolist(),max_mm=round(float(np.max(np.linalg.norm(steps,axis=2)))*1000,3)))
    if apply:dest.flush()
    return report
if __name__=='__main__':
    apply='--apply' in sys.argv
    fields=np.stack([complexion(k) for k in range(4)]+[dress(),linen()])
    assert fields.shape==(6,N,N,4)
    fits=fit_neck(apply)
    if apply:
        (TARGET/'Portrait-grade.raw').write_bytes(fields.tobytes())
        (ROOT/'Reports/atelier.json').write_text(json.dumps(dict(dimensions=list(fields.shape),neck=fits,sha256=hashlib.sha256(fields).hexdigest()),ensure_ascii=False,indent=2))
    print('Portrait surface',fields.shape,'fitted',[(x['actor'],x['poses'],x['vertices']) for x in fits])
