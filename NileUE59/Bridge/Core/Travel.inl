    void initRides(){
        auto&c=mounts[Cab];c.p={337.235,-234.659,2.194};c.yaw=.095;
        auto&b=mounts[Bike];b.p={344.506,-236.733,2.362};b.yaw=.337;
        dockBoat();resetStable();initCityFleet();launchFleet();
    }
    void dockBoat(){
        vessel=37;passage=0;auto&b=mounts[Boat];b={};b.p=vec(Moor);b.yaw=PI/2;if(storyCrossing())reserveCrossing();
    }
    void resetStable(){
        for(Mode k:{Cart,Horse}){
            auto &r=mounts[k];r=Mount{};r.path=path;r.sign=1;
            r.s=k==Cart?82:77;r.lane=k==Cart?.89f:-1.41f;
            auto &track=map.roads[path];
            r.p=track.lane(r.s,r.lane);r.yaw=angle(track.heading(r.s));
        }
    }
    // Signing up reserves the single horse on the west bank. Modern
    // street vehicles remain available while that objective is tracked.
    bool awaitingRaceMount()const{return era==0&&tracked==Race&&side[Race]==1;}
    bool rideAvailable(Mode m)const{
        if(aboard()||duel||flying||life.fallen>0||m==Foot)return false;
        if((m==Cab||m==Bike)!=(era==1)||(swim&&m!=Boat))return false;
        return !awaitingRaceMount()||m==Horse;
    }
    // Ignore only the intended vehicle. A wall or a different parked vehicle
    // between the player and this boarding point still blocks the approach.
    bool rideReach(V2 a,V2 b,Mode m)const{
        if(era&&(m==Cab||m==Bike))return cityReach(m==mode?cityActive():cityDefault(m),a,b);
        int steps=int(ceilf(distance(a,b)/.14f));
        for(int i=1;i<steps;i++){
            V2 p=a+(b-a)*(float(i)/steps);
            if(map.solid(era,p)||parked(p,.055f,m))return false;
            if(m!=Boat&&height(p)<.08f)return false;
        }
        return true;
    }
    Mode nearestRide(float*delta=nullptr)const{
        if(era)return cityMode(cityTarget(delta));
        float best=INFINITY;Mode target=Foot;
        V2 look=dir(camYaw);
        if(boatTarget(&best))target=Boat;
        for(Mode m:{Cart,Horse}){
            if(!rideAvailable(m))continue;
            auto&r=mounts[m];V2 center=r.p.xy;
            if(dist(center)>8.f)continue;
            if(m!=Boat&&fabsf(pos.z-r.p.z)>1.55f)continue;
            auto consider=[&](V2 point,float reach){
                float d=dist(point);
                if(d>reach)return;
                float facing=simd_dot(unit(point-pos.xy),look);
                float score=d+1.65f*(1.f-facing);
                if(score<best&&rideReach(pos.xy,point,m)){best=score;target=m;}
            };
            consider(center,m==Cab?3.85f:m==Cart?3.65f:2.88f);
            // The team extends nearly four metres ahead of the cart axle.
            // Aim at the closest part of its length, including the horses' heads.
            V2 axis=dir(r.yaw);
            float half=m==Cab?1.85f:m==Bike?.76f:1.15f;
            float along=simd_dot(pos.xy-center,axis);
            float offset=m==Cart?clampf(along,0,3.6f):clampf(along,-half,half);
            if(fabsf(offset)>.05f)consider(center+axis*offset,m==Cart?2.8f:2.2f);
        }
        if(delta)*delta=best;
        return target;
    }
    bool needsRideStop()const{return aboard()&&fabsf(ride().speed)>2.5f;}
    string handoverHint()const{
        if(distance(ride().p.xy,Moor)>=6.35f)return "划回木栈桥的船位，按 F 下船后交付";
        return needsRideStop()?"按 F 停稳，再按 F 靠岸下船":"按 F 靠岸下船，再按 E 递交收条和家书";
    }
    string leaveAction()const{
        if(mode==Bike)return "下车";
        if(mode==Horse)return stage==Deliver&&near(mainGoal())?"下马交粮":"下马";
        if(mode==Boat)return distance(ride().p.xy,Moor)<6.35f?"靠岸下船":"下船";
        if(stage==Deliver&&near(mainGoal()))return "下车交粮";
        return "下车";
    }
    bool grainRoutes()const{return stage==Station||stage==HelpCart||stage==Ambush||stage==Deliver;}
    string routeKeys()const{return (racing||awaitingRaceMount())?"3":grainRoutes()?"1–3":"1–5";}
    string routeMileage(int index)const{
        // Use the map's fixed west station marker and destination stop line,
        // independent of the mount, travel direction or a mid-route switch.
        return meters(map.roads[index].length()-(82.f+7.8f));
    }
    bool facingStationAtStop()const{
        if(!road())return false;
        const auto &r=ride();
        return r.sign<0&&fabsf(r.speed)<.01f&&r.s<=(mode==Cart?82.f:77.f)+.18f;
    }
    bool facingPyramidAtStop()const{
        return road()&&ride().sign>0&&fabsf(ride().speed)<.01f&&
               ride().s>=map.roads[ride().path].length()-8.f;
    }
    void selectPath(int selected){
        if(selected<0||selected>4)return;
        if(racing||(awaitingRaceMount()&&selected!=2)){notify("比赛使用红沙谷路线");return;}
        if(grainRoutes()&&selected>2){notify("先把十二份口粮送去孟卡拉","第 1、2、3 线都能送达。其余路线可在送粮之外探索。");return;}
        if(duel){notify("先解决拦路人");return;}
        // At the station an explicit route choice also means depart again.
        // Keep the direction on the shared road, including manual U-turns.
        const bool depart=facingStationAtStop();
        if(!depart&&selected==path&&(!road()||ride().path==selected))return;
        auto&tr=map.roads[selected];
        if(road()){
            auto&r=ride();float gap=0,s=tr.nearest(r.p.xy,&gap);
            if(gap>3.25||simd_dot(tr.heading(s),map.roads[r.path].heading(r.s))<.72f){
                notify("已经过了岔路","按 V 回到上一个岔口，或在驿站重新选路。");return;
            }
            r.s=s;r.path=selected;r.lane=clampf(simd_dot(r.p.xy-tr.at(s).xy,ortho(tr.heading(s))),-1.55,1.55);
        }
        path=selected;
        for(Mode k:{Cart,Horse})if(mounts[k].s<=98)mounts[k].path=path;
        if(depart)reverseRoad();
        string hint=!road()?"上马或上车后按 Z 巡航":facingPyramidAtStop()?"按 V 掉头，再按 Z 返程":
                    ride().sign<0?"按 V 转向金字塔，Z 切换巡航":ride().cruise?"正在巡航":"按 Z 开启巡航";
        notify(routes[path]+"  →  "+pyramids[path],routeMileage(path)+"  ·  "+hint);
        save();
    }
    void mountOrLeave(){
        if(duel){notify("先结束这场冲突");return;}
        if(aboard()){
            if(needsRideStop()){
                stopGuide();ride().cruise=false;ride().speed=playSpeed=0;
                if(road())ride().stroke=0;
                // Consume held throttle until the next key press, including reverse.
                held[K::W]=held[K::S]=held[K::A]=held[K::D]=false;
                notify("已停稳","再按 F "+leaveAction(),2.4);return;
            }
            dismount();return;
        }
        Mode m=nearestRide();
        if(m==Foot){
            if(flying)notify("先按 Q 落地");
            else if(awaitingRaceMount())notify("参赛要骑单马","按 G 走到单马旁，再按 F 上马。");
            else if(era)notify("走近车辆，按 F 驾驶","可驾驶轿车、小巴、摩托和自行车，也可接管行驶车辆。");
            else notify("走近已停放的载具","马车和单马在西驿站，双桨船在木栈桥西侧。");
            return;
        }
        if(stage==Station&&(m==Horse||m==Cart)&&path>2){selectPath(0);}
        if(era)takeCity(cityTarget());
        if(m==Boat){
            vessel=boatTarget();if(!vessel){vessel=37;return;}
            if(transferring())fade=.74f;
            passage=0;fleet[vessel].visited=true;
        }
        stopGuide();mode=m;auto&r=ride();r.speed=0;r.cruise=false;pos=r.p;
        yaw=camYaw=r.yaw;pitch=road()?-.237f:-.21f;lookRest=0;cut=true;
        dive=jump=airTime=0;swim=flying=false;combat=focusTime=0;blocking=false;cancelPunch();life.push=V3{};sound("step4");
        if(m==Boat){
            if(stage==FirstBoat)advance(RiverMan);
            if(stage==FinalBoat)advance(Reflections);
            save(false);if(onShip()){pitch=-.315f;notify(boatName(vessel),"W / S 前进与倒航  ·  A / D 转向  ·  空格 制动");return;}
            notify("双桨船",stage==HandOver&&tracked<0?handoverHint():"W 向前划  ·  A / D 转向  ·  G 自动靠近目标");return;
        }
        if(road()){
            if(r.s<100){r.path=path;r.sign=1;r.yaw=yaw=camYaw=angle(map.roads[r.path].heading(r.s));}
            else path=r.path;
            if(stage==Station)advance(HelpCart);
            if(awaitingRaceMount()&&m==Horse&&r.s<100){path=r.path=2;racing=true;raceTime=0;notify("红沙谷计时赛","起步开始计时，按住 Shift 冲刺。");}
            else notify(m==Horse?"已上马":"已登上双马车",routeKeys()+" 选路线  ·  W 驾驶  ·  Z 巡航  ·  V 掉头");
        }else{
            carDoor=m==Cab?.7:0;
            notify((cityCars.at(cityActive()).cycle?"已骑上":"已上")+cityName(cityActive()),"W / S 加速与制动  ·  A / D 转向  ·  高速时先按 F 停稳");
        }
        save();
    }
    bool clearLanding(V2 p,bool water=false)const{
        if(map.solid(era,p)||parked(p,.32f))return false;
        float z=height(p);
        if(water){if(!waterClear(p))return false;}
        else if(z<.14f||fabsf(z-pos.z)>1.85f)return false;
        for(int i=0;i<8;i++){
            V2 edge=p+dir(Tau*i/8.f)*.26f;
            if(map.solid(era,edge))return false;
            float edgeZ=height(edge);
            if(water?edgeZ>.01f:(edgeZ<.08f||fabsf(edgeZ-z)>.35f))return false;
        }
        for(auto&h:crowd[era])if(distance(h.p.xy,p)<(h.health.fallen>0?1.1f:.65f)&&fabsf(h.p.z-z)<1.9f)return false;
        if(era)for(auto&[i,car]:traffic)
            if(fabsf(car.x-p.x)<2.75f&&fabsf(car.y-p.y)<1.32f)return false;
        return true;
    }
    std::optional<V2> safeDrop(V2 q,float heading,float margin)const{
        for(float mul:{1.f,1.3f,1.65f,2.1f})for(float a:{PI/2,-PI/2,2.28f,-2.28f,PI,.84f,-.84f}){
            V2 n=q+dir(heading+a)*margin*mul;
            if(clearLanding(n)&&rideReach(q,n,mode))return n;
        }
        return std::nullopt;
    }
    void dismount(bool clearForFight=false){
        auto&m=ride();stopGuide();m.speed=playSpeed=0;m.cruise=false;if(mode==Boat)m.turn=0;
        if(road())m.stroke=0;
        V2 q=m.p.xy;bool dock=false,inWater=false;
        std::optional<V2> landing;
        if(onShip()){
            V2 axis=dir(m.yaw),normal=ortho(axis);
            auto&v=fleet[vessel];
            for(float x:{0.f,-.35f,.35f,-.7f,.7f})for(float y:{1.f,-1.f,1.38f,-1.38f}){
                if(landing)break;
                V2 p=q+axis*(x*v.length)+normal*((v.beam+.72f)*y);
                bool wet=height(p)<.08f;
                if(clearLanding(p,wet)&&rideReach(q,p,Boat)){landing=p;inWater=wet;}
            }
        }else if(mode==Boat){
            dock=distance(q,Moor)<6.35f;
            if(dock)landing=Jetty;
            else for(float x:{257.f,285.f,303.f,315.f,344.f,362.f,425.f}){
                if(fabsf(q.x-x)<3.5f&&q.y< -217&&q.y> -233){landing=V2{x,clampf(q.y,-230,-221)};break;}
            }
            if(landing){
                if(!clearLanding(*landing))landing=safeDrop(*landing,0,.84f);
            }else{
                for(float side:{1.28f,-1.28f,1.72f,-1.72f}){
                    V2 p=q+ortho(dir(m.yaw))*side;
                    bool wet=height(p)<.08f;
                    if(clearLanding(p,wet)&&rideReach(q,p,Boat)){landing=p;inWater=wet;break;}
                }
            }
        }else{
            float offset=mode==Cab?1.65f:mode==Cart?1.51f:1.12f;
            if(clearForFight&&road())offset=mode==Cart?2.22f:1.68f;
            landing=safeDrop(q,m.yaw,offset);
        }
        // Commit only after finding a safe spot. Never fall back to the axle.
        if(!landing){notify("旁边没有安全落脚处","换个位置停稳后再按 F。");return;}
        mode=Foot;cityVehicle=-1;swim=inWater;cut=true;toastLeft=0;
        if(dock){dockBoat();yaw=camYaw=-PI/2;}
        if(racing){racing=false;raceTime=0;notify("已暂停挑战","回驿站重新上马即可再试。");}
        pos=ground(*landing);
        if(swim){pos.z=-1.3f;notify("已入水","按住 C 下潜，松开上浮。靠近船再按 F 登船。");}
        if(dock&&stage==Shore)advance(House);
        pitch=-.23f;
        if(swim&&tracked==LostShip&&dist(wreck)<8){
            camYaw=yaw=angle(wreck-pos.xy);pitch=-atan2f(1.03f,std::max(1.2f,dist(wreck)));
        }
        playSpeed=0;sound("step2");save();
    }
    void reverseRoad(){
        if(!road())return;
        if(racing){notify("赛马中不能掉头，按 F 下马可中止");return;}
        auto&r=ride();
        r.speed=0;r.cruise=false;r.sign*=-1;r.stroke=0;r.yaw=wrap(r.yaw+PI);yaw=camYaw=r.yaw;lookRest=0;cut=true;
        notify(r.sign>0?"面向"+pyramids[r.path]:"面向西驿站","按 W 或 Z 出发");
    }
    void cruise(){
        if(!road()){notify("骑马或驾驶马车时可以巡航");return;}
        if(facingStationAtStop()){notify("已到西驿站","选路线后按 Z 出发，或按 V 掉头。");return;}
        if(facingPyramidAtStop()){notify("已到终点","按 V 掉头，再按 Z 返回西驿站。");return;}
        auto&r=ride();r.cruise=!r.cruise;
        notify(r.cruise?"巡航开启":"改为手动驾驶",r.cruise?"按住 Shift 疾驰，S 或空格刹车":"W 加速，A / D 调整车道",1.8);
    }
    void driveRoad(float dt){
        Mount&r=ride();auto &tr=map.roads[r.path];
        const bool cart=mode==Cart,brake=held[K::S]||held[K::Space];
        const bool running=held[K::Shift];
        if(brake)r.cruise=false;
        const float prior=r.s,previousYaw=r.yaw,sign=float(r.sign);
        const V3 origin=r.p;
        // The timed side quest keeps its own pacing and 68-second threshold.
        const float top=racing?(running?29.f:21.25f):
            cart?(running?32.8f:23.7f):(running?34.6f:25.6f);
        const float decel=cart?17.5f:19.f;
        const int k=stage==HelpCart?0:stage==Ambush?1:-1;
        float cap=sign>0?tr.length()-7.8f:(cart?82.f:77.f);
        if(sign>0&&k>=0&&r.path<3&&prior<=stopS(k,r.path)+9)
            cap=stopS(k,r.path)-6.35f;
        const float left=std::max(0.f,(cap-prior)*sign);
        float target=0;
        if(!brake&&(held[K::W]||r.cruise)&&left>0){
            // Bound the speed *before* each upcoming bend. Sample successive
            // chords so an S bend cannot cancel its own change of heading.
            float limit2=std::min(top*top,2.f*decel*left);
            V2 a=tr.heading(prior-3*sign,3.3f);
            for(float ahead=0; ahead<=36 && ahead<left; ahead+=6){
                V2 b=tr.heading(prior+(ahead+3)*sign,3.3f);
                float bend=simd_length(b-a);
                float v2=(cart?84.f:94.f)/std::max(.001f,bend);
                limit2=std::min(limit2,v2+2*decel*std::max(0.f,ahead-3.f));
                a=b;
            }
            target=sqrtf(limit2);
        }
        float accel=cart?12.f:13.4f;
        r.speed=approach(r.speed,target,dt*(target>r.speed?accel:brake?29.f:decel));
        float ds=std::min(r.speed*dt,left);
        if(ds>0&&left-ds<.012f)ds=left;
        r.s+=sign*ds;
        if(racing&&(r.speed>.01||raceTime>0))raceTime+=dt;
        const float side=float(held[K::A])-float(held[K::D]);
        const float lateral=std::min(dt*2.45f,ds*.32f);
        if(k>=0&&left<26&&sign>0)r.lane=approach(r.lane,-.7f,lateral);
        else if(side!=0)r.lane=clampf(r.lane+lateral*side*sign,-1.76f,1.76f);
        else r.lane=approach(r.lane,0.f,std::min(lateral,ds*.085f));
        r.yaw=angle(tr.heading(r.s+(cart?1.30f:.18f)*sign,cart?3.85f:3.1f)*sign);
        r.p=tr.lane(r.s,r.lane);
        if(r.p.x<235.f)r.p.z+=clampf(height(r.p.xy)-r.p.z,-.11f,.11f);
        // Use actual travel along the selected lane (including cross slope).
        // roll stores half the wheel-path difference, in metres. Never
        // integrate a stationary U-turn or a change of route projection.
        if(ds>0){
            r.meters+=simd_distance(origin,r.p);
            if(cart)r.roll+=.91f*wrap(r.yaw-previousYaw);
        }
        // A short settling interval keeps the last planted feet visible.
        r.stroke=approach(r.stroke,std::min(r.speed,8.f),dt*18.f);
        pos=r.p;yaw=r.yaw;
        if(r.sign>0&&prior>97&&r.s<tr.length()-16)routeFlags|=1<<r.path;
        if(r.sign<0&&stage==GoBack&&r.s<100)advance(HandOver);
        if(left-ds<.0001f){
            bool arrival=r.cruise||r.speed>.1;
            r.speed=0;r.cruise=false;
            if(arrival){
                if(r.sign<0){notify("西驿站","按 F 离开，或重新选路后按 Z 出发。");}
                else if(k>=0){notify(k?"前方有人拦路":path==1?"桥上的绞盘断了缆":path==2?"有人在红旗下招手":"一辆石车陷在沙里","按 E 调查",6);}
                else if(racing){
                    racing=false;
                    if(bestTime<=0||raceTime<bestTime)bestTime=raceTime;
                    if(raceTime<=68){sideStep(Race);sound("tone8");}
                    else {notify("用时 "+fmt(raceTime)+" 秒","回到驿站再试，按住 Shift 冲刺。");}
                }else{notify("抵达"+pyramids[r.path],"按 F 下车查看，按 V 可沿路返回。",4);}
                save();
            }
        }
        storm=approach(storm,(stage==Ambush&&r.sign==1)?ease((r.s-535)/120.f)*ease((stopS(1,r.path)-r.s)/105.f):0.f,dt*.9f);
        playSpeed=r.speed;
    }
    void trafficTick(float dt){cityTraffic(dt);}
    bool parked(V2 q,float margin,int ignore=0)const{
        if(era){
            int id=ignore==Cab||ignore==Bike?(ignore==mode?cityActive():cityDefault(Mode(ignore))):-1;
            return cityOccupied(q,margin,id,false);
        }
        if(!era){
            for(Mode m:{Cart,Horse})if(m!=ignore){
                auto&r=mounts[m];V2 d=dir(r.yaw);
                V2 p=r.p.xy+((m==Cart)?1.76f:-.22f)*d;
                if(fabsf(simd_dot(p-q,d))<(m==Cart?2.02f:1.51f)+margin&&fabsf(simd_dot(p-q,ortho(d)))<(m==Cart?.94f:.38f)+margin)return true;
            }
        }
        return false;
    }
    bool carClear(V2 q,float head)const{return cityClear(cityActive(),q,head);}
    void driveCity(float dt){
        auto&r=ride();
        float steer=float(held[K::A])-float(held[K::D]),gas=float(held[K::W])-float(held[K::S]);
        auto&car=cityCars.at(cityActive());
        float top=car.cycle?7.f:car.bus?13.3f:mode==Cab?16.7f:14.8f;
        float target=held[K::Space]?0:gas*(gas>=0?top:car.cycle?2.1f:4.5f);
        float accel=held[K::Space]?26.f:target*r.speed<0?17.f:gas==0?4.1f:car.cycle?3.75f:car.bus?5.2f:mode==Cab?6.4f:7.45f;
        r.speed=approach(r.speed,target,accel*dt);r.turn=approach(r.turn,steer,dt*5.6f);
        float steering=car.cycle?2.66f:car.bus?1.27f:mode==Cab?1.54f:2.07f;
        float heading=wrap(r.yaw+r.turn*dt*steering*clampf(r.speed/(car.cycle?1.6f:3.4f),-1.f,1.f));
        V2 q=r.p.xy+dir(heading)*r.speed*dt;
        bool open=carClear(q,heading);
        // Let the rider walk a boxed-in bike out of its rack at low speed.
        if(!open&&mode==Bike&&gas!=0&&r.meters<2.4f&&fabsf(r.speed)<3.8f){
            for(float degrees:{.67f,1.15f,1.57f})for(float side:{1.f,-1.f}){
                if(open)break;
                V2 out=dir(heading+side*degrees);
                V2 shifted=r.p.xy+out*std::copysign(std::min(1.43f,fabsf(r.speed))*dt,r.speed);
                if(carClear(shifted,heading)&&carClear(r.p.xy+out*std::copysign(.18f,r.speed),heading)){
                    q=shifted;open=true;r.speed=clampf(r.speed,-1.43f,1.43f);
                }
            }
        }
        if(open){
            r.p=ground(q);r.yaw=heading;r.roll=wrap(r.roll+r.speed*dt/car.tyre);r.meters+=fabsf(r.speed)*dt;
            if(car.cycle)r.stroke=wrap(r.stroke+r.speed*dt*1.2955f);
        }else{
            if(fabsf(r.speed)>3.5){shake=.12; sound("step1");}
            r.speed=0;
        }
        pos=r.p;yaw=r.yaw;playSpeed=fabsf(r.speed);
    }
    bool waterClear(V2 p)const{
        return wetReach(p)&&!occupiedWater(p,vessel,.26f);
    }
    void driveBoat(float dt){
        auto&r=ride();
        float steer=float(held[K::A])-float(held[K::D]),gas=float(held[K::W])-float(held[K::S]);
        if(held[K::Space]||steer||gas)stopGuide();
        float wanted=gas>0?(held[K::Shift]?7.2f:5.45f):gas*2.45f;
        if(onShip())wanted=gas>0?(held[K::Shift]?12.8f:8.9f):gas*3.8f;
        if(held[K::Space])wanted=0;
        if(guided){
            while(leg+1<pathfind.size()&&distance(pathfind[leg],r.p.xy)<1.43f)++leg;
            V2 delta=(leg<pathfind.size()?pathfind[leg]:waypoint)-r.p.xy;
            float remaining=simd_length(delta);
            float err=wrap(angle(delta)-r.yaw);
            if(remaining<.45){r.speed=0;stopGuide();notify("已靠近目标",stage==HandOver&&tracked<0?handoverHint():"按 E 交谈，按 F 下船");}
            else{
                steer=clampf(err*2.2,-1,1);
                wanted=clampf((remaining-.24f)*2.5f,0.f,6.0f)*clampf(1.45f-fabsf(err));
            }
        }
        r.turn=approach(r.turn,steer,dt*5.8);
        float head=wrap(r.yaw+r.turn*dt*(onShip()?std::min(1.35f,7.8f/fleet[vessel].length):1.79f));
        if(!onShip()||hullClear(r.p.xy,head))r.yaw=head;
        r.speed=approach(r.speed,wanted,(held[K::Space]?12.f:5.2f)*dt);
        V2 next=r.p.xy+dir(r.yaw)*r.speed*dt;
        if(hullClear(next,r.yaw)){
            r.meters+=fabsf(r.speed)*dt;r.p=vec(next);blocked=0;
        }else{r.speed=0;blocked+=dt;if(guided&&blocked>.56){stopGuide();notify("前方有船或岸壁","用 A 或 D 转向，绕开后继续");}}
        pos=r.p;yaw=r.yaw;playSpeed=fabsf(r.speed);
        r.stroke+=dt*std::min(1.37f,.22f+playSpeed*.17f+fabsf(r.turn)*.4f);
    }
    void vehicleTick(float dt){
        if(road())driveRoad(dt);
        if(mode==Cab||mode==Bike)driveCity(dt);
        if(mode==Boat)driveBoat(dt);
        if(settings.cameraFollow&&lookRest<=0&&(playSpeed>.28||fabsf(ride().turn)>.12)){
            camYaw=turn(camYaw,yaw,dt*std::min(2.83f,fabsf(wrap(yaw-camYaw))*6.21f+.13f));
            if(road()&&!first&&playSpeed>.28f)pitch=lerp(pitch,-.237f,clampf(dt*3.2f));
        }
    }
