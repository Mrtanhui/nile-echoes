#pragma once
#include "Visual.hpp"
#include "../Core/Photography.hpp"

// All games, including the old-schema fixtures, live under the test's own QA directory.
struct EndingChecks:Showcase{
    using Showcase::Showcase;
    void expect(bool ok,string what){Checks::assertOn(g,ok,"endings / "+what);}
    void changeLead(int id){
        g.tap(K::Zero);expect(g.page==Casting,"casting");
        g.tap(K::One+id);g.tap(K::Return);
        expect(g.page==Playing&&g.hero==id&&g.resume()&&g.hero==id,"change and resume");
    }
    vector<V3> blankMat;
    void checkPrint(const string &label){
        // The fixed left-wall camera sees only the new frame in this central
        // rectangle. A texture being loaded is not proof it reached the wall.
        NSString *file=[path stringByAppendingPathComponent:ns(label+".png")];
        NSBitmapImageRep *img=[NSBitmapImageRep imageRepWithData:[NSData dataWithContentsOfFile:file]];
        expect(img&&img.pixelsWide==w&&img.pixelsHigh==h,"left wall capture");
        vector<V3> samples;
        for(int y=-3;y<=3;++y)for(int x=-5;x<=5;++x){
            NSColor *c=[[img colorAtX:w/2+x*w/20 y:h/2+y*h/14] colorUsingColorSpace:[NSColorSpace sRGBColorSpace]];
            expect(c!=nil,"left wall color");
            samples.push_back(V3{float(c.redComponent),float(c.greenComponent),float(c.blueComponent)});
        }
        if(label=="left-before"){blankMat=samples;return;}
        expect(blankMat.size()==samples.size(),"left wall reference");
        float change=0;
        for(size_t j=0;j<samples.size();++j)change+=simd_length(samples[j]-blankMat[j]);
        change/=samples.size();
        fprintf(stderr,"MR31 %s mean RGB distance from empty mat %.4f\n",label.c_str(),change);
        if(label.rfind("left-after-",0)==0)expect(change>.03f,"portrait visible on left wall");
    }
    void frame(string label,bool left){
        auto cam=left?Camera::look(V3{366.977,-215.983,4.18},V3{366.109507,-215.983,4.18},46.4):
                      Camera::look(V3{368.113,-216.65,4.121},V3{368.113,-215.518,4.121},42);
        bool first=g.first;g.first=true;
        record(label,4,false,cam);
        if(left)checkPrint(label);
        if(label=="left-after-0"){
            Frame f(r.world[1]);g.present(f,1.f/60);f.cam=cam;
            expect(StudioRender::jobFile(f,[path stringByAppendingPathComponent:@"camera"],"Nile",768,432,5,false),"camera job");
        }
        g.first=first;
    }
    void journeys(){
        for(int k=0;k<4;k++)@autoreleasepool{
            bool reveal=k&1,ledger=k&2;
            auto snap=[&](string shot){
                if(shot=="end"){
                    expect(g.page==Credits&&g.truth==reveal&&g.registry==ledger&&g.countImprints()==0,"independent choices without collection");
                    expect(g.speech.size()>=2&&has(g.speech[g.speech.size()-2].words,ledger?"交接簿":"救过我")&&
                           has(g.speech.back().words,reveal?"游泳":"点早一点"),"two echoes");
                    record(string("credits-")+(reveal?"truth-":"quiet-")+(ledger?"ledger":"personal"),1);
                }
                if(k!=0)return;
                if(shot=="stage26"){
                    expect(g.near(g.mainGoal())&&g.dist(Studio)>1,"reach back wall");
                    record("hang-prompt",2);frame("back-before",false);expect(!r.revealed,"print not hung yet");
                }
                if(shot=="talk1"||shot=="talk3"||shot=="talk8"||shot=="decide16"||shot=="decide17"||
                   shot=="talk17"||shot=="decide21"||shot=="decide25"||shot=="talk26")record(shot,1);
            };
            Checks::story(g,ledger?2:0,false,reveal,snap);
            if(!k){frame("back-after",false);expect(r.revealed,"hung portrait");}
            changeLead((k+1)%4);
            expect(g.truth==reveal&&g.registry==ledger&&g.signature&&g.stage==Finished,"preserve choices on lead change");
            fprintf(stderr,"PASS ending truth=%d registry=%d hero=%d negatives=0\n",reveal,ledger,g.hero);
        }
    }
    void oldSaves(){
        NSString*slot=g.support(@"Journey.plist");
        auto old=[NSMutableDictionary dictionaryWithContentsOfFile:slot];
        [old removeObjectsForKeys:@[@"negatives",@"souvenir",@"hero"]];
        expect([old writeToFile:slot atomically:YES]&&g.resume()&&g.truth&&g.registry&&g.stage==Finished&&
            g.hero==0&&!g.countImprints()&&!g.canReplay()&&g.souvenir==-1,"schema 3 before Y");
        old[@"negatives"]=@(UINT64_MAX);
        expect([old writeToFile:slot atomically:YES]&&g.resume()&&g.countImprints()==36&&!g.canReplay(),"mask high bits, no souvenir");
        old[@"souvenir"]=@4;
        expect([old writeToFile:slot atomically:YES]&&g.resume()&&!g.canReplay(),"invalid souvenir");
        // If supplied, exercise an untouched snapshot written by the unmodified game as well.
        NSString*base=[[path stringByDeletingLastPathComponent] stringByAppendingPathComponent:@"基线/playtest/Journey.plist"];
        if([NSFileManager.defaultManager fileExistsAtPath:base]){
            auto prior=[NSDictionary dictionaryWithContentsOfFile:base];
            expect([prior writeToFile:slot atomically:YES]&&g.resume()&&g.stage==FirstBoat&&g.loaves==12&&
                g.printSeen&&g.souvenir==-1,"original stage 7 checkpoint");
            fprintf(stderr,"PASS unmodified baseline checkpoint stage=%d loaves=%d\n",g.stage,g.loaves);
        }
        fprintf(stderr,"PASS schema 3 missing fields, high bits, missing/invalid souvenir\n");
    }
    void roadside(){
        for(int route=0;route<3;route++)for(bool help:{false,true}){
            g.begin();Checks::say(g);g.stage=HelpCart;g.path=route;g.loaves=12;g.warp(g.mainGoal().pos,0,0);
            g.tap(K::E);Checks::decide(g,help?0:2);
            expect(g.stage==Ambush&&g.resume()&&g.helped==help&&g.bridgePass==help&&g.assistedVia==(help?route:-1),"help save");
            g.warp(g.mainGoal().pos,0);g.tap(K::E);
            expect(g.page==Decide&&has(g.labels[1],help?array<string,3>{"通行牌","双结绳","铜哨"}[route]:
                array<string,3>{"岔路口","口信","红旗"}[route]),"different evidence");
            auto pass=g.labels[1];Checks::decide(g,1);
            expect(g.stage==Deliver&&g.loaves==12&&!g.duel,"peace with or without help");
            g.warp(Plateau,0);g.tap(K::E);Checks::say(g);
            g.tap(K::E);Checks::decide(g,1);g.tap(K::E);Checks::decide(g,1);
            expect(g.signature&&g.stage==GoBack&&has(g.speech.back().words,"最后一班车")==!help,"return witness");
            fprintf(stderr,"PASS roadside route=%d helped=%d pass=%s reply=%s\n",route+1,help,pass.c_str(),g.speech.back().words.c_str());
        }
    }
    void collect(){
        g.begin();Checks::say(g);
        g.stage=Hang;g.lampLit=g.printSeen=g.signature=true;
        // Exercise every actual room threshold and Y. Studio last, so 35/36 is tested inside.
        int total=0;
        for(int n=0;n<36;n++){
            int key=(n+19)%36,index=g.exposureAt(key);
            expect(index>=0,"complete room directory");
            const auto& place=g.archive().places[index];const auto& room=g.map.rooms[place.era][place.room];
            if(key==18){
                g.warp(Studio,0,1);g.tap(K::I);g.tap(K::Y);g.tap(K::R);
                expect(g.page==Prints&&!g.canReplay()&&!g.canExhibit()&&g.countImprints()==35,"bag doesn't record");
                record("35-inside",1);g.tap(K::Return);
                expect(g.page!=Dialogue&&g.souvenir==-1,"no early exposure at 35");
                if(g.page==Vista)g.tap(K::P);
                g.tap(K::Y);
            }
            g.warp(room.door+V2{0,room.facing*std::min(2.75f,room.depth*.61f)},0,place.era);
            expect(g.roomToRead()==key,"room identity");
            g.tap(K::Y);
            expect(g.page==Prints&&g.noted(key)&&g.exposureKey()==key&&g.countImprints()==++total,"collect Y");
            if(!g.plateReady(place,3)){g.tap(K::P);expect(g.page==Prints,"missing photo safely stays in contact book");}
            if(!key&&g.plateReady(place,3)){
                g.tap(K::P);expect(g.page==Vista&&g.printIndex==3,"enlarge");g.tap(K::P);expect(g.page==Prints,"return");
            }
            g.tap(K::Y);g.tap(K::Y);expect(g.countImprints()==total,"idempotent");g.tap(K::Y);
        }
        expect(g.resume()&&g.countImprints()==36&&!g.lastExposure()&&g.stage==Hang,"36 before credits");
        g.tap(K::Y);record("36-before-credits",1);g.tap(K::Return);
        expect(g.page!=Dialogue&&g.souvenir==-1,"36 alone cannot skip the story");
        if(g.page==Vista)g.tap(K::P);
        g.tap(K::Y);
        if(!g.near(g.mainGoal()))Checks::arrive(g);
        g.tap(K::E);Checks::say(g);expect(g.page==Credits,"complete with 36");g.tap(K::Return);
        g.tap(K::T);g.tap(K::Y);g.tap(K::R);
        expect(!g.canExhibit()&&!g.canReplay()&&g.page==Prints,"not at the studio");
        g.tap(K::D);g.tap(K::T);expect(!g.era&&g.exposureKey()==18,"bookmark without warp");
        g.tap(K::Y);g.warp(Studio,PI,1);expect(g.canExhibit(),"optional studio");
        frame("left-before",true);
        fprintf(stderr,"PASS Y: all 36 room keys and repeats, 35, 36 before credits, outside, studio\n");
    }
    void pairs(){
        NSString*slot=g.support(@"Journey.plist");expect(g.save(false),"ready to photograph");
        auto before=[NSDictionary dictionaryWithContentsOfFile:slot];
        for(int k=0;k<4;k++)@autoreleasepool{
            expect([before writeToFile:slot atomically:YES]&&g.resume(),"restore unexposed fixture");
            changeLead(k);g.tap(K::Y);
            expect(g.canExhibit()&&g.page==Prints,"eligible");
            if(!k)record("36-studio",1);
            if(k==1)g.stripClick(23);else g.tap(K::Return);
            string shot="together"+std::to_string(k);
            expect(g.page==Dialogue&&g.speech.front().art=="contacts"&&g.speech.back().art==shot,"correct image key");
            expect(hud.photo("contacts")&&hud.photo(shot),"photo resources");
            if(!k)record("contacts",1);
            while(g.phrase+1<g.speech.size())g.tap(K::E);
            record(shot,1);g.tap(K::E);
            expect(g.souvenir==k&&g.canReplay()&&!g.canExhibit(),"commit once");
            int other=(k+1)%4;changeLead(other);
            expect(g.souvenir==k&&g.countImprints()==36,"frozen photo");
            frame("left-after-"+std::to_string(k),true);expect(r.studioLead==k&&r.studioPair,"wall texture");
            g.tap(K::T);g.tap(K::Y);if(!k)record("replay-away",1);
            if(k==1)g.stripClick(24);else g.tap(K::R);
            expect(!g.era&&g.page==Dialogue&&g.speech.back().art==shot&&has(g.speech.back().name,leads[k]),"replay original pair");
            Checks::say(g);expect(g.resume()&&g.souvenir==k&&g.hero==other,"replay preserves both IDs");
            fprintf(stderr,"PASS pair %s => hero=%d saved souvenir=%d replay=%s\n",leads[k].c_str(),g.hero,g.souvenir,shot.c_str());
        }
        g.begin();Checks::say(g);expect(!g.countImprints()&&g.souvenir==-1,"no carry to new story");
        g.warp(Studio,PI,1);frame("left-reset",true);expect(!r.studioPair,"release on new game");
    }
    int run(){
        journeys();oldSaves();roadside();collect();pairs();
        fprintf(stderr,"PASS endings · four combinations, roadside choices, schema 3, Y and four fixed portraits\n");return 0;
    }
};
