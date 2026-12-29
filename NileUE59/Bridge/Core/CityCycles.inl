    // All 29 street bikes share the vertex order from Blender/boutiques.py,
    // Goods.bicycle. Keep the original indices, UVs, material and motion keys.
    struct CyclePose {
        __fp16 xyz[3]; uint8_t oct[2];
        V3 point3()const{return V3{float(xyz[0]),float(xyz[1]),float(xyz[2])};}
        V3 normal()const{
            float x=oct[0]*(2.f/255)-1,y=oct[1]*(2.f/255)-1,z=1-fabsf(x)-fabsf(y);
            float a=std::max(0.f,-z);
            return V3{x-copysignf(a,x),y-copysignf(a,y),z};
        }
        void set(V3 p,V3 n){
            for(int i=0;i<3;i++)xyz[i]=p[i];
            V3 a=simd_abs(n);n/=std::max(1.e-6f,a.x+a.y+a.z);
            float x=n.z<0?copysignf(1.f-fabsf(n.y),n.x):n.x;
            float y=n.z<0?copysignf(1.f-fabsf(n.x),n.y):n.y;
            oct[0]=uint8_t(128.f+127.5f*x);oct[1]=uint8_t(128.f+127.5f*y);
        }
    };
    static_assert(sizeof(CyclePose)==8);
    // Smooth two-joint bends. Skin both position and normal, including cloth.
    static Mat cycleLink(V3 p,V3 q,V3 a,V3 b){
        V3 axis=unit(q-p),next=unit(b-a);
        Mat turn=simd_matrix4x4(simd_quaternion(axis,next));
        float stretch=simd_length(b-a)/simd_length(q-p)-1.f;
        for(int i=0;i<3;++i)turn.columns[i].xyz+=next*(stretch*axis[i]);
        return T(a)*turn*T(-p);
    }
    static V3 cycleJoint(V3 p,V3 q,V3 pole,float l,float r){
        float d=simd_length(q-p),u=clampf((l*l-r*r+d*d)/(2*d),.05f,d-.05f);
        V3 axis=(q-p)/d;
        return p+u*axis+unit(pole-axis*simd_dot(axis,pole))*sqrtf(std::max(.00045f,l*l-u*u));
    }
    static V3 cyclePedal(float s,float phase){
        return V3{-.066f,s*.133f,.324f}+s*V3{.168f*cosf(phase),0,-.168f*sinf(phase)};
    }
    static void cyclePoseAt(Place& item,int start,int base){
        auto &a=item.inst;uint32_t p=uint32_t(start-base);
        a.lastPose=a.pose=U4{p,p,0,1};a.values.x=a.values.z=0;
        item.radius+=.33f;
    }
    static void cycleMachine(World&w,const Model&mesh,CyclePose*out,Mat local,Mat steering,float roll,float phase){
        const auto *bytes=(const uint8_t*)w.vertices.contents+mesh.begin*24ull;
        auto apply=[&](int from,int to,Mat m){
            m=m*local;
            for(int j=from;j<to;j++){
                const uint8_t *v=bytes+24*j;float xyz[3];memcpy(xyz,v,12);
                V3 p={xyz[0],xyz[1],xyz[2]};
                V3 n=V3{float(v[12]),float(v[13]),float(v[14])}*(2.f/255)-1.f;
                out[j].set(point(m,p),(m*vec(n)).xyz);
            }
        };
        for(int i=0;i<2;++i){
            float s=i?-1.f:1.f;
            V3 hub={-s*.562f,0,.364f};
            apply(470*i,470*i+470,(i?steering:I)*T(hub)*Ry(roll)*T(-hub));
            int k=1040+i*244;
            apply(k,k+84,I);apply(k+84,k+116,steering);
            V3 pivot={-.066f,.067f*s,.324f},target=cyclePedal(s,phase);
            V3 crankEnd={.17f*s,.081f*s,.324f-.12f*s};
            apply(k+116,k+148,cycleLink(pivot,crankEnd,pivot,V3{target.x,.101f*s,target.z}));
            apply(k+148,k+244,T(target-V3{crankEnd.x,.114f*s,crankEnd.z}));
        }
        V3 axis={-.066f,-.066f,.324f};
        apply(940,1040,T(axis)*Ry(phase)*T(-axis));
        apply(1528,1706,I);apply(1706,2396,steering);apply(2396,2548,I);
        // Kickstand folds behind the crank when the bike is in use.
        V3 hinge={-.067f,0,.338f};
        apply(2548,2580,T(hinge)*Ry(.94f)*Rx(-.40f)*T(-hinge));
    }
    static void cycleRider(World&w,const Model&mesh,CyclePose*out,int trousers,Mat steering,float phase,float speed){
        const auto *ref=(const CyclePose*)w.motion.contents+mesh.pose;
        float push=ease(fabsf(speed)/5.f);
        V3 hip={-.214f,0,.816f},saddle={-.222f,.007f*sinf(phase)*push,1.058f+.005f*push*sinf(phase*2)};
        Mat trunk=T(saddle)*Ry(.244f+push*.064f)*T(-hip);
        V3 neck={-.102f,0,1.369f};
        Mat head=trunk*T(neck)*Ry(-.224f-push*.05f)*T(-neck);
        struct Bones{Mat thigh,calf,shoe,upper,fore,hand;};
        Bones bone[2];
        for(int i=0;i<2;i++){
            float s=i?1.f:-1.f;
            V3 hip0=hip+V3{0,.098f*s,0},knee0={.046f,s*.251f,.695f},ankle0={-.163f,s*.231f,.357f};
            V3 pedal=cyclePedal(s,phase);
            // The ball of the shoe rests on the top surface of the pedal.
            V3 sole={-.054f,s*.220f,.260f};
            Mat shoe=T(pedal+up(.0155f))*Ry(.050f+s*.125f*cosf(phase))*T(-sole);
            V3 ankle=point(shoe,ankle0),hip1=point(trunk,hip0);
            V3 knee=cycleJoint(hip1,ankle,V3{1,s*.082f,0},.401f,.426f);
            V3 shoulder0={-.134f,.173f*s,1.305f},elbow0={-.062f,.318f*s,1.116f},wrist0={.255f,.316f*s,1.068f};
            V3 shoulder=point(trunk,shoulder0);
            V3 grip={.364f,.245f*s,1.079f};
            Mat hand=steering*T(grip)*R(.215f*s)*Ry(.125f)*T(-wrist0);
            V3 wrist=point(hand,wrist0);
            V3 elbow=cycleJoint(shoulder,wrist,V3{-.37f,.68f*s,-1},.278f,.324f);
            bone[i]={cycleLink(hip0,knee0,hip1,knee),cycleLink(knee0,ankle0,knee,ankle),shoe,
                     cycleLink(shoulder0,elbow0,shoulder,elbow),cycleLink(elbow0,wrist0,elbow,wrist),hand};
        }
        for(int i=0;i<mesh.count;++i){
            V3 p=ref[i].point3(),n=ref[i].normal();
            float y=fabsf(p.y);auto&b=bone[p.y>0];
            Mat m=trunk;
            auto blend=[&](const Mat &other,float t){
                for(int k=0;k<4;k++)m.columns[k]+=(other.columns[k]-m.columns[k])*t;
            };
            int j=i-trousers;
            if(j>=0&&j<950){
                blend(b.thigh,ease((.938f-p.z)*5.9f)*ease((.046f+p.x)*5.4f+y*5.25f+(.871f-p.z)*3.f));
                blend(b.calf,ease((.767f-p.z)*6.70f));
                blend(b.shoe,ease((.529f-p.z)*6.9f));
            }else if(j>=2773&&j<4619){
                // The tops of the socks are tucked into denim. Follow the
                // calf there so they do not poke through on the upstroke.
                m=b.calf;blend(b.shoe,ease((.529f-p.z)*6.9f));
            }
            else if(p.z>1.32f&&y<.19f)blend(head,ease((p.z-1.320f)*9.5f));
            else if(y>.147f&&p.z>.974f){
                float arm=ease((y-.147f)*11.f);
                blend(b.upper,arm*ease((1.376f-p.z)*6.3f));
                blend(b.fore,arm*ease((p.x+.142f)*6.62f));
                blend(b.hand,arm*ease((p.x-.125f)*12.f));
            }
            out[i].set(point(m,p),(m*vec(n)).xyz);
        }
    }
    void cityCycleFrame(Frame&f,int id){
        auto&w=*f.world;auto&car=cityCars.at(id);auto&r=cityMount(id);
        int k=id-10000;
        Mat vehicle=place(r.p,r.yaw);
        Mat local=R(-car.yawOffset)*T(-car.center);
        const auto&mesh=w.models[w.objects[k].mesh];
        // Parked bikes retain their Blender stands, orientation and colours.
        if(cityActive()!=id){f.object(k,vehicle*local);return;}
        const auto&avatar=w.protagonists.at(hero);
        const auto&list=first?avatar.bikePOV:avatar.bike;
        if(mesh.count!=2580||list.empty()||w.trouserStart.at(hero)<=0){
            f.object(k,vehicle*local);crew(f,vehicle*T(up(.23f)),w.bike,0);return;
        }
        const int j=list[0];auto&person=w.models[w.objects[j].mesh];
        check(mesh.count+person.count<=World::pedalStride,"骑姿顶点数量超过动作缓冲区");
        uint32_t start=w.pedalBegin+(w.pedalNext++%World::pedalSlots)*World::pedalStride;
        auto*out=((CyclePose*)w.motion.contents)+start;
        float phase=r.stroke+.66f;
        Mat steering=T(V3{.424f,0,.757f})*rotateAround(unit(V3{-.078f,0,.23f}),r.turn*.442f)*T(V3{-.424f,0,-.757f});
        vehicle=vehicle*Rx(-r.turn*ease(fabsf(r.speed)/6.9f)*.187f);
        w.pedalPark=vehicle*local;
        cycleMachine(w,mesh,out,T(up(car.center.y==0?.004f:.002f))*local,steering,r.roll,phase);
        f.object(k,vehicle);
        cyclePoseAt(f.items.back(),start,mesh.begin);
        cycleRider(w,person,out+mesh.count,w.trouserStart.at(hero),steering,phase,r.speed);
        f.object(j,vehicle,0,0);
        cyclePoseAt(f.items.back(),start+mesh.count,person.begin);
        if(wardrobe)f.items.back().inst.values.w=-2.f;
        for(float s:{-1.f,1.f})f.shadow(point(vehicle,V3{s*.562f,0,.005f}),.135f);
    }
