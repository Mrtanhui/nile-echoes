    void contactBook(Game&g){
        const float x=cx()-724,y=cy()-402;
        int selected=g.exposureKey();
        auto& wall=g.archive();auto& p=wall.places[g.exposureAt(selected)];
        auto& item=p.photos[3];
        bool found=g.noted(selected),ready=g.plateReady(p,found?3:0);
        int made=g.countStrip(g.stripAt);
        box(0,0,width,height,0x07171C);
        gradient(0,0,width,height*.68,0x244346,.48,0);
        emblem(x+34,y+40,31,pale);
        text("随身底片",x+87,y+36,37,pale,2,0,2.7);
        text("可选合照     /     已记录 "+std::to_string(g.countImprints())+" 格，共 36 格",x+270,y+40,20,mist,0,0,.51);
        float tabs=x+773;
        for(int i=0;i<6;i++){
            bool on=i==g.stripAt;
            float b=tabs+77*i;
            box(b,y+18,65,40,on?pale:deep,on?.97:.74,3);
            text(serial(i+1),b+27,y+38,17,on?ink:white,4,1,1.16);
            if(g.countStrip(i)==6)star(b+50,y+38,6,on?ink:ochre);
            else if(g.countStrip(i))round(b+50,y+38,2.4,on?ink:ochre);
            hot(b,y+13,69,54,10+i);
        }
        hint(x+1327,y+38,"Y","收起");hot(x+1305,y+8,143,60,20);
        seg(x,y+87,x+1448,y+87,line,.71);
        float top=y+117,sz=916,ph=sz*9/16,r=x+958;
        box(x-1,top-1,sz+2,ph+2,line,.6);
        if(found&&!ready){
            box(x,top,sz,ph,0x183438);
            for(int i=0;i<26;i++)for(float edge:{24.f,ph-38})
                box(x+17+i*34.6f,top+edge,17,14,ink,.77,2);
            emblem(x+sz*.5f,top+ph*.38f,49,ochre);
            text(p.name+"   /   已记录",x+sz*.5f,top+ph*.53f,30,pale,2,1,2);
            text("这张近照还未装入影集",x+sz*.5f,top+ph*.64f,20,mist,0,1,.6);
        }else picture(found?"Album/"+item.image:"Thumb/"+p.key,x,top,sz,ph);
        if(!found){
            box(x,top,sz,ph,ink,.53);
            text("尚未记录",x+sz/2,top+ph*.47f,34,pale,2,1,4.1);
            text("亲自走进"+p.name+"，按 Y 近看",x+sz/2,top+ph*.59f,20,white,0,1,.68);
        }
        gradient(x,top+ph-121,sz,121,deep,0,.82);
        text((p.era?"开罗":"古埃及")+string("    /    ")+p.name,x+29,top+ph-37,20,white,1,0,1);
        text(serial(1+g.stripAt*6+g.plateAt)+"   /   36",x+sz-27,top+ph-37,17,pale,4,2,1.5);
        if(ready)hot(x,top,sz,ph,21);
        auto& entry=g.strip(g.stripAt);
        text("第 "+serial(1+g.stripAt)+" 条    /    "+entry.title,r,top+14,19,ochre,1,0,1.36);
        text(item.title,r-1,top+72,35,white,2,0,1.62,1,480);
        paragraph(found?item.caption:"在影集里可以先看全景。走进屋里留下一张底片，才能在这里读到它的故事。",r,top+119,470,112,20,mist,0,8);
        seg(r,top+232,x+1448,top+232,line,.52);
        text("写给父亲    /    "+std::to_string(made)+" 张，共 6 张",r,top+269,18,ochre,0,0,.66);
        string letter=made==6?entry.line:"这条底片还有 "+std::to_string(6-made)+" 格。把它拍完，我就知道今天该给你写些什么了。";
        paragraph(letter,r,top+302,472,154,21,pale,5,8);
        auto action=[&](float l,float w,int k,string word,bool focus){
            box(l,top+460,w,55,focus?pale:0x284247,1,3);
            text(word,l+w/2,top+487,18,focus?ink:white,1,1,.46,1,w-24);hot(l,top+458,w,60,k);
        };
        if(ready)action(r,201,21,found?"P   查看大图":"P   查看全景",false);
        else text(found?"近照暂缺":"全景暂缺",r+100,top+487,18,mist,0,1);
        if(g.canReplay())action(r+220,268,24,"R    重看第三十七张",true);
        else if(g.canExhibit())action(r+220,268,23,"回车    和莱拉合照",true);
        else if(g.lastExposure()&&selected!=18)action(r+220,268,25,"T    翻到照相馆",true);
        else if(g.canVisit())action(r+220,268,22,"F    到这间屋的门外",true);
        else if(made==6)text("这一条已经拍完了",r+355,top+488,18,pale,0,1);
        float bottom=y+664;
        for(int i=0;i<6;i++){
            float left=x+i*154.3f;
            int code=entry.places[i];bool ok=g.noted(code),sel=i==g.plateAt;
            auto&q=wall.places[g.exposureAt(code)];
            box(left,bottom,144,92,0x132F33);
            if(ok)picture("Strip/"+q.photos[3].image,left,bottom,144,92);
            gradient(left,bottom+25,144,67,deep,.0,.97);
            text(serial(i+1),left+10,bottom+18,15,pale,4);
            if(ok)star(left+126,bottom+17,6,pale);
            text(q.name,left+72,bottom+71,16,white,1,1,0,1,132);
            outline(left-2,bottom-2,148,96,sel?ochre:mist,sel?1:.31,sel?2.1:.61);
            hot(left-2,bottom-2,148,96,i);
        }
        hint(r,bottom+19,"W / S","切换底片");hint(r+248,bottom+19,"A / D","换一格");
        string end=g.canReplay()?leads[g.souvenir]+"和莱拉的合照，挂在照相馆左墙。":g.canExhibit()?"六条底片齐了。按回车，给自己留一张。":
            g.lastExposure()?"进现代照相馆，按 Y 后回车拍合照。":g.countImprints()==36?
            "先把纳赫特的相片挂上墙，再回来合照。":"走进屋内按 Y 记录。主线结局无需集齐。";
        text(end,r,bottom+73,18,green,0,0,.47,1,484);
    }
