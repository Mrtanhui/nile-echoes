#pragma once
#include "Renderer.hpp"
struct StudioRender{
    NSTask *task=nil;
    NSFileHandle *log=nil;
    NSString *directory=nil,*last=nil;
    double start=0;
    static NSString* binary(){
        NSString *user=[NSHomeDirectory() stringByAppendingString:@"/Applications/Blender.app/Contents/MacOS/Blender"];
        NSString *linked=[[NSWorkspace.sharedWorkspace URLForApplicationWithBundleIdentifier:@"org.blenderfoundation.blender"] path];
        NSArray *candidates=@[@"/Applications/Blender.app/Contents/MacOS/Blender",user,
        linked?[linked stringByAppendingPathComponent:@"Contents/MacOS/Blender"]:@""];
        for(NSString*p in candidates)if([[NSFileManager defaultManager] isExecutableFileAtPath:p])return p;
        return nil;
    }
    static bool jobFile(Frame&f,NSString*directory,string name,int width,int height,int samples,bool editable,bool spareGPU=false){
        NSMutableArray *arr=[NSMutableArray arrayWithCapacity:f.items.size()];
        NSMutableArray *gesture=[NSMutableArray array],*pedal=[NSMutableArray array];
        for(auto &item:f.items){
            if(!item.visible)continue;
            auto &m=f.world->models[item.mesh];auto &b=item.inst;
            NSMutableArray *e=[NSMutableArray arrayWithObject:@(item.mesh)];
            const uint32_t pos=b.pose.x+uint32_t(m.begin);
            if(f.era&&b.pose.w&&pos>=f.world->pedalBegin){
                // Keep the base job readable by the original Blender importer.
                // The optional live-photo entry point restores the exact stroke.
                Mat base=m.pose<0?f.world->pedalPark:b.model*T(V3{.01f,0,.234f});
                NSMutableArray*transform=[NSMutableArray array];
                for(int r=0;r<3;r++)for(int c=0;c<4;c++){
                    [e addObject:@(base.columns[c][r])];[transform addObject:@(b.model.columns[c][r])];
                }
                if(m.pose>=0)[e addObjectsFromArray:@[@(m.pose),@(m.pose),@0]];
                NSData *vertices=[NSData dataWithBytes:(const uint8_t*)f.world->motion.contents+8ull*pos length:8ull*m.count];
                [pedal addObject:@[@(arr.count),transform,[vertices base64EncodedStringWithOptions:0]]];
            }else{
                for(int r=0;r<3;r++)for(int c=0;c<4;c++)[e addObject:@(b.model.columns[c][r])];
            }
            if(b.pose.w&&(!f.era||pos<f.world->pedalBegin)){
                [e addObject:@(b.pose.x+(uint32_t)m.begin)];
                [e addObject:@(b.pose.y+(uint32_t)m.begin)];
                [e addObject:@(b.values.x)];
                if(b.feet.w<-.5f)[e addObjectsFromArray:@[@(int(b.feet.x)+m.begin),@(int(b.feet.y)+m.begin),@(b.feet.z)]];
                else if(b.values.w>0)[e addObjectsFromArray:@[@(b.pose.z+(uint32_t)m.begin),@(b.values.w)]];
            }
            if(b.neck.w>0){
                [gesture addObject:@[@(arr.count),@(b.neck.x),@(b.neck.y),@(b.neck.z),@(b.neck.w),
                  @(b.glance.x),@(b.glance.y),@(b.glance.z),@(b.glance.w),@(b.face.y)]];
            }
            [arr addObject:e];
        }
        NSMutableArray *lights=[NSMutableArray new];
        for(auto&l:f.lights){
            if(l.shape.w == -4.f)continue; // matched physical area lights in Cycles
            if(l.shape.w < -1.5f){
                float peak=std::max({l.light.x,l.light.y,l.light.z,.000001f});
                NSMutableArray *source=[@[@(l.pt.x),@(l.pt.y),@(l.pt.z),@(peak*8.7f),
                                    @(l.light.x/peak),@(l.light.y/peak),@(l.light.z/peak),@(l.pt.w)] mutableCopy];
                if(l.shape.w< -2.5f)[source addObjectsFromArray:@[@(l.axis.x),@(l.axis.y),@(l.axis.z),@(l.axis.w)]];
                [lights addObject:source];
            }else [lights addObject:@[@(l.pt.x),@(l.pt.y),@(l.pt.z),@(l.light.x*8.7f)]];
        }
        NSDictionary *data=@{@"name":ns(name),@"revision":ns(f.world->revision),@"width":@(width),@"height":@(height),@"samples":@(samples),@"spareGPU":@(spareGPU),
           @"era":@(f.era),@"day":@(f.timeOfDay),@"eye":encode3(f.cam.eye),@"target":encode3(f.cam.eye+f.cam.aim*10.f),
           @"fov":@(f.cam.fov),@"items":arr,@"gesture":gesture,@"saveBlend":@(editable),@"lights":lights,@"printed":@(f.printed),@"souvenir":@(f.souvenir)};
        if(pedal.count){NSMutableDictionary *job=[data mutableCopy];job[@"pedal"]=pedal;data=job;}
        if(f.lensFocus>0.f){
            NSMutableDictionary *job=[data mutableCopy];
            job[@"lensFocus"]=@(f.lensFocus);job[@"fstop"]=@(f.lensStop);job[@"studio"]=@YES;data=job;
        }
        NSError *err=nil;
        if(![NSFileManager.defaultManager createDirectoryAtPath:directory withIntermediateDirectories:YES attributes:nil error:&err])return false;
        return [[NSJSONSerialization dataWithJSONObject:data options:0 error:&err] writeToFile:[directory stringByAppendingPathComponent:ns(name+".json")] atomically:YES];
    }
    string begin(Frame&f,NSString*gallery,int width,int height,int samples,bool editable=false,bool spareGPU=false){
        if(task)return "有一张照片正在渲染";
        NSString *blender=binary();if(!blender)return "未找到本机 Blender，请检查 Blender 5.3.1 安装位置";
        NSDateFormatter *time=[NSDateFormatter new];time.dateFormat=@"yyyy-MM-dd HH.mm.ss.SSS";
        directory=[gallery stringByAppendingPathComponent:[time stringFromDate:NSDate.date]];
        if(!jobFile(f,directory,"Nile",width,height,samples,editable,spareGPU))return "无法保存取景数据";
        last=[directory stringByAppendingPathComponent:@"Nile.png"];
        NSString *path=[directory stringByAppendingPathComponent:@"Blender.log"];
        [NSFileManager.defaultManager createFileAtPath:path contents:nil attributes:nil];
        log=[NSFileHandle fileHandleForWritingAtPath:path];
        task=[NSTask new];task.executableURL=[NSURL fileURLWithPath:blender];
        NSString *script=file(@"Blender/Photograph.py");
        if(f.era&&[NSFileManager.defaultManager fileExistsAtPath:file(@"Blender/PedalShot.py")])
            for(const auto&item:f.items)if(item.inst.pose.w&&item.inst.pose.x+uint32_t(f.world->models[item.mesh].begin)>=f.world->pedalBegin){
                script=file(@"Blender/PedalShot.py");break;
            }
        if(spareGPU)task.qualityOfService=NSQualityOfServiceUtility;
        task.arguments=@[@"-b",@"--factory-startup",@"--python-exit-code",@"1",@"-P",script,@"--",[directory stringByAppendingPathComponent:@"Nile.json"]];
        task.standardOutput=log;task.standardError=log;NSError *err=nil;
        if(![task launchAndReturnError:&err]){
            [log closeFile];log=nil;task=nil;return str(err.localizedDescription);
        }
        start=now();return "";
    }
    int checkStatus(){
        if(!task||task.isRunning)return 0;
        int result=task.terminationStatus==0&&[NSFileManager.defaultManager fileExistsAtPath:last]?1:-1;
        [log closeFile];log=nil;task=nil;return result;
    }
};
