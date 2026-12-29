#import <AppKit/AppKit.h>
#import <Metal/Metal.h>
#import <CoreVideo/CoreVideo.h>
#include "NileBridge.h"
#include <atomic>
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>
#include <functional>
#include <string>
#include <thread>
#include <vector>
#include <cmath>

namespace {
NileBridge* game=nullptr;
NSString* output=nil;
void insist(bool ok,const char* op){
    if(ok)return;
    fprintf(stderr,"FAIL %s -- %s\n",op,game?NileError(game):"");
    exit(1);
}
const char* path(NSString* file){return [output stringByAppendingPathComponent:file].fileSystemRepresentation;}
NileState current(){NileState s{};NileGetState(game,&s);return s;}
void tap(int k){NileKey(game,k,1);NileKey(game,k,0);}
void draw(int count=1,int w=960,int h=540){
    for(int i=0;i<count;i++){
        int result=NileTick(game,1.f/60,1,w,h);
        insist(result==1,"test tick");
        NileDrain(game);
        auto s=current();insist(s.submitted==s.completed&&s.gpuMS>=0,"fence state");
    }
}
void shot(NSString* file){insist(NileWritePNG(game,path(file))!=0,"PNG export");}
NileFrame take(bool ordered=false){
    NileFrame f{};
    insist(NileAcquire(game,&f,ordered)==1,"available image");
    auto tex=(__bridge id<MTLTexture>)f.texture;
    auto cv=(CVMetalTextureRef)f.cvTexture;
    insist(cv&&f.lease&&f.serial&&tex&&CVMetalTextureGetTexture(cv)==tex,"CV image ownership");
    insist(tex.pixelFormat==MTLPixelFormatBGRA8Unorm&&tex.width==f.width&&tex.height==f.height&&
           (tex.usage&MTLTextureUsageRenderTarget)&&(tex.usage&MTLTextureUsageShaderRead),"BGRA8 target and usage");
    return f;
}
void verifyViews(){
    const int count=NileObjectCount(game);int visible=0;
    insist(count>100,"world placement count");
    for(int i=0;i<count;i++){
        NileObject item{};
        insist(NileGetObject(game,i,&item)&&std::isfinite(item.transform[11])&&std::isfinite(item.radius),"visible transform");
        if(item.visible)visible++;
        for(int level=0;level<3;level++){
            NileMesh m{};
            insist(NileGetMesh(game,item.mesh,level,&m)&&m.name&&m.kind&&m.vertices&&m.vertexCount>0,"world mesh view");
            insist(m.indexCount%3==0&&m.windowCount%3==0,"index count");
            if(m.indexCount)insist(m.indices[0]<m.vertexCount&&m.indices[m.indexCount-1]<m.vertexCount,"first and last face");
            if(m.windowCount)insist(m.windows[0]<m.vertexCount&&m.windows[m.windowCount-1]<m.vertexCount,"glass indices");
        }
    }
    fprintf(stderr,"PASS mesh views era=%d items=%d visible=%d LODs=3\n",current().era,count,visible);
}
void leaseTest(id<MTLCommandQueue> queue){
    NileFrame f[4]={};
    for(int i=0;i<4;i++){
        draw();
        f[i]=take();
        for(int j=0;j<i;j++)insist(f[i].texture!=f[j].texture&&f[i].serial>f[j].serial,"no leased overwrite");
    }
    uint64_t skipped=current().skipped;
    insist(NileTick(game,1.f/60,1,960,540)==0&&current().skipped==skipped+1,"backpressure");
    void* token=f[0].lease;
    std::thread consumer([token](){NileRelease(token);});consumer.join();
    draw(1,1024,576);auto resized=take();
    insist(resized.width==1024&&resized.height==576&&resized.serial>f[3].serial,"resize");
    NileRelease(resized.lease);
    for(int k=1;k<4;k++)NileRelease(f[k].lease);
    if(queue){
        insist(NileTick(game,1.f/60,1,960,540)==1,"ordered submission");
        auto image=take(true);
        insist(image.serial==current().submitted,"ordered latest serial");
        auto cmd=[queue commandBuffer];auto enc=[cmd blitCommandEncoder];
        auto src=(__bridge id<MTLTexture>)image.texture;
        auto desc=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:src.width height:src.height mipmapped:NO];
        desc.storageMode=MTLStorageModePrivate;
        auto copy=[queue.device newTextureWithDescriptor:desc];
        [enc copyFromTexture:src toTexture:copy];[enc endEncoding];
        void* release=image.lease;
        [cmd addCompletedHandler:^(id<MTLCommandBuffer> done){NileRelease(release);}];
        [cmd commit];[cmd waitUntilCompleted];
        insist(cmd.status==MTLCommandBufferStatusCompleted,"shared queue GPU read");
    }
    fprintf(stderr,"PASS 4 leased surfaces, consumer thread release, backpressure, resize, CV usage, queue=%s\n",queue?"shared":"independent");
}
void interactive(){
    NilePhotoSpot(game,2); // must be ignored by a normal, user-facing session
    draw();insist(current().page==0&&!current().story,"title");shot(@"01-title.png");
    tap(1);tap(1);tap(1);tap(36);draw();insist(current().page==9,"help page");shot(@"01-help.png");tap(53);draw();
    tap(3);insist(NileConsumeFullscreen(game)==1&&!NileConsumeFullscreen(game),"fullscreen ack");
    tap(35);draw();insist(current().page==12,"album");tap(48);draw();shot(@"02-album.png");tap(35);draw();
    insist(current().page==0,"leave album");
    NileMouse(game,NILE_MOVE,.174f,.493f,0,0);
    NileMouse(game,NILE_LEFT_DOWN,.174f,.493f,0,0);
    NileMouse(game,NILE_LEFT_UP,.174f,.493f,0,0);
    draw();insist(current().page==13,"click first title option");
    shot(@"03-heroes.png");tap(20);tap(36);draw();
    insist(current().hero==2&&current().page==2&&current().story,"select Samir and start main story");
    shot(@"04-intro.png");
    for(int i=0;i<5&&current().page==2;i++){tap(14);draw();}
    insist(current().active&&current().stage==0,"leave prologue");
    tap(28);insist(current().story&&current().era==1,"no free warp in story");
    draw(2);NileFocusLost(game);insist(current().page==5&&!current().active,"focus pause");
    draw();shot(@"05-pause.png");tap(53);draw();insist(current().active,"resume");
    float aim=current().aim[0];
    NileMouse(game,NILE_MOVE,0,0,-90,17);draw();
    insist(std::abs(current().aim[0]-aim)>.02f,"relative look");
    auto travel=current();
    tap(118);draw(2);auto lens=current();
    insist(lens.active&&lens.fov<65.f&&lens.story&&lens.hero==travel.hero,"F4 portrait");
    NileMouse(game,NILE_MOVE,0,0,74,-15);
    NileMouse(game,NILE_WHEEL,0,0,0,8);
    tap(48);tap(5);tap(49);draw(2);
    auto zoom=current();
    insist(zoom.fov<lens.fov&&std::abs(zoom.aim[1]-lens.aim[1])>.04f,"portrait zoom and orbit");
    insist(std::abs(zoom.seconds-travel.seconds)<.001f&&zoom.stage==travel.stage,"freeze story at exposure");
    tap(53);draw();insist(current().active&&current().story,"exit portrait");
    fprintf(stderr,"PASS portrait F4, frozen story clock, zoom and orbit, aperture, glance, clean view, Esc\n");
    NileJump(game,0);draw();insist(current().page==0,"return to title");shot(@"05-saved-title.png");
    NileJump(game,9);tap(3);draw(3);
    insist(current().mode==1&&current().era==1,"F car");
    tap(7);tap(45);draw(2);insist(current().firstPerson&&current().day==1,"first person and light");
    float drivingFOV=current().fov;
    tap(118);draw();insist(current().mode==1&&std::abs(current().fov-drivingFOV)<.1f,"no portrait on a vehicle");
    shot(@"06-car.png");NileJump(game,8);tap(3);draw(3);insist(current().mode==3&&current().era==0,"F boat");
    tap(45);draw(3);shot(@"07-night-boat.png");
    NileJump(game,6);tap(3);draw();insist(current().mode>=4,"F station");
    NileJump(game,7);draw();tap(50);insist(current().bare,"clean output");draw(2);shot(@"08-street.png");
    int trace=current().reflection;tap(42);draw();if(trace)insist(!current().reflection,"disable traced glass");tap(42);
    NileSetSceneLimit(game,720);draw();insist(current().sceneWidth==720&&current().width==960,"scene limit independent of output");
    NileSetSceneLimit(game,0);NileSetQuality(game,2);NileSetTargetFPS(game,45);draw();
    insist(current().sceneWidth==960&&current().quality==2&&current().targetFPS==45,"quality and target rate");
    NileSetQuality(game,1);NileSetTargetFPS(game,60);NileSetBare(game,0);
    for(int j=0;j<6;j++){
        NileRoute(game,j,0);draw();auto start=current();
        for(int i=0;i<9;i++){NileRoute(game,j,.52f+i/60.f);draw();}
        auto s=current();
        insist(s.mode==(j==1?1:j==4||j==5?3:0)&&s.day==(j==2||j==5?2:j==1||j==4?1:0)&&s.firstPerson==(j==2||j==5),"reference route");
        if(j==0||j==3)verifyViews();
        fprintf(stderr,"PASS route=%d era=%d mode=%d day=%d pov=%d playerDelta=%.4f aimDelta=%.4f\n",j,s.era,s.mode,s.day,s.firstPerson,
            hypot(s.player[0]-start.player[0],s.player[1]-start.player[1]),hypot(s.aim[0]-start.aim[0],s.aim[1]-start.aim[1]));
    }
    NileRoute(game,-1,0);
    NileJump(game,0);draw();tap(36);draw();
    insist(current().story&&current().hero==2&&current().stage==0&&current().era==1,"reload story slot");
    NileJump(game,0);tap(5);draw();
    insist(!current().story&&current().mode==3&&current().era==0,"reload separate exploration slot");
    fprintf(stderr,"PASS main menu, pointer, prologue, actor, pause, controls, camera, independent story and exploration reloads\n");
}
void photoTests(){
    static int heroes[]={0,2,3,1};
    for(int i=0;i<4;i++){
        NilePhotoSpot(game,i);draw(5);auto s=current();
        insist(s.hero==heroes[i]&&s.era==(i==1?0:1)&&s.day==(i==3?2:0)&&s.bare&&s.active&&s.seconds==0,"frozen photo spot");
        insist(std::abs(s.fov-(i==1?76:i==2?49:70))<.1f,"reference FOV");
        fprintf(stderr,"PASS photo=%d hero=%d day=%d era=%d eye=(%.5f,%.5f,%.5f) aim=(%.7f,%.7f,%.7f) fov=%.2f\n",
            i,s.hero,s.day,s.era,s.eye[0],s.eye[1],s.eye[2],s.aim[0],s.aim[1],s.aim[2],s.fov);
        shot([NSString stringWithFormat:@"09-pilot-%d.png",i]);
    }
    NilePhotoSpot(game,0);
    NileView view{{338.22f,-231.17f,3.60f},{2.f,0.f,0.f},54.f};
    NileSetView(game,&view);draw(6);auto s=current();
    insist(fabsf(s.eye[0]-338.22f)<.0001f&&s.aim[0]==1.f&&s.fov==54.f,"native camera override");
    NileView invalid{{0.f,0.f,0.f},{NAN,1.f,0.f},56.f};NileSetView(game,&invalid);draw();
    insist(current().fov==54.f,"bad camera ignored");
    NileSetView(game,nullptr);draw();insist(current().fov==70.f,"native camera cleared");
    // Reset eye adaptation on each cut and sample the same 16-phase jitter.
    // Disable dynamic scaling so the only intervention is the native lamp.
    int previousQuality=current().quality;
    NileSetQuality(game,2);
    NilePhotoSpot(game,3);draw(16);
    auto night=current();
    shot(@"10-native-before.png");
    NileLight near{1,{night.player[0],night.player[1]-1.4f,night.player[2]+1.98f},{1.f,.045f,.027f},11.f,{0,0,28}};
    NileLight batch[6]={near,near,near,near,near,near};
    batch[1].position[0]+=1900;
    batch[2].era=0;
    batch[3].energy[2]=0;
    batch[4].radius=-1;
    batch[5].color[2]=NAN;
    NileSetLights(game,batch,6);
    NilePhotoSpot(game,3);draw(16);insist(NileVisibleLights(game)==1,"native light era/day/range/invalid data filtering");
    shot(@"11-native-after.png");
    NileSetLights(game,nullptr,0);
    NilePhotoSpot(game,3);draw(16);insist(!NileVisibleLights(game),"diagnostic light can be removed");
    shot(@"12-native-cleared.png");
    NileSetQuality(game,previousQuality);
    NileSetLights(game,batch,6);
    NilePhotoSpot(game,0);draw();
    insist(NileVisibleLights(game)==0,"native day switch");
    NilePhotoSpot(game,1);draw();
    insist(NileVisibleLights(game)==0,"native era switch");
    std::vector<NileLight> lots(87,near);
    for(int i=0;i<int(lots.size());i++){lots[i].era=0;lots[i].energy[0]=.01f;}
    NileSetLights(game,lots.data(),int(lots.size()));draw();
    insist(NileVisibleLights(game)==64,"native light count limit");
    NileSetLights(game,nullptr,0);draw();insist(!NileVisibleLights(game),"clear native lights");
    NilePhotoSpot(game,-1);draw();
    insist(current().seconds>0&&!current().bare,"restore regular tick and HUD");
    fprintf(stderr,"PASS UE camera, frozen shots, live controls restored, UE lights filtered and limited to 64\n");
}
void run(NileOptions args,id<MTLCommandQueue> queue){
    char err[2048]={};
    game=NileCreate(&args,err,sizeof(err));
    if(!game)fprintf(stderr,"Creation failed %s\n",err);
    insist(game!=nullptr,"create");
    NileFrame empty{};insist(!NileAcquire(game,&empty,0),"no phantom images");
    if(!queue)interactive();else photoTests();
    leaseTest(queue);
    auto keep=take();
    NileDestroy(game);game=nullptr;
    insist(CVMetalTextureGetTexture((CVMetalTextureRef)keep.cvTexture)==(__bridge id<MTLTexture>)keep.texture,"lease survives context");
    NileRelease(keep.lease);
}
}
int main(int argc,const char* argv[]){
    @autoreleasepool{
        if(argc!=3)return 64;
        [NSApplication sharedApplication];
        output=[NSString stringWithUTF8String:argv[2]];
        [[NSFileManager defaultManager]createDirectoryAtPath:output withIntermediateDirectories:YES attributes:nil error:nil];
        NileOptions o{argv[1],path(@"Player"),nullptr,0,1,1,0,60,0};
        char err[512];NileOptions unsafe=o;unsafe.saves=o.resources;
        insist(!NileCreate(&unsafe,err,sizeof(err))&&strlen(err),"reject resource save path");
        unsafe.saves=path(@"NileEchoes-LightTrial-01");
        insist(!NileCreate(&unsafe,err,sizeof(err)),"reject trial save path");
        run(o,nil);
        id<MTLCommandQueue> q=[MTLCreateSystemDefaultDevice() newCommandQueue];
        o.commandQueue=(__bridge void*)q;o.startSpot=7;o.background=1;o.saves=path(@"Ordered");
        run(o,q);
        fprintf(stderr,"PASS NileBridge C API and CoreVideo ownership\n");
        return 0;
    }
}
