#pragma once
// Stand-alone, single-in-flight benchmark only. No counters in the UE app.
// Stages can overlap. Their sum does not represent frame time.

struct StageSamples {
    id<MTLCounterSampleBuffer> store=nil;
    int next=0;
    struct Phase { const char* key; int first,count; };
    vector<Phase> phases;
    FILE* log=nullptr;
    void start(id<MTLDevice> gpu,NSString* folder) {
        check([gpu supportsCounterSampling:MTLCounterSamplingPointAtStageBoundary],"stage counters unsupported");
        MTLCounterSampleBufferDescriptor* d=[MTLCounterSampleBufferDescriptor new];
        for(id<MTLCounterSet> s in gpu.counterSets)if([s.name isEqualToString:MTLCommonCounterSetTimestamp]){
            d.counterSet=s;break;
        }
        check(d.counterSet!=nil,"GPU timestamps unsupported");
        d.storageMode=MTLStorageModeShared;
        d.sampleCount=64;
        NSError* err=nil;store=[gpu newCounterSampleBufferWithDescriptor:d error:&err];
        if(err)fprintf(stderr,"Stage counter error: %s\n",err.localizedDescription.UTF8String);
        check(store!=nil,"counter allocation");
        log=fopen([[folder stringByAppendingPathComponent:@"stages.csv"] fileSystemRepresentation],"w");
        check(log,"counter file");fprintf(log,"scene,frame,stage,gpu_ms,vertex_ms,fragment_ms,compute_ms,relative_start_ms,relative_end_ms,tick_ns\n");
    }
    MTLRenderPassDescriptor* render(const char* key,MTLRenderPassDescriptor* d){
        auto a=d.sampleBufferAttachments[0];a.sampleBuffer=store;
        phases.push_back({key,next,4});
        a.startOfVertexSampleIndex=next++;a.endOfVertexSampleIndex=next++;
        a.startOfFragmentSampleIndex=next++;a.endOfFragmentSampleIndex=next++;
        return d;
    }
    id<MTLComputeCommandEncoder> compute(const char* key,id<MTLCommandBuffer> cmd){
        auto d=[MTLComputePassDescriptor computePassDescriptor];
        auto a=d.sampleBufferAttachments[0];a.sampleBuffer=store;
        phases.push_back({key,next,2});
        a.startOfEncoderSampleIndex=next++;a.endOfEncoderSampleIndex=next++;
        return [cmd computeCommandEncoderWithDescriptor:d];
    }
    id<MTLBlitCommandEncoder> copy(const char* key,id<MTLCommandBuffer> cmd){
        auto d=[MTLBlitPassDescriptor blitPassDescriptor];
        auto a=d.sampleBufferAttachments[0];a.sampleBuffer=store;
        phases.push_back({key,next,2});
        a.startOfEncoderSampleIndex=next++;a.endOfEncoderSampleIndex=next++;
        return [cmd blitCommandEncoderWithDescriptor:d];
    }
    void capture(id<MTLDevice> gpu,const char* scene,int frame,double total){
        // Resolved MTLCounterResultTimestamp values from this device are
        // already in nanoseconds. Do not convert mach_absolute_time twice.
        constexpr double unit=1.e-6;
        auto data=[store resolveCounterRange:NSMakeRange(0,next)];
        check(data.length==sizeof(MTLCounterResultTimestamp)*next,"stage sample size");
        auto times=static_cast<const MTLCounterResultTimestamp*>(data.bytes);
        uint64_t base=~0ull;
        for(int k=0;k<next;k++)if(times[k].timestamp>0)base=std::min(base,times[k].timestamp);
        auto ms=[&](int i){auto stamp=times[i].timestamp;return stamp==MTLCounterErrorValue||!stamp?-1.:(stamp-base)*unit;};
        for(auto p:phases){
            double s=ms(p.first),v=ms(p.first+1),f=p.count==4?ms(p.first+2):-1,e=p.count==4?ms(p.first+3):v;
            check(s>=0. && v>=s && e>=s && e<=total+.15,"GPU counter clock vs command duration");
            fprintf(log,"%s,%d,%s,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f,%.6f\n",scene,frame,p.key,total,p.count==4?v-s:0.,p.count==4?e-f:0.,p.count==2?v-s:0.,s,e,unit*1.e6);
        }
        next=0;phases.clear();
        if(!frame)fflush(log);
    }
    ~StageSamples(){if(log)fclose(log);}
};
