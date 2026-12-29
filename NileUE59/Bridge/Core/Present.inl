    using Room=Map::Room;
    const Room* inside()const{
        if(pos.z>5.1||aboard()||flying)return nullptr;
        for(const auto&r:map.rooms[era]){
            V2 p=pos.xy-r.door;float y=p.y*r.facing;
            if(p.x>r.xMin&&p.x<r.xMax&&y>-.275f&&y<r.depth+.028f)return &r;
        }
        return nullptr;
    }
    // The eye can cross a lintel before the player crosses the threshold.
    // Restrict only high on-foot cameras, leaving photo jobs and vehicles alone.
    V3 clearRoomCeiling(V3 eye)const{
        if(flying||aboard()||swim)return eye;
        for(const auto &r:map.rooms[era]){
            V2 d=eye.xy-r.door;
            float y=d.y*r.facing;
            if(d.x<r.xMin||d.x>r.xMax||y<-.92f||y>r.depth||eye.z<=r.z+2.01f||pos.z>r.z+1.1f)continue;
            // Fade in on the approach. Low fringe, then the central fan hub.
            float cap=2.01f+.08f*ease((y-.82f)/.56f);
            eye.z=std::min(eye.z,r.z+cap+1.9f*ease((-y-.35f)/.57f));
        }
        return eye;
    }
    // The dyer's hanging fabric and canopy extend past the posts in the
    // walkable grid. Resolve their transform once, independently of mesh IDs.
    int dyerObject=-2;
    const Mat* nearbyDyer(){
        if(era||flying||swim||aboard()||!worlds[0])return nullptr;
        auto&w=*worlds[0];
        if(dyerObject==-2){
            dyerObject=-1;
            for(int id:w.fixed)if(w.objects[id].name=="染匠的棚子"){dyerObject=id;break;}
        }
        if(dyerObject<0)return nullptr;
        const auto&m=w.objects[dyerObject].matrix;
        return dist(origin(m).xy)<9.f?&m:nullptr;
    }
    // A bollard is solid to pedestrians. The third-person boom can pass
    // above its measured top. Only the audited cells and only high rays get
    // this exception. Keep the movement and navigation queries unchanged.
    bool cameraOverLowPosts=true;
    bool cameraWall(V3 p)const{
        if(!map.solid(era,p.xy))return false;
        if(era || p.z<=2.8f || p.y< -231.4f || p.y> -219.f || aboard() ||
           !cameraOverLowPosts)return true;
        const Grid& quay=map.town[0];
        if(quay.w!=1536||quay.h!=1152||quay.step!=.15625f||
           quay.pos.x!=205.f||quay.pos.y!=-328.f||!quay.covers(p.xy))return true;
        static constexpr int posts[]={
#include "QuayCells.inl"
        };
        return !std::binary_search(std::begin(posts),std::end(posts),quay.index(p.xy));
    }
    Camera portraitCamera(){
        const float height=std::array<float,4>{1.452f,1.381f,1.50f,1.409f}[hero];
        V3 at=pos+up(height);
        V2 axis=dir(yaw+orbit);
        float reach=1.73f;
        // Keep the camera on the player's side of walls and parked vehicles.
        // The subject stays centred as we open the lens in a narrow room.
        for(float r=.48f;r<=1.87f;r+=.067f){
            V2 p=pos.xy+axis*r;
            if(cameraWall(vec(p,at.z+orbitHeight*r))||parked(p,.03f)){reach=std::max(.59f,r-.145f);break;}
        }
        V3 eye=at+vec(axis*reach,orbitHeight*reach);
        float zoom=2.f*atanf(tanf(orbitFov*PI/360.f)*1.73f/reach)*180.f/PI;
        return Camera::look(eye,at,std::min(zoom,94.f));
    }
    Camera camera(float dt){
        if(portraitMode&&active())return portraitCamera();
        if(page==Title||(page==Options&&returnPage==Title)||(page==Help&&returnPage==Title))
            return Camera::look(V3{405,-255,68},V3{-480,80,47},61);
        auto room=inside();
        float hp=pos.z+(swim?1.55f:.95f);
        if(const auto *h=merchant()){
            auto r=address(*h);
            V2 d=dir(h->baseYaw);
            V2 start=r->indoors?d:unit(pos.xy-h->p.xy);
            float crop=h->model==8&&!era?1.124f:1.196f;
            if(r->indoors){
                auto &w=*worlds[era];
                if(auto i=w.symbols.find("shop_"+r->key);i!=w.symbols.end())
                    crop=w.models[w.objects[i->second].mesh].hi.z-.516f;
            }
            V3 aim=h->p+up(crop*h->size);
            V3 eye=h->p+vec(start*(r->indoors?2.19f:1.902f),1.44f);
            if(room)eye.x=clampf(eye.x,room->door.x-.75f,room->door.x+.75f);
            return Camera::look(eye,aim,58.f);
        }
        if(page==Dialogue&&speaker!=Citizen&&speaker!=Layla&&speaker!=Boatman&&speaker!=Raider&&speaker!=Driver&&speaker!=Vendor){
            auto*h=findRole(speaker);
            if(h&&dist(h->p.xy)<4.9f){
                V2 faceDir=unit(h->p.xy-pos.xy);
                V3 aim=h->p+up(1.386f*h->size);
                V3 eye=pos+up(1.525)+vec(ortho(faceDir)*.364f)+vec(faceDir*.27f);
                if(room&&fabsf(eye.x-room->door.x)>1.09)eye.x=room->door.x;
                return Camera::look(eye,aim-up(.083f),55);
            }
        }
        float jolt=shake*.096f*sinf(t*113.1f);
        float y=camYaw+jolt;float tilt=pitch+jolt;
        V3 aim=axis(y,tilt),right=vec(-ortho(dir(y)));
        const Mat*stall=nearbyDyer();
        auto local=[&](V3 p){
            V3 d=p-origin(*stall);
            return V3{simd_dot(d,stall->columns[0].xyz),simd_dot(d,stall->columns[1].xyz),d.z};
        };
        auto fabric=[&](V3 p){
            V3 q=local(p);
            return fabsf(q.x)<1.98f&&q.y<1.18f&&q.z<2.96f&&
                ((q.y>.62f&&q.z>.60f)||(q.y>-1.21f&&q.z>1.98f));
        };
        auto clearEye=[&](V3 eye){
            if(!stall)return eye;
            V3 q=local(eye);
            if(fabsf(q.x)>1.98f||q.y<.44f||q.y>1.28f||q.z<.6f||q.z>2.94f)return eye;
            V3 normal=stall->columns[1].xyz;
            float facing=simd_dot(normal,aim);
            bool river=fabsf(facing)>.22f?facing>0:q.y>.90f;
            return eye+normal*((river?1.28f:.44f)-q.y);
        };
        if(first&&life.fallen<=0){
            float z=mode==Cab?1.231:mode==Bike?1.449:mode==Cart?2.24:mode==Horse?2.267:mode==Boat?1.19:1.621;
            if(!aboard()&&!swim)z+=std::array<float,4>{0.f,-.071f,.048f,-.053f}[hero];
            float bob=(aboard()||flying||jump>0?0:sinf(stepCycle*Tau*2)*.023f*clampf(playSpeed/3));
            V3 eye=pos+up(z+bob)+vec(dir(yaw)*(mode==Cab?-.201f:mode==Cart?.19f:mode==Bike?-.13f:.117f));
            if(mode==Cab)eye+=vec(ortho(dir(yaw))*.382f);
            if((mode==Cab||mode==Bike)&&cityCars.count(cityActive())){
                auto&vehicle=cityCars.at(cityActive());
                V3 anchor=mode==Cab?V3{-.201f,.382f,1.231f}+vehicle.seat-V3{-.519f,.032f,-.012f}:
                                    V3{-.13f,0,1.449f}+vehicle.seat;
                if(vehicle.cycle){
                    const auto&bike=cityMount(cityActive());
                    anchor=point(Rx(-bike.turn*ease(fabsf(bike.speed)/6.9f)*.187f),V3{.058f,0,1.701f});
                }
                eye=point(place(pos,yaw),anchor*vehicle.scale);
            }
            if(mode==Boat)eye+=up(.033f*sinf(t*1.9f));
            if(onShip())eye=point(place(pos,yaw),helm(vessel)+V3{.17f,0,1.62f});
            if(mode==Cab&&cityActive()==84){
                // Keep the driving direction unchanged. A slightly lower,
                // recessed eye includes the centre mirror and instrument hood.
                eye-=vec(dir(yaw)*.135f,.027f);
                return {clearRoomCeiling(clearEye(eye)),unit(aim-up(.064f)),95.f};
            }
            return {clearRoomCeiling(clearEye(eye)),aim,mode==Cab?88.f:82.f};
        }
        float reach=mode==Cart?8.21:mode==Horse?6.25:mode==Cab?6.75:mode==Bike?5.78:mode==Boat?6.6:4.26;
        float lift=mode==Cart?1.87:mode==Horse?1.78:mode==Cab?1.12:mode==Boat?.99:mode==Bike?1.29:swim?1.45f:1.14;
        if(mode==Cab&&cityCars.count(cityActive())&&cityCars.at(cityActive()).bus){reach=7.8f;lift=1.84f;}
        if(onShip()){reach=std::max(8.2f,fleet[vessel].length*2.47f);lift=fleet[vessel].deck+std::max(1.23f,fleet[vessel].length*.29f);}
        if(flying)reach=5.71f;
        float down=life.fallen>0?ease(life.lean/1.5f):0;
        if(life.fallen>0){lift=.86f-.42f*down;reach=4.44f;aim=axis(y,-.51f);}
        reach*=zoom;float off=aboard()?0:duel?.754f:.367f;
        V3 pivot=pos+up(lift);
        if(life.fallen>0){off*=1-down;pivot-=vec(dir(life.fallYaw)*(.76f*down));}
        if(mode==Cart)pivot+=vec(dir(yaw)*1.32f);
        if(mode==Boat)pivot+=up(.019f*sinf(t*1.86));
        if(room){reach=std::min(2.07f,reach);off=.135f;pivot.z=room->z+1.369;}
        pivot+=right*off;
        float limit=reach;
        // The shoulder can graze a post while the avatar is behind the cloth.
        // The roadside wheel sign clears the walk grid but intersects
        // the shoulder camera while approaching the chariot from the east.
        auto drape=[&](V3 p){
            if(!era&&!flying&&!swim&&fabsf(p.x-254.452f)<.40f&&
               fabsf(p.y+240.187f)<1.11f&&p.z>3.11f&&p.z<5.68f)return true;
            return stall&&(fabric(p)||fabric(p-right*off));
        };
        if(drape(pivot))limit=.21f;
        else if(!flying){
            for(float s=.19f;s<=reach;s+=.118f){
                V3 p=pivot-aim*s;
                if(drape(p)||p.z<height(p.xy)+.18f||(cameraWall(p)&&p.z<height(p.xy)+5.37f&&(!swim&&mode!=Boat))){limit=std::max(.21f,s-.131f);break;}
            }
        }
        if(cut||camSpring<.15)camSpring=limit;
        camSpring=std::min(limit,approach(camSpring,limit,dt*6.5f));
        V3 eye=pivot-aim*camSpring;
        eye.z=std::max(eye.z,swim&&dive>.4f?-1.63f:.083f);
        if(swim&&dive>.4){eye=pos+up(1.576f);aim=axis(y,tilt);}
        if(room)eye.z=std::min(eye.z,room->z+2.26f);
        if(camSpring<1.34f&&!aboard()&&!swim&&life.fallen<=0){
            eye=pos+up(1.594f);
            aim=axis(y,clampf(tilt+.121f,-.82f,.81f));
            eye=clearEye(eye);
            // The shop's OPEN sign is at eye height just outside the left jamb.
            // Ease the forced close-up toward the opening, leaving manual POV alone.
            if(era==1&&!flying&&aim.y<-.60f){
                for(const auto &r:map.rooms[era])if(r.key=="diner"){
                    float d=eye.y-r.door.y-.057f;
                    float dx=eye.x-r.door.x-.5f*(r.xMax+1.004f);
                    float dz=eye.z-r.z-1.571f;
                    float shift=ease((.90f-d)/.36f)*ease((d-.04f)/.16f)*ease((.89f-fabsf(dx))/.34f)*
                                ease((.45f-fabsf(dz))/.22f)*ease((-aim.y-.60f)/.28f);
                    float target=r.door.x+.5f*r.width-.22f;
                    if(shift>0.f&&eye.x>target){
                        float x=lerp(eye.x,target,shift);
                        bool clear=true;
                        for(float q=x;q<=eye.x;q+=.06f)if(map.solid(era,V2{q,eye.y})){clear=false;break;}
                        if(clear)eye.x=x;
                    }
                    break;
                }
            }
        }
        (void)hp;
        return {clearRoomCeiling(eye),aim,room?79.f:aboard()?73.f+clampf(playSpeed/26)*5.f:duel?76.f:70.f};
    }
    static float motionPhase(float cycle,int count){return (cycle-floorf(cycle))*std::max(1,count);}
    Mat bodyOrientation(V3 p,float y,const Wound&b,int model=10,float size=1.f,int look=0)const{
        float offset=0.f;
        if(b.fallen>0&&model>=0&&model<=10){
            bool rise=b.fallen<.59f;
            float t=clampf(rise?b.fallen/.59f:b.lean/1.5f)*Contact::steps;
            int k=std::min(int(t),Contact::steps-1);
            auto curve=Contact::support(era,model,hero,look,rise);
            offset=lerp(curve[k],curve[k+1],t-k)*(.001f*size);
        }
        return place(p+up(offset+b.floatZ),b.fallen>0&&b.fallAligned?b.fallYaw:y)*Ry(-b.lean);
    }
    struct ShapeMix{int from=-1,to=-1;float blend=0;};
    static float flinch(const Wound&b){return ease((.29f-b.hit)/.085f)*ease(b.hit/.205f);}
    ShapeMix poseCombat(const Wound&b,bool guard,bool fighting,float dtPunch)const{
        if(b.fallen>0){
            if(b.fallen<.59f){float v=1-b.fallen/.59f;return v<.6f?ShapeMix{Fall,Recover,ease(v/.6)}:ShapeMix{Recover,Rest,ease((v-.6f)/.4f)};}
            return {Rest,Fall,ease(b.lean/.94f)};
        }
        if(b.guardFlash>0)return {Guard,Block,1.f};
        if(b.hit>0)return {fighting?Guard:Rest,Hit,flinch(b)};
        if(dtPunch>0){
            float w=dtPunch>Wound::peak?ease((b.duration-dtPunch)/(b.duration-Wound::peak)):ease(dtPunch/(Wound::peak-.032f));
            return {Guard,Jab+b.hand%3,w};
        }
        if(guard)return {Guard,Block,1.f};
        if(fighting)return {Rest,Guard,1};
        return {};
    }
#include "Glance.inl"
    void drawHuman(Frame&f,const Human&h){
        int startAt=(int)f.items.size();
        World&w=*f.world;
        auto&g=w.groups[h.model];const auto&b=h.health;
        bool moving=h.speed>.02f;
        bool seller=h.role!=Citizen&&!h.hostile&&h.role!=Raider;
        float tempo=h.role==Keeper?.49f:h.role==Vendor?.56f:.515f;
        float actTime=t*(tempo+.057f*sinf(h.phase*1.61f))+h.phase*9.f;
        float shift=.0037f*sinf(3.15f*actTime);
        bool farewell=h.role==Lenna&&((stage==Family&&mode!=Boat)||stage>Family)&&stage<Finished;
        Mat m=bodyOrientation(h.p,farewell?.36f:h.yaw,b,h.model,h.size,h.look);
        if(b.hit>0&&b.fallen<=0)m=m*Ry(-.13f*flinch(b));
        bool daily=b.fallen<=0&&b.hit<=0&&!h.hostile&&h.role!=Raider;
        if(daily)m=m*scale3(V3{1,1,1+shift*h.restMix});
        else if(b.fallen<=0)m=m*scale3(V3{1,1,1+shift*h.restMix})*Rx(.012f*h.restMix*sinf(actTime*2));
        m=m*R(PI/2)*S(h.size);
        auto combatPose=poseCombat(b,false,h.hostile,b.punch);
        if(auto station=address(h);station&&station->indoors){
            if(auto it=w.symbols.find("shop_"+station->key);it!=w.symbols.end()){
                const int j=it->second;
                const auto& body=w.models[w.objects[j].mesh];
                if(daily)m.columns[3].z-=clampf(body.lo.z,-.04f,.01f)*h.size;
                float phase=motionPhase(.33f*actTime+.17f,body.steps);
                const float hello=reception(h,true);
                // The first extra key is a greeting in the local trade rig.
                f.object(j,m,(h.id+1300)*4096+j,phase);
                auto &inst=f.items.back().inst;
                if(hello>0){
                    inst.pose.z=uint32_t(w.cast.at(j).begin-body.begin);
                    inst.values.w=hello;inst.pose.w=1u+uint32_t(hello*65534.f+.5f);inst.lastPose=inst.pose;
                }
                inst.face.y=mouth(h);
                humanGlance(f,startAt,h);
                if(dist(h.p.xy)<9.35f)f.shadow(h.p,h.size*.283f);
                return;
            }
        }
        if(h.look&&h.model>=0&&h.model<10){
            float seed=h.id*6.9773f+h.model*2.15f;
            float breadth=1.f+.081f*sinf(seed);
            m=m*scale3(V3{breadth,b.fallen>0?1.f:pedestrianDepth(h),1.f});
        }
        const auto& parts=h.look?w.wardrobes.at(h.model).at(h.look):g.parts;
        if(daily&&era){
            // The modern shoes have different sole depths. Lift the complete
            // outfit as one piece, never the navigation or collision point.
            float sole=0;
            for(int j:parts)sole=std::min(sole,w.models[w.objects[j].mesh].lo.z);
            m.columns[3].z-=std::max(-.04f,sole)*h.size;
        }
        for(int j:parts){
            auto&o=w.objects[j];auto&mesh=w.models[o.mesh];
            if(seller&&(has(o.name,"grocery bag")||(h.role==Hapu&&has(o.name,"bread offered"))))continue;
            if(!era&&h.model==8&&(h.role==Taya||h.role==Lenna||h.role==Weaver)&&has(o.name,"hair, band and load"))continue;
            float phase=motionPhase(h.cycle,mesh.steps);
            if(!moving&&mesh.idle<0)phase=motionPhase(.177f*actTime+.207f,mesh.steps);
            Mat obj=m*o.matrix;
            int key=(h.id+1300)*4096+j;
            if(h.role==Lenna)f.person(j,obj,key,0,Small,Small,1);
            else if(combatPose.to>=0&&w.cast.count(j))f.person(j,obj,key,phase,combatPose.from,combatPose.to,combatPose.blend,!moving,moving&&b.fallen<=0);
            else if(seller&&mesh.idle>=0&&(h.model==(era?4:9)||h.role==Layla)){
                float weight=.09f+.07f*sinf(actTime*2.46f);
                f.person(j,obj,key,0,Rest,Greet,clampf(weight+reception(h,true)));
            }else if(h.moving&&mesh.idle>=0){
                f.walk(j,obj,key,phase,h.restMix);
                if(h.pivot>0)pivotFeet(f.items.back().inst,h);
            }else{
                f.object(j,obj,key,phase,!moving);
            }
            auto &face=f.items.back().inst;
            if(face.expression.w){
                if(b.fallen>0)face.face.x=1.f;
                face.face.y=mouth(h);
            }
        }
        if(!era&&seller&&dist(h.p.xy)<120){
            auto attach=[&](const string &item,const string &bone){
                float frame=motionPhase(.177f*actTime+.207f,20);
                auto k=w.symbols.at(item);
                f.object(k,m*w.socket(bone,frame),(h.id+1300)*4096+k);
            };
            if(h.role==Lenna)attach("tie","child");
            if(h.role==Lenna&&(stage<=LightLamp||farewell))attach("littleNote","childPalm");
            if(h.role==Taya){attach("baker","seller");attach("flatbread","hand");}
            if(h.role==Weaver){attach("veil","seller");attach("spindle","hand");}
            if(h.role==Scribe)attach("record","roll");
            if(h.role==Hapu)attach("vase","pot");
            if(h.role==Foreman)attach("chief","tally");
        }
        humanGlance(f,startAt,h);
        if(dist(h.p.xy)<8.15f)f.shadow(h.p,h.size*(b.fallen>0?.77f:.279f));
    }
    void drawHero(Frame&f){
        auto&w=*f.world;
        if(aboard())return;
        int startAt=(int)f.items.size();
        auto act=poseCombat(life,blocking,combat>0&&playSpeed<.67,attack);
        float phase=fmodf(t*.82f,5.99f);
        if(playSpeed>.1)phase=(sprint?30:6)+fmodf(stepCycle,1)*23.000f;
        if(jump>0)phase=54+clampf(airTime/.603f)*12.f;
        if(flying)phase=67+fmodf(t*6.f,7.f);
        if(swim)phase=75+fmodf(t*9.7f,17.f);
        if(page==Dialogue&&speaker!=Citizen)phase=84+fmodf(t*2,8.f);
        Mat m=bodyOrientation(pos,yaw,life);
        if(swim)m=m*T(up(.28))*Ry(.33f);
        bool hide=!portraitMode&&(first||camSpring<1.341f||(swim&&dive>.4f))&&life.fallen<=0;
        if(page==Dialogue&&speaker!=Citizen&&speaker!=Layla&&speaker!=Boatman)hide=true;
        for(int k:w.lead(hero)){
            auto&obj=w.objects[k];
            f.person(k,m*obj.matrix,991*4096+k,phase,act.from,act.to,act.blend,false,playSpeed>.16f&&life.fallen<=0&&!swim&&!flying&&jump<=0);
            auto &job=f.items.back();
            if(wardrobe&&(has(obj.role,"可选旅人")||has(obj.name,"pleated flax")||has(obj.name,"apron")||has(obj.name,"jeans and shirt")))job.inst.values.w=-2.f;
            if(hide)job.visible=false;
            if(hide&&flying)job.casts=false;
        }
        if(wardrobe&&!hide&&!era&&!swim&&act.to<0)f.object(w.symbols.at("shawl"),m*w.socket("collar",phase));
        if(!hide)leadGlance(f,startAt);
    }
    void crew(Frame&f,Mat frame,const vector<int>&parts,float keyFrame){
        const auto& a=f.world->protagonists.at(hero);
        const auto& alt=first?(mode==Bike?a.bikePOV:mode==Cab?a.carPOV:a.boatPOV):(mode==Bike?a.bike:mode==Cab?a.car:a.boat);
        if(!alt.empty()){
            for(int j:alt){
                f.object(j,frame*f.world->objects[j].matrix,0,keyFrame);
                if(wardrobe)f.items.back().inst.values.w=-2.f;
            }
            return;
        }
        auto&w=*f.world;
        for(int j:parts){
            auto&o=w.objects[j];bool cockpit=has(o.name,"cockpit");
            if(!first&&cockpit)continue;
            bool head=has(o.name,"short01")||has(o.name,"eyelash")||has(o.name,"eyebrow")||has(o.name,"helmet")||has(o.name,"high-poly");
            if(first&&!cockpit&&(head||has(o.name,"figure")))continue;
            f.object(j,frame*o.matrix,0,keyFrame);
        }
    }
    void drawRoadVehicle(Frame&f,Mode which){
        auto &w=*f.world;auto &r=mounts[which];
        auto &track=map.roads[r.path];bool riding=mode==which;bool twin=which==Cart;
        int key=twin?1001:1002;
        // Pitch the team about the axle towards the deck under the yoke.
        // A lone mount straddles the sample instead of towing from behind it.
        float front=twin?2.65f:1.04f;
        V3 lead=track.lane(r.s+front*r.sign,r.lane);
        if(lead.x<235.f)lead.z+=clampf(height(lead.xy)-lead.z,-.11f,.11f);
        V3 groundDir=unit(lead-(twin?r.p:track.lane(r.s-.91f*r.sign,r.lane)));
        float grade=asinf(clampf(groundDir.z,-.32,.32));
        V2 axle=ortho(dir(r.yaw))*.91f;
        float bank=r.p.x<235.f?clampf((height(r.p.xy+axle)-height(r.p.xy-axle))/1.82f,-.064f,.064f):0;
        Mat frame=place(r.p+up(.002f),r.yaw)*Ry(-grade)*Rx(bank);
        bool split=w.symbols.count("wheelL")&&w.symbols.count("wheelR");
        if(twin){
            f.object(w.symbols.at("cart"),frame);
            Mat hub=frame*T(up(.46f));
            if(split){
                f.object(w.symbols.at("wheelL"),hub*Ry((r.meters-r.roll)/.46f));
                f.object(w.symbols.at("wheelR"),hub*Ry((r.meters+r.roll)/.46f));
            }else f.object(w.symbols.at("wheels"),hub*Ry(r.meters/.46f));
        }
        string reins=twin?"harnessed":"mounted";
        int horse=w.symbols.at(riding&&w.symbols.count(reins)?reins:twin?"team":"horse");
        // The first and last pose of each clip match exactly. Use travelled distance
        // to drive hoof contact and crossfade at a change of gait.
        bool herd=w.models[w.objects[horse].mesh].steps==103;
        // Legacy layers have paired wheels and the older 7.60 m stride.
        float stride=split?9.20f:7.60f;
        float slow=fmodf(r.meters/1.8046f,1.f),fast=fmodf(r.meters/stride,1.f);
        float parked=fmodf(t*.157f+(twin?.6331f:.031f),1.f);
        float idle=58+parked*44,walk=slow*24,gallop=25+fast*32;
        float gaitSpeed=riding?std::max(r.speed,r.stroke):r.speed;
        float still=1-ease(gaitSpeed/2.35f),canter=ease((gaitSpeed-3.4f)/4.6f);
        float phase=gaitSpeed<=0?idle:canter>0?gallop:walk;
        if(!herd)phase=r.speed<.14?30:r.speed<5.f?fmodf(r.meters/2.84f,1.f)*12.97f:14+fmodf(r.meters/6.09f,1.f)*14.99f;
        Mat animal=twin?frame:frame*T(V3{-2.55,-.552,0});
        f.object(horse,animal,0,phase);
        if(herd&&gaitSpeed>0&&(still>0||(canter>0&&canter<1))){
            auto& it=f.items.back();auto& a=it.inst;auto& b=w.models[it.mesh];
            int extra=std::lround(still>0?idle:walk);
            a.pose.z=uint32_t(b.pose+extra*b.count-b.begin);a.values.w=still>0?still:1-canter;
            a.pose.w=1u+uint32_t(a.values.w*65534.f+.5f);a.lastPose=a.pose;
        }
        if(dist(r.p.xy)<16.3){
            // Mirror the stance windows in gaits.py. No fixed dark spot
            // follows a hoof in the suspended part of a gallop.
            for(int h=0;h<(twin?2:1);h++)for(int leg:{-1,1})for(int fore:{0,1}){
                bool run=canter>.5f;
                float base=twin?(h?-.588f:.588f):.552f;
                float y=base+leg*(fore?.174f:.194f);
                float x=fore?3.206f+.060f*leg:2.058f-.111f*leg;
                if(split&&still<.5f){
                    int offset=twin?(run?(h?-4:2):(h?-3:1)):0;
                    int beat=run?11*fore+4*((h?-leg:leg)>0):6*fore+12*(leg>0);
                    float steps=run?32.f:24.f;
                    float u=fmodf(2.f+(run?fast:slow)+(offset-beat)/steps,1.f);
                    float stance=(run?4.f:13.f)/steps;
                    if(u>stance)continue;
                    x=(fore?3.169f:2.121f)+(.5f*stance-u)*(run?stride:1.8046f);
                }
                f.shadow(point(animal,V3{x,y,.012f}),.158f);
            }
            if(twin){f.shadow(point(frame,V3{0,-.91,0}),.23);f.shadow(point(frame,V3{0,.91,0}),.23);}
        }
        float bob=still*.005f*sinf(parked*Tau*2.f+.41f)+(1-still)*((1-canter)*.013f*cosf(slow*Tau*2.f+.014f)+canter*.046f*cosf(fast*Tau-.086f));
        float lean=still*.007f*sinf(parked*Tau-.338f)+(1-still)*((1-canter)*.017f*sinf(slow*Tau+.218f)+canter*.009f*sinf(fast*Tau+.531f));
        if(riding){
            Mat player=frame*T(twin?V3{.074f,0,.618f}:V3{.005f,lean,.616f+bob})*Rx(twin?0.f:lean*.56f);
            for(int a:w.lead(hero)){
                if(twin)f.object(a,player*w.objects[a].matrix,key*4096+a,95.49f+.48f*sinf(t*2.98f));
                else f.person(a,player*w.objects[a].matrix,key*4096+a,95,Ride,Ride,1);
                if(wardrobe&&has(w.objects[a].role,"可选旅人"))f.items.back().inst.values.w=-2.f;
                if(first)f.items.back().visible=false;
            }
            if(twin&&loaves>0)f.object(w.symbols.at("loaves"),frame*T(V3{.224,-.473,.686})*S(.93f));
            if(twin&&wardrobe&&!first)f.object(w.symbols.at("shawl"),player*w.socket("collar",95.49f+.48f*sinf(t*2.98f)));
        }
    }
#include "CityDisplay.inl"
    void drawRiver(Frame&f){
        auto&w=*f.world;
        launchFleet();
        if(mode==Boat){
            const auto& pilot=ride();
            float sternDistance=onShip()? .394f*fleet[vessel].length:1.84f;
            float halfWidth=onShip()? clampf(.098f*fleet[vessel].length,.64f,2.24f):.464f;
            V2 behind=dir(pilot.yaw)*copysignf(sternDistance,pilot.speed);
            f.stern={pilot.p.xy-behind,fabsf(pilot.speed),halfWidth,onShip()?vessel:37};
        }
        for(int i=10;flotilla&&i<=43;i++){
            if(i==37)continue;
            auto&v=fleet[i];auto&r=ship(i);
            V3 center=r.p;if(simd_distance(center,f.cam.eye)>790&&!flying)continue;
            float swaying=i*.833f+t*.833f;
            Mat base=place(r.p,r.yaw)*T(up(.027f*sinf(swaying)))*Rx(.013f*sinf(swaying*.61f)-r.turn*.016f)*Ry(.006f*cosf(swaying*.897f));
            Mat m=base*v.local;
            if(v.cargo>=0)f.object(v.cargo,m);
            else f.group(i,m);
            if(dist(center.xy)<38){
                V2 h=dir(r.yaw)*(.097f*v.length);
                f.hulls.push_back(V4{center.x,center.y,h.x,h.y});
            }
            if(i==36&&(stage<HandOver||stage>=Finished)&&dist(center.xy)<126)
                f.group(7,m*T(V3{.021f,.009f,.375f})*R(.12f),motionPhase(t*.092f,20),false,1106);
            if(i<36)for(int crewID=51;crewID<=62;crewID++){
                auto &c=w.groups[crewID];if(c.vessel!=i)continue;
                Mat actor=m*simd_inverse(w.groups[i].matrix)*c.matrix;
                f.group(crewID,actor,motionPhase((t+crewID)*.113f,20));
            }
            if(mode==Boat&&i==vessel){
                Mat pilot=base*T(helm(i));
                for(int k:w.lead(hero)){
                    f.person(k,pilot*w.objects[k].matrix,991*4096+k,fmodf(t*.85f,5.99f),Rest,Rest,1);
                    if(first)f.items.back().visible=false;
                }
            }
        }
        if(stage>=HandOver&&stage<Finished){
            if(stage<FinalBoat||(stage==FinalBoat&&mode!=Boat))f.group(7,place(vec(Jetty+V2{.32,1.35},1.624),-.17),motionPhase(t*.184f,20),false,1107);
            else if((stage==Family&&mode!=Boat)||stage>Family){
                Mat father=place(V3{355.04,-247.76,1.801},-2.11);
                float frame=motionPhase(t*.113f,20);
                f.group(7,father,frame,false,1107);
                f.object(w.symbols.at("braid"),father*w.socket("palm7",frame));
            }
        }
        auto&r=mounts[Boat];
        float phi=r.stroke*Tau;
        Mat hull=place(r.p+up(.025f*sinf(t*1.94f)),r.yaw)*Rx(.016f*sinf(t*.97f)-r.turn*.021f)*Ry(.016f*cosf(phi));
        for(int j:w.groups[37].parts){
            auto&o=w.objects[j];Mat m=o.matrix;
            if(has(o.name,"oar")){
                int side=has(o.name,"left")?1:0;
                if(mode==Boat&&!onShip()){
                    float phase=motionPhase(r.stroke,16);int u=int(phase);
                    V3 grip=w.grips[u][side]+(w.grips[(u+1)%16][side]-w.grips[u][side])*(phase-u);
                    V3 handle=V3{.58f,side?-.158f:.158f,.066f};
                    V3 aim=unit(grip-origin(m));
                    V3 from=unit(handle);
                    float bend=acosf(clampf(simd_dot(from,aim),-1.f,1.f));
                    auto turn=rotateAround(unit(simd_cross(from,aim)),bend);
                    m=T(origin(m))*turn;
                    // Use the actual world-space oar transform, including
                    // boat roll, pitch and the animated hand grip.
                    Mat oar=hull*m;
                    V3 tip=point(oar,V3{-1.491f,side?.396f:-.393f,-.165f});
                    V3 pivot=origin(oar);
                    float along=clampf(pivot.z/std::max(.01f,pivot.z-tip.z));
                    V3 hit=pivot+(tip-pivot)*along;
                    f.stern.blade[side]={hit.x,hit.y,-tip.z};
                    f.stern.rowing=true;
                }
            }
            f.object(j,hull*m);
        }
        if(dist(r.p.xy)<60)f.hulls.insert(f.hulls.begin(),V4{r.p.x,r.p.y,cosf(r.yaw)*.307f,sinf(r.yaw)*.307f});
        if(mode==Boat&&!onShip()){
            crew(f,hull,w.boatman,motionPhase(r.stroke,16));
            if(stage==Reflections||stage==Family)
                f.group(7,hull*T(V3{1.19,0,.273})*R(-PI/2)*S(.97),motionPhase(t*.144f,20),false,1107);
        }
    }
    void props(Frame&f){
        auto &w=*f.world;
        if(stage==HelpCart){
            auto&tr=map.roads[path];float s=stopS(0,path);
            auto p=tr.lane(s,path==1?2.52f:1.15f);
            if(path==1)f.object(w.symbols.at("capstan"),place(p,angle(tr.heading(s))));
            else if(path==2)f.object(w.symbols.at("sandpost"),place(p,angle(tr.heading(s))+.16f));
            else f.object(w.symbols.at("wagon"),place(p,angle(tr.heading(s))+.12f)*Rx(-.131f));
            f.group(path==1?7:path==2?5:9,place(tr.lane(s-1.79f,path==1?1.71f:.2f),angle(-tr.heading(s))+PI*.5f),motionPhase(t*.127f,20),path==0,1214);
            f.shadow(p,1.48f);
        }
        if(stage==Ambush&&!duel){
            auto&tr=map.roads[path];float s=stopS(1,path);
            for(int i=0;i<2;i++){
                auto p=tr.lane(s+i*1.5f,i?1.57f:-.98f);
                f.group(i?3:9,place(p,angle(-tr.heading(s))+PI*.5f),fmodf(t*2,19),true,1210+i);f.shadow(p,.34);
            }
        }
        if(lampLit||side[Cloth]>=3){
            V3 p={354.21f,-244.84f,2.89f};
            f.object(w.symbols.at("shelf"),T(p));
            f.object(w.symbols.at("lamp"),T(p));
            f.flame(p+up(.192f),4.1f+.389f*sinf(10*t));
        }
        if(stage>=LightLamp&&stage<=HandOver)f.object(w.symbols.at("letter"),place(V3{354.99,-248.47,2.657},.26));
        if(stage>=Stamp)f.object(w.symbols.at("loaves"),T(ground(Plateau+V2{.26,1.87}))*S(1.39));
        if(dist(wreck)<125){
            Mat sunken=place(vec(wreck,-2.18f),-.53f);
            f.object(w.symbols.at("wreck"),sunken);
            if(!sideDone(LostShip)){
                f.object(w.symbols.at("sealedJar"),sunken*Rx(.053f)*S(1.12));
                if(side[LostShip]==1&&swim){
                    f.lights.push_back({vec(vec(wreck,-1.19f),2.88),V4{2.6,1.79,.79,1},V4{0,0,-1,-1},V4{.21,-1,1,0}});
                }
            }
        }
        if(side[Pharaoh]==1)f.object(w.symbols.at("letter"),T(ground(khufu())+up(.12f))*S(3.f));
    }
    void present(Frame&f,float dt){
        // The print stays in the player's hands until it is hung on the back wall.
        f.printed=(stage==Finished);
        f.souvenir=era&&canReplay()?souvenir:-1;
        f.stern={};f.time=t;f.dt=dt;f.timeOfDay=day;f.cut=cut;f.quality=settings.quality;f.dust=storm;f.cam=camera(dt);cut=false;f.fixed();
        if(portraitMode){
            V3 eyeLine=pos+up(std::array<float,4>{1.62f,1.549f,1.668f,1.567f}[hero])+vec(dir(yaw)*.071f);
            f.lensFocus=std::max(.42f,simd_dot(eyeLine-f.cam.eye,f.cam.aim));
            f.lensStop=apertureValue();
        }
        if(!flying&&mode==Foot)f.shadow(pos,life.fallen>0?.73f:.342f);
        if(era)cityFleet(f);
        else{
            drawRoadVehicle(f,Cart);drawRoadVehicle(f,Horse);drawRiver(f);props(f);
        }
        drawHero(f);
        for(auto&h:crowd[era])if(simd_distance(h.p,f.cam.eye)<134.f)drawHuman(f,h);
        if(day==2&&!flying){
            auto p=pos+up(2.42f)-vec(dir(camYaw)*1.69f);
            // Player fill keeps the interior falloff of type 1. It has no visible emitter.
            f.lights.push_back({vec(p,5.64f),V4{.87,.615,.463,1},V4{0,0,-1,-1},V4{.67,-1,4,-1}});
        }
    }
