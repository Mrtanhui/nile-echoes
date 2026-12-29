// Original Two Stars prop. Generate a single small UV island, independent of posters or photographs.
#import <Foundation/Foundation.h>
#import <CoreText/CoreText.h>
#import <CoreGraphics/CoreGraphics.h>
#import <ImageIO/ImageIO.h>
#include <cmath>
#include <vector>
static void mark(CGContextRef ctx, NSString *name, const char *type, double x,double y,double width,double height){
    CTFontRef font = CTFontCreateWithName((__bridge CFStringRef)[NSString stringWithUTF8String:type],150,nullptr);
    NSDictionary *style=@{(__bridge NSString*)kCTFontAttributeName:(__bridge id)font,
        (__bridge NSString*)kCTForegroundColorFromContextAttributeName:@YES};
    NSAttributedString *label=[[NSAttributedString alloc] initWithString:name attributes:style];
    CTLineRef line=CTLineCreateWithAttributedString((__bridge CFAttributedStringRef)label);
    CGRect box=CTLineGetBoundsWithOptions(line,kCTLineBoundsUseGlyphPathBounds);
    CGContextSaveGState(ctx);
    CGContextTranslateCTM(ctx,x,y);
    CGContextScaleCTM(ctx,width/box.size.width,height/box.size.height);
    CGContextSetTextMatrix(ctx,CGAffineTransformIdentity);
    CGContextSetTextPosition(ctx,-CGRectGetMidX(box),-CGRectGetMidY(box));
    CTLineDraw(line,ctx);
    CGContextRestoreGState(ctx);
    CFRelease(line);CFRelease(font);
}
static void diamond(CGContextRef c,float x,float y,float r){
    for(int i=0;i<8;i++){
        float a=i*M_PI/4,rad=i%2?r*.275f:r;
        float tx=x+cosf(a)*rad,ty=y+sinf(a)*rad;
        if(!i)CGContextMoveToPoint(c,tx,ty);else CGContextAddLineToPoint(c,tx,ty);
    }
    CGContextClosePath(c);CGContextFillPath(c);
}
int main(int argc,char**argv){
    @autoreleasepool{
    if(argc!=3)return 64;
    CGColorSpaceRef space=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    std::vector<unsigned char> sheet(1024*1024*4,255);
    CGContextRef c=CGBitmapContextCreate(sheet.data(),1024,1024,8,4096,space,uint32_t(kCGImageAlphaPremultipliedLast)|uint32_t(kCGBitmapByteOrder32Big));
    if(!c)return 1;
    CGContextSetRGBFillColor(c,.949,.936,.87,1.);
    CGContextFillRect(c,CGRectMake(0,0,1024,1024));
    // The backing and the rolled top strip have separate charts and gutters.
    CGContextSetRGBFillColor(c,.024,.194,.322,1.);
    CGContextFillRect(c,CGRectMake(0,572,1024,452));
    CGContextSetRGBFillColor(c,.083,.365,.565,1.);
    CGContextFillRect(c,CGRectMake(0,572,1024,78));
    CGContextSetRGBFillColor(c,.97,.967,.906,1.);
    mark(c,@"EGYPT","HelveticaNeue-Bold",229,772,232,39);
    mark(c,@"مصر","GeezaPro-Bold",823,772,126,50);
    diamond(c,478,774,17);diamond(c,538,774,21);
    CGContextSetRGBFillColor(c,.075,.109,.132,1.);
    for(int i=0;i<3;i++){
        mark(c,@[@"٢",@"٧",@"١"][i],"GeezaPro-Bold",205+i*107,252,i==2?42:68,99);
        mark(c,@[@"ل",@"ي",@"ن"][i],"GeezaPro-Bold",609+i*110,i==1?244:251,i==0?70:84,i==0?101:81);
    }
    CGContextFillRect(c,CGRectMake(504,180,7,148));
    CGImageRef im=CGBitmapContextCreateImage(c);
    NSURL* thumb=[NSURL fileURLWithPath:[NSString stringWithUTF8String:argv[2]]];
    CGImageDestinationRef out=CGImageDestinationCreateWithURL((__bridge CFURLRef)thumb,CFSTR("public.png"),1,NULL);
    CGImageDestinationAddImage(out,im,NULL);bool ok=CGImageDestinationFinalize(out);
    CFRelease(out);CGImageRelease(im);CGContextRelease(c);CGColorSpaceRelease(space);
    return ok&&[[NSData dataWithBytes:sheet.data() length:sheet.size()] writeToFile:[NSString stringWithUTF8String:argv[1]] atomically:YES]?0:1;
    }
}
