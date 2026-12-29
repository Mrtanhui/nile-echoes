#pragma once
#include "Visual.hpp"
namespace Checks {
inline int visit(NSString* folder,Game&g){
    g.configure([folder stringByAppendingPathComponent:@"QA"]);
    auto verify=[&](bool ok,string name){assertOn(g,ok,"album / "+name);};
    g.showTitle();g.tap(K::P);
    verify(g.page==Vista&&!g.canVisit()&&!g.photoOnly&&g.vistaIndex==0,"title");
    g.tap(K::A);verify(g.vistaIndex+1==g.archive().places.size(),"loop backwards");
    g.tap(K::D);g.tap(K::Tab);
    for(int i=0;i<g.archive().sections.size();i++){
        verify(g.directory&&g.candidate().group==i,"shelf");
        g.tap(K::S);
    }
    g.tap(K::Right);g.tap(K::Return);
    verify(!g.directory&&g.vistaIndex==1,"open card");
    g.tap(K::Space);g.tap(K::P);verify(g.page==Title&&!g.hideUI,"visibility");
    g.begin();say(g);g.tap(K::P);auto before=g.pos;
    g.panoSwitch(68);g.tap(K::F);
    verify(g.page==Vista&&simd_distance(g.pos,before)<.001f,"story may not warp");
    g.tap(K::P);g.freeExplore();g.hero=2;g.life.hp=78.5f;
    int blockers=0,in=0,stills=0;
    auto& book=g.archive();
    for(int i=0;i<book.places.size();i++){
        auto& p=book.places[i];if(g.page!=Vista)g.tap(K::P);
        verify(g.page==Vista&&g.canVisit(),"free exploration");
        g.tap(K::Tab);g.guideClick(100+p.group);g.guideClick(i-book.sections[p.group].start);
        verify(!g.directory&&g.vistaIndex==i&&g.printIndex==0,"visit card");
        g.panoDrag(450,200);float heading=g.panoramaYaw;
        g.panoZoom(500);verify(g.panoramaFOV>=33&&g.panoramaFOV<40,"spherical zoom");
        for(int j=1;j<p.photos.size();j++){
            g.tap(K::E);verify(g.printIndex==j,"next plate");
            g.panoZoom(500);g.panoDrag(90500,-10000);
            verify(g.photoZoom>1&&g.photoZoom<=3.5f&&fabsf(g.photoPan.x)<=.5f,"still zoom");
            g.tap(K::R);verify(g.photoZoom==1,"still reset");
            stills++;
        }
        g.tap(K::Esc);
        verify(g.page==Vista&&g.printIndex==0,"return to sphere");
        g.tap(K::Q);g.tap(K::E);verify(!g.printIndex,"plate loop");
        g.tap(K::F);
        bool entered=g.page==Playing&&g.era==p.era&&g.shorePoint(g.era,g.pos.xy);
        if(entered&&p.room>=0){
            auto&t=g.map.rooms[g.era][p.room];in++;
            auto center=t.door+V2{0,t.facing*std::min(2.75f,t.depth*.61f)};
            g.pathfind.clear();g.leg=0;
            entered=g.search(g.pos.xy,center,.293)&&!g.pathfind.empty()&&distance(g.pathfind.back(),center)<.42f;
            g.stopGuide();
            g.warp(center,t.facing*PI/2);
            entered=entered&&g.inside()&&g.closestView()==i;
        }
        if(!entered)blockers++;
        fprintf(stderr,"%s place %02d %-18s %6.1f %7.1f %.2f, rot %.2f\n",entered?"OK":"BAD",i,p.key.c_str(),g.pos.x,g.pos.y,g.pos.z,heading);
        verify(g.hero==2&&fabsf(g.life.hp-78.5f)<.001f&&g.stage==Finished,"preserve lead, health, story");
    }
    verify(!blockers&&in==36&&stills==book.count,"every place and doorway");
    g.tap(K::P);
    for(int j=Cab;j<=Horse;j++){g.mode=Mode(j);verify(!g.canVisit(),"cannot teleport while aboard");}
    g.mode=Foot;g.combat=.3;verify(!g.canVisit(),"combat");g.combat=0;
    g.racing=true;verify(!g.canVisit(),"race");g.racing=false;g.tap(K::P);
    verify(g.resume(true)&&g.hero==2&&g.era==1&&g.stage==Finished,"resume free exploration");
    fprintf(stderr,"PASS album · %zu locations · %d entrances · %d stills · save · quest / vehicle / fight / race guards\n",book.places.size(),in,stills);
    return 0;
}
}
struct ContactSheets:Showcase{
    ContactSheets(NSString *dst):Showcase(dst){}
    int run(string arg){
        if(arg=="walk")return Checks::visit(path,g);
        g.freeExplore();g.tap(K::P);
        for(int i=0;i<g.archive().sections.size();i++){
            if(!g.directory)g.tap(K::Tab);
            g.guideClick(100+i);
            record("shelf"+std::to_string(i),1);
            if(arg=="first"&&i>=1)break;
        }
        g.tap(K::Tab);
        for(int i=0;i<g.archive().places.size();i++)@autoreleasepool{
            g.panoSwitch(i);
            auto has=[&](){return [NSFileManager.defaultManager fileExistsAtPath:file(ns("Cinema/Album/"+g.print().image+".jpg"))];};
            if(!has()){if(arg=="first")continue;check(false,"missing "+g.print().image);}
            record(g.print().image,1);
            if(arg!="first"&&i>0&&i<44&&i%4!=0)continue;
            g.tap(K::E);
            if(has())record(g.print().image,1);
            if(g.location().room>=0){
                g.setPrint(3);
                if(has())record(g.print().image,1);
            }
        }
        if(arg=="first")return 0;
        Checks::visit(path,g);
        g.tap(K::P);g.panoSwitch(13);g.tap(K::Space);
        for(int i=0;i<4;i++){g.panoramaYaw=i*PI*.5f;record("around"+std::to_string(i),1);}
        g.tap(K::Space);
        for(int i=0;i<16;i++){
            g.panoSwitch((i*31)%81);
            check(r.panorama(g.print().image,true)!=nil,"immediate guide preview");
        }
        for(int j=0;j<1200&&r.waiting;j++){
            [NSThread sleepForTimeInterval:.01];
            r.panorama(g.print().image,true);
        }
        check(r.pano&&r.pano.width>4096&&!r.waiting,"full panorama arrived");
        r.closePrint();check(r.pano==nil,"texture release");
        return 0;
    }
};
