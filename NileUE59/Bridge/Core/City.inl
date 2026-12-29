    // A vehicle retains its original Blender group and transform. The two
    // original slots stay authoritative so schema 3 saves keep their meaning.
    struct CityCar{
        Mount state;
        Mode kind=Cab;
        string name;
        V3 scale={1,1,1}, seat={};
        float half=2.20f,width=.88f,tyre=.304f;
        bool bus=false,taken=false,automatic=false,cycle=false;
        V3 center={};float yawOffset=0;
        V2 home={},along={};
    };
    std::map<int,CityCar> cityCars;
    int cityVehicle=-1;
    static int cityDefault(Mode m){return m==Cab?84:m==Bike?83:-1;}
    int cityActive()const{
        if(mode!=Cab&&mode!=Bike)return -1;
        return cityVehicle>=0?cityVehicle:cityDefault(mode);
    }
    Mode cityMode(int id)const{return id>=0?cityCars.at(id).kind:Foot;}
    string cityName(int id)const{return id>=0?cityCars.at(id).name:"";}
    const Mount& cityState(int id,const CityCar&car)const{
        return id==84?mounts[Cab]:id==83?mounts[Bike]:car.state;
    }
    Mount& cityMount(int id){return id==84?mounts[Cab]:id==83?mounts[Bike]:cityCars.at(id).state;}
    const Mount& cityMount(int id)const{return id==84?mounts[Cab]:id==83?mounts[Bike]:cityCars.at(id).state;}
    bool cityMoving(int id)const{return traffic.count(id)!=0;}
    string cityAction(int id)const{
        if(id<0)return "";
        return (cityMoving(id)?"接管":cityCars.at(id).cycle?"骑上":"上")+cityName(id);
    }
    void initCityFleet(){
        cityCars.clear();traffic.clear();driveVel.clear();cityVehicle=-1;
        auto add=[&](int i,const string&ride,const string&name,bool moving,Mat mat){
            auto&car=cityCars[i];auto&r=cityMount(i);
            if(i!=83&&i!=84){r.p=origin(mat);r.yaw=headingOf(mat);}
            car.home=r.p.xy;car.along=dir(r.yaw);
            car.scale={simd_length(mat.columns[0].xyz),simd_length(mat.columns[1].xyz),simd_length(mat.columns[2].xyz)};
            car.automatic=moving;car.bus=ride=="bus"||has(name,"Microbus");
            bool bike=ride=="bike";
            car.kind=bike?Bike:Cab;
            car.name=bike?"摩托":car.bus?"小巴":has(name,"taxi")?"出租车":"轿车";
            car.half=(bike?.92f:car.bus?2.47f:i==84?2.13f:2.22f)*car.scale.x;
            car.width=(bike?.29f:car.bus?.91f:.87f)*car.scale.y;
            car.tyre=(bike?.306f:car.bus?.331f:i==84?.309f:.304f)*car.scale.z;
            // Driving.json offsets the shared driver from the street sedan
            // steering column. The bus column is 1.13 m further forward.
            if(i==84)car.seat=worlds[1]?worlds[1]->carSeat:V3{-.519f,.032f,-.012f};
            else if(car.bus)car.seat={1.13f,.06f,.245f};
            else if(bike&&i!=83)car.seat={.025f,0,.034f};
            if(moving){traffic[i]=r.p.xy;driveVel[i]=5.8f;}
        };
        auto cycle=[&](int i,const string&name,Mat mat){
            if(!has(name,"自行车")||has(name,"单车修理行"))return;
            bool delivery=has(name,"送货自行车");
            constexpr float angles[]={-.116868f,-.205169f,-.098052f,-.041925f,.007964f,.082862f,.206476f,.208407f,-.131040f};
            auto&v=cityCars[10000+i];v.kind=Bike;v.cycle=true;
            v.name=delivery?"送货自行车":"自行车";
            v.center=delivery?V3{}:V3{0,-.576f,0};
            v.yawOffset=delivery?(i>=3173&&i<=3181?angles[i-3173]:0.f):.081f;
            v.state.p=point(mat,v.center);v.state.yaw=wrap(headingOf(mat)+v.yawOffset);
            v.home=v.state.p.xy;v.along=dir(v.state.yaw);
            v.half=.89f;v.width=.225f;v.tyre=.364f;
        };
        if(worlds[1]){
            for(int i=0;i<worlds[1]->objects.size();++i){
                auto&o=worlds[1]->objects[i];cycle(i,o.name,o.matrix);
            }
            auto&groups=worlds[1]->groups;
            for(int i=0;i<groups.size();++i){
                auto&g=groups[i];if(g.mode=="vehicle")add(i,g.ride,g.name,g.moving,g.matrix);
            }
        }else{
            // Headless navigation/story checks do not construct a renderer.
            static NSDictionary*source=json(@"Data/modern/world.json");
            NSArray*groups=source[@"groups"],*objects=source[@"objects"];
            for(int i=0;i<objects.count;++i){
                NSDictionary*o=objects[i];if([o[@"name"] containsString:@"自行车"])cycle(i,str(o[@"name"]),matrixOf(o[@"x"]));
            }
            for(NSDictionary*g in groups)if([g[@"mode"] isEqualToString:@"vehicle"])
                add([g[@"id"] intValue],str(g[@"ride"]),str(g[@"name"]),[g[@"move"] boolValue],matrixOf(g[@"matrix"]));
        }
    }
    bool cityOccupied(V2 p,float margin,int ignore=-1,bool moving=true)const{
        for(const auto&[id,car]:cityCars){
            if(id==ignore)continue;
            auto&r=cityState(id,car);
            V2 d=p-r.p.xy;if(simd_length_squared(d)>49.f)continue;
            if(!moving&&car.automatic&&!car.taken)continue;
            V2 f=dir(r.yaw);
            if(fabsf(simd_dot(d,f))<car.half+margin&&fabsf(simd_dot(d,ortho(f)))<car.width+margin)return true;
        }
        return false;
    }
    bool cityReach(int id,V2 from,V2 to)const{
        int n=std::max(1,int(ceilf(distance(from,to)/.14f)));
        for(int j=1;j<n;j++){
            V2 p=from+(to-from)*(float(j)/n);
            if(map.solid(1,p)||map.surface(1,p)<.08f||cityOccupied(p,.055f,id))return false;
        }
        return true;
    }
    int cityTarget(float*delta=nullptr)const{
        if(!era||!rideAvailable(Cab)){if(delta)*delta=INFINITY;return -1;}
        float best=INFINITY;int target=-1;
        V2 look=dir(camYaw);
        for(auto&[id,car]:cityCars){
            auto&r=cityState(id,car);
            V2 span=pos.xy-r.p.xy;
            if(simd_length_squared(span)>40||fabsf(pos.z-r.p.z)>1.55f)continue;
            bool moving=car.automatic&&!car.taken;
            auto consider=[&](V2 q,float reach){
                float d=dist(q);if(d>reach)return;
                float facing=simd_dot(unit(q-pos.xy),look);
                if(moving&&facing<.05f&&d>1.45f)return;
                float score=d+1.65f*(1-facing);
                if(score<best&&cityReach(id,pos.xy,q)){best=score;target=id;}
            };
            V2 axis=dir(r.yaw);
            float offset=clampf(simd_dot(span,axis),-car.half+.2f,car.half-.2f);
            consider(r.p.xy,moving?3.25f:car.kind==Bike?2.88f:3.85f);
            if(fabsf(offset)>.05f)consider(r.p.xy+axis*offset,moving?2.15f:2.35f);
        }
        if(delta)*delta=best;
        return target;
    }
    void takeCity(int id){
        cityVehicle=id;
        auto&r=cityMount(id);auto&car=cityCars.at(id);
        if(auto it=traffic.find(id);it!=traffic.end()){
            r.p.xy=it->second;traffic.erase(it);driveVel.erase(id);
        }
        car.taken=true;
        r.speed=r.turn=playSpeed=0;
        // Transfer control at rest even if the player approached on foot with W held.
        held[K::W]=held[K::S]=held[K::A]=held[K::D]=false;
    }
    static bool cityOverlap(const CityCar&a,V2 p,V2 f,const CityCar&b,V2 q,V2 u){
        V2 d=q-p;
        if(a.kind==Bike&&b.kind==Bike){
            // A wheel at the end of a two-wheeler is narrower than the bars.
            float sum=a.width+b.width;
            for(int k=-2;k<=2;k++){
                V2 rel=d+u*(k*.5f*(b.half-b.width));
                V2 closest=f*clampf(simd_dot(rel,f),a.width-a.half,a.half-a.width);
                if(simd_length_squared(rel-closest)<sum*sum)return true;
            }
            return false;
        }
        float c=fabsf(simd_dot(f,u)),s=fabsf(simd_dot(f,ortho(u)));
        return fabsf(simd_dot(d,f))<a.half+b.half*c+b.width*s&&
               fabsf(simd_dot(d,ortho(f)))<a.width+b.half*s+b.width*c&&
               fabsf(simd_dot(d,u))<b.half+a.half*c+a.width*s&&
               fabsf(simd_dot(d,ortho(u)))<b.width+a.half*s+a.width*c;
    }
    bool cityClear(int id,V2 q,float heading)const{
        auto&a=cityCars.at(id);auto&prior=cityMount(id);
        V2 f=dir(heading),side=ortho(f);
        for(auto&[other,b]:cityCars){
            if(other==id)continue;
            auto&r=cityState(other,b);
            if(simd_length_squared(q-r.p.xy)>36.f)continue;
            if(cityOverlap(a,q,f,b,r.p.xy,dir(r.yaw)))return false;
        }
        for(int j=-3;j<=3;j++)for(int s=-1;s<=1;s++){
            float lateral=a.kind==Bike?(abs(j)>=2?.075f:.17f):a.width*.93f;
            V2 p=q+f*(a.half*.94f*j/3.f)+side*(lateral*s);
            float z=map.surface(1,p);
            if(z<.16f||fabsf(z-prior.p.z)>.46f)return false;
            if(map.solid(1,p)){
                // A few kickstands and rear wheels were authored against a post.
                // Only let a two-wheeler leave that original overlapping cell.
                // Never clear the post itself or permit re-entry once clear.
                auto&grid=map.grid(1,p);V2 d=grid.at(grid.index(p))-a.home;
                if(a.kind!=Bike||prior.meters>1.95f||fabsf(simd_dot(d,a.along))>a.half+.10f||
                   fabsf(simd_dot(d,ortho(a.along)))>a.width+.10f)return false;
                V2 priorD=grid.at(grid.index(p))-prior.p.xy;
                if(fabsf(simd_dot(priorD,f))>a.half+.11f||fabsf(simd_dot(priorD,side))>.28f||
                   simd_dot(priorD,unit(q-prior.p.xy))>.169f)return false;
            }
        }
        return true;
    }
    void cityTraffic(float dt){
        if(era!=1)return;
        for(auto&[id,p]:traffic){
            auto&car=cityCars.at(id);auto&r=cityMount(id);V2 f=dir(r.yaw);
            int sign=f.x>0?1:-1;float&v=driveVel[id],target=6.6f;
            auto follow=[&](V2 q,float half,float width){
                float lead=(q.x-p.x)*sign;
                if(lead>0&&lead<19&&fabsf(q.y-p.y)<width+car.width+.13f)
                    target=std::min(target,std::max(0.f,(lead-car.half-half-.85f)*1.42f));
            };
            if(pos.z<4&&mode==Foot&&!flying)follow(pos.xy,.9f,.57f);
            for(auto&[other,b]:cityCars){
                if(other==id)continue;
                auto&m=cityState(other,b);
                if(fabsf(m.p.x-p.x)>20||fabsf(m.p.y-p.y)>5)continue;
                V2 u=simd_abs(dir(m.yaw));
                follow(m.p.xy,u.x*b.half+u.y*b.width,u.y*b.half+u.x*b.width);
            }
            v=approach(v,target,(target>v?2.7f:12.f)*dt);
            V2 next=p+V2{v*sign*dt,0};
            bool wrapLane=next.x>414||next.x<201;
            if(wrapLane)next.x=next.x>414?203:412;
            bool blocked=dist(next)<car.half+1.2f&&mode==Foot&&pos.z<4&&distance(next,pos.xy)<distance(p,pos.xy);
            for(auto&[other,b]:cityCars){
                if(other==id)continue;
                auto&m=cityState(other,b);
                if(simd_length_squared(next-m.p.xy)>36.f)continue;
                if(cityOverlap(car,next,f,b,m.p.xy,dir(m.yaw))){blocked=true;break;}
            }
            if(blocked){v=0;continue;}
            p=next;r.p.xy=p;r.speed=v;r.roll=wrap(r.roll+v*dt/car.tyre);
        }
    }
    NSDictionary* citySave()const{
        NSMutableArray*records=[NSMutableArray array];
        for(auto&[id,car]:cityCars){
            if(!car.taken&&!car.automatic)continue;
            auto&r=cityState(id,car);
            [records addObject:@{@"id":@(id),@"p":encode3(r.p),@"yaw":@(r.yaw),@"odo":@(r.meters),
                @"roll":@(r.roll),@"stroke":@(r.stroke),@"taken":@(car.taken),@"speed":@(cityMoving(id)?driveVel.at(id):0.f)}];
        }
        return @{@"vehicle":@(cityActive()),@"cars":records};
    }
    void cityLoad(NSDictionary*data){
        initCityFleet();
        if([data isKindOfClass:NSDictionary.class]&&[data[@"cars"] isKindOfClass:NSArray.class]){
            for(NSDictionary*entry in data[@"cars"]){
                if(![entry isKindOfClass:NSDictionary.class]||![entry[@"p"] isKindOfClass:NSArray.class]||[entry[@"p"] count]!=3)continue;
                int id=[entry[@"id"] intValue];if(!cityCars.count(id))continue;
                auto&v=cityCars.at(id);auto&r=cityMount(id);
                V3 p=v3(entry[@"p"]);float a=[entry[@"yaw"] floatValue];
                if(!std::isfinite(p.x+p.y+p.z+a))continue;
                r.p=p;r.yaw=a;r.meters=[entry[@"odo"] floatValue];r.roll=[entry[@"roll"] floatValue];r.stroke=[entry[@"stroke"] floatValue];
                v.taken=[entry[@"taken"] boolValue];
                if(v.taken){traffic.erase(id);driveVel.erase(id);}
                else if(v.automatic){traffic[id]=p.xy;driveVel[id]=r.speed=clampf([entry[@"speed"] floatValue],0,6.6f);}
            }
        }
        if(era&&(mode==Cab||mode==Bike)){
            int id=[data isKindOfClass:NSDictionary.class]?[data[@"vehicle"] intValue]:-1;
            if(!cityCars.count(id)||cityMode(id)!=mode)id=cityDefault(mode);
            takeCity(id);pos=ride().p;yaw=ride().yaw;
        }
    }

    V2 streetArrival(V2 target)const{
        auto open=[&](V2 q){
            if(cityOccupied(q,.38f)||map.solid(1,q)||map.surface(1,q)<.28f)return false;
            for(auto&h:crowd[1])if(distance(h.p.xy,q)<.68f)return false;
            for(int i=0;i<8;i++){
                V2 edge=q+dir(i*PI*.25f)*.32f;
                if(map.solid(1,edge)||fabsf(map.surface(1,q)-map.surface(1,edge))>.27f)return false;
            }
            return true;
        };
        if(open(target))return target;
        for(float d=.54f;d<13.f;d+=.38f)for(int i=0;i<32;i++){
            V2 q=target+dir(-PI*.5f+i*PI/16.f)*d;
            if(open(q))return q;
        }
        return Studio;
    }
