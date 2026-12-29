// Run the same deterministic input sequence on the two Metal scene renderers.
// A single in-flight buffer and identical full-size targets exclude pacing,
// display timing, overlays and UE presentation from this particular A/B test.
static int motionTest(Renderer& renderer,Game& g,NSString* folder,int samples,int q) {
    static const char* titles[]={"street","drive","night","quay","sail","moon"};
    check(samples>=36&&samples<=1080,"motion sample count");
    auto out=fopen([[folder stringByAppendingPathComponent:@"motion.csv"] fileSystemRepresentation],"w");
    check(out!=nullptr,"motion output");
    fprintf(out,"route,label,frame,local_s,ms_cpu,ms_gpu,calls,triangles,actors,era,day,mode,first,x,y,z,speed,eye_x,eye_y,eye_z,view_x,view_y,view_z,w,h\n");
    g.showTitle();g.t=0.f;g.hero=g.preferred=0;
    for(int section=0;section<6;section++){
        g.pilotSpot(section==1?9:section<3?7:8);
#if NILE_CURRENT
        // Render-cost A/B uses original camera motion for identical views.
        // The real game's improved camera has its own comparison and capture.
        g.cameraOverLowPosts=false;
#endif
        g.day=section==2||section==5?2:section==1||section==4?1:0;
        g.settings.quality=q;g.settings.sound=false;g.fade=0;
        if(section==1||section==4||section==5)g.tap(K::F);
        if(section==2||section==5)g.tap(K::X);
        vector<double> gpu,cpu;size_t tris=0,draw=0;
        V3 start=g.pos;
#if NILE_CURRENT
        // The new runtime retains its frame while in the same era.
        Frame f(renderer.world[g.era]);
#endif
        for(int j=0;j<samples;++j)@autoreleasepool{
            const float a=9.f*j/samples,dt=9.f/samples;
            g.held[K::W]=(section==0||section==1||section==4||section==5)&&a>.4f&&a<7.6f;
            if(section==2||section==3||section==0){
                g.camYaw=(section==3?1.91f:.22f)+(section==0?.18f:.73f)*sinf(a*.75f);
                g.lookRest=1.f;
            }
            g.tick(dt);
            double before=now();
#if NILE_CURRENT
            f.rewindForTick();
#else
            Frame f(renderer.world[g.era]);
#endif
            g.present(f,dt);
            auto command=[renderer.gpu.queue commandBuffer];
            renderer.encode(f,command);
            double encoded=now();
            renderer.gpu.checkDone(command);
            double cpuMs=(encoded-before)*1000.,gpuMs=(command.GPUEndTime-command.GPUStartTime)*1000.;
            check(gpuMs>0&&command.GPUStartTime>0,"missing Metal times");
            if(a>=1.f){gpu.push_back(gpuMs);cpu.push_back(cpuMs);tris+=renderer.triangles;draw+=renderer.calls;}
            fprintf(out,"%d,%s,%d,%.6f,%.5f,%.5f,%d,%zu,%zu,%d,%d,%d,%d,%.6f,%.6f,%.6f,%.5f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%d,%d\n",section,titles[section],j,a,cpuMs,gpuMs,renderer.calls,renderer.triangles,f.items.size(),f.era,g.day,int(g.mode),int(g.first),g.pos.x,g.pos.y,g.pos.z,g.playSpeed,f.cam.eye.x,f.cam.eye.y,f.cam.eye.z,f.cam.aim.x,f.cam.aim.y,f.cam.aim.z,renderer.width,renderer.height);
            if(!getenv("NILE_NO_IMAGES")){
                for(int key=1;key<=3;key++)if(j==int((key==1?.226f:key==2?.476f:.81f)*samples)){
                    NSString* name=ns(string(titles[section])+"-"+std::to_string(key)+".png");
                    renderer.capture([folder stringByAppendingPathComponent:name]);
                }
            }
        }
        fflush(out);
        fprintf(stderr,"RUN %s frames=%d p50=%.3f p95=%.3f cpu=%.3f triangles=%zu draws=%zu mode=%d delta=%.2f\n",titles[section],int(gpu.size()),percentile(gpu,.5),percentile(gpu,.95),percentile(cpu,.5),tris/gpu.size(),draw/gpu.size(),int(g.mode),simd_distance(start,g.pos));
    }
    fclose(out);
    return 0;
}
