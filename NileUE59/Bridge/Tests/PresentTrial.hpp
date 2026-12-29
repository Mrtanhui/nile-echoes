#pragma once
#include <mutex>
#include <cstdio>
static NSString *measuringPath=nil;
static bool measuredEnough=false;
struct TrialTimes {
    struct Record {int section,width,height;double timestamp;};
    static constexpr int scenes=6;
    std::mutex gate;
    vector<Record> frames;
    int skipped=0;
    std::atomic<int> displayed{0};
    static const char *label(int s){
        static const char *names[]={"street","drive","night","quay","sail","moon"};
        return names[s];
    }
    void add(int s,int w,int h,double t){
        if(t>0)displayed.fetch_add(1,std::memory_order_relaxed);
        if(s<0||s>=scenes)return;
        std::lock_guard<std::mutex> lock(gate);
        if(t>0)frames.push_back({s,w,h,t});else skipped++;
    }
    void report(NSString *folder){
        std::lock_guard<std::mutex> lock(gate);
        auto file=fopen([[folder stringByAppendingPathComponent:@"presented.csv"] fileSystemRepresentation],"w");
        check(file!=nullptr,"telemetry output");
        fprintf(file,"route,scene_width,scene_height,presented_time_s\n");
        std::sort(frames.begin(),frames.end(),[](auto&a,auto&b){return a.timestamp<b.timestamp;});
        int complete=0;
        for(int k=0;k<scenes;++k){
            vector<double> intervals;double first=-1,last=0;int slow=0,full=0;
            int minW=9999,maxW=0,count=0;
            for(auto&a:frames)if(a.section==k){
                fprintf(file,"%s,%d,%d,%.9f\n",label(k),a.width,a.height,a.timestamp);
                if(first<0)first=a.timestamp;
                if(a.timestamp==last)continue;
                if(last>0){double delta=1000.*(a.timestamp-last);intervals.push_back(delta);slow+=delta>25.;}
                last=a.timestamp;minW=std::min(minW,a.width);maxW=std::max(maxW,a.width);full+=a.width>=1920;count++;
            }
            if(intervals.size()<40||last-first<4)continue;
            std::sort(intervals.begin(),intervals.end());size_t n=intervals.size();
            fprintf(stderr,"RESULT %s seconds=%.3f frames=%d fps=%.3f P50=%.3f P95=%.3f P99=%.3f worst=%.3f over25=%d width=%d..%d full=%d\n",
                label(k),last-first,count,n/(last-first),intervals[n/2],intervals[(95*n-1)/100],intervals[(99*n-1)/100],intervals.back(),slow,minW,maxW,full);
            complete++;
        }
        fclose(file);fprintf(stderr,"MEASURE complete=%d presentedTimeZero=%d\n",complete,skipped);measuredEnough=complete==scenes;
    }
};
struct TrialPlayback{
    std::shared_ptr<TrialTimes> samples=std::make_shared<TrialTimes>();
    double start=0,uiTime=0;
    int current=-1,bucket=-1;
    V3 previous={};
    void before(Game&g,double t){
        if(!start)start=t;
        int k=int((t-start)/9.);
        double a=t-start-k*9.;
        if(k!=current){
            if(current>=0&&current<6)fprintf(stderr,"ROUTE %s mode=%d delta=%.3f\n",TrialTimes::label(current),g.mode,simd_distance(previous,g.pos));
            current=k;
            if(k>=6)return;
            g.pilotSpot(k==1?9:k<3?7:8);
            g.day=k==2||k==5?2:k==1||k==4?1:0;
            g.settings.quality=1;g.settings.sound=false;g.fade=0;
            if(k==1||k==4||k==5)g.tap(K::F);
            if(k==2||k==5)g.tap(K::X);
            previous=g.pos;
        }
        if(k>=6)return;
        bucket=a>=1.?k:-1;
        bool push=k==0||k==1||k==4||k==5;
        g.held[K::W]=push && a>.4 && a<7.6;
        if(k==2||k==3||k==0){
            g.camYaw=(k==3?1.91f:.22f)+(k==0?.18f:.73f)*sinf(a*.75f);g.lookRest=1.0f;
        }
    }
    void observe(id<MTLDrawable> obj,MTKView *view,int width,int height,double t){
        auto sample=samples;
        int index=measuringPath?bucket:-1;
        [obj addPresentedHandler:^(id<MTLDrawable> shown){
            sample->add(index,width,height,shown.presentedTime);
        }];
        if(uiTime==0)uiTime=t;
        if(t-uiTime>=1.25){
            double fps=sample->displayed.exchange(0)/(t-uiTime);uiTime=t;
            view.window.title=[NSString stringWithFormat:@"尼罗河回声   /   光影试玩 01     7 街道   8 河岸   9 车旁   6 驿站    ·    %.1f FPS    %d × %d",fps,width,height];
        }
    }
};
