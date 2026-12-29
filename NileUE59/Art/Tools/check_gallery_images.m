// Verify the in-game gallery with the macOS decoder used by the viewer.
#import <Cocoa/Cocoa.h>
#import <CoreGraphics/CoreGraphics.h>
int main(int argc,const char **argv) {
    if(argc < 2) return 2;
    @autoreleasepool {
        for(int i=1;i<argc;++i) {
            @autoreleasepool {
                NSString *path=[NSString stringWithUTF8String:argv[i]];
                NSData *bytes=[NSData dataWithContentsOfFile:path];
                NSImage *im=[[NSImage alloc] initWithData:bytes];
                if(!im||!im.valid)return 3;
                CGImageRef cg=[im CGImageForProposedRect:NULL context:nil hints:nil];
                if(!cg||CGImageGetWidth(cg)!=2560||CGImageGetHeight(cg)!=1440||CGImageGetBitsPerComponent(cg)!=8)return 4;
                CGColorSpaceRef profile=CGImageGetColorSpace(cg);
                if(!profile||CGColorSpaceGetModel(profile)!=kCGColorSpaceModelRGB)return 5;
                CIImage *ci=[[CIImage alloc] initWithCGImage:cg];
                if(!ci)return 6;
                NSBitmapImageRep *decoded=[[NSBitmapImageRep alloc] initWithCGImage:cg];
                if(decoded.pixelsWide!=2560||decoded.pixelsHigh!=1440||!decoded.bitmapData)return 7;
                unsigned char *buf=decoded.bitmapData;
                unsigned long sum=0;
                for(int y=0;y<1440;y+=31)for(int x=0;x<2560;x+=31)sum+=buf[y*decoded.bytesPerRow+x*(decoded.bitsPerPixel/8)];
                if(sum<1000)return 8;
                printf("NSImage OK  %s  %ld x %ld  RGB  %lu\n",path.lastPathComponent.UTF8String,(long)decoded.pixelsWide,(long)decoded.pixelsHigh,sum);
            }
        }
    }
    return 0;
}
