#pragma once
#include "Game.hpp"
#define NILE_HUD_RETAINED 1
namespace Look{
using Hue=uint32_t;
constexpr Hue ochre=0xE0B46A,pale=0xFFF0C9,ink=0x091D23,deep=0x041419,white=0xFEF9ED,mist=0xCBD7D2,
    green=0x84D9C5,red=0xD76350,line=0xB79868;
struct HitArea {CGRect bounds;int row;};
inline NSColor* color(Hue c,float a=1){
    return [NSColor colorWithSRGBRed:((c>>16)&255)/255.0 green:((c>>8)&255)/255.0 blue:(c&255)/255.0 alpha:a];
}
inline string chapterNumber(int n){static const string t[]={"序章","第一章","第二章","第三章","第四章","第五章","第六章","第七章","终章","尾声"};return t[std::clamp(n,0,9)];}
inline string chapterLabel(int n,const char*join){
    auto number=chapterNumber(n);
    return number==titles[n]?number:number+join+titles[n];
}
inline string chapterArt(int n){
    static const string v[]={"shop","oldtown","bread","river","home","voyage","plateau","stars","portrait","banner"};return v[std::clamp(n,0,9)];
}
inline string scenery(int k){static const string v[]={"causeway","bridge","dunes","khafre","khufu"};return v[std::clamp(k,0,4)];}
struct Canvas{
#include "Ink.inl"
    CGContextRef ctx=nullptr;
    Tex texture[3]={nil,nil,nil};int seq=0,pixW=0,pixH=0;size_t stride=0;
    Buf surface[3]={nil,nil,nil};
    CGContextRef ring[3]={nullptr,nullptr,nullptr};
    bool copy[3]={};
    vector<unsigned char> playingBackground;
    float width=1600,height=900,scale=1;
    float cx()const{return width*.5;}
    float cy()const{return height*.5;}
    vector<HitArea> hit;
    NSMutableDictionary<NSString*,NSImage*> *images=[NSMutableDictionary dictionary];
    NSMutableDictionary<NSString*,NSFont*> *fonts=[NSMutableDictionary dictionary];
    vector<string> imageOrder;
    void releaseCanvas(){
        for(auto &c:ring)if(c){CGContextRelease(c);c=nullptr;}
        ctx=nullptr;for(auto& list:cached)list.clear();
    }
    ~Canvas(){releaseCanvas();}
    void start(GPU&gpu,int w,int h,bool useBackground=false){
        if(!ctx||w!=pixW||h!=pixH){
            releaseCanvas();playingBackground.clear();
            pixW=w;pixH=h;scale=std::min(float(w)/1600.f,float(h)/900.f);
            width=w/scale;height=h/scale;
            size_t align=std::max<size_t>(64,[gpu.device minimumLinearTextureAlignmentForPixelFormat:displayFmt]);
            stride=(w*4+align-1)/align*align;
            CGColorSpaceRef sp=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
            for(int i=0;i<3;i++){
                surface[i]=gpu.buffer(stride*h);
                texture[i]=gpu.canvas(surface[i],w,h,stride);copy[i]=!texture[i];
                if(copy[i])texture[i]=gpu.make(displayFmt,w,h,0,false,1,1,true);
                auto c=CGBitmapContextCreate(surface[i].contents,w,h,8,stride,sp,kCGImageAlphaPremultipliedFirst|kCGBitmapByteOrder32Little);
                check(c,"界面缓冲区创建失败");
                CGContextTranslateCTM(c,0,h);CGContextScaleCTM(c,scale,-scale);ring[i]=c;
            }
            CGColorSpaceRelease(sp);
        }
        // Two submitted frames at most. This slot cannot still be sampled.
        seq=(seq+1)%3;ctx=ring[seq];hit.clear();
        if(repainting)restorePatch();
        if(!repainting){
            if(useBackground&&!playingBackground.empty())memcpy(surface[seq].contents,playingBackground.data(),stride*h);
            else CGContextClearRect(ctx,CGRectMake(0,0,width,height));
        }
        [NSGraphicsContext saveGraphicsState];NSGraphicsContext.currentContext=[NSGraphicsContext graphicsContextWithCGContext:ctx flipped:YES];
        CGContextSetShouldAntialias(ctx,true);CGContextSetInterpolationQuality(ctx,kCGInterpolationHigh);
    }
    Tex finish(){
        [NSGraphicsContext restoreGraphicsState];
        if(repainting){CGContextRestoreGState(ctx);repainting=false;}
        CGContextFlush(ctx);
        if(copy[seq])[texture[seq] replaceRegion:MTLRegionMake2D(0,0,pixW,pixH) mipmapLevel:0
                                      withBytes:surface[seq].contents bytesPerRow:stride];
        return texture[seq];
    }
    int hover(float x,float y)const{
        for(auto&h:hit)if(CGRectContainsPoint(h.bounds,CGPointMake(x*width,y*height)))return h.row;
        return -1;
    }
    void hot(float x,float y,float w,float h,int k){hit.push_back({CGRectMake(x,y,w,h),k});}
    void box(float x,float y,float w,float h,Hue c,float a=1,float r=0){
        if(w<=0||h<=0||a<=0)return;
        auto area=CGRectInset(CGRectMake(x,y,w,h),-3,-3);
        if(outside(area))return;
        if(recording)return probe.add(area,'b',x,y,w,h,c,a,r);
        CGContextSetFillColorWithColor(ctx,color(c,a).CGColor);
        if(!r)CGContextFillRect(ctx,CGRectMake(x,y,w,h));
        else {auto p=CGPathCreateWithRoundedRect(CGRectMake(x,y,w,h),r,r,nullptr);CGContextAddPath(ctx,p);CGContextFillPath(ctx);CGPathRelease(p);}
    }
    void outline(float x,float y,float w,float h,Hue c,float a=1,float stroke=1){
        auto area=CGRectInset(CGRectMake(x,y,w,h),-3-stroke,-3-stroke);
        if(outside(area))return;
        if(recording)return probe.add(area,'o',x,y,w,h,c,a,stroke);
        CGContextSetStrokeColorWithColor(ctx,color(c,a).CGColor);
        CGContextStrokeRectWithWidth(ctx,CGRectMake(x,y,w,h),stroke);
    }
    void seg(float x,float y,float u,float v,Hue c,float alpha=1,float thick=1){
        auto area=CGRectInset(CGRectMake(fminf(x,u),fminf(y,v),fabsf(x-u),fabsf(y-v)),-3-thick,-3-thick);
        if(outside(area))return;
        if(recording)return probe.add(area,'l',x,y,u,v,c,alpha,thick);
        CGContextSetStrokeColorWithColor(ctx,color(c,alpha).CGColor);CGContextSetLineWidth(ctx,thick);
        CGContextBeginPath(ctx);CGContextMoveToPoint(ctx,x,y);CGContextAddLineToPoint(ctx,u,v);CGContextStrokePath(ctx);
    }
    void polygon(vector<V2> points,Hue c,float alpha=1,bool fill=true,float thick=1){
        if(points.empty())return;
        V2 low=points.front(),high=low;
        for(V2 p:points){low=simd_min(low,p);high=simd_max(high,p);}
        auto area=CGRectInset(CGRectMake(low.x,low.y,high.x-low.x,high.y-low.y),-3-thick,-3-thick);
        if(outside(area))return;
        if(recording)return probe.add(area,'p',points,c,alpha,fill,thick);
        CGContextBeginPath(ctx);CGContextMoveToPoint(ctx,points[0].x,points[0].y);
        for(int i=1;i<points.size();i++)CGContextAddLineToPoint(ctx,points[i].x,points[i].y);
        if(fill){CGContextClosePath(ctx);CGContextSetFillColorWithColor(ctx,color(c,alpha).CGColor);CGContextFillPath(ctx);}
        else{CGContextSetLineWidth(ctx,thick);CGContextSetStrokeColorWithColor(ctx,color(c,alpha).CGColor);CGContextStrokePath(ctx);}
    }
    void round(float x,float y,float r,Hue c,float a=1,bool fill=true,float stroke=1){
        auto area=CGRectInset(CGRectMake(x-r,y-r,r*2,r*2),-3-stroke,-3-stroke);
        if(outside(area))return;
        if(recording)return probe.add(area,'r',x,y,r,c,a,fill,stroke);
        auto b=CGRectMake(x-r,y-r,2*r,2*r);
        if(fill){CGContextSetFillColorWithColor(ctx,color(c,a).CGColor);CGContextFillEllipseInRect(ctx,b);}
        else {CGContextSetStrokeColorWithColor(ctx,color(c,a).CGColor);CGContextSetLineWidth(ctx,stroke);CGContextStrokeEllipseInRect(ctx,b);}
    }
    void star(float x,float y,float r,Hue c=ochre,float a=1){
        polygon({V2{x,y-r},V2{x+.21f*r,y-.236f*r},V2{x+.83f*r,y},V2{x+.21f*r,y+.236f*r},V2{x,y+r},V2{x-.21f*r,y+.236f*r},V2{x-.83f*r,y},V2{x-.21f*r,y-.236f*r}},c,a);
    }
    void gradient(float x,float y,float w,float h,Hue c,float from,float to,bool horiz=false){
        auto area=CGRectInset(CGRectMake(x,y,w,h),-3,-3);
        if(outside(area))return;
        if(recording)return probe.add(area,'g',x,y,w,h,c,from,to,horiz);
        CGFloat r=((c>>16)&255)/255.,g=((c>>8)&255)/255.,b=(c&255)/255.;
        CGFloat parts[]={r,g,b,CGFloat(from),r,g,b,CGFloat(to)};
        auto rgb=CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
        auto grad=CGGradientCreateWithColorComponents(rgb,parts,nullptr,2);
        CGContextSaveGState(ctx);CGContextClipToRect(ctx,CGRectMake(x,y,w,h));
        CGContextDrawLinearGradient(ctx,grad,CGPointMake(x,y),CGPointMake(horiz?x+w:x,horiz?y:y+h),0);
        CGContextRestoreGState(ctx);CGColorSpaceRelease(rgb);CGGradientRelease(grad);
    }
    void shadow(bool show){
        if(recording)return probe.add(CGRectInfinite,'s',show);
        CGContextSetShadowWithColor(ctx,CGSizeMake(0,show?2:0),show?7:0,show?color(0,.77).CGColor:nil);
    }
    NSFont *font(float s,int style){
        NSString*key=[NSString stringWithFormat:@"%d-%g",style,s];NSFont*value=fonts[key];
        if(value)return value;
        NSString*preferred=style==2?@"STSongti-SC-Bold":style==3?@"Baskerville":style==4?@"Menlo-Regular":style==5?@"STSongti-SC-Regular":style==1?@"PingFangSC-Semibold":@"PingFangSC-Regular";
        value=[NSFont fontWithName:preferred size:s]?:[NSFont systemFontOfSize:s weight:style==1?NSFontWeightSemibold:NSFontWeightRegular];
        fonts[key]=value;return value;
    }
    float text(const string&s,float x,float y,float size,Hue c=white,int style=0,int align=0,float spacing=0,float alpha=1,float maxWidth=1e4){
        if(s.empty())return 0;
        if(recording||repainting){
            auto area=labelArea(s,x,y,size,align,spacing,maxWidth);
            if(outside(area))return 0;
            if(recording){probe.add(area,'t',s,x,y,size,c,style,align,spacing,alpha,maxWidth);return 0;}
        }
        auto k=ns(s);NSFont*face=font(size,style);
        NSDictionary *attrs=@{NSFontAttributeName:face,NSForegroundColorAttributeName:color(c,alpha),NSKernAttributeName:@(spacing)};
        NSSize m=[k sizeWithAttributes:attrs];
        if(m.width>maxWidth){
            size*=maxWidth/m.width;face=font(size,style);attrs=@{NSFontAttributeName:face,NSForegroundColorAttributeName:color(c,alpha),NSKernAttributeName:@0};
            m=[k sizeWithAttributes:attrs];
        }
        [k drawAtPoint:NSMakePoint(x-(align==1?m.width*.5:align==2?m.width:0),y-m.height*.5) withAttributes:attrs];return m.width;
    }
    void paragraph(string s,float x,float y,float w,float h,float size,Hue c=white,int style=0,float add=7,int align=0){
        NSMutableParagraphStyle *sty=[NSMutableParagraphStyle new];sty.lineSpacing=add;sty.lineBreakMode=NSLineBreakByCharWrapping;
        sty.alignment=align==1?NSTextAlignmentCenter:NSTextAlignmentLeft;
        NSDictionary *attrs=@{NSFontAttributeName:font(size,style),NSForegroundColorAttributeName:color(c),NSParagraphStyleAttributeName:sty};
        [ns(s) drawWithRect:CGRectMake(x,y,w,h) options:NSStringDrawingUsesLineFragmentOrigin|NSStringDrawingUsesFontLeading attributes:attrs context:nil];
    }
    NSImage* photo(const string&name){
        NSString*key=ns(name);if(images[key])return images[key];
        NSString *path=file(ns("Cinema/"+name+((starts(name,"Thumb/")||starts(name,"Album/")||starts(name,"Strip/")||starts(name,"Gallery/"))?".jpg":".png")));
        NSImage *image=[[NSImage alloc]initWithContentsOfFile:path];if(!image)return nil;
        if(imageOrder.size()>=12){[images removeObjectForKey:ns(imageOrder.front())];imageOrder.erase(imageOrder.begin());}
        images[key]=image;imageOrder.push_back(name);return image;
    }
    void picture(const string&name,float x,float y,float w,float h,float alpha=1){
        NSImage*im=photo(name);if(!im||alpha<=0)return;
        float W=im.size.width,H=im.size.height,k=std::min(W/w,H/h);
        NSRect src=NSMakeRect((W-k*w)*.5,(H-k*h)*.5,k*w,k*h);
        [im drawInRect:CGRectMake(x,y,w,h) fromRect:src operation:NSCompositingOperationSourceOver fraction:alpha respectFlipped:YES hints:nil];
    }
    void full(const string&name,float alpha=1){picture(name,0,0,width,height,alpha);}
    float key(string s,float x,float y,Hue fg=pale){
        float wide=s.size()<=2?31:s=="Shift"?64:s=="空格"?51:s=="Esc"?46:54;
        box(x,y-13,wide,26,ink,.73,3);outline(x+.71,y-12.1,wide-1.43,24.2,fg,.59,.89);
        text(s,x+wide*.5,y,15,fg,1,1,0,1,wide-5);return wide;
    }
    float hint(float x,float y,string k,string s,Hue c=white){
        float w=key(k,x,y);return x+w+11+text(s,x+w+10,y,17,c,0)+22;
    }
    void emblem(float x,float y,float a,Hue c){
        round(x,y-a*.21,a*.47,c,.95,false,1.28);
        star(x,y-a*.358,a*.224,c);star(x+a*.289,y-a*.571,a*.103,c);
        polygon({V2{x-a*.797f,y-a*.14f},V2{x-a*.51f,y+a*.077f},V2{x+a*.52f,y+a*.077f},V2{x+a*.793f,y-a*.145f},V2{x+a*.55f,y-a*.055f},V2{x-a*.557f,y-a*.055f}},c);
        for(int j=0;j<3;j++){
            vector<V2>pts;for(int n=0;n<=60;n++)pts.push_back(V2{x+a*(n/30.f-1)*(.536f-j*.069f),y+a*(.205f+.109f*j+.027f*sinf(n*.31f))});
            polygon(pts,c,.96,false,1.32);
        }
    }
    void rule(float x,float y,float length,Hue c=ochre){
        seg(x,y,x+length,y,c,.47);star(x,y,4.6,c);
    }
    void select(float x,float y,float w,float h,int idx,string label,bool active,int size=24){
        hot(x,y-h*.5,w,h,idx);
        if(active){
            box(x,y-h*.5+2,w,h-4,pale,.951,2);
            polygon({V2{x+w-36,y-6},V2{x+w-28,y},V2{x+w-36,y+6}},ink,1,false,1.84f);
        }
        else seg(x,y+h*.5-1,x+w,y+h*.5-1,white,.151f);
        text(label,x+22,y,size,active?ink:white,active?1:0,0,1,1,w-65);
    }
};
struct HUD:Canvas{
    bool movie=false;
    string movingShot(Game&g){
        if(g.page!=Dialogue)return "";
        string art=artFor(g);
        return art=="current"||(art=="stars"&&g.stage==Reflections)?art:"";
    }
    void pageFrame(string top,string title,string art=""){
        if(!art.empty())full(art);
        box(0,0,width,height,deep,.886);
        gradient(0,0,width,height,deep,.59,0,true);
        emblem(108,89,39,pale);
        text(top,175,72,15,ochre,4,0,2.72);
        text(title,173,111,37,white,2,0,3);
        rule(85,164,width-170);
        text("尼罗河回声    /    两颗星",width-86,99,19,mist,5,2,2);
    }
    void title(Game&g){
        full("cover");
        float x=width*.086,y=height*.157;
        gradient(0,0,width*.63f,height,deep,.94,0,true);
        gradient(0,0,width*.448f,height,ink,.61,0,true);
        gradient(0,height*.67,width,height*.33,deep,0,.69);
        emblem(x+46,y-11,51,pale);
        text("NILE  ECHOES",x+116,y-12,20,pale,3,0,5.6);
        text("尼罗河回声",x-5,y+103,86,white,2,0,5.2);
        rule(x+4,y+196,68);text("两颗星",x+104,y+195,32,pale,5,0,12);
        seg(x+266,y+196,x+339,y+196,ochre,.71);
        float top=y+282,w=340;
        auto items=g.choices();
        for(int i=0;i<items.size();i++)select(x,top+i*52,w,49,i,items[i],g.slot==i);
        if(g.canLoad)text(g.lastSaved,x+1,top+353,17,mist);
        float vx=width-267,vy=height-151;
        box(vx,vy-25,195,50,ink,.73,5);
        hot(vx,vy-25,195,50,67);key("V",vx+16,vy);
        text("四景对照",vx+66,vy,21,pale,2,0,2.3);
        text("UE 5.9   /   BLENDER CYCLES",width-72,height-91,13,pale,4,2,2.15,.91);
        text("快速体验　7 商业街　8 码头　9 车旁　6 驿站",cx()+99,height-55,18,white,0,1,.48,.94,556);
        text("吉萨西岸   ·   日暮",width-72,height-59,22,white,5,2,2.5);
        float a=hint(x,height-55,"↑ ↓","选择");hint(a,height-55,"↵","确认");
        hint(a+133,height-55,"0","人物册");if(g.canLoad)hint(a+277,height-55,"G","自由探索");
    }
    void exhibition(Game&g){
        static const string files[]={"street","river","hero","night"};
        static const string titles[]={"开罗商业街","尼罗河与吉萨","集市里的玛雅","照相馆夜街"};
        static const string sub[]={"开罗   /   日光","吉萨西岸   /   日光","开罗   /   人物近景","开罗   /   入夜"};
        int pos=std::clamp(g.slot,0,3);
        float split=width*g.gallerySplit;
        if(g.galleryMode!=2){
            CGContextSaveGState(ctx);
            if(g.galleryMode==1)CGContextClipToRect(ctx,CGRectMake(0,0,split,height));
            const string img="Gallery/"+files[pos];
            if(photo(img))full(img);
            else{
                box(0,0,width,height,ink);
                text("找不到这张成片，请检查游戏资源。",cx(),cy(),21,white,0,1);
            }
            CGContextRestoreGState(ctx);
        }
        if(g.galleryMode==1){
            seg(split,0,split,height,pale,.89,1.5);
            if(!g.galleryClean){
                round(split,cy(),21,ink,.84);round(split,cy(),21,pale,.75,false,1.);
                text("‹  ›",split,cy()-1,23,pale,1,1);
            }
        }
        if(g.galleryClean)return;
        gradient(0,0,width,201,ink,.81,0);
        gradient(0,height-235,width,235,deep,0,.898);
        text("0"+std::to_string(pos+1)+"    /    04       "+sub[pos],68,65,17,pale,1,0,1.42);
        text(titles[pos],66,114,34,white,2,0,2.4);
        if(g.galleryMode==1)text("左   Blender Cycles      /      右   UE 5.9 实时画面",width-70,67,20,white,1,2,.7);
        else text(g.galleryMode==0?"Blender Cycles    /    离线成片":"UE 5.9    /    实时画面",width-70,67,20,white,1,2,.7);
        if(g.galleryMode==1)text("拖动中线，对照同一机位",width-70,107,17,pale,0,2,.84);
        float y=height-69;
        for(int k=0;k<4;k++){
            float x=68+k*89;
            text("0"+std::to_string(k+1),x,y-5,19,pos==k?white:mist,1,0,1.68);
            seg(x,y+20,x+65,y+20,pos==k?pale:mist,pos==k?.98:.41,pos==k?2.4:1.);
            hot(x-4,y-32,79,65,60+k);
        }
        float xx=width-826;
        xx=hint(xx,y,"← →","切换机位");
        float next=hint(xx,y,"Tab",g.galleryMode==0?"并排对照":g.galleryMode==1?"查看实时画面":"查看成片");
        hot(xx,y-26,next-xx,54,64);xx=next;
        next=hint(xx,y,"空格","隐藏界面");hot(xx,y-26,next-xx,54,66);
        hint(width-211,y,"Esc","返回标题");hot(width-220,y-26,178,54,65);
    }
    void casting(Game&g){
        // A set of four photographic plates. Previewing the other period
        // changes the pictures without touching the current world or save.
        const bool modern=g.roleEra;
        const int active=g.slot;float cy0=cy(),x=cx()-690;
        static const char* subtitles[]={"雨后车站","相馆灯火","渡口晚风","集市回望"};
        static constexpr float eyes[]={.332965f,.617805f,.596797f,.654957f};
        if(g.portraitWide){
            string plate="Gallery/person"+std::to_string(active);
            float k=std::min(width/16,height/9);
            box(0,0,width,height,ink);
            picture(photo(plate)?plate:"lead"+std::to_string(active)+"_1",cx()-k*8,cy()-k*4.5f,k*16,k*9);
            if(g.portraitClean)return;
            gradient(0,0,width,149,deep,.74,0);
            gradient(0,height-296,width,296,deep,0,.927);
            text("N I L E   E C H O E S     /     四位旅人",78,68,19,pale,4,0,2.9);
            text("0"+std::to_string(active+1)+"      /      04",width-80,68,22,white,4,2,2.5);
            text(latin[active],78,height-198,17,ochre,4,0,4.6);
            text(leads[active],75,height-138,53,white,2,0,4.);
            text(subtitles[active],78,height-73,24,pale,5,0,3.9);
            float z=width-608;
            float next=hint(z,height-73,"← →","切换人物");hot(z,height-102,next-z,57,11);z=next+18;
            next=hint(z,height-73,"空格","隐藏界面");hot(z,height-102,next-z,57,12);z=next+18;
            next=hint(z,height-73,"Esc","返回人物册");hot(z,height-102,next-z,57,9);
            return;
        }
        full(modern?"street":"quay");box(0,0,width,height,deep,.859);
        gradient(0,0,width,height*.48,ink,.72,0);
        gradient(0,height*.56,width,height*.44,deep,0,.96);
        float ty=cy0-370;
        emblem(x+38,ty+31,40,pale);
        text("N I L E    E C H O E S     /     人物册",x+102,ty+5,16,ochre,5,0,2.4);
        string heading=g.roleIntent==Game::Preferred?"选择默认人物":g.roleIntent==Game::ChangeLead?"更换旅人":"选择你的旅人";
        text(heading,x+99,ty+54,42,white,2,0,4);
        float rx=x+1380;
        text(modern?"现代  ·  相馆街":"古代  ·  西岸",rx,ty+23,23,pale,5,2,2.45);
        hot(rx-256,ty+36,258,48,8);
        key("T",rx-198,ty+63);text(modern?"看古代的装束":"看现代的装束",rx,ty+63,18,white,0,2,1.7);
        rule(x,ty+111,1380);
        const float step=351.5f,w=325.5f,h=458.f;
        for(int i=0;i<4;i++){
            float X=x+step*i;bool on=active==i;
            float Y=cy0-203-(on?13:0);
            float a=on?1.f:.74f;
            hot(X-5,cy0-229,w+10,h+43,i);
            box(X,Y,w,h,ink,1);
            string art="lead"+std::to_string(i)+"_"+std::to_string(int(modern));
            NSImage* portrait=modern?photo("Gallery/person"+std::to_string(i)):nil;
            if(portrait){
                // The artist's actual eye position keeps all four heads in frame.
                float W=portrait.size.width,H=portrait.size.height;
                float crop=w/h*H;
                NSRect src=NSMakeRect(clampf(W*eyes[i]-crop*.5f,0,W-crop),0,crop,H);
                [portrait drawInRect:CGRectMake(X,Y,w,h) fromRect:src operation:NSCompositingOperationSourceOver fraction:1. respectFlipped:YES hints:nil];
            }else if(photo(art))picture(art,X,Y,w,h);
            else picture(modern?"street":"oldtown",X,Y,w,h);
            if(!on)box(X,Y,w,h,deep,.277);
            gradient(X,Y,w,99,deep,.451,0);
            gradient(X,Y+h-212,w,212,deep,0,.976);
            text("0"+std::to_string(i+1),X+22,Y+31,19,on?pale:white,4,0,2,.988);
            if(i==g.hero&&g.roleIntent==Game::ChangeLead){
                box(X+w-91,Y+16,73,30,ink,.739,3);text("当前",X+w-54,Y+31,16,pale,1,1,2);
            }
            if(on){
                outline(X-6,Y-6,w+12,h+12,ochre,1.,1.85);
                seg(X-7,Y+h+6,X+w+7,Y+h+6,ochre,1,4);
                star(X+w-39,Y+h-51,16,pale);
            }
            outline(X,Y,w,h,on?pale:white,on?.891:.426,1.);
            text(latin[i],X+25,Y+h-94,16,pale,3,0,3.04,a);
            text(leads[i],X+23,Y+h-49,on?39:36,white,2,0,3,1.);
        }
        string context=g.roleIntent==Game::Preferred?"用于新的旅程，已有存档仍保留原人物。":
            g.roleIntent==Game::ChangeLead?"任务、随身物品和当前地点都会保留。":
            "每位旅人都能往返两个时代，步行时按 0 可更换人物。";
        text(context,cx(),cy0+316,20,mist,5,1,1.38);
        float z=hint(x,cy0+382,"← →","选择人物");
        z=hint(z,cy0+382,"1–4","定位");
        hot(z,cy0+357,160,48,10);z=hint(z,cy0+382,"V","全幅肖像");
        hot(z,cy0+357,129,48,9);hint(z,cy0+382,"Esc","返回");
        string confirm=g.roleIntent==Game::StoryStart?"开始旅程":g.roleIntent==Game::ExploreStart?"自由探索":g.roleIntent==Game::Preferred?"设为默认":"确认更换";
        hot(rx-318,cy0+348,318,62,active);
        box(rx-318,cy0+348,318,62,pale,.975,2);
        text(confirm+"  ·  "+leads[active],rx-292,cy0+379,21,ink,1,0,.68,1.,237);
        text("↵",rx-29,cy0+379,25,ink,1,1);
    }
    string artFor(Game&g){
        if(g.page!=Dialogue||g.speaker==Keeper||g.phrase>=g.speech.size())return "";
        auto &l=g.speech[g.phrase];
        if(!l.art.empty())return l.art;
        // The current objective can belong to someone in the other era.
        if(g.speaker==Lenna&&!g.era){
            if(g.stage==Family)return "family";
            return g.stage==House&&g.phrase==2?"home":"lenna";
        }
        if(g.speaker==Layla&&g.era){
            if(g.stage==Arrival&&g.speech.size()==4)return "street";
            if(g.stage==Arrival&&g.phrase==1)return "studio";
            if(g.stage==Photo||g.stage==Autograph)return "shop";
            return "layla";
        }
        if(g.speaker==Foreman&&!g.era)return g.stage==Deliver&&g.phrase==1?"plateau":"foreman";
        if(g.stage==EnterPast)return "oldtown";
        if(g.stage==Record&&g.phrase==0)return "scribe";
        if(g.stage==Market&&g.phrase==0)return "baker";
        if(g.stage==Pottery&&g.phrase==0)return "potter";
        if(g.tracked==LostShip&&g.side[LostShip]==1)return "shipwreck";
        if(g.speaker==Weaver&&!g.era)return "weaver";
        if(g.stage==RiverMan)return g.phrase>1?"close":"river";
        if(g.stage==Reflections)return "stars";
        if(g.stage==HandOver)return "close";
        if(g.stage==HelpCart)return scenery(g.path);
        if(g.stage==Ambush)return "dunes";
        if(g.speaker==Witness)return "khafre";
        if(g.speaker==Scribe&&g.tracked==Pharaoh)return "khufu";
        return "";
    }
#include "Album.inl"
#include "Contact.inl"
    // Use the same typeface as text(). Slightly overlong lines can stay on
    // one line. Otherwise balance the two rows around a natural pause.
    vector<string> dialogueRows(const string&words,float w){
        NSString*s=ns(words);
        if([s sizeWithAttributes:@{NSFontAttributeName:font(30,5)}].width<=w*1.08f)return {words};
        static NSCharacterSet*closing=[NSCharacterSet characterSetWithCharactersInString:@"，。？！、；：…—”’」』）》】"];
        static NSCharacterSet*opening=[NSCharacterSet characterSetWithCharactersInString:@"“‘「『（《【"];
        NSUInteger split=0,n=s.length;
        float best=INFINITY;
        for(NSUInteger i=0;i<n;){
            i=NSMaxRange([s rangeOfComposedCharacterSequenceAtIndex:i]);
            if(i<2||i+2>n)continue;
            unichar before=[s characterAtIndex:i-1],after=[s characterAtIndex:i];
            if([closing characterIsMember:after]||[opening characterIsMember:before])continue;
            float score=fabsf(float(i)-n*.5f)-([closing characterIsMember:before]?5.f:0.f);
            if(score<best){best=score;split=i;}
        }
        if(!split)return {words};
        return {str([s substringToIndex:split]),str([s substringFromIndex:split])};
    }
    void dialogue(Game&g){
        if(g.phrase>=g.speech.size())return;
        string art=artFor(g);auto&l=g.speech[g.phrase];
        if(!movie&&!art.empty())full(art);
        gradient(0,0,width,141,deep,.639,0);box(0,0,width,19,deep);
        if(art=="stars"){
            // Keep the reflection visible even while the player reads the dialogue.
            gradient(0,height-176,width,156,deep,0,.95);
            box(0,height-20,width,20,deep,.95);
            text(chapterLabel(g.chap(),"   ·   "),69,64,19,pale,5,0,2.8);
            text(std::to_string(g.phrase+1)+"   /   "+std::to_string(g.speech.size()),width-69,64,16,pale,4,2,2.4);
            star(83,height-72,8,ochre);
            text(l.name,111,height-72,24,ochre,1,0,2,1,149);
            text(l.words,cx()+19,height-72,28,white,5,1,.72,1,width-525);
            hint(width-174,height-72,"E",g.phrase+1==g.speech.size()?"继续":"下一句");
            hot(0,0,width,height,0);
            return;
        }
        float bottom=height-218;
        gradient(0,height-361,width,297,deep,0,.955);
        box(0,height-64,width,64,deep,.955);
        float left=width*.164;
        string topic=chapterLabel(g.chap(),"   ·   ");
        if(auto who=g.merchant())topic=string(g.era?"相馆街":"西岸")+"   ·   "+g.address(*who)->title;
        text(topic,69,65,20,pale,5,0,3);
        text(std::to_string(g.phrase+1)+"   /   "+std::to_string(g.speech.size()),width-69,64,16,pale,4,2,2.4);
        star(left-31,bottom+18,10,ochre);text(l.name,left,bottom+18,26,ochre,1,0,3);
        float rowY=bottom+72;
        for(const auto&row:dialogueRows(l.words,width-2*left)){
            text(row,left,rowY,30,white,5,0,0,1,width-2*left);
            rowY+=48;
        }
        for(size_t i=0;i<g.speech.size();i++)box(left+32*i,height-48,26,2,i<=g.phrase?ochre:white,i<=g.phrase?1:.3);
        float off=width-left-130;
        hint(off,height-51,"E",g.phrase+1==g.speech.size()?"继续":"下一句");
        hot(0,0,width,height,0);
    }
    void decision(Game&g){
        if(!g.playing)full("cover");
        else if(g.stage==Stamp)full("seal");
        else if(g.stage==Seal||g.stage==Evidence)full("token");
        else if(g.stage==Market)full("bread");
        else if(g.stage==Reflections)full("stars");
        else if(g.stage==Autograph)full("portrait");
        else if(g.stage==GoBack)full("plateau");
        box(0,0,width,height,deep,.54);
        float x=cx()-357,y=cy()-224;
        box(x-60,y-38,834,522,deep,.922,3);seg(x-60,y-38,x+774,y-38,ochre,.87,2);
        text("抉    择",x,y+9,16,ochre,1,0,3);
        text(g.choiceHeading,x,y+68,39,white,2,0,2);
        paragraph(g.choiceBody,x,y+110,714,89,23,mist,0);
        for(int i=0;i<g.labels.size();++i)select(x,y+236+64*i,714,60,i,std::to_string(i+1)+"      "+g.labels[i],g.slot==i,22);
        text(g.choiceTip.empty()?"数字键选择    /    回车确认":g.choiceTip,x,y+444,17,pale);
    }
    void developing(Game&g){
        box(0,0,width,height,0x190B0A);
        float l=cx()-545,y=45,w=1090,h=w*9/16;
        box(l-13,y-13,w+26,h+26,0xD7C79F);
        full("shop",.09f);
        picture("empty",l,y,w,h);
        picture("portrait",l,y,w,h,clampf(.1+.49*g.printStep+.39*g.printValue()));
        box(l,y,w,h,0xC83513,.42f-.11f*g.printStep);
        float k=height-182;
        string names[]={"显影","停显","定影"};
        text("暗房   /   "+std::to_string(g.printStep+1)+"    "+names[g.printStep],l,k,31,pale,2,0,2);
        text(g.wrong>=2?"现在指针走得慢了。落在金色区域时按 E。":g.wrong?"还差一点。让指针回到金色区域。":"指针进入金色区域时按 E",l+w,k,20,white,0,2);
        V2 bar=g.printRange();
        box(l,k+54,w,7,pale,.22);
        box(l+w*bar.x,k+54,w*(bar.y-bar.x),7,ochre);
        float ptr=l+g.printValue()*w;
        box(ptr-2,k+43,4,29,white);
        star(ptr,k+34,5,white);hint(l,k+117,"E","完成"+names[g.printStep]);hint(l+204,k+117,"Esc","离开暗房");
        hot(0,0,width,height,0);
    }
    void pause(Game &g){
        gradient(0,0,width,height,deep,.96,.491,true);gradient(0,0,width*.51,height,deep,.59,0,true);
        float x=width*.092,y=cy()-315;
        text("N I L E    E C H O E S",x,y,17,ochre,3,0,2.7);
        text("旅程暂停",x-2,y+75,56,white,2,0,5);rule(x,y+137,409);
        auto choices=g.choices();for(int i=0;i<choices.size();++i)select(x,y+195+i*57,406,55,i,choices[i],g.slot==i);
        text(leads[g.hero]+"    /    "+(g.era?"现代":"古代"),width-117,y,23,pale,5,2,1.85);
        text(!g.checkpointReady()?"当前动作结束后可以保存":g.autosave?"自动保存   ·   "+clockText(g.seconds):"自由探索   ·   独立于主线存档",x,height-80,18,mist);
        text(titles[g.chap()],width-117,height-131,39,pale,2,2,3);
        text(g.goal().text,width-117,height-75,23,white,0,2);
    }
    void preference(Game&g){
        pageFrame("SETTINGS","画面与声音","street");
        float x=width*.18f,w=width-2*x,top=214;
        string on="开启",off="关闭";
        auto yn=[&](bool a){return a?on:off;};
        auto&s=g.settings;
        const auto& photo=s.photo();
        string print=string(photo.label)+"  ·  宽 "+std::to_string(photo.width)+" 像素  ·  最多 "+std::to_string(photo.samples)+" 次采样";
        vector<string>values={s.quality==0?"轻量":s.quality==1?"精细":"超清",std::to_string(s.fps)+" FPS",yn(s.sound),std::to_string(int(roundf(s.volume*100)))+" %",
          fmt(s.sensitivity,2)+" ×",yn(s.cameraFollow),yn(s.invert),yn(s.showHints),g.saveBlend?"同时保存 .blend 和成片":"只保存成片",s.spareGPU?"CPU  ·  优先游戏帧率":"Metal  ·  优先出图速度",print,"切换",""};
        auto labels=g.choices();
        for(int i=0;i<labels.size();++i){
            float y=top+45*i;hot(x,y-22,w,44,i);
            bool selected=i==g.slot;
            if(selected)box(x,y-22,w,44,pale,.95,3);
            else seg(x,y+22,x+w,y+22,mist,.1);
            text(labels[i],x+28,y,23,selected?ink:white,selected);
            text(i<=10?"‹   "+values[i]+"   ›":values[i],x+w-28,y,21,selected?ink:pale,0,2);
        }
        text("← → 调整    ·    回车确认    ·    Esc 返回",x,height-63,19,mist);
        string caption=s.quality==0?"轻量   /   动态分辨率，简化反射":s.quality==1?"精细   /   动态分辨率，保留街景反射":"超清   /   固定渲染分辨率，宽度上限 2560";
        if(g.slot==1)caption=s.fps==40?"40 帧   /   适合 120 Hz 屏幕":s.fps==30?"30 帧   /   降低持续负载":"60 帧   /   优先连续操作";
        if(g.slot==8)caption=g.saveBlend?"保存可编辑的场景，需额外磁盘空间":"成片保存在本机，游戏内按 L 查看";
        if(g.slot==9)caption=s.spareGPU?"CPU 后台渲染，为游戏留出显卡":"Metal 渲染期间可能影响游戏帧率";
        if(g.slot==10)caption=s.photoIndex==2?"适合大图，渲染耗时更长":"M 键拍照时生效，保留当前画面比例";
        text(caption,x+w,height-63,18,pale,0,2);
    }
    void help(Game&g){
        pageFrame("FIELD NOTES","旅行指南","aerial");
        vector<vector<string>> rows={
            {"移动与观察","W A S D","前进、后退与横移","鼠标 / 方向键","转动视角","Shift","奔跑或冲刺","空格","跳跃，飞行时上升","Q","飞行或降落","C","下潜或降低高度","X","切换第一、第三视角","滚轮","拉近或拉远镜头"},
            {"旅行与行动","E","交谈、调查、确认","F","在载具旁上下车船","W / S","加速或刹车","A / D","转向或横移车道",g.routeKeys(),g.racing?"计时赛固定红沙谷":"驿站选择路线","Z / V","巡航或掉头","鼠标左 / 右","出拳或格挡","H","使用干粮恢复"},
            {"任务与摄影","G","引路或停止引路","J / I / B","手记、背包、西岸地图","T","穿越两个时代","N / U / 0","光照、衣装、人物","Y / O","近看物件、隐藏界面","M / L / P","渲染、相册、两岸影集","R","回到安全地点","K / Esc","本页、暂停或返回"}};
        float dx=(width-193)/3.f;
        for(int j=0;j<3;++j){
            float x=92+j*dx;
            text(rows[j][0],x,230,29,pale,2,0,2);rule(x,272,dx-71);
            for(int i=0;i<8;i++){
                text(rows[j][1+2*i],x,322+i*51,18,ochre,1,0,.1);
                text(rows[j][2+i*2],x+146,322+i*51,20,white,0,0,0,1,dx-168);
            }
        }
        text("M 键使用本机 Blender Cycles 渲染。在「画面与声音」选择拍照画质、设备和是否保留工程。",92,height-145,19,mist);
        text("F2  调色    F3  帧率    F4  人像    F10  截屏    F11  全屏",width-92,height-145,19,pale,1,2,.35);
        select(92,height-69,224,50,0,"返回",true,21);
    }
    void journal(Game&g){
        pageFrame("JOURNAL","旅行手记","cover");
        auto items=g.choices();float x=96;
        for(int i=0;i<items.size();i++){
            string lbl=(i==0&&g.tracked<0)||(i>0&&g.tracked==i-1)?"◆   ":"       ";
            lbl+=items[i];select(x,235+i*68,406,60,i,lbl,g.slot==i,22);
            if(i&&g.sideDone(i-1))text("✓",x+357,235+i*68,17,i==g.slot?ink:green,1,1);
        }
        int j=g.slot-1;
        bool done=j>=0&&g.sideDone(j),open=j<0||g.sideAvailable(j);
        auto goal=j<0?g.mainGoal():g.sideGoal(j);
        string arts[]={"lamp","khafre","khufu","river","oldtown","dunes","note"};
        string content[]={"沿着一块旧麻布，从现代裁缝铺追到古代织机。织进两盏灯，就能带走一件蓝边新衣。","一个不肯只刻国王名字的人，独自去了哈夫拉高地。","书记员捡到一枚封泥。谁有资格打开胡夫北坡遗留的盒子？","一条商船沉在码头东北侧。水手惦记着封蜡陶罐里的借据。","渡船缆绳被盗。想办法让河岸的人重新开船。","在西驿站骑上单马，沿红沙谷，在 68 秒内冲过终点。","父亲为什么总把一卷拍满绳结的底片藏在外衣口袋里？"};
        float a=588,b=width-a-102;
        picture(j<0?chapterArt(g.chap()):arts[j],a,209,b,276);
        gradient(a,340,b,147,deep,.0,.83);
        text(j<0?chapterLabel(g.chap(),"   "):sideNames[j],a+31,437,37,white,2,0,2);
        paragraph(j<0?paragraphs[g.chap()]:content[j],a,519,b,112,22,mist,0,9);
        string state=done?"已完成":!open?(j==LostShip||j==Cloth?"推进主线后开放":"通关主线后开放"):goal.text;
        rule(a,638,b);text(state,a,687,25,pale,1);
        if(open&&!done)text(goal.hint,a,743,19,white);
        text("已完成 "+std::to_string(g.completed())+" / 7 段支线",x,height-70,18,mist);
        if(open)hint(a,height-70,"↵","追踪任务");hint(a+197,height-70,"Esc","返回");
    }
    void bag(Game&g){
        pageFrame("KEEPSAKES","随身物品","token");
        vector<std::tuple<string,string,string>> items;
        items.push_back({"token",g.stage>=FirstBoat?"拼合的船牌":"半块陶牌","你七岁那年，从水里带回来的东西。"});
        items.push_back({"bread","干粮   ×  "+std::to_string(g.medicine),"按 H 使用一份，恢复 45 点生命。"});
        if(g.printSeen)items.push_back({g.stage>=Autograph?"portrait":"empty","父亲的底片","背面画着一条平底船和三道波纹。"});
        if(g.loaves)items.push_back({"bread","十二份口粮","送往孟卡拉。这些不能当干粮。"});
        if(g.stage>=Shore&&g.stage<Stamp)items.push_back({"seal","船运单","纳赫特亲手交给你的凭证。"});
        if(g.lampLit&&g.stage<=HandOver)items.push_back({"note","莲娜的家书","她要父亲回家以后亲自拆开。"});
        if(g.bridgePass)items.push_back({scenery(std::clamp(g.assistedVia,0,2)),g.keepsake(),"沿途相助的纪念。用它传递平安的消息。"});
        if(g.signature)items.push_back({"seal","盖印的收条","写着船夫的名字。纳赫特。"});
        if(g.sideDone(Cloth))items.push_back({"weaver","蓝边亚麻披肩","按 U 切换衣装。"});
        float cell=(width-186)/4.f;
        for(int i=0;i<items.size()&&i<8;++i){
            auto&[art,name,desc]=items[i];float x=102+i%4*cell,y=211+(i/4)*289;
            picture(art,x,y,cell-29,154);text(name,x,y+189,25,pale,2);
            paragraph(desc,x,y+211,cell-32,69,17,mist);
        }
        select(101,height-71,216,49,0,"返回",true,20);
        hint(width-362,height-47,"Y","随身底片     "+std::to_string(g.countImprints())+" / 36");hot(width-389,height-78,302,57,8);
    }
    void atlas(Game&g){
        int viewRoute=g.slot<5?g.slot:g.path;
        pageFrame("WEST BANK","西岸路线","aerial");
        float x=97,y=230,w=418;
        for(int i=0;i<5;i++){
            bool sel=g.slot==i;
            select(x,y+i*72,w,64,i,std::to_string(i+1)+"   "+routes[i],sel,23);
            text(pyramids[i],x+w-62,y+i*72,18,sel?ink:pale,0,2);
            if(i==g.path)star(x-18,y+i*72,9,ochre);
        }
        select(x,height-79,w,54,5,"返回",g.slot==5,20);
        text("从西驿站出发",x,602,21,ochre,1);
        text(g.routeMileage(viewRoute)+"    ·    "+pyramids[viewRoute],x,643,27,white,2);
        string guide[]={"沿南堤直达工地。留意半路陷进车辙的运石车。","从青旗之间驶过河面。桥心有人在喊救命。","红旗标记了沙谷的路。留意风里一长两短的哨声。","上石阶寻找受伤的刻工。主线结束后可追踪他的线索。","北坡沿线地势开阔。主线结束后，带上书记员的密令。"};
        paragraph(guide[viewRoute],x,689,w,91,19,mist);
        float left=582,top=205,right=width-93,base=height-178,b=right-left;
        box(left,top,b,base-top,0x1D3436,.91,4);
        picture(scenery(viewRoute),left,top,b,159);
        gradient(left,top,b,159,deep,0,.44);
        text(routes[viewRoute],left+31,top+115,32,white,2);
        float k=std::min((b-115.f)/1330.f,(base-top-212.f)/828.f);
        auto unit2=[&](V2 q){return V2{left+65+(q.x+948)*k+(b-122.f-k*1330)*.5f,base-44-(q.y+450)*k};};
        for(int n=0;n<7;n++){
            auto a=unit2(V2{-858.f+183*n,-435.f}),c=unit2(V2{-858.f+183*n,379});
            seg(a.x,a.y,c.x,c.y,mist,.067);
        }
        for(int i=0;i<6;i++){
            auto a=unit2(V2{-924,-420.f+i*153.f}),c=unit2(V2{350,-420.f+i*153.f});
            seg(a.x,a.y,c.x,c.y,mist,.067);
        }
        vector<V2> riverLine;
        for(int i=0;i<25;i++)riverLine.push_back(unit2(V2{224.f+64*sinf(i*.26f),-294.f+29*i}));
        polygon(riverLine,green,.146,false,k*212);
        for(int r:{4,3,2,1,0,viewRoute}){
            vector<V2> stroke;
            auto &route=g.map.roads[r];
            for(float a=81;a<route.length();a+=4)stroke.push_back(unit2(route.at(a).xy));
            polygon(stroke,r==viewRoute?ochre:mist,r==viewRoute?1:.41,false,r==viewRoute?4:1.69);
        }
        for(int i:{0,3,4}){
            auto p=unit2(g.map.roads[i].knots.back().xy);
            polygon({V2{p.x-10,p.y-9},V2{p.x+1,p.y-30},V2{p.x+12,p.y-9}},i==viewRoute||(!i&&viewRoute<3)?ochre:mist);
            text(pyramids[i],p.x+22,p.y-17,18,white,1);round(p.x,p.y,4.3,pale);
        }
        auto station=unit2(Waystation);
        round(station.x,station.y,6,white);text("西驿站",station.x+12,station.y+23,17,white,1,1);
        if(!g.era){auto p=unit2(g.pos.xy);if(p.x>left&&p.x<right&&p.y>top+160&&p.y<base){round(p.x,p.y,6,green);round(p.x,p.y,11,green,.82,false,1.43f);}}
        text("N",right-42,top+205,16,ochre,4,1);star(right-42,top+238,16,pale);
        if(g.racing)text("红沙谷计时赛",left,height-79,17,pale,1);
        else hint(left,height-79,g.routeKeys(),"选路");
        hint(left+194,height-79,"B","关闭地图");
        text(g.road()?"当前    "+routes[g.path]:"金色标出查看的路线",right,height-79,17,mist,0,2);
    }
    void credits(Game&g){
        full("stars");gradient(0,0,width*.758,height,deep,.952,0,true);
        float x=width*.107,y=height*.189;
        emblem(x+44,y,55,pale);
        text("尼罗河回声    /    两颗星",x,y+98,23,ochre,5,0,3);
        text("纳赫特",x-4,y+203,88,white,2,0,6);
        text(g.registry?"西岸船夫，送达口粮十二份":"救过我的人",x,y+277,30,pale,5,0,3);
        rule(x,y+339,411);
        text(g.truth?"“那你后来……学会游泳了吗？”":"“那就好。没白喝那一肚子水。”",x,y+396,24,white,5);
        auto opts=g.choices();for(int i=0;i<2;++i)select(x,y+514+i*62,383,57,i,opts[i],i==g.slot,21);
    }
    void gauge(float x,float y,float w,float frac,Hue c){
        box(x,y,w,6,white,.21,2);box(x,y,clampf(frac)*w,6,c,1,2);
    }
    V2 project(V3 point,Camera cam,float &z){
        V3 p=point-cam.eye;z=simd_dot(p,cam.aim);
        float k=cx()/std::max(.005f,z)/cam.tangent();
        return V2{cx()+simd_dot(p,cam.right())*k,cy()-simd_dot(p,cam.up())*k};
    }
    void pin(Game&g,const Camera &cam,const Goal&q){
        if(q.era>=0&&q.era!=g.era)return;
        float d=g.dist(q.pos);if(d<1.85f)return;
        V3 anchor=vec(q.pos,std::max(0.f,g.height(q.pos))+2.12f);
        if(g.mode==Boat)anchor.z=1.39;
        if(g.stage==RiverMan&&g.tracked<0)anchor.z=2.38;
        float z;V2 p=project(anchor,cam,z);
        if(z<0){float v=wrap(angle(q.pos-g.pos.xy)-g.camYaw);p=V2{v>0?11.f:width-11,cy()};}
        bool behind=p.x<61||p.x>width-61||p.y>height-99||p.y<114;
        p.x=clampf(p.x,83,width-83);p.y=clampf(p.y,191,height-183);
        if(p.x<484&&p.y<218)p.y=220;
        round(p.x,p.y,17,ink,.76);round(p.x,p.y,15,ochre,.934,false,1.36);
        if(behind){
            float a=p.x<=84?PI:p.x>=width-84?0:p.y<cy()?-PI/2:PI/2;
            polygon({p+dir(a)*8.f,p+dir(a+2.36f)*9.f,p+dir(a)*-2.f,p+dir(a-2.36f)*9.f},pale,1,true);
        }else{
            star(p.x,p.y,11.7f,pale);seg(p.x,p.y+19,p.x,p.y+41,ochre,.89,1.5);
        }
        string label=meters(d);
        box(p.x-59,p.y-52,118,28,ink,.78,3);
        text(label,p.x,p.y-38,17,pale,1,1);
    }
    // F has its own slot. Resolve the neighbouring action in the same priority
    // order as interact(): tracked side, main story, other sides, then a local.
    struct Actions{string ride,key,verb;};
    Actions actions(Game&g,Mode target){
        Actions a;
        if(g.life.fallen>0||g.duel||g.flying)return a;
        if(g.aboard())a.ride=g.needsRideStop()?"停稳":g.leaveAction();
        else if(target==Cab||target==Bike)a.ride=g.cityAction(g.cityTarget());
        else if(target!=Foot)a.ride=target==Horse?"骑上单马":target==Boat?"登"+g.boatName(g.boatTarget()):"上"+modeNames[target];
        auto side=[&](int i){
            if(i<0||!g.sideAvailable(i)||!g.near(g.sideGoal(i)))return false;
            if(i==Race&&g.side[i]==1){
                if(!g.aboard()&&target!=Horse){a.key="G";a.verb="走近单马";}
            }else if(!g.aboard()||(i==LostShip&&!g.side[i])){
                a.key="E";a.verb=g.sideGoal(i).verb;
            }
            return true;
        };
        if(side(g.tracked))return a;
        auto main=g.mainGoal();
        if(g.stage!=Finished&&g.near(main)){
            if(g.stage==Station||g.stage==FirstBoat||g.stage==FinalBoat){
                if(a.ride.empty()&&g.tracked<0){a.key="G";a.verb="走近载具";}
            }else if(g.stage==EnterPast||g.stage==EnterToday){
                if(!g.aboard()){a.key="T";a.verb=main.verb;}
            }else if(g.stage==RiverMan||g.stage==Reflections){
                if(g.mode==Boat){a.key="E";a.verb=main.verb;}
            }else if(!g.aboard()||g.stage==HelpCart||g.stage==Ambush||g.stage==GoBack){
                a.key="E";a.verb=main.verb;
            }
            return a;
        }
        for(int i=0;i<SideCount;i++)if(side(i))return a;
        if(!g.aboard()&&!g.near(main))if(auto talk=g.nearNpc()){
            a.key="E";a.verb="交谈";
            if(auto place=g.address(*talk);place&&place->indoors)a.verb="拜访"+place->title;
        }
        return a;
    }
    void cityLabels(Game&g,const Camera&cam){
        if(!g.rideAvailable(Cab))return;
        int target=g.cityTarget();
        vector<std::pair<float,int>> near;
        for(auto&[id,v]:g.cityCars){
            auto&r=g.cityMount(id);
            if(id==target)near.emplace_back(-1.f,id);
            else if(g.settings.showHints&&!g.cityMoving(id)&&g.dist(r.p.xy)<15.f&&fabsf(r.p.z-g.pos.z)<1.55f)
                near.emplace_back(g.dist(r.p.xy),id);
        }
        std::sort(near.begin(),near.end());
        vector<V2> placed;
        for(auto [d,id]:near){
            auto&r=g.cityMount(id);auto&v=g.cityCars.at(id);
            float z;V2 p=project(r.p+up(v.bus?2.54f:v.kind==Cab?1.85f:v.cycle?1.36f:1.56f),cam,z);
            if(z<=0||p.x<106||p.x>width-106||p.y<0||p.y>height-180)continue;
            bool selected=id==target;
            if(!selected&&!g.cityReach(id,g.pos.xy,r.p.xy))continue;
            p.y=clampf(p.y,193,height-224);
            if(std::any_of(placed.begin(),placed.end(),[&](V2 q){return fabsf(p.x-q.x)<192&&fabsf(p.y-q.y)<54;}))continue;
            string label=selected?"F  "+g.cityAction(id):"可驾驶 · "+v.name;
            float w=std::max(104.f,21+float([ns(label) length])*17);
            box(p.x-w/2,p.y-17,w,34,selected?ochre:deep,.93,4);
            text(label,p.x,p.y,17,selected?deep:pale,1,1);
            polygon({p+V2{-6,17},p+V2{6,17},p+V2{0,25}},ochre);
            placed.push_back(p);if(placed.size()==3)break;
        }
    }
    void rideLabels(Game&g,const Camera&cam,Mode target){
        if(g.aboard())return;
        if(g.era){cityLabels(g,cam);return;}
        V2 last={-500,-500};
        for(Mode m:{Cab,Bike,Boat}){
            if(!g.rideAvailable(m))continue;
            auto&r=m==Boat&&target==Boat?g.ship(g.boatTarget()):g.mounts[m];
            bool selected=target==m;
            if(!selected){
                if(!g.settings.showHints||m==Boat||g.dist(r.p.xy)>24.f)continue;
                if(fabsf(r.p.z-g.pos.z)>1.55f||!g.rideReach(g.pos.xy,r.p.xy,m))continue;
            }
            float z;V2 p=project(r.p+up(m==Cab?1.85f:m==Bike?1.56f:1.05f),cam,z);
            if(z<=0||p.x<90||p.x>width-90||p.y<0||p.y>height-180)continue;
            // Keep the label below the quest panel even when its projected anchor
            // rises above it at close range. Leave space for the action bar below.
            p.y=clampf(p.y,193,height-224);
            if(fabsf(p.x-last.x)<154&&fabsf(p.y-last.y)<58)p.y=last.y+(last.y<cy()?60:-60);
            last=p;
            float wide=selected?93:146;
            box(p.x-wide/2,p.y-17,wide,34,selected?ochre:deep,.93,4);
            text(selected?(m==Boat?g.boatName(g.boatTarget()):modeNames[m]):"可驾驶 · "+modeNames[m],p.x,p.y,17,selected?deep:pale,1,1);
            polygon({p+V2{-6,17},p+V2{6,17},p+V2{0,25}},ochre);
        }
    }
    void actionBar(Game&g,const Camera&cam,float y){
        Mode target=g.nearestRide();
        rideLabels(g,cam,target);
        Actions a=actions(g,target);
        // Reserve the side panels for health and speed, even with both F and E.
        float cap=(width-855.f-10.f)*.5f;
        auto span=[cap](const string&s){return s.empty()?0.f:clampf(86+float([ns(s) length])*22,162.f,cap);};
        float left=span(a.ride),right=span(a.verb);
        float x=cx()-(left+right+(left&&right?10.f:0.f))*.5f;
        auto draw=[&](string k,string verb,float w,Hue accent){
            if(!w)return;
            box(x,y-26,w,52,deep,.94,5);
            key(k,x+18,y,accent);text(verb,x+62,y,21,accent,1,0,0,1,w-76);
            x+=w+10;
        };
        draw("F",a.ride,left,ochre);
        draw(a.key,a.verb,right,white);
    }
#include "CombatHUD.inl"
    void status(Game&g,const Camera&cam){
        if(g.portraitMode){
            if(g.lensClean)return;
            gradient(0,0,width,159,deep,.68,0);
            gradient(0,height-186,width,186,deep,0,.86);
            text("人像    /    "+string(leads[g.hero]),66,61,25,white,2,0,3.5);
            string glass=fmt(18.f/cam.tangent(),0)+" mm     ƒ / "+fmt(g.apertureValue(),2);
            text(glass,width-66,61,21,pale,4,2,1.4);
            if(g.toastLeft>0)text(g.toast,cx(),62,20,pale,1,1);
            else if(g.renderBusy)text("Blender 正在渲染    "+clockText(now()-g.renderStart),cx(),62,19,pale,1,1);
            text("鼠标  环绕      滚轮  变焦      Tab  光圈      G  视线      N  光照      空格  隐藏界面      M  用 Blender 拍摄      Esc  返回",
                 cx(),height-58,20,white,1,1,.38,1,width-120);
            return;
        }
        if(g.hideUI)return;auto q=g.goal();
        float x=53,y=height-75;
        if(playingBackground.empty()){
            gradient(0,0,width,208,deep,.455,0);
            gradient(0,height-188,width,188,deep,0,.624);
            CGContextFlush(ctx);
            playingBackground.resize(stride*pixH);
            memcpy(playingBackground.data(),surface[seq].contents,playingBackground.size());
        }
        if(g.stage!=Finished||g.tracked>=0)pin(g,cam,q);
        float w=453;
        box(x-9,38,w,126,deep,.812,4);
        box(x-9,38,3,126,ochre,.96);
        star(x+21,65,8.3f,ochre);
        string topic=g.tracked<0?chapterLabel(g.chap(),"    /    "):"支线    /    "+sideNames[g.tracked];
        text(topic,x+42,65,17,ochre,1,0,1.65);
        text(q.text,x+14,103,26,white,2,0,1.3,1,w-33);
        text(q.era>=0&&g.era!=q.era?"按 T 往返两个时代":q.hint,x+14,141,16,mist,0,0,.28,1,w-39);
        if(g.settings.showHints){
            box(width-372,40,325,52,deep,.736,4);
            hint(width-357,66,"J","手记");hint(width-253,66,"B","地图");hint(width-152,66,"K","按键");
        }
        combatVitals(g,cam,x,y);
        actionBar(g,cam,y-57);
        if(g.aboard()){
            auto&r=g.ride();
            float right=width-53;
            box(right-357,y-72,357,111,deep,.807,4);
            text(g.mode==Boat?g.boatName(g.vessel):g.cityActive()>=0?g.cityName(g.cityActive()):modeNames[g.mode],right-334,y-44,18,ochre,1);
            text(fmt(fabsf(r.speed)*3.6f,0)+" km/h",right-22,y-43,24,white,4,2);
            if(g.road()){
                text(r.sign==1?routes[r.path]+"   /   "+pyramids[r.path]:g.facingStationAtStop()?"西驿站   /   选路后出发":"返回西驿站",right-333,y-4,18,white);
                float progress=r.s/g.map.roads[r.path].length();gauge(right-333,y+17,310,progress,ochre);
                if(r.cruise)text("巡航",right-218,y-44,16,green,1);
            }else text(g.mode==Boat?"W 划船    A / D 转向    空格 制动":"W / S 驾驶    空格 制动",right-332,y+4,17,white);
            if(g.racing)text("计时赛   "+fmt(g.raceTime)+"  /  68 秒",cx(),123,27,pale,1,1);
        }else if(g.settings.showHints){
            string a=g.flying?"空格升高    C 下降    Q 落地":g.swim?"C 下潜    F 登船":g.duel?"左键 连击    右键 格挡    H 恢复":"Shift 奔跑     空格 跳跃     X 视角";
            if(int n=g.roomToRead();n>=0){
                int id=g.exposureAt(n);
                if(id>=0)a="Y   "+(g.canExhibit()?string("第三十七张"):string(g.noted(n)?"重看  ":"近看  ")+g.archive().places[id].photos[3].title);
            }
            box(width-402,y-23,354,50,deep,.761,3);text(a,width-225,y+2,17,white,0,1);
        }
        if(g.settings.showHints){
            string a=g.road()?"Z 巡航    V 掉头    Shift 加速":g.mode==Boat?"G 自动划船    X 视角":g.guided?"G 停止引路":g.mode==Foot?"G 引路     0 人物     I 背包     M 取景     Esc 暂停":"A / D 转向    X 视角";
            if(g.mode==Foot&&!g.flying&&!g.duel&&!g.swim){
                a="F 上下载具     "+a;
                if(g.stage==Finished||(g.stage>=Market&&g.stage<=Station)||(g.stage>=HandOver&&g.stage<=FinalBoat))
                    a+="     T 穿越";
            }
            if(g.ferryStop())a="[  ] 选船    F 登船    走开取消选船";
            shadow(true);text(a,cx(),y+11,17,white,0,1,.61,1,width-855);shadow(false);
        }
        if(g.toastLeft>0&&!g.toast.empty()){
            float ht=g.detail.empty()?41:72;
            box(cx()-279,41,558,ht,deep,.846f,3);
            text(g.toast,cx(),62,19,pale,1,1,1,1,515);
            text(g.detail,cx(),92,16,white,0,1,.37f,1,515);
        }else if(g.bannerLeft>0&&g.settings.showHints){
            float a=clampf(g.bannerLeft*1.71f);gradient(cx()-316,0,632,164,deep,.61*a,0);
            shadow(true);
            if(g.banner!=chapterNumber(g.chap()))text(chapterNumber(g.chap()),cx(),53,17,pale,5,1,6,a);
            text(g.banner,cx(),98,36,white,2,1,6,a);shadow(false);
        }
        if(g.saveLeft>0||g.renderBusy){
            box(width-321,104,274,34,deep,.71,2);
            text(g.renderBusy?"Blender 渲染中   "+clockText(now()-g.renderStart):"进度已保存",width-63,121,16,pale,0,2);
        }
    }
    Tex draw(Game&g,GPU&gpu,Camera cam,int w,int h){
        const int next=(seq+1)%3;
        if(g.page==Playing&&ctx&&pixW==w&&pixH==h&&!playingBackground.empty()&&!g.renderBusy&&!g.portraitMode&&!g.hideUI){
            probe.clear();
            recording=true;
            status(g,cam);
            recording=false;
            if(probe.data==cached[seq].data)return texture[seq];
            patch=probe.damage(cached[next]);
            if(CGRectIsNull(patch)){
                seq=next;ctx=ring[seq];hit.clear();
                return texture[seq];
            }
            repainting=!CGRectIsInfinite(patch);
            std::swap(cached[next],probe);
        }else cached[next].clear();
        return drawImmediate(g,gpu,cam,w,h);
    }
    Tex drawImmediate(Game&g,GPU&gpu,Camera cam,int w,int h){
        start(gpu,w,h,g.page==Playing&&!g.hideUI&&!g.portraitMode);
        switch(g.page){
            case Title:title(g);break;
            case Exhibition:exhibition(g);break;
            case Casting:casting(g);break;
            case Playing:status(g,cam);break;
            case Dialogue:dialogue(g);break;
            case Decide:decision(g);break;
            case Developing:developing(g);break;
            case Pause:pause(g);break;
            case Journal:journal(g);break;
            case Bag:bag(g);break;
            case Atlas:atlas(g);break;
            case Help:help(g);break;
            case Options:preference(g);break;
            case Credits:credits(g);break;
            case Vista:vista(g);break;
            case Prints:contactBook(g);break;
        }
        return finish();
    }
};
}
using Look::HUD;
