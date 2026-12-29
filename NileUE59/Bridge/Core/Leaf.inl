    int vistaIndex=0,printIndex=0,catalogCursor=0;
    bool directory=false,photoOnly=false;
    float panoramaYaw=0,panoramaPitch=0,panoramaFOV=83;
    float photoZoom=1.f;
    V2 photoPan={};
    const Diary& archive()const{return Diary::shared();}
    const Diary::Place& location()const{return archive().places[vistaIndex];}
    const Diary::Print& print()const{return location().photos[printIndex];}
    const Diary::Place& candidate()const{return archive().places[catalogCursor];}
    const Diary::Spread& currentShelf()const{return archive().sections[directory?candidate().group:location().group];}
    int closestView()const{
        if(!playing)return 0;
        int selected=era?0:1;
        float best=1e10f;auto room=inside();
        for(int i=0;i<archive().places.size();i++){
            auto&p=archive().places[i];
            if(p.era!=era)continue;
            if(p.room>=0){
                if(room&&p.room<map.rooms[era].size()&&room==&map.rooms[era][p.room])return i;
                continue;
            }
            float diff=distance(pos.xy,p.eye.xy)+.68f*fabsf(p.eye.z-pos.z-1.6f);
            if(p.photos[0].day!=day)diff+=day==2?11.f:1.15f;
            if(diff<best){best=diff;selected=i;}
        }
        return selected;
    }
    void centerPrint(){
        panoramaYaw=0;panoramaPitch=0;panoramaFOV=location().room>=0?92.f:82.f;
        photoZoom=1;photoPan={};held.fill(false);
        if(location().key=="west7")panoramaPitch=-.082f;
        if(!printIndex&&location().room>=0)panoramaPitch=.094f;
    }
    void panoSwitch(int index){
        directory=false;vistaIndex=catalogCursor=archive().at(index);
        printIndex=0;centerPrint();
    }
    void openGuide(){
        photoOnly=false;panoSwitch(closestView());
    }
    void setPrint(int index){
        printIndex=Diary::cycle(index,(int)location().photos.size());
        photoZoom=1;photoPan={};held.fill(false);
    }
    void boundPan(){
        float edge=.5f*(1-1/photoZoom);
        photoPan.x=clampf(photoPan.x,-edge,edge);
        photoPan.y=clampf(photoPan.y,-edge,edge);
    }
    void panoDrag(float dx,float dy){
        if(directory)return;
        if(printIndex){
            photoPan+=V2{-dx*.000826f,dy*.001468f}/photoZoom;
            boundPan();return;
        }
        panoramaYaw=wrap(panoramaYaw-dx*.0038f*(panoramaFOV/83));
        panoramaPitch=clampf(panoramaPitch+dy*.0038f*(panoramaFOV/83),-1.515f,1.515f);
    }
    void panoZoom(float amount){
        if(directory)return;
        if(printIndex){photoZoom=clampf(photoZoom*expf(amount*.012f),1,3.5);boundPan();}
        else panoramaFOV=clampf(panoramaFOV-amount*.36f,33,110);
    }
    V4 exposureView(float ratio)const{
        if(directory)return V4{};
        if(printIndex)return {photoPan.x,photoPan.y,ratio,-2.f-photoZoom};
        return {panoramaYaw,panoramaPitch,tanf(panoramaFOV*PI/360.f),ratio};
    }
    void sheet(int i,int local=0){
        auto&s=archive().sections[Diary::cycle(i,(int)archive().sections.size())];
        catalogCursor=s.start+std::clamp(local,0,s.count-1);
    }
    bool canVisit()const{
        return !directory&&checkpointReady()&&!autosave&&stage==Finished&&!aboard()&&!swim&&jump<=0&&
               life.hit<=0&&life.hp>0&&combat<=0&&attack<=0&&!blocking&&boatTween<=0&&carDoor<=0;
    }
    // Drop the player on ground outside the door, never at a photographic camera
    // that may be high above a roof, inside glass, over the river or in a crowd.
    bool destination(const Diary::Place&p,V2&point,float&direction)const{
        V2 q=p.eye.xy;int e=p.era;
        direction=angle(p.aim.xy-q);
        if(p.room>=0){
            if(p.room>=map.rooms[e].size())return false;
            auto&r=map.rooms[e][p.room];
            if(r.title!=p.name)return false;
            direction=PI*.5f*r.facing;
            q=r.door-V2{0,r.facing*1.26f};
        }
        if(p.key=="west1"||p.key=="west7"){q={361.97,-225.24};direction=p.key=="west7"?-PI*.5f:PI*.5f;}
        if(p.key=="avenue34"){q={364.33,-225.76};direction=PI*.5f;}
        if(p.key=="west0")q.y=-225.8;
        auto clear=[&](V2 u){
            if(!shorePoint(e,u))return false;
            float z=surface(e,u);
            for(int j=0;j<8;j++){
                V2 a=u+.287f*dir(j*Tau/8);
                if(!shorePoint(e,a)||fabsf(surface(e,a)-z)>.246f)return false;
            }
            for(auto& h:crowd[e])if(distance(h.p.xy,u)<.824f&&fabsf(h.p.z-z)<1.75f)return false;
            if(e)return !cityOccupied(u,.45f);
            for(int i=Cab;i<=Horse;i++){
                if((i==Bike||i==Cab)!=bool(e))continue;
                if(distance(mounts[i].p.xy,u)<(i==Cart?4.95f:i==Cab?2.58f:1.68f))return false;
            }
            return true;
        };
        if(clear(q)){point=q;return true;}
        for(float rad=.21f;rad<(p.room>=0?3.48f:9.22f);rad+=.175f){
            for(int j=0;j<24;j++){
                V2 test=q+rad*dir(direction+PI+j*Tau/24.f);
                if(p.room>=0&&(test.y-map.rooms[e][p.room].door.y)*map.rooms[e][p.room].facing>-.59f)continue;
                if(clear(test)){point=test;return true;}
            }
        }
        return false;
    }
    void visit(){
        if(!canVisit())return;
        const auto&p=location();V2 target;float face;
        if(!destination(p,target,face))return;
        warp(target,face,p.era);day=print().day;
        view(Playing);returnPage=Playing;save(false);
        sound("tone4");notify(p.name,p.room>=0?"已经到门外，向前走进屋里。":"已到附近，按 P 继续翻阅相册。");
    }
    void browse(int k){
        int n=numberKey(k);if(k==26)n=6;if(k==28)n=7;
        if(k==K::P){view(returnPage);directory=false;photoOnly=false;return;}
        if(k==K::Tab||(directory&&k==K::Esc)){
            directory=!directory;catalogCursor=vistaIndex;photoOnly=false;held.fill(false);return;
        }
        auto&s=currentShelf();
        if(n>=0&&n<s.count){panoSwitch(s.start+n);return;}
        if(directory){
            int prev=catalogCursor-s.start;
            if(k==K::W||k==K::A)sheet(candidate().group-1,prev);
            if(k==K::S||k==K::D)sheet(candidate().group+1,prev);
            if(k==K::Left||k==K::Right)catalogCursor=s.start+Diary::cycle(prev+(k==K::Right?1:-1),s.count);
            if(k==K::Up||k==K::Down)catalogCursor=s.start+(prev>=4?prev-4:std::min(prev+4,s.count-1));
            if(k==K::Return||k==K::E||k==K::Space)panoSwitch(catalogCursor);
            return;
        }
        if(k==K::Esc){
            if(photoOnly)photoOnly=false;
            else if(printIndex)setPrint(0);
            else view(returnPage);
            return;
        }
        if(k==K::A||k==K::D)panoSwitch(vistaIndex+(k==K::D?1:-1));
        if(k==K::Q||k==K::W)setPrint(printIndex-1);
        if(k==K::E||k==K::S||k==K::Return)setPrint(printIndex+1);
        if(k==K::Space)photoOnly=!photoOnly;
        if(k==K::R){if(printIndex){photoZoom=1;photoPan={};}else centerPrint();}
        if(k==K::F){visit();return;}
        if(k==K::Plus||k==K::Minus)panoZoom(k==K::Plus?19:-19);
        held[k]=true;
    }
    void guideClick(int target){
        if(target<0)return;
        if(target==8){browse(K::P);return;}
        if(target==9){browse(K::Tab);return;}
        if(directory){
            if(target>=100&&target<100+archive().sections.size())sheet(target-100);
            else if(target>=0&&target<currentShelf().count)panoSwitch(currentShelf().start+target);
            return;
        }
        if(target<currentShelf().count)panoSwitch(currentShelf().start+target);
        else if(target==10)visit();
        else if(target==11)browse(K::A);
        else if(target==12)browse(K::D);
        else if(target==13)browse(K::E);
        else if(target==14)browse(K::Q);
        else if(target>=20&&target<20+location().photos.size())setPrint(target-20);
    }
