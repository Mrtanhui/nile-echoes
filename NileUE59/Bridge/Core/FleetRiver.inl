    // The original story skiff keeps slot 3 and its animation rig. Each
    // other vessel has an independent waterline transform and odometer.
    struct Vessel {
        Mount pilot;
        Mat local;
        int cargo=-1;
        float length=2.26f,beam=.64f,deck=.29f;
        bool visited=false;
    };
    std::array<Vessel,44> fleet{};
    bool flotilla=false;
    int vessel=37,passage=0;
    V2 pierChoice={};
    Mount& ship(int id){return id==37?mounts[Boat]:fleet.at(id).pilot;}
    const Mount& ship(int id)const{return id==37?mounts[Boat]:fleet.at(id).pilot;}
    string boatName(int id)const{
        if(id<=0||id==37)return "双桨船";
        if(id==36)return "芦苇舟";
        if(id>=38)return "采石船";
        return worlds[0]->groups[id].ride=="barge"?"运粮驳船":"亚麻帆船";
    }
    void skiffHome(bool docked){
        auto&ship=fleet[36];ship.pilot={};ship.visited=false;
        ship.pilot.p=docked?V3{365.12f,-222.42f,0}:vec(Fisher);
        ship.pilot.yaw=docked?1.34f:.64f;
    }
    void launchFleet(){
        if(flotilla||!worlds[0]||worlds[0]->groups.size()<=37)return;
        auto&w=*worlds[0];
        if(w.lighters.size()!=6)return;
        flotilla=true;
        // The original eight skyline ships were beyond the navigation
        // mesh. Give each one a permanent berth on the navigable reach.
        constexpr V2 berths[]={{531,-205},{466,-124},{576,-106},{396,-106},
            {235,-69},{141,-82},{194,-171},{489,-185}};
        constexpr float stone[]={.934f,1.13f,.758f,.991f,.79f,.71f};
        for(int id=10;id<=43;id++){
            if(id==37)continue;
            auto&v=fleet[id];auto&r=v.pilot;
            if(id==36){
                skiffHome(stage>=HandOver);v.local=matrix_identity_float4x4;
                v.length=3.22f;v.beam=.74f;v.deck=.37f;continue;
            }
            if(id>=38)v.cargo=w.lighters[id-38];
            Mat mat=id<38?w.groups[id].matrix:w.objects[v.cargo].matrix;
            r.yaw=headingOf(mat);r.p=vec(origin(mat).xy);
            v.local=simd_inverse(place(r.p,r.yaw))*mat;
            if(id>=28&&id<=35)r.p=vec(berths[id-28]);
            if(id==23)r.p=V3{87,-291,0};
            if(id==39)r.p=V3{148,-288,0};
            if(id==40)r.p=V3{106,-237,0};
            if(id==12)r.p=V3{331,-213,0};
            float k=id>=38?stone[id-38]:simd_length(mat.columns[0].xyz);
            v.length=k*(id>=38?6.8f:9.7f);v.beam=k*(id>=38?1.7f:2.1f);
            v.deck=k*(id>=38?.585f:1.20f);
        }
    }
    bool onShip()const{return mode==Boat&&vessel!=37&&flotilla;}
    V3 helm(int id)const{
        auto&v=fleet[id];
        if(id==36)return V3{1.47f,0,.375f};
        return V3{v.length*(id>=38?-.47f:-.39f),v.beam*.667f,v.deck};
    }
    bool storyCrossing()const{
        return (stage>=FirstBoat&&stage<=Shore)||(stage>=FinalBoat&&stage<=Family);
    }
    bool ferryStop()const{
        return flotilla&&!era&&stage==Finished&&rideAvailable(Boat)&&(swim||dist(Jetty)<6.2f);
    }
    bool transferring()const{return passage&&ferryStop()&&dist(pierChoice)<1.25f;}
    void pickShip(int step){
        if(!ferryStop()){notify("船班","自由探索中，在木栈桥或游泳时用 [ 和 ] 选船。");return;}
        int previous=transferring()?passage:vessel;
        passage=10+(previous-10+step+34)%34;pierChoice=pos.xy;
        notify("船班  ·  "+std::to_string(passage-9)+" / 34    "+boatName(passage),
            meters(dist(ship(passage).p.xy))+"   [  ] 选择    F 前往掌舵    移动取消",6);
    }
    int boatTarget(float *delta=nullptr)const{
        if(!rideAvailable(Boat))return 0;
        if(transferring()){if(delta)*delta=0;return passage;}
        int id=0;float best=INFINITY;
        auto tryPoint=[&](V2 p,int i,float reach){
            float d=dist(p);if(d>reach)return;
            float score=d+1.65f*(1.f-simd_dot(unit(p-pos.xy),dir(camYaw)));
            if(score<best&&rideReach(pos.xy,p,Boat)){best=score;id=i;}
        };
        auto moor=ship(37).p.xy;
        if(dist(moor)<8.f){
            tryPoint(moor,37,5.58f);
            if(!swim&&distance(moor,Moor)<3.2f)tryPoint(Jetty,37,4.3f);
        }
        if(flotilla&&!storyCrossing()&&!(id==37&&!swim&&dist(Jetty)<4.3f)){
            for(int i=10;i<=43;i++){
                if(i==37)continue;
                auto&v=fleet[i];auto&r=ship(i);
                if(dist(r.p.xy)>v.length+5.5f)continue;
                V2 axis=dir(r.yaw),side=ortho(axis),u=pos.xy-r.p.xy;
                float x=clampf(simd_dot(u,axis),-v.length*.9f,v.length*.9f);
                float y=clampf(simd_dot(u,side),-.74f*v.beam,.74f*v.beam);
                tryPoint(r.p.xy+axis*x+side*y,i,3.3f);
            }
        }
        if(delta)*delta=best;
        return id;
    }
    // Test water, ship channels, and the tapered bow/stern at the requested pose.
    bool wetReach(V2 p)const{
        return p.x>=-102&&p.x<=661&&p.y>=-319&&p.y<=-3&&
            map.surface(0,p)<-.05f&&!map.solid(0,p);
    }
    bool occupiedWater(V2 p,int except,float margin)const{
        if(!flotilla)return distance(p,Fisher)<2.8f;
        for(int i=10;i<=43;i++)if(i!=except){
            auto&r=ship(i);auto&v=fleet[i];
            V2 off=p-r.p.xy;
            if(simd_length_squared(off)>256.f)continue;
            V2 axis=dir(r.yaw);float t=fabsf(simd_dot(off,axis));
            if(t>v.length+margin)continue;
            float taper=1.f-.64f*powf(std::min(1.f,t/v.length),3);
            if(fabsf(simd_dot(off,ortho(axis)))<v.beam*taper+margin)return true;
        }
        return false;
    }
    bool hullClear(V2 p,float a)const{return hullOpenAt(vessel,p,a);}
    bool hullOpenAt(int vessel,V2 p,float a)const{
        if(!wetReach(p)||occupiedWater(p,vessel,.46f))return false;
        if(vessel==37||!flotilla)return true;
        auto&v=fleet[vessel];V2 axis=dir(a),side=ortho(axis);
        for(float x:{-.9f,-.45f,0.f,.45f,.9f}){
            V2 center=p+axis*(x*v.length);
            float margin=v.beam*(fabsf(x)>.7f?.40f:.83f);
            if(!wetReach(center)||!wetReach(center+side*margin)||!wetReach(center-side*margin)||
               occupiedWater(center,vessel,margin))return false;
        }
        return true;
    }
    // The story skiff returns at two scripted handovers. Move only boats
    // that would overlap its slip or close the direct channel to the witness.
    void reserveCrossing(){
        if(!flotilla)return;
        V2 reach=Fisher+V2{3.94f,-1.58f};
        bool moved=false;
        for(int id=10;id<=43;id++){
            auto&v=fleet[id];if(id==37||!v.visited)continue;
            auto&r=ship(id);V2 axis=dir(r.yaw);
            bool blocks=false;
            for(int i=0;i<=48;i++){
                V2 onLine=Moor+(reach-Moor)*(i/48.f);
                V2 rel=r.p.xy-onLine;
                if(fabsf(simd_dot(rel,axis))<v.length+2.1f&&fabsf(simd_dot(rel,ortho(axis)))<v.beam+3.35f){blocks=true;break;}
            }
            if(!blocks)continue;
            // Keep mileage and orientation. Leave enough space for another
            // hull to dock and avoid all occupied and shallow water.
            for(int j=0;j<200;j++){
                V2 berth=V2{373.f+float(j%9)*23.f,-192.f+float(j/9)*9.f};
                if(j%2)berth.x=345.f-float(j%9)*21.f;
                if(!hullOpenAt(id,berth,r.yaw))continue;
                r.p=vec(berth);r.speed=r.turn=0;moved=true;break;
            }
        }
        if(moved)notify("渡口已清出航道","其他船已移至邻近泊位，里程保留。");
    }
    NSDictionary *riverSave()const{
        NSMutableArray *moored=[NSMutableArray new];
        for(int i=10;i<=43;i++)if(i!=37&&fleet[i].visited){
            auto&r=ship(i);
            [moored addObject:@{@"id":@(i),@"pos":encode3(r.p),@"yaw":@(r.yaw),@"meters":@(r.meters)}];
        }
        return @{@"aboard":@(onShip()?vessel:37),@"boats":moored};
    }
    void riverLoad(NSDictionary *d){
        launchFleet();
        if(!flotilla||![d isKindOfClass:NSDictionary.class]||![d[@"boats"] isKindOfClass:NSArray.class])return;
        for(id entry in d[@"boats"]){
            if(![entry isKindOfClass:NSDictionary.class])continue;
            NSDictionary *row=entry;
            if(![row[@"id"] isKindOfClass:NSNumber.class])continue;
            int index=[row[@"id"] intValue];
            if(index<10||index>43||index==37||![row[@"pos"] isKindOfClass:NSArray.class]||[row[@"pos"] count]!=3)continue;
            bool valid=true;for(id n in row[@"pos"])valid&=[n isKindOfClass:NSNumber.class];
            if(!valid||![row[@"yaw"] isKindOfClass:NSNumber.class]||![row[@"meters"] isKindOfClass:NSNumber.class])continue;
            V3 p=v3(row[@"pos"]);float a=[row[@"yaw"] floatValue],odo=[row[@"meters"] floatValue];
            if(!std::isfinite(a)||!std::isfinite(odo)||!wetReach(p.xy))continue;
            auto&r=ship(index);r.p=vec(p.xy);r.yaw=a;r.meters=odo;fleet[index].visited=true;
        }
        if(storyCrossing())reserveCrossing();
        if(mode==Boat&&!era&&[d[@"aboard"] isKindOfClass:NSNumber.class]){
            int index=[d[@"aboard"] intValue];
            if(index>=10&&index<=43&&fleet[index].visited&&!storyCrossing())vessel=index;
            pos=ship(vessel).p;
        }
    }
