#pragma once
#include "Visual.hpp"
namespace Boxing {
constexpr V2 street={375.4f,-238.6f}, wall={381.25f,-234.71875f};
inline void setup(Game&g,V2 p=street,float yaw=0){
    g.freeExplore();g.crowd[0].clear();g.warp(p,yaw,0);
    g.toastLeft=g.bannerLeft=g.saveLeft=g.fade=0;
}
inline Human& actor(Game&g,V2 q,Role role=Citizen){
    auto&h=g.insertRole(0,role,9,q,angle(g.pos.xy-q),1,true);
    h.wait=20;h.hostile=role==Raider;h.health.cool=10;return h;
}
// Same input trace runs against the original and patched Game. Count HP edges
// independently of animation events so repeated damage cannot hide in a counter.
inline void probe(Game&g,bool verify){
    auto swing=[&](const char*label,V2 p,V2 diff,int expected,Role role=Citizen){
        setup(g,p);auto&h=actor(g,p+diff,role);
        float hp=h.health.hp,previous=hp;
        int hits=0,first=-1;
        g.tap(K::Action);
        for(int i=1;i<=60;i++){
            g.tick(1.f/120);
            if(h.health.hp<previous){++hits;if(first<0)first=i;}
            previous=h.health.hp;
        }
        fprintf(stderr,"PROBE %-14s hp=%.0f->%.0f hits=%d first120=%d yaw=%.1f step=%.3fm\n",label,hp,previous,hits,first,g.yaw*180/PI,distance(p,g.pos.xy));
        if(verify)check(hits==expected&&hp-previous==32*expected&&(!hits||(first>=19&&first<=22)),label);
    };
    swing("close",street,V2{1.08f,0},1);
    swing("outside",street,V2{1.73f,0},0);
    swing("side",street,V2{0,1.05f},0);
    swing("behind",street,V2{-1.03f,0},0);
    swing("wall_1cell",wall-V2{.53f,0},V2{1.06f,0},0);
    swing("keeper",street,V2{1,0},0,Keeper);
    swing("story",street,V2{1,0},0,Foreman);
    for(int mode=0;mode<4;++mode){
        setup(g,street,mode==2?PI:0);
        auto&h=actor(g,street+V2{1,0},Raider);
        h.health.punch=.52f;h.health.impact=false;
        if(mode==3)h.yaw=0;
        if(mode==1)g.life.invul=1;
        g.keys(K::Block);float before=g.stamina,elapsed=0;int hits=0;
        for(int i=0;i<48;i++){
            float old=g.life.hp;g.tick(1.f/120);elapsed+=1.f/120;hits+=g.life.hp<old;
        }
        fprintf(stderr,"PROBE guard%d hp=100->%.0f hits=%d stamina=%.2f->%.2f\n",mode,g.life.hp,hits,before,g.stamina);
        if(verify){
            check(g.life.hp==(mode==0?98:mode==2?87:100)&&hits==(mode==0||mode==2),"directional block");
            if(mode==1)check(fabsf(g.stamina-(before-1.97f*elapsed))<.01f,"no duplicate block cost during invulnerability");
        }
    }
}
inline void drills(Game&g){
    check(g.map.solid(0,wall)&&!g.lineOfReach(wall-V2{.53f,0},wall+V2{.53f,0}),"single-cell wall fixture");
    for(int hz:{24,30,60,120}){
        setup(g);auto&h=actor(g,street+V2{1.08f,0});
        int hits=0,first=0;float previous=100;
        g.tap(K::Action);
        for(int i=1;i<=hz;i++){
            if(i==2)g.tap(K::Action);
            g.tick(1.f/hz);
            if(previous>h.health.hp){hits++;first=i;}
            previous=h.health.hp;
        }
        check(hits==1&&previous==68&&first>=.166f*hz-.001f&&first<=.166f*hz+1.01f,"one impact per swing");
        check(g.stamina==100&&h.p.x>street.x+1.24f,"recoil and stamina recovery");
        fprintf(stderr,"PASS %dHz hp=100->68 hits=%d frame=%d recoil=%.3fm stamina=100->87->100\n",hz,hits,first,h.p.x-street.x-1.08f);
    }
    setup(g);actor(g,street+V2{.78f,0},Vendor);actor(g,street+V2{1.f,0});
    g.tap(K::Action);g.tick(.46f);
    check(g.crowd[0][0].health.hp==100&&g.crowd[0][1].health.hp==100,"seller screens passerby");
    g.tap(K::E);check(g.medicine==3,"seller still gives food");
    setup(g);actor(g,street+V2{1,0},Foreman);g.tap(K::Action);g.tick(.46f);
    g.tap(K::E);check(g.page==Dialogue&&g.speaker==Foreman,"quest dialogue");Checks::say(g);
    setup(g);auto&immune=actor(g,street+V2{1,0});immune.health.invul=1;
    g.tap(K::Action);g.tick(.33f);
    check(immune.health.hp==100&&immune.fear==0&&g.shake==0&&g.life.chain==0,"immune target");
    setup(g);auto&escape=actor(g,street+V2{1,0});g.tap(K::Action);g.tick(.12f);
    escape.p=g.ground(street+V2{0,1});g.tick(.33f);
    check(escape.health.hp==100&&g.life.chain==0,"sidestep before extension");
    setup(g);auto&walker=actor(g,street+V2{1,0});walker.moving=true;
    g.tap(K::Action);g.tick(.8f);
    check(walker.health.hp==68&&walker.fear>0&&walker.p.x>street.x+1.3f,"moving bystander flees");
    setup(g);g.life.hp=39;g.tap(K::H);check(g.life.hp==84&&g.medicine==1,"food healing");
    fprintf(stderr,"PASS moving citizen flees hp=100->68 hits=1, H hp=39->84 food=2->1\n");
    setup(g);g.stamina=12;g.tap(K::Action);check(!g.attack&&g.stamina==12,"exhausted");
    g.tick(.5f);g.tap(K::Action);g.tick(.46f);g.tap(K::Action);
    check(g.life.hand==0,"whiff resets combo");
    setup(g);actor(g,street+V2{1,.32f});actor(g,street+V2{1,-.32f});
    g.tap(K::Action);g.tick(.41f);
    check(g.crowd[0][0].health.hp+g.crowd[0][1].health.hp==168,"one victim");
    fprintf(stderr,"PASS protected seller, story dialogue, invulnerability, sidestep, exhaustion, missed combo, two targets\n");

    setup(g);auto&civil=actor(g,street+V2{1,0});
    for(int i=0;i<3;i++){
        g.tap(K::Action);check(g.life.hand==i,"three consecutive attacks");g.tick(.46f);
        check(civil.health.hp==(i==0?68:i==1?36:0),"combination damage");
    }
    check(civil.health.fallen>0&&civil.fear>0,"civilian down");
    g.tick(.48f);V3 rest=civil.p;
    check(civil.health.lean>1.49f&&civil.health.floatZ==0,"grounded");
    g.tick(3.4f);check(simd_distance(rest,civil.p)<.001f&&civil.health.lean<1.5f,"no sliding while down");
    g.tick(.5f);check(civil.health.fallen==0&&civil.health.hp==50&&civil.health.lean==0&&civil.health.invul>0,"revival");
    g.tick(2);check(civil.health.hp>50&&civil.health.invul==0,"civilian heals");
    fprintf(stderr,"PASS citizen hp=100->68->36->0->50->%.1f hits=3 lean=1.50 slide=0m\n",civil.health.hp);

    setup(g);auto&cart=g.mounts[Cart];cart.p=g.ground(street);cart.yaw=0;
    V2 rim=street+V2{0,1.03f};
    check(!g.parked(rim,0)&&g.combatObstacle(rim,0),"rim outside stock vehicle box");
    setup(g);g.mounts[Cart].p=g.ground(street);g.mounts[Cart].yaw=0;
    g.warp(street-V2{1.96f,0},0);auto&wheel=actor(g,street-V2{.95f,0});wheel.health.hp=20;
    g.tap(K::Action);g.tick(.24f);
    check(wheel.health.fallen>0,"down by cart");
    for(int n=0;n<300;n++){
        g.tick(1.f/60);
        check(!g.combatObstacle(wheel.p.xy,.20f)&&!g.map.solid(0,wheel.p.xy),"no trapped feet");
        check(fabsf(wheel.p.z-g.height(wheel.p.xy))<.002f&&wheel.health.floatZ>=0,"no sinking");
        if(wheel.health.fallen>0)
            check(g.lineOfReach(wheel.p.xy,wheel.p.xy-dir(wheel.health.fallYaw)*1.8f,.29f),"body clear of wheel");
    }
    check(wheel.health.hp==50&&wheel.health.fallen==0,"get up by cart");
    setup(g);g.mounts[Cart].p=g.ground(street);g.mounts[Cart].yaw=0;
    V2 edge=street+V2{0,1.18f};
    g.warp(edge,PI/2);g.keys(K::Block);g.keys(K::W);g.tick(.4f);
    check(g.pos.y>edge.y+.38f,"guard can exit wheel clearance");
    g.keys(K::Block,false);g.keys(K::W,false);g.tick(.2f);
    g.warp(edge+V2{0,1},-PI/2);auto&nearRim=actor(g,edge);nearRim.health.hp=20;
    g.tap(K::Action);g.tick(.63f);
    check(nearRim.health.fallen>0&&g.fallClearance(nearRim.p,nearRim.health.fallYaw+PI,1)==1,"close rim fall");
    fprintf(stderr,"PASS guard steps away from rim, fall at y=1.18m yaw=%.1f clearance=1\n",nearRim.health.fallYaw*180/PI);
    V3 foot=g.ground(wall-V2{.52f,0});g.moveBody(foot,V2{1.1f,0},.2f,true);
    check(foot.x<wall.x-.15f,"swept movement into thin wall");
    fprintf(stderr,"PASS wheel fall hp=20->0->50 hits=1, clearance checked 300 frames, wall stop=%.3fm\n",wall.x-foot.x);
}
inline void ambush(Game&g,int route,Mode mode){
    g.freeExplore();g.autosave=true;g.path=route;g.stage=Ambush;g.loaves=12;
    g.assistedVia=route;g.bridgePass=g.helped=true;g.resetStable();
    auto&r=g.mounts[mode];auto&tr=g.map.roads[route];
    r.s=g.stopS(1,route)-6.35f;r.lane=-.7f;r.p=tr.lane(r.s,r.lane);
    r.yaw=angle(tr.heading(r.s+1.26f,2.85f));
    g.warp(r.p.xy,r.yaw,0);g.mode=mode;g.toastLeft=g.fade=0;
    g.tap(K::E);Checks::decide(g,0);
    check(g.duel&&g.mode==Foot&&!g.save(false),"fight and unsafe save lock");
}
inline void checkpoints(Game&g){
    for(Mode m:{Cart,Horse})for(int route=0;route<3;route++){
        ambush(g,route,m);g.life.hp=13;g.life.calm=5.8f;
        int hits=0;
        for(int i=0;i<180&&!g.life.fallen;i++){
            float hp=g.life.hp;g.tick(1.f/30);hits+=g.life.hp<hp;
        }
        check(hits==1,"one unguarded hit from 13 HP");
        check(g.life.hp==0&&g.life.fallen>0&&!g.save(false),"knocked out by opponent");
        g.tap(K::H);g.tap(K::F);g.tap(K::E);
        check(g.life.hp==0&&g.page==Playing&&g.mode==Foot,"down action gate");
        Checks::clock(g,5,[&]{return !g.duel;});
        check(g.koCount==1&&g.life.hp==74&&g.stamina==100&&g.life.invul>2.9f,"KO recovery");
        check(!g.combatObstacle(g.pos.xy,.22f)&&g.near(g.mainGoal())&&g.nearestRide()==m,"safe wakeup near ride");
        check(g.resume(false)&&g.stage==Ambush&&g.life.hp==74&&g.loaves==12&&!g.duel,"saved retry");
        g.tap(K::E);Checks::decide(g,1);
        check(g.stage==Deliver&&g.loaves==12,"peace after KO");
        g.tap(K::F);check(g.mode==m&&g.resume(false)&&g.mode==m&&g.stage==Deliver,"remount and save");
        fprintf(stderr,"PASS KO route=%d mount=%s hp=13->0->74 hits=%d resume=Ambush peace=Deliver loaves=12 remount=1\n",route+1,m==Cart?"cart":"horse",hits);
    }
    ambush(g,0,Cart);g.tick(1.25f);g.tap(K::E);Checks::decide(g,1);
    check(!g.duel&&g.stage==Deliver,"de-escalation");
    for(auto&h:g.crowd[0])if(h.role==Raider)check(!h.hostile&&h.health.punch==0,"no stuck attackers");
    g.freeExplore();g.tracked=Bandits;g.side[Bandits]=1;g.warp(Game::raidersCamp+V2{1,0},PI,0);
    g.tap(K::E);Checks::decide(g,0);check(g.duel,"camp combat");
    g.pos=g.ground(Game::arch+V2{5,0});g.tick(.1f);
    check(!g.duel&&!g.sideDone(Bandits),"retreat");
    g.warp(Game::raidersCamp+V2{1,0},PI,0);g.tap(K::E);Checks::decide(g,0);
    int opponents=0;for(auto&h:g.crowd[0])opponents+=h.role==Raider;
    check(g.duel&&opponents==2,"clean retry");
    fprintf(stderr,"PASS mid-fight peace, retreat, side encounter retry opponents=%d\n",opponents);
}
// Each take advances the real game at a fixed 24 Hz, including input, substeps,
// animation, camera and HUD. Only the initial conditions vary between takes.
using Capture=std::function<void(const char*,int,std::optional<Camera>)>;
inline void takes(Game&g,const Capture&capture){
    const float dt=1.f/24;
    setup(g);
    auto&h=actor(g,street+V2{1.28f,0},Raider);
    h.health.cool=.58f;
    g.keys(K::Block);
    V3 pivot=g.pos+V3{1.04f,0,1.01f};
    auto side=Camera::look(pivot+V3{-.65f,-4.15f,.58f},pivot,58);
    int start=-1,hits=0;float old=100;
    for(int i=0;i<192;i++)@autoreleasepool{
        if(start<0&&g.life.hp<100)start=i+6;
        bool attack=start>=0&&i>=start&&h.hostile;
        g.keys(K::Block,start<0||i<start);
        g.keys(K::Action,attack);
        g.tick(dt);
        if(h.health.hp<old)++hits;
        old=h.health.hp;
        capture("exchange",i,side);g.sounds.clear();
    }
    fprintf(stderr,"TAKE exchange frames=192 player=100->%.0f opponent=100->%.0f hits=%d down=%d\n",g.life.hp,h.health.hp,hits,h.health.fallen>0);
    check(hits==3&&g.banditKills==1&&h.health.hp>=50&&h.health.fallen==0&&g.life.hp>=98,"live block, combo and rise");

    ambush(g,1,Horse);g.life.hp=13;g.life.calm=5.8f;g.toastLeft=g.saveLeft=0;
    for(int i=0;i<192;i++)@autoreleasepool{
        g.tick(dt);capture("recovery",i,{});g.sounds.clear();
    }
    check(g.koCount==1&&g.life.hp>=74&&!g.duel&&g.loaves==12&&g.stage==Ambush,"live recovery");
    fprintf(stderr,"TAKE recovery frames=192 hp=13->0->%.0f KO=%d loaves=%d\n",g.life.hp,g.koCount,g.loaves);

    ambush(g,0,Cart);g.toastLeft=g.saveLeft=0;
    int after=0,i=0;
    for(;i<360&&after<40;i++)@autoreleasepool{
        float nearest=1e5f;V2 aim={};
        for(auto&enemy:g.crowd[0])if(enemy.hostile&&enemy.health.fallen<=0&&g.dist(enemy.p.xy)<nearest){
            nearest=g.dist(enemy.p.xy);aim=enemy.p.xy-g.pos.xy;
        }
        if(g.duel&&nearest<7)g.camYaw=turn(g.camYaw,angle(aim),dt*5.34f);
        g.keys(K::W,g.duel&&nearest>1.09f&&nearest<7);
        g.keys(K::Action,g.duel&&nearest<1.49f);
        if(!g.duel&&++after==19)g.tap(K::F);
        g.tick(dt);capture("ambush",i,{});g.sounds.clear();
    }
    check(g.stamina>55,"energy recovers while mounted");
    fprintf(stderr,"TAKE ambush frames=%d hp=100->%.0f downed=%d loaves=%d stage=%d remount=%d\n",i,g.life.hp,g.banditKills,g.loaves,g.stage,g.road());
    check(g.banditKills==2&&g.stage==Deliver&&g.loaves==12&&g.mode==Cart,"live victory and remount");
    check(g.save(false)&&g.resume(false)&&g.mode==Cart&&g.loaves==12,"post-fight save");
    Checks::arrive(g);g.tap(K::F);check(g.loaves==12&&g.near(g.mainGoal()),"reach foreman");
    g.tap(K::E);check(g.page==Dialogue&&g.speaker==Foreman,"delivery dialogue");
    Checks::say(g);check(g.stage==Evidence&&g.loaves==0&&g.resume(false)&&g.stage==Evidence,"delivery save");
    fprintf(stderr,"PASS combat -> F -> save/resume -> G -> F -> E Foreman -> loaves=12->0 -> resume Evidence\n");

    // Two unobstructed foot positions on opposite sides of the rear rim.
    // Both punches start in range. Only W and the camera move between them.
    setup(g);
    g.mounts[Cart].p=g.ground(street);g.mounts[Cart].yaw=0;
    V2 startAt=street+V2{.14f,1.36f},other=street+V2{-.72f,.76f};
    g.warp(startAt,angle(other-startAt));g.fade=0;
    auto&ped=actor(g,other);
    check(!g.combatObstacle(startAt,.22f)&&!g.combatObstacle(other,.22f)&&
          g.dist(other)<1.08f&&!g.lineOfReach(startAt,other),"wheel between two clear positions");
    V3 axle=g.ground(street);
    auto view=Camera::look(axle+V3{-3.4f,4.67f,2.67f},axle+V3{-.16f,.85f,.86f},58);
    float firstGap=g.dist(other),secondGap=0;hits=0;
    for(int frame=0;frame<72;frame++)@autoreleasepool{
        if(frame==8)g.tap(K::Action);
        if(frame==22)check(ped.health.hp==100&&g.dist(startAt)<.001f,"blocked swing without lunge");
        if(frame>=23&&frame<40){
            bool moving=g.pos.x>street.x-.93f;
            g.camYaw=moving?angle(V2{-.90f,.23f}):angle(other-g.pos.xy);
            g.keys(K::W,moving);
        }
        if(frame==40){
            secondGap=g.dist(other);
            check(g.lineOfReach(g.pos.xy,other)&&secondGap<1.08f,"clear swing around cart");
            g.tap(K::Action);
        }
        float hp=ped.health.hp;g.tick(dt);hits+=ped.health.hp<hp;
        capture("wheel",frame,view);g.sounds.clear();
    }
    fprintf(stderr,"TAKE wheel frames=72 gaps=%.3f,%.3f hp=100->100->%.0f hits=%d\n",firstGap,secondGap,ped.health.hp,hits);
    check(hits==1&&ped.health.hp==68,"only the clear swing lands");
}
inline void checkShops(Game&g){
    g.freeExplore();
    for(int e:{0,1}){
        bool talked=false;
        for(auto&h:g.crowd[e]){
            if(h.role!=Keeper||!g.map.residents[e].at(h.place).indoors)continue;
            V2 at=h.p.xy+dir(h.yaw)*.95f;
            if(!g.shorePoint(e,at))continue;
            g.warp(at,h.yaw+PI,e);
            if(g.nearNpc()!=&h||!g.lineOfReach(at,h.p.xy))continue;
            V3 before=h.p;g.tap(K::Action);g.tick(.5f);
            check(h.health.hp==100&&simd_distance(h.p,before)<.001f,"merchant protected");
            g.tap(K::E);
            if(g.page==Dialogue&&g.merchant()==&h){
                fprintf(stderr,"PASS shop era=%d key=%s hp=100->100 hits=0 E dialogue\n",e,g.address(h)->key.c_str());
                Checks::say(g);talked=true;break;
            }
            Checks::say(g);
        }
        check(talked,"shop after accidental swing");
    }
}
inline int film(NSString*folder){
    Showcase s(folder);auto&g=s.g;auto&r=s.r;
    checkShops(g);
    constexpr int w=1280,h=720;
    r.resize(w,h);Tex out=r.gpu.screen(displayFmt,w,h);
    Buf pixels=r.gpu.buffer(w*h*4);
    std::ofstream raw(str([folder stringByAppendingPathComponent:@"frames.bgra"]),std::ios::binary);
    std::ofstream log(str([folder stringByAppendingPathComponent:@"frames.csv"]));
    log<<"frame,take,local,player_hp,stamina,attack,guard,fallen,opponent,enemy_hp,enemy_stamina,enemy_fallen,enemy_lean,downed,loaves,stage,mode\n";
    int frames=0;
    takes(g,[&](const char*name,int i,std::optional<Camera>cam){
        Frame f(r.world[g.era]);g.present(f,1.f/24);if(cam)f.cam=*cam;
        auto cmd=[r.gpu.queue commandBuffer];r.encode(f,cmd);
        Tex hud=s.hud.draw(g,r.gpu,f.cam,w,h);
        r.overlay(cmd,out,hud,V4{0,g.t,clampf(g.fadeHit*2.7f),0});
        auto copy=[cmd blitCommandEncoder];
        [copy copyFromTexture:out sourceSlice:0 sourceLevel:0 sourceOrigin:MTLOriginMake(0,0,0)
          sourceSize:MTLSizeMake(w,h,1) toBuffer:pixels destinationOffset:0 destinationBytesPerRow:w*4 destinationBytesPerImage:w*h*4];
        [copy endEncoding];r.gpu.checkDone(cmd);
        raw.write((const char*)pixels.contents,w*h*4);
        auto*foe=g.opponent();
        if(string(name)=="exchange"||string(name)=="wheel")foe=&g.crowd[0].front();
        log<<frames++<<","<<name<<","<<i<<","<<g.life.hp<<","<<g.stamina<<","<<g.attack<<","<<g.blocking<<","<<g.life.fallen
           <<","<<(foe?foe->id:-1)<<","<<(foe?foe->health.hp:-1)<<","<<(foe?foe->stamina:-1)
           <<","<<(foe?foe->health.fallen:0)<<","<<(foe?foe->health.lean:0)<<","<<g.banditKills<<","<<g.loaves<<","<<g.stage<<","<<g.mode<<"\n";
        check(raw.good()&&log.good(),"Metal recording failed");
    });
    raw.close();log.close();check(raw.good()&&log.good(),"recording flush failed");
    fprintf(stderr,"PASS Metal 1280x720 24Hz frames=%d\n",frames);
    return 0;
}
inline int run(NSString *out,const string&mode){
    if(mode=="film")return film(out);
    Game g;g.configure(out);probe(g,mode!="probe");
    if(mode=="test"){
        drills(g);checkpoints(g);
        takes(g,[](const char*,int,std::optional<Camera>){});
    }
    return 0;
}
}
