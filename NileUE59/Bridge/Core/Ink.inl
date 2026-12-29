    // The play overlay consists of positioned primitives. Keep the exact
    // primitive stream for each of the three surfaces, including glyphs, alpha
    // and projected coordinates. If only a badge moves, restore BOTH locations
    // from the untouched background, then paint intersecting layers in order.
    // Other screens (menus, photographs, etc.) use immediate composition.
    struct DisplayList {
        struct Mark {size_t begin,len;CGRect extent;};
        vector<unsigned char> data;
        vector<Mark> marks;
        void clear(){data.clear();marks.clear();}
        void bytes(const void* src,size_t n){
            auto p=static_cast<const unsigned char*>(src);
            data.insert(data.end(),p,p+n);
        }
        template<class T>void put(const T& item){
            static_assert(std::is_arithmetic_v<T>);
            bytes(&item,sizeof(item));
        }
        void put(const string& label){put(label.size());bytes(label.data(),label.size());}
        void put(const vector<V2>& path){put(path.size());if(!path.empty())bytes(path.data(),path.size()*sizeof(V2));}
        template<class... Args>void add(CGRect bounds,char kind,const Args&... args){
            size_t offset=data.size();
            data.push_back(kind);(put(args),...);
            marks.push_back({offset,data.size()-offset,bounds});
        }
        CGRect damage(const DisplayList& old)const{
            // Fall back to a complete draw if a panel appeared or disappeared.
            if(old.marks.size()!=marks.size())return CGRectInfinite;
            CGRect result=CGRectNull;
            for(size_t i=0;i<marks.size();i++){
                auto &a=marks[i],&b=old.marks[i];
                if(a.len==b.len&&!memcmp(data.data()+a.begin,old.data.data()+b.begin,a.len))continue;
                result=CGRectUnion(result,CGRectUnion(a.extent,b.extent));
            }
            return result;
        }
    };
    DisplayList cached[3],probe;
    bool recording=false,repainting=false;
    CGRect patch=CGRectNull;
    bool outside(CGRect r)const{return repainting&&!CGRectIntersectsRect(patch,r);}
    static CGRect labelArea(const string& s,float x,float y,float size,int align,float spacing,float maxWidth){
        // Conservative logical bounds include Songti ascenders and the largest
        // blurred shadow in status(). Text layout itself stays in Core Text.
        float len=std::min(maxWidth+size*2.f,(size*1.52f+fabsf(spacing))*float(s.size()));
        float pad=size+27.f;
        return CGRectMake(x-(align==1?len*.5f:align==2?len:0)-pad,y-pad,len+pad*2,pad*2);
    }
    // Convert the damage to integral device pixels. Copy only complete rows
    // of the affected span and keep the CGContext clip on the same boundary.
    void restorePatch(){
        CGRect pixels=CGRectIntersection(CGRectMake(0,0,pixW,pixH),
            CGRectIntegral(CGContextConvertRectToDeviceSpace(ctx,patch)));
        if(CGRectIsNull(pixels)||pixels.size.width* pixels.size.height>pixW*pixH*.67){
            repainting=false;return;
        }
        int x=int(pixels.origin.x),y=int(pixels.origin.y);
        int w=int(pixels.size.width),h=int(pixels.size.height);
        if(x<0||y<0||w<=0||h<=0||x+w>pixW||y+h>pixH){repainting=false;return;}
        auto dst=static_cast<unsigned char*>(surface[seq].contents);
        for(int r=y;r<y+h;r++){
            auto offset=r*stride+x*4;
            memcpy(dst+offset,playingBackground.data()+offset,w*4);
        }
        patch=CGContextConvertRectToUserSpace(ctx,pixels);
        CGContextSaveGState(ctx);
        CGContextClipToRect(ctx,patch);
    }
