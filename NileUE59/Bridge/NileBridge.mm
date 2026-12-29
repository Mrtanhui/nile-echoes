#include "NileBridge.h"
#import <CoreVideo/CoreVideo.h>
#include "Core/HUD.hpp"
#include "Core/Audio.hpp"
#include "Core/Photography.hpp"
#include "Core/Cinema.hpp"
#include "Core/FramePacing.hpp"
#include "Core/EraResidency.hpp"
#include <atomic>
#include <condition_variable>
#include <limits>
#include <mutex>
#include <new>

namespace {
using Mutex=std::mutex;
using PoolGuard=std::lock_guard<Mutex>;
using Lock=std::unique_lock<Mutex>;
std::atomic_bool openContext{false};

int rate(int fps) { return fps<=0?60:std::clamp(fps,15,240); }
void store3(float* dst,V3 src) { dst[0]=src.x;dst[1]=src.y;dst[2]=src.z; }
void copyError(char *buf,int n,const char *what){
    if(buf&&n>0)snprintf(buf,size_t(n),"%s",what?what:"Unknown error");
}
struct QueueScope{
    explicit QueueScope(void* q){nileRequestedMetalQueue=q;}
    ~QueueScope(){nileRequestedMetalQueue=nullptr;}
};

// The IOSurface is simultaneously a CoreVideo image and a Metal render target.
// No locks on pixel data, CPU reads, or uploads occur in the normal display path.
struct SurfaceSlot {
    CVPixelBufferRef pixel=nullptr;
    CVMetalTextureRef cv=nullptr;
    Tex target=nil;
    int width=0,height=0,sw=0,sh=0;
    int readers=0;
    uint64_t serial=0;
    enum Stage{Empty,Encoding,Committed,Complete} stage=Empty;
    SurfaceSlot()=default;
    SurfaceSlot(const SurfaceSlot&)=delete;
    SurfaceSlot& operator=(const SurfaceSlot&)=delete;
    ~SurfaceSlot(){clear();}
    void clear(){
        target=nil;
        if(cv){CFRelease(cv);cv=nullptr;}
        if(pixel){CVPixelBufferRelease(pixel);pixel=nullptr;}
        width=height=0;
    }
    void resize(CVMetalTextureCacheRef cache,int w,int h){
        if(target&&w==width&&h==height)return;
        clear();
        NSDictionary *attrs=@{(__bridge NSString*)kCVPixelBufferIOSurfacePropertiesKey:@{},
                              (__bridge NSString*)kCVPixelBufferMetalCompatibilityKey:@YES};
        auto status=CVPixelBufferCreate(kCFAllocatorDefault,w,h,kCVPixelFormatType_32BGRA,
                  (__bridge CFDictionaryRef)attrs,&pixel);
        check(status==kCVReturnSuccess&&pixel,"CVPixelBufferCreate "+std::to_string(status));
        NSDictionary *usage=@{(__bridge NSString*)kCVMetalTextureUsage:
            @(MTLTextureUsageRenderTarget|MTLTextureUsageShaderRead)};
        status=CVMetalTextureCacheCreateTextureFromImage(kCFAllocatorDefault,cache,pixel,
            (__bridge CFDictionaryRef)usage,displayFmt,w,h,0,&cv);
        check(status==kCVReturnSuccess&&cv,"CVMetalTextureCacheCreateTextureFromImage "+std::to_string(status));
        target=CVMetalTextureGetTexture(cv);
        check(target&&target.pixelFormat==displayFmt&&(target.usage&MTLTextureUsageRenderTarget),"Metal display target format");
        width=w;height=h;
    }
};

// Three producer surfaces and one spare handle a deferred UE render-thread read.
// A producer may not recycle a surface until both writer AND readers finish.
struct FramePool {
    std::array<SurfaceSlot,4> slots;
    CVMetalTextureCacheRef cache=nullptr;
    Mutex gate;
    std::condition_variable available;
    struct Stamp {
        uint64_t serial;
        double start,end,observed,sceneBegin,hudBegin,hudEnd;
        bool hudUpdated;
    };
    vector<Stamp> stamps;
    std::array<float,96> cadence{};
    uint64_t ticks=0;
    double lastEnd=0;
    bool measuring=false;
    uint64_t submitted=0,completed=0,skipped=0;
    int producing=0;
    float gpuMS=0;
    bool ordered=false;
    string failure;
    explicit FramePool(GPU& gpu){
        ordered=nileRequestedMetalQueue&&((__bridge void*)gpu.queue==nileRequestedMetalQueue);
        auto status=CVMetalTextureCacheCreate(kCFAllocatorDefault,nullptr,gpu.device,nullptr,&cache);
        check(status==kCVReturnSuccess&&cache,"CVMetalTextureCacheCreate "+std::to_string(status));
    }
    ~FramePool(){if(cache)CFRelease(cache);}
    int latest(bool allowPending) const {
        int index=-1;
        for(int i=0;i<int(slots.size());i++){
            const auto& s=slots[i];
            if(s.stage!=SurfaceSlot::Complete&&!(allowPending&&ordered&&s.stage==SurfaceSlot::Committed))continue;
            if(index<0||s.serial>slots[index].serial)index=i;
        }
        return index;
    }
    int candidate() const {
        // HUD / pose / per-instance data are triple-buffered for two writers.
        if(producing>=2)return -1;
        const int recent=latest(false);
        int choice=-1;
        for(int i=0;i<int(slots.size());i++){
            const auto& s=slots[i];
            if(s.readers||s.stage==SurfaceSlot::Committed||s.stage==SurfaceSlot::Encoding)continue;
            if(s.stage==SurfaceSlot::Empty)return i;
            if(i==recent)continue;
            if(choice<0||s.serial<slots[choice].serial)choice=i;
        }
        if(choice<0&&recent>=0&&!slots[recent].readers)choice=recent;
        return choice;
    }
    int reserve(){
        Lock lock(gate);
        // Never stall the game thread for an entire presentation period.
        if(candidate()<0&&failure.empty())available.wait_for(lock,std::chrono::microseconds(850),[this]{
            return candidate()>=0||!failure.empty();
        });
        if(!failure.empty())throw std::runtime_error(failure);
        int i=candidate();
        if(i<0){++skipped;return i;}
        auto& s=slots[i];s.stage=SurfaceSlot::Encoding;
        ++producing;return i;
    }
    void cancel(int i){
        {PoolGuard lock(gate);slots[i].stage=SurfaceSlot::Empty;--producing;}
        available.notify_all();
    }
    void drain(){
        Lock lock(gate);
        available.wait(lock,[this]{return producing==0;});
    }
};

struct Lease {
    std::shared_ptr<FramePool> owner;
    int slot;
    ~Lease(){
        if(!owner)return;
        {PoolGuard lock(owner->gate);--owner->slots[slot].readers;}
        owner->available.notify_one();
    }
};

struct Reservation {
    FramePool& owner;
    int index;
    bool committed=false;
    ~Reservation(){if(!committed&&index>=0)owner.cancel(index);}
};
}

struct NileBridge {
    Renderer renderer;
    EraResidency terrain;
    Game game;
    Audio audio;
    HUD panel;
    Cinema movie;
    StudioRender camera;
    FramePacing pacing;
    std::shared_ptr<FramePool> pool;
    std::optional<Frame> frame;
    std::optional<Camera> customView;
    std::array<std::optional<Camera>,4> galleryViews;
    bool draggingDivider=false;
    std::array<NileLight,64> accents{};
    int accentCount=0,visibleAccents=0,still=-1;
    bool previousBare=false;
    string error;
    Tex ink=nil;
    bool muted=false,bare=false,background=false,dirty=true,focused=true;
    int targetFPS=60,previousPreference=60,limit=0,route=-1;
    int displayWidth=0,displayHeight=0,sceneWidth=0,sceneHeight=0;
    int inkWidth=0,inkHeight=0,highlight=-2;
    Page drawn=Title;
    float hudAge=0;
    explicit NileBridge(const NileOptions& options):
        pool(std::make_shared<FramePool>(renderer.gpu)),muted(options.muted!=0),bare(options.bare!=0),
        background(options.background!=0),targetFPS(rate(options.targetFPS)){
        auto& g=game;
        // Allow a control run for an isolated QA profile, never a player option.
        if(background)if(const char *value=getenv("NILE_CUT_WIDTH")){
            int w=atoi(value);
            if(w==0||w==1376||w==1536||w==1664||w==1792)pacing.entryWidth=w;
        }
        g.configure(ns(options.saves));
        check(g.saveDir!=nil,"无法建立 UE 独立存档目录。");
        previousPreference=g.settings.fps;
        if(!options.targetFPS)targetFPS=previousPreference;
        if(options.quality>=0)g.settings.quality=std::clamp(options.quality,0,2);
        for(int era:{1,0}){
            if(options.progress)options.progress(options.progressContext,era?1:2);
            renderer.load(era);
            g.link(renderer.world[era]);
        }
        // Day changes should never trigger a new 32 MiB read in the draw loop.
        if(options.progress)options.progress(options.progressContext,3);
        for(int day=0;day<3;day++)renderer.skyFor(day);
        // Control path only for isolated benchmark profiles.
        const bool allowHint=!(background&&getenv("NILE_COLD_ERAS"));
        terrain.start(renderer,allowHint);
        if(options.startSpot>=6&&options.startSpot<=9)g.pilotSpot(options.startSpot);
        else g.showTitle();
        fprintf(stderr,"Nile UE bridge: %s queue, %zu IOSurface slots, %s\n",
            pool->ordered?"shared":"independent",pool->slots.size(),renderer.gpu.device.name.UTF8String);
    }
    void blur(){
        if(background)return;
        if(game.active()&&game.playing){game.save(false);game.view(Pause);}
        terrain.active(false);
        game.held.fill(false);audio.mute();dirty=true;focused=false;
    }
    void key(int key,bool down){
        if(key<0||key>=int(game.held.size()))return;
        if(down&&game.active()&&key==50){bare=!bare;dirty=true;return;}
        if(down&&game.active()&&key==42){
            auto& glass=renderer.glass;glass.enabled=!glass.enabled;
            bool shown=glass.enabled&&glass.scene&&game.settings.quality>=1;
            game.notify(shown?"街景反射开启":"简化反射","现代室外玻璃    ·    反斜线键切换",2.2f);
        }else game.keys(key,down);
        dirty=true;
    }
    void mouse(int action,float u,float v,float dx,float dy){
        auto& g=game;
        if(!std::isfinite(u)||!std::isfinite(v)||!std::isfinite(dx)||!std::isfinite(dy))return;
        if(g.portraitMode){
            if(action==NILE_MOVE||action==NILE_DRAG){
                g.orbit=wrap(g.orbit-dx*.0046f*g.settings.sensitivity);
                g.orbitHeight=clampf(g.orbitHeight-dy*.0029f*g.settings.sensitivity*(g.settings.invert?-1.f:1.f),-.25f,.52f);
            }else if(action==NILE_WHEEL)g.orbitFov=clampf(g.orbitFov-dy*.61f,35.f,69.f);
            else if(action==NILE_RIGHT_DOWN)g.tap(K::Esc);
            else if(action==NILE_LEFT_DOWN)g.tap(K::Space);
            dirty=true;return;
        }
        if(g.page==Exhibition){
            if(action==NILE_LEFT_UP){draggingDivider=false;return;}
            if(action==NILE_LEFT_DOWN){
                int index=panel.hover(u,v);
                if(index>=60&&index<64)g.openPlate(index-60);
                else if(index==64)g.tap(K::Tab);
                else if(index==65)g.tap(K::Esc);
                else if(index==66)g.tap(K::Space);
                else if(g.galleryMode==1){draggingDivider=true;g.gallerySplit=clampf(u,.025,.975);}
                else g.tap(K::Space);
                dirty=true;
            }
            if(action==NILE_MOVE&&draggingDivider&&g.galleryMode==1){
                float value=clampf(u,.025,.975);
                if(fabsf(value-g.gallerySplit)>.00045f){g.gallerySplit=value;dirty=true;}
            }
            if(action==NILE_RIGHT_DOWN){g.tap(K::Esc);dirty=true;}
            return;
        }
        draggingDivider=false;
        switch(action){
            case NILE_DRAG:
                if(g.page==Vista){g.panoDrag(dx,-dy);break;}
                [[fallthrough]];
            case NILE_MOVE:
                if(g.active()){g.look(dx,dy);return;}
                else{
                    int k=panel.hover(u,v);
                    if(g.page==Vista&&g.directory&&k>=0&&k<g.currentShelf().count){
                        int i=g.currentShelf().start+k;
                        if(g.catalogCursor!=i){g.catalogCursor=i;dirty=true;}
                    }
                    if(k>=0&&k<int(g.choices().size())&&k!=g.slot){g.slot=k;dirty=true;}
                    return;
                }
            case NILE_LEFT_DOWN:
                if(g.active())g.keys(K::Action);
                else{
                    int k=panel.hover(u,v);
                    if(g.page==Title&&k==67)g.tap(K::V);
                    else if(g.page==Casting&&g.portraitWide){
                        if(k==9)g.tap(K::Esc);
                        else if(k==11)g.tap(K::Right);
                        else if(k==12||g.portraitClean)g.tap(K::Space);
                        else g.tap(u<.5f?K::Left:K::Right);
                    }
                    else if(g.page==Casting&&k==10)g.tap(K::V);
                    else if(g.page==Vista)g.guideClick(k);
                    else if(g.page==Prints)g.stripClick(k);
                    else if(g.page==Bag&&k==8)g.openStrips(false);
                    else if(g.page==Casting&&k==8)g.tap(K::T);
                    else if(g.page==Casting&&k==9)g.tap(K::Esc);
                    else if(g.page==Dialogue||g.page==Developing)g.tap(K::E);
                    else if(k>=0&&k<int(g.choices().size())){g.slot=k;g.accept();}
                }
                break;
            case NILE_LEFT_UP:g.keys(K::Action,false);break;
            case NILE_RIGHT_DOWN:
                if(g.active())g.keys(K::Block);
                else if(g.page==Casting&&g.portraitWide)g.tap(K::Esc);
                break;
            case NILE_RIGHT_UP:g.keys(K::Block,false);break;
            case NILE_WHEEL:
                if(g.page==Vista)g.panoZoom(dy);
                else if(g.active())g.zoom=clampf(g.zoom-dy*.013f,.62f,1.71f);
                break;
            default:return;
        }
        dirty=true;
    }
    void jump(int spot){
        if(still>=0)photoSpot(-1);
        if(!spot){
            if(game.playing)game.toTitle();else game.showTitle();
        }else if(spot>=6&&spot<=9){
            if(game.autosave&&game.playing&&!game.save(false))return;
            game.pilotSpot(spot);
        }
        route=-1;dirty=true;
    }
    // Extra regression cases for the cockpit, two desert tracks, lit interior,
    // the monument and a bending wake. Only the throwaway test profile can run
    // these. They are kept separate from the six original reference routes.
    void excursion(int section,float a){
        auto& g=game;
        if(!background)return;
        if(route!=section){
            jump(section==6?9:section==9?7:section==11?8:6);
            if(!g.active()||g.autosave)return;
            route=section;
            g.held.fill(false);
            if(section==6){
                g.day=2;g.tap(K::F);g.tap(K::X);
            }else if(section==7||section==8){
                bool single=section==7;
                g.day=single?0:1;
                g.hero=single?2:1;
                g.selectPath(single?2:1);
                auto& r=g.mounts[single?Horse:Cart];
                g.warp(r.p.xy+ortho(dir(r.yaw))*(single?-1.02f:1.66f),r.yaw,0);
                g.tap(K::F);
                if(g.road()){
                    auto& tr=g.map.roads[g.path];
                    r.s=single?714.f:187.f;
                    r.p=tr.lane(r.s,r.lane);
                    r.yaw=angle(tr.heading(r.s));g.camYaw=g.yaw=r.yaw;g.pos=r.p;
                    g.tap(K::Z);
                }
            }else if(section==9){
                const auto& shop=g.map.rooms[1].at(12);
                g.day=0;g.warp(shop.door+V2{0,shop.facing*1.22f},shop.facing*PI/2.f,1);
                if(!g.first)g.tap(K::X);
            }else if(section==10){
                g.day=0;g.warp(V2{51.f,-12.f},PI,0);g.tap(K::Q);g.pos.z=15.4f;
                if(!g.first)g.tap(K::X);
            }else if(section==11){
                g.day=1;g.tap(K::F);
            }
            g.fade=0;g.cut=true;
        }
        if(section==6){
            g.held[K::W]=a>.52f&&a<1.66f;
            g.held[K::Space]=a>=1.66f&&a<2.46f;
            g.camYaw=g.yaw+.146f*sinf(.91f*a);
            g.pitch=-.14f+.046f*sinf(.83f*a);g.lookRest=1.f;
        }else if(section==7||section==8){
            g.held[K::Shift]=section==7&&a>1.35f;
            g.camYaw=g.yaw+(section==7?-.48f:.43f)*sinf(.52f*a);
            g.pitch=section==7?-.191f:-.234f;
            g.lookRest=1.f;
        }else if(section==9){
            g.camYaw=-PI/2.f+.84f*sinf(.69f*a);g.pitch=-.197f+.118f*sinf(.82f*a);
        }else if(section==10){
            float t=clampf(a/9.f);
            g.pos=V3{51.f-10.f*t,-12.f+24.f*t,15.4f+2.f*t};
            g.camYaw=angle(V2{0,0}-g.pos.xy);g.pitch=.056f;
        }else if(section==11){
            g.held[K::W]=a>.12f&&a<7.08f;
            g.held[K::A]=a>2.06f&&a<2.68f;
            g.held[K::D]=a>5.6f&&a<6.05f;
        }
    }
    void drive(int section,float a){
        auto& g=game;
        // Orbit inspection across the eight playable costumes. The view,
        // depth of field and pose are the same ones used by the player's F4.
        if(section>=12&&section<20&&background&&std::isfinite(a)){
            const int actor=(section-12)%4;
            const bool city=section<16;
            if(route!=section){
                g.hero=actor;
                jump(city?7:8);
                if(!g.active()||g.autosave)return;
                if(city&&actor==1)g.warp(V2{367.7f,-225.6f},-PI/2.f,1);
                if(!city&&actor==2)g.warp(V2{351.04f,-232.95f},-PI/2.f,0);
                if(!city&&actor==3)g.warp(V2{250.69f,-238.11f},-2.99f,0);
                g.yaw=g.camYaw=city?g.yaw:(actor==3?-2.99f:-PI/2.f);
                g.day=city?(actor==1?2:actor==2?1:0):(actor==1?2:actor==3?0:1);
                g.t=7.f;g.cut=true;g.fade=0;route=section;
                g.tap(118);g.lensClean=true;
            }
            float u=clampf(a/5.f);
            g.orbit=actor==1?-.62f+.94f*u:actor==2?-.48f+.86f*u:.78f-1.09f*u;
            g.orbitHeight=.142f-.106f*u;
            g.orbitFov=48.f-9.f*u;
            return;
        }
        if(section>=6&&section<12&&std::isfinite(a)){excursion(section,a);return;}
        if(section<0||section>=6||!std::isfinite(a)){
            if(route>=0)g.held[K::W]=false;
            route=-1;return;
        }
        if(route!=section){
            jump(section==1?9:section<3?7:8);
            if(!g.active()||g.autosave)return;
            route=section;
            g.day=section==2||section==5?2:section==1||section==4?1:0;
            if(section==1||section==4||section==5)g.tap(K::F);
            if(section==2||section==5)g.tap(K::X);
        }
        g.held[K::W]=(section==0||section==1||section==4||section==5)&&a>.4f&&a<7.6f;
        if(section==2||section==3||section==0){
            g.camYaw=(section==3?1.91f:.22f)+(section==0?.18f:.73f)*sinf(a*.75f);
            g.lookRest=1.0f;
        }
    }
    void setLights(const NileLight* inputs,int count){
        accentCount=0;
        if(!inputs||count<=0)return;
        for(int i=0;i<std::min(64,count);i++){
            const auto& l=inputs[i];
            bool valid=(l.era==0||l.era==1)&&std::isfinite(l.radius)&&l.radius>0&&l.radius<=10000.f;
            for(int c=0;c<3;c++){
                valid=valid&&std::isfinite(l.position[c])&&std::isfinite(l.color[c])&&l.color[c]>=0&&
                    std::isfinite(l.energy[c])&&l.energy[c]>=0;
            }
            if(valid)accents[accentCount++]=l;
        }
    }
    void setView(const NileView* input){
        if(!input){
            if(customView){game.cut=true;customView.reset();}
            return;
        }
        V3 eye={input->eye[0],input->eye[1],input->eye[2]};
        V3 axis={input->aim[0],input->aim[1],input->aim[2]};
        if(!std::isfinite(simd_length_squared(eye))||!std::isfinite(simd_length_squared(axis))||
           simd_length_squared(axis)<1.e-10f||!std::isfinite(input->fov)||input->fov<1.f||input->fov>=179.f)return;
        V3 aim=unit(axis);
        if(simd_length_squared(aim.xy)<1.e-10f)return; // parallel to the up vector
        if(!customView||simd_distance_squared(eye,customView->eye)>1.e-10f||
           simd_distance_squared(aim,customView->aim)>1.e-10f||fabsf(input->fov-customView->fov)>.0001f)game.cut=true;
        customView=Camera{eye,aim,input->fov};
    }
    void photoSpot(int index){
        if(!background||index>3)return;
        if(index<0){
            if(still>=0){bare=previousBare;dirty=true;game.cut=true;customView.reset();still=-1;}
            return;
        }
        if(still<0)previousBare=bare;
        still=index;route=-1;bare=true;dirty=true;customView.reset();
        auto& g=game;
        g.plateScene(index);
        if(index==1)customView=Camera::look(V3{358,-228,3.4f},V3{353,-211,0},76.f);
        if(index==2){
            Mat m=place(g.pos,g.yaw);
            customView=Camera::look(point(m,V3{1.32f,1.01f,1.69f}),point(m,V3{0,0,1.42f}),49.f);
        }
    }
    void photo(int width,int height){
        auto& g=game;
        if(g.renderRequest){
            g.renderRequest=false;
            if(frame){
                // Only the standalone live-photo test is compiled with the preview flag.
#if defined(NILE_CAMERA_PREVIEW_TEST)
                constexpr int big=512, samples=3;
#else
                const auto& option=g.settings.photo();
                int big=option.width, samples=option.samples;
#endif
                string problem=camera.begin(*frame,g.support(@"Blender 相册"),big,int(roundf(big*float(height)/width)),samples,g.saveBlend,g.settings.spareGPU);
                if(!problem.empty())g.notify("取景未完成",problem,5);
                else {g.renderBusy=true;g.renderStart=now();g.notify(g.settings.spareGPU?"Blender 正在后台渲染":"Blender 正在用 Metal 渲染","完成后按 L 查看本地相册。",4);}
            }
            dirty=true;
        }
        if(g.renderBusy){
            int status=camera.checkStatus();
            if(status){
                g.renderBusy=false;
                g.notify(status>0?"Blender 渲染完成":"渲染出现错误",status>0?"按 L 查看本地相册":"按 L 检查本次取景的 Blender.log",6);
                dirty=true;
            }
        }
        if(g.albumRequest){
            g.albumRequest=false;
            if(!background&&g.saveDir){
                NSString* dest=g.support(@"Blender 相册");
                [NSFileManager.defaultManager createDirectoryAtPath:dest withIntermediateDirectories:YES attributes:nil error:nullptr];
                if(g.active())g.view(Pause);
                dispatch_async(dispatch_get_main_queue(),^{[NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:dest]];});
            }
            dirty=true;
        }
    }
    bool needsScene(){
        auto& g=game;
        return (g.page==Exhibition&&g.galleryMode>0)||g.page==Playing||g.page==Pause||(g.page==Dialogue&&panel.artFor(g).empty())||(g.page==Decide&&g.playing);
    }
    void prepareFrame(float dt){
        auto& w=renderer.world[game.era];
        if(!frame||frame->world!=&w)frame.emplace(w);
        auto& f=*frame;
        f.rewindForTick();
        game.present(f,still>=0?1.f/60.f:dt);
        if(game.page==Exhibition&&game.slot>=0&&game.slot<4&&galleryViews[game.slot])
            f.cam=*galleryViews[game.slot];
        else if(customView)f.cam=*customView;
        if((game.page==Exhibition&&game.slot==2)||still==2){
            V3 focus=game.pos+up(1.567f)+vec(dir(game.yaw)*.071f);
            f.lensFocus=std::max(.45f,simd_dot(focus-f.cam.eye,f.cam.aim));
        }
        if(f.lensFocus>0){
            // A bounce card, a cool fill and a short kicker are confined to
            // the portrait. They track the optical axis, not a screen mask.
            V3 axis=f.cam.aim,side=f.cam.right(),vertical=f.cam.up();
            V3 subject=f.cam.eye+axis*f.lensFocus;
            float key=f.timeOfDay==2?2.27f:f.timeOfDay==1?4.27f:
                .28f+2.74f*clampf(.66f+simd_dot(axis,unit(V3{.63f,.474f,.71f})));
            auto bounce=[&](V3 location,float size,float power,V3 color){
                f.lights.push_back({vec(location,4.65f),vec(color*power,14),vec(unit(subject-location),.30f),V4{size,-1,power,-4}});
            };
            bounce(f.cam.eye-side*1.184f+vertical*.91f,.65f,key,V3{1,.857,.696});
            bounce(f.cam.eye+side*.76f-vertical*.133f,.79f,key*.42f,V3{.632,.816,1});
            bounce(subject+axis*.54f-side*.835f+vertical*.74f,.49f,key*.54f,V3{1,.69f,.423f});
        }
        // Add physically positioned UE accent lights after gameplay lights.
        // No emissive billboard, no collision and no shadow atlas slot assigned.
        for(int i=0;i<accentCount;i++){
            const auto& l=accents[i];
            if(l.era!=f.era)continue;
            const float e=l.energy[f.timeOfDay];
            if(e<=0)continue;
            V3 p={l.position[0],l.position[1],l.position[2]};
            if(simd_distance_squared(f.cam.eye,p)>(128.f+l.radius)*(128.f+l.radius))continue;
            V3 color=V3{l.color[0],l.color[1],l.color[2]}*e;
            if(!std::isfinite(simd_length_squared(color))||simd_length_squared(color)<1.e-12f)continue;
            color=simd_min(color,V3{6000.f,6000.f,6000.f});
            f.lights.push_back({vec(p,l.radius),vec(color,1),V4{0,0,-1,-1},V4{.23f,-1,e,-2}});
            ++visibleAccents;
        }
    }
    int draw(float dt,int w,int h){
        auto& g=game;auto& r=renderer;
        const bool measuring=pool->measuring;
        const double sceneBegin=measuring?now():0;
        Reservation next{*pool,pool->reserve()};
        if(next.index<0)return 0;
        auto& image=pool->slots[next.index];
        image.resize(pool->cache,w,h);
        visibleAccents=0;
        bool required=needsScene();
        Tex film=movie.step(r.gpu,panel.movingShot(g),dt);
        if(panel.movie!=(film!=nil)){panel.movie=film!=nil;dirty=true;}
        bool dynamic=g.active()&&required&&g.settings.quality!=2;
        pacing.update(g.settings.quality,dynamic,g.cut);
        pacing.transition(g.era,dynamic,targetFPS,w,g.portraitMode);
        if(required||g.renderRequest){
            auto size=pacing.scene(w,h,false);
            if(limit&&size.w>limit){size.w=limit;size.h=std::max(2,2*int(std::lround(.5*double(h)*limit/w)));}
            terrain.resize(r,size.w,size.h);
            prepareFrame(dt);
        }else frame.reset();
        photo(w,h);
        Command cmd=[r.gpu.queue commandBuffer];check(cmd!=nil,"Metal command buffer");
        cmd.label=@"Nile • world and UI";
        if(required){terrain.bind(cmd);r.encode(*frame,cmd);}
        const double hudBegin=measuring?now():0;
        bool hudChanged=false;
        // Keep projected objectives in step with the moving camera. The
        // retained overlay skips identical draws. Slow-changing photo UI
        // can still refresh at a lower rate while Cycles is busy.
        bool needsInk=!g.active()||(!bare&&!(g.portraitMode?g.lensClean:g.hideUI));
        bool updatePlay=g.active()&&((!g.portraitMode&&!g.renderBusy)||hudAge>=.026f);
        if(needsInk&&(w!=inkWidth||h!=inkHeight||dirty||g.page!=drawn||g.slot!=highlight||
            g.page==Developing||updatePlay||!ink)){
            Tex painted=panel.draw(g,r.gpu,frame?frame->cam:Camera{},w,h);
            hudChanged=painted!=ink;
            ink=painted;
            drawn=g.page;highlight=g.slot;hudAge=0;dirty=false;inkWidth=w;inkHeight=h;
        }
        const double hudEnd=measuring?now():0;
        V4 fx={g.active()?g.fade:0,g.t,clampf(g.fadeHit*2.7f),0};
        float ratio=float(w)/h;
        if(g.page!=Vista)r.closePrint();
        if(g.page==Vista)r.overlay(cmd,image.target,ink,g.exposureView(ratio),r.panorama(g.directory?"":g.print().image,true));
        else if(film)r.overlay(cmd,image.target,ink,V4{0,0,ratio,-1},film);
        else r.overlay(cmd,image.target,needsInk?ink:nil,fx,nil,required?&*frame:nullptr);
        image.sw=required?r.width:0;image.sh=required?r.height:0;
        auto owner=pool;
        int index=next.index;
        auto sink=dynamic?pacing.completion:nullptr;
        double normalized=double(targetFPS)/60.;
        [cmd addCompletedHandler:^(id<MTLCommandBuffer> result){
            @autoreleasepool{
                bool success=result.status==MTLCommandBufferStatusCompleted&&!result.error;
                double start=result.GPUStartTime,end=result.GPUEndTime;
                {
                    PoolGuard lock(owner->gate);
                    auto& display=owner->slots[index];
                    if(success){
                        if(sink)sink->finish(start,end,normalized);
                        display.stage=SurfaceSlot::Complete;
                        owner->completed=std::max(owner->completed,display.serial);
                        if(owner->measuring)owner->stamps.push_back({display.serial,start,end,now(),sceneBegin,hudBegin,hudEnd,hudChanged});
                        if(end>=start&&start>0){
                            owner->gpuMS=float(1000.*(end-start));
                            if(end>owner->lastEnd){
                                double gap=end-owner->lastEnd;
                                if(gap>.5)owner->ticks=0;
                                else owner->cadence[owner->ticks++%owner->cadence.size()]=float(gap*1000.);
                                owner->lastEnd=end;
                            }
                        }
                    }else{
                        display.stage=SurfaceSlot::Empty;
                        owner->failure="Metal submission failed: "+str(result.error.localizedDescription);
                    }
                    --owner->producing;
                }
                owner->available.notify_all();
            }
        }];
        {
            // Publish only after commit, so ordered readers cannot overtake a write.
            PoolGuard lock(pool->gate);
            [cmd commit];
            image.serial=++pool->submitted;
            image.stage=SurfaceSlot::Committed;
            next.committed=true;
        }
        displayWidth=w;displayHeight=h;sceneWidth=image.sw;sceneHeight=image.sh;
        return 1;
    }
    int tick(float dt,bool active,int w,int h){
        bool run=active||background;
        if(focused&&!run)blur();
        focused=run;
        terrain.active(focused&&w>0&&h>0&&!game.renderBusy&&!game.renderRequest);
        if(!focused||w<=0||h<=0)return 0;
        check(w<=16384&&h<=16384&&int64_t(w)*h<=33554432,"不支持的游戏窗口大小。");
        if(w<16||h<16)return 0;
        if(previousPreference!=game.settings.fps){
            previousPreference=targetFPS=game.settings.fps;
            pacing.reset(game.settings.quality);
        }
        if(!std::isfinite(dt)||dt<=0)dt=1.f/targetFPS;
        dt=std::min(dt,.069f);
        auto& g=game;
        if(g.portraitMode){
            // Hold the world on the selected animation sample. Camera input,
            // the local photo job, and the live frame meter continue working.
            g.toastLeft=std::max(0.f,g.toastLeft-dt);
            g.orbit=wrap(g.orbit+dt*.9f*(int(g.held[K::Left])-int(g.held[K::Right])));
            g.orbitHeight=clampf(g.orbitHeight+dt*.42f*(int(g.held[K::Up])-int(g.held[K::Down])),-.25f,.52f);
        }else if(still<0&&g.page!=Exhibition)g.tick(dt);
        hudAge+=dt;
        if((dirty||drawn!=Vista)&&g.page==Vista&&g.returnPage==Prints&&!g.directory&&!g.plateReady(g.location(),g.printIndex))
            g.view(Prints);
        audio.tick(g,dt,!muted&&focused&&still<0);
        if(g.wantsExit)return 0;
        return draw(dt,w,h);
    }
};

namespace {
template<class Function>
int guarded(NileBridge* ctx,Function&& task){
    if(!ctx)return -1;
    @autoreleasepool{
        @try{
            try{return task();}
            catch(const std::exception& e){ctx->error=e.what();}
        }@catch(NSException* e){ctx->error=str(e.reason);}
    }
    fprintf(stderr,"Nile: %s\n",ctx->error.c_str());
    return -1;
}
}
extern "C" NileBridge* NileCreate(const NileOptions* opt,char* text,int n){
    copyError(text,n,"");
    if(!opt||!opt->resources||!opt->saves){copyError(text,n,"Missing resources or saves");return nullptr;}
    if(openContext.exchange(true)){copyError(text,n,"One Nile game is already active.");return nullptr;}
    @autoreleasepool{
        @try{
            try{
                QueueScope queue(opt->commandQueue);
                NSString* path=ns(opt->resources).stringByStandardizingPath;
                NSString* saves=ns(opt->saves).stringByStandardizingPath;
                check(path.isAbsolutePath&&saves.isAbsolutePath,"资源目录与独立存档目录必须为绝对路径。");
                root=path.stringByResolvingSymlinksInPath;
                NSString* profile=saves.stringByResolvingSymlinksInPath;
                check(![profile isEqualToString:root]&&![profile hasPrefix:[root stringByAppendingString:@"/"]],
                    "请把独立 UE 存档放在游戏资源包以外。");
                check(![profile.lastPathComponent isEqualToString:@"NileEchoes-LightTrial-01"],
                    "不能覆盖原来的光影试玩存档。");
                check([NSFileManager.defaultManager fileExistsAtPath:file(@"Data/modern/world.json")],
                    "找不到游戏资源目录或现代地图。");
                auto game=std::make_unique<NileBridge>(*opt);
                return game.release();
            }catch(const std::exception& e){copyError(text,n,e.what());}
        }@catch(NSException* e){copyError(text,n,e.reason.UTF8String);}
        root=nil;
    }
    openContext.store(false);
    return nullptr;
}
extern "C" void NileDestroy(NileBridge* ctx){
    if(!ctx)return;
    @autoreleasepool{
        guarded(ctx,[&]{
            ctx->audio.mute();
            if(ctx->still<0){ctx->game.save(false);ctx->game.savePrefs();}
            return 0;
        });
        NileDrain(ctx);
        delete ctx;
        root=nil;
        openContext.store(false);
    }
}
extern "C" const char* NileError(NileBridge* ctx){return ctx?ctx->error.c_str():"No active Nile game";}
extern "C" int NileTick(NileBridge* ctx,float dt,int active,int w,int h){
    return guarded(ctx,[&]{return ctx->tick(dt,active!=0,w,h);});
}
extern "C" void NileGetState(NileBridge* ctx,NileState* out){
    if(!out)return;
    *out=NileState{};
    if(!ctx)return;
    auto& s=*out;
    auto& g=ctx->game;
    auto& p=*ctx->pool;
    {
        PoolGuard lock(p.gate);
        s.submitted=p.submitted;s.completed=p.completed;s.skipped=p.skipped;s.gpuMS=p.gpuMS;
    }
    s.page=g.page;s.active=g.active()&&ctx->focused;s.era=g.era;s.day=g.day;s.mode=g.mode;
    s.hero=g.hero;s.chapter=g.chap();s.stage=g.stage;s.quality=g.settings.quality;s.targetFPS=ctx->targetFPS;s.photoIndex=g.settings.photoIndex;
    s.sceneWidth=ctx->sceneWidth;s.sceneHeight=ctx->sceneHeight;
    s.width=ctx->displayWidth;s.height=ctx->displayHeight;
    s.firstPerson=g.first;
    auto& r=ctx->renderer;
    s.reflection=g.era&&r.glass.enabled&&r.glass.scene&&g.settings.quality>=1;
    s.bare=ctx->bare;s.wantsExit=g.wantsExit;s.wantsFullscreen=g.wantsFullscreen;
    if(ctx->sceneWidth){s.drawCalls=r.calls;s.triangles=int(r.triangles);}
    s.renderBusy=g.renderBusy;s.slot=g.slot;s.story=g.playing&&g.autosave;
    s.portraitMode=g.portraitMode;s.looking=g.lookAtLens;s.aperture=g.apertureValue();s.galleryMode=g.galleryMode;
    s.clean=g.portraitMode?g.lensClean:g.page==Exhibition?g.galleryClean:g.page==Casting?g.portraitClean:g.hideUI;
    if(ctx->frame){
        const Camera& c=ctx->frame->cam;
        store3(s.eye,c.eye);store3(s.aim,c.aim);s.fov=c.fov;
    }
    store3(s.player,g.pos);s.seconds=g.seconds;s.speed=g.aboard()?g.ride().speed:g.playSpeed;
}
extern "C" uint64_t NileAllocation(NileBridge* ctx){
    return ctx?uint64_t(ctx->renderer.gpu.device.currentAllocatedSize):0;
}
extern "C" void NileCaptureResult(NileBridge* ctx,int success){
    if(!ctx)return;
    guarded(ctx,[&]{
        ctx->game.notify(success?"实机截图已保存":"截图保存失败",
                         success?"按 L 打开相册，进入「实机截图」。":"请检查可用磁盘空间。",2.8f);
        ctx->dirty=true;
        return 0;
    });
}
extern "C" void NileKey(NileBridge* ctx,int k,int down){guarded(ctx,[&]{ctx->key(k,down!=0);return 0;});}
extern "C" int NileReadCadence(NileBridge* ctx,float* dest,int capacity){
    if(!ctx||!dest||capacity<=0)return 0;
    auto& p=*ctx->pool;
    PoolGuard lock(p.gate);
    int n=int(std::min<uint64_t>(std::min(size_t(capacity),p.cadence.size()),p.ticks));
    for(int i=0;i<n;i++)dest[i]=p.cadence[(p.ticks-n+i)%p.cadence.size()];
    return n;
}
extern "C" void NileMouse(NileBridge* ctx,int action,float u,float v,float dx,float dy){
    guarded(ctx,[&]{ctx->mouse(action,u,v,dx,dy);return 0;});
}
extern "C" void NileFocusLost(NileBridge* ctx){guarded(ctx,[&]{ctx->blur();return 0;});}
extern "C" int NileConsumeFullscreen(NileBridge* ctx){
    if(!ctx)return 0;
    bool request=ctx->game.wantsFullscreen;ctx->game.wantsFullscreen=false;return request;
}
extern "C" void NileJump(NileBridge* ctx,int spot){guarded(ctx,[&]{ctx->jump(spot);return 0;});}
extern "C" void NileSetQuality(NileBridge* ctx,int q){
    if(!ctx||q<0||q>2)return;
    ctx->game.settings.quality=q;ctx->game.cut=true;ctx->dirty=true;
}
extern "C" void NileSetTargetFPS(NileBridge* ctx,int fps){
    if(ctx&&ctx->targetFPS!=rate(fps)){
        ctx->targetFPS=rate(fps);ctx->pacing.reset(ctx->game.settings.quality);
    }
}
extern "C" void NileSetBare(NileBridge* ctx,int bare){if(ctx){ctx->bare=bare!=0;ctx->dirty=true;}}
extern "C" void NileSetSceneLimit(NileBridge* ctx,int maxWidth){
    if(ctx)ctx->limit=maxWidth<=0?0:std::clamp(maxWidth,240,16384)&~1;
}
extern "C" void NileRoute(NileBridge* ctx,int route,float seconds){guarded(ctx,[&]{ctx->drive(route,seconds);return 0;});}
extern "C" void NileSetLights(NileBridge* ctx,const NileLight* lights,int count){if(ctx)ctx->setLights(lights,count);}
extern "C" void NileSetView(NileBridge* ctx,const NileView* view){if(ctx)ctx->setView(view);}
extern "C" void NileSetGallery(NileBridge* ctx,const NileView* views,int count){
    if(!ctx||!views)return;
    auto prior=ctx->customView;
    for(int k=0;k<std::min(4,count);++k){
        ctx->customView.reset();ctx->setView(views+k);ctx->galleryViews[k]=ctx->customView;
    }
    ctx->customView=prior;
}
extern "C" void NilePhotoSpot(NileBridge* ctx,int index){guarded(ctx,[&]{ctx->photoSpot(index);return 0;});}
extern "C" int NileVisibleLights(NileBridge* ctx){return ctx?ctx->visibleAccents:0;}
extern "C" int NileAcquire(NileBridge* ctx,NileFrame* dst,int ordered){
    if(!dst)return 0;
    *dst=NileFrame{};
    if(!ctx)return 0;
    auto& p=*ctx->pool;
    PoolGuard lock(p.gate);
    int index=p.latest(ordered!=0);
    if(index<0)return 0;
    auto lease=new(std::nothrow) Lease{ctx->pool,index};
    if(!lease)return 0;
    auto& s=p.slots[index];
    ++s.readers;
    dst->texture=(__bridge void*)s.target;dst->lease=lease;
    dst->serial=s.serial;dst->width=s.width;dst->height=s.height;
    dst->sceneWidth=s.sw;dst->sceneHeight=s.sh;dst->cvTexture=(void*)s.cv;
    return 1;
}
extern "C" void NileRelease(void* lease){delete static_cast<Lease*>(lease);}
extern "C" void NileTraceCues(NileBridge* ctx){
    if(ctx&&ctx->background&&ctx->muted){
        ctx->audio.events="music,vehicle,rate,volume,sprint,events\n";
        ctx->audio.logging=true;
    }
}
extern "C" int NileWriteCues(NileBridge* ctx,const char* path){
    if(!ctx||!ctx->audio.logging||!path)return 0;
    auto file=fopen(path,"wb");if(!file)return 0;
    const auto& events=ctx->audio.events;
    size_t bytes=fwrite(events.data(),1,events.size(),file);
    return fclose(file)==0&&bytes==events.size();
}
extern "C" void NileTraceGPU(NileBridge* ctx){
    if(ctx){PoolGuard lock(ctx->pool->gate);ctx->pool->stamps.reserve(32768);ctx->pool->measuring=true;}
}
extern "C" int NileWriteTrace(NileBridge* ctx,const char* path){
    if(!ctx||!path)return 0;
    auto owner=ctx->pool;
    owner->drain();
    PoolGuard lock(owner->gate);owner->measuring=false;
    auto file=fopen(path,"w");
    if(!file)return 0;
    fprintf(file,"serial,gpu_start_s,gpu_end_s,completion_handler_s,scene_begin_s,hud_begin_s,hud_end_s,changed_ink\n");
    for(const auto& s:owner->stamps)fprintf(file,"%llu,%.9f,%.9f,%.9f,%.9f,%.9f,%.9f,%d\n",s.serial,s.start,s.end,s.observed,s.sceneBegin,s.hudBegin,s.hudEnd,int(s.hudUpdated));
    return fclose(file)==0;
}
extern "C" void NileDrain(NileBridge* ctx){if(ctx)ctx->pool->drain();}
extern "C" int NileWritePNG(NileBridge* ctx,const char* path){
    if(!ctx||!path)return 0;
    return guarded(ctx,[&]{
        NileDrain(ctx);
        NileFrame snap{};
        if(!NileAcquire(ctx,&snap,0))return 0;
        auto release=std::unique_ptr<void,decltype(&NileRelease)>(snap.lease,&NileRelease);
        ctx->renderer.capture(ns(path),(__bridge Tex)snap.texture);
        return 1;
    })==1;
}
extern "C" int NileObjectCount(NileBridge* ctx){return ctx&&ctx->frame?int(ctx->frame->items.size()):0;}
extern "C" int NileGetObject(NileBridge* ctx,int index,NileObject* obj){
    if(!obj||!ctx||!ctx->frame||index<0||index>=int(ctx->frame->items.size()))return 0;
    const auto& a=ctx->frame->items[index];
    obj->key=a.key;obj->mesh=a.mesh;obj->visible=a.visible;obj->castsShadow=a.casts;
    for(int r=0;r<3;++r)for(int c=0;c<4;++c)obj->transform[4*r+c]=a.inst.model.columns[c][r];
    store3(obj->center,a.center);obj->radius=a.radius;
    for(int j=0;j<4;j++){obj->pose[j]=a.inst.pose[j];obj->values[j]=a.inst.values[j];}
    return 1;
}
extern "C" int NileGetMesh(NileBridge* ctx,int mesh,int lod,NileMesh* dst){
    if(!ctx||!ctx->frame||!dst||lod<0||lod>2||mesh<0)return 0;
    const auto& w=*ctx->frame->world;
    if(mesh>=int(w.models.size()))return 0;
    const auto& m=w.models[mesh];
    Buf vb=m.extension?w.exVertices:w.vertices;
    Buf ib=m.extension?w.exIndices:w.indices;
    if(!vb||!ib||m.begin<0||m.count<0||24ull*(uint64_t(m.begin)+m.count)>vb.length||
       uint64_t(m.byteOffset[lod])+(m.narrow?2ull:4ull)*m.length[lod]>ib.length||
       (m.windowCount[lod]&&4ull*(uint64_t(m.windowStart[lod])+m.windowCount[lod])>w.extras.length))return 0;
    dst->name=m.name.c_str();dst->kind=m.kind.c_str();
    dst->vertices=(const uint8_t*)vb.contents+24ull*m.begin;
    auto* raw=static_cast<const uint8_t*>(ib.contents)+m.byteOffset[lod];
    if(m.narrow&&m.length[lod]){
        try{
            auto& indices=w.expanded[{m.byteOffset[lod],m.length[lod]}];
            auto* begin=reinterpret_cast<const uint16_t*>(raw);
            if(indices.size()<m.length[lod])indices.assign(begin,begin+m.length[lod]);
            dst->indices=indices.data();
        }catch(...){return 0;}
    }else dst->indices=reinterpret_cast<const uint32_t*>(raw);
    dst->windows=m.windowCount[lod]?(const uint32_t*)w.extras.contents+m.windowStart[lod]:nullptr;
    dst->vertexCount=m.count;dst->indexCount=int(m.length[lod]);dst->windowCount=int(m.windowCount[lod]);
    return 1;
}
