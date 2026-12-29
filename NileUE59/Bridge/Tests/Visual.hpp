#pragma once
#include "../Core/HUD.hpp"
#include "../Core/Cinema.hpp"
#include "Checks.hpp"
struct Showcase{
    Renderer r;Game g;HUD hud;
    int w=1440,h=810;
    NSString *path;
    Tex out;
    Showcase(NSString*folder):path(folder){
        [NSApplication sharedApplication];g.configure([folder stringByAppendingPathComponent:@"QA"]);
        for(int i=0;i<2;i++){r.load(i);g.link(r.world[i]);}
        r.resize(w,h);out=r.gpu.screen(displayFmt,w,h);
    }
    void record(string k,int frames=3,bool ui=true,std::optional<Camera> fixedCamera={}){
        @autoreleasepool{
            g.cut=true;
            for(int t=0;t<frames;t++){
                Frame f(r.world[g.era]);g.present(f,1.f/60);if(fixedCamera)f.cam=*fixedCamera;
                auto cmd=[r.gpu.queue commandBuffer];r.encode(f,cmd);
                if(t==frames-1){
                    Tex overlay=ui?hud.draw(g,r.gpu,f.cam,w,h):nil;if(g.page==Vista)r.overlay(cmd,out,overlay,g.exposureView(float(w)/h),r.panorama(g.directory?"":g.print().image));
                    else r.overlay(cmd,out,overlay);
                    fprintf(stderr,"frame %-18s era=%d pos=(%.1f %.1f %.2f)  eye=(%.1f %.1f %.2f)  calls=%d\n",k.c_str(),g.era,g.pos.x,g.pos.y,g.pos.z,f.cam.eye.x,f.cam.eye.y,f.cam.eye.z,r.calls);
                }
                r.gpu.checkDone(cmd);
            }
            r.capture([path stringByAppendingPathComponent:ns(k+".png")],out);
        }
    }
    int menus(){
        g.canLoad=g.canTour=false;record("title");g.begin();record("prologue");Checks::say(g);
        g.tick(.033);g.fade=0;record("street");
        g.tap(K::Esc);record("pause");
        for(auto page:{Help,Options,Journal,Bag,Atlas}){
            g.openPage(page);record(page==Help?"help":page==Options?"options":page==Journal?"journal":page==Bag?"bag":"map");g.tap(K::Esc);
        }
        g.freeExplore();g.tick(.024);record("stable");g.tap(K::F);g.tick(.04);record("mounted");return 0;
    }
    int film(){
        g.begin();Cinema video;
        int cycles=0;
        for(int i=1;i<=137;i++)@autoreleasepool{
            if(i==61)g.tap(K::E);
            g.tick(1.f/24.f);
            Tex still=video.step(r.gpu,hud.movingShot(g),1./24.);
            Checks::assertOn(g,still&&still.width==1920&&still.height==1080,"video decode");
            if(i==1||i==60||i==115||i==137){
                hud.movie=true;
                auto cmd=[r.gpu.queue commandBuffer];
                auto letters=hud.draw(g,r.gpu,Camera{},w,h);
                r.overlay(cmd,out,letters,V4{0,0,float(w)/h,-1},still);r.gpu.checkDone(cmd);
                r.capture([path stringByAppendingPathComponent:ns("take"+std::to_string(i)+".png")],out);
            }
            ++cycles;
        }
        fprintf(stderr,"cutscene steps=%d frames=%d done=%d\n",cycles,video.frames,video.done);
        Checks::assertOn(g,video.done&&video.frames==132,"check all frames and last hold");
        g.tap(K::E);Checks::assertOn(g,!video.step(r.gpu,hud.movingShot(g),.04)&&!video.reader,"next line releases movie");
        g.begin();
        Checks::assertOn(g,video.step(r.gpu,hud.movingShot(g),.04)&&video.frames==1,"restart after skip");
        g.tap(K::E);g.tap(K::E);
        Checks::assertOn(g,!video.step(r.gpu,hud.movingShot(g),.04)&&!video.reader,"skip before end of prologue");
        g.freeExplore();g.warp(Lamplight,PI,0);g.stage=Reflections;g.mode=Boat;g.day=2;g.doMain();
        for(int i=1;i<=149;i++)@autoreleasepool{
            if(i==73)g.tap(K::E);
            g.tick(1.f/24.f);
            Tex still=video.step(r.gpu,hud.movingShot(g),1./24.);
            Checks::assertOn(g,still&&still.width==1920&&still.height==1080,"bank movie decode");
            if(i==1||i==72||i==144||i==149){
                hud.movie=true;
                auto cmd=[r.gpu.queue commandBuffer];
                auto letters=hud.draw(g,r.gpu,Camera{},w,h);
                r.overlay(cmd,out,letters,V4{0,0,float(w)/h,-1},still);r.gpu.checkDone(cmd);
                r.capture([path stringByAppendingPathComponent:ns("bank"+std::to_string(i)+".png")],out);
            }
        }
        Checks::assertOn(g,video.done&&video.frames==144,"bank hold and frame count");
        g.tap(K::E);
        Checks::assertOn(g,g.page==Decide&&!video.step(r.gpu,hud.movingShot(g),.04)&&!video.reader,"after film, dialogue choice");
        fprintf(stderr,"PASS Cycles prologue 132 + bank 144, continuity, hold, skip, restart and story choice\n");return 0;
    }
    int crowd(){
        for(int e=0;e<2;++e){
            g.freeExplore();g.warp(e?V2{387,-231.2}:V2{375.4,-238.6},PI/2,e);
            g.first=true;g.day=0;g.crowd[e].clear();
            auto &world=r.world[e];int count=0;
            for(int k=0;k<10;k++){
                auto &group=world.groups[k];
                if(world.models[world.objects[group.parts[0]].mesh].idle<0)continue;
                for(int j:group.parts)Checks::assertOn(g,world.cast.count(j),"missing pedestrian Blender poses");
                auto &h=g.insertRole(e,Citizen,k,g.pos.xy+V2{(count-2.5f)*1.134f,0},-PI/2);
                h.moving=true;h.cycle=.163f*(++count);
            }
            Checks::assertOn(g,count==6,"six pedestrian roles per era");
            auto rig=Camera::look(g.pos+V3{-.19,-6.63,1.52},g.pos+up(1.02),60);
            auto action=[&](string label){record(label+std::to_string(e),3,false,rig);};
            action("idle");
            for(auto &h:g.crowd[e]){h.restMix=.46;h.speed=1.043;}
            action("start");
            for(auto &h:g.crowd[e]){h.restMix=0;}
            action("walk");
            for(auto &h:g.crowd[e]){h.speed=0;h.restMix=1;g.strike(h.health,V2{0,1},36,.76);}
            action("flinch");
            for(auto &h:g.crowd[e]){
                h.health.invul=0;g.strike(h.health,V2{0,1},68,1);
                for(int n=0;n<77;n++)g.bodyStep(h.health,h.p,.01);
            }
            rig=Camera::look(g.pos+V3{-.22,-4.37,5.05},g.pos+V3{0,1.36,.33},63);
            action("down");
            for(auto&h:g.crowd[e]){for(int n=0;n<350;n++)g.bodyStep(h.health,h.p,.01);}
            action("rise");
            for(auto&h:g.crowd[e]){
                for(int n=0;n<66;n++)g.bodyStep(h.health,h.p,.01);
                Checks::assertOn(g,h.health.hp>0&&h.health.lean<.005&&h.health.fallen<=0,"unrecovered pedestrian");
            }
            fprintf(stderr,"PASS %d crowd rigs, six motion states, era=%d\n",count,e);
        }
        g.freeExplore();g.warp(Fisher,-PI,0);g.first=true;
        for(int d=0;d<3;++d){
            g.day=d;
            V3 sun=unit(d==0?V3{.63,.474,.71}:d==1?V3{-.946,.289,.17}:V3{-.42,.59,.415});
            V3 eye={366,-162,1.15};
            record("sky"+std::to_string(d),6,false,Camera::look(eye,eye+V3{sun.x,sun.y,sun.z*.404f},91));
            record("bank"+std::to_string(d),5,false,Camera::look(V3{357.6,-207.42,1.28},V3{354.24,-244.56,2.41},58));
            record("west"+std::to_string(d),5,false,Camera::look(V3{296.2,-205.16,4.78},V3{-586,-77,85},62));
        }
        return 0;
    }
    int wardrobe(){
        g.freeExplore();g.day=0;
        auto stageShot=[&](string name,Camera cam,bool editable=false){
            g.first=!g.aboard();g.cut=true;Frame f(r.world[g.era]);g.present(f,1.f/60);f.cam=cam;
            auto folder=[path stringByAppendingPathComponent:@"Jobs"];
            Checks::assertOn(g,StudioRender::jobFile(f,folder,name,2304,1296,48,editable),"writing Cycles job");
            record(name,4,false,cam);
        };
        for(int e=0;e<2;e++){
            g.freeExplore();g.warp(e?V2{366.92,-230.31}:V2{355.67,-238.94},PI,e);
            g.first=true;g.stage=e?Photo:LightLamp;g.day=e?1:0;g.lampLit=true;
            g.tick(.0133f);
            Frame capture(r.world[e]);g.present(capture,1.f/60);
            for(auto&h:g.crowd[e])if(simd_distance(h.p,capture.cam.eye)>=134.f)g.drawHuman(capture,h);
            capture.cam=e?Camera::look(V3{337.3,-232.6,3.89},V3{364,-230.2,4.54},69):
                Camera::look(V3{358.4,-232.1,4.08},V3{286,-176,8.41},65);
            Checks::assertOn(g,StudioRender::jobFile(capture,[path stringByAppendingPathComponent:@"Jobs"],
                e?"capital":"memphis",2560,1440,48,true),"writing editable world");
        }
        g.freeExplore();g.day=0;
        auto portrait=[&](Role role,string name,V3 rel,float h,float fov){
            auto H=g.findRole(role);auto p=H->p;g.warp(p.xy+V2{.04,.73},-.19,0);
            Camera cam=Camera::look(p+rel,p+up(h),fov);
            fprintf(stderr,"NPC %-14s at %.2f %.2f %.2f\n",name.c_str(),p.x,p.y,p.z);
            stageShot(name,cam,name=="lenna"||role==Taya);
            g.t+=1.72;record(name+"Move",4,false,cam);g.t+=1.58;
        };
        g.t=.726;g.stage=Record;portrait(Scribe,"scribe",V3{-.87,2.01,1.38},1.279,47);g.t=3.30;
        g.stage=Market;portrait(Taya,"baker",V3{.75,1.71,1.33},1.218,48);
        g.stage=Pottery;portrait(Hapu,"potter",V3{-.93,1.81,1.56},1.323,44);
        g.stage=House;portrait(Lenna,"lenna",V3{.68,1.76,1.255},.938,38);
        portrait(Weaver,"weaver",V3{-.69,1.77,1.27},1.223,48);
        g.stage=Evidence;portrait(Foreman,"foreman",V3{1.63,-2.04,1.57},1.314,40);
        g.stage=Family;g.day=2;g.lampLit=true;g.warp(HouseDoor,-1.57,0);
        stageShot("family",Camera::look(V3{354.85,-245.49,2.99},V3{354.58,-247.52,2.871},61),true);
        g.day=0;g.warp(V2{375.4,-238.6},.163f,0);g.wardrobe=true;
        record("prize",4,false,Camera::look(g.pos+V3{-1.65,-.58,1.52},g.pos+up(1.221),49));
        record("prizeFront",4,false,Camera::look(g.pos+V3{2.11,-.34,1.49},g.pos+up(1.267),49));
        g.keys(K::W);Checks::clock(g,.42,[]{return false;});
        record("prizeRun",4,false,Camera::look(g.pos+V3{-1.63,.74,1.62},g.pos+up(1.248),52));g.keys(K::W,false);
        g.warp(V2{384.41,-182.35},1.24,0);g.pos.z=-2.36;g.swim=true;g.dive=1;g.side[LostShip]=1;g.stage=Finished;g.wardrobe=false;
        stageShot("shipwreck",Camera::look(V3{384.41,-182.35,-.559},V3{386,-179,-1.61},57),true);
        g.freeExplore();g.tap(K::F);g.t=1;g.loaves=12;g.tap(K::Two);g.tap(K::Z);
        Checks::clock(g,18,[&]{return g.ride().s>=214;});
        auto v=place(g.pos,g.yaw);
        stageShot("voyage",Camera::look(point(v,V3{6.79,-5.68,3.16}),point(v,V3{1.41,0,1.225}),49),true);
        g.freeExplore();g.warp(Studio,PI/2,1);g.first=true;g.stage=Photo;
        auto layla=g.findRole(Layla);
        Checks::assertOn(g,layla!=nullptr,"Layla in studio");
        auto lpos=layla->p;
        Camera facing=Camera::look(lpos+V3{-.741,-1.852,1.355},lpos+up(1.208),49);
        layla->attention=1.f;g.t=fmodf(PI-layla->phase,2*PI)/1.58f+2*PI/1.58f;
        stageShot("layla",facing,true);
        record("laylaSide",4,false,Camera::look(lpos+V3{-1.764,-.51,1.32},lpos+up(1.178),52));
        g.t+=PI/1.58f;record("laylaRest",4,false,facing);
        Camera photo=Camera::look(V3{367.997,-216.43,4.18},V3{368.11,-215.50,4.12},51);
        Camera studio=Camera::look(V3{367.32,-218.49,4.008},V3{368.328,-215.746,3.935},62);
        Camera gallery=Camera::look(V3{367.638,-216.743,4.276},V3{368.113,-215.541,4.113},43);
        record("before",3,false,photo);stageShot("studio",studio,true);
        g.stage=Finished;record("after",3,false,photo);stageShot("gallery",gallery,true);
        for(int i=0;i<3;i++){
            g.freeExplore();g.stage=Station;g.selectPath(i);g.tap(K::F);Checks::arrive(g);
            record("event"+std::to_string(i),3);g.tap(K::E);record("choice"+std::to_string(i),2);
        }
        return 0;
    }
    int tour(){
        g.freeExplore();g.tick(.02);g.toastLeft=0;record("stable");
        auto focus=[&](string name,V3 rel,V3 offset,float fov=65.f){
            auto m=place(g.pos,g.yaw);
            record(name,5,false,Camera::look(point(m,rel),point(m,offset),fov));
        };
        g.tap(K::F);g.tick(.014);focus("cart",V3{3.8,-6.17,2.36},V3{1.5,0,1.22},54);focus("driver",V3{.90,-2.39,1.78},V3{.15,0,1.52});
        g.tap(K::F);g.warp(g.mounts[Horse].p.xy+V2{.1,1.4},PI,0);g.tap(K::F);
        Checks::assertOn(g,g.mode==Horse,"horse");g.tick(.014);record("rider");
        focus("horse",V3{.83,-4.37,1.79},V3{-.09,0,1.28},63);
        g.tap(K::Two);g.tap(K::Z);Checks::clock(g,14,[&]{return g.ride().s>=214;});
        record("run",5);focus("gallop",V3{1.7,-5.3,1.6},V3{.24,0,1.24},58);
        g.tap(K::X);record("first",4);
        g.tap(K::R);g.warp(Jetty,PI/2,0);g.tap(K::F);g.keys(K::W);Checks::clock(g,3,[]{return false;});g.keys(K::W,false);
        for(int i=0;i<3;i++){
            g.ride().stroke=i*.25;focus("oar"+std::to_string(i),V3{2.13,-2.26,2.16},V3{0,0,.74});
        }
        g.ride().speed=0;g.tap(K::F);g.tick(.03);record("surface");g.keys(K::C);Checks::clock(g,.7,[]{return false;});record("dive");
        g.keys(K::C,false);g.dockBoat();g.warp(Jetty,PI/2,0);g.tracked=LostShip;g.side[LostShip]=1;
        g.tap(K::F);Checks::arrive(g);g.tap(K::F);g.keys(K::C);Checks::clock(g,.86,[]{return false;});
        record("jar");
        record("bed",4,false,Camera::look(V3{384.41,-182.35,-.559},V3{386,-179,-1.61},71));
        g.keys(K::C,false);g.tracked=-1;
        for(int era:{0,1}){
            g.warp(era?V2{375,-231.53}:V2{376,-236.38},0,era);g.tick(.021);
            for(int j=0;j<3;j++){
                g.life.hand=j;g.attack=.245;g.combat=2;
                focus((era?"modern":"old")+std::to_string(j),V3{1.67,-2.9,1.46},V3{0,0,1.02});
            }
        }
        g.tap(K::R);
        for(Mode k:{Bike,Cab}){
            auto&r=g.mounts[k];g.warp(r.p.xy+ortho(dir(r.yaw))*1.37f,r.yaw-PI/2,1);g.tap(K::F);g.tick(.05);
            record(k==Bike?"bike":"car");focus(k==Bike?"focusBike":"focusCar",V3{2.36,3.1,1.73},V3{.18,0,1.0});
            g.tap(K::X);record(k==Bike?"firstBike":"firstCar");
            g.pitch=-.39;g.ride().turn=1;record(k==Bike?"turnBike":"turnCar");g.tap(K::F);
        }
        g.openPage(Vista);
        for(int i=0;i<8;i++){g.panoSwitch(i);record("view"+std::to_string(i),1);}
        return 0;
    }
    int bench(){
        w=1728;h=972;
        g.freeExplore();g.settings.quality=1;r.resize(w,h);out=r.gpu.screen(displayFmt,w,h);
        auto sample=[&](const char*name){
            vector<double> times,cpu;
            long total=0;
            Tex overlay=nil;
            for(int i=0;i<108;i++)@autoreleasepool{
                double a=now();g.tick(1.f/60);g.sounds.clear();Frame f(r.world[g.era]);g.present(f,1.f/60);
                auto cmd=[r.gpu.queue commandBuffer];r.encode(f,cmd);
                if(i%2==0)overlay=hud.draw(g,r.gpu,f.cam,w,h);
                r.overlay(cmd,out,overlay);double b=now();
                r.gpu.checkDone(cmd);if(i<12)continue;
                cpu.push_back((b-a)*1000);times.push_back((cmd.GPUEndTime-cmd.GPUStartTime)*1000);total+=r.calls;
            }
            std::sort(cpu.begin(),cpu.end());std::sort(times.begin(),times.end());
            fprintf(stderr,"%s  %dx%d  quality %d  %zu measured frames (12 warmup)  calls %ld  CPU median %.2f ms p95 %.2f ms  GPU median %.2f ms p95 %.2f ms\n",name,w,h,g.settings.quality,times.size(),total/96,cpu[48],cpu[91],times[48],times[91]);
        };
        sample("west station");g.tap(K::F);g.tap(K::Two);g.tap(K::Z);
        Checks::clock(g,13,[&]{return g.ride().s>201.f;});sample("gallop");
        g.tap(K::R);g.warp(Jetty,PI/2,0);g.tap(K::F);g.keys(K::W);sample("river daylight");g.keys(K::W,false);g.day=2;sample("river night");
        g.warp(V2{340.2,-230.27},.22,1);g.day=0;sample("street");g.day=2;sample("street night");
        return 0;
    }
    int scenes(){
        return Checks::story(g,1,true,true,[this](string k){record(k);});
    }
};
