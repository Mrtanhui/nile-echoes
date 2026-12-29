#pragma once
#include "MetalSupport.hpp"
// Decode local Cycles sequences in presentation order. No network or sound player.
// Readers are only open during a matching story shot. Three Metal textures keep
// video uploads off any resource still sampled by one of the two in-flight frames.
struct Cinema{
    AVAssetReader *reader=nil;
    AVAssetReaderTrackOutput *track=nil;
    Tex tex[3]={nil,nil,nil};
    int slot=0,frames=0;
    double elapsed=0,rate=24;
    bool done=false;
    string playing;
    void close(){
        if(reader.status==AVAssetReaderStatusReading)[reader cancelReading];
        track=nil;reader=nil;playing="";frames=slot=0;elapsed=0;done=false;
        for(auto &t:tex)t=nil;
    }
    bool start(string name){
        close();playing=name;
        NSString*path=file(ns("Cinema/"+name+".mp4"));
        if(![NSFileManager.defaultManager fileExistsAtPath:path])return false;
        AVURLAsset *asset=[AVURLAsset URLAssetWithURL:[NSURL fileURLWithPath:path] options:nil];
        AVAssetTrack *video=[asset tracksWithMediaType:AVMediaTypeVideo].firstObject;
        if(!video)return false;
        rate=video.nominalFrameRate>0?video.nominalFrameRate:24;
        NSError *error=nil;
        reader=[[AVAssetReader alloc] initWithAsset:asset error:&error];
        NSDictionary *settings=@{(__bridge NSString*)kCVPixelBufferPixelFormatTypeKey:@(kCVPixelFormatType_32BGRA)};
        track=[[AVAssetReaderTrackOutput alloc] initWithTrack:video outputSettings:settings];
        track.alwaysCopiesSampleData=NO;
        if(!reader||!track||![reader canAddOutput:track])return false;
        [reader addOutput:track];return [reader startReading];
    }
    Tex step(GPU&gpu,string name,double dt){
        if(name.empty()){if(!playing.empty())close();return nil;}
        if(name!=playing){
            if(!start(name)){done=true;return nil;}
        }else elapsed+=dt;
        int want=1+int(std::min(elapsed,120.)*rate);
        while(!done&&frames<want){
            @autoreleasepool{
                CMSampleBufferRef frame=[track copyNextSampleBuffer];
                if(!frame){
                    done=true;
                    if(reader.status==AVAssetReaderStatusFailed)fprintf(stderr,"Cinema: %s\n",reader.error.localizedDescription.UTF8String);
                    break;
                }
                ++frames;
                CVPixelBufferRef image=CMSampleBufferGetImageBuffer(frame);
                if(image&&CVPixelBufferLockBaseAddress(image,kCVPixelBufferLock_ReadOnly)==kCVReturnSuccess){
                    const int w=CVPixelBufferGetWidth(image),h=CVPixelBufferGetHeight(image);
                    slot=(slot+1)%3;
                    if(!tex[slot]||tex[slot].width!=w||tex[slot].height!=h)tex[slot]=gpu.make(displayFmt,w,h,0,false,1,1,true);
                    [tex[slot] replaceRegion:MTLRegionMake2D(0,0,w,h) mipmapLevel:0 withBytes:CVPixelBufferGetBaseAddress(image) bytesPerRow:CVPixelBufferGetBytesPerRow(image)];
                    CVPixelBufferUnlockBaseAddress(image,kCVPixelBufferLock_ReadOnly);
                }
                CFRelease(frame);
            }
        }
        return tex[slot];
    }
    ~Cinema(){close();}
};
