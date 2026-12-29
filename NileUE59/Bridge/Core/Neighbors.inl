    // Conversations optional in either time period. They do not advance a
    // chapter, mark collected evidence, start a fight or reveal the ending.
    float serviceStart=0;
    bool seesGuest(const Human&h,float d)const{
        if(d>3.48f||fabsf(pos.z-h.p.z)>.91f||flying||swim)return false;
        if(const auto *shop=address(h)){
            const auto *room=inside();
            if(shop->indoors?(!room||room->key!=shop->key):room!=nullptr)return false;
        }
        // Do not look through a door jamb, a parked vehicle, or another
        // standing person between the customer and the shopkeeper.
        if(!lineOfReach(h.p.xy,pos.xy))return false;
        if(d>.8f){
            V2 forward=(pos.xy-h.p.xy)/d;
            for(const auto&b:crowd[era]){
                if(&b==&h||b.health.fallen>0||b.p.z+1.69f*b.size<h.p.z+1.49f*h.size)continue;
                V2 v=b.p.xy-h.p.xy;float along=simd_dot(v,forward);
                if(along>.29f&&along<d-.29f&&fabsf(simd_dot(v,ortho(forward)))<.153f*b.size)return false;
            }
        }
        return true;
    }
    void attend(Human&h,float d,float dt){
        auto *shop=address(h);bool room=shop&&shop->indoors;
        bool street=h.role==Vendor||(shop&&!room);
        float bearing=wrap(angle(pos.xy-h.p.xy)-h.baseYaw);
        bool near=d<(room?3.36f:street?2.73f:3.16f)&&fabsf(bearing)<(room?1.61f:1.33f)&&seesGuest(h,d);
        if(near)h.noticeTime=std::min(h.noticeTime+dt,6.f);
        else if(d>3.56f||h.attention<.01f)h.noticeTime=0;
        float hold=(room?1.83f:street?.88f:2.34f)+.235f*sinf(h.phase);
        bool interested=near&&h.noticeTime<hold;
        // Raise the eyes first. Follow with the forearm, then let it settle
        // even if the visitor remains in front of the counter.
        h.attention=approach(h.attention,interested?1.f:0.f,dt*(interested?3.38f:1.73f));
        float target=near?ease((h.noticeTime-.18f)/.48f)*ease((hold+.29f-h.noticeTime)/.62f):0.f;
        h.welcome=approach(h.welcome,target*(room?.65f:street?.53f:.39f),dt*1.61f);
        float limit=room?.19f:street?.33f:.52f;
        float turnTo=clampf(bearing*.49f,-limit,limit)*ease(h.attention);
        h.yaw=turn(h.yaw,h.baseYaw+turnTo,dt*(room?.84f:1.37f));
    }
    float reception(const Human&h,bool gesture,bool ending=false)const{
        float v=gesture?h.welcome:h.attention;
        if(!ending&&merchant()!=&h)return v;
        float elapsed=t-serviceStart;
        if(!gesture)return lerp(v,.98f,ease(elapsed/.27f));
        float offer=.61f+.26f*ease(elapsed/.51f)*ease((1.52f-elapsed)/.77f);
        return lerp(v,offer,ease((elapsed-.109f)/.42f));
    }
    void serve(const Human&h){
        auto shop=address(h);if(!shop)return;
        struct Exchange{string name,first,second;bool food=false;};
        static const std::map<string,Exchange> entries={
            {"papyrus",{"造纸匠","先别卷。你摸摸纸的背面，横一道，竖一道。","账房爱用这种纸。墨给水泡散了，笔压下去的痕还在。"}},
            {"music",{"弦乐师","我在给这架小琴换弦。大人弹，怎么调都行，小孩儿的手可按不住。","下回你听见岸上有人弹错，先别笑。对岸会有人接着唱。"}},
            {"smith",{"铜匠","瞧这盏灯，底下多了一圈铜。","船一晃就灭，我给它添了点分量。托我修灯的姑娘拿两颗枣付的账。"}},
            {"scent",{"调香人","闻见树脂味了吗？先抹一小块在腕子上，别急着凑近。","等那股涩劲过去，剩下的味儿，跟码头上新补好的船一个样。"}},
            {"garden",{"草药师","你袖口沾的是河泥。用这把叶子搓搓，气味就散了。","篮里还有些椰枣。路上饿了，记得吃。",true}},
            {"granary",{"管仓人","这斗米刚平口。再压一压，就能多盛两把。","所以出仓前我都要当着大家的面，把斗口刮一遍。谁也别替谁吃亏。"}},
            {"fish",{"结网人","孩子一急就把结打死。瞧，留这么一小圈，指头冻僵了也解得开。","落了水，千万别把绳圈往手腕上套。抓着绳头就好。"}},
            {"carver",{"刻石匠","侧过来瞧。太阳直晒的时候，这几个字看不清。","石头背面还有一个名字。是扛它上山来的人自己刻的。"}},
            {"stars",{"观星人","夜里问路的人，总把我窗边的灯也算进星图。","我试着吹灭过一回。河面上有条小船立刻停了。从那以后我就让它亮着。"}},
            {"timber",{"木匠","这块桨板有两个手印，大的在前，小的在后。","父亲说等孩子长高了，就把旧桨改短，交给她。你说，我该从哪头锯？"}},
            {"grocery",{"杂货铺掌柜","从照相馆来的？你父亲总来买最小号的信封。","有一回我问他寄到哪儿。他翻过信封给我看，上面只画了一只船。"}},
            {"spice",{"香料商","红的是辣椒，黄的是姜黄。别拿相机凑太近，上次有人连镜头都打了个喷嚏。","这包小茴香送你。沿街卖面包的，闻一下就知道是谁配的。"}},
            {"laundry",{"洗衣店老板","那块蓝布我认得。照相馆以前拿来当背景，拍全家福用。","收起来之前，我在它背面缝了个小口袋。你父亲老找不着镜头盖。"}},
            {"cycle",{"修车师傅","这辆车的铃一直没换，听着哑，隔壁店的人倒都认得。","一听见它，照相馆门口那只猫就知道该让路了。"}},
            {"press",{"果汁摊主","石榴汁刚压好。杯底那几颗籽，嚼掉也行。","橱窗边有杯没加糖的。莱拉忙起来，能放到冰都化光。",true}},
            {"tea",{"咖啡师","往窗边坐。下午四点，玻璃上能看见对面整条街。","以前有个人天天挑这个位子。相机举了一下午，只拍了一张。",true}},
            {"hotel",{"前台阿里","大门的钥匙一共三把，客房的钥匙才挂在身后。","旧登记簿我没扔。总有人回来，想看看自己小时候写过的名字。"}},
            {"diner",{"小馆老板","热的面包我给你包在外面，凉的放里面。","要是走远路，就分成两份。一份你自己吃，一份留给路上遇到的人。",true}},
            {"record",{"唱片店老板","这面最后没录歌。把针放下去，能听见船靠岸的声音。","我小时候一直以为是唱片坏了。后来换了一张，还是在那儿响。"}},
            {"floral",{"花房主人","今天只有两枝白花。有人订了很久，一直没来取。","要是路过老相馆，帮我告诉莱拉，明天我把花送去。"}},
            {"sweet",{"糕点师","挑一块边角尝尝。边上烤得脆，蜂蜜都在里面。","我给你多放一块。街那头的暗房一关上门，谁还记得吃饭？",true}},
            {"lodge",{"住客","别急着拉窗帘。我等这道光爬到床头，等了快一小时。","你看，水面的反光扫过来，天花板上就多了一条河。"}},
            {"atlas",{"旧报摊主","这张旧地图比你的年纪还大。你找的河岸在折痕里面。","摊开一点。两张纸重叠的地方，原来有座木栈桥。"}},
            {"frame",{"装裱师","这张相纸要是裁得太齐，左下角那根线就没了。","以前我也爱裁。后来有人特意回来找我，要那一小条边。"}},
            {"silver",{"银匠","别擦掉背面那块黑。那儿压着一道旧船印，正面倒是光的。","有人喜欢把字留在背后。戴久了，只有自己知道写了什么。"}},
            {"chemist",{"药房职员","柜台底下那瓶旧药水是空的。你父亲借它当过好几回道具。","他拍东西有个习惯，先用手在画面里比一下大小，再把手拿走。"}}
        };
        static const Exchange street[]={
            {"摊主","走慢点。早市才开，卖布的还没把篷子撑起来。","沿着这排摊走，到了河边就能看见渡口。"},
            {"街坊","石阶边上有新刷的漆，绕半步。","我刚提醒过一个赶路的。这会儿街上留了一串蓝脚印。"},
            {"摊贩","屋里的货比外头多。看到敞着的门，进去看看就行。","等街灯亮起来，门口的影子都要长上一截。"},
            {"商贩","我每天开摊先数一遍绳结。少了一个，就知道昨晚风大。","那根打了双结的？是我女儿怕我记不住，特意做的记号。"}
        };
        static const Exchange quarry[]={
            {"石匠","锤子要落在白线上。偏了一指，凿下来的就是两块废料。","你也等着领饭？等记账的盖完印，我们才能拴绳收工。"},
            {"运石人","把耳朵贴在这根木头上。听见远处敲石头的声音了吧？","有一天没声了，我弟弟跑出去三十里，以为我出了事。那天我们换了木头。"},
            {"监工的帮手","这条绳我打了十二个结，工地上每人一份面包。","别跟我说一船粮少一份不算什么。少的那个也在等。"},
            {"搬运工","石橇底下得洒点水。多了陷进泥里，少了拉不动。","这壶你可以喝，留半壶给石橇。",true},
            {"凿工","高地上的石头晒得烫。手上的茧这么厚，摸久了也得缩回来。","上面那块凿着一条小鱼，儿子来看我的时候留的。"}
        };
        static const Exchange stop[]={
            {"驿站掌柜","红沙谷的风从山口下来，能把两个车辙吹成一个。","认旗子。看见红的，就知道还在路上。"},
            {"补帆人","我以前在河上补帆，现在给过路人缝帐篷。","这块布还留着晒白的水线。你站在沙子里，也能看出那年水有多高。"},
            {"旅人","前面有人喊我，我回头却没见到人。","再听了一遍才知道，是风钻进了空罐子。"},
            {"卖枣人","这一把算我的。吃的时候小心，最甜的那颗，核往往也最大。","要是遇见送水的，就说他欠我的枣钱不用还了。",true},
            {"守夜人","我爹从河口赶车回来，我就在帐边多挂一盏灯。","认灯比认星星容易。天上那几颗，大家看着都一样。"}
        };
        auto it=entries.find(shop->key);
        const Exchange& x=shop->crew?(shop->title=="石场"?quarry[h.place%5]:stop[h.place%5]):it==entries.end()?street[h.place%4]:it->second;
        const bool offer=x.food&&medicine<5;
        serviceStart=t;
        tell(Keeper,{{x.name,x.first},{x.name,x.second}},[this,offer,id=h.id]{
            // Dialogue suspends crowdTick. Transfer its last interpolation
            // weights back to the actor, including a fast skip of both lines.
            for(auto &host:crowd[era])if(host.id==id){
                host.attention=reception(host,false,true);
                host.welcome=reception(host,true,true);
                host.noticeTime=6.f;break;
            }
            if(offer&&medicine<5){medicine++;notify("收到一份口粮","按 H 恢复生命");save();}
        });
        personSpeaking=h.id;
    }

