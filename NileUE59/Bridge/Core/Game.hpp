#pragma once
#include "Renderer.hpp"
#include "BoxingContacts.hpp"
#include "Diary.hpp"
#include <cmath>
#include <tuple>
#include <iomanip>
#include <sstream>
namespace K{
enum Key:int{A=0,S=1,D=2,F=3,H=4,G=5,Z=6,X=7,C=8,V=9,B=11,Q=12,W=13,E=14,R=15,Y=16,T=17,One=18,Two=19,Three=20,Four=21,Six=22,Five=23,Plus=24,Minus=27,Zero=29,NextShip=30,O=31,U=32,PrevShip=33,I=34,P=35,Return=36,L=37,J=38,K=40,N=45,M=46,Tab=48,Slash=44,Space=49,Back=51,Esc=53,Shift=56,Left=123,Right=124,Down=125,Up=126,Action=128,Block=129};
}
enum Page{Title,Playing,Dialogue,Decide,Developing,Pause,Journal,Bag,Atlas,Help,Options,Credits,Vista,Casting,Prints,Exhibition};
enum Stage{Arrival,Photo,EnterPast,Record,Market,Pottery,Seal,FirstBoat,RiverMan,Shore,House,LightLamp,Station,HelpCart,Ambush,Deliver,Evidence,Stamp,GoBack,HandOver,FinalBoat,Reflections,Family,EnterToday,Darkroom,Autograph,Hang,Finished};
enum Mode{Foot,Cab,Bike,Boat,Cart,Horse};
enum Role{Citizen,Vendor,Layla,Scribe,Taya,Hapu,Lenna,Boatman,Foreman,Driver,Raider,Weaver,RaceHost,Witness,Keeper};
enum Shape{Rest=0,Guard,Block,Jab,Cross,Hook,Hit,Fall,Recover,Ride,Greet,Small};
enum Side{Cloth,Artisan,Pharaoh,LostShip,Bandits,Race,Film,SideCount};
inline const string routes[]={"南堤大道","芦苇水上栈道","红沙谷","哈夫拉石阶","胡夫北坡"};
inline const string pyramids[]={"孟卡拉","孟卡拉","孟卡拉","哈夫拉","胡夫"};
inline const string leads[]={"卡里姆","努尔","萨米尔","玛雅"};
inline const string latin[]={"KARIM","NOUR","SAMIR","MAYA"};
inline const string modeNames[]={"步行","轿车","摩托","双桨船","双马车","骑马"};
inline const string sideNames[]={"灯下经纬","消失的工匠","法老的密令","沉没的商船","尼罗河盗贼","沙漠赛马","父亲的第二卷底片"};
inline const string titles[]={"暗房里的来电","失踪的船夫","河岸的证人","你救过的孩子","窗前留一盏灯","日落前的路","石头上没有名字","两颗星","最后一张相片","尾声"};
inline int chapter(int a){
    return a<=EnterPast?0:a<=Record?1:a<=Seal?2:a<=Shore?3:a<=LightLamp?4:a<=Ambush?5:a<=GoBack?6:a<=EnterToday?7:a<=Hang?8:9;
}
inline const string paragraphs[]={
"明早交还照相馆的钥匙。父亲留下的相袋上，系着你七岁落水那天抓住的红绳。",
"一条船丢了十二份口粮。书记员说，船夫为了一个谁也找不到的孩子跳下了水。",
"面包坊记得那个孩子，陶工认得断裂的陶牌。把两半合在一起，找出船上的印记。",
"对你而言，二十年已经过去。对船上的纳赫特而言，那孩子刚刚离开他的手。",
"莲娜每晚在窗前点一盏灯。她说，水里还会亮起另一盏。那是父亲回家的路。",
"从西驿站出发，把十二份口粮送到孟卡拉工地。水路、南堤与沙谷会在高地会合。",
"工头只记了十二份口粮。把船牌和运单对一对，找到账上漏填的那一栏。",
"带着收讫的陶片和一封小小的家书回到河边。陪纳赫特把船划回灯火亮起的地方。",
"莱拉只等了十分钟。暗房里有一张还没洗完的底片，在显影液里等着你。",
"相片已经挂好。窗前一盏灯，水中一个倒影。按 Y 可收集两岸的底片，另拍一张合照。"};
inline string fmt(float z,int digits=1){std::ostringstream o;o<<std::fixed<<std::setprecision(digits)<<z;return o.str();}
inline string meters(float d){return d>=1000?fmt(d*.001f,2)+" 公里":std::to_string(std::max(0,(int)roundf(d)))+" 米";}
inline string clockText(float s){int n=std::max(0,(int)s);return std::to_string(n/60)+":"+(n%60<10?"0":"")+std::to_string(n%60);}
inline float approach(float a,float b,float speed){return a+clampf(b-a,-speed,speed);}
inline float turn(float a,float b,float speed){return wrap(a+clampf(wrap(b-a),-speed,speed));}
inline float headingOf(Mat m){return angle(m.columns[0].xy);}
inline V3 up(float z){return V3{0,0,z};}
inline int numberKey(int k){for(int j=0;j<6;j++)if(k==std::array<int,6>{18,19,20,21,23,22}[j])return j;return -1;}
inline const V2 PhotoDoor={368.057,-220.399},Studio={368.057,-219.097},Ledger={367.559,-246.48},Bakery={383.647,-246.48},PotShop={392.32,-246.51},Loom={361.79,-246.59},HouseDoor={354.57,-246.36},Jetty={362,-224.6},Moor={359.417,-223.48},Fisher={355,-189},Lamplight={361,-214},Waystation={248.36,-239.71},Plateau={-850.87,-348.87},Tailor={394.65,-218.92},Gifts={354.57,-243.53};
struct Goal{
    string text="",hint="",verb="交谈";V2 pos={};float radius=2.85;int era=-1;Role target=Citizen;
    Goal(string t="",V2 p={},string v="交谈",string h="",float r=2.85,int e=-1,Role role=Citizen):text(t),hint(h),verb(v),pos(p),radius(r),era(e),target(role){}
};
struct Line{string name,words,art="";};
using After=std::function<void()>;
struct Wound{
    V3 push={};float hp=100,hit=0,fallen=0,lean=0,spin=0,floatZ=0,invul=0,calm=0,punch=0,cool=0;
    // Remaining time at full extension is shared by the pose mixer and hit test.
    static constexpr float peak=.244f;
    float duration=.41f,chain=0,guardFlash=0,fallYaw=0,stepIn=0;
    int hand=0;bool impact=false,fallAligned=false;
};
struct Human{
    V3 p={}; V2 a={},b={};float yaw=0,baseYaw=0,size=1,phase=0,cycle=0,speed=0,wait=0,fear=0,restMix=1,attention=0;
    int id=0,model=0,route=0,place=-1,look=0;Role role=Citizen;bool moving=false,reverse=false,hostile=false;
    // Transient presentation only, rebuilt when the population is loaded.
    float pivot=0,pivotAngle=0,noticeTime=0,welcome=0;
    Wound health;float stamina=100;
};
struct Mount{
    V3 p={};float yaw=0,speed=0,turn=0,meters=0,roll=0,stroke=0,lane=0,s=0;int path=0,sign=1;
    bool cruise=false;
};
struct Preferences{
    int fps=60;
    struct Still {int width,samples;const char* label;};
    static constexpr Still photoOptions[]={
        {1280,12,"预览"}, {2560,48,"精细"}, {3840,128,"典藏"}
    };
    int photoIndex=1;
    const Still& photo()const{return photoOptions[std::clamp(photoIndex,0,2)];}
    int quality=1;bool spareGPU=true,sound=true,showHints=true,invert=false,cameraFollow=true;float sensitivity=1,volume=.67;
};
struct Game {
    Map map;
    World* worlds[2]={};
    NSString *saveDir=nil;
    Page page=Title,returnPage=Title;
    int galleryMode=0,galleryDay=0,galleryHero=0;
    float gallerySplit=.5f;
    bool galleryClean=false;
    Stage stage=Arrival;Mode mode=Foot;
    enum ChoiceMode{StoryStart,ExploreStart,ChangeLead,Preferred};
    ChoiceMode roleIntent=StoryStart;
    int hero=0,preferred=0,roleEra=1;
    bool portraitWide=false,portraitClean=false;
    // This view is transient. It never changes the saved player or follow camera.
    bool portraitMode=false,lensClean=false,lookAtLens=true;
    float orbit=.57f,orbitHeight=.121f,orbitFov=47.f;
    int aperture=1;
    float apertureValue()const{return std::array<float,4>{1.6f,2.35f,4.f,8.f}[aperture];}
    int era=1,day=0,path=0;bool autosave=false,canLoad=false,canTour=false,playing=false,wantsExit=false,wantsFullscreen=false;
    Preferences settings;
    std::array<Mount,6> mounts;
    std::map<int,V2> traffic;
    std::map<int,float> driveVel;
    std::array<vector<Human>,2> crowd;
    std::array<bool,132> held={};
    std::array<int,SideCount> side={};
    int tracked=-1,slot=0,journalAt=0,history=0,banditKills=0;
    int loaves=0,medicine=2,routeFlags=0,assistedVia=-1;
    bool registry=false;
    string keepsake()const{
        return assistedVia==1?"桥工的双结绳":assistedVia==2?"送水人的铜哨":"石车队的通行牌";
    }
    bool helped=false,truth=false,wardrobe=false,printSeen=false,lampLit=false,duel=false,bridgePass=false,signature=false;
    float seconds=0,t=0,pageTime=0,storyTime=0,loadGuard=0,flash=0,storm=0,fade=0,stepCycle=0,lastStep=0,playSpeed=0;
    float camYaw=0,pitch=-.23f,zoom=1,lookRest=0,fadeHit=0,shake=0,attack=0,combat=0,stamina=100;
    bool first=false,flying=false,swim=false,sprint=false,blocking=false,cut=true,hideUI=false;
    float dive=0,jump=0,vz=0,airTime=0;
    V3 pos={}; float yaw=0; Wound life;
    string toast="",detail="",banner="",choiceHeading="",choiceBody="",choiceTip="",lastSaved="";
    float toastLeft=0,bannerLeft=0,saveLeft=0;
    bool stepToast=false;
    float raceTime=0,bestTime=0;bool racing=false;
    int printStep=0,wrong=0;float exposure=0;
    vector<string> labels,sounds;
    vector<Line> speech;size_t phrase=0;Role speaker=Citizen;int personSpeaking=-1;
    After after;std::function<void(int)> choose;
    vector<V2> pathfind;int leg=0;bool guided=false;
    V2 waypoint={};float blocked=0,still=0;
    V3 camSafe={};float camSpring=0;
#include "Leaf.inl"
#include "Fieldnotes.inl"
    bool renderRequest=false,albumRequest=false,renderBusy=false,saveBlend=false;
    double renderStart=0;
    int focusId=-1;float focusTime=0;
    int koCount=0,activeSide=-1;float saveTimer=0,boatTween=0,carDoor=0,sideReveal=0,ledgeTime=0;
#include "CityGrid.inl"
#include "City.inl"
#include "FleetRiver.inl"
    Game(){map.load();clearCycleFootprints(map.town[1]);}
    bool hasSave()const{return canLoad;}
    void link(World&w){worlds[w.era]=&w;if(w.era==1&&!playing&&cityCars.empty())initRides();}
    float height(V2 q)const{return map.surface(era,q);}
    V3 ground(V2 q)const{return vec(q,std::max(.004f,height(q)));}
    float dist(V2 q)const{return distance(pos.xy,q);}
    bool road()const{return mode==Cart||mode==Horse;}
    Mount& ride(){return onShip()?ship(vessel):cityActive()>=0?cityMount(cityActive()):mounts[mode];}
    const Mount& ride()const{return onShip()?ship(vessel):cityActive()>=0?cityMount(cityActive()):mounts[mode];}
    bool aboard()const{return mode!=Foot;}
    bool near(const Goal&g)const{return (g.era<0||g.era==era)&&dist(g.pos)<=g.radius;}
    int chap()const{return chapter(stage);}
    bool active()const{return page==Playing;}
    void view(Page p){portraitMode=false;page=p;slot=0;pageTime=0;held.fill(false);cut=true;}
    void sound(string s){if(settings.sound)sounds.push_back(s);}
    void notify(string a,string b="",float time=3.1){toast=a;detail=b;toastLeft=time;stepToast=false;}
    void notifyStep(string a,string b,float time=3.1){
        notify(std::move(a),std::move(b),time);stepToast=true;
    }
    void stopGuide(){guided=false;leg=0;pathfind.clear();blocked=0;}
    void tell(Role role,vector<Line> lines,After action={}){
        stopGuide();speaker=role;personSpeaking=-1;speech=std::move(lines);phrase=0;after=std::move(action);view(Dialogue);
    }
    void ask(string head,string words,vector<string> answers,std::function<void(int)> done,string tip=""){
        stopGuide();choiceHeading=head;choiceBody=words;choiceTip=tip;labels=std::move(answers);choose=std::move(done);view(Decide);
    }
    void dismiss(){
        if(page==Dialogue){
            if(++phrase<speech.size()){pageTime=0;return;}
            auto a=std::move(after);after=nullptr;view(Playing);if(a)a();
        }else if(page==Decide){
            auto a=std::move(choose);int j=slot;choose=nullptr;view(Playing);if(a)a(j);
        }
    }
    void warp(V2 p,float head,int e=-1){
        if(e>=0)era=e;
        stopGuide();mode=Foot;cityVehicle=-1;passage=0;vessel=37;flying=swim=false;dive=0;jump=vz=airTime=playSpeed=0;
        pos=ground(p);yaw=camYaw=head;pitch=-.214f;cut=true;fade=1.f;lookRest=0;first=false;
        cancelPunch();combat=0;blocking=false;focusTime=0;life.push=V3{};life.floatZ=0;
    }
    void advance(Stage s){
        // Dialogue pauses the toast timer. Retire only the old objective's hint.
        if(s!=stage&&stepToast){toast.clear();detail.clear();toastLeft=0;stepToast=false;}
        if(flotilla&&(s==FirstBoat||s==HandOver))skiffHome(s==HandOver);
        int last=chap();stage=s;if(s==FirstBoat||s==FinalBoat)reserveCrossing();tracked=-1;stopGuide();sound("tone"+std::to_string((chap()%8)+1));
        if(last!=chap()){banner=titles[chap()];bannerLeft=4.0;}
        save();
    }
    void begin(){
        auto p=settings;
        resetValues();settings=p;
        view(Playing);playing=autosave=true;
        warp(V2{340.20,-230.27},.22,1);day=0;
        initRides();
        for(int i=0;i<2;i++)if(worlds[i])initCrowd(i);
        sound("submerge");
        tell(Layla,{{"二十年前  ·  七岁","水漫过头顶。你抓住一根红绳。有人从水下托住了你。","current"},
            {"水里的声音","别慌。看着天。","current"},
            {"莱拉  ·  电话","明早就交钥匙了。我在暗房找到一个相袋，系着半截红绳。上面写着你的名字。"},
            {"你","先别拆！那根绳子的另一半……还在我这儿。我马上到。"}},
            [this]{banner=titles[0];bannerLeft=4.2;save();});
    }
    void resetValues(){
        Map cached=std::move(map);auto a=worlds[0],b=worlds[1];NSString*dir=saveDir;auto pref=settings;
        bool exists=canLoad,explore=canTour;float old=t;auto text=lastSaved;
        bool wasRendering=renderBusy,saveProject=saveBlend;double when=renderStart;
        int active=hero,defaultRole=preferred;
        *this=Game(0);hero=active;preferred=defaultRole;map=std::move(cached);worlds[0]=a;worlds[1]=b;saveDir=dir;settings=pref;canLoad=exists;canTour=explore;t=old;lastSaved=text;renderBusy=wasRendering;renderStart=when;saveBlend=saveProject;
    }
    explicit Game(int){}
#include "Journey.inl"
#include "Tales.inl"
#include "Travel.inl"
#include "Crowd.inl"
#include "Movement.inl"
#include "Controls.inl"
#include "Save.inl"
#include "Present.inl"
};
