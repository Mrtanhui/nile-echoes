    // Optional investigations share the world and its vehicles with the main journey.
    static constexpr std::array<int,SideCount> sideLength={4,3,2,2,2,2,3};
    bool sideDone(int i)const{return i>=0&&i<SideCount&&side[i]>=sideLength[i];}
    bool sideAvailable(int i)const{
        if(sideDone(i))return false;
        if(i==Cloth&&side[i]==0)return true;
        if(i==Film||i==Race||i==Pharaoh||i==Bandits||i==Artisan)return stage==Finished;
        if(i==LostShip)return stage==Finished||stage==House||stage==LightLamp||stage==Station;
        return (stage>=Market&&stage<=Station)||stage==Finished;
    }
    int completed()const{int k=0;for(int i=0;i<SideCount;i++)k+=sideDone(i);return k;}
    V2 khafre()const{return map.roads[3].at(map.roads[3].length()-6).xy;}
    V2 khufu()const{return map.roads[4].at(map.roads[4].length()-7).xy;}
    static constexpr V2 wreck={386,-179},arch={324,-235.6f},raceStart={252,-240.25},raidersCamp={304,-238};
    Goal sideGoal(int k)const{
        int j=side[k];
        if(sideDone(k))return {"这段旅程已完成",{},"",sideNames[k]};
        switch(k){
        case Cloth:
            if(!j)return {"裁缝店的旧布",Tailor,"接过半幅麻布","拜访现代裁缝铺",2.9,1,Weaver};
            if(j==1)return {"到古代织坊认线",Loom,"辨认经纬","在织坊问清这块布的来历",2.6,0,Weaver};
            if(j==2)return {"在家门前借一盏灯",HouseDoor,"借灯","黄昏或夜里到莲娜窗前",2.7,0,Lenna};
            return {"依照倒影重织花纹",Loom,"重织麻布","灯火之下就是水，水面映着第二盏灯",2.5,0,Weaver};
        case Artisan:
            if(!j)return {"寻找失踪的刻工",PotShop,"询问哈普","陶工铺有一枚无人来取的印章",2.78,0,Hapu};
            if(j==1)return {"沿石阶前往哈夫拉",khafre(),"查看石块上的刻痕","驿站选第 4 线，靠近高地青旗",12,0,Witness};
            return {"把刻工的消息带给哈普",PotShop,"交还印章","在路尽头可按 V 掉头，Z 巡航",3,0,Hapu};
        case Pharaoh:
            if(!j)return {"寻找封在陶罐中的密令",Ledger,"查阅密令","书记员还没解开最后一行",2.6,0,Scribe};
            return {"到胡夫北坡读出密令",khufu(),"打开封存的匣子","驿站选第 5 线，抵达胡夫北坡",12,0};
        case LostShip:
            if(!j)return {"去栈桥寻找散落的船货",Jetty,"拾起断桨","码头水手正寻找一船遗失的货物",3.5,0};
            return {"潜入河底打捞封蜡罐",wreck,"潜水打捞","乘船到达后按 F 入水，再按住 C 下潜",6.4,0};
        case Bandits:
            if(!j)return {"河岸小贩的求助",arch,"问路边商贩","一群人偷走了渡船的缆绳",3.4,0,Vendor};
            return {"找回被抢走的缆绳",raidersCamp,"与盗贼交涉","格挡后还击，或与他们谈判",6,0,Raider};
        case Race:
            if(!j)return {"在西驿站报名赛马",raceStart,"报名沙漠赛马","从西驿站沿红沙谷到孟卡拉",4.4,0,RaceHost};
            return {racing?"沿红沙谷冲线":"骑上驿站的马",racing?Plateau:mounts[Horse].p.xy,racing?"冲线":"骑马参赛",racing?"争取在 68 秒内抵达":"骑马后按 Z 启程，按住 Shift 冲刺",9,0};
        default:
            if(!j)return {"检查父亲的第二卷底片",Studio,"打开底片盒","在现代照相馆的相框后面",2.5,1,Layla};
            if(j==1)return {"在手工艺品店寻找红绳",Gifts,"取回结绳","底片边缘留着编绳的手",2.6,1,Vendor};
            return {"把红绳交给莲娜",HouseDoor,"交还红绳","按 T 回到古代，把绳头系好",2.6,0,Lenna};
        }
    }
    void sideStep(int i){
        side[i]=std::min(sideLength[i],side[i]+1);tracked=sideDone(i)?-1:i;
        sound("tone"+std::to_string(i+1));
        if(sideDone(i)){
            notify("已完成  ·  "+sideNames[i],i==Cloth?"获得蓝边亚麻披肩，按 U 穿脱":i==Race?"用时 "+fmt(bestTime)+" 秒":"记在了旅行手记里");
        }else notify(sideNames[i],sideGoal(i).text);
        save();
    }
    void playSide(int i){
        if(!sideAvailable(i)){notify("这段旅程稍后开放");return;}
        if(aboard()&&i!=LostShip){notify("按 F 离开载具后调查");return;}
        int j=side[i];
        if(i==Cloth){
            if(!j)tell(Weaver,{{"裁缝","我收过一块旧布，织法很怪。看着像两只眼睛，落在水里又成了两盏灯。"},{"裁缝","你若知道哪儿还有老式织机，能帮我问一句吗？"}},[this]{sideStep(Cloth);});
            if(j==1)tell(Weaver,{{"织工","这是西岸人家的窗帘。找一盏灯，去窗前瞧瞧。怎么织，都在河上了。"}},[this]{sideStep(Cloth);});
            if(j==2){
                if(day==0){ask("等到暮色","想看清水面的倒影，得等太阳落下去。",{"在窗边等到傍晚","等会儿再来"},[this](int n){if(!n){day=1;cut=true;playSide(Cloth);}});return;}
                tell(Lenna,{{"莲娜","一盏在上面，一盏在下面，中间是水。别把线穿错啦。","lamp"}},[this]{sideStep(Cloth);});}
            if(j==3)ask("灯下经纬","把线从上至下穿过三排经纱。",{"水纹   ·   灯火   ·   水纹","灯火   ·   水纹   ·   灯火","灯火   ·   灯火   ·   水纹"},[this](int a){
                if(a==1){wardrobe=true;sideStep(Cloth);}else notify("倒影没有对齐","水纹应该在中间。");
            });
        }else if(i==Artisan){
            if(!j)tell(Hapu,{{"哈普","刻工说要替同伴把名字都刻下来。昨夜他沿石阶去了哈夫拉，到现在还没取走印章。"}},[this]{sideStep(Artisan);selectPath(3);});
            if(j==1)tell(Witness,{{"刻工","我的手腕伤了。你能帮我把印章带回去吗？背面是所有运石人的名字。"}},[this]{sideStep(Artisan);});
            if(j==2)tell(Hapu,{{"哈普","我来烧一块能放下所有名字的陶板。只刻法老一个人的话，也太空了。"}},[this]{sideStep(Artisan);});
        }else if(i==Pharaoh){
            if(!j)tell(Scribe,{{"梅里","封泥上有四个字。我认出前三个了，‘归于建……’。盒子埋在胡夫北坡。"}},[this]{sideStep(Pharaoh);selectPath(4);});
            else ask("法老的密令","匣中是几摞工钱和一行字。钱应“归于建……”",{"造它的人","成的墓室","制文书的人"},[this](int a){
                if(a==0)tell(Scribe,{{"匣底的泥版","把工钱分给每一个建造它的人。连那个替大家打水的小伙子，也算一份。"}},[this]{medicine+=2;sideStep(Pharaoh);});
                else notify("匣子仍然锁着","仔细看，匣中是工钱。");});
        }else if(i==LostShip){
            if(!j)tell(Vendor,{{"水手","最值钱的不是那船货，是罐里的借据。封蜡上有条小鱼，应该还在河底。"}},[this]{sideStep(LostShip);});
            else if(mode==Boat||!swim||dive<.54f)notify("罐子还在水下","按 F 入水。靠近目标，按住 C 下潜再按 E。");
            else tell(Vendor,{{"捞起的封蜡罐","泥版上的债一笔也没剩。船东出航前就已经全划掉了。"}},[this]{medicine++;sideStep(LostShip);});
        }else if(i==Bandits){
            if(!j)tell(Vendor,{{"河岸商贩","船就靠一根绳拴着。那群人抢了绳，往西跑了。"}},[this]{sideStep(Bandits);});
            else if(!duel)ask("河滩上的争执","有人把缆绳绕在手上，堵住通往码头的路。",{"迎战两名盗贼","指出绳上的船印，叫来水手"},[this](int a){if(!a)startDuel(true);else sideStep(Bandits);});
            else notify("击退两名盗贼","左键出拳，右键格挡。");
        }else if(i==Race){
            if(!j)ask("沙漠赛马","红沙谷全程约 1.27 公里。骑马出发后开始计时，68 秒内冲线。",{"准备好了","下次再来"},[this](int a){if(!a){resetStable();selectPath(2);sideStep(Race);}});
            else notify("走到单马旁，按 F 骑马参赛","Shift 冲刺  ·  S 或空格刹车");
        }else{
            if(!j)tell(Layla,{{"莱拉","你爸外衣里还有一卷。每张都是同一双手，绳结越打越整齐。桌布我认得，街对面的手艺店。","note"}},[this]{sideStep(Film);});
            if(j==1)tell(Vendor,{{"手艺人","你爸拿来半截断绳，照着学了好久。最后编的这根，他说要还给人家。","token"}},[this]{sideStep(Film);});
            if(j==2)tell(Lenna,{{"莲娜",truth?"爹给我看过那半截。这根是新的！谁编的？":"跟我的结一模一样！谁编的？"},
                {"你","我爸学了好多年。来，咱们给你爹的船牌系上。","token"},
                {"莲娜","别剪，留长点。下回有人伸手，一够就能抓住。","stars"}},[this]{sideStep(Film);});
        }
    }
    #include "Neighbors.inl"
    void chat(const Human& h){
        switch(h.role){
            case Keeper:serve(h);break;
            case Taya:case Vendor:
                if(medicine<5){medicine++;notify("收到一份干粮","按 H 吃下，恢复生命。");save();}
                else tell(h.role,{{"街坊","带这么多面包，够一路吃到高地啦。"}});
                break;
            case Lenna:tell(h.role,{{"莲娜","你从河那边回来，记得找两颗星。"}});break;
            case Foreman:tell(h.role,{{"伊普","五条路都能回城。在车上按 V 调转方向就好。"}});break;
            case Scribe:tell(h.role,{{"梅里","一个名字要刻得清楚。河水一涨，什么都会磨损。"}});break;
            case Layla:tell(h.role,{{"莱拉","相片总得留个日期。人我能记住，日子可就难了。"}});break;
            case Hapu:tell(h.role,{{"哈普","新陶片亮，旧陶片润。带得时间久了，会染上你的颜色。"}});break;
            case RaceHost:tell(h.role,{{"驿站车夫","西边两面青旗之间就是马车。按 F 上车，数字选路。"}});break;
            default:tell(h.role,{{era?"街坊":"河岸人",era?"黄昏时光线最好。别错过了。":"先看看风往哪儿吹。沙谷里可没有遮蔽。"}});break;
        }
    }
