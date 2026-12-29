    // Town search respects doorway widths, parked traffic and the original quay.
    bool search(V2 from,V2 destination,float tolerance){
        auto&grid=map.grid(era,from);
        if(!grid.covers(destination))return false;
        struct Node{float score,travel;int i;bool operator<(const Node&b)const{return score>b.score;}};
        int start=grid.index(from);std::priority_queue<Node> heap;
        vector<int> prev(grid.w*grid.h,-1);vector<float> cost(prev.size(),INFINITY);vector<unsigned char> closed(prev.size(),0);
        prev[start]=start;cost[start]=0;heap.push({0,0,start});
        int found=-1,best=start,visits=0;
        float rad=grid.step<.3f?.196f:.09f;
        auto pass=[&](int i){
            V2 q=grid.at(i);if(grid.wall[i]||grid.z[i]<.06)return false;
            for(V2 d:{V2{rad,0},V2{-rad,0},V2{0,rad},V2{0,-rad}})
                if(grid.wall[grid.index(q+d)])return false;
            // A diagonal step also needs clearance for the forward probe.
            if(grid.step<.3f&&distance(q,from)>.28f){
                for(int a:{-1,1})for(int b:{-1,1})
                    if(grid.wall[grid.index(q+V2{grid.step*a,grid.step*b})])return false;
            }
            // Town following looks one grid point ahead. Reserve one extra
            // cell at parked vehicle corners so the rounded turn stays clear
            // at every stepping rate. Still allow departure from the door.
            bool wide=era==1&&grid.step<.3f&&distance(from,q)>.28f;
            return !parked(q,wide?rad+grid.step:rad);
        };
        while(!heap.empty()&&visits++<184000){
            Node current=heap.top();heap.pop();int k=current.i;
            if(closed[k]||current.travel>cost[k]+.0001f)continue;
            closed[k]=1;
            V2 pt=grid.at(k);float rem=distance(pt,destination);
            if(rem<distance(grid.at(best),destination))best=k;
            if(rem<=tolerance){found=k;break;}
            if(!grid.covers(pt,2))continue;
            for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++){
                if(!(dx||dy))continue;
                int b=k+dx+grid.w*dy;
                float step=(dx&&dy?1.414f:1.f)*grid.step;
                float z=fabsf(grid.z[b]-grid.z[k]);if(z>.32)continue;
                float val=cost[k]+step+z*.51f;
                if(closed[b]||val>=cost[b]||!pass(b))continue;
                V2 next=grid.at(b);
                float toward=distance(next,destination);
                if(dx&&dy&&(grid.wall[k+dx]||grid.wall[k+grid.w*dy]))continue;
                cost[b]=val;prev[b]=k;heap.push({val+toward*1.275f,val,b});
            }
        }
        if(found<0&&distance(grid.at(best),destination)<tolerance+1.73f)found=best;
        if(found<0||found==start){fprintf(stderr,"guide %d attempts from %.2f %.2f to %.2f %.2f best %.2f %.2f z%.2f\n",visits,from.x,from.y,destination.x,destination.y,grid.at(best).x,grid.at(best).y,grid.z[best]);return false;}
        vector<V2> reversed;
        for(int i=found;i!=start;i=prev[i])reversed.push_back(grid.at(i));
        std::reverse(reversed.begin(),reversed.end());
        pathfind=std::move(reversed);
        return true;
    }
    void guide(){
        if(guided){stopGuide();notify("已停止引路","可以自行探索",1.4);return;}
        auto g=goal();if(era!=g.era&&g.era>=0){notify("目标位于另一个时代","按 T 穿越时空");return;}
        if(racing){ride().cruise=true;return;}
        if(duel){notify("先解决眼前的冲突");return;}
        if(stage==Finished&&tracked<0&&!road()){notify("尾声  ·  自由探索","按 J 选择一段未完成的旅程");return;}
        bool mounting=g.verb=="登船"||g.verb=="上马车 / 骑马"||g.verb=="一起登船"||g.verb=="骑马参赛";
        bool needsHorse=mounting&&g.verb=="骑马参赛";
        if(near(g)&&(!mounting||aboard()||(needsHorse?nearestRide()==Horse:nearestRide()!=Foot))){
            if(stage==HandOver&&mode==Boat&&tracked<0){notify(g.text,handoverHint());return;}
            bool shore=mode==Boat&&(stage==Shore||stage==Family);
            bool portal=tracked<0&&(stage==EnterToday||stage==EnterPast);
            bool park=road()&&stage==Deliver&&tracked<0;
            notifyStep(g.text,park?"按 F 下车交付":shore?"按 F 靠岸下船":mounting?"按 F "+g.verb:portal?"按 T "+g.verb:"按 E "+g.verb);return;
        }
        stopGuide();waypoint=g.pos;
        if(road()){
            if(stage==GoBack&&ride().sign>0)reverseRoad();
            if((stage==HelpCart||stage==Ambush||stage==Deliver)&&ride().sign<0)reverseRoad();
            if(tracked==Artisan&&side[Artisan]==2&&ride().sign>0)reverseRoad();
            ride().cruise=true;return;
        }
        if(mode==Boat){
            if(stage==RiverMan&&tracked<0)waypoint=Fisher+V2{3.94,-1.58};
            else if(dist(Moor)>4&&g.pos.y< -221&&g.pos.x>310&&g.pos.x<410)waypoint=Moor;
            else if(g.pos.y< -227){notify("先在码头下船");return;}
            // Clear the mooring piles before turning towards the river or entering the slip.
            V2 gate={359.37,-215.83};
            if(dist(Moor)<7.f&&waypoint.y>-214.f&&waypoint.x>361.f)pathfind.push_back(gate);
            else if(distance(waypoint,Moor)<.1f&&dist(gate)>4.f&&pos.x>361.f)pathfind.push_back(gate);
            pathfind.push_back(waypoint);leg=0;
            guided=true;notify("沿水面引路","按 W / A / S / D 接管船桨",1.7);return;
        }
        if(aboard()){notify("市区驾驶请自行控制","停好车再按 G 步行引路。");return;}
        if(swim||flying){notify("回到岸上后可使用步行引路");return;}
        if(mounting&&g.verb=="骑马参赛")waypoint=mounts[Horse].p.xy-ortho(dir(mounts[Horse].yaw))*1.18f;
        if(mounting&&g.verb=="上马车 / 骑马"){
            auto &a=mounts[Cart],&b=mounts[Horse];
            waypoint=(stage!=Station&&dist(b.p.xy)<dist(a.p.xy))?b.p.xy-ortho(dir(b.yaw))*1.18f:a.p.xy+ortho(dir(a.yaw))*1.79f;
        }
        if(dist(waypoint)>208&&era==0){
            if(dist(Waystation)<5.7){notify("请从驿站出发","按 F 登车或骑马，再按数字选路。");return;}
            if(map.town[0].covers(pos.xy))waypoint=Waystation;
            else {notify("先回到附近的载具","按 F 上车，按 V 调转方向，按 Z 巡航");return;}
        }
        if(g.verb=="登船"&&distance(waypoint,Moor)<1)waypoint=Jetty;
        float tolerance=map.town[era].covers(pos.xy)?.393f:1.65f;
        if(dist(waypoint)<tolerance+.18){notifyStep(g.text,g.hint);return;}
        if(!search(pos.xy,waypoint,tolerance)){
            notify("这段路需要你来走","沿屏幕上的金色标记前进，或按 R 回到安全地点。");return;
        }
        guided=true;notifyStep("正在引路",g.text+"  ·  移动可随时接管",1.8);
    }
    void manualStep(V2 diff){
        auto tryMove=[&](V2 offset){
            if(simd_length_squared(offset)<.00000002)return false;
            V2 q=pos.xy+offset,front=unit(offset)*.177f;float z=height(q);
            if(map.solid(era,q)||map.solid(era,q+front)||((duel||combat>0)?blockedStep(pos.xy,q,.176f):parked(q,.176f)))return false;
            if(!swim&&(fabsf(z-height(pos.xy))>.42||z<.078))return false;
            if(swim&&(z>.36f||(!era&&flotilla&&dive<.56f&&occupiedWater(q,-1,.11f))))return false;
            if(!guided&&jump<.21f){
                for(auto&h:crowd[era]){
                    if(h.health.fallen>0||fabsf(h.p.z-pos.z)>.8)continue;
                    float d=distance(q,h.p.xy);
                    if(d<.474f&&d<dist(h.p.xy))return false;
                }
            }
            pos.xy=q;return true;
        };
        bool ok=tryMove(diff)||tryMove(V2{diff.x,0})||tryMove(V2{0,diff.y});
        if(!ok&&guided){
            if(++blocked>30){stopGuide();notify("前面有障碍","绕过障碍后再按 G。");}
        }else if(ok)blocked=0;
    }
    void onFoot(float dt){
        if(passage&&!transferring()){passage=0;toastLeft=0;}
        if(life.fallen>0||(life.hit>.11f&&jump<=0)){playSpeed=0;return;}
        V2 forward=dir(camYaw);
        V2 d=forward*float(held[K::W]-held[K::S])+ortho(forward)*float(held[K::A]-held[K::D]);
        if(simd_length_squared(d)>.001f)stopGuide();
        float curb=1e5;
        if(guided){
            bool town=map.town[era].covers(pos.xy);
            // The controller aims one node ahead. Never keep steering into a
            // waypoint already reached just because its predecessor was grazed.
            while(leg<pathfind.size()){
                if(dist(pathfind[leg])<(town?.118f:.34f))++leg;
                else if(town&&leg+1<pathfind.size()&&dist(pathfind[leg+1])<.092f)leg+=2;
                else break;
            }
            if(leg>=pathfind.size()){
                stopGuide();auto g=goal();
                if(dist(g.pos)<5){camYaw=yaw=angle(g.pos-pos.xy);if(inside())camYaw=yaw=inside()->facing*PI*.5f;
                    if(dist(Waystation)<5){camYaw=yaw=-2.76f;pitch=-.215f;}
                    else if(dist(Jetty)<4){camYaw=1.87f;yaw=camYaw;}
                    else if(dist(Plateau)<9){camYaw=yaw=2.31f;}}
                notifyStep("已到达",near(g)?g.hint:"走近标记查看");playSpeed=0;return;
            }
            int i=std::min(leg+(map.town[era].covers(pos.xy)?1:0),int(pathfind.size()-1));
            d=pathfind[i]-pos.xy;curb=simd_length(d);
            if(settings.cameraFollow&&lookRest<=0)camYaw=turn(camYaw,angle(d),dt*4.32f);
        }
        bool moving=simd_length_squared(d)>.001f;
        sprint=(held[K::Shift]||guided)&&!swim&&!blocking&&combat<=0;
        float velocity=flying?(sprint?46.f:16.f):swim?2.62f:blocking?1.46f:attack>0?.47f:sprint?6.12f:3.02f;
        float prev=playSpeed;playSpeed=approach(playSpeed,moving?velocity:0,dt*23.f);
        if(flying){
            if(moving){pos.xy+=unit(d)*dt*velocity;pos.z+=sinf(pitch)*dt*velocity*.67f;}
            pos.z+=dt*(held[K::Space]-held[K::C])*velocity;
            pos.x=clampf(pos.x,-1308,687);pos.y=clampf(pos.y,-887,1085);
            pos.z=clampf(pos.z,std::max(.19f,height(pos.xy)+.61f),352);
            yaw=camYaw;return;
        }
        V2 before=pos.xy;
        if(moving){
            d=unit(d);
            if(attack<=0&&!blocking)yaw=turn(yaw,duel?camYaw:angle(d),dt*10.62f);
            manualStep(d*std::min(curb,dt*playSpeed));
        }
        float travel=distance(pos.xy,before);
        if(held[K::C]&&swim)dive=approach(dive,1.04,dt*1.51f);else dive=approach(dive,0,dt*1.55f);
        if(swim){
            pos.z=-1.37f-dive+.057f*sinf(t*2.3);jump=0;
            for(float x:{257.f,285.f,303.f,315.f,344.f,362.f,425.f})if(fabsf(x-pos.x)<2.09f&&pos.y< -219.12f&&pos.y> -232.83f){
                warp(V2{x,clampf(pos.y,-230,-221)},-PI/2);return;
            }
            if(pos.y< -230.6f&&pos.x<423&&pos.x>253){warp(nearbyGround(0,V2{pos.x,-234.3}),-PI/2);return;}
            if(height(pos.xy)>0){swim=false;pos.z=height(pos.xy);}
        }else{
            if(jump>0||vz>0){jump+=vz*dt;vz-=14.51f*dt;airTime+=dt;if(jump<=0){jump=vz=airTime=0;sound("step0");}}
            pos.z=std::max(.01f,height(pos.xy))+jump;
        }
        if(moving&&travel<.0002&&prev>1.f&&!guided)playSpeed=.13f;
        stepCycle+=travel/(sprint?2.22f:1.45f);
        if(!swim&&jump<.014&&floorf(2*stepCycle)>lastStep){
            lastStep=floorf(2*stepCycle);sound("step"+std::to_string(int(lastStep)%6));
        }
    }
    void flight(){
        if(aboard()||duel||life.fallen>0){notify("下车并结束冲突后才能起飞");return;}
        if(flying){
            V2 q=nearbyGround(era,pos.xy,3.52);
            if(!shorePoint(era,q)||parked(q,.17f)){notify("此处不能降落","请飞到开阔平地再按 Q");return;}
            warp(q,camYaw);return;
        }
        stopGuide();flying=true;swim=false;pos.z+=1.96f;pitch=-.34;cut=true;
        notify("俯瞰模式","空格升高  ·  C 降低  ·  Shift 加速  ·  Q 落地");
    }
    void recover(){
        if(duel)endDuel();
        float oldhp=life.hp;life=Wound{};life.hp=std::max(50.f,oldhp);
        if(stage==RiverMan||stage==Reflections||stage==FirstBoat||stage==FinalBoat||stage==Shore||(stage==Family&&mode==Boat)){
            dockBoat();warp(Jetty,PI/2,0);
            if(stage==Shore)advance(House);
        }else if(stage==Evidence||stage==Stamp||stage==GoBack||stage==Deliver){
            if(stage==Deliver){resetStable();warp(Waystation,PI,0);}
            else warp(Plateau,-PI,0);
        }else if(!era&&(stage==Station||stage==HelpCart||stage==Ambush||stage==Finished)){
            racing=false;raceTime=0;resetStable();warp(Waystation,PI);dockBoat();
        }else if(era){initRides();warp(V2{340.2,-230.27},.22);}
        else warp(V2{367.56,-241.87},-PI/2);
        notify("已回到安全地点","主线、证物和支线保留。");save();
    }
    void tick(float step){
        t+=step;pageTime+=step;fade=std::max(0.f,fade-step*1.33f);
        if(page==Developing)exposure+=step;
        if(page==Vista&&!directory){
            float x=held[K::Right]-held[K::Left],y=held[K::Down]-held[K::Up];
            if(printIndex){photoPan+=V2{x,y}*(step*.57f/photoZoom);boundPan();}
            else{
                panoramaYaw=wrap(panoramaYaw+x*step*1.27f*panoramaFOV/83);
                panoramaPitch=clampf(panoramaPitch+y*step*.77f*panoramaFOV/83,-1.515f,1.515f);
            }
        }
        if(page!=Playing)return;
        seconds+=step;storyTime+=step;
        for(float* x:{&lookRest,&toastLeft,&bannerLeft,&saveLeft,&carDoor,&fadeHit,&shake,&sideReveal})*x=std::max(0.f,*x-step);
        int passes=std::max(1,int(ceilf(step*83.f)));float dt=step/passes;
        for(int i=0;i<passes;i++){
            trafficTick(dt);
            combatTick(dt);if(aboard())vehicleTick(dt);else onFoot(dt);
            crowdTick(dt);
            if(!road())storm=approach(storm,0,dt*.58f);
        }
        if(stage==GoBack&&dist(Waystation)<55)advance(HandOver);
        if(held[K::Left]||held[K::Right]||held[K::Up]||held[K::Down])
            look((held[K::Right]-held[K::Left])*step*599,(held[K::Down]-held[K::Up])*step*452);
        saveTimer+=step;
        if(saveTimer>24&&!duel&&!flying&&!swim&&life.fallen<=0){save(false);saveTimer=0;}
    }
    void look(float x,float y){
        if(!active()||fabsf(x)+fabsf(y)<.01)return;
        float rate=settings.sensitivity*.0034f;lookRest=1.65;
        camYaw=wrap(camYaw-x*rate);pitch=clampf(pitch-y*rate*(settings.invert?-1:1),-1.18f,first?1.06f:.83f);
        if((first||blocking)&&!aboard()&&attack<=0)yaw=camYaw;
    }
