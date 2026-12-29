// Isolate and benchmark the same HUD paints. During QA compare every cached
// frame against its immediate counterpart, including the alpha of all glyphs.
#include "HUD.hpp"
#include <cstring>
#include <stdexcept>
int main(int argc,char** argv){
    if(argc<3)return 64;
    @autoreleasepool{
      try{
        root=ns(argv[1]);NSString* folder=ns(argv[2]);
        bool validate=argc>3;
        Renderer renderer;Game g;g.configure([folder stringByAppendingPathComponent:@"MirrorProfile"]);
        HUD ui,reference;
        for(int i:{1,0}){renderer.load(i);g.link(renderer.world[i]);}
        auto output=fopen([[folder stringByAppendingPathComponent:@"hud.csv"]fileSystemRepresentation],"w");
        check(output,"hud.csv");fprintf(output,"section,index,seconds,width,height,cpu_ms,reuse,mode,stamina,speed\n");
        uint64_t checked=0,differences=0;
        for(int section=0;section<(validate?10:6);++section)@autoreleasepool{
            g.pilotSpot(section==1?9:section==6?6:section<3||section>=7?7:8);
            g.day=section==2||section==5?2:section==1||section==4?1:0;
            g.settings.quality=1;g.settings.sound=false;g.fade=0;
            if(section==1||section==4||section==5)g.tap(K::F);
            if(section==2||section==5)g.tap(K::X);
            Frame f(renderer.world[g.era]);
            Tex prior=nil;
            for(int j=0;j<(section>=6?150:540);++j)@autoreleasepool{
                float a=j/60.f;
                g.held[K::W]=(section==0||section==1||section==4||section==5||section>=6)&&a>.4f&&a<7.6f;
                if(section==2||section==3||section==0||section>=6){
                    g.camYaw=(section==3?1.91f:.22f)+(section==0?.18f:.73f)*sinf(a*.75f);
                    g.lookRest=1.f;
                }
                g.tick(1.f/60);
                f.rewindForTick();g.present(f,1.f/60);
                if(j%2&&argc<5)continue;
                int w=1920,h=1080;
                if(section>=6){
                    if(section==6){w=1536;h=960;}
                    if(section==7){w=1310;h=726;}
                    if(section==8){w=2560;h=1440;}
                    if(section==9){w=j>74?1440:1222;h=j>74?900:788;}
                    g.settings.showHints=(j%64)<32;
                    g.stamina=100.f-std::fmod(a*42,100.f);
                    g.life.hp=std::max(0.f,100.f-a*47);
                    g.life.fallen=j>110?1.f:0.f;g.life.hit=(j>64&&j<90)?1.f:0.f;
                    g.banner="金字塔下";g.bannerLeft=j<50?.72f-j/80.f:0.f;
                    g.toast="欢迎来到开罗";g.toastLeft=(j>=64&&j<96)?.44f:0.f;
                    g.tracked=-1;g.stage=Stage(0);
                    g.hideUI=(j>=46&&j<52);g.saveLeft=j%54<20?1.f:0.f;
                }
                double start=now();Tex ink=ui.draw(g,renderer.gpu,f.cam,w,h);
                double dt=(now()-start)*1000;
                fprintf(output,"%d,%d,%.4f,%d,%d,%.6f,%d,%d,%.4f,%.4f\n",section,j,a,w,h,dt,int(ink==prior),int(g.mode),g.stamina,g.playSpeed);
                prior=ink;
                if(validate){
#if NILE_HUD_RETAINED
                    reference.drawImmediate(g,renderer.gpu,f.cam,w,h);
#else
                    reference.draw(g,renderer.gpu,f.cam,w,h);
#endif
                    auto left=static_cast<const unsigned char*>(ui.surface[ui.seq].contents);
                    auto right=static_cast<const unsigned char*>(reference.surface[reference.seq].contents);
                    checked+=uint64_t(w)*h;
                    for(int r=0;r<h;r++){
                        if(!memcmp(left+r*ui.stride,right+r*reference.stride,w*4))continue;
                        if(differences++<5)fprintf(stderr,"Mismatch %d, %d row %d\n",section,j,r);
                    }
                }
            }
            fflush(output);
        }
        fprintf(stderr,"Compared %llu pixels. Changed rows %llu\n",checked,differences);
        fclose(output);return differences?8:0;
      }catch(const std::exception& e){fprintf(stderr,"Failed %s\n",e.what());return 1;}
    }
}
