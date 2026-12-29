#pragma once
static int pilotChecks(NSString *out){
    Renderer r;Game g;
    g.configure([out stringByAppendingPathComponent:@"Slot"]);
    for(int i:{1,0}){r.load(i);g.link(r.world[i]);}
    r.resize(1728,972);
    g.settings.quality=1;
    auto tick=[&](int n){for(int k=0;k<n;k++){g.tick(1.f/60);g.sounds.clear();}};
    g.pilotSpot(7);
    fprintf(stderr,"PILOT street start; %zu city entries, flotilla %d\n",g.cityCars.size(),int(g.flotilla));
    for(int k:{26,28,25,22}){
        g.tap(k);tick(5);
        int saved=g.day;g.tap(K::N);check(g.day==(saved+1)%3,"light cycle");
        g.tap(K::X);check(g.first,"first person");g.tap(K::X);g.day=0;
        fprintf(stderr,"ENTRY key=%d era=%d foot=(%.2f,%.2f,%.2f) nearest=%d\n",k,g.era,g.pos.x,g.pos.y,g.pos.z,g.nearestRide());
        if(k==26){
            V3 a=g.pos;g.keys(K::W);tick(45);g.keys(K::W,false);check(simd_distance(a,g.pos)>.32f,"walk");
        }else{
            g.tap(K::F);tick(5);
            fprintf(stderr,"MOUNT key=%d mode=%d vehicle=%d boat=%d\n",k,g.mode,g.cityVehicle,g.vessel);
            if(k==22){check(g.road(),"horse or cart");continue;}
            check(g.mode==(k==25?Cab:Boat),"board");
            V3 a=g.pos;g.keys(K::W);tick(90);g.keys(K::W,false);
            float moved=simd_distance(g.pos,a);
            g.keys(K::Space);tick(75);g.keys(K::Space,false);
            g.tap(K::F);if(g.aboard())g.tap(K::F);
            fprintf(stderr,"DRIVE key=%d metres=%.3f dismounted=%d\n",k,moved,int(!g.aboard()));
            check(moved>.25f&&!g.aboard(),"journey");
        }
    }
    fprintf(stderr,"PASS free roam, day/view, board, move, brake, leave\n");
    auto shot=[&](const char*code,int era,int day,V2 xy,float yaw,int role,int view){
        g.hero=role;g.freeExplore();g.warp(xy,yaw,era);g.t=7;g.day=day;g.fade=0;
        vector<double> samples;int before=r.glass.uses;
        for(int j=0;j<24;++j)@autoreleasepool{
            Frame f(r.world[era]);g.present(f,1.f/60);
            if(view==1)f.cam=Camera::look(V3{358,-228,3.4},V3{353,-211,0},76);
            if(view==2){Mat m=place(g.pos,g.yaw);f.cam=Camera::look(point(m,V3{1.32f,1.01f,1.69f}),point(m,V3{0,0,1.42f}),49);}
            if(view==3)f.cam=Camera::look(V3{340.9,-232.06,3.4},V3{336.9,-234.55,2.95},56);
            if(view==4)f.cam=Camera::look(V3{361.38,-224.52,2.12},V3{330,-209,1.1},73);
            auto cmd=[r.gpu.queue commandBuffer];r.encode(f,cmd);r.gpu.checkDone(cmd);
            if(j>=8)samples.push_back(1000*(cmd.GPUEndTime-cmd.GPUStartTime));
        }
        sort(samples.begin(),samples.end());r.capture([out stringByAppendingPathComponent:ns(string(code)+".png")]);
        fprintf(stderr,"VIEW %s gpu=%.3f peak=%.3f calls=%d triangles=%zu glass=%u\n",code,(samples[7]+samples[8])*.5,samples.back(),r.calls,r.triangles,r.glass.uses-before);
    };
    shot("street",1,0,V2{340.2f,-230.27f},.22f,0,0);
    shot("gallery",1,0,V2{367.7f,-225.6f},PI/2,1,0);
    shot("hero",1,0,V2{340.2f,-230.27f},.22f,3,2);
    shot("car",1,0,V2{337.08,-232.74},-.075f,0,3);
    shot("street-sun",1,1,V2{340.2f,-230.27f},.22f,0,0);
    shot("night",1,2,V2{367.7f,-225.6f},PI/2,1,0);
    shot("river",0,0,Jetty,PI/2,2,1);
    shot("quay",0,0,Jetty,1.91f,0,0);
    shot("river-sun",0,1,Jetty,1.91f,0,4);
    shot("quay-night",0,2,Jetty,1.91f,0,0);
    shot("stable",0,0,V2{250.69f,-238.11f},-2.99f,2,0);
    r.glass.enabled=false;
    shot("car-simple",1,0,V2{337.08,-232.74},-.075f,0,3);
    if(r.gpu.device.supportsRaytracingFromRender)check(r.glass.uses>0,"actual glass pass");
    fprintf(stderr,"PASS images and both glass paths\n");
    return 0;
}
