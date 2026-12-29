    vector<string> choices()const{
        switch(page){
        case Title:{
            vector<string> v={canLoad?"继续旅程":"开始旅程",canTour?"继续自由探索":"自由探索","两岸影集","旅行指南","画面与声音"};
            if(canLoad)v.push_back("重新开始主线");v.push_back("退出游戏");return v;}
        case Decide:return labels;
        case Casting:return {leads[0],leads[1],leads[2],leads[3]};
        case Pause:return {"继续旅程","任务手记","西岸地图","两岸影集","旅行指南","画面与声音","更换人物",checkpointReady()?"保存并返回标题":"返回标题…"};
        case Options:return {"画面质量","目标帧率","音效","音量","镜头灵敏度","载具镜头跟随","垂直反转","操作提示","Blender 工程","拍照渲染设备","拍照画质","切换全屏","返回"};
        case Help:return {"返回"};
        case Journal:{
            vector<string>s={"主线  ·  "+titles[chap()]};
            for(int i=0;i<SideCount;i++)s.push_back(sideNames[i]);
            return s;}
        case Bag:return {"返回"};
        case Atlas:return {routes[0],routes[1],routes[2],routes[3],routes[4],"返回"};
        case Credits:return {"在照相馆继续探索","保存并返回标题"};
        default:return {};
        }
    }
    void showTitle(){playing=false;stopGuide();view(Title);returnPage=Title;}
    void toTitle(){
        if(!playing||save(false)){showTitle();return;}
        bool ready=checkpointReady();
        string message=ready?"这次没有写入存档，请检查本机空间。":flying?"落地后就能保存。":racing?"结束比赛或下马后就能保存。":"等交手结束、站稳后再保存。";
        message+="现在退出会丢失上次保存后的进度。";
        ask(ready?"保存失败":"当前无法保存",message,{"留下继续","不保存，返回标题"},[this](int n){if(n)showTitle();});
    }
    void freeExplore(){
        resetValues();view(Playing);playing=true;autosave=false;initRides();
        for(int i=0;i<2;i++)if(worlds[i])initCrowd(i);
        stage=Finished;if(flotilla)skiffHome(true);lampLit=signature=printSeen=true;warp(V2{250.69,-238.11},-2.99,0);day=0;
        notify("自由探索  ·  单独存档","F 上车  ·  T 切换时代  ·  P 查看全景",6);
    }
    // These keys are scoped to free exploration. Story routes are untouched.
    void pilotSpot(int spot){
        int sun=day;
        freeExplore();
        if(spot==7)warp(V2{340.20f,-230.27f},.22f,1);
        if(spot==8){dockBoat();warp(Jetty,1.91f,0);}
        if(spot==9)warp(V2{337.08f,-232.74f},-.075f,1);
        if(spot==6)warp(V2{250.69f,-238.11f},-2.99f,0);
        day=sun;fade=0;cut=true;
        notify(spot==7?"开罗   /   商业街":spot==8?"尼罗河   /   旧码头":spot==9?"开罗   /   司机座旁":"吉萨   /   驿站",
               "7 街道    8 河岸    9 车旁    6 驿站      F 搭乘    N 光照    X 视角",5.3f);
    }
    // All four poses originate in the user's own exported camera takes.
    // This branch has no checkpoint and never writes an exploration or story save.
    void plateScene(int index){
        static constexpr int heroes[4]={0,2,3,1};
        hero=heroes[index];freeExplore();
        if(index==1)warp(Jetty,PI/2,0);
        else if(index==3)warp(V2{367.7f,-225.6f},PI/2,1);
        else warp(V2{340.2f,-230.27f},.22f,1);
        t=7.f;day=index==3?2:0;fade=0;cut=true;sounds.clear();
    }
    void openPlate(int index){
        if(index<0||index>=4)return;
        bool was=page==Exhibition;
        const int oldHero=was?galleryHero:hero,oldDay=was?galleryDay:day;
        const int setting=was?galleryMode:0;
        const float split=was?gallerySplit:.5f;const bool clean=was&&galleryClean;
        plateScene(index);
        playing=false;autosave=false;view(Exhibition);slot=index;
        galleryDay=oldDay;galleryHero=oldHero;galleryMode=setting;
        galleryClean=clean;gallerySplit=split;returnPage=Title;
    }
    void openPage(Page p){
        returnPage=page;view(p);
        if(p==Vista)openGuide();
        if(p==Atlas)slot=path;
        if(p==Journal)slot=tracked+1;
    }
    void chooseHero(ChoiceMode intent){
        if(intent==ChangeLead&&(aboard()||swim||flying||duel||life.fallen>0||jump>0||life.hit>0||attack>0)){
            if(page==Pause)view(Playing);
            notify("站稳后再更换人物","离开载具或结束交手后，按 0 打开人物册。");return;
        }
        returnPage=intent==ChangeLead?page:Title;roleIntent=intent;
        roleEra=intent==ExploreStart?0:intent==ChangeLead?era:1;
        portraitWide=false;portraitClean=false;
        view(Casting);slot=intent==ChangeLead?hero:preferred;
    }
    void selectHero(int n){
        auto intent=roleIntent;
        preferred=hero=std::clamp(n,0,3);savePrefs();
        if(intent==StoryStart){begin();return;}
        if(intent==ExploreStart){freeExplore();save(false);return;}
        if(intent==Preferred){view(Title);return;}
        view(Playing);first=false;cut=true;combat=0;blocking=false;
        bool written=save(false);
        notify(leads[hero],written?"已更换人物，旅程进度已保存。":"已更换人物。请在离开前检查存档。",2.54);
    }
    void soundOption(int delta){
        switch(slot){
        case 0:settings.quality=(settings.quality+delta+3)%3;cut=true;break;
        case 1:{
            const int current=settings.fps==30?0:settings.fps==40?1:2;
            settings.fps=std::array<int,3>{30,40,60}[(current+delta+3)%3];break;
        }
        case 2:settings.sound=!settings.sound;break;
        case 3:settings.volume=clampf(settings.volume+.1f*delta);break;
        case 4:settings.sensitivity=clampf(settings.sensitivity+.14f*delta,.3,2.51);break;
        case 5:settings.cameraFollow=!settings.cameraFollow;break;
        case 6:settings.invert=!settings.invert;break;
        case 7:settings.showHints=!settings.showHints;break;
        case 8:saveBlend=!saveBlend;break;
        case 9:settings.spareGPU=!settings.spareGPU;break;
        case 10:settings.photoIndex=(settings.photoIndex+delta+3)%3;break;
        case 11:wantsFullscreen=true;break;
        case 12:view(returnPage);break;
        }
        savePrefs();sound("tone1");
    }
    void accept(){
        int n=slot;
        if(page==Title){
            if(n==0){if(!canLoad)chooseHero(StoryStart);else if(!resume())ask("存档读取失败","当前存档格式不完整。可以返回标题，或进入临时探索。",{"返回标题","自由探索"},[this](int n){if(n)chooseHero(ExploreStart);else view(Title);});}
            else if(n==1){
                if(canTour)ask("自由探索","这段旅程单独存档。按 T 可以穿越，按 J 可以追踪七段支线。",{"继续上次探索","从西驿站重新探索","返回标题"},
                    [this](int j){if(j==0){if(!resume(true))view(Title);}else if(j==1)chooseHero(ExploreStart);else view(Title);});
                else chooseHero(ExploreStart);
            }
            else if(n==5&&canLoad)ask("开启新旅程","继续会用新进度替换《两颗星》的主线存档。自由探索和原试玩版存档保持不变。",{"先回标题","开始新主线"},[this](int j){if(j)chooseHero(StoryStart);else view(Title);});
            else if(n==2)openPage(Vista);
            else if(n==3)openPage(Help);
            else if(n==4)openPage(Options);
            else wantsExit=true;
        }else if(page==Casting){selectHero(n);
        }else if(page==Pause){
            if(n==0)view(Playing);else if(n==1)openPage(Journal);else if(n==2)openPage(Atlas);else if(n==3)openPage(Vista);else if(n==4)openPage(Help);else if(n==5)openPage(Options);else if(n==6)chooseHero(ChangeLead);else toTitle();
        }else if(page==Dialogue||page==Decide)dismiss();
        else if(page==Journal){
            if(n>0&&!sideAvailable(n-1)){
                if(sideDone(n-1))return;
                if(n==Cloth+1&&side[Cloth]>0)notify("先推进主线，等陶牌再次发热");else notify("继续主线后解锁");return;
            }
            tracked=n-1;stopGuide();view(Playing);notify(tracked<0?"主线  ·  "+titles[chap()]:sideNames[tracked],goal().text);save();
        }else if(page==Credits){if(n)toTitle();else{view(Playing);tracked=-1;notify("自由探索","T 往返两个时代  ·  J 选择七段支线",6);}}
        else if(page==Options)soundOption(1);
        else if(page==Atlas){
            if(n<5){
                bool same=n==path&&(!road()||ride().path==n);
                view(Playing);
                if(same&&!facingStationAtStop())notify(routes[path]+"  ·  "+pyramids[path],"按 B 可查看当前路线");
                else selectPath(n);
            }
            else view(returnPage);
        }else if(page==Developing)printAction();
        else if(page==Help||page==Bag)view(returnPage);
    }
    float lastEAt=-1.f;
    void keys(int k,bool down=true){
        if(k<0||k>=held.size())return;
        if(page==Playing){
            if(k==118||(portraitMode&&k==K::Esc)){
                if(!down)return;
                if(!portraitMode&&(aboard()||flying||swim||duel||combat>0||jump>.01f||life.fallen>0)){
                    notify("请在平地上停下脚步","步行时按 F4 拍摄人像");return;
                }
                portraitMode=!portraitMode;
                if(portraitMode){orbit=.57f;orbitHeight=.121f;orbitFov=47.f;aperture=1;lensClean=false;lookAtLens=true;}
                held.fill(false);toastLeft=0;cut=true;return;
            }
            if(portraitMode&&k!=K::M&&k!=K::L&&k!=K::N){
                if(k==K::Left||k==K::Right||k==K::Up||k==K::Down){held[k]=down;return;}
                if(down){
                    if(k==K::Space||k==K::O)lensClean=!lensClean;
                    if(k==K::Tab)aperture=(aperture+1)%4;
                    if(k==K::G){lookAtLens=!lookAtLens;cut=true;}
                    if(k==K::Plus||k==K::Minus)orbitFov=clampf(orbitFov+(k==K::Plus?-3.f:3.f),35.f,69.f);
                }
                return;
            }
        }
        if(down&&page==Playing&&playing&&!autosave&&stage==Finished&&!renderBusy&&!duel&&life.fallen<=0){
            if(k==26||k==28||k==25||k==22){pilotSpot(k==26?7:k==28?8:k==25?9:6);return;}
        }
        if(!down){held[k]=false;return;}
        // Fast dialogue taps must not accept a new default choice. Navigating
        // or using any other key ends the sequence immediately.
        bool repeatE=k==K::E&&t-lastEAt<.22f;
        lastEAt=k==K::E?t:-1.f;
        if(repeatE&&playing&&page==Decide&&slot==0)return;
        int index=numberKey(k);
        if(page==Title&&k==K::V){openPlate(0);return;}
        if(page==Exhibition){
            if(k==K::Esc||k==K::V){hero=galleryHero;day=galleryDay;showTitle();return;}
            if(k==K::Tab||k==K::Return||k==K::E){galleryMode=(galleryMode+1)%3;cut=true;}
            else if(k==K::Space||k==K::O)galleryClean=!galleryClean;
            else if(k==K::Left||k==K::A||k==K::Up)openPlate((slot+3)%4);
            else if(k==K::Right||k==K::D||k==K::Down)openPlate((slot+1)%4);
            else if(index>=0&&index<4)openPlate(index);
            return;
        }
        if(page==Casting){
            if(k==K::V){portraitWide=!portraitWide;portraitClean=false;return;}
            if(portraitWide){
                if(k==K::Esc||k==K::Zero||k==K::Return||k==K::E){portraitWide=false;return;}
                if(k==K::Space||k==K::O)portraitClean=!portraitClean;
                if(k==K::Left||k==K::A||k==K::Up)slot=(slot+3)%4;
                if(k==K::Right||k==K::D||k==K::Down)slot=(slot+1)%4;
                if(index>=0&&index<4)slot=index;
                return;
            }
            if(k==K::Esc||k==K::Zero){view(returnPage);return;}
            if(k==K::T){roleEra=1-roleEra;sound("tone1");return;}
            if(k==K::Left||k==K::A||k==K::Up||k==K::W)slot=(slot+3)%4;
            if(k==K::Right||k==K::D||k==K::Down||k==K::S)slot=(slot+1)%4;
            if(index>=0&&index<4)slot=index;
            if(k==K::Return||k==K::Space||k==K::E||k==K::Action)accept();
            return;
        }
        if(k==K::Zero&&(page==Title||page==Playing||page==Pause)){
            chooseHero(page==Title?Preferred:ChangeLead);return;
        }
        if(page==Vista){browse(k);return;}
        if(page==Prints){browseStrip(k);return;}
        if(k==K::Y&&(page==Playing||page==Bag||page==Pause)){
            openStrips(page==Playing);return;
        }
        if(k==K::P&&(page==Playing||page==Pause||page==Title)){openPage(Vista);return;}
        if(page==Playing){
            // A stop and a dismount require separate presses, even for non-AppKit callers.
            if(k==K::F&&held[k])return;
            held[k]=true;
            if(k==K::Esc){view(Pause);return;}
            if(k==K::J||k==K::Tab){openPage(Journal);return;}
            if(k==K::B){openPage(Atlas);return;}
            if(k==K::I){openPage(Bag);return;}
            if(k==K::K||k==K::Slash){openPage(Help);return;}
            if(k==K::O){hideUI=!hideUI;return;}
            if(k==K::M){
                if(renderBusy)notify("Blender 正在渲染","结束后按 L 打开本地相册。");
                else renderRequest=true;
                return;
            }
            if(k==K::L){albumRequest=true;return;}
            if(life.fallen>0)return;
            if(k==K::NextShip||k==K::PrevShip)pickShip(k==K::NextShip?1:-1);
            else if(k==K::F)mountOrLeave();
            else if(k==K::E)interact();
            else if(k==K::G)guide();
            else if(k==K::Z)cruise();
            else if(k==K::V)reverseRoad();
            else if(k==K::X){first=!first;pitch=first?-.058f:-.231f;cut=true;notify(first?"第一视角":"跟随视角","按 X 切换",1.16);}
            else if(k==K::T)changeTime();
            else if(k==K::Q)flight();
            else if(k==K::R)recover();
            else if(k==K::N){day=(day+1)%3;cut=true;notify(day==0?"日光":day==1?"日落":"月夜","按 N 切换光照",1.73);}
            else if(k==K::U){if(sideDone(Cloth)){wardrobe=!wardrobe;save();}else notify("完成「灯下经纬」后可更换装束");}
            else if(k==K::Action)punch();
            else if(k==K::Space&&!flying&&!aboard()&&!swim&&jump<=0&&life.hit<=0){vz=4.41;airTime=0;}
            else if(k==K::H){
                if(!medicine)notify("干粮用完了","去找面包坊的店主。");
                else if(life.hp>=99.9)notify("当前生命值已满");
                else{medicine--;life.hp=std::min(100.f,life.hp+45);sound("tone4");notify("吃了一份干粮","生命恢复至 "+std::to_string(int(life.hp)));save(false);}
            }
            else if(index>=0&&index<5){
                if(era||(!road()&&dist(Waystation)>12.f)){if(index<3){day=index;cut=true;}else notify("在驿站可以选择路线");}
                else selectPath(index);
            }
            return;
        }
        if(page==Dialogue){if(k==K::Space||k==K::E||k==K::Return||k==K::Action)dismiss();return;}
        if(page==Developing){
            if(k==K::Esc)view(Playing);
            if(k==K::Space||k==K::E||k==K::Return||k==K::Action)printAction();
            return;
        }
        if(k==K::Esc||((k==K::J||k==K::Tab)&&page==Journal)||(k==K::B&&page==Atlas)||(k==K::I&&page==Bag)||((k==K::K||k==K::Slash)&&page==Help)){
            if(page==Pause)view(Playing);
            else if(page==Decide){choose=nullptr;view(playing?Playing:Title);}
            else if(page==Credits)view(Playing);
            else if(page!=Title)view(returnPage);return;
        }
        if(k==K::L&&(page==Title||page==Pause)){albumRequest=true;return;}
        if(k==K::G&&page==Title){if(!canTour||!resume(true)){hero=preferred;freeExplore();}return;}
        if(k==K::F&&page==Title){wantsFullscreen=true;return;}
        int total=int(choices().size());
        if(total<=0)return;
        if(k==K::W||k==K::Up)slot=(slot+total-1)%total;
        if(k==K::S||k==K::Down)slot=(slot+1)%total;
        if(index>=0&&index<total&&(page==Decide||page==Atlas)){slot=index;accept();return;}
        if(page==Options&&(k==K::Left||k==K::Right||k==K::A||k==K::D))soundOption(k==K::Left||k==K::A?-1:1);
        if(k==K::E||k==K::Space||k==K::Return||k==K::Action)accept();
    }
    void tap(int k){keys(k);keys(k,false);}
