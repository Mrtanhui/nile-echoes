// Giza. Real geometry, animated vertex caches and a two-scale directional shadow atlas.
#include <metal_stdlib>
using namespace metal;
struct Vertex{packed_float3 p;uchar4 normal;half2 uv;ushort mat;uchar shade,mask;};
struct Pose{packed_half3 p;uchar2 n;};
struct Surface{float4 a,b,data,extra;};
struct BatchData{float4x4 model;uint4 pose;float4 values;float4x4 last;uint4 lastPose;float4 feet,priorFeet;uint4 expression;float4 face;float4 neck,glance,oldNeck,oldGlance;};
struct Focus{float4 pt,light,axis,shape;};
struct TileSources{ushort count;ushort lamp[32];};
struct Uniform{
    float4x4 camera,nearSun,farSun;
    float4 eye,right,up,aim,sun,beam,zenith,air,ambient,bounce,params,viewport,weather,probeOrigin,probeScale;
    float4 lightGrid;
    float4x4 previous;float4 temporal;float4x4 reflected;float4 hull[10];float4 climate,contact[18];float4 wakeData,track[12],ripples[6],signals;
};
struct Vary{
    float4 screen [[position]];
    float3 world;
    float3 normal;
    float2 uv;
    float3 data;
    float3 oldXYW;
    float4 anchor;
    uint mat [[flat]];
};
struct Full{float4 position [[position]];float2 uv;};
struct Point{float3 p,n;};
constant float pi=3.14159265359;
float hash21(float2 v){float3 h=fract(v.xyx*float3(.1031,.1030,.0973));h+=dot(h,h.yzx+33.33);return fract((h.x+h.y)*h.z);}
float noise2(float2 v){
    float2 p=floor(v),f=fract(v);f=f*f*(3.-2.*f);
    return mix(mix(hash21(p),hash21(p+float2(1,0)),f.x),mix(hash21(p+float2(0,1)),hash21(p+1.),f.x),f.y);
}
float3 unOct(uchar2 bits){
    float2 p=float2(bits)*(2./255.)-1.;
    float3 n=float3(p,1.-abs(p.x)-abs(p.y));
    n.xy+=select(float2(1),float2(-1),n.xy>=0.)*saturate(-n.z);
    return normalize(n);
}
float wave(float2 p,float t){
    return .012*sin(dot(p,float2(2.47,1.89))+t*2.1)+.006*sin(dot(p,float2(-2.5,5.57))+t*2.86)+.004*sin(dot(p,float2(11.53,-3.13))-t*3.3);
}
inline float3 birdPose(float3 p,float t,float bias){
    float span=abs(p.y);
    float beat=t*(13.3+1.81*sin(bias))+bias;
    float flap=.45+.55*smoothstep(-.74,.24,cos(t*1.581+bias));
    float a=sign(p.y)*smoothstep(.044,.274,span)*
         (flap*(.491*sin(beat-span*1.61)+.062*sin(beat*2.))+.089);
    float c=cos(a),s=sin(a);
    float2 v=p.yz-float2(copysign(.062,p.y),0.);
    p.yz=float2(v.x*c-v.y*s,v.x*s+v.y*c)+float2(copysign(.062,p.y),0.);
    return p;
}
inline float3 sway(float3 p,float kind,float factor,float t){
    if(kind==10.f)p.z+=wave(p.xy,t);
    if(kind==5.f&&factor>0.){
        float flow=dot(p,float3(.30,.192,.345));
        float gust=sin(1.33*t+flow)+.426*sin(2.031*t+flow*.71);
        float ripple=sin(4.34*t+.824*p.y-2.52*p.z+.419*p.x);
        p+=factor*(float3(.078,.043,.023)*gust+float3(.013,.014,.026)*ripple);
    }
    if(kind==2.f&&factor>0.){
        float a=dot(p,float3(.233,.641,.584));
        p+=float3(.031,.018,-.006)*factor*(sin(a-1.65*t)+.436*sin(4.24*t-a*2.7));
    }
    return p;
}
inline float2 footWeights(float3 p,float4 steps){
    float2 action=mix(steps.xy,steps.zw,smoothstep(-.046,.046,p.x));
    return action*(1.-smoothstep(.138,.573,p.z));
}
inline float2 swing(float2 p,float rotation){
    float c=cos(rotation),s=sin(rotation);
    return float2(c*p.x-s*p.y,s*p.x+c*p.y);
}
inline float3 pivotLeg(float3 p,float4 steps){
    float2 action=footWeights(p,steps);
    p.xy=swing(p.xy,action.x);
    p.z+=action.y;
    return p;
}
inline float3 strideP(float3 p,float4 gait,uint vid,device const Pose *poses){
    float3 walk=mix(float3(poses[uint(int(gait.x))+vid].p),float3(poses[uint(int(gait.y))+vid].p),gait.z);
    return mix(walk,p,smoothstep(.739,1.079,p.z));
}
// The sparse corrective poses follow the same animation samples as the face.
// They are evaluated here for the sun, the colour pass and velocity reprojection.
inline float3 expressionP(float3 point,uint vid,uint4 table,float2 weights,uint4 pose,float fraction,float rest,device const Pose *bank){
    if(vid>=table.x&&vid<table.z){
        float k=vid<table.y?weights.x:weights.y;
        if(k>.0001f){
            uint idx=vid+table.w;
            float3 target=mix(float3(bank[pose.x+idx].p),float3(bank[pose.y+idx].p),fraction);
            if(rest>0.f)target=mix(target,float3(bank[pose.z+idx].p),rest);
            point=mix(point,target,k);
        }
    }
    return point;
}
inline float neckFalloff(float3 p,float4 joint){
    float3 v=(p-joint.xyz)*joint.w;
    float centre=1.-smoothstep(.154,.272,length(v.xy));
    return smoothstep(-.103,.043,v.z)*centre;
}
inline float3 glanceRotation(float3 v,float4 g,float amount){
    float2 axis=g.xy;
    float along=dot(v.xy,axis);
    float2 pitched=swing(float2(along,v.z),amount*g.w);
    float2 xy=v.xy+axis*(pitched.x-along);
    return float3(swing(xy,amount*g.z),pitched.y);
}
inline float3 glancePoint(float3 p,float4 joint,float4 g){
    float weight=neckFalloff(p,joint);
    return weight>0.f?joint.xyz+glanceRotation(p-joint.xyz,g,weight):p;
}
inline float3 worldP(uint vid,device const Vertex *vb,device const BatchData& inst,device const Pose *poses,constant Uniform& u){
    float3 p=vb[vid].p;
    if(inst.pose.w){p=mix(float3(poses[inst.pose.x+vid].p),float3(poses[inst.pose.y+vid].p),inst.values.x);}
    if(inst.feet.w<-.5)p=strideP(p,inst.feet,vid,poses);
    if(inst.values.w>0.f)p=mix(p,float3(poses[inst.pose.z+vid].p),inst.values.w);
    if(inst.pose.w>1u&&p.z<.573)p=pivotLeg(p,inst.feet);
    if(inst.expression.w)p=expressionP(p,vid,inst.expression,inst.face.xy,inst.pose,inst.values.x,inst.values.w,poses);
    if(inst.values.y==13.f)p=birdPose(p,u.eye.w,inst.values.x);
    p=(inst.model*float4(p,1)).xyz;
    if(inst.neck.w>0.)p=glancePoint(p,inst.neck,inst.glance);
    if(inst.values.y==5.f||inst.values.y==2.f||inst.values.y==10.f)
        p=sway(p,inst.values.y,float(vb[vid].mask)/255.,u.eye.w);
    return p;
}
vertex float4 shadowVertex(uint vid [[vertex_id]],uint j [[instance_id]],device const Vertex *vb [[buffer(0)]],device const BatchData *items [[buffer(1)]],device const Pose *poses [[buffer(2)]],constant Uniform&u [[buffer(3)]],constant uint&layer [[buffer(4)]]){
    float3 p=worldP(vid,vb,items[j],poses,u);
    return (layer==0 ? u.nearSun:u.farSun)*float4(p,1);
}
inline Vary buildVertex(uint vid,uint j,device const Vertex *vb,device const BatchData *items,device const Pose *poses,constant Uniform&u){
    Vary o;
    device const BatchData& inst=items[j];Vertex v=vb[vid];
    float3 p=worldP(vid,vb,inst,poses,u);
    float3 n=float3(v.normal.xyz)*(2./255.)-1.;
    if(inst.pose.w)n=mix(unOct(poses[inst.pose.x+vid].n),unOct(poses[inst.pose.y+vid].n),inst.values.x);
    if(inst.feet.w<-.5){
        float4 g=inst.feet;
        float3 a=unOct(poses[uint(int(g.x))+vid].n),b=unOct(poses[uint(int(g.y))+vid].n);
        float z=mix(float(poses[inst.pose.x+vid].p.z),float(poses[inst.pose.y+vid].p.z),inst.values.x);
        n=mix(mix(a,b,g.z),n,smoothstep(.739,1.079,z));
    }
    float3x3 basis=float3x3(inst.model[0].xyz,inst.model[1].xyz,inst.model[2].xyz);
    float3 len2=max(float3(.00000001),float3(dot(basis[0],basis[0]),dot(basis[1],basis[1]),dot(basis[2],basis[2])));
    float3 prev=float3(v.p);
    if(inst.lastPose.w)prev=mix(float3(poses[inst.lastPose.x+vid].p),float3(poses[inst.lastPose.y+vid].p),inst.values.z);
    if(inst.priorFeet.w<-.5)prev=strideP(prev,inst.priorFeet,vid,poses);
    if(inst.lastPose.w>1u){
        float oldBlend=float(inst.lastPose.w-1u)/65534.;
        prev=mix(prev,float3(poses[inst.lastPose.z+vid].p),oldBlend);
        if(prev.z<.573)prev=pivotLeg(prev,inst.priorFeet);
    }
    if(inst.expression.w)prev=expressionP(prev,vid,inst.expression,inst.face.zw,inst.lastPose,inst.values.z,inst.lastPose.w>1u?float(inst.lastPose.w-1u)/65534.f:0.f,poses);
    if(inst.values.w>0.f){
        float3 atRest=float3(poses[inst.pose.z+vid].p);
        n=mix(n,unOct(poses[inst.pose.z+vid].n),inst.values.w);
        if(atRest.z<.573)n.xy=swing(n.xy,footWeights(atRest,inst.feet).x);
    }
    float previousTime=u.eye.w-u.params.w;
    if(inst.values.y==13.f)prev=birdPose(prev,previousTime,inst.values.x);
    prev=(inst.last*float4(prev,1.)).xyz;
    if(inst.oldNeck.w>0.)prev=glancePoint(prev,inst.oldNeck,inst.oldGlance);
    if(inst.values.y==5.f||inst.values.y==2.f||inst.values.y==10.f)
        prev=sway(prev,inst.values.y,float(v.mask)/255.,previousTime);
    o.oldXYW=(u.previous*float4(prev,1.)).xyw;
    o.world=p;o.screen=u.camera*float4(p,1.);
    o.screen.xy+=u.temporal.xy*float2(2,-2)*o.screen.w;
    o.normal=normalize(basis*(n/len2));
    if(inst.neck.w>0.)o.normal=glanceRotation(o.normal,inst.glance,neckFalloff(p,inst.neck));
    o.uv=float2(v.uv);
    o.data=float3(float(v.shade)/128.,float(v.mask)/255.,float(v.normal.w)/255.);
    if(v.shade==124&&v.mask==246&&(inst.values.y==0.f||inst.values.y==9.f||inst.values.y==11.f))
        o.data.xy=float2(1.,-1.);
    if(inst.values.w<-.5)o.data.y=inst.values.w<-3.5?-4.:inst.values.w<-1.5?-3.:-2.;
    bool attached=inst.pose.w!=0u||(inst.values.y>0.f&&inst.values.y<5.f);
    float3 grainOrigin=attached?float3(v.p):p;
    if(inst.values.y==5.f&&v.mask)grainOrigin=(inst.model*float4(float3(v.p),1)).xyz;
    o.anchor=float4(grainOrigin,inst.values.y);
    o.mat=v.mat;return o;
}
vertex Vary worldVertex(uint vid [[vertex_id]],uint j [[instance_id]],device const Vertex *vb [[buffer(0)]],device const BatchData *items [[buffer(1)]],device const Pose *poses [[buffer(2)]],constant Uniform&u [[buffer(3)]]){
    return buildVertex(vid,j,vb,items,poses,u);
}
// Clip reflected geometry against the actual river in the vertex stage.
// Preserve the usual reverse-depth mapping and the exact waterline. Opaque
// mirrored surfaces can now use Metal's hardware hidden-surface removal.
struct MirrorVary{
    float4 screen [[position]];
    float3 world;
    float3 normal;
    float2 uv;
    float3 data;
    float3 oldXYW;
    float4 anchor;
    uint mat [[flat]];
    float plane [[clip_distance]][1];
};
vertex MirrorVary mirrorVertex(uint vid [[vertex_id]],uint j [[instance_id]],device const Vertex *vb [[buffer(0)]],device const BatchData *items [[buffer(1)]],device const Pose *poses [[buffer(2)]],constant Uniform&u [[buffer(3)]]){
    Vary source=buildVertex(vid,j,vb,items,poses,u);
    MirrorVary o;
    o.screen=source.screen;o.world=source.world;o.normal=source.normal;
    o.uv=source.uv;o.mat=source.mat;o.data=source.data;
    o.anchor=source.anchor;o.oldXYW=source.oldXYW;
    o.plane[0]=source.world.z-.008;
    return o;
}
vertex Full fullscreen(uint i [[vertex_id]]){
    Full out;
    out.uv=float2((i<<1)&2,i&2);
    out.position=float4(out.uv*float2(2,-2)+float2(-1,1),1.e-8,1);
    return out;
}
float3 cameraRay(float2 uv,constant Uniform& u){
    return u.aim.xyz+u.right.xyz*((uv.x*2.-1.)*u.right.w)+u.up.xyz*((1.-2.*uv.y)*u.up.w);
}
// Blender Cycles hemisphere, scene-linear radiance. The horizon is the first
// row of the EXR. Share the same basis across the camera, river and IBL.
float4 skyDome(float3 ray,texture2d<half> sky,float lod){
    constexpr sampler vault(coord::normalized,filter::linear,mip_filter::linear,s_address::repeat,t_address::clamp_to_edge);
    float2 uv=float2(.5+atan2(ray.x,ray.y)/(2.*pi),asin(clamp(ray.z,0.,1.))*2./pi);
    float3 value=float3(sky.sample(vault,uv,level(lod)).rgb);
    // Keep the aureole coloured. The solar disc is evaluated separately.
    float peak=max(value.r,max(value.g,value.b)),excess=max(0.,peak-1.83);
    value*=(peak-excess+excess/(1.+.414*excess))/max(.0001,peak);
    return float4(value,.935*smoothstep(.003,.126,ray.z));
}
float3 atmosphere(float3 ray,constant Uniform& u,bool disc=true,float4 dome=float4(0.)){
    float mu=saturate(dot(ray,u.sun.xyz)),z=ray.z;
    float f=smoothstep(-.023,.462,z);
    float3 rgb=mix(u.air.rgb,u.zenith.rgb,pow(f,.53));
    bool night=u.params.y>1.5;
    if(u.params.y<.5){
        float airMass=exp(-max(.0,z)*7.40);
        rgb=mix(float3(.128,.568,1.575),float3(2.75,2.85,2.887),float3(airMass,exp(-max(.0,z)*4.56),exp(-max(.0,z)*2.83)));
        rgb*=.893+.100*mu;
    }
    rgb=mix(rgb,dome.xyz,dome.w);
    if(night){
        float2 s=ray.xy/(max(.0,z)+.55)*243;
        float2 grid=floor(s),d=fract(s)-.5;
        float seed=hash21(grid);
        d+=float2(hash21(grid+2.),hash21(grid-3.))*.544-.272;
        float stars=powr(saturate((seed-.962)/.038),3.71)*exp(-29.*dot(d,d))*smoothstep(.024,.311,z);
        float dust=noise2(s*.052)*.666+noise2(s*.18)*.334;
        float band=exp(-12.*abs(dot(ray,normalize(float3(.44,.65,.385)))));
        float city=u.params.x;
        float3 stellar=mix(float3(.48,.69,1.1),float3(.96,.81,.62),hash21(grid+float2(41.,-78.)));
        rgb+=stellar*stars*(1.-.86*city)*(1.-.8*powr(mu,162.));
        rgb+=float3(.43,.536,.855)*band*dust*.059*(1.-city*.86);
        rgb+=float3(.69,.817,1.12)*(.092*powr(mu,147.f)+.036*powr(mu,12.f));
        rgb+=city*float3(.146,.084,.028)*exp(-max(z,0.)*6.81);
        if(disc){
            float r=length(ray-u.sun.xyz)*108.;
            float maria=noise2(s*1.822)*.327+noise2(s*4.61)*.168;
            rgb+=(1.-smoothstep(.89,1.057,r))*float3(1.54,1.83,2.09)*(.696+maria);
        }
    }else{
        float glow=powr(mu,16.)*.163+powr(mu,90.)*.645+powr(mu,894.)*1.57;
        glow*=u.params.y<.5?.52:1.;
        float2 veil=ray.xy/(.083+max(z,0.))*float2(2.27,10.6);
        float cirrus=noise2(veil)*.647+noise2(veil*2.2)*.242+noise2(veil*5.49)*.111;
        float cover=smoothstep(.515,.842,cirrus)*smoothstep(.036,.225,z)*(1.-smoothstep(.47,.93,z));
        rgb=mix(rgb,u.params.y<.5?float3(1.94,2.37,2.81):float3(1.59,.718,.359),cover*(u.params.y<.5?.164:.297)*(1.-dome.w));
        rgb+=glow*u.beam.rgb*.57*(1.-.71*dome.w);
        if(disc)rgb+=smoothstep(.99991,.999953,mu)*u.beam.rgb*13.;
    }
    return rgb;
}
float2 shadowUV(float4 a){return a.xy*float2(.5,-.5)+.5;}
float filterSun(depth2d<float> map,float4 s,float bias,float size,float quality){
    constexpr sampler comp(coord::normalized, filter::linear,address::clamp_to_edge,compare_func::less_equal);
    float2 uv=shadowUV(s);float z=s.z-bias;
    float a=size/float(map.get_width());
    if(quality<.5)return map.sample_compare(comp,uv,z);
    float light=map.sample_compare(comp,uv+float2(-.64,-.41)*a,z)+map.sample_compare(comp,uv+float2(.41,-.64)*a,z)+
        map.sample_compare(comp,uv+float2(.64,.41)*a,z)+map.sample_compare(comp,uv+float2(-.41,.64)*a,z);
    if(quality<1.5)return .25*light;
    light+=map.sample_compare(comp,uv+float2(-1.18,.19)*a,z)+map.sample_compare(comp,uv+float2(.19,1.18)*a,z)+
           map.sample_compare(comp,uv+float2(1.18,-.19)*a,z)+map.sample_compare(comp,uv+float2(-.19,-1.18)*a,z);
    return .125*light;
}
float visibility(float3 p,float3 n,constant Uniform&u,depth2d<float> nearSun,depth2d<float> farSun){
    float slope=1.-abs(dot(n,u.sun.xyz));float3 push=(dot(n,u.sun.xyz)<0.?-n:n);
    float grazing=sqrt(saturate(slope*(2.-slope)));
    float nearLift=max(.0031+.0112*slope,min(.133,u.ambient.w*(.21+1.68*grazing)));
    float4 a=u.nearSun*float4(p+push*nearLift,1);
    float box=max(abs(a.x),abs(a.y));
    float v=1.;
    if(box<1.&&a.z>0.&&a.z<1.)v=filterSun(nearSun,a,.000017+.000013*slope,1.43,u.params.z);
    if(box>.924||a.z<=0.||a.z>=1.){
        float farLift=max(.012+.048*slope,min(1.38,u.bounce.w*(.19+1.11*grazing)));
        float4 b=u.farSun*float4(p+push*farLift,1);
        float box2=max(abs(b.x),abs(b.y));
        float far=1.;
        if(box2<1.&&b.z>0.&&b.z<1.)far=mix(filterSun(farSun,b,.000035+.000035*slope,1.19,1.),1.,smoothstep(.94,1.,box2));
        v=mix(v,far,smoothstep(.924,.995,box));
    }
    return v;
}
float lambert(float a){return saturate(a);}
float3 specular(float3 n,float3 view,float3 l,float3 spec,float r){
    float3 h=normalize(view+l);
    float nv=max(.054,dot(n,view)),nl=max(.0,dot(n,l)),nh=saturate(dot(n,h)),vh=saturate(dot(view,h));
    float alpha=max(.0144,r*r),a2=alpha*alpha;
    float f=(nh*nh*(a2-1.)+1.);
    float D=a2/(pi*f*f);
    float k=(r+1.)*(r+1.)*.125;
    float G=.25/((nv*(1.-k)+k)*(nl*(1.-k)+k));
    float3 F=spec+(1.-spec)*powr(1.-vh,5.);
    return min(6.f,D*G)*F*nl*pi;
}
float3 surfaceNormal(float3 n,float3 p,float2 uv,float2 bump){
    float3 dx=dfdx(p),dy=dfdy(p);float2 tu=dfdx(uv),tv=dfdy(uv);
    float3 up=cross(dy,n),side=cross(n,dx);
    float3 T=up*tu.x+side*tv.x,B=up*tu.y+side*tv.y;
    float len=rsqrt(max(1.e-20f,max(dot(T,T),dot(B,B))));
    return normalize(n+(T*bump.x+B*bump.y)*len);
}
float2 waves(float2 p,float t){
    float2 v=0;
    v+=cos(dot(p,float2(2.47,1.89))+t*2.1)*float2(.030,.023);
    v+=cos(dot(p,float2(-2.5,5.57))+t*2.86)*float2(-.015,.033);
    v+=cos(dot(p,float2(11.53,-3.13))-t*3.3)*float2(.046,-.012);
    v+=cos(dot(p,float2(17.,11.1))+t*4.18+sin(p.y*3.+t))*float2(.036,.021);
    v+=cos(dot(p,float2(6.221,24.12))+t*3.83+sin(p.x*3.+t))*float2(.02,.055);
    return v;
}

struct Lit{half4 scene [[color(0)]];half4 meta [[color(1)]];};
float2 octEncode(float3 n){
    n/=max(.00001,abs(n.x)+abs(n.y)+abs(n.z));
    return n.z<0.f?(1.f-abs(n.yx))*select(float2(-1),float2(1),n.xy>=0.f):n.xy;
}
float3 octDecode(float2 p){
    float3 n=float3(p,1.-abs(p.x)-abs(p.y));
    n.xy+=select(float2(1),float2(-1),n.xy>=0.)*saturate(-n.z);
    return normalize(n);
}
// Low-frequency radiance for rough-surface highlights. This is sampled
// only for specular lighting, never as a background or terrain texture.
kernel void lightEnvironment(uint2 gid [[thread_position_in_grid]],
        constant Uniform&u [[buffer(0)]],texture2d<half,access::write> result [[texture(0)]],texture2d<half> sky [[texture(1)]]){
    if(gid.x>=result.get_width()||gid.y>=result.get_height())return;
    float2 uv=(float2(gid)+.5)/float(result.get_width());
    float3 dir=octDecode(uv*2.-1.);
    float3 colour=mix(u.bounce.rgb,atmosphere(dir,u,false,skyDome(dir,sky,3.5)),smoothstep(-.17,.24,dir.z));
    result.write(half4(half3(colour),1.h),gid);
}
// Fine alpha cards use their own short fragment program. Sample the coverage
// and frame derivatives before any lane is discarded. The long opaque PBR
// program has many feature branches which must never decide silhouette masks.
fragment Lit strandShade(Vary i [[stage_in]],half4 beneath [[color(0)]],constant Uniform& u [[buffer(0)]],
        device const Surface*surfaces [[buffer(1)]],texture2d_array<half> paint [[texture(0)]],
        depth2d<float> nearSun [[texture(2)]],depth2d<float> farSun [[texture(3)]],
        texture3d<float> transfer [[texture(4)]],texture3d<float> moments [[texture(5)]],
        device const Focus*lamps [[buffer(2)]],device const TileSources*buckets [[buffer(3)]]){
    constexpr sampler tile(coord::normalized,address::repeat,filter::linear,mip_filter::linear,max_anisotropy(4));
    Surface s=surfaces[i.mat];uint layer=uint(s.data.x+.5);
    float4 tex=float4(paint.sample(tile,i.uv,layer));
    float3 p=i.world,V=u.eye.xyz-p;float dist=length(V);V/=max(.001,dist);
    float3 n=normalize(i.normal);if(dot(n,V)<0.)n=-n;
    float3 strand=dfdx(p)*dfdy(i.uv.x)-dfdy(p)*dfdx(i.uv.x);
    strand*=rsqrt(max(1.e-18,dot(strand,strand)));
    if(tex.a<(layer==37u?.11:.34))discard_fragment();
    float3 light=u.sun.xyz;
    float vis=visibility(p,n,u,nearSun,farSun);
    float3 q=(p+.114*V+.093*n-u.probeOrigin.xyz)*u.probeScale.xyz;
    constexpr sampler probe(coord::normalized,address::clamp_to_edge,filter::linear);
    float4 tr=transfer.sample(probe,q,level(0.));
    float4 dir=moments.sample(probe,q,level(0.))*2.-1.;
    float open=saturate(tr.x+dot(dir.xy,n.xy)*.43);
    float3 fill=u.ambient.rgb*(.164+.91*open)+u.bounce.rgb*.27;
    float diffuse=saturate(.76*dot(n,light)+.24);
    float3 pigment=tex.rgb*s.a.rgb;
    float3 lit=fill+u.beam.rgb*(diffuse*vis);
    if(u.weather.w>.5){
        int2 cell=int2((p.xy-u.lightGrid.xy)*u.lightGrid.z);
        if(all(cell>=0)&&all(cell<int(u.lightGrid.w))){
            device const TileSources& sources=buckets[cell.y*int(u.lightGrid.w)+cell.x];
            for(int j=0;j<int(sources.count);j++){
                Focus l=lamps[sources.lamp[j]];float3 to=l.pt.xyz-p;
                float d2=dot(to,to);if(d2>=l.pt.w*l.pt.w||d2<.00001)continue;
                float fall=saturate(1.-d2/(l.pt.w*l.pt.w));
                float3 L=to*rsqrt(d2);
                float cone=l.axis.w> -1.?saturate((dot(-L,l.axis.xyz)-l.axis.w)*1.48):1.;
                lit+=l.light.rgb*fall*fall*cone*(.075+.676*saturate(dot(L,n)))/(.23+d2);
            }
        }
    }
    float3 radiance=lit*pigment;
    if(layer==37u){
        // Cutout eyebrows are sparse hair cards, not solid black geometry.
        float strands=smoothstep(.11,.99,tex.a);
        float3 raw=radiance+lit*float3(.019,.0097,.0061);
        radiance=mix(float3(beneath.rgb),raw,.808*strands);
    }
    if(layer>=39u){
        float3 H=normalize(V+light);
        float nh=saturate(1.-abs(dot(strand,H)+.081));
        float lobe=powr(nh,15.)*.038+powr(nh,4.)*.013;
        float rim=powr(1.-saturate(dot(n,V)),3.);
        float glint=layer==39u?.39:.71;
        radiance+=float3(.98,.76,.58)*vis*u.beam.rgb*(glint*lobe*diffuse+.017*rim*saturate(-dot(V,light)));
    }
    radiance=mix(radiance,u.air.rgb*.46,1.-exp(-u.air.w*dist));
    Lit out;out.scene=half4(half3(radiance),half(clamp(i.oldXYW.z,.001,30000.)));
    float2 prev=i.oldXYW.xy/max(.001,i.oldXYW.z)*float2(.5,-.5)+.5;
    out.meta=half4(half2(octEncode(n)),half2(clamp(prev-(i.screen.xy*u.viewport.zw-u.temporal.xy),float2(-2),float2(2))));
    if(u.zenith.w>.5)out.meta.zw=half2(half(i.mat+1u),half(i.anchor.w+1.f));
    return out;
}

// Local-space splines are rooted on the actual three deformed vertices.
// Camera-facing ribbon thickness tapers in metres and fades below one pixel.
struct GroomRoot{
    uint a,b,c;
    half2 weight;
    half4 tint,normal;
    half4 node[6];
};
static_assert(sizeof(GroomRoot)==80,"groom stream layout");
struct GroomSample{
    float4 pos [[position]];
    half4 tint;
    half3 normal;
    half3 tangent;
    float3 world;
    float edge;
};
vertex GroomSample groomVertex(uint i [[vertex_id]],uint j [[instance_id]],
    device const Vertex* vertices [[buffer(0)]],device const BatchData* instances [[buffer(1)]],
    device const Pose* poses [[buffer(2)]],constant Uniform& u [[buffer(3)]],
    device const GroomRoot* guides [[buffer(4)]],constant uint& slot [[buffer(5)]]){
    device const GroomRoot& root=guides[j];
    device const BatchData& job=instances[slot];
    uint k=i>>1;
    float2 bc=float2(root.weight);
    float3 base=worldP(root.a,vertices,job,poses,u)*bc.x+
                worldP(root.b,vertices,job,poses,u)*bc.y+
                worldP(root.c,vertices,job,poses,u)*(1.-bc.x-bc.y);
    float3x3 rot=float3x3(job.model[0].xyz,job.model[1].xyz,job.model[2].xyz);
    float3 tangent=rot*(float3(root.node[min(k+1,5u)].xyz)-float3(root.node[k>0?k-1:0].xyz));
    float3 offset=rot*float3(root.node[k].xyz);
    float3 n=rot*float3(root.normal.xyz);
    if(job.neck.w>0.){
        float weight=neckFalloff(base,job.neck);
        tangent=glanceRotation(tangent,job.glance,weight);
        offset=glanceRotation(offset,job.glance,weight);
        n=glanceRotation(n,job.glance,weight);
    }
    float3 p=base+offset;
    float3 v=u.eye.xyz-p;
    float3 binormal=cross(v,tangent);
    binormal*=rsqrt(max(1.e-20,dot(binormal,binormal)));
    float px=max(1.e-6,-dot(v,u.aim.xyz)*2.*u.right.w*u.viewport.z);
    float radius=float(root.node[k].w);
    GroomSample o;
    o.edge=(i&1)?1.:-1.;
    o.world=p+binormal*(o.edge*max(.57*px,radius));
    o.pos=u.camera*float4(o.world,1.);
    o.pos.xy+=u.temporal.xy*float2(2.,-2.)*o.pos.w;
    o.tint=root.tint;
    o.tint.a*=half(saturate(radius/(.57*px)));
    o.normal=half3(normalize(n));o.tangent=half3(tangent*rsqrt(max(1.e-18,dot(tangent,tangent))));
    return o;
}
fragment Lit groomShade(GroomSample i [[stage_in]],half4 behind [[color(0)]],constant Uniform& u [[buffer(0)]]){
    float3 n=normalize(float3(i.normal));
    float3 v=normalize(u.eye.xyz-i.world);
    float3 t=float3(i.tangent);
    float3 h=normalize(v+u.sun.xyz);
    float scatter=powr(saturate(1.-abs(dot(t,h)+.06)),11.);
    float sun=saturate(dot(n,u.sun.xyz)*.76+.24);
    float3 sky=u.ambient.rgb*(.38+.36*n.z)+u.bounce.rgb*.21;
    float3 base=float3(i.tint.rgb);
    float3 warm=u.params.y>1.5?float3(.67,.448,.292):u.params.y>.5?float3(.44,.35,.29):float3(.075);
    float3 pigment=base*(sky+warm+u.beam.rgb*sun*.44)+u.beam.rgb*sun*scatter*float3(.0068,.0041,.0029);
    float opacity=float(i.tint.a)*(1.-.73*smoothstep(.31,1.,abs(i.edge)));
    float4 prev=u.previous*float4(i.world,1.);
    // The subject occludes a defocused plane. A translucent fragment with
    // foreground depth would otherwise pull crisp pixels from distant signs
    // and windows. Reject wisps below coverage and shade the silhouette.
    if(float(behind.a)>prev.w+.12||float(behind.a)<.05){
        if(opacity<.215)discard_fragment();
        opacity=.88+.12*opacity;
    }
    float2 before=prev.xy/max(.001,prev.w)*float2(.5,-.5)+.5;
    Lit out;
    out.scene=half4(half3(mix(float3(behind.rgb),pigment,opacity)),half(clamp(prev.w,.001,30000.)));
    out.meta=half4(half2(octEncode(n)),half2(clamp(before-(i.pos.xy*u.viewport.zw-u.temporal.xy),float2(-2),float2(2))));
    return out;
}
constant bool cutoutPass [[function_constant(0)]];
constant bool paintFaces [[function_constant(1)]];
constant bool paintRiver [[function_constant(2)]];
fragment Lit worldShade(Vary i [[stage_in]],constant Uniform& u [[buffer(0)]],device const Surface *surfaces [[buffer(1)]],
        texture2d_array<half> paint [[texture(0)]], texture2d_array<half> detail [[texture(1)]],
        depth2d<float> nearSun [[texture(2)]],depth2d<float> farSun [[texture(3)]],texture3d<float> transfer [[texture(4)]],texture3d<float> moments [[texture(5)]],texture3d<half> fibre [[texture(6)]],
        texture2d_array<half> blockers [[texture(7)]],device const Focus *lamps [[buffer(2)]],device const TileSources *buckets [[buffer(3)]],texture2d<half> reflection [[texture(8)]],
        texture2d<half> lighting [[texture(9)]],texture2d_array<half> sheets [[texture(10)]],texture2d<half> plateau [[texture(11)]],
        texture2d<half> portrait [[texture(12)]],texture2d<half> dome [[texture(13)]],
        texture2d_array<half> roomShadow [[texture(14)]],device const float4 *roomPanels [[buffer(4)]],
        texture2d<half> studioPair [[texture(15)]],texture2d_array<half> contactMap [[texture(16)]],texture2d_array<half> relief [[texture(17)]],
        texture2d_array<half> handwork [[texture(18)]]){
    constexpr sampler tile(coord::normalized,address::repeat,filter::linear,mip_filter::linear,max_anisotropy(4));
    Surface s=surfaces[i.mat];
    float3 p=i.world;

    float3 V=u.eye.xyz-p;float dist=length(V);V/=max(.0002,dist);
    float3 n=normalize(i.normal);if(dot(n,V)<0.)n=-n;
    float3 ng=n,light=u.sun.xyz;
    uint flags=uint(s.data.z);
    if(!paintFaces)flags&=~16u;
    constexpr sampler field(coord::normalized,address::repeat,filter::linear,mip_filter::linear);
    float3 anchor=i.anchor.xyz;
    float3 an=abs(n);
    if(i.anchor.w>.5&&i.anchor.w<4.5){
        float3 orient=cross(dfdx(anchor),dfdy(anchor));
        an=abs(orient)*rsqrt(max(.00000000000001,dot(orient,orient)));
    }
    float2 plane=an.z>.595?anchor.xy:(an.x>an.y?anchor.yz:anchor.xz);
    float2 uv=(flags&1)?i.uv:plane/s.data.y;
    float low=noise2(plane*.61);
    float grain=noise2(plane*8.73);

    float fac=clamp(.62*grain+.38*low,0.,1.);
    float3 color=mix(s.a.rgb,s.b.rgb,fac);float rough=s.a.w,metal=s.b.w;float ao=i.data.z;
    float3 texColor=1.;float2 nm=0;
    float grainBump=0;
    bool interior=i.data.y<-.5;
    bool craft=(flags&8388608u)!=0;
    bool glazed=craft&&s.data.w==4.;
    bool coat=craft&&(s.data.w==11.||s.data.w==12.);
    if(coat){
        float3 tinted=mix(color,float3(.037,.023,.022),saturate(i.uv.x));
        color=tinted*(1.-i.data.y)+i.data.y*float3(.723,.666,.549)*(.169+.818/max(.14,i.data.x));
    }
    // MR31. Only the face of the linen insert in printSlot03 can receive a
    // personal print. Its front is recessed 7.5 mm from the framing datum.
    // UV comes from the wall itself. Do not touch the old sample sheet.
    bool pairPaper=craft&&s.data.w==3.&&abs(p.x-366.109507)<.00085&&
        abs(p.y+215.983002)<.256&&abs(p.z-4.18)<.144&&studioPair.get_width()>1;
    bool photo=(craft&&s.data.w==9.)||pairPaper;
    if(photo){
        constexpr sampler pic(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear,max_anisotropy(4));
        if(pairPaper){
            float2 q=.5+float2((p.y+215.983002)/.512,(4.18-p.z)/.288);
            color=float3(studioPair.sample(pic,q).rgb);
        }else color=float3(sheets.sample(pic,i.uv,uint(s.extra.y)).rgb);
        // Linear ink density on photographic paper and a dim, calibrated
        // display under the counter light. Do not turn the LCD into a white card.
        color=powr(max(color,float3(.00005)),float3(i.data.y>.9?1.26:1.09));
        color*=i.data.y>.9?1.:.831;
        rough=i.data.y>.9?.228:.379;
    }
    // A close view resolves the wood grain on the front of a shelf, a
    // rubbed slip on thrown clay, and the diagonal weave of a sack.
    if(craft&&!photo&&dist<12.){
        // Grain on garments and tack stays in the Blender bind space.
        // Static workshop objects keep the original shop-space mapping.
        float3 at=anchor-float3(384.,-256.,3.);
        float4 wash=float4(fibre.sample(field,at*.536));
        float4 pore=float4(fibre.sample(field,at*9.75));
        float reach=1.-smoothstep(6.,12.,dist);
        float stain=wash.z-.5,dent=pore.y-.5;
        if(s.data.w==1.||s.data.w==2.){
            float3 wood=at;
            if(s.data.w==2.)wood=at.zyx;
            else if(an.x>an.y&&an.x>an.z)wood=at.yxz;
            wood.yz+=.009*(wash.yz-.5)+.0017*(pore.xz-.5);
            float4 stripes=float4(fibre.sample(field,wood*float3(.22,3.82,5.58)));
            float4 lines=float4(fibre.sample(field,wood*float3(.47,14.7,17.65)));
            float grainline=.55*(stripes.x-.5)+.45*(lines.z-.5);
            float tone=.236*stain+1.19*grainline+.142*dent;
            color*=max(.37,1.+tone*reach*float3(.86,1.,1.16));
            rough=clamp(rough+reach*(.161*dent-.41*grainline-.15*stain),.365,.864);
            grainBump=.00048*(.64*lines.x+.7*stripes.z+.14*pore.x);
        }else if(s.data.w==3.||s.data.w==6.){
            float weave=s.data.w==3.?1.:.32;
            float4 crossGrain=float4(fibre.sample(field,at*float3(23.,6.7,21.)));
            float4 lengthwise=float4(fibre.sample(field,at*float3(3.6,26.,3.9)));
            float yarn=crossGrain.y+lengthwise.y-1.;
            color*=1.+reach*(.27*stain+(.414*yarn+.218*dent)*weave);
            grainBump=(.000088+.00034*weave)*(.57+.5*yarn);
            if(weave>.5&&dist<8.){
                // A neutral colour ratio retains the artists' individual
                // dye swatches. Mip levels soften the actual fibre scale.
                float2 fabricUV=plane/.464+(.013*wash.xy-.006);
                float3 twill=float3(paint.sample(tile,fabricUV,3).rgb);
                float2 ribs=float2(detail.sample(tile,fabricUV,3).rg)-.5;
                float nearness=1.-smoothstep(1.1,7.6,dist);
                float intensity=dot(twill,float3(.27,.61,.12))/.416;
                color*=1.+nearness*.643*(intensity-1.);
                nm+=nearness*.524*ribs;
                rough=clamp(rough+.089*(1.-intensity)+.114*yarn,.674,.928);
                if(i.anchor.w==1.f){
                    // Small variations in tension shade the existing drape.
                    // Break up straight ridges with the low-frequency weave.
                    float phase=anchor.x*53.+anchor.y*31.+4.86*anchor.z+3.1*wash.x;
                    float fold=.56*sin(phase)+.31*sin(.605*phase+3.9*anchor.z+wash.y*2.43);
                    float strength=nearness*smoothstep(.05,.345,anchor.z)*(1.-.73*abs(ng.z));
                    float ridge=smoothstep(-.71,.67,fold);
                    color*=1.+strength*(.215*(ridge-.54)-.061*(1.-ridge));
                    grainBump+=.00426*strength*ridge;
                }
            }
        }else if(coat){
            // Broad guard hairs run down the barrel and along the tail.
            // The material field supplies sixteen cells per unit before
            // mip filtering, so fine anisotropy survives a gameplay view.
            float3 dir=s.data.w==11.?float3(1.72,6.94,11.9):float3(9.4,10.9,1.48);
            float4 nap=float4(fibre.sample(field,(anchor+.006*wash.xyz)*dir));
            float napValue=.71*(nap.x-.5)+.29*(nap.y-.5);
            color*=1.+reach*(1.08*napValue+.135*stain);
            color=mix(color,dot(color,float3(.26,.62,.12))*float3(1.12,1.,.876),.156);
            grainBump=.000424*nap.x+.000114*nap.z;
            rough=clamp(rough+.129+.32*napValue-.12*stain,.447,.794);
        }else if(s.data.w==10.){
            float4 wrinkles=float4(fibre.sample(field,at*float3(9.45,8.,4.76)));
            color*=1.+(.323*stain+.373*(wrinkles.y-.5)+.17*dent)*reach;
            rough=clamp(rough+.281*(wrinkles.z-.5)-.137*stain,.407,.804);
            grainBump=.00054*wrinkles.y+.000275*pore.x;
        }else if(glazed){
            // Keep painted geometric inlays legible through a fine clear coat.
            color*=1.+reach*(.107*stain+.082*dent);
            grainBump=.000084*wash.y+.000043*pore.y;
            rough=clamp(rough+.035*dent+.069*stain,.127,.319);
        }else if(s.data.w==7.){
            float4 grit=float4(fibre.sample(field,at*float3(25.,12.,21.)));
            color*=1.+reach*(.18*stain+.47*dent+.41*(grit.z-.5));
            grainBump=.00056*grit.y+.00031*pore.z;
        }else if(s.data.w==8.){
            float4 varve=float4(fibre.sample(field,at*float3(.516,.516,5.48)));
            color*=1.+reach*(.254*dent+.204*stain+.159*(varve.y-.5));
            grainBump=.000219*pore.x+.000253*wash.z+.00026*varve.z;
        }else if(s.data.w==5.){
            float4 varve=float4(fibre.sample(field,at*float3(.516,.516,5.48)));
            float scuff=.48*dent+.319*stain+.156*(varve.y-.5);
            color*=1.+reach*scuff*float3(.886,1.043,1.21);
            rough=saturate(rough-.102*scuff);
            grainBump=.000546*pore.x+.00039*wash.z+.00034*varve.z;
        }else{
            color*=1.+reach*(.121*dent+.132*stain);
            grainBump=(.000036+.000205*rough)*pore.z;
        }
    }
    if((flags&65536u)&&dist<81.){
        float4 pat=float4(fibre.sample(field,anchor*(s.extra.y/16.)));
        float4 grain3=float4(fibre.sample(field,anchor*(s.extra.w/16.)));
        float patch=mix(.519,smoothstep(.093,.899,pat.x+(pat.y-.5)*.205),.788);
        float gr=grain3.x-.5;
        color=mix(s.a.rgb,s.b.rgb,patch)*(.986+.63*gr+.175*(pat.y-.5));
        rough=saturate(rough+(pat.y-.5)*.223);
        grainBump=.00142*grain3.x+.00187*pat.x+.00035*pat.z;
        if(flags&1048576u){
            grainBump+=.00218*pat.y+.00241*pat.z;
            color*=mix(float3(.814,.692,.576),float3(1.23,1.136,1.083),pat.z);
        }
    }
    if(s.data.x>=0.){
        uint layer=uint(s.data.x+.5);
        float4 albedo=float4(paint.sample(tile,uv,layer));
        float4 info=float4(detail.sample(tile,uv,layer));
        texColor=albedo.rgb;
        nm=(info.rg*2.-1.)*s.extra.x;
        if((flags&1)==0||s.data.x<36.)rough=mix(rough,info.b,.74);
        else if(layer==42u||layer==43u||(layer>=46u&&layer<=51u))rough=mix(rough,info.b,.16);
        ao*=info.a;
        if(cutoutPass&&(flags&32)){if(albedo.a<.34)discard_fragment();}
        if(cutoutPass&&layer==37u&&(flags&32)){
            if(albedo.a<.51)discard_fragment();
            texColor=mix(float3(.268,.195,.139),texColor,.49);
            rough=.815;
        }
        if(layer==36u){texColor=texColor*float3(.62,.65,.66)+float3(.008,.006,.004);rough=.24;}
        if((flags&16)&&s.data.w>=0.)texColor=mix(texColor,float3(paint.sample(tile,uv,uint(s.data.w+.5)).rgb),s.extra.w);
        if(flags&16){
            // Same fitted stubble mask in both eras. The mask is independent
            // of the walking and vehicle poses, including skin creases.
            float beard=saturate((1.-i.data.x)*1.065);
            texColor*=1.f+float3(.19,-.388,-.267)*saturate(i.data.x-1.f);
            float grain=float(fibre.sample(tile,float3(uv*111.,.47)).r);
            texColor=mix(texColor,float3(.017,.009,.006)*(.46+grain),beard*(.489+.396*grain));
        }
        if(flags&2){
            float4 fabric=float4(fibre.sample(field,anchor*(11./16.)));
            float4 stitch=float4(fibre.sample(field,anchor*(54./16.)));
            texColor=mix(float3(1.),texColor*2.68,.56)*(.936+.195*(fabric.x-.5)+.308*(stitch.x-.5));
            grainBump=.00065*stitch.x;
            // Cloth tension follows the bind mesh, not the camera or gait.
            if(i.anchor.w==1. && dist<13. && (flags&262144u)==0){
                float h=anchor.z;
                float waist=1.-smoothstep(.07,.34,abs(h-1.04));
                float elbow=smoothstep(.115,.36,abs(anchor.y))*smoothstep(.92,1.24,h);
                float phase=56.*h+5.5*anchor.x+3.9*sin(8.7*anchor.y+3.3*anchor.x)+.91*fabric.y;
                float ridge=smoothstep(.26,.994,.51+.32*sin(phase)+.144*sin(2.*phase-.85));
                float tension=saturate(waist+.75*elbow+.26)*(1.-smoothstep(5.,13.,dist));
                texColor*=1.+tension*(.064-.238*ridge);
                grainBump+=.0042*tension*(1.-ridge);
            }
            if((flags&262144u)&&i.anchor.w>.5&&i.anchor.w<1.5){
                float wear=1.-smoothstep(.015,.315,i.data.y+.171*fabric.y);
                texColor*=mix(float3(1),float3(.721,.552,.368),wear);
                // A crease follows the material through a stride, including
                // the bottom edge and the less tightly pulled side of the wrap.
                float h=anchor.z;
                float hem=(1.-smoothstep(.75,1.22,h))*(1.-smoothstep(8.,20.,dist));
                float a=atan2(anchor.y+.004,anchor.x+.0001);
                float phase=19.*a+1.14*sin(5.*a+h*3.1)+.68*sin(4.*a-5.4*h);
                float fold=.55+.317*sin(phase)+.133*sin(phase*2.+1.2);
                float deep=(1.-smoothstep(.15,.64,fold));
                texColor*=1.+hem*(.084-.246*deep+.064*(fabric.y-.5));
                grainBump+=.00364*hem*fold;
            }
        }
        if(flags&131072u){
            float4 weather=float4(fibre.sample(field,anchor*(.94/16.)));
            texColor=mix(float3(1.),texColor*2.66,.445)*(.96+.435*(weather.x-.5));
        }
        if(flags&1024u){
            float a=float(fibre.sample(field,anchor*(.32/16.)).r);
            texColor=mix(float3(.97),texColor*1.74,.227)*(.968+.348*a)*float3(1.,1.078,1.22);
        }
        if(flags&4){
            float w=smoothstep(.31,.73,noise2(p.xy*.224)*.54+i.data.y*.78);
            float2 uv2=p.xy/3.43+float2(.593,.172);
            float3 under=float3(paint.sample(tile,uv2,1).rgb)*float3(1.47,1.13,.756);
            float3 mud=float3(paint.sample(tile,(uv2+.06)*.81,2).rgb)*float3(1.18,.94,.603);
            float patch=noise2(p.xy*2.3);
            float2 n2=float2(detail.sample(tile,uv2,1).rg)*2.-1.;
            nm=mix(n2*1.31,nm,w);
            texColor=mix(mix(under,mud,smoothstep(.24,.73,patch)),texColor*color,w);
            texColor=mix(texColor,float3(.486,.272,.122),.166);
            color=float3(1.);
        }
        if(flags&256){
            float dust=smoothstep(.395,.827,.66*low+.34*grain);
            float3 soil=float3(paint.sample(tile,p.xy/2.14,0).rgb)*float3(.53,.426,.35);
            // Fine aggregate is mostly buried where sand settles. Reduce
            // the high-frequency normal there before evaluating the sun.
            nm*=.68-.32*dust;
            rough=mix(rough,.79,.34+.39*dust);
            texColor=mix(texColor*color*float3(.684,.734,.765),soil,dust*.51);color=1.;
            if(u.params.x>.5 && p.x>286. && p.x<424. && abs(p.y+230.56)<5.13){
                // Worn wheel paths and old, partially filled asphalt joints.
                float across=p.y+230.56;
                float drift=(noise2(float2(p.x*.078,7.2))-.5)*.40;
                float tyre=abs(abs(abs(across-drift)-1.96)-.827);
                float worn=(1.-smoothstep(.055,.29,tyre))*(.29+.71*low);
                float grit=smoothstep(3.32,4.96,abs(across))*(.5+.5*grain);
                float split=abs(fract((p.x+.18*grain+.325*low+.07*across)/9.83)-.5)*9.83;
                float seam=(1.-smoothstep(.006,.034+min(.075,fwidth(p.x)),split))
                        *smoothstep(.25,.54,low)*(1.-smoothstep(10.,32.,dist));
                texColor=mix(texColor*(1.-.235*worn-.43*seam),soil,grit*.36);
                rough=clamp(rough-.133*worn+.069*seam,.48,.94);
                nm*=.83-.169*worn;
            }
        }
        if(flags&2048){
            float tshirt=smoothstep(.542,.599,i.data.y);
            float3 printed=mix(float3(1.),float3(4.21,3.72,3.61)*texColor,s.extra.w*.76);
            texColor=mix(texColor,printed*color,tshirt);color=1.;
        }
        if(flags&4096){
            if(flags&8192){
                // The same aerial sand sample repeated every hundred metres
                // produced a grid in flight. Break that correlation with a
                // rotated long-scale sample, sediment streaks and rough rock.
                float2 q=p.xy;
                float2 x=float2(dot(q,float2(.872,-.49)),dot(q,float2(.49,.872)));
                float3 regional=float3(paint.sample(tile,x/735.+.327,19).rgb);
                float3 wash=float3(paint.sample(tile,(q+.273*x.yx)/268.,19).rgb);
                float2 wind=x*float2(.0103,.0322);
                float3 swirls=float3(fibre.sample(field,float3(wind*.17,.256)).xyz)-.5;
                float3 flecks=float3(paint.sample(tile,x/47.3,1).rgb);
                float dry=clamp((regional.x-.337)*3.38+.42+swirls.x*.55,0.,1.);
                float sepia=.32*(wash.x-.36)+.17*(texColor.x-.36)+.22*swirls.z;
                float3 deposit=mix(float3(.746,.693,.629),float3(1.04,1.038,.982),dry)+sepia;
                deposit*=.878+.468*flecks.x;
                float3 outcrop=float3(paint.sample(tile,(x+71.)/19.22,17).rgb)*float3(2.81,4.48,12.9);
                float bank=smoothstep(.024,.202,1.-abs(ng.z)+.055*(swirls.x+.39)+.13*(.296-wash.g));
                deposit=mix(deposit,outcrop,bank*.79);
                float proximity=1.-smoothstep(22.,194.,dist);
                float3 pebbles=float3(paint.sample(tile,q/3.13,0).rgb)*float3(1.996,2.162,2.45);
                float3 grit=float3(paint.sample(tile,x/5.47+.053,1).rgb)*float3(3.39,5.23,8.85);
                float3 grains=mix(pebbles,grit,clamp(bank*.61+.45*grain,.0,1.));
                texColor=mix(deposit,grains*mix(float3(1.),deposit,.397),proximity);
                float2 fine=float2(detail.sample(tile,q/3.13,0).xy)-.5;
                float2 cuts=float2(detail.sample(tile,x/5.47+.053,1).xy)-.5;
                nm=mix(fine,cuts,bank*.621+.21)*proximity*1.42;
                grainBump=.0038*flecks.x+.0024*swirls.x+.0011;
                // Sand ripples run across the wind. Offset the phase with a
                // curl field and attenuate the full wave above its pixel footprint.
                float band=noise2(x*float2(.32,.86));
                float stains=noise2(x*float2(.173,.039));
                float phase=x.y*17.08+5.36*band+11.7*stains+swirls.y*7.3;
                float aa=1.-smoothstep(.38,2.4,fwidth(phase));
                float crests=(sin(phase)+.27*sin(phase*2.21))*aa;
                float streaks=.13*(band-.5)+.27*(stains-.5)+.074*crests+.127*(grain-.5);
                float3 lightSand=float3(.835,.773,.687);
                float3 ironSand=float3(.621,.417,.309);
                float red=1.-smoothstep(-416.,-343.,p.y+8.*swirls.z);
                float staining=smoothstep(.254,.791,noise2(x*.028)+.38*swirls.x);
                texColor*=mix(lightSand,ironSand,red*(.44+.47*staining))*(1.+streaks);
                nm+=float2(.044,.089)*crests*proximity;
                grainBump+=.003*crests*proximity;
                rough=.838+grain*.072;
            }else texColor=mix(float3(.55),texColor*2.,.57);
        }
    }
    if(u.params.x<.5&&i.mat>=344u&&i.mat<=346u){
        // Attrition exposes reddish aggregate between dune crests.
        float2 st=float2(.792*p.x-.611*p.y,.611*p.x+.792*p.y);
        float scuff=noise2(st*.314)*.61+grain*.39;
        float grit=noise2(p.xy*2.14);
        float weather=.81+.383*scuff+.128*(grit-.5);
        float ochre=1.-smoothstep(-426.,-335.,p.y+scuff*12.);
        float3 worn=mix(float3(.918,.857,.769),float3(.81,.563,.445),ochre);
        float3 flakes=float3(paint.sample(tile,st*.41,1).rgb)*float3(1.813,2.664,4.532);
        float change=smoothstep(.36,.83,grit*.621+.379*scuff);
        texColor=mix(texColor,flakes,.18*change)*weather*worn;
        if(i.mat>=345u){
            // Both the strip and its shoulders use the same diffuse pigment.
            // Drift, partial filling and a shallower secondary wheel track give
            // the chariot ruts a continuous edge across the original triangles.
            color=float3(1.17,.917,.607);
            float lane=i.uv.y+.058*(noise2(p.xy*1.04)-.5)+.035*(grain-.5);
            float depth=smoothstep(.23,.73,scuff*.72+.28*grit);
            float spread=.069+depth*.098;
            float channel=abs(abs(lane)-(.934+.063*scuff));
            float dip=1.-smoothstep(.014,spread,channel);
            float raised=1.-smoothstep(.03,.149,abs(channel-.156));
            float wheel=dip*(.27+.73*depth);
            texColor*=1.-.163*wheel+.044*raised*depth;
            grainBump+=.0054+.00195*raised-.0047*wheel;
        }
        nm+=(float2(detail.sample(tile,st*.41,1).rg)-.5)*(.643+.758*change);
        rough=.897-.112*scuff;
    }
    if(interior&&u.params.x<.5&&s.data.x==7.){
        // Hand-burnished earth wears differently underfoot and on vertical
        // plaster. Keep the albedo in the clay family, using the scanned
        // floor for worn patches and the coarser aggregate near the edges.
        bool floorFace=ng.z>.76&&p.z<2.31;
        float2 st=plane/(floorFace?2.26:2.78);
        float3 aggregate=float3(paint.sample(tile,st*1.24+.14,2).rgb);
        float4 grit=float4(detail.sample(tile,st*1.24+.14,2));
        float3 earth=float3(paint.sample(tile,st,10).rgb);
        float4 patina=float4(detail.sample(tile,st,10));
        float noise=noise2(plane*1.865);
        float2 cracks=float2(detail.sample(tile,st*1.381-.145,8).xy)-.5;
        float chip=smoothstep(.46,.811,noise*.47+.31*grain+.25*(1.-ao)+.114*low);
        float2 ridges=grit.xy-.5;
        if(floorFace){
            color=float3(.348,.214,.113);
            float3 pelt=mix(earth*float3(4.97,8.53,20.41),aggregate*float3(4.76,7.71,15.72),.131+.31*chip);
            texColor=mix(float3(1.),pelt,.874)*(.972+.054*low);
            rough=clamp(.946-.209*ao+.43*(patina.z-.71)+.103*chip,.565,.971);
            nm=(patina.xy-.5)*4.+ridges*(.336+.73*chip)+.265*nm+.35*cracks;
        }else{
            float3 plaster=(flags&65536u)?mix(s.a.rgb,s.b.rgb,.518)*float3(.804,.984,1.364):s.a.rgb*float3(.255,.215,.177);
            color=plaster;
            float3 dye=texColor*float3(5.44,8.91,21.85);
            if(flags&131072u)dye=float3(paint.sample(tile,uv,7).rgb)*float3(5.51,9.27,22.11);
            float tide=1.-smoothstep(1.96,2.51,p.z-.17*grain-.16*low);
            float stain=chip*.21+tide*.088;
            texColor=mix(mix(float3(1.),dye,.903),aggregate*float3(4.21,6.27,12.64),stain);
            texColor*=1.-.086*tide;
            rough=.885+.03*grain;
            nm=nm*.872+ridges*(.18+chip*.438)+cracks*.576;
        }
        grainBump=.00062*grit.y+.00031*patina.x;
    }
    bool gilded=(flags&4194304u)!=0;
    if(gilded){
        // This is a metal sheet over the existing stone, not a light.
        // Disrupt a perfect mirror at the scales of the leaf and the burnisher.
        float3 macro=float3(fibre.sample(field,anchor*.489).xyz)-.5;
        float3 fine=float3(fibre.sample(field,anchor*6.31).xyz)-.5;
        grainBump=.00065+.00046*macro.x+.00016*fine.y;
        rough=clamp(rough+.125*macro.z+.095*fine.x,.18,.435);
        n=normalize(n+(.028*macro+.017*fine)*(1.-smoothstep(12.,96.,dist)));
        color*=1.+.104*macro.z+.09*fine.y;
        ao=mix(1.,ao,.66);
    }else if(i.anchor.w==6.f){
        // Eroded blocks, dressed casing and granite use Blender's distinct
        // pigments. Vary the response to directional light at three scales.
        bool dressed=(flags&1024u)!=0;
        bool red=s.a.g<.53*s.a.r && s.a.r>.17;
        float3 powder=float3(fibre.sample(field,anchor*float3(.036,.037,.052)).xyz)-.5;
        float3 veins=float3(fibre.sample(field,anchor*float3(.169,.167,.284)).xyz)-.5;
        float smoothStone=dressed?.53:1.;
        float fine=1.-smoothstep(42.,159.,dist);
        if(dressed){
            // Keep the sun-facing limestone below the filmic shoulder.
            color*=float3(.862,.837,.783);
            nm*=.23;
            texColor=mix(float3(.968),texColor,.38);
        }else if(red){
            // Account for dusty sky fill without removing the rose tint.
            color=color*float3(.864,1.247,1.478)+float3(.044,.056,.053);
            texColor=mix(float3(.95),texColor,.54);
            nm*=.63;
        }else if(s.data.x==17.){
            color=mix(color,float3(.626,.451,.287),.38)*float3(1.05,1.157,1.241);
            texColor=mix(float3(.97),texColor,.69);
        }
        // Avoid baking the seams of another masonry pattern onto the
        // geometric blocks. Use calibrated normal and porosity channels.
        if(fine>0. && (flags&4096u || dressed)){
            float2 rockUV=float2(.81*plane.x-.586*plane.y,.586*plane.x+.81*plane.y)/1.863+float2(.57,.149);
            float4 chips=float4(detail.sample(tile,rockUV,8u));
            float2 dn=chips.xy*2.-1.;
            nm+=float2(.81*dn.x+.586*dn.y,.81*dn.y-.586*dn.x)*smoothStone*fine*(red?.51:.96);
            float3 pores=float3(fibre.sample(field,anchor*.983).xyz);
            float m=veins.x*.524+veins.y*.213+(pores.y-.5)*.683;
            texColor*=clamp(1.+m*smoothStone*fine,.58,1.46);
            rough=mix(rough,clamp(chips.z+.157*veins.z,.53,.98),.54);
        }
        color*=1.+smoothStone*(.28*powder.x+.22*powder.y);
        ao=mix(1.,ao,dressed?.57:.84);
    }
    if((flags&524288u)&&dist<17.){
        float2 f=plane*253.;f.x+=step(.5,fract(f.y*.5))*.5;
        float scale=sin(f.x*6.283)*cos(f.y*5.114);
        color*=.984+.085*scale;grainBump=.00037*scale;
        rough=clamp(rough*.794,.21,.79);
    }
    if(paintFaces){
        // Carry the muted mulberry facing from the tailored portrait into the
        // modern walk cycle. The button, buttonholes and seam keep separate IDs.
        if(u.params.x>.5 && i.anchor.w==1. && i.mat==742u && craft && s.data.w==3.){
            color=mix(color,float3(.116,.052,.095),.77);
        }
        // Mipmapped, rest-space folds and seams for each fitted cotton shirt.
        // Mask distinguishes the actor's matching denim in the same material.
        if(i.anchor.w==1. && u.params.x>.5 && dist<9. && handwork.get_width()>1 &&
            ((i.mat==554u&&i.data.y>.53)||i.mat==712u||i.mat==722u||i.mat==732u||i.mat==742u||i.mat==743u)){
            float eyeHeight=(i.mat==722u?1.58656:i.mat==732u?1.70927:i.mat>=742u?1.60807:1.66132);
            float2 cuff=float2(.5+anchor.y/.704,(anchor.z-eyeHeight+.885)/.87);
            float2 uvThread=float2(anchor.y+anchor.x*.34,anchor.z+anchor.x*.075)/.224;
            float4 tailored=float4(handwork.sample(field,cuff,4))*255.;
            float4 warpThread=float4(handwork.sample(field,uvThread,5))*255.-128.;
            float local=1.-smoothstep(2.1,9.,dist);
            float textile=1.-smoothstep(2.,4.5,dist);
            float factor=tailored.r/150.*(tailored.a/128.)+dot(warpThread.rg,float2(.00416,.00112))*textile;
            texColor*=1.+local*(clamp(factor,.54,1.56)-1.);
            if(i.mat==554u){
                float dye=dot(color*texColor,float3(.23,.65,.12));
                texColor=mix(texColor,mix(color*texColor,float3(dye),.247)/max(color,float3(.001)),local);
                color*=mix(float3(1.),float3(.91,.846,.819),local);
            }
            color+=local*max(0.,tailored.b-128.)*.00018;
            grainBump+=.006*local+local*((tailored.g-128.)*.000038+warpThread.b*.0000039*textile);
            rough=mix(rough,clamp(.792+warpThread.a*.00152,.67,.92),local);
        }
        // Cognac leather, beeswax piping and linen stitches on the walking cast.
        // Use bind-space fibres so the grain moves with the shoulder.
        if(u.params.x>.5 && i.anchor.w==1. && i.mat>=541u && i.mat<=544u && dist<12.){
            float reach=1.-smoothstep(3.,12.,dist);
            float3 fibreUV=anchor*float3(1.28,2.52,2.04);
            float speck=float(fibre.sample(field,fibreUV).g);
            float fine=float(fibre.sample(field,fibreUV*3.14).b);
            float wear=saturate(.64*speck+.36*fine);
            float linenMask=i.mat==543u?1.:0.;
            rough=mix(rough,mix(.697-.23*wear,.743,linenMask),reach);
            texColor*=mix(float3(1.),float3(.864,.787,.715)*(.79+.34*wear),reach*(1.-.48*linenMask));
            grainBump=(.00054*speck+.00027*fine)*reach;
        }
        if((flags&16)&&dist<19.){
            // Fine breakup is anchored in bind coordinates. Keep it still as
            // the animated shoulders turn instead of swimming in world space.
            float stain=float(fibre.sample(field,anchor*1.36).r)-.5;
            float pores=float(fibre.sample(field,anchor*9.82).g)-.5;
            float fine=1.-smoothstep(1.9,8.,dist);
            // Band-limited oil film and a warmer, low-frequency layer remain
            // attached to the bind pose. Preserve the fitted stubble and iris maps.
            float oil=(.52+.48*stain)*fine;
            rough=clamp(.569+stain*.184+pores*.137*fine-.12*oil,.382,.757);
            float warmMask=saturate(.38+.71*stain+.18*pores);
            texColor*=mix(float3(.892,1.005,1.057),float3(.949,.973,.976),warmMask)*
                (.979+.091*stain+.105*pores*fine);
            grainBump=(.5+.44*pores+.17*stain)*.00052*fine;
            if(u.params.x>.5&&i.mat==733u){
                // Retain the photographed neutral midtone under direct skylight.
                texColor*=mix(float3(1.),float3(.753,.703,.703),1.-smoothstep(5.,19.,dist));
            }
            if(i.anchor.w==1. && dist<7.6 && handwork.get_width()>1){
                // The two wardrobes use different material lists and heights.
                // Locate the cheek planes from the original bind-pose eye centres.
                bool city=u.params.x>.5;
                uint role=city?(i.mat==696u?0u:i.mat==713u?1u:i.mat==723u?2u:i.mat==733u?3u:4u):
                               (i.mat==509u?0u:i.mat==528u?1u:i.mat==538u?2u:i.mat==550u?3u:4u);
                if(role<4u){
                    float3 eye=role==0u?float3(.16457,.00387,1.66132):role==1u?float3(.16172,.00376,1.58656):
                               role==2u?float3(.16440,.00380,1.70927):float3(.16217,.00376,1.60807);
                    eye.z-=city?0.:eye.z*.004;
                    float3 q=anchor-eye;
                    float2 at=float2(.5+(q.y-.017*q.x)/.218,(q.z+.132)/.251);
                    float reach=smoothstep(-.067,-.022,q.x)*smoothstep(-.132,-.093,q.z)*
                        (1.-smoothstep(.072,.099,q.z))*(1.-smoothstep(.067,.092,abs(q.y)))*(1.-smoothstep(2.,7.6,dist));
                    float4 tissue=float4(handwork.sample(field,at,role))*255.;
                    texColor*=mix(float3(1.),tissue.rgb/150.,reach);
                    grainBump+=.001+reach*(tissue.a-128.)*.0000058;
                    rough=clamp(rough-reach*saturate((tissue.r-tissue.g)*.008)*.23,.368,.822);
                }
            }
        }
        if(i.anchor.w==1. && dist<4.){
            bool city=u.params.x>.5;
            bool pupil=i.mat==(city?704u:517u);
            bool iris=city?((i.mat>=705u&&i.mat<=707u)||(i.mat>=719u&&i.mat<=721u)||(i.mat>=729u&&i.mat<=731u)||
                           (i.mat>=739u&&i.mat<=741u)):((i.mat>=518u&&i.mat<=520u)||(i.mat>=535u&&i.mat<=537u)||
                           (i.mat>=545u&&i.mat<=547u)||(i.mat>=559u&&i.mat<=561u));
            if(pupil||iris){
                float weight=1.-smoothstep(2.,4.,dist);
                float flecks=float(fibre.sample(field,anchor*17.84).y);
                color*=mix(1.,pupil?.62:.736+.59*flecks,weight);
                rough=mix(rough,pupil?.233:.294,weight);
            }
        }
    }
    n=surfaceNormal(n,p,uv,nm);
    // Cycles samples baked from three physical relief meshes. Seamless, in
    // world units; blend out high frequencies before they shimmer in motion.
    bool oldRoad=u.params.x<.5&&i.mat>=344u&&i.mat<=346u;
    bool aggregate=oldRoad||(flags&256u)!=0u||(flags&4u)!=0u||((flags&8192u)!=0u&&i.anchor.w==8.f);
    bool chalk=(i.anchor.w==6.f&&!gilded)||(interior&&s.data.x==7.)||(u.params.x<.5&&(i.mat==347u||i.mat==348u));
    if(dist<52.&&(aggregate||chalk)){
        uint idx=chalk?2u:((flags&256u)!=0u?1u:0u);
        float close=1.-smoothstep(10.,52.,dist);
        float2 q=plane/(idx==1u?5.71:4.28);
        float2 curl=float2(low-.5,grain-.5);
        float4 heightMap=float4(relief.sample(tile,q+.004*curl,idx));
        float2 bump=(heightMap.xy-.5)*float2(1.724);
        float contrast=(heightMap.z-(idx==0u?.610:idx==1u?.634:.602));
        float strength=(idx==2u?.553:idx==1u?.895:.918)*close;
        float3 du=an.z>.595?float3(bump,0.):(an.x>an.y?float3(0.,bump):float3(bump.x,0.,bump.y));
        n=normalize(n+(du-n*dot(n,du))*strength);
        texColor*=max(.4,1.+strength*contrast*(idx==0u?1.76:1.34));
        rough=clamp(rough+(heightMap.w-.51)*strength*.23,.1,.977);
    }
    if(i.anchor.w==6.f&&!gilded){
        // Vary the limestone through the courses on distant casing stones,
        // retaining the author's carved block edges in close views.
        float2 stoneXY=abs(ng.x)>abs(ng.y)?p.yz:p.xz;
        float course=floor(stoneXY.y*.82);
        float2 cell=float2(floor(stoneXY.x*.459+fract(course*.58)),course);
        float grainScale=1.-smoothstep(.22,1.,fwidth(stoneXY.y));
        float block=(hash21(cell)-.5)*grainScale;
        float dust=noise2(stoneXY*float2(.13,.038))-.5;
        float salt=noise2(stoneXY*float2(.64,.2))-.5;
        float pattern=.129*block+.152*dust+.078*salt;
        if((flags&1024u)!=0u)texColor*=float3(.787,.737,.663)*(1.+pattern);
        else texColor*=1.+pattern*.66;
    }
    if(grainBump>0.&&dist<26.){
        float3 a=dfdx(p),b=dfdy(p);
        float3 r=cross(b,n),s=cross(n,a);
        float det=dot(a,r);
        float3 gradient=sign(det)*(dfdx(grainBump)*r+dfdy(grainBump)*s);
        float scale=rsqrt(max(1.e-22,dot(gradient,gradient)*4.+det*det));
        n=normalize(n-gradient*scale*(1.-smoothstep(9.,26.,dist)));
    }
    color*=texColor*((flags&16)?1.f:i.data.x)*(1.+(fac*2.-1.)*s.extra.z);
    // Dust accumulates on the lower clear coat in vehicle-local space.
    // The moving cab retains its finish through turns. Skip glass, lamps,
    // wheels, chrome, instruments and the darker trim.
    bool lacquer=i.anchor.w==3.f&&flags==0&&rough<.34&&metal>.11&&metal<.49&&color.g>.074;
    if(lacquer){
        float dust=1.-smoothstep(.09,.937,anchor.z+.143*(grain-.5));
        color*=mix(float3(.913,.94,.969),float3(.666,.574,.46),dust);
        rough=mix(rough,.474,dust*.74);
    }
    if(i.anchor.w==7.f&&u.params.x>.5){
        if(flags&2097152u){
            // Granite relief: the readable contour comes from actual cut
            // stone. Modest grazing sheen separates raised and recessed planes.
            float veins=float(fibre.sample(field,p*1.17).g);
            color*=float3(1.049,1.276,1.431)*(.928+.133*veins);
            rough=clamp(rough*.719,.38,.72);
        }else{
            float bleach=smoothstep(2.,23.,p.z);
            color*=mix(float3(.91,1.013,1.211),float3(.959,1.12,1.291),bleach);
        }
    }
    if(u.params.x<.5 && (i.anchor.w==2. || i.anchor.w==0.) && p.z<.52 && p.z>-.13){
        // Damp wood at the river line, with irregular capillary rise.
        float wet=1.-smoothstep(.035,.35,p.z-.082*grain-.062*low);
        color*=1.-.39*wet;rough=mix(rough,.252,wet*.77);
    }
    if(i.anchor.w==2. && p.z>1.2 && color.r>.35 && color.g>.28){
        float warp=sin(anchor.z*12.1+anchor.x*2.+5.3*anchor.y+.67*sin(anchor.z*3.35));
        color*=.967+.064*warp+.035*grain;
    }
    rough=clamp(rough,.09,.96);
    float vis=visibility(p,ng,u,nearSun,farSun);
    // Fill the distant end of the two moving cascades with world-space,
    // time-specific shadows baked from the actual plateau triangles.
    if((flags&8192u)!=0&&i.anchor.w==8.f&&plateau.get_width()>1){
        constexpr sampler landSampler(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear,max_anisotropy(4));
        float2 grid=(p.xy-float2(-1344.,-928.))/2048.;
        float2 border=min(grid,1.-grid);
        float inMap=smoothstep(.001,.039,min(border.x,border.y));
        float4 sunlit=float4(plateau.sample(landSampler,grid));
        float direct=u.params.y<.5?sunlit.r:(u.params.y<1.5?sunlit.g:sunlit.b);
        float4 q=u.farSun*float4(p,1.);
        float side=max(abs(q.x),abs(q.y));
        float blend=smoothstep(.713,.94,side);
        if(q.z<.01||q.z>.993)blend=1.;
        vis=mix(vis,direct,inMap*blend);
        ao*=1.-(.728*(1.-sunlit.w))*inMap;
    }
    float nl=dot(n,light);
    float ndv=saturate(dot(n,V));
    constexpr sampler probeSampler(coord::normalized,address::clamp_to_edge,filter::linear);
    float3 q=(p+ng*.221+V*.116-u.probeOrigin.xyz)*u.probeScale.xyz;
    float3 edge=min(q,1.-q);
    float valid=saturate(min(edge.x,edge.y)*59.)*saturate(edge.z*16.);
    float4 transferSample=transfer.sample(probeSampler,q);
    float4 dir=moments.sample(probeSampler,q)*2.-1.;
    float skyFraction=saturate(transferSample.x+dot(dir.xy,n.xy)*.53);
    float groundLight=u.params.y<.5?transferSample.y:transferSample.z;
    float lower=u.params.y<.5?dir.z:dir.w;
    float groundFactor=saturate(.63+.79*lower*n.z);
    float3 warm=mix(u.bounce.rgb,u.ambient.rgb,saturate(n.z*.5+.5));
    float3 diffuseSky=u.ambient.rgb*(.104+.92*skyFraction)*(.582+.433*n.z);
    float3 indirect=groundLight*u.beam.rgb*groundFactor*float3(.76,.626,.512);
    float3 cavity=u.bounce.rgb*(.12+.21*skyFraction)*(.97-.64*n.z);
    float probeObscurance=transferSample.a;
    float3 scattered=diffuseSky+indirect+cavity;
    // Approximate higher diffuse bounces from sunlit mud plaster and sand.
    float sheltered=(1.-skyFraction)*(1.-saturate(probeObscurance-.86));
    scattered+=u.bounce.rgb*sheltered*(.223+.289*probeObscurance);
    scattered+=u.beam.rgb*float3(.009,.007,.004)*sheltered;
    warm=mix(warm,scattered,valid);
    ao*=mix(1.f,.25+.75*probeObscurance,valid);
    if(i.anchor.w==6.f){
        float openness=.5+.5*ng.z;
        float3 bounced=u.beam.rgb*float3(.081,.069,.048);
        warm+=mix(bounced,u.ambient.rgb*.48,openness)*.51;
    }
    if(i.anchor.w==7.f){
        // Shadow-side skylight from the open rim of the enclosure.
        float skylight=.5+.5*dot(n,float3(.204,-.704,.68));
        warm*=mix(.822,1.23,skylight);
        if(flags&2097152u)warm+=u.ambient.rgb*(.071+.52*skylight);
    }
    float3 diff=color*(1.-metal);
    bool cloth=(flags&2050u)||(craft&&s.data.w==3.);
    float f0=cloth?.012:coat?.018:craft&&s.data.w==10.?.022:.031;
    if(i.anchor.w==1.f&&flags==0&&metal>.01&&metal<.06&&rough>.61){
        // The darker sculpted hair underneath the fine alpha cards.
        f0=.013;rough=max(rough,.753);
    }
    float3 spec=mix(float3(f0),color,metal);
    float ndl=max(0.f,nl);
    if(flags&16){
        ndl=saturate((nl+.138)/1.138);
        // A wider red terminator suggests shallow transmission without
        // lifting the whole head or copying the direct highlight.
        float scatter=(saturate((nl+.34)/1.34)-ndl)*vis;
        warm+=float3(.59,.215,.115)*scatter*u.beam.rgb;
        // Preserve cheek and nose detail in full desert sun. This scales
        // the direct beam only; shade and individual pigments stay intact.
        ndl*=.564;
        spec*=.583;
        float edgeGlow=powr(saturate(1.-ndv),3.)*saturate(-nl)*vis;
        warm+=u.beam.rgb*float3(.149,.041,.023)*edgeGlow;
    }
    if(u.params.y<1.5){
        warm=mix(warm,mix(u.bounce.rgb,u.ambient.rgb,n.z*.5+.5)*float3(1.17,1.06,.98),.094);
        if(flags&16){
            // Preserve facial planes under an awning. The key follows the
            // visible sky hemisphere rather than the viewing direction.
            float wrap=saturate(.48+.52*n.z+.27*nl);
            warm*=(float3(1.156,1.28,1.437)+.168*(1.-vis))*(.764+.48*wrap)*(1.-.239*vis);
            float head=smoothstep(.727,.813,i.data.y)*(1.-smoothstep(.912,1.,i.data.y));
            float fill=1.-smoothstep(.05,.61,vis*ndl);
            warm+=head*fill*float3(.091,.099,.114)*(.3+.72*skyFraction);
        }
        if(flags&1048576u)warm*=1.31;
        if(coat)warm*=1.+(.212+.192*saturate(n.z))*(1.-vis);
        if(flags&4)warm*=.855;
        if(flags&8)warm*=1.21;
    }
    if((flags&2)&&s.data.x==3.f){
        bool worn=i.anchor.w>.5&&i.anchor.w<1.5;
        warm*=worn?1.34:1.18;
        if(worn)warm*=1.+.21*dot(n,float3(-.47,.759,.44));
    }
    float shade=u.params.y<1.5?.74:.86;
    float3 radiance=diff*(warm*mix(shade,1.,vis)*ao+u.beam.rgb*(vis*ndl));
    if(i.data.y < -2.5&&i.data.y> -3.5&&(!(flags&16u)&&!(flags&32u))&&((flags&2u)||(flags&2048u)||((flags&8388608u)&&s.data.w==3.))) color=mix(color,float3(.023,.397,.516)*(.51+color.g),.819);
    if((flags&16u)||cloth||coat){
        // Broad response of backlit linen fibres and skin on silhouettes.
        float rim=powr(1.-ndv,2.78)*saturate(.32+.78*dot(-V,light));
        float3 sheen=cloth?diff*.28+.029:coat?diff*.206+.021:diff*.164+.016;
        radiance+=u.beam.rgb*sheen*rim*ao*(.18+.82*vis);
    }
    float3 R=reflect(-V,n);
    constexpr sampler filteredLight(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear);
    float3 sky=float3(lighting.sample(filteredLight,octEncode(R)*.5+.5,level(rough*rough*4.67)).rgb);
    float fresnel=powr(1.f-ndv,5.f);
    if(gilded){
        // The cap overlooks a desert, not a black studio floor. Complement
        // the filtered sky with the reddish return from the lower hemisphere.
        float3 dune=u.bounce.rgb*.69+u.beam.rgb*float3(.285,.207,.116);
        // Include rough-sky multiple scattering. A sharp blue sample alone
        // makes the yellow face go green on the side opposite the sun.
        float3 vault=mix(sky,dot(sky,float3(.24,.67,.09))*float3(1.06,1.,.91),.62);
        float3 horizon=mix(dune,vault,smoothstep(-.27,.07,R.z));
        float3 env=mix(horizon,warm,.116);
        env+=float3(.255,.18,.071)*u.beam.rgb*powr(saturate(1.-abs(R.z)),8.);
        env+=u.ambient.rgb*float3(.38,.21,.065);
        radiance+=env*(spec+(1.-spec)*fresnel)*(1.-rough*.39)*ao;
        radiance+=u.beam.rgb*spec*vis*(.093*ndl+.14*powr(saturate(dot(R,light)),9.5));
    }else{
        // Rough surfaces cannot carry a sharp, white horizon reflection.
        // Keep smooth metals bright, with fibre sheen evaluated separately.
        float3 f90=max(float3(1.-rough),spec);
        radiance+=sky*mix(spec,f90,fresnel)*(1.-rough*.84)*ao*(.22+.20*mix(1.f,skyFraction,valid));
        if(lacquer){
            // Separate clear-coat reflection from the tinted paint. Reuse
            // the existing filtered environment, including the lower hood.
            float open=smoothstep(-.12,.41,R.z)*mix(1.,skyFraction,valid);
            float3 reflected=mix(warm*.34,sky,open);
            float coatWeight=saturate((.48-rough)*4.)*(.04+.81*fresnel)*ao;
            radiance=mix(radiance,reflected,coatWeight);
        }
    }
    radiance+=specular(n,V,light,spec,rough)*u.beam.rgb*vis;
    if(s.data.x==36.){
        float glint=powr(saturate(dot(R,normalize(float3(.27,-.73,.54)))),252.);
        radiance=radiance*.74+glint*(u.ambient.rgb+.3*u.beam.rgb);
    }
    if(interior){
        // Irradiance is linear and integrated over two diffuse reflections.
        // Distinct aperture and luminaire paths permit a live time change.
        float3 window=u.params.y<.5?float3(1.,.928,.841):
                      u.params.y<1.5?float3(.47,.235,.132):float3(.008,.016,.028);
        float3 bulb=u.params.x>.5?float3(1.,.85,.69)*(u.params.y<.5?.91:u.params.y<1.5?.88:.75):
                    float3(.797,.326,.107)*(u.params.y<.5?0.:u.params.y<1.5?.324:1.);
        float3 transferRoom=i.uv.x*window+i.uv.y*bulb;
        radiance+=diff*transferRoom*(.46+.54*ao);
        if(glazed||metal>.32){
            float edge=powr(1.-ndv,4.);
            radiance+=transferRoom*ao*(.213+.74*edge)*mix(spec,float3(1.),edge);
        }
    }

    if(flags&10)radiance+=color*(.039+.147*saturate(-nl))*vis*u.beam.rgb;
    if(flags&65536u)radiance+=diff*warm*.259;
    if(flags&1048576u)radiance+=diff*warm*.75;
    if(paintRiver&&(flags&64)){
        float t=u.eye.w;
        float3 fieldWind=float3(p.xy*.118,t*.031);
        float4 rolling=float4(fibre.sample(field,fieldWind*.44));
        float4 ripple=float4(fibre.sample(field,fieldWind*float3(1.84,2.21,1.)));
        float2 offset=rolling.xy-.5;
        float2 waveNormal=-waves(p.xy+offset*.83,t)*.473+(ripple.xy-.5)*.16+offset*.113;
        float wake=0.,lisere=0.;
        for(int j=0;j<int(u.weather.z);j++){
            float4 boat=u.hull[j];float2 d=p.xy-boat.xy;
            if(dot(d,d)>297.)continue;
            float size=length(boat.zw);
            float2 fwd=boat.zw/max(.01,size),side=float2(-fwd.y,fwd.x);
            float2 projection=float2(dot(d,fwd),dot(d,side));
            float width=size<.42?2.19:1.57;
            float2 outline=projection/(float2(7.68,width)*size);
            float boundary=length(outline)-1.;
            if(boundary<-.37||boundary>2.92)continue;
            float2 contour=normalize((outline.x*.213)*fwd+outline.y*side+float2(.001));
            float distance=boundary*(width+.71*abs(outline.x))*size;
            float r=abs(distance);
            float oscillation=sin(10.33*r-3.63*t+rolling.x*2.43);
            waveNormal+=contour*((.032*oscillation+.018*offset.x)*exp(-r*1.435));
            // Preserve calm water when moored. The fine, broken contact line
            // is shaded below using a cross-current, advected noise field.
            wake=max(wake,exp(-10.54*r)*(.22+.39*rolling.x));
            lisere=max(lisere,exp(-1.56*max(distance,0.f)));
        }
        float froth=0.,swirl=0.;
        if(u.wakeData.w>0.&&distance_squared(p.xy,u.track[0].xy)<196.){
            for(int j=0;j<int(u.wakeData.w);j++){
                float4 tap=u.ripples[j];float2 path=p.xy-tap.xy;
                float d2=dot(path,path);if(d2>2.56)continue;
                float d=sqrt(.0001+d2);
                float age=max(0.,tap.z);
                float delta=d-.079-age*.94+.043*offset.x;
                float power=tap.w*(1.-smoothstep(.02,1.34,age));
                float arc=power*exp2(-abs(delta)*(tap.z<0.?11.2:5.9));
                float rate=tap.z<0.?2.3*t:age*4.4;
                waveNormal+=(path/d)*arc*(.118*sin(delta*39.-rate)+.037);
                swirl=max(swirl,arc*(tap.z<0.?.94:.87*exp2(-4.4*age)));
            }
        }
        if(u.wakeData.x>=2.&&distance_squared(p.xy,u.track[0].xy)<u.wakeData.z){
            // A finite ribbon swept along the real trajectory. Interpolate age
            // at the nearest point, so turning does not rotate old foam.
            float best=1.e6,age=0.,power=0.;
            float2 crossDir=float2(0.,1.);
            for(int k=1;k<int(u.wakeData.x);k++){
                float4 a=u.track[k-1],b=u.track[k];
                float2 edge=b.xy-a.xy,fromA=p.xy-a.xy;
                float d2=dot(edge,edge);
                if(d2<1.e-5)continue;
                float s=saturate(dot(fromA,edge)/d2);
                float2 lateral=fromA-edge*s;float r2=dot(lateral,lateral);
                if(r2<best){
                    best=r2;age=max(0.,t-mix(a.z,b.z,s));power=mix(a.w,b.w,s);
                    crossDir=lateral*rsqrt(.0001+r2);
                }
            }
            float rippled=sqrt(best)+.17*offset.x+.075*(ripple.z-.5);
            float width=u.wakeData.y;
            float wing=width*.84+age*(.84+.81*power);
            float ridge=rippled-wing;
            float life=power*(1.-smoothstep(.45,2.68,age))*(1.-smoothstep(22.,65.,dist));
            float line=exp2(-abs(ridge)*4.66)*life;
            float shear=life*(1.-smoothstep(0.,max(.21,wing),rippled))*.43;
            float train=sin(ridge*15.8-age*5.51+rolling.x*3.);
            waveNormal+=crossDir*(.099*train*line)+(.24*shear+.147*line)*(ripple.xy-.5);
            froth=saturate(line*(.76+.21*train)+shear*(.74+.41*crossDir.x*offset.x));
        }
        float shore=1.-smoothstep(1.,6.5,abs(p.y+231.6));
        float breaker=shore*powr(saturate((rolling.x-.48)*2.18),3.1);
        waveNormal+=shore*float2(.004,.036)*sin(p.y*17.7+8.83*rolling.x+t*2.57);
        float whiteNoise=smoothstep(.036,.27,max(length(dfdx(p.xy)),length(dfdy(p.xy))));
        float crossSwell=cos(dot(p.xy,float2(.89,.37))+.96*t+2.*offset.y);
        float3 capillary=float3(fibre.sample(field,float3(p.x*.61+t*.11,p.y*.94-.092*t,.37)).xyz);
        waveNormal=waveNormal*(.88-.59*whiteNoise)+float2(.019,.012)*crossSwell;
        waveNormal+=(capillary.xy-.5)*.034*(1.-smoothstep(4.,35.,dist));
        float2 pier=abs(abs(p.xy-float2(362.,-225.98))-float2(.997,1.825));
        float waveD=length(pier);
        float circular=sin(24.*waveD-t*5.2+rolling.x)*exp(-2.5*waveD);
        waveNormal+=.059*circular*normalize(pier+.002)*sign(p.xy-float2(362.,-225.98));
        n=normalize(float3(waveNormal,1.));R=reflect(-V,n);
        float3 above=atmosphere(R,u,false,skyDome(R,dome,1.31));
        float f=.033+.919*powr(1.-saturate(dot(n,V)),4.75);
        float sunAngle=saturate(dot(light,R));
        float specSun=.78*powr(sunAngle,814.)+.027*powr(sunAngle,75.);
        float3 environment=above;
        if(u.weather.y>.5&&u.weather.x<.5){
            float4 q=u.reflected*float4(p.xy,0.,1.);
            float2 sampleHere=q.xy*float2(.5,-.5)/max(.001,q.w)+.5;
            float a=saturate(u.eye.z*.081)+.14;
            sampleHere+=float2(dot(u.right.xy,n.xy)*.063,dot(u.aim.xy,n.xy)*.244+offset.x*.017)*(.67+a*.38);
            constexpr sampler waterTap(filter::linear,address::clamp_to_edge,coord::normalized);
            float4 reflected=float4(reflection.sample(waterTap,sampleHere));
            environment=reflected.rgb+(1.-saturate(reflected.a))*above;
        }
        float3 body=mix(float3(.060,.137,.101),float3(.175,.154,.067),saturate(.124+.551*shore+.371*offset.x));
        environment*=mix(float3(.91,.91,.71),float3(.86,.91,.928),smoothstep(.1,.8,f));
        body=mix(body,float3(.068,.121,.083),.39);
        float3 scatteredWater=body*(.581+.34*rolling.y+.089*crossSwell)*(u.ambient.rgb+.155*u.beam.rgb*vis);
        radiance=mix(scatteredWater,environment*float3(.872,.931,.958),saturate(.018+f*.962))+
              (vis*(u.params.y>1.5?26.:6.1))*u.beam.rgb*specSun+breaker*.14*u.ambient.rgb;
        radiance*=1.-.56*lisere;
        // Rotated scales avoid the square texel pattern visible close to the
        // stern. Blend by coverage rather than adding white light at night.
        float crest=saturate(max(swirl,froth)+.49*wake);
        if(crest>.004){
            float2 flow=p.xy+float2(-.133,.057)*t+.094*offset+.038*(ripple.xy-.5);
            float2 turn=float2(dot(flow,float2(.76,.65)),dot(flow,float2(-.65,.76)));
            float mip=whiteNoise*3.9;
            float3 suds=float3(fibre.sample(field,float3(turn*float2(.72,.56),t*.053),level(mip)).xyz);
            float3 dust=float3(fibre.sample(field,float3(flow*float2(1.51,1.36),-t*.092),level(mip+.26)).xyz);
            float bubbles=smoothstep(.318,.703,dot(suds,float3(.31,.22,.09))+dot(dust,float3(.07,.14,.17)));
            float3 aerated=(u.ambient.rgb*.69+u.beam.rgb*.32*vis)*float3(.81,.94,.91);
            radiance=mix(radiance,aerated,saturate(crest*(.079+.89*bubbles)));
        }
    }
    if(flags&128||flags&512){
        radiance=mix(radiance,sky*(.28+.51*fresnel),.59);
        if((flags&128)&&u.params.y>.5&&hash21(floor(p.xz*float2(.39,.322)))>.46)
            radiance+=float3(1.2,.705,.246)*(.51+.33*grain);
    }
    if(flags&16384){
        float power=u.params.y<.5?.075:(u.params.y<1.5?.54:1.);
        if(u.signals.x>.5&&u.params.x>.5){
            if(i.mat==532u||i.mat==531u)power+=u.signals.y*1.44;
            if(i.mat==527u&&anchor.x<0.)power=.011+u.signals.z*1.38;
        }
        if(flags&32768)power*=1.5+.2*sin(13.*u.eye.w+p.x);
        radiance+=color*power*s.extra.y;
    }
    if(u.weather.w>.5){
        int2 cell=int2((p.xy-u.lightGrid.xy)*u.lightGrid.z);
        if(all(cell>=0)&&all(cell<int(u.lightGrid.w))){
            device const TileSources&tileLights=buckets[cell.y*int(u.lightGrid.w)+cell.x];
            constexpr sampler occlude(coord::normalized,address::clamp_to_edge,filter::linear);
            for(int j=0;j<int(tileLights.count);j++){
                Focus l=lamps[tileLights.lamp[j]];float3 to=l.pt.xyz-p;
                float d2=dot(to,to);if(d2>=l.pt.w*l.pt.w||d2<.00001)continue;
                float d=sqrt(d2);float3 L=to/d;
                float fall=saturate(1.-d2/(l.pt.w*l.pt.w));
                bool areaLight=l.light.w>=10.;
                float k=fall*fall/((areaLight?.15+l.shape.x*l.shape.x*1.32:.094)+d2);
                if(l.axis.w> -1.){
                    float cone=dot(-L,l.axis.xyz);
                    float angle=smoothstep(l.axis.w,min(1.f,l.axis.w+.74),cone);
                    if(l.light.w==6.)angle*=smoothstep(.972,.999,cone)*2.17;
                    if(l.shape.w< -2.5){
                        // A cutoff above the horizon keeps the cabin and sky dark.
                        float beam=l.axis.w>.8?smoothstep(-.04,.084,L.z):1.;
                        k*=beam*angle;
                    }else k*=mix(.027,1.,angle);
                }
                if(k<.00057)continue;
                if(l.shape.y>=0.){
                    float2 st=octEncode(-L)*.5+.5;
                    float delta=.32/float(blockers.get_width());uint layer=uint(l.shape.y);
                    float4 walls;
                    if(u.params.z>1.5||dist<6.){
                        walls=float4(
                           blockers.sample(occlude,st+float2(delta,0),layer).x,blockers.sample(occlude,st-float2(delta,0),layer).x,
                           blockers.sample(occlude,st+float2(0,delta),layer).x,blockers.sample(occlude,st-float2(0,delta),layer).x);
                    }else walls=float4(blockers.sample(occlude,st,layer).x);
                    float bias=.022+.021*d+.032*(1.-saturate(dot(n,L)));
                    float direct=dot(smoothstep(d-bias*2.,d-bias*.26,walls),float4(.25));
                    k*=areaLight?.034+.966*direct:.077+.923*direct;
                }
                float diffuseLight=(flags&16)?saturate((dot(n,L)+.214)/1.214):max(dot(n,L),0.);
                bool tracked=interior&&(areaLight||l.light.w==1.);
                float3 lamp=(tracked?(.011+.31*diffuseLight):(.042+diffuseLight))*diff+specular(n,V,L,spec,rough);
                if(glazed&&l.light.w==11.){
                    // Glazed rims pick up elongated images of the physical strips.
                    float3 delta=R-L;
                    float shape=saturate(l.shape.x/max(.01,d));
                    float blur=.034+.384*rough;
                    float3 pen=delta/float3(blur+shape*.904,blur+.141*shape,blur);
                    lamp+=exp(-dot(pen,pen))*(.51+.22*ndl)*float3(1.,.945,.899);
                }
                float3 energy=l.light.rgb;
                if(l.light.w==5.){
                    // Large road fittings also illuminate the curb and tyres
                    // through the adjacent street surface.
                    energy*=float3(1.33,1.46,1.61);
                    float groundReturn=saturate(1.-(p.z-2.22)*.317);
                    lamp+=diff*(.274-.166*n.z)*groundReturn*ao;
                }
                if(areaLight){
                    // Broad cloth, clay and plaster bounce in the open rooms.
                    if(!tracked)lamp+=diff*(.103-.067*n.z+.064*rough)*ao;
                    if(l.light.w==10.)energy*=float3(1.061,.927,.773);
                }else if(u.params.x<.5){
                    // Warm lamps with a partial chromatic adaptation in deep
                    // shade. Protect hands and coloured pottery near the wick.
                    energy*=float3(.774,1.072,1.47);
                    if(flags&16)energy*=float3(.828,1.09,1.253);
                    k*=.69+.31*smoothstep(.0,.91,d);
                }
                radiance+=k*energy*lamp*(.76+.24*ao);
            }
        }
    }
    if(u.params.y<1.5&&u.params.x<.5&&p.y< -237.&&p.y> -246.&&p.x>312.&&p.x<327.){
        float3 aperture=float3(320.43,-240.60,3.718)-p;
        float delta=length(aperture);
        float3 L=aperture/max(.01,delta);
        float mask=smoothstep(.27,.95,dot(-L,float3(.85,-.355,-.388)))*smoothstep(.15,.73,dot(n,L)+.16);
        float3 lightW=u.params.y<.5?float3(1.28,.868,.506):float3(1.06,.453,.153);
        radiance+=(diff+.062*specular(n,V,L,spec,max(.24,rough)))*lightW*(mask*6.38/(.84+delta*delta));
    }
    // The real stall has a warm canvas reflector and a slit facing the late sun.
    if(u.params.y<1.5&&dist<84.){
        float3 panel=(u.params.x>.5?float3(323.1,-240.36,5.085):float3(322.73,-240.22,3.94))-p;
        float3 r=normalize(panel);
        float3 a=panel*float3(.63,1.04,.96);
        float energy=(.096+max(0.,dot(n,r)))*1.30*exp(-dot(a,a)*.515);
        float3 ambience=u.params.y<.5?float3(1.,.69,.413):float3(.89,.405,.181);
        radiance+=(diff+.093*specular(n,V,r,spec,rough))*ambience*energy*ao;
        float3 under=float3(327.51,-237.6,(u.params.x>.5?4.92:4.13))-p;
        float3 g=under*float3(.151,.311,.427);
        float fill=exp(-dot(g,g))*(.079+.13*max(dot(normalize(under),n),0.))*(1.-vis*.76);
        radiance+=diff*fill*float3(1.,.808,.663);
    }
    if(photo&&i.data.y>.9){
        float3 screen=color*float3(.255,.277,.292)+.0017;
        radiance=screen+radiance*(.044+.316*fresnel);
    }
    if(u.weather.y<-.5&&u.weather.x<.5&&dist<1.85&&((u.weather.y< -1.5&&i.mat==485u)||
          (u.weather.y> -1.5&&i.mat==518u))){
        // Crops in the local frame of the steering head, the door leaf or
        // the centre mirror. The actual reflected road is one fresh rear
        // view. Sampling order is reversed horizontally in the glass.
        float2 tap=float2(-1.);
        if(u.weather.y< -1.5){
            if(abs(anchor.y)>.18&&anchor.z>.36){
                float side=sign(anchor.y);
                float height=dot(anchor.xz,float2(.422618,.906308));
                tap=float2(.5+side*.192+(anchor.y-side*.313)*3.36-u.hull[0].x*.174,.516-(height-.4986)*6.14);
            }
        }else if(anchor.z>1.){
            tap=float2(.5+(anchor.y-.003)*2.18,.487-(anchor.z-1.2185)*3.93);
        }else{
            float side=sign(anchor.y);
            tap=float2(.5+side*.234+(anchor.y-side*.069)*2.72,.52-(anchor.z-.4219)*5.02);
        }
        if(tap.x>=0.&&all(tap<=1.)&&tap.y>=0.){
            constexpr sampler rearTap(coord::normalized,address::clamp_to_edge,filter::linear);
            float4 mirror=float4(reflection.sample(rearTap,tap));
            float3 seen=mirror.rgb+(1.-saturate(mirror.a))*sky;
            radiance=mix(radiance,seen*float3(.786,.876,.928),.954);
        }
    }
    // Vertical dust profile. A high flyover spends most of the ray above
    // the near-ground suspension, while the street keeps its dusty distance.
    float density=mix(1.,.43,smoothstep(6.,112.,p.z));
    if(u.eye.z>15.){
        float a=max(u.eye.z-6.,.0)/91.,b=max(p.z-6.,0.)/91.;
        float avg=abs(a-b)>.01?(exp(-b)-exp(-a))/(a-b):exp(-.5*(a+b));
        density=mix(density,.116+.884*avg,smoothstep(15.,132.,u.eye.z));
    }
    float storm=u.climate.x;
    if(storm>.005){
        float windt=u.eye.w;
        float3 cell=float3(p.xy*.018+float2(windt*.29,.04*windt),p.z*.06);
        float dust=float(fibre.sample(field,cell,level(1.)).r);
        float haze=1.-exp(-storm*dist*(.017+.031*dust));
        radiance=mix(radiance,float3(1.45,.806,.35)*(.68+.72*dust),haze);
    }
    if(ng.z>.39&&dist<38.){
        float occluded=0.;
        for(int b=0;b<int(u.climate.y);b++){
            float4 fp=u.contact[b];float2 d=p.xy-fp.xy;
            if(abs(p.z-fp.z)>.27||dot(d,d)>fp.w*fp.w*5.)continue;
            float a=dot(d,d)/(fp.w*fp.w+.0001);
            // Broad penumbra on the receiver, no dark halo on the shoe.
            float receiver=1.-smoothstep(.028,.19,abs(p.z-fp.z));
            occluded=max(occluded,exp2(-a*1.32)*(.828-.30*vis)*receiver);
        }
        radiance*=1.-occluded;
    }
    // Orthographic Cycles slices. Besides the two AO radii every texel
    // retains its hit depth. A counter cannot cast onto a customer.
    bool fixedSurface=i.anchor.w==0.f||i.anchor.w==9.f||i.anchor.w==11.f||i.anchor.w==12.f||i.anchor.w==8.f;
    bool receivers=fixedSurface&&u.climate.w>.5&&dist<43.&&p.x>=236.&&p.x<434.&&p.y> -254.&&p.y< -210.;
    int sheetIndex=-1;float2 receiverUV=0.;float hit=0.,tolerance=0.;
    if(receivers){
        float col=floor((p.x-236.)/22.);
        float dx=p.x-(247.+22.*col);
        float row=step(-232.,p.y);
        if(ng.z>.54&&p.z>1.255&&p.z<3.59){
            sheetIndex=int(u.climate.z+row*9.+col);
            receiverUV=.5+float2(dx,p.y+243.-row*22.)/22.48;
            hit=(p.z-1.25)/2.5;tolerance=.024;
        }else if(abs(ng.y)>.54&&p.z<19.1&&abs(p.y+232.)>3.25&&abs(p.y+232.)<19.){
            float side=row*2.-1.;
            sheetIndex=int(u.climate.z+18.+row*9.+col);
            receiverUV=.5+float2(dx*side,p.z-8.)/22.48;
            hit=(19.-abs(p.y+232.))/16.;tolerance=.008;
        }
    }
    // Five real Cycles receiver panels per shop. Keep the key light live, and
    // attenuate only the contact component near the corresponding room plane.
    if(p.x>226.&&p.x<418.&&p.y< -210.&&p.y> -285.&&p.z>1.44&&p.z<5.41&&dist<31.&&
       (i.anchor.w!=1.f||u.params.y<1.5)){
        constexpr sampler roomFilter(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear);
        for(int j=0;j<int(u.climate.z);j++){
            float4 door=roomPanels[j*3];float3 a=p-door.xyz;a.xy*=door.w;
            if(abs(a.x)>3.43||a.y<-.063||a.y>6.38)continue;
            float4 bounds=roomPanels[j*3+1];float2 z=roomPanels[j*3+2].xy;
            float2 inside=(a.xy-bounds.xz)/(bounds.yw-bounds.xz);
            if(any(inside<float2(-.023))||any(inside>float2(1.023))||a.z>z.x+.143||a.z<-.073)continue;
            float nearRoom=1.-smoothstep(16.,31.,dist);
            float doorway=nearRoom*smoothstep(-.02,.093,inside.y);
            if(i.anchor.w==1.f){
                // Transfer the doorway's direction to the moving cast.
                // No extra emitter or projected floor panel on a face.
                float3 toDoor=normalize(float3(-a.x*door.w,-max(.05,a.y)*door.w,1.82-a.z));
                float facing=saturate(.28+.72*dot(n,toDoor));
                float weight=doorway*(u.params.y<.5?1.:.46)*(1.-vis*ndl);
                float3 lightRatio=mix(float3(.559,.535,.521),float3(1.,1.045,1.076),facing);
                radiance*=mix(float3(1.),lightRatio,weight);
                break;
            }
            if(receivers&&ng.z>.49&&a.z>.115&&a.z<1.612){
                sheetIndex=j;receiverUV=.5+float2(a.x,a.y-3.)/7.;hit=a.z*.5;tolerance=.016;
            }else sheetIndex=-1;
            float q=(a.z-z.y)/(z.x-z.y);float2 sheet=inside;
            int index=0;float nearPlane=abs(a.z-z.y);
            if(abs(ng.x)>.69){
                index=int(a.x>0.)+1;nearPlane=abs(a.x-(a.x>0.?bounds.y:bounds.x));sheet=float2(inside.y,q);
            }else if(abs(ng.y)>.69){
                index=3;nearPlane=abs(a.y-bounds.w);sheet=float2(inside.x,q);
            }else if(q>.5){index=4;nearPlane=abs(a.z-z.x);}
            float proximity=(1.-smoothstep(.065,.177,nearPlane))*nearRoom;
            // Existing Cycles panels also locate the opening and corners.
            // Use the second-nearest boundary to avoid shading an entire
            // wall just because its distance to itself is zero.
            float side=min(inside.x,1.-inside.x),back=1.-inside.y;
            float floorCeil=min(q,1.-q);
            float seam=max(min(side,back),min(max(side,back),floorCeil));
            float cavity=1.-smoothstep(.0,.149,seam);
            float deep=smoothstep(.018,.91,inside.y);
            float attenuation=(.32*deep+.29*cavity)*(1.-.69*vis*ndl);
            radiance*=1.-attenuation*doorway*(u.params.y<.5?1.:.44);
            if(proximity>.0){
                float visible=float(roomShadow.sample(roomFilter,sheet,uint(5*j+index),level(max(0.,log2(max(1.f,dist*.115))))).r);
                radiance*=mix(1.,.162+.838*visible*(.42+.58*visible),proximity*(.97-.29*vis));
            }
            break;
        }
    }
    if(sheetIndex>=0){
        constexpr sampler contactFilter(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear);
        bool table=sheetIndex<int(u.climate.z);
        float mipLevel=max(0.,log2(max(1.f,dist*(table?.154:.054))));
        float4 occ=float4(contactMap.sample(contactFilter,receiverUV,uint(sheetIndex),level(mipLevel)));
        float match=1.-smoothstep(.27*tolerance,tolerance,abs(occ.b-hit));
        float range=1.-smoothstep(21.,43.,dist);
        float local=(1.-occ.r)*.67+(1.-occ.g)*(table?.287:.411);
        float light=1.-.52*vis*ndl;
        radiance*=1.-min(.812,local)*match*range*light*occ.a;
    }
    float day=u.params.y<.5?1.:0.;
    float coeff=u.air.w*density*(1.-.21*day);
    float fog=1.-exp(-coeff*dist);
    float sunF=powr(saturate(dot(-V,light)),12.);
    float3 mist=u.air.rgb*(.46+.094*sunF)+u.beam.rgb*sunF*.028;
    mist*=1.-day*(1.-sunF)*float3(.27,.225,.142);
    if(flags&1024)fog*=.80;
    if(u.params.y<1.5&&dist>7.){
        float2 spot=p.xy/7.+float2(u.eye.w*.018,-u.eye.w*.006);
        float mass=(.014+.041*noise2(spot))*smoothstep(13.,49.,dist)*(1.-smoothstep(46.,128.,dist));
        mass*=smoothstep(1.,8.,p.z+.055*dist);
        radiance=mix(radiance,u.air.rgb*(.517+.166*sunF)+u.beam.rgb*.06,mass);
    }
    if(i.data.y< -3.5 && p.y< -215.508){
        // The same frame on the back shelf changes after the player fixes the print.
        constexpr sampler paper(coord::normalized,address::clamp_to_edge,filter::linear,mip_filter::linear,max_anisotropy(4));
        float2 uv=float2((p.x-368.113)/.54,(4.121-p.z)/.336)+.5;
        if(all(uv>=0.)&&all(uv<=1.)){
            float3 ink=float3(portrait.sample(paper,uv).rgb);
            radiance=(ink*float3(1.,.946,.85)+.015)*(u.params.y>1.5?.168:u.params.y>.5?.52:.664);
        }
    }
    radiance=mix(radiance,mist,fog);
    Lit lit;
    lit.scene=half4(half3(clamp(radiance,float3(0),float3(1500))),half(u.weather.x>.5?1.:clamp(i.oldXYW.z,.001,30000.)));
    float2 prev=i.oldXYW.xy/max(.001,i.oldXYW.z)*float2(.5,-.5)+.5;
    float2 unbiased=i.screen.xy*u.viewport.zw-u.temporal.xy;
    lit.meta=half4(half2(octEncode(ng)),half2(clamp(prev-unbiased,float2(-2),float2(2))));
    // With temporal history off the A/B test borrows the unused velocity
    // channels for exact material index and geometry class, including glass.
    if(u.zenith.w>.5)lit.meta.zw=half2(half(i.mat+1u),half(i.anchor.w+1.f));
    return lit;
}

// The samples are stratified along a spiral in projected metres. Use normal
// orientation in world coordinates so shelves, eaves and feet all occlude.
// Depth differences are evaluated relative to the viewer, not the site origin.
float nearOcclusion(float2 uv,float d,float3 ray,float3 n,constant Uniform&u,depth2d<float,access::read> zb){
    if(d>76.||u.params.z<.5)return 1.;
    int samples=u.params.z<1.5?8:15;
    float rot=6.283185*fract(dot(uv*u.viewport.xy,float2(.06711056,.00583715))*52.982+.618033*u.temporal.w);
    float2 step=float2(cos(rot),sin(rot));
    float occ=0.;
    float px=2.*d*u.right.w*u.viewport.z;
    float radius=clamp(.386/px,4.,114.);
    float2 origin=uv*u.viewport.xy;
    for(int k=0;k<samples;k++){
        step=float2(step.x*(-.737369)-step.y*.67549,step.y*(-.737369)+step.x*.67549);
        float r=(float(k)+.55)/float(samples);
        float2 offset=round(step*(1.76+r*r*radius));
        int2 index=int2(origin+offset);
        if(any(index<0)||any(index>=int2(u.viewport.xy)))continue;
        float z=zb.read(uint2(index));if(z<=0.f)continue;
        float dz=u.aim.w/z;
        float3 delta=(dz-d)*ray + (u.right.xyz*offset.x-u.up.xyz*offset.y)*(px*dz/d);
        float ds=dot(delta,delta);
        float angular=max(0.,dot(n,delta)*rsqrt(ds+.000012f)-.088);
        float range=saturate(1.-ds*(1./.224));
        occ+=angular*range*range;
    }
    float bias=clamp(dot(n,u.sun.xyz),0.f,1.f);
    // A tabletop and the street see a larger blocked sky fraction at
    // points of contact. Use the existing spiral; keep faces softer.
    float support=smoothstep(.77,.99,n.z)*(1.-smoothstep(5.,18.,d));
    float power=(mix(3.56,2.43,bias)+1.41*support)*(1.-smoothstep(37.,76.,d));
    return max(.24,exp(-power*occ/float(samples)));
}
float contactSun(float2 uv,float d,float3 ray,float3 n,constant Uniform&u,depth2d<float,access::read> zb){
    float facing=dot(n,u.sun.xyz);
    if(d>39.||facing<.12||u.params.z<1.5)return 1.;
    float2 h=float2(dot(u.sun.xyz,u.right.xyz)/u.right.w,dot(u.sun.xyz,u.up.xyz)/u.up.w)*float2(.5,-.5);
    float k=dot(u.sun.xyz,u.aim.xyz);
    float2 advance=h-(uv-u.temporal.xy-.5)*k;
    float px=2.*d*u.right.w*u.viewport.z;
    float jitter=fract(dot(uv*u.viewport.xy,float2(.367,.451))+.6489*u.temporal.w);
    float contact=0.;
    for(int j=0;j<6;j++){
        float t=(j+jitter)*.024+max(.004,px)*1.73;
        float project=d+t*k;
        float2 readHere=uv+advance*(t/project);
        if(any(readHere<0.f)||any(readHere>1.f))break;
        float z=zb.read(uint2(readHere*u.viewport.xy));if(z<1.e-8)continue;
        float offset=project-u.aim.w/z;
        float tolerance=.004+px*1.65;
        float v=smoothstep(tolerance,tolerance+.009,offset)*(1.-smoothstep(.047,.102,offset));
        contact=max(contact,v*(1.-.138*j));
    }
    return 1.-contact*.355*smoothstep(.12,.42,facing)*(1.-smoothstep(15.,39.,d));
}
// Intersecting ripples focus light on the sand and the broken hull.
float riverLens(float2 p,float t){
    float2 q=p*float2(2.57,3.11)+.33*sin(p.yx*3.4+t*.72)+.21*sin(p.xy*2.6-t*.81);
    float2 cell=floor(q),f=fract(q);
    float nearest=5.,second=5.;
    for(int y=-1;y<=1;++y)for(int x=-1;x<=1;++x){
        float2 b=float2(x,y);
        float2 seed=float2(hash21(cell+b),hash21(cell+b+83.));
        float2 delta=b+.5+.29*sin(seed*6.283+t*.714)-f;
        float d=dot(delta,delta);second=min(second,max(nearest,d));nearest=min(nearest,d);
    }
    return exp(-19.*(second-nearest));
}
float3 belowSurface(float3 picture,float2 uv,float d,float3 ray,constant Uniform&u){
    float time=u.eye.w,dist=min(24.,d*length(ray));
    float3 dir=normalize(ray);float3 pos=u.eye.xyz+dir*dist;
    float2 p=pos.xy-pos.z*float2(.4,.51);
    float dif=.74+.55*noise2(p*.77+.27*time);
    float lens=riverLens(p,time)*dif;
    float sunlit=u.params.y<.5?1.:u.params.y<1.5?.72:.25;
    float3 atten=exp(-dist*float3(.365,.147,.123));
    float3 sand=picture*float3(.625,1.,1.089)+float3(.135,.208,.19)*lens*sunlit;
    float surface=smoothstep(-.56,.66,dir.z);
    float shaft=noise2(float2((dir.x*.6-dir.y*.8)/(1.49-dir.z)*13.+.27*time,.18*time));
    float3 fog=mix(float3(.009,.136,.147),float3(.077,.469,.521),surface)*(.63+.47*shaft);
    fog+=powr(saturate(dot(dir,normalize(float3(.36,.49,.88)))),13.)*float3(.345,.53,.446);
    fog*=.27+.73*sunlit;
    float3 lit=sand*atten+(1.-atten)*fog;
    if(pos.z>-.18)lit=mix(lit,fog+float3(.37,.54,.48)*(.41+.71*lens)*sunlit,smoothstep(-.21,.08,pos.z));
    // Two focal planes of illuminated silt and a scattering of fine air bubbles.
    for(int j=0;j<3;++j){
        float scale=j==2?9.:j==1?41.:23.;
        float2 xy=uv*float2(u.viewport.x/u.viewport.y,1.)*scale+u.aim.xy*scale*.052;
        xy+=float2(.17*cos(xy.y*.25-time*.32)+.227*time,time*(j==2?1.76:.53));
        float2 id=floor(xy),c=fract(xy)-.5;
        float rnd=hash21(id+58.*j);
        float2 offset=c-.67*(float2(rnd,hash21(id+.213))-.5);
        float radius=length(offset);
        float ring=(1.-smoothstep(.003,.016,abs(radius-.038)))*(.36+.4*step(offset.y,-.011));
        float fleck=j==2?ring*step(.923,rnd):exp(-1427.*radius*radius)*step(.632,rnd);
        lit+=float3(.241,.392,.368)*fleck*(.33+.67*sunlit);
    }
    return lit;
}
fragment half4 finish(Full v [[stage_in]],constant Uniform& u [[buffer(0)]],texture2d<half,access::read> hdr [[texture(0)]],
        depth2d<float,access::read> zbuffer [[texture(1)]],texture3d<half> display [[texture(2)]],texture2d<half,access::read> attributes [[texture(3)]],
        texture2d<half> glare [[texture(5)]],constant float4&meter [[buffer(1)]],texture2d<half> dome [[texture(6)]]){
    uint2 px=uint2(v.position.xy);float depth=zbuffer.read(px);
    float3 ray=cameraRay(v.uv-u.temporal.xy,u);
    float3 color;float d=30000.;
    if(depth>0.){
        d=min(29000.,u.aim.w/depth);color=float3(hdr.read(px).rgb);
        float3 n=octDecode(float2(attributes.read(px).xy));
        color*=nearOcclusion(v.uv,d,ray,n,u,zbuffer)*contactSun(v.uv,d,ray,n,u,zbuffer);
    }else {
        float3 view=normalize(ray);
        color=mix(atmosphere(view,u,true,skyDome(view,dome,0.)),float3(1.63,.936,.5),u.climate.x*.95);
    }
    float2 q=v.uv-.5;
    color*=1.-.29*dot(q,q);
    constexpr sampler bloom(filter::linear,mip_filter::linear,address::clamp_to_edge,coord::normalized);
    float3 scattering=float3(glare.sample(bloom,v.uv,level(.67)).rgb)*.318+
        float3(glare.sample(bloom,v.uv,level(1.72)).rgb)*.295+
        float3(glare.sample(bloom,v.uv,level(2.73)).rgb)*.216+
        float3(glare.sample(bloom,v.uv,level(4.19)).rgb)*.171;
    float optical=u.params.y>1.5?.128:u.params.y>.5?.064:.034;
    color=(color+scattering*optical/u.beam.w)*meter.x;
    constexpr sampler smoothLut(filter::linear,coord::normalized,address::clamp_to_edge);
    float3 stop=saturate((log2(max(color*u.beam.w,float3(.00006103516)))+14.)*(1./22.));
    float3 picture=float3(display.sample(smoothLut,(stop*63.+.5)*(1./64.)).rgb);
    if(u.eye.z<-.026&&u.params.x<.5)picture=belowSurface(picture,v.uv,d,ray,u);
    else {
        float luma=dot(picture,float3(.2126,.7152,.0722));
        float daylight=1.-smoothstep(1.,2.,u.params.y);
        float shoulder=smoothstep(.72,1.,luma);
        picture=mix(float3(luma),picture,.938+.025*(1.-daylight));
        picture+=daylight*picture*(1.-picture)*((luma-.43)*.155);
        picture*=1.-.032*shoulder*daylight;
    }
    return half4(half3(picture),half(d));
}
struct TemporalResult{half4 present [[color(0)]];half4 save [[color(1)]];};
float3 toYCoCg(float3 rgb){return float3(dot(rgb,float3(.25,.5,.25)),.5*(rgb.r-rgb.b),.5*rgb.g-.25*(rgb.r+rgb.b));}
float3 fromYCoCg(float3 c){return float3(c.x+c.y-c.z,c.x+c.z,c.x-c.y-c.z);}
// Cross approximation to the separable Catmull-Rom filter. Collapse the
// two positive weights in each dimension into a single hardware linear tap.
// The negative lobes recover moving detail; the variance clip below limits
// ringing on disocclusion. No history lookup outside the render rectangle.
float3 cubicHistory(texture2d<half> history,float2 uv,float4 viewport){
    constexpr sampler s(coord::normalized,address::clamp_to_edge,filter::linear);
    float2 texel=uv*viewport.xy-.5;
    float2 base=floor(texel)+.5,t=fract(texel),t2=t*t;
    float2 w0=-.5*t*(1.-t)*(1.-t);
    float2 w3=-.5*t2*(1.-t);
    float2 w2=.5*t+2.*t2-1.5*t2*t;
    float2 mid=1.-w0-w3;
    float2 c=(base+w2/mid)*viewport.zw;
    float2 a=(base-1.)*viewport.zw;
    float2 b=(base+2.)*viewport.zw;
    float3 color=float3(history.sample(s,c).rgb)*(mid.x*mid.y);
    color+=float3(history.sample(s,float2(a.x,c.y)).rgb)*(w0.x*mid.y);
    color+=float3(history.sample(s,float2(b.x,c.y)).rgb)*(w3.x*mid.y);
    color+=float3(history.sample(s,float2(c.x,a.y)).rgb)*(w0.y*mid.x);
    color+=float3(history.sample(s,float2(c.x,b.y)).rgb)*(w3.y*mid.x);
    return saturate(color/(1.-(w0.x+w3.x)*(w0.y+w3.y)));
}
fragment TemporalResult resolveFrame(Full v [[stage_in]],constant Uniform&u [[buffer(0)]],
        texture2d<half,access::read> frame [[texture(0)]],texture2d<half,access::read> attributes [[texture(1)]],
        texture2d<half> history [[texture(2)]],texture2d<half,access::read> hdr [[texture(3)]]){
    int2 id=int2(v.position.xy);
    float4 curr=float4(frame.read(uint2(id)));
    float3 ycc=toYCoCg(curr.rgb),sum=0.f,squares=0.f,lo=ycc,hi=ycc;
    int2 limit=int2(u.viewport.xy)-1;
    float3 crossColor=0.f;
    for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){
        float3 f=float3(frame.read(uint2(clamp(id+int2(i,j),int2(0),limit))).rgb);
        float3 c=toYCoCg(f);sum+=c;squares+=c*c;lo=min(lo,c);hi=max(hi,c);
        if(abs(i)+abs(j)==1)crossColor+=f*.25;
    }
    float3 mean=sum/9.f;
    float3 sigma=sqrt(max(float3(0),squares/9.f-mean*mean));
    float3 result=ycc;
    float strength=u.temporal.z;
    if(strength>.0){
        bool sky=curr.a>=29990.;
        float2 flow=float2(attributes.read(uint2(id)).zw);
        float prevDepth=sky?30000.:float(hdr.read(uint2(id)).a);
        if(sky){
            float4 h=u.previous*float4(cameraRay(v.uv-u.temporal.xy,u),0.);
            flow=h.xy/max(.00001,h.w)*float2(.5,-.5)+.5-(v.uv-u.temporal.xy);
        }
        float2 st=v.uv+flow;
        if(all(st>=.0)&&all(st<1.)){
            constexpr sampler bilinear(coord::normalized,address::clamp_to_edge,filter::linear);
            constexpr sampler nearest(coord::normalized,address::clamp_to_edge,filter::nearest);
            float3 previous=toYCoCg(u.params.z>.5?cubicHistory(history,st,u.viewport):float3(history.sample(bilinear,st).rgb));
            float lastD=float(history.sample(nearest,st).a);
            float step=length(flow*u.viewport.xy);
            float disoccluded=smoothstep(.013,.055,abs(lastD-prevDepth)/max(prevDepth,.13));
            float difference=abs(ycc.x-previous.x);
            float ratio=saturate(step*.067);
            float3 wide=sigma*mix(1.58,1.16,ratio)+.012;
            float3 minimum=max(lo-.008,mean-wide),maximum=min(hi+.008,mean+wide);
            float3 boxCenter=(minimum+maximum)*.5;
            float3 delta=previous-boxCenter;
            float3 extent=max(float3(.003),(maximum-minimum)*.5);
            float3 unbounded=abs(delta)/extent;
            previous=boxCenter+delta/max(1.f,max(unbounded.x,max(unbounded.y,unbounded.z)));
            strength*=1.-.236*ratio;
            strength*=1.-.137*smoothstep(.18,1.82,step)*smoothstep(.022,.176,difference);
            strength*=1.-disoccluded*mix(.24,.94,saturate(step*.64));
            strength*=1.-.21*smoothstep(.19,.55,difference);
            result=mix(ycc,previous,strength);
        }
    }
    float3 rgb=fromYCoCg(result);
    float3 sharp=clamp(curr.rgb-crossColor,float3(-.12),float3(.12));
    float3 display=rgb+sharp*(.203-.112*smoothstep(.026,.126,sigma.x))+(hash21(float2(id))-.5)*.0044;
    TemporalResult res;res.present=half4(half3(saturate(display)),1.);
    res.save=half4(half3(saturate(rgb)),half(curr.a));return res;
}


// One tileable 3D material field with octave and noise channels, computed once
// at startup. Both the near and far materials sample from the same mip chain.
float cellValue(uint3 p,uint limit){
    p&=uint3(limit-1u);
    uint n=(p.x*12352357u+p.y*213030211u+p.z*683771u)^46133u;
    n^=n>>16u;n*=0x7feb352du;n^=n>>15u;n*=0x846ca68bu;n^=n>>16u;
    return float(n&0xffffffu)/16777215.f;
}
float lattice(float3 p,uint n){
    p*=float(n);
    uint3 i=uint3(p);float3 t=fract(p);t=t*t*t*(t*(t*6.-15.)+10.);
    float2 ramps;
    for(uint k=0;k<2;k++){
        float a=mix(cellValue(i+uint3(0,0,k),n),cellValue(i+uint3(1,0,k),n),t.x);
        float b=mix(cellValue(i+uint3(0,1,k),n),cellValue(i+uint3(1,1,k),n),t.x);
        ramps[k]=mix(a,b,t.y);
    }
    return mix(ramps.x,ramps.y,t.z);
}
kernel void spatialNoise(texture3d<half,access::write> field [[texture(0)]],uint3 i [[thread_position_in_grid]]){
    float3 p=(float3(i)+.5)/128.;
    float a=lattice(p,16u),b=lattice(p+.0754,32u),c=lattice(p+.3141,64u),d=cellValue(i,128u);
    field.write(half4(saturate(float4(.5+.69*(a-.5)+.366*(b-.5)+.204*(c-.5)+.08*(d-.5),
               .5+.747*(b-.5)+.366*(c-.5)+.192*(d-.5),c,d))),i);
}

// Light-coupled emissive geometry. A cross section of the plume is integrated
// along the view ray. No textured cards or movie frames are used.
struct Ember{float4 pos [[position]];float2 local;float4 tone [[flat]];float3 state [[flat]];};
vertex Ember flameVertex(uint i [[vertex_id]],uint j [[instance_id]],device const Focus*lights [[buffer(0)]],constant Uniform&u [[buffer(1)]]){
    constexpr float2 corner[6]={float2(-1,-1),float2(1,-1),float2(1,1),float2(-1,-1),float2(1,1),float2(-1,1)};
    Focus f=lights[j];Ember o;
    int type=int(f.light.w);
    float3 toEye=u.eye.xyz-f.pt.xyz;
    float d=length(toEye),angle=dot(normalize(toEye),f.axis.xyz);
    bool flame=(type>0&&type<4)||type==9;
    bool lamp=type==5||type==6||type==7;
    // A negative shape.w suppresses the emitter geometry only, preserving illumination.
    bool visible=f.shape.w>=0. && (flame||(lamp&&angle>f.axis.w-.22));
    float h=f.shape.x;
    float3 up=flame?normalize(mix(float3(0,0,1),u.up.xyz,smoothstep(.5,1.,abs(u.aim.z)))):u.up.xyz;
    float extent=max(h,d*u.right.w*u.viewport.z*3.14);
    float scale=extent*(flame?1.717:2.54);
    float3 p=f.pt.xyz+(u.right.xyz*corner[i].x+up*corner[i].y)*scale;
    o.pos=visible?u.camera*float4(p,1):float4(-7,-7,0,1);
    o.pos.xy+=u.temporal.xy*float2(2,-2)*o.pos.w;
    o.local=corner[i]*scale/extent;
    o.tone=float4(f.light.rgb/max(.001,max(f.light.x,f.light.y)),type);
    o.state=float3(f.shape.z,angle,min(1.,h/extent));
    return o;
}
fragment half4 flameFragment(Ember i [[stage_in]],constant Uniform&u [[buffer(0)]]){
    float2 q=i.local;
    int type=int(i.tone.w);
    float3 result=0;
    float glow=dot(q,q);
    if(type==5||type==6||type==7){
        float core=exp(-dot(q*float2(1.34,2.23),q*float2(1.34,2.23))*3.11);
        float k=type==5?.97:type==6?smoothstep(.60,.96,i.state.y):.144;
        result=i.tone.rgb*(16.*core+.427*exp(-glow*1.77))*k;
    }else{
        float time=u.eye.w*6.79+i.state.x;
        float width=type==1?.174:.255;
        float plume=0,heart=0;
        float baseT=.024*sin(time*1.97)+.037*sin(time*.753);
        int strands=(type==1?1:4);
        for(int f=0;f<strands;f++){
            float seed=time+f*7.337;
            float x=q.x-(strands==1?0.:(f-1.5)*.161);
            float z=q.y+.422+baseT+.086*sin(seed*.75);
            float top=.978+.127*sin(seed*.59)+.109*sin(seed*1.61);
            float h=saturate(z/top);
            x+=h*h*(sin(seed*.91+h*7.33)*.062+sin(seed*1.2)*.098-.05);
            float r=width*powr(max(0.,1.-h),.756)*smoothstep(-.106,.131,z);
            float d=x/max(.002,r);
            float body=(1.-smoothstep(.83,1.,h))*smoothstep(-.076,.061,z);
            plume+=body*exp(-d*d*1.65);
            heart+=body*(1.-smoothstep(.11,.691,h))*exp(-d*d*5.05);
        }
        float3 color=mix(i.tone.rgb,float3(1.,.13,.009),smoothstep(-.21,.437,q.y));
        float strength=(type==1?1.0:.74)*(.98+.11*sin(time*1.23)+.07*cos(time*.36));
        result=strength*(color*(12.2*plume+.231*exp(-glow*2.66))+float3(10,8.7,4.14)*heart);
    }
    return half4(half3(result*(u.params.y<1.5?.584:1.)*i.state.z),0.);
}

// 4x4 pixel reduction for angular forward scattering, metering and bloom.
// Rays pass through the same two solar shadow maps used by the opaque scene.
kernel void optics(texture2d<half> hdr [[texture(0)]],depth2d<float,access::read> zb [[texture(1)]],
            depth2d<float> nearMap [[texture(2)]],depth2d<float> farMap [[texture(3)]],texture2d<half,access::write> out [[texture(4)]],
            texture3d<half> volume [[texture(5)]],constant Uniform&u [[buffer(0)]],uint2 id [[thread_position_in_grid]]){
    constexpr sampler linearTap(filter::linear,address::clamp_to_edge,coord::normalized);
    constexpr sampler wind(filter::linear,address::repeat,coord::normalized);
    constexpr sampler shadow(coord::normalized,filter::linear,address::clamp_to_edge,compare_func::less_equal);
    float2 uv=(float2(id)+.5)/float2(out.get_width(),out.get_height());
    float3 ray=cameraRay(uv-u.temporal.xy,u);
    float3 sky=normalize(ray);float2 pitch=u.viewport.zw;
    float z=zb.read(min(uint2(uv*u.viewport.xy),uint2(u.viewport.xy)-1));
    float3 value=float3(hdr.sample(linearTap,uv+pitch*float2(-1,-1)).rgb+
                        hdr.sample(linearTap,uv+pitch*float2(1,-1)).rgb+
                        hdr.sample(linearTap,uv+pitch*float2(-1,1)).rgb+
                        hdr.sample(linearTap,uv+pitch*float2(1,1)).rgb)*.25;
    if(z<=0.)value=atmosphere(sky,u);
    float3 c=value*u.beam.w;
    float m=max(max(c.x,c.y),c.z);
    float knee=u.params.y>1.5?.46:.92;
    float3 bright=c*(max(.0,m-knee)/(m+.31));
    if(z<=0.)bright*=u.params.y>1.5?.47:.137;
    bright=min(bright,float3(14.));
    float logY=log2(clamp(dot(c,float3(.262,.672,.066)),.0014,1.09));
    if(u.params.y<1.5&&u.params.z>.5){
        float span=min(52.,u.aim.w/max(z,1.e-6));
        float sun=saturate(dot(sky,u.sun.xyz));
        float phase=.147+.49*powr(sun,6.)+.633*powr(sun,35.);
        float offset=fract(52.982*fract(dot(float2(id),float2(.0671,.005837)))+u.temporal.w*.618);
        float visible=0.;
        int steps=u.params.z>1.5?10:6;
        for(int j=0;j<steps;j++){
            float t=(j+offset)/float(steps);
            float3 p=u.eye.xyz+ray*(span*t*t);
            float4 a=u.nearSun*float4(p,1.);
            float4 ab=u.farSun*float4(p,1.);
            float light=1.;
            if(max(abs(a.x),abs(a.y))<1.)light=nearMap.sample_compare(shadow,shadowUV(a),a.z-.000027,level(0.));
            else if(max(abs(ab.x),abs(ab.y))<1.)light=farMap.sample_compare(shadow,shadowUV(ab),ab.z-.000048,level(0.));
            float particles=saturate(1.-max(0.,p.z-3.)*.065);
            visible+=light*particles*t;
        }
        visible*=span*2.f/float(steps);
        float grains=float(volume.sample(wind,(u.eye.xyz+ray*(span*.235)+float3(.075,0,0)*u.eye.w)*.014f,level(.9f)).x);
        float coef=u.params.y>.5?.021:.0075;
        bright+=u.beam.rgb*phase*visible*coef*(.658+.588*grains);
    }
    out.write(half4(half3(bright),half(logY)),id);
}
kernel void adaptEye(texture2d<half> luma [[texture(0)]],constant Uniform&u [[buffer(0)]],
            device float4* meter [[buffer(1)]],uint k [[thread_position_in_threadgroup]]){
    constexpr sampler measure(filter::linear,address::clamp_to_edge,coord::normalized);
    threadgroup float2 total[256];
    float2 uv=(float2(k%16,k/16)+.5)*(1./16.);
    float l=float(luma.sample(measure,uv,level(2)).a);
    float2 delta=(uv-float2(.5,.57))*float2(1.32,1.21);
    float weight=.086+exp(-6.*dot(delta,delta));
    total[k]=float2(l,1.)*weight;
    threadgroup_barrier(mem_flags::mem_threadgroup);
    for(int s=128;s>=1;s/=2){
        if(k<uint(s))total[k]+=total[k+s];
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }
    if(k==0){
        float key=total[0].x/total[0].y;
        float target=u.params.y<.5?-1.97:(u.params.y<1.5?-2.19:-3.64);
        float diff=target-key;
        float goal=clamp(diff*.56,u.params.y<.5?-.253:-.118,u.params.y>1.5?1.62:1.31);
        float last=u.temporal.z==0.?goal:meter[0].w;
        float ev=mix(last,goal,1.-exp(-u.params.w*(last>goal?4.71:2.26)));
        meter[0]=float4(exp2(ev),key,goal,ev);
    }
}

// Glass: transmit previously rendered real geometry, reflect a second ray into
// the actual street and light its hit with the current sun, sky and wind.
#include <metal_raytracing>
using namespace raytracing;
struct MirrorFace{packed_half3 n;ushort surface;};
float3 traceStreet(float3 p,float3 r,primitive_acceleration_structure geom,
            device const MirrorFace* face,device const Surface*palette,
            texture2d_array<half> paint,depth2d<float>nearMap,depth2d<float>farMap,
            constant Uniform& u){
    ray line;line.origin=p;line.direction=r;line.min_distance=.046;line.max_distance=103.;
    intersector<triangle_data> cast;cast.assume_geometry_type(geometry_type::triangle);
    auto hit=cast.intersect(line,geom);
    if(hit.type==intersection_type::none)return r.z<-.13?u.bounce.rgb*.274:atmosphere(r,u);
    MirrorFace key=face[hit.primitive_id];float3 n=float3(key.n);
    if(dot(n,r)>.0)n=-n;
    float3 pos=p+r*hit.distance;
    Surface use=palette[key.surface];
    float3 pigment=mix(use.a.rgb,use.b.rgb,.51);
    int flags=int(use.data.z);
    constexpr sampler repeatTile(filter::linear,mip_filter::linear,address::repeat,coord::normalized);
    if(use.data.x>=0&&!(flags&1)){
        float2 st=abs(n.z)>.67?pos.xy:(abs(n.y)>abs(n.x)?pos.xz:pos.yz);
        float3 tex=float3(paint.sample(repeatTile,st/use.data.y,uint(use.data.x+.5),level(4.65)).rgb);
        pigment*=tex*((flags&2)?2.34:1.);
    }
    float direct=visibility(pos,n,u,nearMap,farMap);
    float3 sun=u.beam.rgb*saturate(dot(n,u.sun.xyz))*direct;
    float3 bounced=mix(u.bounce.rgb,u.ambient.rgb,n.z*.5+.5);
    float3 radiance=pigment*(bounced*.644+sun);
    if(flags&16384)radiance+=pigment*use.extra.y*(u.params.y>.5?.63:.045);
    if(flags&128)radiance+=atmosphere(reflect(r,n),u,false)*.044;
    return mix(radiance,u.air.rgb*.46,1.-exp(-u.air.w*hit.distance));
}
Lit glaze(Vary i,constant Uniform&u,device const Surface*surfaces,half4 under,float3 env,float3 n,float3 v){
    Surface s=surfaces[i.mat];
    float3 p=i.world;
    bool car=int(i.anchor.w+.5)==3;
    bool facade=(int(s.data.z)&128)!=0&&!car;
    float cosView=saturate(dot(n,v));
    float fresnel=.045+.87*powr(1.-cosView,5.);
    float dust=.5*noise2(i.anchor.xy*41.)+.5*noise2(i.anchor.xz*7.1);
    float smoothness=.875+.184*dust;
    float3 emitted=0.;
    float3 transmitted=float3(under.rgb);
    if(under.w<.0001h&&all(under.rgb==half3(0)))transmitted=atmosphere(-v,u,false);
    float3 reflection=env;
    if(s.extra.y<-.5 && !car){
        // A single sheet with the furnished shop visible at street height.
        transmitted*=float3(.908,.958,.946);
        reflection*=float3(.426,.469,.507);
    }else if(facade){
        bool mapped=i.data.z>.001&&int(i.anchor.w+.5)==11;
        float rnd=mapped ? i.data.z : hash21(floor(float2((p.x+p.y)*.329,p.z*.31)));
        float window=(rnd>.416&&p.z>5.4)?smoothstep(.13,1.55,u.params.y):0.;
        float2 uv=mapped ? i.data.xy : fract(float2((p.x+p.y)*.3338,p.z*.2872));
        // A slightly recessed curtain in each frame, with parallax determined
        // by view direction. The seed stays constant across the entire pane.
        float2 vPlane=float2(dot(v.xy,normalize(float2(n.y,-n.x)+float2(.0001,0.))),v.z);
        float2 drape=uv-(.09+.075*rnd)*vPlane/max(.145,cosView);
        float opening=fract(rnd*17.77);
        float gather=sin(drape.x*69.+rnd*17.+.4*sin(drape.y*3.))*.12+.81;
        gather=mix(gather,1.18,smoothstep(.0,.018,(.04+opening*.28)-abs(drape.x-.5)));
        float frame=smoothstep(-.11,.08,min(min(drape.x,1.-drape.x),min(drape.y,1.-drape.y)));
        float shade=mix(.039,gather*(.42+.47*smoothstep(-.1,.73,drape.y)),frame);
        float3 light=mix(float3(.956,.365,.106),float3(.77,.691,.529),fract(rnd*8.95));
        emitted=light*shade*window*(.42+.58*opening);
        transmitted=s.a.rgb*(u.ambient.rgb*.77+u.beam.rgb*.044);
        reflection*=float3(.629,.712,.814);
    }else if(car&&i.data.y< -1.5){
        // Inside laminated glass: neutral transmission and low contrast
        // dashboard reflection. Do not superimpose exterior houses on it.
        transmitted*=float3(.831,.889,.864);
        reflection*=float3(.21,.23,.25);
        emitted=(.0013+.0031*dust)*u.ambient.rgb;
    }else if(car){
        transmitted*=float3(.366,.479,.482);
        reflection*=float3(.685,.732,.738);
        emitted=s.a.rgb*u.ambient.rgb*.23 + (.002+.009*dust)*u.ambient.rgb;
    }else{
        transmitted*=s.a.g>s.a.r*2.2 ? float3(.276,.647,.452):float3(.711,.826,.799);
        reflection*=.762;
        emitted=s.a.rgb*u.ambient.rgb*.113;
    }
    float reflectance=clamp(fresnel*.72+(facade?.116:car?.067:.041),.045,.874);
    // Keep the reflected facade legible at normal viewing angles.
    if(car && i.data.y>=-1.5)reflectance=min(.78,reflectance*1.22);
    if(car&&(i.mat==487u||i.mat==519u)){
        // Fluted front lenses, with derivative-filtered ribs. Sun and building
        // reflections respond to both camera position and vehicle heading.
        float2 lens=float2(i.anchor.y+i.anchor.x*.137,i.anchor.z);
        float mx=1.-smoothstep(.002,.009,fwidth(lens.x));
        float my=1.-smoothstep(.003,.012,fwidth(lens.y));
        float horizontal=sin(lens.x*658.+.34*sin(lens.y*74.));
        float vertical=cos(lens.y*388.);
        float seam=powr(.5+.5*horizontal,6.)*mx;
        float louvre=.058*vertical*my-.263*seam+.045*mx*horizontal;
        transmitted*=.974+louvre;
        float3 prism=normalize(n+.048*float3(.193*horizontal,horizontal*mx,vertical*my));
        float glint=powr(saturate(dot(reflect(-v,prism),u.sun.xyz)),331.);
        reflection=reflection*(1.+louvre)+u.ambient.rgb*(.342+.423*seam)+u.beam.rgb*glint;
        reflectance=clamp(reflectance+.071+.066*seam,.146,.756);
    }
    float3 output=(transmitted+emitted)*(1.-reflectance)+reflection*reflectance*smoothness;
    float3 r=reflect(-v,n);
    output+=u.beam.rgb*3.32*powr(saturate(dot(r,u.sun.xyz)),2034.);
    float dist=length(u.eye.xyz-p);
    float3 haze=u.air.rgb*.431;
    output=mix(output,haze,1.-exp(-dist*u.air.w));
    Lit lit;
    lit.scene=half4(half3(max(float3(0.),output)),half(clamp(i.oldXYW.z,.001,30000.)));
    float2 prev=i.oldXYW.xy/max(.001,i.oldXYW.z)*float2(.5,-.5)+.5;
    float2 unbiased=i.screen.xy*u.viewport.zw-u.temporal.xy;
    lit.meta=half4(half2(octEncode(n)),half2(clamp(prev-unbiased,float2(-2),float2(2))));
    // With temporal history off the A/B test borrows the unused velocity
    // channels for exact material index and geometry class, including glass.
    if(u.zenith.w>.5)lit.meta.zw=half2(half(i.mat+1u),half(i.anchor.w+1.f));
    return lit;
}
// Trace just the visible exterior clear coat, after opaque depth and before
// glazing. Restrict the effect to paint, retain the original velocity target.
[[early_fragment_tests]] fragment half4 paintTraced(Vary i [[stage_in]],half4 under [[color(0)]],
        constant Uniform&u [[buffer(0)]],device const Surface*surfaces [[buffer(1)]],
        primitive_acceleration_structure geom [[buffer(4)]],device const MirrorFace* face [[buffer(5)]],
        texture2d_array<half> paint [[texture(0)]],depth2d<float> nearMap [[texture(2)]],depth2d<float> farMap [[texture(3)]])
{
    Surface s=surfaces[i.mat];
    if(uint(s.data.z)!=0u || s.a.w>=.34 || s.b.w<=.11 || s.b.w>=.49 || max(s.a.g,s.b.g)<.074)return under;
    float3 v=u.eye.xyz-i.world;float dist=length(v);v/=max(.0001,dist);
    float limit=u.params.z>1.5?28.:10.;
    if(dist>limit||i.data.y< -1.5)return under;
    float3 n=normalize(i.normal);if(dot(n,v)<0.f)n=-n;
    float3 r=reflect(-v,n);
    float direct=powr(1.-saturate(dot(v,n)),4.65);
    float dust=smoothstep(.035,.88,i.anchor.z);
    float amount=(.058+.225*direct)*(.17+.83*dust)*(1.-smoothstep(limit*.61,limit,dist));
    if(amount<.012)return under;
    float3 street=traceStreet(i.world+n*.02,r,geom,face,surfaces,paint,nearMap,farMap,u);
    street=street/(1.+.066*street);
    return half4(half3(mix(float3(under.rgb),street,amount)),under.a);
}
[[early_fragment_tests]] fragment Lit glassTraced(Vary i [[stage_in]],half4 under [[color(0)]],
        constant Uniform&u [[buffer(0)]],device const Surface*surfaces [[buffer(1)]],
        primitive_acceleration_structure geom [[buffer(4)]],device const MirrorFace* face [[buffer(5)]],
        texture2d_array<half> paint [[texture(0)]],depth2d<float> nearMap [[texture(2)]],depth2d<float> farMap [[texture(3)]]){
    float3 v=normalize(u.eye.xyz-i.world);
    float3 n=normalize(i.normal);if(dot(n,v)<0.f)n=-n;
    float3 r=reflect(-v,n);
    if(i.data.y< -1.5&&int(i.anchor.w+.5)==3){
        float3 cabin=mix(u.bounce.rgb*.26,u.ambient.rgb*.38,smoothstep(-.34,.61,r.z));
        return glaze(i,u,surfaces,under,cabin,n,v);
    }
    float limit=u.params.z>1.5?75.:u.params.z>.5?31.:11.;
    float dist=distance(i.world,u.eye.xyz);
    float3 env;
    if(dist<limit)env=traceStreet(i.world+n*.014,r,geom,face,surfaces,paint,nearMap,farMap,u);
    if(dist>limit*.756){
        float3 far=mix(u.bounce.rgb*.36,atmosphere(r,u,false),smoothstep(-.1,.236,r.z));
        env=dist>=limit?far:mix(env,far,smoothstep(.756,1.,dist/limit));
    }
    return glaze(i,u,surfaces,under,env,n,v);
}
[[early_fragment_tests]] fragment Lit glassSimple(Vary i [[stage_in]],half4 under [[color(0)]],
        constant Uniform&u [[buffer(0)]],device const Surface*surfaces [[buffer(1)]]){
    float3 v=normalize(u.eye.xyz-i.world);float3 n=normalize(i.normal);if(dot(n,v)<0.f)n=-n;
    float3 r=reflect(-v,n);
    return glaze(i,u,surfaces,under,mix(u.bounce.rgb,atmosphere(r,u,false),smoothstep(-.05,.17,r.z)),n,v);
}
// The temporal buffer stores forward distance in metres. Mask the focal
// plane before filtering. This keeps the skin colour out of background
// samples even when only one of four samples is a foreground hair.
fragment half4 prepareLens(Full v [[stage_in]],texture2d<half,access::read> image [[texture(0)]],
                          constant float4& lens [[buffer(0)]]){
    uint2 base=uint2(v.position.xy)*2;
    float4 accum=0.;
    for(uint j=0;j<4;j++){
        float4 a=float4(image.read(base+uint2(j&1,j>>1)));
        float3 light=a.rgb*a.rgb;
        float coverage=smoothstep(lens.x+.11,lens.x+.45,a.a);
        float weight=1.+.57*smoothstep(.52,.92,max(light.r,max(light.g,light.b)));
        accum+=float4(light,1.)*(weight*coverage);
    }
    return half4(accum*.25);
}
fragment half4 softLens(Full v [[stage_in]],texture2d<half,access::read> image [[texture(0)]],
                       texture2d<half> plate [[texture(1)]],constant float4& lens [[buffer(0)]]){
    constexpr sampler tap(coord::normalized,filter::linear,address::clamp_to_edge);
    uint2 base=uint2(v.position.xy)*2;
    float z=0.;
    for(uint j=0;j<4;j++)z=max(z,float(image.read(base+uint2(j&1,j>>1)).a));
    float radius=lens.y*saturate(1.-(lens.x+.104)/max(.01,z));
    if(radius<=.56)return half4(0.);
    float phi=6.2831853*hash21(float2(base));
    float2 direction=float2(cos(phi),sin(phi));
    const float2x2 turn=float2x2(float2(-.73736888,.67549029),float2(-.67549029,-.73736888));
    float4 accum=0.;
    for(uint j=0;j<36;j++){
        direction=turn*direction;
        float t=sqrt((float(j)+.5)*(1./36.));
        accum+=float4(plate.sample(tap,v.uv+direction*(radius*t)*lens.zw));
    }
    return half4(accum*(1./36.));
}
fragment half4 compositeUI(Full v [[stage_in]],texture2d<half> scene [[texture(0)]],texture2d<half> hud [[texture(1)]],
    texture2d<half> field [[texture(2)]],texture2d<half> bokeh [[texture(3)]],constant float4 &effects [[buffer(0)]],constant float4& lens [[buffer(1)]]){
    constexpr sampler read(coord::normalized,filter::linear,address::clamp_to_edge);
    float2 p=v.uv;float2 q=p-float2(.5);
    if(effects.w<=-2.f){
        // Fit the complete exposure at 1×. Zoom and panning are local to the photograph.
        float k=effects.z*float(scene.get_height())/float(scene.get_width());
        float2 uv=.5f+effects.xy+q*max(float2(k,1.f/k),float2(1.f))/(-2.f-effects.w);
        float3 shot=all(uv>=0.f)&&all(uv<=1.f)?float3(scene.sample(read,uv).rgb):float3(.013,.032,.041);
        float4 type=float4(hud.sample(read,v.uv));
        return half4(half3(type.rgb+shot*(1-type.a)),1);
    }
    if(effects.w<0.f){
        float k=effects.z*(9.f/16.f);
        float2 uv=q*min(float2(k,1.f/k),float2(1.f))+.5;
        float3 shot=float3(scene.sample(read,uv).rgb);
        float4 type=float4(hud.sample(read,v.uv));
        return half4(half3(type.rgb+shot*(1-type.a)),1);
    }
    if(effects.w>0.f){
        // Latlong Cycles photograph, perspective projection for the selected field of view.
        constexpr sampler panoSampler(coord::normalized,filter::linear,mip_filter::linear,s_address::repeat,t_address::clamp_to_edge);
        float3 view=normalize(float3(q.x*2.f*effects.z,-q.y*2.f*effects.z/effects.w,1.f));
        float2 rot=float2(cos(effects.y),sin(effects.y));
        float3 cr=float3(view.x,view.y*rot.x-view.z*rot.y,view.z*rot.x+view.y*rot.y);
        float2 uv=float2(.5f+(atan2(cr.x,cr.z)+effects.x)/(2.f*pi),.5f-asin(clamp(cr.y,-1.f,1.f))/pi);
        float3 vista=float3(scene.sample(panoSampler,uv,level(0.)).rgb);
        float4 label=float4(hud.sample(read,v.uv));
        return half4(half3(label.rgb+vista*(1-label.a)),1);
    }
    float shift=effects.x*.032*sin(73.*length(q)-effects.y*14.);
    p+=q*shift;
    float3 c=float3(scene.sample(read,p).rgb);
    if(lens.x>0.){
        constexpr sampler point(coord::normalized,filter::nearest,address::clamp_to_edge);
        float z=float(field.sample(point,p).a);
        float radius=lens.y*saturate(1.-(lens.x+.104)/max(.01,z));
        if(radius>.59){
            float4 soft=float4(bokeh.sample(read,p));
            float factor=smoothstep(.59,2.35,radius)*smoothstep(.002,.17,soft.a);
            c=mix(c,sqrt(soft.rgb/max(.0001,soft.a)),factor);
        }
    }
    float impact=saturate(effects.z)*(smoothstep(.15,.67,length(q)));
    c=mix(c,float3(.49,.062,.03),impact);
    c=mix(c,float3(.97,.806,.53),smoothstep(.38,1.,effects.x));
    float4 h=float4(hud.sample(read,v.uv));
    // Alpha is the amount of scene free of HUD ink. UE grades only these pixels.
    return half4(half3(h.rgb+c*(1.-h.a)),half(1.-h.a));
}
