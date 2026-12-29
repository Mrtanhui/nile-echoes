    float stopS(int k,int route)const{
        float L=map.roads[route].length();
        return k==0?(route==1?330.f:std::min(525.f,L*.41f)):k==1?L-305:L-9;
    }
    V2 encounter(int k)const{return map.roads[path].at(stopS(k,path)).xy;}
    Goal mainGoal()const{
        switch(stage){
        case Arrival:return {"去父亲的照相馆",Studio,"和莱拉交谈","穿过马路，进入北侧照相馆",2.45,1,Layla};
        case Photo:return {"打开父亲留下的相袋",Studio,"解开红绳","看看父亲一直没洗好的那卷底片",2.2,1,Layla};
        case EnterPast:return {"让陶牌贴上照片",Studio,"把断口贴上去","按 T 对齐船纹，找水下那个人",2.3,1};
        case Record:return {"找书记员梅里查阅船册",Ledger,"询问梅里","进门问清丢失口粮的船夫是谁",2.42,0,Scribe};
        case Market:return {"去面包坊找证人",Bakery,"帮塔娅补齐口粮","塔娅亲眼见过落水的孩子",2.44,0,Taya};
        case Pottery:return {"辨认半块陶制船牌",PotShop,"拜访陶工哈普","陶工铺就在面包坊东边",2.45,0,Hapu};
        case Seal:return {"对齐船牌上的印记",PotShop,"拼合陶牌","照片背面画着船和波纹",2.45,0,Hapu};
        case FirstBoat:return {"在码头登上双桨船",Jetty,"登船","沿木栈桥走到船边，按 F 登船",4.9,0};
        case RiverMan:return {"在河心找到纳赫特",Fisher,"叫住船夫","靠近载着破渔篓的小船，慢下来交谈",7.4,0,Boatman};
        case Shore:return {"把船划回木栈桥",mode==Boat?Moor:Jetty,"靠岸下船","在栈桥旁按 F 上岸",5.45,0};
        case House:return {"去船夫家见莲娜",HouseDoor,"问候莲娜","门前挂着绳结的房子",2.45,0,Lenna};
        case LightLamp:return {"为莲娜点亮窗前的灯",HouseDoor,"点燃油灯","让父亲在河上也能看见家",2.36,0,Lenna};
        case Station:{
            Mode which=nearestRide();
            V2 point=(which==Horse||which==Cart)?mounts[which].p.xy:Waystation;
            return {"去西驿站取车或骑马",point,"上马车 / 骑马","靠近停好的载具按 F，数字 1 至 3 选送粮路线",5.4,0};
        }
        case HelpCart:
            if(path==1)return {"查看栈桥上的断索",encounter(0),"帮桥工收缆","沿青旗前进，在河心的木绞盘前停下",12,0,Driver};
            if(path==2)return {"循红旗寻找送水人",encounter(0),"查看倾斜的旗杆","进沙谷后沿红旗前进，留意风中的喊声",12,0,Driver};
            return {"赶到陷车的运石队",encounter(0),"查看陷车","沿"+routes[path]+"前行，在断轴车旁停下",12,0,Driver};
        case Ambush:return {duel?"保护口粮，击退拦路人":"越过风沙，守住口粮",encounter(1),duel?"劝退对手":"与拦路人对峙",duel?"鼠标左键出拳，右键格挡，注意体力":"靠旗帜辨认道路，靠近前方的人影",12,0,Raider};
        case Deliver:return {"把十二份口粮送至孟卡拉",Plateau,"交付口粮","停在青旗下，按 F 下车找工头",7.4,0,Foreman};
        case Evidence:return {"为纳赫特作证",Plateau,"对照船印和运单","想起七岁那年，谁先托住了你",7.6,0,Foreman};
        case Stamp:return {"把船夫的名字写进账册",Plateau,"补名并盖印","十二份已签收，核对承运人一栏",7.6,0,Foreman};
        case GoBack:return {"带收条回码头",Plateau,"随返程车队回城","在工头处可搭返程车队，也可自己驾车返回",13,0,Foreman};
        case HandOver:return {"在码头找到纳赫特",Jetty,"递交收条和家书",mode==Boat?handoverHint():"他的船就停在栈桥尽头",4.3,0,Boatman};
        case FinalBoat:return {"陪纳赫特最后划一程",Jetty,"一起登船","按 F 登船，去看水里的灯",5.7,0};
        case Reflections:return {"从河上看两颗星",Lamplight,"望向窗前的灯","靠近水面的倒影，按 E 停桨",4.45,0,Boatman};
        case Family:return {"送纳赫特回家",mode==Boat?Moor:HouseDoor,mode==Boat?"靠岸":"与父女道别",mode==Boat?"靠近自己的船位，按 F 下船":"回到点灯的那扇窗前",mode==Boat?5.45f:3.1f,0,Lenna};
        case EnterToday:return {"带着船牌回到今天",Ledger,"返回照相馆","在船册前按 T 返回现代",2.9,0};
        case Darkroom:return {"在暗房冲洗底片",Studio,"开始冲洗","完成显影、停显和定影",2.5,1,Layla};
        case Autograph:return {"替父亲写下他的名字",Studio,"题上名字","检查照片边缘的细节",2.5,1,Layla};
        // Stand just left of the frame so the default follow camera can see the empty boat.
        case Hang:return {"把相片挂回墙上",V2{367.49f,-216.84f},"挂好相片","走到里墙的空船前，把相框扶正",1.35,1,Layla};
        default:return {"自由探索",era?Studio:Ledger,"回望那条河","按 J 追踪支线，T 往返两个时代",3,era};
        }
    }
    Goal goal()const{
        if(tracked>=0&&!sideDone(tracked))return sideGoal(tracked);
        auto g=mainGoal();
        if((stage==RiverMan||stage==Reflections)&&mode!=Boat)
            return {"回到双桨船上",mounts[Boat].p.xy,"登船","按 F 回到船上",5.65,0};
        if((stage==HelpCart||stage==Ambush||stage==Deliver)&&!road()&&!duel&&!near(g)&&g.pos.x<pos.x-45){
            auto &a=mounts[Cart],&b=mounts[Horse];
            return {"登上西行载具",dist(a.p.xy)<dist(b.p.xy)?a.p.xy:b.p.xy,"上马车 / 骑马","你的载具会留在下车的地方",5.5,0};
        }
        return g;
    }
    void changeTime(){
        if(aboard()){notify("先按 F 下车或靠岸");return;}
        if(duel||racing){notify("当前遭遇结束后可以穿越");return;}
        if(stage==EnterPast&&near(mainGoal())){
            warp(V2{367.56,-241.88},-PI/2,0);day=0;sound("tone5");
            tell(Scribe,{{"西岸  ·  古王国","谁捡到了船牌？送去给梅里！他在查今早那条运粮船。"},
                {"你","河湾、栈桥……照片上那条船就在这儿。"}},
                [this]{advance(Record);});return;
        }
        if(stage==EnterToday&&near(mainGoal())){
            warp(Studio,PI/2,1);day=2;sound("tone6");
            tell(Layla,{{"莱拉","你可算开门了。才十分钟，怎么一身都是沙？","shop"},
                {"你","帮我关一下灯。爸留的这卷底片，我想再洗一张。","studio"}},
                [this]{advance(Darkroom);});return;
        }
        if(stage==Finished||(stage>=Market&&stage<=Station)||(stage>=HandOver&&stage<=FinalBoat)){
            if(era)warp(V2{367.54,-241.88},-PI/2,0);else warp(streetArrival(V2{368.06,-223.4}),PI/2,1);
            notify(era?"照相馆街  ·  现代":"河岸市集  ·  古王国","任务与物品已保留。按 T 可以回去。");
            save();return;
        }
        notify("陶牌还没有发热",stage==EnterToday||stage==EnterPast?"靠近标出的穿越地点":"推进主线后再试，或在尾声自由穿越。");
    }
    void doMain(){
        if(!near(mainGoal())){notifyStep(mainGoal().text,mainGoal().hint);return;}
        if(flying){notify("先按 Q 落地");return;}
        if(aboard()&&stage!=RiverMan&&stage!=Reflections&&stage!=Shore&&stage!=Family&&stage!=HelpCart&&stage!=Ambush&&stage!=GoBack){
            if(stage==HandOver&&mode==Boat){notify(handoverHint());return;}
            notify("先停稳，再按 F 离开载具");return;
        }
        if(aboard()){ride().cruise=false;ride().speed=0;}
        switch(stage){
        case Arrival:tell(Layla,{{"莱拉","你爸每年都洗一次这卷底片。最后洗出来的，就是里墙上那条空船。","shop"},
            {"你","我落水那天，醒来时手里只攥着这半块陶牌。你看，绳头接得上。","empty"},
            {"莱拉","袋子给你。今晚暗房还能用。","studio"}},[this]{advance(Photo);});break;
        case Photo:tell(Layla,{{"父亲的字","“要是还能回到那条河，替我问问，救你的人叫什么。”","note"},
            {"旧相片","船上没人。船边有一圈水纹。你的指尖湿了。","empty"},
            {"相片背面","父亲描了一条平底船，下面三道波纹。你手里的陶片只有半只船。","token"}},
            [this]{printSeen=true;advance(EnterPast);});break;
        case EnterPast:case EnterToday:changeTime();break;
        case Record:tell(Scribe,{{"梅里  ·  书记员","平底船，三道水纹……纳赫特的。今早他扔了桨，跳下去救孩子。"},
            {"梅里","空船撞了桥桩，船底破了。给孟卡拉的十二份面包，全泡了水。"},
            {"你","我替他补上。要拿什么回来？"},
            {"梅里","工地的收条。日落前见不到，我就得扣船。去问塔娅，她当时在岸上。"}},[this]{advance(Market);});break;
        case Market:tell(Taya,{{"塔娅  ·  面包坊","那孩子攥着根红绳。他一托，小手就不见了。纳赫特还在河里找呢。"},
            {"你","三只篮子。能凑够十二份吗？"},
            {"塔娅","这炉刚好。烫，托住篮底。"}},
            [this]{marketBaskets();});break;
        case Pottery:tell(Hapu,{{"哈普  ·  陶工","奇了。塔娅这半块的断口还刮手，你那半块怎么磨圆了？"},
            {"你","我把它带在身边，快二十年了。"},
            {"哈普","你们家过日子可真快。把两半拼起来。看好波纹，送错船可就麻烦了。","token"}},
            [this]{advance(Seal);});break;
        case Seal:sealPuzzle();break;
        case FirstBoat:case FinalBoat:case Station:notify("走近载具，按 F 登上",stage==Station?"单马和双马车都可以运送口粮":"走到木栈桥上的船边");break;
        case RiverMan:
            if(mode!=Boat){notify("登上双桨船，再靠近纳赫特");break;}
            tell(Boatman,{{"纳赫特","小心浪！别慌。看着天。"},
            {"七岁那年","这声音。掌心抵着你的左肩胛，往上一托。红绳断了。接着，爸爸才抓住你的手腕。","current"},
            {"纳赫特","劳驾，替我望望下游。有个孩子，我一松手就找不着了。"},
            {"你","孩子上岸了，我知道。给我运单吧，面包我来送。"},
            {"纳赫特","上岸了？……好。运单给你。帮我跟莲娜说一声，爹补好船就回去。","seal"}},[this]{advance(Shore);});break;
        case Shore:if(mode==Boat)notify("按 F 下船");else advance(House);break;
        case House:tell(Lenna,{{"你","你爹在补船，今晚要晚些回来。"},
            {"莲娜","那我再剪短一点灯芯，油能多撑一会儿。"},
            {"莲娜","你够得着窗台，帮我点一下。爹在河上就认这盏灯。"}},[this]{advance(LightLamp);});break;
        case LightLamp:lampLit=true;sound("tone3");tell(Lenna,{{"你","只点了一盏。你怎么在信上画了两颗星？","lamp"},
            {"莲娜","你得从河上看。信替我带给爹，回家才许拆！","note"},
            {"莲娜","送面包去吗？西驿站有马。爹说，筐子要捆紧。"}},
            [this]{
                // The grain is loaded at the station before the player leaves the house.
                if(path>2)path=0;
                if(mounts[Cart].s>98||mounts[Horse].s>98)resetStable();
                advance(Station);
            });break;
        case HelpCart:assist();break;
        case Ambush:confront();break;
        case Deliver:
            if(loaves!=12){loaves=12;notify("检查了路上的封条","十二份口粮完整。");}
            tell(Foreman,{{"伊普  ·  工头","四、八、十二。记好了，陆运。你来签个名。","bread"},
                {"你","承运人那一栏，怎么把纳赫特划掉了？"},
                {"伊普","船没到。他说救人去了。谁能证明那孩子上了岸？"},
                {"你","我能。"}},[this]{loaves=0;advance(Evidence);});break;
        case Evidence:evidencePuzzle();break;
        case Stamp:
            ask("日落前的最后一行","孟卡拉　收讫口粮十二份。\n你蘸了墨。在哪一栏补上名字，压下船印？",
                {"签收人   ·   伊普","承运人   ·   纳赫特","见证人   ·   那个落水的孩子"},[this](int i){
                    if(i!=1){notifyStep("伊普把印泥推回来","“签收是我，作证是你。还差那个该拿回船的人。”");return;}
                    string reply=assistedVia==1?"阿努托人捎话，回去坐头一辆。他给你留了座。":
                        assistedVia==2?"听，一长两短。送水人替你把车队叫住了。":
                        helped?"你拉出来的那辆车就在坡下。车夫说，这趟换他捎你。":
                        "最后一班车正好下山。拿稳收条，别蹭花了字。";
                    sound("seal");
                    tell(Foreman,{{"你  ·  落笔","承运人，纳赫特。","seal"},
                        {"伊普","我也添一句，“因救落水的孩子，改走陆路”。收条给你。梅里得把船还他了。"},
                        {"伊普",reply,"plateau"}},[this]{signature=true;day=1;advance(GoBack);});
                });break;
        case GoBack:ask("下山的车队","收条的泥印还没有干。远处，日光正从河面上退去。",{"随车队直接回码头","自己沿原路骑马或驾车返回"},[this](int i){
                if(!i){resetStable();warp(V2{361.90,-234.6},PI/2,0);advance(HandOver);}
                else {if(road()&&ride().sign>0)reverseRoad();notify("返程",road()?"按 Z 沿路返回西驿站。":"上马或上车后按 V 掉头，按 Z 沿路返回。");}
            });break;
        case HandOver:tell(Boatman,{{"纳赫特","“因救落水的孩子”……他肯信我？"},
            {"你","是我作的证。还有一封信，莲娜嘱咐你回去才能拆。"},
            {"纳赫特","我这船还漏着点儿水。借你的桨，陪我划到能看见家灯的地方吧。"}},
            [this]{day=2;dockBoat();advance(FinalBoat);});break;
        case Reflections:if(mode!=Boat){notify("先登上双桨船");break;}
            tell(Boatman,{{"你","桨停了，水里那一颗就亮了。难怪她要画两颗。"},
                {"纳赫特","你说那孩子上了岸。你知道……后来过得好吗？","stars"}},
                [this]{ask("水里的两颗星","一颗在窗前，一颗在水里。你把缠在船牌上的红绳慢慢解开。",{"把绳头放进他手里，告诉他是你","收好红绳，替那个孩子道谢"},[this](int i){
                    truth=i==0;
                    if(truth)tell(Boatman,{{"你","你托住的就是我。谢谢你，纳赫特。"},
                        {"纳赫特","莲娜编的结……我认得。"},
                        {"纳赫特","那你后来……学会游泳了吗？"},
                        {"你","学会了。这一次，换我送你回去。"}},[this]{advance(Family);});
                    else tell(Boatman,{{"你","过得很好。那孩子要我当面说声谢谢。"},
                        {"纳赫特","那就好。没白喝那一肚子水。"},
                        {"你","走吧。有人等着你回家。"}},[this]{advance(Family);});
                });});break;
        case Family:if(mode==Boat){notify("按 F 下船");break;}
            tell(Lenna,{{"莲娜","爹，我的信呢？先擦干手！"},
                {"纳赫特",truth?"看，除了信，我还带回了你编的半截绳。那孩子，今天送我回家啦。":"两颗星，一条船……明天多画个人吧。那个孩子，也平安到家了。"},
                {"莲娜",truth?"那我得添一双桨。一个人划多累呀。":"画在岸上。脚底下得是干的。"}},
                [this]{advance(EnterToday);});break;
        case Darkroom:printStep=0;exposure=0;wrong=0;view(Developing);break;
        case Autograph:ask("相片背后的题字","莱拉递来父亲的钢笔。明早交钥匙，给下一个看到相片的人留一句话吧。",{"纳赫特   ·   西岸船夫，送达口粮十二份","纳赫特   ·   救过我的人"},[this](int i){
            registry=i==0;
            tell(Layla,{{"莱拉",registry?"“十二份。”好，我把这行字抄到交接簿上。":"你爸给街坊拍了一辈子照片。轮到你，最想留的却是这一张。","portrait"},
                {"莱拉","里墙的相框，你爸把背板钉得可牢了。我帮你扶着。","studio"}},[this]{advance(Hang);});
        });break;
        case Hang:tell(Layla,{{"背板里的信  ·  父亲","“那天我抓牢了你的手腕，水下那只手才松开。”","note"},
            {"父亲","“你总问我，空船有什么好拍的。其实，爸爸想给他照一张。”","empty"},
            {"相框落在钉子上","你把信放回背板，扶正相框。船上那个人，正朝岸上看。","gallery"},
            {"你","爸，这张洗出来了。他叫纳赫特。","portrait"},
            {"次日清晨",registry?"新店主照着交接簿念道，“纳赫特，西岸船夫，送达口粮十二份。”他给相框做了块名牌。":"交钥匙时，门口的孩子问起相片。你指给孩子看。“纳赫特。他救过我。”","gallery"},
            {"河上",truth?"“莲娜，你瞧。那个学会游泳的孩子，划起船来也挺像样。”":"“莲娜，明天把灯再点早一点吧。也许还有人要过河。”","stars"}},
            [this]{day=0;advance(Finished);view(Credits);});break;
        default:
            if(era)tell(Layla,{{"相框背面",registry?"纳赫特。西岸船夫，送达口粮十二份。":"纳赫特，救过我的人。","portrait"},
                {"你",truth?"我后来常来河边游泳。见了他的照片，我总忍不住告诉他今天游了多远。":"他不知道那个孩子的名字。可是路过这里的每个人，都能念出他的。","gallery"}});
            else tell(Scribe,{{"梅里","“西岸，船夫纳赫特。口粮十二份，悉数送达。”账清了，船还给他了。","seal"}});
            break;
        }
    }
    void marketBaskets(bool retry=false){
        ask("最后一炉",retry?"塔娅把第三只篮子推过来。“两篮才八份，还差四份。你再数数？”":
            "塔娅递来三只篮子，每篮能装四份口粮。工地需要十二份。",
            {"带两篮，余下的卖掉","把三篮全部装好","请塔娅重说一遍"},[this](int i){
                if(i==0){marketBaskets(true);return;}
                if(i==2){doMain();return;}
                loaves=12;tell(Taya,{{"塔娅","这块另给你路上吃。去东边找哈普吧，我把桥下捡来的半块船牌送他那儿了。","bread"}},[this]{medicine++;advance(Pottery);});
            });
    }
    void sealPuzzle(){
        ask("破损的陶牌","左半边是船头，右半边缺失。选出与旧照片背面相同的纹样。",{"独桅船    ·    一道波纹","芦苇筏    ·    两道波纹","平底船    ·    三道波纹"},[this](int i){
            if(i!=2){notify("刻痕没有接上","再看一眼照片背面。平底船下，有三道波纹。");return;}
            tell(Hapu,{{"哈普","接上了！船主叫纳赫特。他就在木栈桥北边补船。借我的双桨船，去找他。","seal"}},[this]{dockBoat();advance(FirstBoat);});
        },"照片夹在随身的相袋里。");
    }
    void evidencePuzzle(){
        ask("把船牌按在运单上","平底船，三道水纹。船印合上了。伊普问，红绳断的那一刻，孩子记得什么？",
            {"岸上的手先攥住手腕，把人拉起来","水下的手先托住左肩胛，叫我看天","船夫扔下桨，空船撞上桥桩"},[this](int i){
            if(i!=1){notifyStep("伊普把船牌翻到断口那面",i==0?"父亲抓住手腕之前，谁托住了你？":"这是岸上看到的。想一想水下那只手。");return;}
            tell(Foreman,{{"你","他托着我的左肩胛，说，别慌，看着天。","current"},
                {"你","这半块船牌，就是我带上岸的。","seal"},
                {"伊普","……墨还没干。坐这儿，你来补他的名字，我签收。"}},[this]{advance(Stamp);});
        });
    }
    void assist(){
        if(path==1){
            ask("栈桥下的喊声","一条芦苇船横在水流里。桥工喊着“先接住孩子！”你握紧绳子，听见自己说出一句很熟悉的话。",
                {"“看着天！”把绳圈抛给孩子","让桥工稳住绞盘，自己下水","留下绳索，由桥工接应"},[this](int i){
                    helped=bridgePass=i<2;assistedVia=helped?1:-1;
                    if(helped)sound("tone5");
                    tell(Driver,{{"桥工",i==0?"接到了！孩子，抓牢绳圈！":i==1?"别急，我把你们俩一块儿拉上来。":"我这头有人接手了，你快走吧！","bridge"},
                        {"你",i==0?"原来我还记得，怎么跟一个落水的孩子说话。":i==1?"托住他的肩胛。对，就是这里。":"我回头看了一眼。桥工已经把孩子抱上来了。"},
                        {"桥工",helped?"这段双结绳你拿着。前面要是有人拦路，告诉他们，阿努平安。":"他叫阿努。有人找他，替我报个平安。"}},
                        [this]{advance(Ambush);notify("阿努已上岸",road()?"按 Z 继续赶路":"按 F 上车，再按 Z 出发");});
                });return;
        }
        if(path==2){
            ask("红旗下的送水人","风里传来一长两短的哨声。送水人靠着倒下的路标，水罐已经空了。他指向谷口，那里还有人在摸索。",
                {"把旗重新立好，让他们循旗走","分一份自己的干粮，等同伴来接他","记住哨声，去前面捎口信"},[this](int i){
                    if(i==1&&medicine==0){notify("身上没有干粮","不能动那十二份口粮。可以帮忙立旗。");return;}
                    if(i==1)--medicine;
                    helped=bridgePass=i<2;assistedVia=helped?2:-1;
                    if(helped)sound("tone5");
                    tell(Driver,{{"送水人",i==0?"哎！他们看见了！旗子得扎在背风面，下次我可记住了。":i==1?"我听见他们了。剩下这半张饼，留给我弟弟。":"前头是我弟弟。告诉他，我在第三杆红旗下。","dunes"},
                        {"送水人",helped?"拿着这只铜哨。一长两短，弟弟一听就知道是我。":"一长两短。他会认得。"}},
                        [this]{advance(Ambush);notify("风从谷口吹来",road()?"按 Z 继续赶路":"按 F 上车，再按 Z 出发");});
                });return;
        }
        ask("陷在辙里的石车","一辆装满石块的车歪在路肩。左轮快折了，车夫正拼命往外推。",
            {"卸两块石料，合力推车","把辎绳套在车轴上拉出","从另一侧绕行，先去送粮"},[this](int i){
                helped=i!=2;
                if(i==1&&!road()){helped=false;notify("身边需要一匹马或一辆马车");return;}
                assistedVia=helped?0:-1;
                bridgePass=helped;
                if(helped){medicine++;sound("tone5");}
                tell(Driver,{{"运石车夫",helped?"出来了！这块饼给你。再拿上车队的通行牌，前面就有人认得了。":"我得守着车。要是碰上找车队的人，告诉他们，左轮陷在岔路口了。"}},
                    [this]{advance(Ambush);notify("沿旗帜继续西行",road()?"按 Z 恢复巡航":"按 F 回到载具");});
            });
    }
    void confront(){
        if(duel){
            ask("拦路人","对方还挡在路中央。可以继续交手，也可以想别的办法。",{"继续交手","讲清口粮的来历，劝他们让路"},[this](int i){if(i)peace();});return;
        }
        int via=assistedVia>=0?assistedVia:path;
        string plea=via==1?"“芦苇船翻了，我儿子在上面。你从桥上来，有没有看见他？”另一人伸手拽住粮筐。":via==2?"“送水的人失踪了。要是等不到水，先把你车上的口粮留下！”":"“留下这十二份口粮。前面的人能等，困在路上的车队可等不起。”";
        string pass=via==1?(bridgePass?"出示双结绳，告诉他阿努已经上岸":"带去桥工的口信"):via==2?(bridgePass?"吹响铜哨，一长两短":"告诉他们第三杆红旗的位置"):(bridgePass?"出示车队的通行牌":"告诉他们石车陷在岔路口");
        ask("风沙里的拦路人",plea,
            {"下车迎战，保住口粮",pass,"把自己路上的干粮分给他们"},
            [this,via](int i){
                if(i==0){startDuel(false);return;}
                if(i==2&&medicine<=0){notify("干粮吃完了","可以用消息换取通行，或选择迎战。");return;}
                if(i==2)medicine--;
                if(i==1&&via==2&&bridgePass)sound("whistle");
                string response=via==1?(bridgePass?"这双结是阿努自己打的。你把他救上来了？谢谢你！":"桥工抱他上岸的？我这就去接他。多谢你捎话。"):
                    via==2?(bridgePass?"是哥哥的哨子！给送粮的让路！":"第三杆红旗。带上水，我们往回找。"):
                    bridgePass?"车队的牌！原来是你拉出了车。让路！":"岔路口，左轮……拿上撬杆，咱们去帮忙！";
                tell(Raider,{{"拦路人",i==2?"你连自己的饼都分给我了。把粮送去吧。":response}},[this]{peace();});
            });
    }
    void peace(){
        endDuel();if(stage==Ambush){advance(Deliver);notify("通往孟卡拉的道路已畅通",road()?"按 Z 继续巡航":"按 F 回到载具，Z 继续巡航");}
    }
    void printAction(){
        static const float low[]={.61,.23,.70},high[]={.86,.53,.93};
        float f=printValue();
        if(f>=low[printStep]&&f<=high[printStep]){
            sound("tone"+std::to_string(printStep+4));exposure=0;
            if(++printStep>=3){
                view(Playing);
                tell(Layla,{{"暗房里的相纸","那只空篮子旁，慢慢显出了一双赤脚。","portrait"},
                    {"莱拉","等一等，别把白边裁掉。给他写个名字吧。","portrait"}},[this]{advance(Autograph);});
            }
        }else{wrong++;exposure=0;sound("step1");}
    }
    float printValue()const{return 1.f-fabsf(fmodf(exposure/(wrong>=2?4.3f:2.3f),2.f)-1.f);}
    V2 printRange()const{
        switch(printStep){case 0:return {.61,.86};case 1:return {.23,.53};default:return {.70,.93};}
    }
    void interact(){
        if(life.fallen>0||life.hit>.14)return;
        Goal main=mainGoal();
        if(tracked>=0&&!sideDone(tracked)&&near(sideGoal(tracked))) {playSide(tracked);return;}
        if(near(main)&&stage!=Finished){doMain();return;}
        for(int i=0;i<SideCount;i++){
            if(sideDone(i)||!near(sideGoal(i))||!sideAvailable(i))continue;
            playSide(i);return;
        }
        if(near(main)){doMain();return;}
        if(!aboard()){
            Human *h=nearNpc();
            if(h){chat(*h);return;}
        }
        auto g=goal();notifyStep(g.text,g.era>=0&&g.era!=era?"按 T 穿越到另一个时代":g.hint);
    }
