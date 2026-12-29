    NSString *support(NSString*name)const{return [saveDir stringByAppendingPathComponent:name];}
    void configure(NSString*folder){
        saveDir=folder;NSError*err=nil;
        if(![NSFileManager.defaultManager createDirectoryAtPath:saveDir withIntermediateDirectories:YES attributes:nil error:&err]){
            fprintf(stderr,"Save folder: %s\n",err.localizedDescription.UTF8String);saveDir=nil;return;
        }
        NSDictionary *pref=[NSDictionary dictionaryWithContentsOfFile:support(@"Options.plist")];
        if([pref[@"version"] intValue]==1){
            preferred=hero=std::clamp([pref[@"hero"] intValue],0,3);
            settings.sound=[pref[@"sound"] boolValue];settings.quality=std::clamp([pref[@"quality"] intValue],0,2);
            settings.volume=clampf([pref[@"volume"] floatValue]);settings.invert=[pref[@"invert"] boolValue];
            settings.cameraFollow=[pref[@"follow"] boolValue];settings.showHints=[pref[@"hint"] boolValue];
            settings.spareGPU=!pref[@"spareGPU"]||[pref[@"spareGPU"] boolValue];
            settings.photoIndex=pref[@"photoSize"]?std::clamp([pref[@"photoSize"] intValue],0,2):1;
            int fps=[pref[@"fps"] intValue];
            settings.fps=fps==30||fps==40?fps:60;
            saveBlend=[pref[@"editable"] boolValue];settings.sensitivity=clampf([pref[@"look"] floatValue],.3,2.51);
        }
        NSDictionary *meta=[NSDictionary dictionaryWithContentsOfFile:support(@"Journey.plist")];
        canLoad=[meta[@"schema"] intValue]==3&&[meta[@"stage"] intValue]>=0&&[meta[@"stage"] intValue]<=Finished;
        NSDictionary *free=[NSDictionary dictionaryWithContentsOfFile:support(@"Explore.plist")];
        canTour=[free[@"schema"] intValue]==3&&[free[@"stage"] intValue]==Finished;
        if(canLoad)lastSaved=titles[chapter([meta[@"stage"] intValue])]+"   ·   "+clockText([meta[@"time"] floatValue]);
    }
    void savePrefs(){
        if(saveDir)[@{@"version":@1,@"hero":@(preferred),@"sound":@(settings.sound),@"quality":@(settings.quality),@"volume":@(settings.volume),
            @"invert":@(settings.invert),@"follow":@(settings.cameraFollow),@"hint":@(settings.showHints),
            @"look":@(settings.sensitivity),@"editable":@(saveBlend),@"spareGPU":@(settings.spareGPU),@"fps":@(settings.fps),
            @"photoSize":@(settings.photoIndex)} writeToFile:support(@"Options.plist") atomically:YES];
    }
    bool checkpointReady()const{return playing&&!duel&&life.fallen<=0&&!flying&&!racing;}
    bool save(bool remind=true){
        if(!saveDir||!checkpointReady())return false;
        NSMutableArray *all=[NSMutableArray new],*stories=[NSMutableArray new];
        for(auto&m:mounts)[all addObject:@{@"p":encode3(m.p),@"yaw":@(m.yaw),@"route":@(m.path),@"distance":@(m.s),@"lane":@(m.lane),@"sign":@(m.sign),@"odo":@(m.meters)}];
        for(int c:side)[stories addObject:@(c)];
        NSDictionary *d=@{@"schema":@3,@"hero":@(hero),@"stage":@(stage),@"era":@(era),@"mode":@(mode),@"p":encode3(pos),@"yaw":@(yaw),@"cam":@(camYaw),@"pitch":@(pitch),@"day":@(day),
            @"hp":@(life.hp),@"loaves":@(loaves),@"time":@(seconds),@"med":@(medicine),@"help":@(helped),@"truth":@(truth),@"cloth":@(wardrobe),
            @"photo":@(printSeen),@"lamp":@(lampLit),@"pass":@(bridgePass),@"sign":@(signature),@"path":@(path),@"routes":@(routeFlags),@"tracked":@(tracked),@"sides":stories,@"vehicles":all,@"cityFleet":citySave(),@"riverFleet":riverSave(),@"best":@(bestTime),@"swim":@(swim),
            @"assistedVia":@(assistedVia),@"registry":@(registry),@"negatives":@(negatives),@"souvenir":@(souvenir)};
        if([d writeToFile:support(autosave?@"Journey.plist":@"Explore.plist") atomically:YES]){
            if(autosave){canLoad=true;lastSaved=titles[chap()]+"   ·   "+clockText(seconds);}else canTour=true;
            if(remind)saveLeft=1.38;
            return true;
        }
        notify("保存失败","请检查磁盘空间和应用支持目录。");return false;
    }
    bool resume(bool free=false){
        if(!saveDir)return false;
        NSDictionary*d=[NSDictionary dictionaryWithContentsOfFile:support(free?@"Explore.plist":@"Journey.plist")];
        auto integer=[&](NSString*k)->int{return [d[k] intValue];};
        auto num=[&](NSString*k)->float{return [d[k] floatValue];};
        if(integer(@"schema")!=3||[d[@"vehicles"] count]!=6||[d[@"sides"] count]!=SideCount||[d[@"p"] count]!=3||integer(@"stage")<0||integer(@"stage")>Finished)return false;
        for(NSDictionary *m in d[@"vehicles"])if([m[@"p"] count]!=3||[m[@"route"] intValue]<0||[m[@"route"] intValue]>4)return false;
        resetValues();playing=true;autosave=!free;
        hero=std::clamp(integer(@"hero"),0,3);
        stage=Stage(integer(@"stage"));era=std::clamp(integer(@"era"),0,1);mode=Mode(std::clamp(integer(@"mode"),0,5));
        pos=v3(d[@"p"]);yaw=num(@"yaw");camYaw=num(@"cam");pitch=num(@"pitch");day=std::clamp(integer(@"day"),0,2);
        life.hp=clampf(num(@"hp"),1,100);loaves=integer(@"loaves");medicine=integer(@"med");seconds=num(@"time");
        helped=integer(@"help");truth=integer(@"truth");wardrobe=integer(@"cloth");printSeen=integer(@"photo");
        assistedVia=helped?std::clamp(integer(@"assistedVia"),0,2):-1;registry=integer(@"registry");
        negatives=[d[@"negatives"] unsignedLongLongValue]&((1ULL<<36)-1);
        if(lastExposure()&&d[@"souvenir"]&&integer(@"souvenir")>=0&&integer(@"souvenir")<4)souvenir=integer(@"souvenir");
        lampLit=integer(@"lamp");bridgePass=integer(@"pass");signature=integer(@"sign");swim=integer(@"swim");
        path=std::clamp(integer(@"path"),0,4);routeFlags=integer(@"routes");tracked=std::clamp(integer(@"tracked"),-1,(int)SideCount-1);bestTime=num(@"best");
        int i=0;for(NSDictionary*a in d[@"vehicles"]){
            auto&r=mounts[i++];r.p=v3(a[@"p"]);r.yaw=[a[@"yaw"] floatValue];r.path=[a[@"route"] intValue];r.s=[a[@"distance"] floatValue];
            r.lane=[a[@"lane"] floatValue];r.sign=[a[@"sign"] intValue]<0?-1:1;r.meters=[a[@"odo"] floatValue];
        }
        cityLoad(d[@"cityFleet"]);
        riverLoad(d[@"riverFleet"]);
        i=0;for(NSNumber *k in d[@"sides"]){side[i]=std::clamp(k.intValue,0,sideLength[i]);i++;}
        for(i=0;i<2;i++)if(worlds[i])initCrowd(i);
        view(Playing);fade=1;notify("旅程已继续",goal().text);
        return true;
    }
