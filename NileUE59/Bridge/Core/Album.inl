    static string serial(int i){return (i<10?"0":"")+std::to_string(i);}
    void photoIndex(Game& g){
        const auto&book=g.archive();
        const auto&p=g.candidate();auto&s=g.currentShelf();
        float x=cx()-730,y=cy()-391;
        box(0,0,width,height,0x07191D);
        gradient(0,0,width,height*.72,0x1F4445,.38,0);
        emblem(x+36,y+43,35,pale);
        text("两 岸 影 集",x+96,y+31,36,pale,2,0,2.7);
        text("N I L E    /    O B S E R V A T I O N S",x+99,y+71,11,ochre,4,0,.36);
        text(std::to_string(book.places.size())+" 处全景     ·     "+std::to_string(book.count)+" 张照片",x+1274,y+42,19,mist,0,2,1.3);
        outline(x+1322,y+17,138,49,line,.82,1.1);
        text("P    返回游戏",x+1391,y+42,16,pale,1,1,.56);hot(x+1321,y+15,142,56,8);
        seg(x,y+109,x+1460,y+109,line,.6);
        seg(x+266,y+109,x+266,y+712,line,.37);
        for(int j=0;j<book.sections.size();j++){
            auto&u=book.sections[j];
            float t=y+141+j*49.7;bool selected=p.group==j;
            if(selected){box(x,t,242,46,pale,.098);box(x,t,3,46,ochre);}
            text(serial(j+1),x+22,t+23,15,selected?ochre:mist,4,0,.4,selected?1:.71);
            text(u.section,x+69,t+23,21,selected?pale:mist,selected?1:0,0,1.1,1,141);
            if(selected)star(x+222,t+23,6,ochre);
            hot(x,t,242,48,100+j);
        }
        float left=x+307;
        text(s.section,left,y+178,36,pale,2,0,2);
        text(s.subtitle,left+271,y+181,19,mist,0,0,.72);
        text(serial(s.start+1)+"   —   "+serial(s.start+s.count),x+1460,y+180,17,ochre,4,2,1.8);
        for(int j=0;j<s.count;j++){
            int i=s.start+j;const auto&q=book.places[i];
            float l=left+292.5f*(j%4),t=y+235+((j/4)*221);
            bool sel=i==g.catalogCursor;
            box(l,t,275,202,ink);
            picture("Thumb/"+q.key,l,t,275,155);
            if(!sel)box(l,t,275,155,deep,.114);
            gradient(l,t,275,69,deep,.56,0);
            text(serial(i+1),l+14,t+19,15,pale,4,0,.64);
            text(std::to_string(q.photos.size()-1)+" 张",l+259,t+19,14,white,1,2,.45);
            if(i==g.vistaIndex)star(l+246,t+129,10,pale);
            box(l,t+155,275,47,sel?pale:0x142C30,1);
            text(std::to_string(j+1),l+16,t+179,17,sel?ink:ochre,4);
            text(q.name,l+46,t+179,20,sel?ink:white,sel?1:0,0,.41,1,207);
            if(sel)outline(l-4,t-4,283,210,ochre,1,2);
            hot(l,t,275,202,j);
        }
        seg(x,y+712,x+1460,y+712,line,.52);
        float l=hint(x,y+758,"W / S","切换章节");
        l=hint(l+21,y+758,"← →","选择全景");l=hint(l+21,y+758,"Enter","查看");
        hint(l+21,y+758,"Tab","收起目录");hot(l+8,y+733,184,53,9);
        text(p.photos[0].caption,x+1460,y+757,18,pale,5,2,.45,1,688);
    }
    void vista(Game&g){
        if(g.directory){photoIndex(g);return;}
        if(g.photoOnly)return;
        auto& place=g.location();auto& photo=g.print();auto& s=g.currentShelf();
        gradient(0,0,width,198,deep,.87,0);
        gradient(0,height-238,width,238,deep,0,.94);
        emblem(78,77,33,pale);
        text(s.section+"   /   "+serial(g.vistaIndex+1)+"    ·    "+(place.era?"开罗":"古埃及"),132,54,17,pale,1,0,1.86);
        string title=g.printIndex?photo.title:place.name;
        text(title,130,97,37,white,2,0,2,1,640);
        if(g.printIndex)text(place.name+"     /     "+photo.kind,132,140,17,white,0,0,1.2);
        auto chip=[&](float x,float w,string k,string word,int action){
            box(x,43,w,45,deep,.68,3);outline(x,43,w,45,pale,.46);
            text(k,x+15,65,16,ochre,4);
            text(word,x+w-16,65,17,white,1,2,.6);
            hot(x,40,w,53,action);
        };
        if(g.canVisit())chip(width-496,157,"F",place.room>=0?"到店门口":"到附近",10);
        chip(width-319,136,"Tab","目录",9);chip(width-163,110,"P","退出",8);
        bool metalProof=!g.printIndex&&g.location().era==1&&g.location().room>=7&&g.location().room<=20;
        text(metalProof?string("METAL    /    360°"):"BLENDER   /   CYCLES      "+string(g.printIndex?"PHOTO":"360°"),width-53,117,13,mist,4,2,1.7);
        int n=(int)place.photos.size();
        float w=std::min(135.f,(width-358)/n),start=cx()-n*w*.5f,b=height-132;
        string caption=photo.caption;
        if(caption.empty())caption=place.photos[0].caption;
        shadow(true);text(caption,cx(),b-40,22,white,5,1,1,1,width-320);shadow(false);
        for(int j=0;j<n;j++){
            auto& pic=place.photos[j];
            float x=start+j*w;bool selected=j==g.printIndex;
            box(x+3,b,w-6,43,selected?pale:deep,selected?.979:.78,3);
            string label=j==0?"360°":place.room>=0?pic.kind:serial(j)+"   "+pic.kind;
            text(label,x+w*.5f,b+21,17,selected?ink:white,selected?1:0,1,.49,1,w-16);
            hot(x+3,b,w-6,43,20+j);
        }
        for(int sign:{-1,1}){
            float c=cx()+(n*w*.5f+35)*sign;
            box(c-24,b,48,43,deep,.68,3);
            text(sign<0?"Q":"E",c,b+22,19,ochre,4,1);
            hot(c-24,b,48,43,sign>0?13:14);
        }
        float l=cx()-474,foot=height-40;
        l=hint(l,foot,"A / D","换地点");l=hint(l+12,foot,"Q / E","翻照片");
        l=hint(l+12,foot,"R","复位");l=hint(l+12,foot,"空格","隐藏界面");
        text(string(g.printIndex?"放大后拖动":"拖动或方向键环视")+"    ·    滚轮变焦",l+14,foot,17,white);
        for(int sign:{-1,1}){
            float a=sign<0?55:width-55;
            round(a,cy(),24,deep,.44);
            seg(a-4*sign,cy()-10,a+5*sign,cy(),pale,.94,2);
            seg(a-4*sign,cy()+10,a+5*sign,cy(),pale,.94,2);
            hot(a-30,cy()-32,60,64,sign<0?11:12);
        }
    }
