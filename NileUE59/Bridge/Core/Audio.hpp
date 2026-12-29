#pragma once
#include "Game.hpp"
struct Audio{
    NSMutableDictionary<NSString*,AVAudioPlayer*> *bank=[NSMutableDictionary new];
    string theme="",driving="";float bus=0,volume=0;
    AVAudioPlayer* clip(const string&key){
        if(key.empty())return nil;
        auto name=ns(key);if(bank[name])return bank[name];
        auto url=[NSURL fileURLWithPath:file(ns("Nile/"+key+".wav"))];
        NSError *err=nil;AVAudioPlayer *v=[[AVAudioPlayer alloc] initWithContentsOfURL:url error:&err];
        if(v){v.enableRate=YES;bank[name]=v;}
        return v;
    }
    void loop(string&previous,const string&key,float vol,float rate=1){
        if(key!=previous){[clip(previous) stop];previous=key;}
        if(key.empty())return;
        auto p=clip(key);p.numberOfLoops=-1;p.volume=vol;p.rate=clampf(rate,.53,1.96);
        if(!p.isPlaying)[p play];
    }
    void mute(){
        for(AVAudioPlayer*player in bank.allValues)if(player.isPlaying)[player pause];
    }
    static string ambience(const Game& g){
        return !g.playing?"stars_r01":g.day==2?"stars_r01":g.era?"street_r01":g.mode==Boat||g.swim?"river_r01":g.pos.x<216?"breeze":"quay_r01";
    }
    static string vehicle(Game& g,float& rate,float& amplitude){
        string ride;rate=1;amplitude=.5;
        auto m=g.mode;
        if(g.page==Playing&&m!=Foot){
            float v=fabsf(g.ride().speed);
            if(g.road()&&v>.3){
                ride=m==Horse?"horse_":"chariot_";ride+=v>4.8?"trot":"walk";rate=v>4.8?1+v*.015f:.84f+v*.08;
            }else if((m==Cab||m==Bike)&&(!g.cityCars.count(g.cityActive())||!g.cityCars.at(g.cityActive()).cycle)){ride=m==Cab?"engine":"motor";rate=.78+v*.059f;amplitude=.3f;}
            else if(m==Boat&&v>.2f){ride="oars";rate=1.42;}
        }
        return ride;
    }
    // Silent fixed-step capture: retain game-selected WAV identifiers only.
    // It never records desktop audio or touches an audio device.
    bool logging=false;
    string events;
    void tick(Game&g,float dt,bool canPlay){
        if(logging){
            float rate,amplitude;
            auto ride=vehicle(g,rate,amplitude);
            events+=ambience(g)+","+ride+","+std::to_string(clampf(rate,.53,1.96))+","+std::to_string(amplitude)+","+std::to_string(int(g.sprint))+",";
            for(const auto& key:g.sounds){events+=key;events+=' ';}
            events+='\n';
        }
        if(!canPlay||!g.settings.sound||g.settings.volume<.01f){
            mute();g.sounds.clear();return;
        }
        bool live=g.page==Playing;
        volume=approach(volume,g.settings.volume*(live?.78f:.6f),dt*.7);
        string music=ambience(g);
        if(music!=theme&&bus>.004f)bus=approach(bus,0,dt*1.36f);
        else{if(music!=theme)loop(theme,music,0);bus=approach(bus,.503f,dt*.41f);}
        loop(theme,theme,bus*volume);
        float rate,amplitude;
        auto ride=vehicle(g,rate,amplitude);
        loop(driving,ride,amplitude*volume,rate);
        for(auto&key:g.sounds){
            auto player=clip(key);if(!player)continue;
            player.volume=g.settings.volume*(starts(key,"step")?.29f:starts(key,"tone")?.43:.77);
            player.rate=starts(key,"step")&&g.sprint?1.17:1;
            player.currentTime=0;player.numberOfLoops=0;[player play];
        }
        g.sounds.clear();
    }
};
