#pragma once
#include "../Core/Game.hpp"
namespace Checks {
inline void dump(Game&g,const char*op){
    auto a=g.goal();
    fprintf(stderr,"%s stage=%d page=%d mode=%d (%7.2f %7.2f %5.2f) s=%.1f goal='%s' (%.1f %.1f) d=%.2f %s\n",op,g.stage,g.page,g.mode,g.pos.x,g.pos.y,g.pos.z,g.ride().s,a.text.c_str(),a.pos.x,a.pos.y,g.dist(a.pos),g.toast.c_str());
}
inline void assertOn(Game&g,bool b,const string&msg){if(!b){dump(g,"FAIL");check(false,msg);}}
inline void clock(Game &g,float limit,std::function<bool()> stop){
    for(int j=0;j<int(limit*30.f);j++){@autoreleasepool{if(stop())break;g.tick(1.f/30);g.sounds.clear();}}
}
inline void arrive(Game&g){
    g.tap(K::G);
    clock(g,150,[&]{return !g.guided&&!g.ride().cruise;});
}
inline void say(Game&g){
    for(int k=0;k<80&&g.page==Dialogue;k++)g.tap(K::E);
}
inline void decide(Game&g,int i){
    check(g.page==Decide,"expected choice");g.slot=i;g.tap(K::Return);say(g);
}
// Y opens the contact sheet in 3.1. F there means Visit, not Board.
inline void checkStrips(Game&g,int closeKey=K::Y){
    auto mode=g.mode;auto stage=g.stage;auto pos=g.pos;
    g.tap(K::Y);
    assertOn(g,g.page==Prints&&g.mode==mode&&g.stage==stage&&simd_distance(g.pos,pos)<.001f,"Y opens strips without summoning");
    g.tap(closeKey);
    assertOn(g,g.page==Playing&&g.mode==mode&&g.stage==stage&&simd_distance(g.pos,pos)<.001f,"Y returns to play in place");
}
inline int ride(NSString*dir){
    Game g;g.configure(dir);g.freeExplore();
    auto &canal=g.map.roads[1];
    float start=canal.nearest(V2{-612,-238});
    for(float i=-15;i<=15;i+=.25f)for(float offset:{-3.54f,-3.14f,3.14f,3.54f}){
        auto p=canal.lane(start+i,offset);
        float otherDist=0;const auto&ridge=g.map.roads[3];
        V3 branch=ridge.at(ridge.nearest(p.xy,&otherDist));
        float top=otherDist<3.64f?std::max(branch.z,p.z):p.z;
        if(fabsf(g.height(p.xy)-top)>.03f)
            fprintf(stderr,"curb %.3f %.3f: road=%.3f branch=%.3f dist=%.4f got=%.3f\n",p.x,p.y,p.z,branch.z,otherDist,g.height(p.xy));
        assertOn(g,fabsf(g.height(p.xy)-top)<.03f,"raised causeway curb elevation");
    }
    fprintf(stderr,"PASS raised causeway · 484 heel-height comparisons\n");
    for(int k=0;k<5;k++)for(Mode mode:{Cart,Horse})for(int boost=0;boost<2;boost++){
        g.resetStable();g.selectPath(k);
        auto&m=g.mounts[mode];g.warp(m.p.xy+ortho(::dir(m.yaw))*(mode==Cart?1.66f:-1.02f),m.yaw,0);
        checkStrips(g);
        g.tap(K::F);assertOn(g,g.mode==mode,"F mount");g.keys(K::Shift,boost);g.tap(K::Z);float t=g.seconds;
        float bias=0;int bad=0;float grade=0;
        auto &tr=g.map.roads[k];
        clock(g,170,[&]{
            if(!m.cruise)return true;
            float err=fabsf(g.height(m.p.xy)-m.p.z);
            if(m.s>104&&m.s<tr.length()-8){bias=std::max(bias,err);if(err>.22||g.map.solid(0,m.p.xy))bad++;}
            grade=std::max(grade,fabsf(tr.at(m.s+.5f).z-tr.at(m.s-.5f).z));return false;
        });
        check(!m.cruise&&m.s>tr.length()-10,"route incomplete");
        fprintf(stderr,"Route %d | %s %s | %.1f m | %.2f s | deck %.3f m | blocked %d | grade %.3f\n",k+1,modeNames[mode].c_str(),boost?"fast":"normal",tr.length()-7.8f-(mode==Cart?82:77),g.seconds-t,bias,bad,grade);
        assertOn(g,bad==0,"route blocked or deck mismatch");
        g.tap(K::V);g.tap(K::Z);
        clock(g,170,[&]{return !m.cruise;});assertOn(g,m.s<85,"return to stable");g.tap(K::F);assertOn(g,g.mode==Foot,"dismount");
    }
    // A quick second F must clear the previous boarding announcement.
    g.resetStable();g.selectPath(0);
    auto&cart=g.mounts[Cart];
    g.warp(cart.p.xy+ortho(::dir(cart.yaw))*1.66f,cart.yaw,0);
    g.tap(K::F);assertOn(g,g.mode==Cart&&g.toastLeft>0,"quick boarding");
    g.tap(K::F);assertOn(g,g.mode==Foot&&g.toastLeft<=0,"stale boarding toast on foot");
    fprintf(stderr,"PASS quick F exit clears boarding toast\n");
    return 0;
}
inline int story(Game &g,int route,bool combat,bool reveal,std::function<void(string)> snap={},bool horseback=false){
    g.begin();say(g);
    auto shot=[&](string name){if(snap)snap(name);};
    bool hadFight=false;
    for(int j=0;j<69;j++){
        Stage last=g.stage;Mode previous=g.mode;
        dump(g,"begin");
        if(g.stage==Finished)break;
        if(g.stage==Station)g.selectPath(route);
        if(g.stage==Deliver&&g.road()){arrive(g);g.tap(K::F);}
        if(!g.near(g.mainGoal())||g.stage==Station){arrive(g);}
        shot("stage"+std::to_string(g.stage));
        if(g.stage==Station){
            assertOn(g,g.nearestRide()==Cart,"station navigation");
            if(horseback){
                auto &mount=g.mounts[Horse];
                V2 side=mount.p.xy-ortho(::dir(mount.yaw))*1.04f;
                assertOn(g,g.search(g.pos.xy,side,.26f),"path from cart to horse");
                g.guided=true;clock(g,12,[&]{return !g.guided;});
                g.camYaw=angle(mount.p.xy-g.pos.xy);
                assertOn(g,g.dist(side)<.54f&&g.nearestRide()==Horse,"reach horse");
            }
        }
        assertOn(g,g.near(g.mainGoal()),"did not reach objective, "+g.goal().text);
        bool boarding=g.stage==FirstBoat||g.stage==Shore||g.stage==FinalBoat||g.stage==Station||(g.stage==Family&&g.aboard());
        if(boarding){
            auto previousMode=g.mode;
            checkStrips(g,horseback?K::Esc:K::Y);g.tap(K::E);assertOn(g,g.mode==previousMode&&g.stage==last&&g.page==Playing,"only F boards");
        }
        if(last==Deliver)assertOn(g,g.loaves==12&&!g.duel,"twelve loaves before handover");
        g.tap(boarding?K::F:(g.stage==EnterPast||g.stage==EnterToday)?K::T:K::E);
        if(g.page==Dialogue)shot("talk"+std::to_string(g.stage));
        say(g);
        if(g.page==Decide){
            shot("decide"+std::to_string(g.stage));
            switch(last){
                case Market:decide(g,1);break;
                case Seal:decide(g,0);assertOn(g,g.stage==Seal,"wrong seal should retry");g.tap(K::E);decide(g,2);break;
                case HelpCart:
                    decide(g,horseback?1:route==2?2:0);
                    if(horseback){
                        g.save();auto p=g.pos;int via=g.assistedVia;
                        assertOn(g,g.resume()&&g.stage==Ambush&&g.mode==Horse&&g.assistedVia==via&&via==route&&g.bridgePass&&simd_distance(g.pos,p)<.01f,"horse checkpoint");
                    }
                    break;
                case Ambush:decide(g,combat?0:1);break;
                case Evidence:
                    decide(g,combat?0:2);
                    assertOn(g,g.stage==Evidence&&!g.signature,"wrong witness should retry");
                    g.tap(K::E);decide(g,1);break;
                case Stamp:decide(g,2);assertOn(g,g.stage==Stamp&&!g.signature,"incorrect name");g.tap(K::E);decide(g,1);break;
                case GoBack:
                    decide(g,horseback?1:0);
                    if(horseback){
                        g.tap(K::F);assertOn(g,g.mode==Horse,"remount at plateau");
                        g.tap(K::V);g.tap(K::Z);clock(g,150,[&]{return !g.ride().cruise;});g.tap(K::F);
                        assertOn(g,g.stage==HandOver&&g.dist(Waystation)<14,"manual return");
                    }
                    break;
                case Reflections:decide(g,reveal?0:1);break;
                case Autograph:decide(g,route==2?0:1);break;
                default:assertOn(g,false,"unexpected choice");
            }
        }
        if(last==Deliver){
            assertOn(g,g.stage==Evidence&&g.loaves==0,"delivery acknowledged");
            fprintf(stderr,"PASS handover route=%d mount=%s fight=%d loaves=12->0 stage=Evidence\n",route+1,horseback?"horse":"cart",combat);
        }
        if(g.duel){
            hadFight=true;shot("fight");
            for(int f=0;f<30*24&&g.duel;f++){
                float nearest=1e6;V2 aim={};
                for(auto&h:g.crowd[0])if(h.hostile&&h.health.fallen<=0&&g.dist(h.p.xy)<nearest){
                    nearest=g.dist(h.p.xy);aim=h.p.xy-g.pos.xy;
                }
                if(nearest<7)g.camYaw=angle(aim);
                g.keys(K::W,nearest>1.12&&nearest<7);g.keys(K::Action,nearest<1.49);
                g.tick(1.f/30);g.sounds.clear();
                if(f==15||f==49||f==85)shot("fight"+std::to_string(f));
            }
            g.keys(K::W,false);g.keys(K::Action,false);
            assertOn(g,g.stage==Deliver&&!g.duel,"combat victory");shot("won");
            g.tap(K::F);assertOn(g,g.mode==(horseback?Horse:Cart)&&g.loaves==12,"remount same ride with twelve loaves after combat");
        }
        if(g.page==Developing){
            for(int i=0;i<3;i++){
                clock(g,5,[&]{return g.printValue()>(g.printRange().x+.04);});shot("bath"+std::to_string(i));
                g.tap(K::E);
            }
            say(g);
        }
        assertOn(g,g.stage!=last||g.mode!=previous,"stage stalled "+std::to_string(last));
        if(g.stage==Finished){shot("end");break;}
    }
    assertOn(g,g.stage==Finished&&g.page==Credits&&g.truth==reveal&&g.signature&&g.lampLit&&g.printSeen,"end missing");
    assertOn(g,hadFight==combat,"wrong event branch");
    assertOn(g,g.countImprints()==0&&g.souvenir<0,"main ending without optional collection");
    g.accept();g.save();assertOn(g,g.resume()&&g.stage==Finished&&g.truth==reveal&&g.registry==(route==2)&&g.assistedVia==(route==2&&!horseback?-1:route),"save/resume");
    fprintf(stderr,"PASS story route=%d mount=%s fight=%d ending=%s time %.2f inscription=%s negatives=%d\n",route+1,horseback?"horse":"cart",combat,reveal?"reveal":"silence",g.seconds,g.registry?"registry":"personal",g.countImprints());
    return 0;
}
inline int play(NSString*dir,Renderer*render=nullptr){
    Game g;g.configure(dir);
    if(render)for(int i=0;i<2;i++){render->load(i);g.link(render->world[i]);}
    for(bool onHorse:{false,true})for(bool duel:{false,true})for(int i=0;i<3;i++){
        bool reveal=(i!=2)^onHorse^duel;
        story(g,i,duel,reveal,{},onHorse);
    }
    return 0;
}
}
