// Regression for the in-game M key, independent from the UE viewport.
#include "NileBridge.h"
#import <Foundation/Foundation.h>
#include <cmath>
#include <cstdio>
#include <memory>
#include <stdexcept>

static void require(bool ok,const char *msg){
    if(!ok)throw std::runtime_error(msg);
}
static NileState step(NileBridge* ctx){
    @autoreleasepool {
        require(NileTick(ctx,1.f/60,1,960,540)==1,"frame submission");
        NileDrain(ctx);
        NileState result{};NileGetState(ctx,&result);return result;
    }
}
int main(int argc,const char** argv){
    if(argc!=3)return 64;
    @autoreleasepool {
        try{
            NSString* folder=[NSString stringWithUTF8String:argv[2]];
            NSString* profile=[folder stringByAppendingPathComponent:@"PhotoProfile"];
            require(folder.isAbsolutePath&&![NSFileManager.defaultManager fileExistsAtPath:profile],"fresh photo profile");
            require([NSFileManager.defaultManager createDirectoryAtPath:profile withIntermediateDirectories:NO attributes:nil error:nullptr],"creatable profile");
            require([@{@"version":@1,@"editable":@YES,@"look":@1} writeToFile:[profile stringByAppendingPathComponent:@"Options.plist"] atomically:YES],"prefs");
            NileOptions opt{argv[1],profile.fileSystemRepresentation,nullptr,7,0,1,0,60,1};
            char error[1024]={};
            std::unique_ptr<NileBridge,decltype(&NileDestroy)> game(NileCreate(&opt,error,sizeof(error)),&NileDestroy);
            auto* ctx=game.get();require(ctx,error);
            NilePhotoSpot(ctx,2);
            auto seed=step(ctx);
            require(seed.era==1&&seed.day==0&&!seed.renderBusy,"modern day");
            NileView view{{seed.eye[0],seed.eye[1],seed.eye[2]+.04f},{seed.aim[0],seed.aim[1],seed.aim[2]-.035f},46.5f};
            NileSetView(ctx,&view);
            NileLight fixture{1,{341.f,-229.85f,4.7f},{1.f,.72f,.5f},8.5f,{4.8f,4.f,3.f}};
            NileSetLights(ctx,&fixture,1);
            NileKey(ctx,46,1);NileKey(ctx,46,0);
            auto launch=step(ctx);
            require(launch.renderBusy&&NileVisibleLights(ctx)==1&&std::abs(launch.fov-46.5f)<.001f,"M key render started");
            // Duplicate clicks must not submit a second Blender process.
            NileKey(ctx,46,1);NileKey(ctx,46,0);
            fprintf(stderr,"PASS M key, native view, native light, Blender launched\n");
            double end=NSProcessInfo.processInfo.systemUptime+420;
            while(launch.renderBusy&&NSProcessInfo.processInfo.systemUptime<end){
                [NSThread sleepForTimeInterval:.45];launch=step(ctx);
            }
            require(!launch.renderBusy,"Blender timeout");
            NSString *gallery=[profile stringByAppendingPathComponent:@"Blender 相册"];
            NSArray *entries=[NSFileManager.defaultManager contentsOfDirectoryAtPath:gallery error:nullptr];
            require(entries.count==1,"one photo per render");
            NSString *job=[gallery stringByAppendingPathComponent:entries.firstObject];
            for(NSString *name in @[@"Nile.json",@"Nile.png",@"Nile.blend",@"Blender.log",@"NileSurfaces.json"]){
                NSDictionary *stats=[NSFileManager.defaultManager attributesOfItemAtPath:[job stringByAppendingPathComponent:name] error:nullptr];
                require([stats fileSize]>0,name.UTF8String);
            }
            NSData *json=[NSData dataWithContentsOfFile:[job stringByAppendingPathComponent:@"Nile.json"]];
            NSDictionary *data=[NSJSONSerialization JSONObjectWithData:json options:0 error:nullptr];
            require(data&&abs([data[@"fov"] floatValue]-view.fov)<.001f,"native horizontal lens");
            require([data[@"width"] intValue]==512&&[data[@"height"] intValue]==288&&[data[@"samples"] intValue]==3,"preview quality");
            int matches=0;
            for(NSArray *light in data[@"lights"]){
                if(light.count!=8)continue;
                for(int i=0;i<3;i++){
                    require(std::abs([light[i] floatValue]-fixture.position[i])<.0001f,"native lamp position");
                    require(std::abs([light[4+i] floatValue]-fixture.color[i])<.0001f,"native lamp colour");
                }
                require(std::abs([light[3] floatValue]-fixture.energy[0]*8.7f)<.0001f&&
                        std::abs([light[7] floatValue]-fixture.radius)<.0001f,"native lamp energy and radius");
                ++matches;
            }
            require(matches==1,"one native fixture");
            require([job writeToFile:[folder stringByAppendingPathComponent:@"job-path.txt"] atomically:YES encoding:NSUTF8StringEncoding error:nullptr],"test output path");
            fprintf(stderr,"PASS rendered and returned to game, native camera + lamp, one job, editable photograph\n");
            return 0;
        }catch(const std::exception& e){fprintf(stderr,"FAIL %s\n",e.what());return 1;}
    }
}
