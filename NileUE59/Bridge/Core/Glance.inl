    // A fitted pivot per live frame follows the animated face. Unrelated people,
    // carried goods and distant actors retain the pose authored in Blender.
    struct Landmark{V3 eyes;float yaw,tilt,size;};
    static std::optional<Landmark> identify(const Frame& f,int firstItem,float heading,float size){
        const auto& w=*f.world;
        for(size_t j=firstItem;j<f.items.size();++j){
            const auto&a=f.items[j].inst;
            if(a.expression.w<40||a.expression.y<=a.expression.x+20||
               a.expression.z<=a.expression.y+20||!a.pose.w)continue;
            // Raw motion.xyz is packed half. The final two bytes store the normal.
            const auto *data=(const uint8_t*)w.motion.contents;
            auto sample=[&](uint32_t start,uint32_t id){
                uint32_t offset=start+id;
                if((size_t(offset)+1)*8>w.motion.length)return V3{};
                __fp16 v[3];memcpy(v,data+size_t(offset)*8,6);
                return V3{float(v[0]),float(v[1]),float(v[2])};
            };
            auto vertex=[&](uint32_t id){
                V3 p=sample(a.pose.x,id)*(1-a.values.x)+sample(a.pose.y,id)*a.values.x;
                if(a.values.w>0)p=p*(1-a.values.w)+sample(a.pose.z,id)*a.values.w;
                return point(a.model,p);
            };
            V3 eyes={},jaw={};
            constexpr int N=64;V2 points[N];
            for(int l=0;l<N;l++){
                auto p=vertex(a.expression.x+(a.expression.y-a.expression.x)*(2*l+1)/(2*N));
                eyes+=p;points[l]=p.xy;
            }
            for(int l=0;l<20;l++)jaw+=vertex(a.expression.y+(a.expression.z-a.expression.y)*(2*l+1)/40);
            eyes/=float(N);jaw/=20.f;
            auto rise=eyes.z-jaw.z;
            if(rise<.036f*size||rise>.128f*size)continue;
            // Principal axis of the two eyelids, perpendicular to forward.
            V2 pca={};
            for(auto p:points){auto u=p-eyes.xy;pca+=V2{u.x*u.x-u.y*u.y,2*u.x*u.y};}
            float face=angle(pca)*.5f-PI*.5f;
            if(cosf(face-heading)<0)face+=PI;
            if(fabsf(wrap(face-heading))>1.11f)continue;
            float tilt=atan2f(.003f*size-simd_dot(eyes.xy-jaw.xy,dir(face)),rise);
            return Landmark{eyes,face,clampf(tilt,-.48f,.34f),size};
        }
        return {};
    }
    static void turnNeck(Frame&f,size_t k,Landmark l,float yawDelta,float tiltDelta){
        V3 pivot=l.eyes-vec(.080f*dir(l.yaw),.095f)*l.size;
        if(!std::isfinite(yawDelta+tiltDelta)||fabsf(yawDelta)+fabsf(tiltDelta)<.001f)return;
        for(;k<f.items.size();k++){
            auto&part=f.items[k];auto& b=part.inst;
            if(part.center.z+part.radius<pivot.z-.14f*l.size)continue;
            b.neck=b.oldNeck=vec(pivot,1.f/l.size);
            b.glance=b.oldGlance=V4{cosf(l.yaw),sinf(l.yaw),yawDelta,tiltDelta};
        }
    }
    bool speaking(const Human&h)const{
        if(page!=Dialogue||speaker!=h.role||h.role==Citizen||dist(h.p.xy)>3.54f)return false;
        if(personSpeaking>=0)return personSpeaking==h.id;
        // Several nearby sellers can share Vendor. Only the closest answers.
        for(const auto&other:crowd[era])if(&other!=&h&&other.role==h.role&&dist(other.p.xy)<dist(h.p.xy))return false;
        return true;
    }
    float mouth(const Human&h)const{
        if(!speaking(h)||phrase>=speech.size())return 0.f;
        // pageTime restarts on advancing a line. Close the lips between
        // syllable groups and after the line has elapsed, even on a long hold.
        float end=clampf(.083f*speech[phrase].words.size(),1.21f,6.8f);
        float u=pageTime,v=u*(21.1f+2.24f*sinf(h.phase))+.87f*phrase;
        float beat=clampf(.46f+.358f*sinf(v)+.153f*sinf(1.76f*v));
        float pause=ease((.917f-sinf(u*5.63f+h.phase))/.64f);
        return beat*pause*ease(u/.091f)*ease((end-u)/.24f);
    }
    void humanGlance(Frame& f,int k,const Human&h){
        if(h.health.fallen>0||h.health.hit>0||h.hostile||h.fear>0||dist(h.p.xy)>15.f)return;
        bool talk=speaking(h);
        auto station=address(h);
        bool work=station&&station->indoors;
        if(h.moving&&!talk&&h.attention<.006f&&!h.pivotAngle)return;
        auto l=identify(f,k,h.yaw,h.size);if(!l)return;
        float phase=h.phase+float(h.id%59)*.78f;
        float breath=sinf(t*1.628f+phase),curious=sinf(t*.963f+phase*1.673f);
        float weight=reception(h,false);
        if(talk&&h.role!=Keeper)weight=lerp(weight,.94f,ease(pageTime/.21f));
        if(!seesGuest(h,dist(h.p.xy)))weight=0;
        V3 target=pos+up(std::array<float,4>{1.651f,1.577f,1.699f,1.602f}[hero]);
        V3 relative=target-l->eyes;
        float a=wrap(angle(relative.xy)-l->yaw);
        float tilt=atan2f(relative.z,std::max(.38f,simd_length(relative.xy)))-l->tilt;
        float moment=talk?sinf(pageTime*6.3f)*expf(-pageTime*1.28f):0;
        bool loaded=!era&&(h.model==1||h.model==6||h.model==8)&&h.role==Citizen;
        float range=loaded?.073f:h.moving?.296f:.459f;
        // Look ahead into a turn. A pot on the crown limits both rotations.
        float lookAhead=clampf(h.pivotAngle,-.272f,.272f)*sinf(PI*h.pivot);
        float away=work?.09f:.046f;
        float yawDelta=clampf(a,-range,range)*weight+lookAhead+
            (.013f+away*(1-weight))*(.77f*curious+.23f*sinf(phase*.937f+t*2.13f));
        float nod=clampf(tilt,-.30f,.28f)*weight+.011f*breath-.045f*moment;
        if(work)nod-=.132f*(1-weight);
        if(loaded){nod*=.18f;yawDelta*=.28f;}
        turnNeck(f,k,*l,yawDelta,nod);
    }
    void leadGlance(Frame&f,int k){
        if(portraitMode){
            // The user can pause on any movement frame. Keep both eyelids
            // open for the exposure, including when entering during a blink.
            for(size_t i=k;i<f.items.size();i++)f.items[i].inst.face.x=0;
            if(lookAtLens)if(auto l=identify(f,k,yaw,1.f)){
                V3 delta=f.cam.eye-l->eyes;
                float looking=wrap(angle(delta.xy)-l->yaw);
                float weight=1.f-ease((fabsf(looking)-1.09f)/1.17f);
                float tilt=atan2f(delta.z,std::max(.16f,simd_length(delta.xy)));
                turnNeck(f,k,*l,clampf(looking*.76f,-.54f,.54f)*weight,
                         clampf((tilt-l->tilt)*.47f,-.196f,.205f)*weight);
            }
            return;
        }
        if(first||swim||flying||jump>0||attack>0||life.hit>0||life.fallen>0||combat>0||sprint)return;
        auto l=identify(f,k,yaw,1);if(!l)return;
        float looking=wrap(camYaw-yaw);
        float amount=ease((2.55f-fabsf(looking))/1.12f)*(1.f-ease(playSpeed/3.08f)*.61f);
        turnNeck(f,k,*l,clampf(looking,-.73f,.73f)*.61f*amount+.022f*sinf(t*.875f+hero*1.413f)+.013f*sinf(2.07f*t),
            clampf(pitch+.201f,-.36f,.38f)*.56f*amount+.013f*sinf(t*1.63f+.87f*hero));
    }
