#pragma once
#include "Checks.hpp"
namespace Checks {
inline void hudStage(Game&g,Stage expect){assertOn(g,g.stage==expect,"wrong stage, wanted "+std::to_string(expect));}
inline void setSide(Game &g,int j){
    g.tap(K::J);g.slot=j+1;g.tap(K::Return);assertOn(g,g.tracked==j&&g.page==Playing,"track side "+std::to_string(j));
}
inline void moveTalk(Game&g,int j,int index=-1){
    auto target=g.goal();if(target.era>=0&&g.era!=target.era)g.tap(K::T);
    if(!g.near(g.goal()))arrive(g);
    dump(g,"visit");
    assertOn(g,g.near(g.goal()),"no route to "+g.goal().text);
    g.tap(K::E);say(g);if(index>=0)decide(g,index);
    assertOn(g,g.page==Playing,"side dialogue "+std::to_string(j));
}
inline void mountWest(Game&g,int path,bool horse=false){
    if(g.dist(Waystation)>6)arrive(g);
    assertOn(g,g.dist(Waystation)<9,"station outside reach");
    if(horse&&g.nearestRide()!=Horse){arrive(g);}
    g.tap(K::F);
    assertOn(g,g.mode==(horse?Horse:Cart),"wrong ride");
    if(g.path!=path){int shortcut[]={K::One,K::Two,K::Three,K::Four,K::Five};g.tap(shortcut[path]);}
    assertOn(g,g.path==path,"not selected");
}
inline void travel(Game&g){
    g.keys(K::Shift,true);g.tap(K::Z);
    clock(g,139,[&]{return !g.ride().cruise;});
    g.keys(K::Shift,false);assertOn(g,g.road()&&!g.ride().cruise,"vehicle stuck");g.tap(K::F);
    dump(g,"stop");
}
inline int systems(NSString*dir,Renderer&r){
    Game g;g.configure(dir);
    for(int i=0;i<2;i++){r.load(i);g.link(r.world[i]);}
    g.freeExplore();
    g.tap(K::T);setSide(g,Cloth);
    moveTalk(g,Cloth);moveTalk(g,Cloth);moveTalk(g,Cloth,0);moveTalk(g,Cloth,1);
    assertOn(g,g.sideDone(Cloth)&&g.wardrobe,"cloth");fprintf(stderr,"PASS cloth\n");
    setSide(g,Artisan);moveTalk(g,Artisan);mountWest(g,3);travel(g);moveTalk(g,Artisan);
    g.tap(K::F);g.tap(K::V);travel(g);moveTalk(g,Artisan);assertOn(g,g.sideDone(Artisan),"missing artisan");fprintf(stderr,"PASS artisan\n");
    setSide(g,Pharaoh);moveTalk(g,Pharaoh);mountWest(g,4);travel(g);moveTalk(g,Pharaoh,0);assertOn(g,g.sideDone(Pharaoh),"decree");fprintf(stderr,"PASS decree\n");
    g.tap(K::F);g.tap(K::V);travel(g);
    setSide(g,Race);moveTalk(g,Race,0);mountWest(g,2,true);travel(g);
    assertOn(g,g.sideDone(Race)&&g.bestTime<68,"race time");fprintf(stderr,"PASS race %.3f\n",g.bestTime);
    g.tap(K::F);g.tap(K::V);travel(g);
    setSide(g,Bandits);moveTalk(g,Bandits);moveTalk(g,Bandits,1);assertOn(g,g.sideDone(Bandits),"bandits");fprintf(stderr,"PASS bandits\n");
    setSide(g,LostShip);moveTalk(g,LostShip);g.tap(K::F);assertOn(g,g.mode==Boat,"no skiff");
    arrive(g);dump(g,"wreck");assertOn(g,g.near(g.goal()),"paddle to wreck");
    g.tap(K::F);g.keys(K::C);clock(g,.73,[]{return false;});g.tap(K::E);say(g);g.keys(K::C,false);
    assertOn(g,g.sideDone(LostShip),"dive");fprintf(stderr,"PASS dive\n");
    g.tap(K::F);assertOn(g,g.mode==Boat,"swimming remount");
    g.tap(K::R);setSide(g,Film);
    moveTalk(g,Film);moveTalk(g,Film);moveTalk(g,Film);assertOn(g,g.sideDone(Film),"film");fprintf(stderr,"PASS film\n");
    assertOn(g,g.completed()==7,"missing side content");
    g.tap(K::T);g.tap(K::Q);g.keys(K::Space);clock(g,.66,[]{return false;});g.keys(K::Space,false);
    assertOn(g,g.flying&&g.pos.z>10,"flight");g.tap(K::Q);assertOn(g,!g.flying,"landing");
    g.tap(K::R);
    for(Mode k:{Cab,Bike}){
        auto &v=g.mounts[k];V2 p0=v.p.xy;
        g.warp(p0+ortho(::dir(v.yaw))*1.64f,v.yaw-PI/2,1);
        assertOn(g,g.nearestRide()==k,"target vehicle");g.tap(K::F);assertOn(g,g.mode==k,"city mount");
        g.keys(K::W);clock(g,1.51,[]{return false;});g.keys(K::W,false);
        fprintf(stderr,"City %d moved %.2fm\n",k,g.dist(p0));assertOn(g,g.dist(p0)>1.31,"vehicle stuck");
        g.tap(K::F);if(g.aboard())g.tap(K::F);assertOn(g,g.mode==Foot,"exit");
    }
    g.warp(V2{376,-231.2},PI);
    g.tap(K::Space);clock(g,.27,[]{return false;});assertOn(g,g.jump>.42,"jump");
    clock(g,.8,[]{return false;});assertOn(g,g.jump==0,"touch down");
    auto&victim=g.insertRole(1,Citizen,4,g.pos.xy+V2{-1.16f,0.f},0.f);victim.wait=15;
    for(int i=0;i<3;i++){
        g.tap(K::Action);clock(g,.46,[]{return false;});
        if(victim.health.fallen>0)break;
        g.pos.xy=victim.p.xy+V2{1.12f,0};
    }
    assertOn(g,victim.health.fallen>0,"civilian fall");clock(g,.5,[]{return false;});assertOn(g,victim.health.lean>1.2,"physical fall angle");
    clock(g,5.1,[]{return false;});assertOn(g,victim.health.fallen<=0&&victim.health.hp>0,"stand up");
    g.strike(g.life,V2{1,0},101,1);clock(g,5.2,[]{return false;});assertOn(g,g.koCount==1&&g.life.hp>0,"player recovery");
    g.save();g.begin();say(g);g.save();const Stage checkpoint=g.stage;
    g.toTitle();g.tap(K::G);
    assertOn(g,!g.autosave&&g.stage==Finished&&g.completed()==7&&g.wardrobe,"explore save slot");
    g.toTitle();g.tap(K::Return);
    assertOn(g,g.autosave&&g.stage==checkpoint&&g.completed()==0,"separate main save");
    g.toTitle();g.slot=1;g.tap(K::Return);assertOn(g,g.page==Decide,"explore save detected");decide(g,0);
    assertOn(g,g.completed()==7&&g.page==Playing,"resume via title");
    g.flying=true;g.tap(K::Esc);g.slot=int(g.choices().size())-1;g.tap(K::Return);
    assertOn(g,g.page==Decide&&g.slot==0,"unsaved title warning");
    decide(g,0);assertOn(g,g.page==Playing&&g.flying,"keep playing unsaved session");
    g.tap(K::Esc);g.slot=int(g.choices().size())-1;g.tap(K::Return);decide(g,1);
    assertOn(g,g.page==Title&&!g.playing,"explicit leave without overwriting");
    g.tap(K::G);
    assertOn(g,g.completed()==7&&!g.flying,"resume safe checkpoint");
    fprintf(stderr,"PASS pause and unsafe exit warning, resume last safe position\n");
    fprintf(stderr,"PASS seven side quests, five vehicles, flight, combat, knockdown, revival, independent slots\n");return 0;
}
}
