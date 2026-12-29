#pragma once
#import <Cocoa/Cocoa.h>
#import <MetalKit/MetalKit.h>
#import <AVFoundation/AVFoundation.h>
#import <QuartzCore/QuartzCore.h>
#include <compression.h>
#include <simd/simd.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <fstream>
#include <functional>
#include <map>
#include <memory>
#include <optional>
#include <queue>
#include <random>
#include <set>
#include <string>
#include <stdexcept>
#include <unordered_map>
#include <vector>
using std::string;using std::vector;using std::array;
using V2=simd_float2; using V3=simd_float3;using V4=simd_float4;using U4=simd_uint4;using Mat=simd_float4x4;
constexpr float PI=3.14159265359f, Tau=PI*2;
static const Mat I=matrix_identity_float4x4;
inline double now(){return CACurrentMediaTime();}
inline float clampf(float x,float lo=0.f,float hi=1.f){return std::max(lo,std::min(hi,x));}
inline float lerp(float x,float y,float t){return x+(y-x)*t;}
inline float wrap(float a){return remainderf(a,Tau);}
inline float angle(V2 d){return atan2f(d.y,d.x);}
inline V2 dir(float a){return V2{cosf(a),sinf(a)};}
inline V2 ortho(V2 d){return V2{-d.y,d.x};}
inline V2 unit(V2 d){float l=simd_length(d);return l<.00001f?V2{}:d/l;}
inline V3 unit(V3 d){float l=simd_length(d);return l<.00001f?V3{}:d/l;}
inline V3 vec(V2 d,float z=0){return V3{d.x,d.y,z};}
inline V4 vec(V3 d,float w=0){return V4{d.x,d.y,d.z,w};}
inline V3 axis(float yaw,float pitch){return vec(dir(yaw)*cosf(pitch),sinf(pitch));}
inline float ease(float t){t=clampf(t);return t*t*(3-2*t);}
inline float distance(V2 a,V2 b){return simd_distance(a,b);}
inline Mat T(V3 p){Mat m=I; m.columns[3]=vec(p,1);return m;}
inline Mat S(float s){Mat m=I;m.columns[0].x=m.columns[1].y=m.columns[2].z=s;return m;}
inline Mat scale3(V3 s){Mat m=I;m.columns[0].x=s.x;m.columns[1].y=s.y;m.columns[2].z=s.z;return m;}
inline Mat rotateAround(V3 l,float a){return simd_matrix4x4(simd_quaternion(a,l));}
inline Mat R(float a){return rotateAround(V3{0,0,1},a);}
inline Mat Ry(float a){return rotateAround(V3{0,1,0},a);}
inline Mat Rx(float a){return rotateAround(V3{1,0,0},a);}
inline Mat operator*(const Mat& a,const Mat& b){return simd_mul(a,b);}
inline V4 operator*(const Mat& a,V4 b){return simd_mul(a,b);}
inline Mat place(V3 pos,float heading){return T(pos)*R(heading);}
inline V3 point(Mat m,V3 p){V4 t=m*vec(p,1);return t.xyz;}
inline V3 origin(Mat m){return m.columns[3].xyz;}
inline Mat rows(V4 a,V4 b,V4 c,V4 d){return simd_transpose(Mat{a,b,c,d});}
inline string str(NSString *t){return t?string(t.UTF8String):string();}
inline NSString *ns(const string &t){return [NSString stringWithUTF8String:t.c_str()];}
inline bool has(const string&s,const string&p){return s.find(p)!=string::npos;}
inline bool starts(const string&s,const string&p){return s.compare(0,p.size(),p)==0;}
inline void check(bool good,const string&message){if(!good)throw std::runtime_error(message);}
inline NSString *root=nil;
inline NSString *file(NSString *name){return [root stringByAppendingPathComponent:name];}
inline NSData *readData(NSString *path){
    NSError *err=nil;
    NSData *data=[NSData dataWithContentsOfFile:path options:NSDataReadingMappedIfSafe error:&err];
    if(!data)throw std::runtime_error(str([NSString stringWithFormat:@"%@ · %@",path,err.localizedDescription]));
    return data;
}
inline id jsonPath(NSString *path){
    NSError *err=nil;id obj=[NSJSONSerialization JSONObjectWithData:readData(path) options:0 error:&err];
    if(!obj)throw std::runtime_error(str(err.localizedDescription));return obj;
}
inline id json(NSString *name){return jsonPath(file(name));}
inline float val(NSArray *a,int k){return [a[k] floatValue];}
inline V3 v3(NSArray *a){return {val(a,0),val(a,1),val(a,2)};}
inline V4 v4(NSArray *a,int k=0){return {val(a,k),val(a,k+1),val(a,k+2),val(a,k+3)};}
inline Mat matrixOf(NSArray *a){return rows(v4(a),v4(a,4),v4(a,8),V4{0,0,0,1});}
inline NSArray *encode3(V3 p){return @[@(p.x),@(p.y),@(p.z)];}
struct Camera{
    V3 eye={0,0,0},aim={1,0,0};float fov=68;
    V3 right()const{return unit(simd_cross(aim,V3{0,0,1}));}
    V3 up()const{return simd_cross(right(),aim);}
    float tangent()const{return tanf(fov*PI/360);}
    Mat matrix(float aspect,float near=.046)const{
        V3 a=right()/tangent(),b=up()*aspect/tangent();
        return rows(vec(a,-simd_dot(a,eye)),vec(b,-simd_dot(b,eye)),V4{0,0,0,near},vec(aim,-simd_dot(aim,eye)));
    }
    static Camera look(V3 eye,V3 at,float f=68){return {eye,unit(at-eye),f};}
};
struct Grid {
    NSData *data;int w,h;V2 pos;float step; const float *z;const uint8_t *wall,*type;
    void load(NSString *path){
        data=readData(file(path));auto u=(const uint32_t*)data.bytes;auto fp=(const float*)data.bytes;
        w=u[0];h=u[1];pos={fp[2],fp[3]};step=fp[4];z=fp+5;
        check(data.length==20+size_t(w*h)*6,"map size mismatch");
        wall=(const uint8_t*)(z+w*h);type=wall+w*h;
    }
    bool covers(V2 p,float margin=1)const{p=(p-pos)/step;return p.x>=margin&&p.y>=margin&&p.x<w-1-margin&&p.y<h-1-margin;}
    int index(V2 p)const{p=(p-pos)/step;return std::clamp((int)roundf(p.x),0,w-1)+w*std::clamp((int)roundf(p.y),0,h-1);}
    V2 at(int j)const{return pos+V2{float(j%w),float(j/w)}*step;}
    float height(V2 p)const{
        V2 q=(p-pos)/step;int a=std::clamp(int(q.x),0,w-2),b=std::clamp(int(q.y),0,h-2);
        int j=a+b*w;float u=clampf(q.x-a),v=clampf(q.y-b);
        return lerp(lerp(z[j],z[j+1],u),lerp(z[j+w],z[j+w+1],u),v);
    }
};
struct Track {
    vector<V3> knots;vector<float> meters;
    void load(NSArray *arr){
        for(NSArray *pt in arr){auto p=v3(pt);float s=meters.empty()?0:meters.back()+simd_distance(knots.back(),p);knots.push_back(p);meters.push_back(s);}
    }
    float length()const{return meters.back();}
    V3 at(float s)const{
        s=clampf(s,0,length());
        int b=std::clamp(int(std::upper_bound(meters.begin(),meters.end(),s)-meters.begin()),1,(int)knots.size()-1);
        float t=(s-meters[b-1])/std::max(.0001f,meters[b]-meters[b-1]);return knots[b-1]+(knots[b]-knots[b-1])*t;
    }
    V2 heading(float s,float smooth=2.f)const{return unit(V2((at(s+smooth)-at(s-smooth)).xy));}
    V3 lane(float s,float lane)const{return at(s)+vec(ortho(heading(s))*lane);}
    float nearest(V2 pos,float*diff=nullptr)const{
        float d=INFINITY;int k=0;
        for(size_t i=0;i<knots.size();++i){
            float l=simd_length_squared(pos-knots[i].xy);if(l<d){d=l;k=i;}
        }
        float s=meters[k]+simd_dot(pos-knots[k].xy,heading(meters[k],.8f));
        if(diff)*diff=distance(pos,at(s).xy);return clampf(s,0,length());
    }
};
struct Map {
    struct Resident {
        V3 p; float yaw,size; int model; string key,title; bool indoors;
        bool passing=false,crew=false;
        V2 a={},b={};
    };
    std::array<vector<Resident>,2> residents;
    struct Room{V2 door;float facing,z,xMin,xMax,depth,width;string key,title;bool added;};
    vector<Room> rooms[2];
    Grid town[2],land[2];array<Track,5> roads;
    // A one-metre elevation grid averages a raised causeway with the sand
    // outside its curb. Sample the actual deck between the Blender spline knots.
    struct Deck{
        V3 a,delta;V2 tangentA,tangentB;float invD2,bankA,bankB;
        // The cross-sections slide along the spline. At the fork, a point
        // may be over both road surfaces. A pedestrian stands on the upper one.
        float top(V2 p)const{
            V2 q=p-a.xy;
            float left=simd_dot(q,tangentA),right=simd_dot(delta.xy-q,tangentB);
            if(left<-.0001f||right<-.0001f)return -INFINITY;
            float t=clampf(left/std::max(.00001f,left+right));
            V2 side=ortho(tangentA*(1.f-t)+tangentB*t);
            return a.z+t*delta.z+simd_dot(q-delta.xy*t,side)*lerp(bankA,bankB,t);
        }
    };
    std::unordered_map<int,vector<Deck>> deckTiles;
    static int tile(float v){return int(floorf(v*.25f));}
    void indexDecks(NSDictionary *paths,NSDictionary *slopes){
        deckTiles.clear();
        for(NSString *key in paths){
            NSArray *points=paths[key],*bank=slopes[key];
            auto tangent=[&](NSUInteger j){
                return unit(V2((v3(points[std::min(j+1,points.count-1)])-v3(points[j?j-1:0])).xy));
            };
            for(NSUInteger j=1;j<points.count;j++){
                V3 a=v3(points[j-1]),b=v3(points[j]),d=b-a;
                float q=simd_length_squared(d.xy);if(q<.000001f)continue;
                const Deck deck={a,d,tangent(j-1),tangent(j),1/q,[bank[j-1] floatValue],[bank[j] floatValue]};
                for(int y=tile(std::min(a.y,b.y)-4);y<=tile(std::max(a.y,b.y)+4);y++)
                    for(int x=tile(std::min(a.x,b.x)-4);x<=tile(std::max(a.x,b.x)+4);x++)
                        deckTiles[x+y*2048].push_back(deck);
            }
        }
    }
    void load(){
        for(int i=0;i<2;i++){
            NSString *e=i?@"modern":@"old";
            residents[i].clear();
            for(NSDictionary *a in json(@"Residents.json")[e]){
                residents[i].push_back({v3(a[@"p"]),[a[@"yaw"] floatValue],[a[@"size"] floatValue],
                    [a[@"model"] intValue],str(a[@"key"]),str(a[@"kind"]),[a[@"task"] isEqualToString:@"room"]});
                auto &r=residents[i].back();
                r.passing=[a[@"task"] isEqualToString:@"walk"];r.crew=[a[@"task"] isEqualToString:@"crew"];
                if(r.passing){
                    r.a=V2{[a[@"start"][0] floatValue],[a[@"start"][1] floatValue]};
                    r.b=V2{[a[@"end"][0] floatValue],[a[@"end"][1] floatValue]};
                }
            }
            rooms[i].clear();
            for(NSDictionary *a in json([e stringByAppendingString:@"-rooms.json"])){
                V3 d=v3(a[@"threshold"]);float facing=v3(a[@"direction"]).y;
                float extent=[a[@"width_m"] floatValue]*.5f;
                bool house=[a[@"id"] isEqualToString:@"house"];
                rooms[i].push_back({d.xy,facing,d.z,house?-2.65f:-extent,house?3.2f:extent,
                  [a[@"depth_m"] floatValue],[a[@"clear_width_m"] floatValue],str(a[@"id"]),str(a[@"title"]),[a[@"new"] boolValue]});
            }
            town[i].load([e stringByAppendingString:@"town.nav"]);land[i].load([e stringByAppendingString:@"plateau.nav"]);
        }
        NSDictionary *trackData=json(@"Roads.json");
        NSArray *a=trackData[@"routes"];
        NSMutableDictionary *allDecks=[trackData[@"built"] mutableCopy];
        allDecks[@"south"]=a[0];
        indexDecks(allDecks,trackData[@"slopes"]);
        for(int r=0;r<5;r++)roads[r].load(a[r]);
    }
    const Grid &grid(int era,V2 p)const{return town[era].covers(p)?town[era]:land[era];}
    float surface(int era,V2 p)const{
        float base=grid(era,p).height(p);
        if(era||p.x>247)return base;
        auto iter=deckTiles.find(tile(p.x)+tile(p.y)*2048);
        if(iter==deckTiles.end())return base;
        float z=base,best=4.f*4.f,highest=-INFINITY;
        for(auto &d:iter->second){
            float u=clampf(simd_dot(p-d.a.xy,d.delta.xy)*d.invD2);
            V3 c=d.a+d.delta*u;float gap=simd_length_squared(c.xy-p);
            if(gap<=3.64f*3.64f)highest=std::max(highest,d.top(p));
            if(gap<best){z=c.z;best=gap;}
        }
        if(std::isfinite(highest))return highest;
        if(best<=3.64f*3.64f||fabsf(base-z)<.48f)return base;
        float mix=ease((4.f-sqrtf(best))/.36f);
        return lerp(base,z,mix);
    }
    bool solid(int era,V2 p)const{auto& g=grid(era,p);return !g.covers(p)||g.wall[g.index(p)]!=0;}
};

