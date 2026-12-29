    float surface(int e,V2 p)const{return std::max(.005f,map.surface(e,p));}
    bool shorePoint(int e,V2 q)const{return !map.solid(e,q)&&map.surface(e,q)>.25f;}
    V2 nearbyGround(int e,V2 q,float radius=1.5f)const{
        if(shorePoint(e,q))return q;
        for(float r=.15;r<radius;r+=.143f)for(float a=0;a<Tau;a+=.55f){
            V2 u=q+r*dir(a);if(shorePoint(e,u))return u;
        }
        return q;
    }
    Human& insertRole(int e,Role role,int model,V2 q,float heading,float size=1,bool force=false){
        Human h;h.model=model;h.id=300+(int)crowd[e].size();h.role=role;h.phase=h.id*.6136f;
        h.a=h.b=force?q:nearbyGround(e,q,.78);
        h.p=vec(h.a,surface(e,h.a));h.yaw=h.baseYaw=heading;h.size=size;
        crowd[e].push_back(h);return crowd[e].back();
    }
    void initCrowd(int e){
        auto&list=crowd[e];list.clear();
        if(!worlds[e])return;
        auto&w=*worlds[e];
        for(int i=0;i<w.groups.size();++i){
            auto&g=w.groups[i];if(g.mode!="actor"||g.vessel>=0)continue;
            V3 p=origin(g.matrix);
            if(p.z<.42||(!e&&p.x<260&&p.y< -234))continue;
            bool inStore=false;
            for(V2 q:e?vector<V2>{Studio,Gifts,Tailor,V2{385.41,-218.94},V2{392.32,-243.4}}:vector<V2>{Ledger,HouseDoor,Bakery,PotShop,Loom}){
                if(distance(q,p.xy)<3.7)inStore=true;
            }
            if(inStore)continue;
            Human h;h.id=i;h.model=g.actor;h.phase=g.phase;h.cycle=fabsf(g.phase)*26;
            if(h.model<0||h.model>9)continue;
            h.size=clampf(simd_length(g.matrix.columns[0].xyz),.89,1.11);
            h.moving=g.moving&&w.models[w.objects[g.parts.front()].mesh].idle>=0;
            h.yaw=h.baseYaw=headingOf(g.matrix)-PI/2;
            V2 a=p.xy,b=p.xy;
            if(h.moving){
                if(simd_length(g.axis)>1){a=g.axis.xy;b=g.axis.zw;}
                else{
                    a=p.xy-V2{3.7f,0};b=p.xy+V2{4.7f,0};
                    if(g.matrix.columns[1].x>0)std::swap(a,b);
                }
                if(!shorePoint(e,p.xy)){V2 n=nearbyGround(e,p.xy,1.15);if(!shorePoint(e,n))continue;p.xy=n;}
            }
            if(!shorePoint(e,p.xy)&&!h.moving){
                if(p.z<1.5||map.surface(e,p.xy)<.2f)continue;
                auto n=nearbyGround(e,p.xy,.94);if(shorePoint(e,n))p.xy=n;else continue;
            }
            if(!e&&p.x<265&&p.y< -234.2f&&p.y> -241)continue;
            float z=surface(e,p.xy);
            if(z>p.z+.5||p.z>z+.78)continue;
            h.p=vec(p.xy,z);h.a=nearbyGround(e,a,.65);h.b=nearbyGround(e,b,.65);
            if(h.moving)h.yaw=angle(b-a);
            h.role=h.moving?Citizen:Vendor;
            bool overlap=false;for(auto&l:list)if(distance(l.p.xy,h.p.xy)<.69)overlap=true;
            if(!overlap)list.push_back(h);
        }
        if(e){
            insertRole(1,Layla,1,V2{368.85,-217.64},-1.87f,1.02f);
            insertRole(1,Weaver,8,V2{394.1,-217.39},-1.3f,.98);
            insertRole(1,Vendor,3,V2{354.03,-244.67},1.25f);
            insertRole(1,Vendor,2,V2{385.98,-217.67},-1.98f);
            insertRole(1,Vendor,7,V2{392.76,-244.52},2.02f);
        }else{
            insertRole(0,Scribe,3,V2{368.27,-247.97},1.96f,1.027f);
            insertRole(0,Taya,8,V2{383.04,-247.85},1.28f,.995f);
            insertRole(0,Hapu,2,V2{392.94,-247.87},2.02f,.971f);
            insertRole(0,Lenna,8,V2{354.08,-247.51},1.15f,.704f);
            insertRole(0,Weaver,8,V2{362.38,-247.89},1.89f,.987f);
            insertRole(0,Foreman,3,Plateau+V2{-.88f,1.27f},-.83,1.052,true);
            insertRole(0,RaceHost,9,V2{251.89,-241.34},1.44,.999f);
            insertRole(0,Witness,7,khafre()+V2{.84,1.65},-1.25f,.96,true);
            insertRole(0,Vendor,2,arch+V2{.1,1.3},-1.59,.98);
        }
        for(int i=0;i<map.residents[e].size();++i){
            const auto &r=map.residents[e][i];
            if(!shorePoint(e,r.p.xy)||fabsf(r.p.z-surface(e,r.p.xy))>.225f)continue;
            bool occupied=false;
            for(auto&h:list)if(distance(r.p.xy,h.p.xy)<(r.indoors?.789f:1.46f))occupied=true;
            if(!r.indoors&&occupied)continue;
            if(r.passing){
                auto&h=insertRole(e,Citizen,r.model,r.p.xy,r.yaw,r.size,true);
                h.id=1073+i;h.phase=1.339f*i+.837f*e;
                h.a=r.a;h.b=r.b;h.moving=true;
                h.cycle=fabsf(sinf(h.phase))*.86;
                continue;
            }
            if(r.indoors){
                list.erase(std::remove_if(list.begin(),list.end(),[&](auto&h){
                    return h.id<300&&distance(r.p.xy,h.p.xy)<1.31f;
                }),list.end());
            }
            auto&h=insertRole(e,Keeper,r.model,r.p.xy,r.yaw,r.size,true);
            h.place=i;h.id=713+i;
            h.phase=1.64f*i+.51f*e;
        }
        // Prefer a different silhouette and clothing from the nearest person
        // sharing this gait. Keep principal characters recognisable.
        for(int i=0;i<list.size();i++){
            Human&h=list[i];
            if(h.model<0||h.model>=10||h.role==Raider)continue;
            if(h.moving&&h.role==Citizen){
                // Several source actors share phase zero. Start with either
                // foot underneath the hips and stagger departures by actor.
                h.phase=fmodf(h.phase+h.id*2.39996f,Tau);
                h.cycle=passingPhase(e,h.model)+(h.id%2)*.5f;
                h.wait=.48f*(1.f+sinf(h.phase*1.43f));
            }
            bool extra=h.place>=0&&!map.residents[e][h.place].indoors;
            if(!extra&&h.role!=Citizen&&!(h.id<300&&h.role==Vendor))continue;
            float best=-1;
            for(int choice=0;choice<4;choice++){
                float nearest=100;
                for(int k=0;k<i;k++)if(list[k].look==choice&&list[k].model==h.model)
                    nearest=std::min(nearest,distance(list[k].p.xy,h.p.xy));
                float score=nearest*.94f+.711f*sinf(5.833f*h.id+1.822f*choice);
                if(score>best){h.look=choice;best=score;}
            }
        }
    }
    const Map::Resident* address(const Human&h)const{
        return h.place<0?nullptr:&map.residents[era].at(h.place);
    }
    const Human* merchant()const{
        if(page!=Dialogue||speaker!=Keeper)return nullptr;
        for(const auto&h:crowd[era])if(h.id==personSpeaking)return &h;
        return nullptr;
    }
    Human* findRole(Role r){
        for(auto&h:crowd[era])if(h.role==r)return &h;
        return nullptr;
    }
    Human* nearNpc(){
        float best=2.28;Human *ret=nullptr;
        for(auto&h:crowd[era]){
            if(h.role==Citizen||h.role==Raider||h.hostile||h.health.fallen>0)continue;
            float d=dist(h.p.xy);
            if(d>=best||fabsf(pos.z-h.p.z)>=1)continue;
            if(auto place=address(h)){
                auto r=inside();
                if(place->indoors&&(!r||r->key!=place->key))continue;
                if(!place->indoors&&(r||!lineOfReach(pos.xy,h.p.xy)))continue;
            }
            best=d;ret=&h;
        }
        return ret;
    }
    bool clearActor(V2 q,float r)const{
        if(map.solid(era,q))return false;
        for(auto&h:crowd[era])if(h.health.fallen<=0&&distance(q,h.p.xy)<r+.22f&&fabsf(h.p.z-pos.z)<1.9f)return false;
        return !parked(q,r);
    }
    void endDuel(){
        for(auto&h:crowd[era])if(h.role==Raider){
            h.hostile=false;h.health.punch=0;h.fear=4.1f;h.moving=true;
            h.a=h.p.xy;h.b=h.a+dir(h.yaw+PI)*6.f;
        }
        duel=false;activeSide=-1;combat=0;blocking=false;held[K::Action]=false;
        cancelPunch();
    }
    void startDuel(bool secondary,bool fromSave=false){
        if(duel)return;
        std::erase_if(crowd[era],[](const Human&h){return h.role==Raider;});
        if(aboard())dismount(!secondary);
        if(aboard())return; // No safe landing. Keep the rider out of combat.
        cancelPunch();focusTime=0;
        duel=true;combat=4;activeSide=secondary?int(Bandits):-1;banditKills=0;
        V2 ahead=secondary?unit(raidersCamp-pos.xy):map.roads[path].heading(stopS(1,path));
        if(simd_length(ahead)<.5)ahead=dir(camYaw);
        float bank=1.f;
        if(!secondary){
            const auto&v=dist(mounts[Cart].p.xy)<dist(mounts[Horse].p.xy)?mounts[Cart]:mounts[Horse];
            bank=simd_dot(pos.xy-v.p.xy,ortho(ahead))<0?-1.f:1.f;
        }
        yaw=camYaw=angle(ahead)+(secondary?0.f:bank*.485f);pitch=-.315f;lookRest=0;cut=true;
        for(int i=0;i<2;i++){
            // Keep the two fighters on the open side of a stopped vehicle. Do not
            // allow a spawn inside the team, across a wall, or inside the other actor.
            float targetAngle=angle(ahead)+bank*(secondary?(i?-.31f:.52f):(i?.302f:.898f));
            V2 spawn=pos.xy;
            bool placed=false;
            for(float len : {i?3.23f:2.07f,2.71f,1.76f,3.69f}){
                for(int k=0;k<33;k++){
                    float arc=bank*((k&1)?1.f:-1.f)*float((k+1)/2)*.182f;
                    V2 pt=pos.xy+dir(targetAngle+arc)*len;
                    if(map.solid(era,pt)||height(pt)<.14||fabsf(height(pt)-pos.z)>.87f||!clearActor(pt,.68f))continue;
                    if(!lineOfReach(pos.xy,pt,.196f))continue;
                    spawn=pt;placed=true;break;
                }
                if(placed)break;
            }
            if(!placed){
                endDuel();notify("这里施展不开","先走到路中央，再和他们交涉。");return;
            }
            auto&h=insertRole(era,Raider,era?4:9,spawn,yaw+PI,i?1.041f:.97f);
            h.hostile=true;h.health.duration=.52f;h.health.hp=i?72:65;h.health.cool=i?2:1.15f;h.route=i;
        }
        if(!fromSave)notify("拦路人","左键连击  ·  右键格挡  ·  H 恢复  ·  侧移闪避",5);
    }
    void cancelPunch(){
        attack=life.punch=life.stepIn=life.chain=0;life.impact=false;
    }
    // The wheel rims extend past the standard parking box. This extra clearance
    // is local to melee and leaves all boarding distances unchanged.
    bool combatObstacle(V2 q,float r)const{
        if(parked(q,r))return true;
        if(era){
            for(auto&[id,p]:traffic)
                if(fabsf(p.x-q.x)<2.1f+r&&fabsf(p.y-q.y)<.91f+r)return true;
            return false;
        }
        auto&cart=mounts[Cart];V2 d=dir(cart.yaw),u=q-cart.p.xy;
        float x=simd_dot(u,d),y=fabsf(simd_dot(u,ortho(d)));
        return (fabsf(x)<.47f+r&&y<1.10f+r)||(x>-.31f-r&&x<3.96f+r&&y<1.05f+r);
    }
    bool blockedStep(V2 from,V2 to,float r)const{
        if(!combatObstacle(to,r))return false;
        if(!combatObstacle(from,r))return true;
        // A character can raise their guard inside the extra wheel clearance.
        // Permit steps that increase the distance to the obstacle, never entry.
        float lo=-.45f,hi=r;
        for(int i=0;i<12;i++){
            float m=(lo+hi)*.5f;
            if(combatObstacle(from,m))hi=m;else lo=m;
        }
        return combatObstacle(to,hi);
    }
    bool lineOfReach(V2 a,V2 b,float margin=.061f)const{
        V2 span=b-a,side=ortho(unit(span))*margin;
        // The town grid has 15.625 cm cells. Trace a strip including both ends.
        int n=std::max(1,int(ceilf(simd_length(span)/.065f)));
        for(int i=0;i<=n;i++){
            V2 q=a+span*(float(i)/n);
            if(map.solid(era,q)||map.solid(era,q+side)||map.solid(era,q-side)||combatObstacle(q,margin))return false;
        }
        return true;
    }
    bool strike(Wound&body,V2 direction,float power,float strength,bool dropped=false,bool guarded=false){
        if(body.fallen>0||body.invul>0)return false;
        body.hp=std::max(0.f,body.hp-power);body.calm=5.8f;body.invul=.155f;
        bool down=dropped||body.hp<=0;
        body.guardFlash=guarded&&!down?.18f:0;
        body.hit=body.guardFlash>0?0:.29f;body.punch=body.chain=0;
        if(&body==&life){
            cancelPunch();stopGuide();
            if(down){blocking=false;jump=vz=airTime=0;pos=ground(pos.xy);held[K::Action]=false;}
        }
        body.push=vec(unit(direction)*strength*(down?3.45f:2.36f),down?1.55f:.4f*strength);
        if(down){
            body.fallen=body.hp<=0?4.6f:1.93f;body.spin=4.68f;body.lean=0;
            body.fallYaw=angle(-direction);body.fallAligned=false;
        }
        sound(down?"impact":guarded?"guard":"punch");
        return true;
    }
    float fallClearance(V3 p,float a,float size)const{
        V2 along=dir(a);
        // Narrow at the feet. The shoulders need more space than the ankles.
        for(int n=1;n<=32;n++){
            float t=2.04f*n/32,halfWidth=std::min(.41f,.055f+.48f*t)*size;
            V2 q=p.xy+along*(size*t),side=ortho(along)*halfWidth;
            if(map.solid(era,q)||map.solid(era,q+side)||map.solid(era,q-side)||
               combatObstacle(q,halfWidth)||fabsf(height(q)-p.z)>.16f)return (n-1)/32.f;
        }
        return 1;
    }
    // A prone body extends well beyond the foot pivot. Choose the closest clear
    // fall direction once, then preserve it even when the camera turns.
    void alignFall(Wound&b,V3 p,float size){
        float force=b.fallYaw+PI;
        float best=-1;
        for(int k=0;k<24;k++){
            float a=force+(k%2?1:-1)*((k+1)/2)*(PI/12);
            float clear=fallClearance(p,a,size);
            if(clear>best){best=clear;b.fallYaw=wrap(a+PI);}
            if(clear==1)break;
        }
        b.fallAligned=true;
    }
    bool moveBody(V3&p,V2 delta,float radius,bool melee=false){
        float length=simd_length(delta);
        if(length<.00001f)return true;
        int steps=std::max(1,int(ceilf(length/.061f)));
        V2 step=delta/float(steps);
        auto test=[&](V2 offset){
            V2 q=p.xy+offset,d=unit(offset);
            if(map.solid(era,q)||map.solid(era,q+d*radius))return false;
            if(melee){
                if(blockedStep(p.xy,q,radius))return false;
                for(V2 side:{ortho(d),-ortho(d)})
                    if(map.solid(era,q+radius*side)&&!map.solid(era,p.xy+radius*side))return false;
            }else if(parked(q,radius))return false;
            float z=height(q);if(z<.07||fabsf(z-p.z)>.46)return false;
            p=vec(q,z);return true;
        };
        for(int i=0;i<steps;i++){
            if(test(step))continue;
            if(fabsf(step.x)>.001f&&test(V2{step.x,0}))continue;
            if(fabsf(step.y)>.001f&&test(V2{0,step.y}))continue;
            return false;
        }
        return true;
    }
    static void tickWound(Wound&b,float dt){
        for(float*timer:{&b.hit,&b.invul,&b.calm,&b.cool,&b.guardFlash,&b.chain})
            *timer=std::max(0.f,*timer-dt);
    }
    bool bodyStep(Wound &b,V3&p,float dt,float size=1.f){
        tickWound(b,dt);
        if(b.fallen>0&&!b.fallAligned)alignFall(b,p,size);
        if(b.hit>.258f)return false; // retain contact for the first 32 ms
        if(simd_length_squared(b.push.xy)>.002f){
            V2 was=p.xy;
            bool free=moveBody(p,b.push.xy*dt,.22f,true);
            if(b.fallen>0&&fallClearance(p,b.fallYaw+PI,size)<1){
                p=ground(was);free=false;
            }
            if(!free)b.push.xy=V2{};
            else b.push.xy*=expf(-(b.floatZ>.01f?4.1f:8.6f)*dt);
        }else b.push.xy=V2{};
        if(b.floatZ>0||b.push.z>0){
            b.push.z-=9.81f*dt;b.floatZ+=b.push.z*dt;
            if(b.floatZ<=0){b.floatZ=0;b.push.z=0;}
        }
        if(b.fallen>0){
            b.fallen=std::max(0.f,b.fallen-dt);
            if(b.fallen>.59f){
                b.spin+=dt*(9.81f/.88f)*sinf(b.lean+.05f);
                b.lean+=dt*b.spin;
                if(b.lean>=1.50f){b.lean=1.50f;b.spin=0;b.push.xy=V2{};}
            }else b.lean=1.50f*ease(b.fallen/.59f);
            if(!b.fallen){
                b.hp=std::max(50.f,b.hp);b.invul=1.f;b.spin=b.hit=b.floatZ=0;
                b.push=V3{};b.fallAligned=false;return true;
            }
        }
        return false;
    }
    // A protected bystander, shopkeeper or quest giver still intercepts the
    // line to somebody behind them. Do not steer a duel into a civilian.
    bool screened(V3 from,V3 to,const Human*ignore)const{
        V2 span=to.xy-from.xy;
        float length=simd_length(span);V2 d=unit(span);
        for(const auto&h:crowd[era]){
            if(&h==ignore||h.health.fallen>0||fabsf(h.p.z-from.z)>.75f)continue;
            V2 q=h.p.xy-from.xy;float along=simd_dot(q,d);
            if(along>.04f&&along<length-.04f&&fabsf(simd_dot(q,ortho(d)))<.255f*h.size)return true;
        }
        return false;
    }
    Human* punchTarget(float heading,float range,float facing){
        V2 forward=dir(heading);Human*victim=nullptr;float best=INFINITY;
        for(auto&h:crowd[era]){
            if(!h.hostile&&(duel||h.role!=Citizen))continue;
            if(h.health.fallen>0||fabsf(h.p.z-pos.z)>.48f)continue;
            V2 span=h.p.xy-pos.xy;float d=simd_length(span);
            if(d>range||d<.01f)continue;
            float dot=simd_dot(span/d,forward),score=d+.83f*(1-dot);
            if(dot<facing||score>=best||!lineOfReach(pos.xy,h.p.xy)||screened(pos,h.p,&h))continue;
            best=score;victim=&h;
        }
        return victim;
    }
    void focusOn(const Human&h){focusId=h.id;focusTime=1.28f;}
    void punch(){
        if(!active()||flying||swim||aboard()||life.fallen>0||life.hit>.11f||life.cool>0||
           attack>0||blocking||held[K::Block]||jump>.04f)return;
        if(stamina<13){notify("喘口气再出拳","松开格挡恢复体力",.92);return;}
        stopGuide();stamina-=13;life.hand=life.chain>0?(life.hand+1)%3:0;
        life.chain=0;life.punch=life.cool=attack=life.duration;life.impact=false;combat=3.5f;
        yaw=camYaw;life.stepIn=0;
        if(auto*h=punchTarget(camYaw,1.49f,.82f)){
            focusOn(*h);V2 d=h->p.xy-pos.xy;yaw=angle(d);
            life.stepIn=clampf(simd_length(d)-(life.hand==2?.76f:.87f),0,.34f);
        }
        sound("swing");
    }
    void hitTest(){
        if(life.impact||attack<=0||attack>Wound::peak)return;
        life.impact=true;
        bool hook=life.hand==2;
        Human*victim=punchTarget(yaw,hook?.96f:1.08f,hook?.82f:.90f);
        if(!victim)return;
        Human&h=*victim;V2 push=unit(h.p.xy-pos.xy);
        if(!strike(h.health,push,hook?45:32,1.03f,hook||h.health.hp<=31))return;
        focusOn(h);if(h.health.fallen>0)focusTime=h.health.fallen+.7f;
        life.chain=.74f;h.yaw=angle(-push);h.wait=1.f;shake=.079f;
        h.stamina=std::max(0.f,h.stamina-(hook?35.f:19.f));
        if(!h.hostile){
            h.fear=4.6f;
            for(auto&l:crowd[era])if(l.role==Citizen&&dist(l.p.xy)<5.17f)l.fear=std::max(l.fear,2.67f);
        }else if(h.health.hp<=0){h.hostile=false;h.fear=6;banditKills++;}
    }
    void fighterTick(Human&h,float dt){
        auto&b=h.health;
        if(b.fallen>0||b.hit>0)return;
        V2 delta=pos.xy-h.p.xy;float d=simd_length(delta);V2 aim=unit(delta);
        if(b.punch<=0)h.yaw=turn(h.yaw,angle(delta),dt*6.2f);
        if(d>21&&duel){
            // The pair stays near the event, so retreat never strands a save.
            notify("你退到了安全距离","返回标记处，可以重新谈判或迎战。",3.2);
            endDuel();return;
        }
        if(b.punch>0){
            b.punch=std::max(0.f,b.punch-dt);
            if(b.punch<=Wound::peak&&!b.impact){
                b.impact=true;
                if(d>(b.hand==2?.91f:1.02f)||fabsf(pos.z-h.p.z)>.48f||simd_dot(dir(h.yaw),aim)<.87f||
                   !lineOfReach(h.p.xy,pos.xy)||screened(h.p,pos,&h))return;
                bool safe=blocking&&stamina>=11&&simd_dot(dir(yaw),-aim)>.5f;
                if(!strike(life,aim,safe?2:13,safe?.4f:1.f,false,safe))return;
                focusOn(h);
                if(safe)stamina-=11;
                else{fadeHit=.49f;shake=.101f;blocking=false;}
            }
        }else if(d<.90f&&b.cool<=0&&life.fallen<=0&&h.stamina>=15&&
                 simd_dot(dir(h.yaw),aim)>.9f&&fabsf(pos.z-h.p.z)<=.48f&&
                 lineOfReach(pos.xy,h.p.xy)&&!screened(h.p,pos,&h)){
            b.duration=b.punch=.52f;b.hand=(b.hand+1)%3;b.impact=false;
            b.cool=1.63f+h.route*.32f;h.stamina-=15;sound("swing");
        }else if(d>.84f&&life.fallen<=0){
            V2 tangent=ortho(aim)*(h.route?1.f:-1.f);
            // Keep the circling fighter on the open side of the harness.
            if(!era&&activeSide<0&&parked(h.p.xy+tangent*.74f,1.12f)&&!parked(h.p.xy-tangent*.74f,1.12f))
                tangent=-tangent;
            V2 avoid={};
            for(auto&other:crowd[era])if(&other!=&h&&other.hostile&&other.health.fallen<=0){
                V2 away=h.p.xy-other.p.xy;
                float gap=simd_length(away);
                if(gap<1.15f)avoid+=unit(away)*(1.15f-gap)*1.87f;
            }
            V2 step=unit(aim+avoid+tangent*(d<2.33?.52f:.1f))*(d>4.6f?3.77f:1.94f);
            V2 was=h.p.xy;
            if(!moveBody(h.p,step*dt,.21f,true)&&!moveBody(h.p,tangent*dt*1.8f,.21f,true))
                moveBody(h.p,-tangent*dt*1.8f,.21f,true);
            float walked=distance(h.p.xy,was);h.speed=walked/dt;
            float stride=worlds[era]?worlds[era]->groups[h.model].stride:1.09f;
            h.cycle+=walked/std::max(.55f,stride*h.size);
        }
    }
    // The local forward axis of these walk loops is -Y. The wardrobe's
    // longitudinal scale changes the distance covered by one planted foot.
    static float pedestrianDepth(const Human&h){
        return h.look?1.f+.067f*cosf((h.id*6.9773f+h.model*2.15f)*1.63f):1.f;
    }
    static float passingPhase(int e,int model){
        // Closest approach to the standing feet, measured from the paired
        // walk/idle streams. The opposite foot passes half a cycle later.
        constexpr float phase[2][10]={{.167,.174,0,0,.083,.36,.474,0,0,.425},
                                      {.154,.107,0,0,.383,.003,.333,0,0,.435}};
        return phase[e][model];
    }
    static void pivotFeet(Instance&inst,const Human&h){
        // Alternate planted feet, rotating each lifted shoe towards its
        // next contact. This uses the existing pivotLeg path in both passes.
        if(!inst.pose.w||h.health.fallen>0||h.health.hit>0)return;
        float p=ease(h.pivot)*4.f;
        int i=std::min(3,int(p));
        float u=p-i,angleStep=h.pivotAngle*.25f;
        // Local -Y is forward, so +X (feet.zw) leads a left turn. Keep
        // heel opening <=73.8 degrees and toe convergence <=32.4 degrees.
        constexpr float contact[]={0.f,1.64f,2.36f,4.f,4.f};
        float plant=contact[i];
        float swing=lerp(contact[std::max(0,i-1)],contact[i+1],ease(u));
        V2 hold={(plant-p)*angleStep,0};
        V2 lift={(swing-p)*angleStep,.034f*sinf(PI*u)};
        if((i&1)!=(h.pivotAngle>0))std::swap(hold,lift);
        inst.feet=inst.priorFeet=V4{lift.x,lift.y,hold.x,hold.y};
        // An entirely idle walk has no blend record. Supply the same idle
        // sample as the third pose to keep Metal motion history consistent.
        if(inst.pose.w==1){
            inst.pose.z=inst.pose.x;inst.values.w=1.f;
            inst.pose.w=65535u;inst.lastPose=inst.pose;
        }
    }
    void promenade(Human&h,float dt,float speedBefore){
        if(h.wait>0)return;
        if(h.pivotAngle!=0){
            float from=ease(h.pivot);
            h.pivot=std::min(1.f,h.pivot+dt/(.44f+.255f*fabsf(h.pivotAngle)));
            h.yaw=wrap(h.yaw+(ease(h.pivot)-from)*h.pivotAngle);
            if(h.pivot>=1)h.pivot=h.pivotAngle=0;
            return;
        }
        auto retrace=[&]{
            h.reverse=!h.reverse;
            h.wait=.51f+.231f*sinf(h.phase*4.85f+t*.71f);
            h.pivotAngle=wrap(angle((h.reverse?h.a:h.b)-h.p.xy)-h.yaw);
        };
        V2 delta=(h.reverse?h.a:h.b)-h.p.xy;
        float stride=worlds[era]?worlds[era]->groups[h.model].stride:1.09f;
        stride=std::max(.55f,stride*h.size*pedestrianDepth(h));
        // Stop on the last passing pose before the endpoint, not with both
        // feet stretched far apart and then dragged to the idle pose.
        float remain=simd_length(delta),phase=h.cycle-passingPhase(era,h.model);
        float run=(.5f*floorf(2.f*(phase+(remain-.09f)/stride))-phase)*stride;
        if(run<.008f){retrace();return;}
        V2 forward=unit(delta),side=ortho(forward);
        float bend=0,brake=1,advanceWeight=1;
        auto yieldTo=[&](V2 offset){
            float ahead=simd_dot(offset,forward),lateral=simd_dot(offset,side);
            if(ahead<=0||ahead>1.95f||fabsf(lateral)>.93f)return;
            float urgency=ease((1.95f-ahead)/1.24f)*ease((.93f-fabsf(lateral))/.52f);
            // Both parties in a head-on encounter keep to their own right.
            bend+=(lateral<-.045f?1.f:-1.f)*urgency*1.85f;
            brake=std::min(brake,1.f-.56f*urgency);
            advanceWeight=std::min(advanceWeight,1.f-1.28f*ease((.94f-simd_length(offset))/.32f));
        };
        bool player=!swim&&!flying&&!aboard()&&fabsf(pos.z-h.p.z)<.8f;
        if(player)yieldTo(pos.xy-h.p.xy);
        for(auto&s:crowd[era])if(&s!=&h&&fabsf(s.p.z-h.p.z)<.8f)
            yieldTo(s.p.xy-h.p.xy);
        V2 path=forward*advanceWeight+side*clampf(bend,-2.f,2.f);
        if(era==1)for(auto &[i,p]:traffic){
            if(fabsf(h.p.x-p.x)<4.6f&&fabsf(h.p.y-p.y)<1.5f){
                path=V2{0,h.p.y>p.y?1.f:-1.f};break;
            }
        }
        float heading=angle(path);
        h.yaw=turn(h.yaw,heading,dt*3.36f);
        float alignment=std::max(0.f,cosf(wrap(heading-h.yaw)));
        float pace=(1.12f+.131f*sinf(h.phase*4.28f)+.051f*sinf(t*.87f+h.phase))*h.size;
        if(!era&&(h.model==1||h.model==6))pace*=.88f;
        float wanted=std::min(pace*brake*alignment,sqrtf(5.4f*run));
        float speed=approach(speedBefore,wanted,(wanted<speedBefore?3.6f:2.32f)*dt);
        if(speed<.001f||alignment<.18f)return;
        V2 direction=dir(h.yaw),q=h.p.xy+direction*std::min(run,speed*dt);
        // A reciprocal clearance check also covers crossing trajectories
        // and a stationary person at an endpoint. Allow escape after a warp.
        auto closer=[&](V2 pt,float radius){
            float d2=simd_length_squared(q-pt);
            return d2<radius*radius&&d2<simd_length_squared(h.p.xy-pt);
        };
        bool blocked=player&&closer(pos.xy,.61f);
        for(auto&s:crowd[era])if(&s!=&h&&fabsf(s.p.z-h.p.z)<.8f&&closer(s.p.xy,.30f*(h.size+s.size))){
            blocked=true;break;
        }
        if(blocked){
            if(alignment>.99f)retrace();
            return;
        }
        // Do not use the combat body's axis slide: feet would continue
        // pointing into a wall as the root translated sideways.
        float z=height(q);
        if(z<.25f||fabsf(z-h.p.z)>.29f||map.solid(era,q)||map.solid(era,q+direction*.213f)||parked(q,.213f)){
            retrace();return;
        }
        float ds=distance(h.p.xy,q);
        h.p=vec(q,z);h.speed=ds/dt;
        h.cycle+=ds/stride;
        h.cycle-=floorf(h.cycle);
    }
    void crowdTick(float dt){
        auto&list=crowd[era];
        for(auto&h:list){
            float d=dist(h.p.xy);
            if(d>78&&!h.hostile&&h.health.fallen<=0)continue;
            auto&b=h.health;
            float speedBefore=h.speed;
            h.restMix=approach(h.restMix,h.speed>.02f?0.f:1.f,dt*(h.fear>0?9.5f:5.75f));
            h.speed=0;
            bodyStep(b,h.p,dt,h.size);
            if(b.punch<=0&&b.hit<=0)h.stamina=std::min(100.f,h.stamina+dt*12.f);
            if(!h.hostile&&b.fallen<=0&&b.calm<=0&&b.hp<100)b.hp=std::min(100.f,b.hp+dt*7.f);
            if(b.fallen>0){h.yaw=b.fallYaw;continue;}
            if(h.hostile){fighterTick(h,dt);continue;}
            if(b.hit>0)continue;
            h.wait=std::max(0.f,h.wait-dt);
            if(!h.moving&&h.role!=Raider){
                attend(h,d,dt);continue;
            }
            float moment=fmodf(t+fabsf(h.phase),4.76f+.067f*(h.id%11));
            bool notice=moment<.69f&&h.fear<=0&&!h.wait&&!h.pivotAngle&&d<3.16f&&d>.66f&&!aboard()&&!swim&&!flying&&
                fabsf(pos.z-h.p.z)<.79f&&simd_dot(dir(h.yaw),unit(pos.xy-h.p.xy))>.41f&&seesGuest(h,d);
            h.attention=approach(h.attention,notice?.56f:0.f,dt*2.5f);
            if(h.fear>0)h.fear=std::max(0.f,h.fear-dt);
            if(aboard()&&d<4.5&&playSpeed>2)h.fear=std::max(h.fear,1.31f);
            if(h.role==Citizen&&h.fear<=0){promenade(h,dt,speedBefore);continue;}
            h.pivot=h.pivotAngle=0;
            if(h.wait>0&&h.fear<=0)continue;
            V2 dest=h.reverse?h.a:h.b;
            if(distance(dest,h.p.xy)<.39&&h.fear<=0){
                h.reverse=!h.reverse;h.wait=.62f+fabsf(sinf(h.phase*14))*.81f;continue;
            }
            V2 vel=h.fear>0?unit(h.p.xy-pos.xy):unit(dest-h.p.xy);
            if(d<1.7f&&h.fear<=0){
                V2 repel=h.p.xy-pos.xy;
                vel+=unit(repel)*(.89f*(1.70f-d));
                if(simd_dot(unit(repel),vel)<-.16f)vel+=ortho(vel)*.83f;
            }
            for(auto&s:list)if(&s!=&h){
                V2 repel=h.p.xy-s.p.xy;float l=simd_length_squared(repel);
                if(l>.87f||l<.0001)continue;
                vel+=unit(repel)*(1.31f*(.89f-sqrtf(l)));
            }
            if(simd_length(vel)<.21f)continue;
            float destYaw=angle(vel);h.yaw=turn(h.yaw,destYaw,(h.fear>0?7.f:3.41f)*dt);
            if(fabsf(wrap(destYaw-h.yaw))>1.21)continue;
            float pace=h.fear>0?3.22f:(1.022f+.138f*sinf(h.phase*19))*h.size;
            V2 movement=dir(h.yaw)*pace*dt;
            if(era==1)for(auto &[i,p]:traffic){
                if(fabsf(h.p.x-p.x)<2.6&&fabsf(h.p.y-p.y)<1.3){movement=V2{0,h.p.y>p.y?dt*1.86f:-dt*1.86f};break;}
            }
            V2 was=h.p.xy;
            if(moveBody(h.p,movement,.203f)){
                float stride=worlds[era]?worlds[era]->groups[h.model].stride:1.09f;
                float ds=distance(h.p.xy,was);
                h.cycle+=ds/std::max(.55f,stride*h.size);h.speed=ds/dt;
            }else{
                h.reverse=!h.reverse;h.wait=.46f;
                h.yaw=wrap(h.yaw+.53f);
            }
        }
        if(duel&&banditKills>=2){
            bool alt=activeSide==Bandits;endDuel();
            if(alt)sideStep(Bandits);else if(stage==Ambush)advance(Deliver);
            notify(alt?"缆绳已取回":"口粮保住了",alt?"记在旅行手记里":"按 F 回到载具，再按 Z 出发。",4.4);
        }
        // On a failed ambush the idle pair in props() returns immediately.
        // Retire the combat copies only after fighterTick has finished iterating.
        if(stage==Ambush&&!duel&&std::erase_if(list,[](const Human&h){return h.role==Raider&&!h.hostile;})){
            focusId=-1;focusTime=0;
        }
    }
    V2 recoverySpot()const{
        // The horse stops in lane -.7 near s-6.35. Check both shoulders
        // instead of placing the player's feet inside its hindquarters.
        auto valid=[&](V2 q){return shorePoint(era,q)&&!combatObstacle(q,.26f)&&clearActor(q,.26f);};
        if(activeSide==Bandits){
            if(valid(arch))return arch;
            for(int k=0;k<16;k++){
                V2 q=arch+1.6f*dir(k*Tau/16);if(valid(q))return q;
            }
        }else{
            for(float back:{6.35f,8.f,9.5f,4.6f})for(float lane:{1.f,-2.51f,2.5f,-1.f,0.f}){
                V2 q=map.roads[path].lane(stopS(1,path)-back,lane).xy;
                if(valid(q))return q;
            }
        }
        return pos.xy;
    }
    const Human* opponent()const{
        const Human*best=nullptr;float score=INFINITY;
        for(auto&h:crowd[era]){
            if(!h.hostile&&((h.role!=Citizen&&h.role!=Raider)||focusTime<=0||focusId!=h.id))continue;
            V2 span=h.p.xy-pos.xy;float d=simd_length(span);
            if(d>15)continue;
            if(focusTime>0&&focusId==h.id&&(!duel||h.hostile||h.health.fallen>4.2f))return &h;
            float rank=d-simd_dot(dir(camYaw),unit(span))+(h.health.fallen>0?5:0);
            if(rank<score){best=&h;score=rank;}
        }
        return best;
    }
    void combatTick(float dt){
        focusTime=std::max(0.f,focusTime-dt);
        bool travelling=aboard()||flying||swim;
        bool wasOut=life.hp<=0;
        if(travelling){
            blocking=false;cancelPunch();combat=focusTime=0;
            tickWound(life,dt);
        }else if(bodyStep(life,pos,dt)&&wasOut){
            koCount++;life.hp=74;life.invul=3;stamina=100;
            if(duel){
                V2 q=recoverySpot();endDuel();warp(q,camYaw);
            }
            notify("已在安全处醒来","任务进度和口粮都还在。按 H 可以恢复。");save();
        }
        if(life.fallen>0){yaw=life.fallYaw;blocking=false;cancelPunch();playSpeed=0;return;}
        if(life.calm<=0&&life.hp<100)life.hp=std::min(100.f,life.hp+dt*3.5f);
        blocking=!travelling&&held[K::Block]&&attack<=0&&life.hit<=.11f&&stamina>1;
        if(blocking){combat=2.21f;stamina=std::max(0.f,stamina-1.97f*dt);yaw=camYaw;}
        else if(attack<=0)stamina=std::min(100.f,stamina+dt*24.6f);
        if(travelling)return;
        combat=std::max(0.f,combat-dt);
        if(attack>0){
            float windup=attack-Wound::peak;
            if(life.stepIn>0&&windup>0){
                float step=life.stepIn*std::min(1.f,dt/windup);
                if(!moveBody(pos,dir(yaw)*step,.21f,true))life.stepIn=0;
                else life.stepIn-=step;
            }
            life.punch=attack=std::max(0.f,attack-dt);
            if(!life.impact&&attack<=Wound::peak)hitTest();
        }
        if(held[K::Action]&&attack<=0&&life.cool<=0)punch();
    }
