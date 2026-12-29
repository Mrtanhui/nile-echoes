    // Six short strips of six. Keys are stable across gallery reordering.
    // The first fifteen keys belong to the river, the rest to modern Cairo.
    struct Strip{
        string title;
        int places[6];
        string line;
    };
    static const Strip& strip(int n){
        static const Strip list[]={
            {"拿开以前",{18,35,22,14,2,0},"爸，你总爱伸手比一比大小，拍之前再把手拿开。我看着木桨上那两枚手印，忽然很想要一张你忘了把手拿开的照片。"},
            {"多出来的一份",{1,10,16,27,30,24},"你说照相馆旁边的饼店算术很差。我们明明只买两份，回家却总能拆出三份。今天我去了，还是这样。"},
            {"楼下响了两声",{4,6,11,19,23,28},"那年你骑着单车送相片，回到楼下就按两下铃。我在河边听见船碰木桩，也是两声。脚比我先动，已经往门口去了。"},
            {"相纸的边",{3,5,12,15,34,33},"我在一行小字里找到抬石头的人，又在银饰背面看见一艘小船。装裱师问我，照片的白边要不要裁。我说，先翻过来看看。"},
            {"一路闻回家",{8,9,21,29,17,7},"那间屋我本来已经记不清了。直到路过铜铺，闻见热铜、树脂和干花的味道。你修那台相机的时候，家里就是这个味。"},
            {"十二号房",{13,20,25,26,31,32},"地图上，十二号房正对着旧栈桥。灯一开，整条河就映在天花板上。我知道你那晚为什么不肯睡了。你在替一条船照路。"}
        };
        return list[n%6];
    }
    uint64_t negatives=0;
    int stripAt=0,plateAt=0,souvenir=-1;
    static int serialOf(const Diary::Place&p){return p.room<0?-1:p.room+(p.era?15:0);}
    int exposureKey()const{return strip(stripAt).places[plateAt];}
    static bool validKey(int key){return key>=0&&key<36;}
    int exposureAt(int key)const{
        if(!validKey(key))return -1;
        for(int i=0;i<archive().places.size();i++){
            const auto&p=archive().places[i];
            if(serialOf(p)==key&&p.photos.size()>3)return i;
        }
        return -1;
    }
    bool plateReady(const Diary::Place&p,int index)const{
        return [NSFileManager.defaultManager fileExistsAtPath:file(ns("Cinema/Album/"+p.photos[index].image+".jpg"))];
    }
    bool noted(int key)const{return validKey(key)&&(negatives&(1ULL<<key));}
    int countImprints()const{return __builtin_popcountll(negatives);}
    int countStrip(int i)const{int count=0;for(int key:strip(i).places)count+=noted(key);return count;}
    void locateStrip(int key){
        for(int i=0;i<6;i++)for(int j=0;j<6;j++)if(strip(i).places[j]==key){stripAt=i;plateAt=j;return;}
    }
    int roomToRead()const{
        if(!playing||aboard()||swim||flying||jump>0||life.hit>0||duel||life.fallen>0||racing||combat>0)return -1;
        const auto *room=inside();
        if(!room||(pos.y-room->door.y)*room->facing<.384f)return -1;
        return int(room-map.rooms[era].data())+(era?15:0);
    }
    bool lastExposure()const{return countImprints()==36&&stage==Finished;}
    bool canReplay()const{return souvenir>=0&&souvenir<4&&lastExposure();}
    bool canExhibit()const{return lastExposure()&&!canReplay()&&roomToRead()==18;}
    void finishAlbum(){
        bool replay=canReplay();
        if(!replay&&!canExhibit())return;
        int who=replay?souvenir:hero;
        string shot="together"+std::to_string(who);
        tell(Layla,{
            {"照相馆  ·  收工以后","莱拉把六条底片排在灯箱上。你沿着红绳数完了最后一格。","contacts"},
            {"莱拉","三十六张。拍了这么多双手，怎么偏偏少了你的？","contacts"},
            {"你","我得拿相机啊。","contacts"},
            {"莱拉","跟你爸一个说法。定时十秒，快来，拿着绳子那头！","contacts"},
            {"你","等一下，你的手还在画面里。",shot},
            {"莱拉","我一松手，绳就掉啦。",shot},
            {"第三十七张  ·  "+leads[who]+"和莱拉","这一次，谁也没把手拿开。",shot}
        },[this,who,replay]{
            if(replay)return;
            souvenir=who;
            if(save(false))notify("第三十七张","合照挂在相馆左墙。按 Y 打开随身底片，按 R 重看。",5);
        });
    }
    void openStrips(bool inspect){
        // Short preview catalogues may omit entire rooms or the close-up slide.
        for(int k=0;k<36;k++)if(exposureAt(k)<0){
            notify("这本影集未收齐房间目录","随身底片需要完整目录，已有记录会保留。");return;
        }
        int here=roomToRead();
        if(inspect&&validKey(here)){
            locateStrip(here);
            if(!noted(here)){
                negatives|=1ULL<<here;
                sound(countStrip(stripAt)==6?"tone6":"tone1");
                save(false);
            }
        }
        view(Prints);
    }
    void browseStrip(int k){
        if(k==K::Y||k==K::Esc||k==K::I){view(Playing);return;}
        if(k==K::W||k==K::Up)stripAt=(stripAt+5)%6;
        if(k==K::S||k==K::Down)stripAt=(stripAt+1)%6;
        if(k==K::A||k==K::Left)plateAt=(plateAt+5)%6;
        if(k==K::D||k==K::Right)plateAt=(plateAt+1)%6;
        if(numberKey(k)>=0)plateAt=numberKey(k);
        if(k==K::R&&canReplay()){finishAlbum();return;}
        if(k==K::Return&&canExhibit()){finishAlbum();return;}
        if(k==K::T&&lastExposure()&&!canReplay()){locateStrip(18);return;}
        if(k==K::P||k==K::F||k==K::Return||k==K::E){
            int key=exposureKey(),i=exposureAt(key);
            if(i<0)return;
            if(k==K::F&&!canVisit())return;
            if(k!=K::F&&!plateReady(archive().places[i],noted(key)?3:0))return;
            returnPage=Prints;view(Vista);photoOnly=false;panoSwitch(i);
            if(k==K::F){visit();if(page==Vista)view(Prints);return;}
            if(noted(key))setPrint(3);
        }
    }
    void stripClick(int action){
        if(action<0)return;
        if(action<6)plateAt=action;
        if(action>=10&&action<16)stripAt=action-10;
        if(action==20)browseStrip(K::Y);
        if(action==21)browseStrip(K::P);
        if(action==22)browseStrip(K::F);
        if(action==23)browseStrip(K::Return);
        if(action==24)browseStrip(K::R);
        if(action==25)browseStrip(K::T);
    }
