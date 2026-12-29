// Offscreen integration test. Signals go to an isolated bridge instance,
// never to the kernel. Measure actual cooldown seconds while rendering.
#include "../Bridge/NileBridge.mm"
#include <thread>
#include <chrono>
int main(int argc,const char*argv[]) {
    @autoreleasepool {
        if(argc!=3)return 64;
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        try{
            auto folder=ns(argv[2]);
            auto save=[folder stringByAppendingPathComponent:@"TestProfile"];
            NileOptions o{argv[1],save.fileSystemRepresentation,nullptr,7,1,1,0,60,1};
            char err[1024]={};
            std::unique_ptr<NileBridge,decltype(&NileDestroy)> game(NileCreate(&o,err,sizeof(err)),NileDestroy);
            check(game!=nullptr,err);
            auto& coast=game->terrain;
            if(!coast.holding)return 77;
            auto status=coast.signals;
            // Pass local flags through the live dispatch handler's state
            // object. Never call a utility that changes system memory demand.
            double start=now(),prior=start,normal=0,ready=0;
            // Per cut, measure the wall time of driving and drawing the
            // first new scene through the GPU drain. No window or UI present.
            double entryMS[23]{};bool cached[23]{};
            int n=0,first=0,released=0,resumed=0,refills=0,route=-1,cuts=0;
            uint64_t peakBefore=0,peakAfter=0;
            bool warned=false;
            while(now()-start<69.)@autoreleasepool{
                double t=now(),elapsed=t-start;
                if(!warned&&elapsed>=2.){
                    check(status->state.load()==0&&coast.holding,"no real pressure expected");
                    status->receive(DISPATCH_MEMORYPRESSURE_WARN);
                    warned=true;
                }
                if(!normal&&elapsed>=5.){
                    check(status->state.load()==3&&!coast.holding,"expected a single synthetic warning");
                    normal=now();
                    status->receive(DISPATCH_MEMORYPRESSURE_NORMAL);
                }
                if(normal)check(status->state.load()==2,"normal signal superseded");
                int k=int(elapsed/3.);
                bool cut=k!=route;
                if(cut){route=k;++cuts;}
                NileRoute(game.get(),(k%2?7:6),float(fmod(elapsed,3.)*3.));
                int result=NileTick(game.get(),float(t-prior),1,1920,1080);
                check(result==1,"ordered update");
                prior=t;
                NileDrain(game.get());
                if(cut){entryMS[k]=1000.*(now()-t);cached[k]=coast.holding;}
                NileState s{};
                NileGetState(game.get(),&s);
                check(s.submitted==s.completed&&s.submitted==uint64_t(n+1)&&s.gpuMS>=0,"GPU receipt");
                check(s.era==1-k%2&&s.mode==(k%2?5:1),"alternating horseback and driving");
                if(!warned){++first;check(coast.holding,"cold start");}
                else if(!coast.holding){
                    check(!coast.spare[0].scene&&!coast.spare[1].scene,"cache retained during warning");
                    ++released;peakBefore=std::max(peakBefore,uint64_t(NileAllocation(game.get())));
                }else{
                    check(normal>0,"no normal event");
                    if(!ready)ready=now()-normal;
                    check(ready>=30.,"recovered too early");
                    ++resumed;
                    if(coast.spare[0].scene||coast.spare[1].scene)++refills;
                    peakAfter=std::max(peakAfter,uint64_t(NileAllocation(game.get())));
                }
                ++n;
                double remaining=t+1./60.-now();
                if(remaining>0)std::this_thread::sleep_for(std::chrono::duration<double>(remaining));
            }
            check(cuts==23&&resumed>300&&released>300&&refills>20&&ready<32.,"recovery workload");
            printf("{\"signals\":\"synthetic\",\"clock\":\"elapsed\",\"wait_s\":%.4f,"
                   "\"frames\":%d,\"normal\":%d,\"released\":%d,\"restored\":%d,\"using_cache_again\":%d,"
                   "\"crossings\":%d,\"cold_peak_bytes\":%llu,\"restored_peak_bytes\":%llu,\"entry_ms\":[",
                ready,n,first,released,resumed,refills,cuts-1,(unsigned long long)peakBefore,(unsigned long long)peakAfter);
            for(int k=1;k<=22;k++){
                check(entryMS[k]>0.&&cached[k]==(k>=12),"entry cache states");
                printf("%s%.4f",k==1?"":",",entryMS[k]);
            }
            printf("]}\n");
            return 0;
        }catch(const std::exception& e){
            fprintf(stderr,"ERROR %s\n",e.what());return 1;
        }
    }
}
