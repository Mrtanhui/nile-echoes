#include "CityCycles.inl"
    void cityFleet(Frame&f){
        auto&w=*f.world;
        for(auto&[i,car]:cityCars){
            auto&r=cityMount(i);bool active=i==cityActive();
            if(!active&&!flying&&dist(r.p.xy)>172)continue;
            if(car.cycle){cityCycleFrame(f,i);continue;}
            auto&g=w.groups.at(i);
            bool bike=car.kind==Bike;
            Mat vehicle=place(r.p,r.yaw)*scale3(car.scale);
            if(active&&bike)vehicle=vehicle*Rx(-r.turn*clampf(r.speed*.12f,-1,1)*.147f);
            auto part=[&](int k){
                auto&o=w.objects[k];auto&model=w.models[o.mesh];Mat local=o.matrix;
                if(model.kind=="tyre"){
                    // Spin around the vehicle's lateral axis before the local tyre
                    // rotation. Right-side wheels have reversed local axes.
                    V3 axle=origin(local);
                    Mat orient=local;orient.columns[3]=V4{0,0,0,1};
                    float steer=axle.x>0?r.turn*(bike?.442f:.33f):0;
                    local=T(axle)*R(steer)*Ry(r.roll)*orient;
                }else if(bike&&has(o.name,"fork"))local=local*R(r.turn*.442f);
                else if(has(o.name,"car_wheel"))local=local*Ry(r.turn*.781f);
                else if(has(o.name,"Street wheel"))local=local*Rx(-r.turn*.781f);
                else if(active&&has(o.name,"door_left"))local=local*R(-.75f*ease(carDoor/.7f));
                else if(active&&bike&&has(o.name,"Bike stand"))return;
                f.object(k,vehicle*local,(i+1)*4096+k);
                if(active&&!bike&&first&&model.type==3)f.items.back().inst.values.w=-1.f;
            };
            // Traffic interiors contain a baked-in driver. Replace the occupied
            // interior with its empty counterpart and matching wheel/dashboard.
            bool replace=car.automatic&&car.taken;
            for(int k:g.parts){
                if(replace&&has(w.objects[k].name,"interior"))continue;
                part(k);
            }
            if(replace){
                auto&empty=w.groups[car.bus?12:has(g.name,"taxi")?10:11];
                for(int k:empty.parts){
                    auto&name=w.objects[k].name;
                    if(has(name,"interior")||has(name,"Street wheel")||has(name,"Street dash"))part(k);
                }
            }
            if(active){
                const bool brake=held[K::Space]||(held[K::S]&&r.speed>.01f)||(held[K::W]&&r.speed<-.1f);
                if(i==84)f.signals=V4{1.f,float(brake),float(r.speed<-.1f),r.turn};
                // Clear the driver's own headrest without altering the visible
                // dashboard, hands, windscreen or the camera used on foot.
                if(i==84&&first)f.clipNear=.194f;
                if(first&&f.quality>0&&(i==84||i==83)){
                    // Share a rear capture across the polished face of the
                    // centre mirror and both door mirrors. Backward head turns
                    // do not need another view.
                    float facing=simd_dot(f.cam.aim.xy,dir(r.yaw));
                    if(facing>-.26f&&fabsf(f.cam.aim.z)<.83f){
                        f.mirrorGroup=i; f.steer=r.turn;
                        f.rear={point(vehicle,V3{bike?-.96f:-1.97f,0,bike?1.25f:1.19f}),
                            unit(vec(-dir(r.yaw),-.041f)),100.f};
                    }
                }
                if(day>0 && !car.cycle){
                    // Short dipped beams in the car's own coordinates. Limit range
                    // at the first solid wall in the actual street collision grid.
                    float halfL=bike?.98f:car.bus?2.48f:i==84?2.17f:2.31f;
                    float y=bike?0.f:car.bus?.65f:.588f;
                    int sources=bike||f.quality==0?1:2;
                    for(int lamp=0;lamp<sources;lamp++){
                        float side=sources==1?0.f:(lamp?1.f:-1.f);
                        V3 headlamp=point(vehicle,V3{halfL,side*y,bike?1.f:.61f});
                        V3 axis=unit(vec(dir(r.yaw+side*.058f),-.098f));
                        float reach=19.f;
                        for(float ahead=1.28f;ahead<19.f;ahead+=.82f){
                            if(map.solid(1,headlamp.xy+axis.xy*ahead)){reach=ahead+.68f;break;}
                        }
                        float energy=(day==2?29.f:12.f)*(sources==1&&!bike?1.5f:1.f);
                        f.lights.push_back({vec(headlamp,reach),V4{energy,energy*.867f,energy*.685f,8},
                            vec(axis,.89f),V4{.113f,-1,energy,-3}});
                    }
                    if(!bike&&f.quality>0&&(day==2||brake||r.speed<-.1f)){
                        float e=brake?1.32f:day==2?.21f:.08f;
                        V3 color=V3{e,e*.049f,e*.018f};
                        if(r.speed<-.1f)color+=V3{.77f,.684f,.49f};
                        for(float side:{-1.f,1.f}){
                            V3 pos=point(vehicle,V3{-halfL-.028f,side*y,.59f});
                            V3 direction=unit(vec(-dir(r.yaw),-.27f));
                            f.lights.push_back({vec(pos,2.48f),vec(color,8),vec(direction,.18f),V4{.08f,-1,e,-3}});
                        }
                    }
                }
                float steer=r.turn*2.f;if(steer<0)steer+=5;
                crew(f,vehicle*T(car.seat),bike?w.bike:w.car,steer);
            }
            if(dist(r.p.xy)<14)f.shadow(r.p,bike?.589f:car.bus?1.52f:1.27f);
        }
    }
