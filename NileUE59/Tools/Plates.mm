// Use the original game's C++ sources, Metal source and app assets without
// modifying any of them. Re-sample the four viewpoints at the new output size.
#include "Game.hpp"
#include <cstdio>
static V3 pointIn(NSArray* xyz){
    return {[xyz[0] floatValue],[xyz[1] floatValue],[xyz[2] floatValue]};
}
int main(int argc,char**argv){
    @autoreleasepool{
        if(argc!=4)return 64;
        try{
            root=ns(argv[1]);NSString* folder=ns(argv[2]);
            NSArray* shots=[NSJSONSerialization JSONObjectWithData:[NSData dataWithContentsOfFile:ns(argv[3])] options:0 error:nullptr];
            check(shots.count==4,"camera set");
            Renderer r;Game g;
            g.configure([folder stringByAppendingPathComponent:@"TestProfile"]);g.settings.quality=2;
            for(int i:{1,0}){r.load(i);g.link(r.world[i]);}
            r.resize(1920,1080);
            NSMutableArray* measured=[NSMutableArray array];
            constexpr int players[]={0,2,3,1};
            for(int i=0;i<4;i++)@autoreleasepool{
                NSDictionary* config=shots[i];
                g.hero=players[i];g.freeExplore();
                if(i==1)g.warp(Jetty,PI/2,0);
                else if(i==3)g.warp(V2{367.7f,-225.6f},PI/2,1);
                else g.warp(V2{340.2f,-230.27f},.22f,1);
                g.t=7;g.day=i==3?2:0;g.fade=0;g.cut=true;
                Camera view=Camera::look(pointIn(config[@"eye"]),pointIn(config[@"target"]),[config[@"fov"] floatValue]);
                for(int n=0;n<48;++n)@autoreleasepool{
                    Frame f(r.world[g.era]);g.present(f,1.f/60);f.cam=view;
                    auto cmd=[r.gpu.queue commandBuffer];r.encode(f,cmd);r.gpu.checkDone(cmd);
                }
                r.capture([folder stringByAppendingPathComponent:[config[@"name"] stringByAppendingString:@".png"]]);
                [measured addObject:@{@"key":config[@"name"],@"eye":@[@(view.eye.x),@(view.eye.y),@(view.eye.z)],
                    @"aim":@[@(view.aim.x),@(view.aim.y),@(view.aim.z)],@"fov":@(view.fov),
                    @"day":@(g.day),@"era":@(g.era),@"hero":@(g.hero),@"width":@(r.width),@"height":@(r.height)}];
            }
            return [[NSJSONSerialization dataWithJSONObject:measured options:NSJSONWritingPrettyPrinted error:nullptr]writeToFile:[folder stringByAppendingPathComponent:@"before.json"] atomically:YES]?0:3;
        }catch(const std::exception& error){fprintf(stderr,"ERROR %s\n",error.what());return 1;}
    }
}
