#pragma once
#include "Base.hpp"
// A place can be either an exterior or the interior of one visited building.
// An interior is keyed by (era, room index), as the legacy storefront IDs repeat.
struct Diary {
    struct Spread {
        string section,subtitle;
        int start,count;
    };
    struct Print {
        string image,title,kind,caption;
        int day;
    };
    struct Place {
        string key,name;
        int group,era,room;
        V3 eye,aim;
        vector<Print> photos;
    };
    vector<Spread> sections;
    vector<Place> places;
    int count=0;
    Diary(){
        NSDictionary *dict=json(@"Diary.json");
        int start=0;
        for(NSDictionary *d in dict[@"groups"]){
            sections.push_back({str(d[@"name"]),str(d[@"subtitle"]),[d[@"start"] intValue],[d[@"count"] intValue]});
            const auto& s=sections.back();
            check(s.start==start&&s.count>0&&s.count<=8,"相册目录顺序有误");
            start+=s.count;
        }
        for(NSDictionary *d in dict[@"pages"]){
            int g=[d[@"group"] intValue],era=[d[@"era"] intValue],i=(int)places.size();
            check(era>=0&&era<=1&&g>=0&&g<sections.size()&&i>=sections[g].start&&i<sections[g].start+sections[g].count,"无效全景机位");
            Place p={str(d[@"id"]),str(d[@"name"]),g,era,[d[@"room"] intValue],v3(d[@"eye"]),v3(d[@"target"]),{}};
            for(NSDictionary *s in d[@"slides"]){
                p.photos.push_back({str(s[@"file"]),str(s[@"title"]),str(s[@"kind"]),str(s[@"note"]),[s[@"day"] intValue]});
                check(!p.photos.back().image.empty()&&!has(p.photos.back().image,"/"),"无效底片");
            }
            check(p.photos.size()>1&&p.photos[0].image=="pano-"+p.key,"全景照片缺失");
            count+=int(p.photos.size())-1;
            places.push_back(std::move(p));
        }
        check(!places.empty()&&places.size()==start&&count==[dict[@"plates"] intValue],"全景相册不完整");
    }
    static const Diary& shared(){static const Diary data;return data;}
    static int cycle(int x,int count){return (x%count+count)%count;}
    int at(int i)const{return cycle(i,(int)places.size());}
};
