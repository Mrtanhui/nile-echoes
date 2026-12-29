#pragma once
#include "../Core/Game.hpp"
// Mutable fixtures live under Reports/workshop. No game resources are edited.
namespace WorkshopChecks {
inline void put(NSString* dir,NSString* name,id obj){
    NSError* err=nil;
    NSData* d=[obj isKindOfClass:NSString.class]?[obj dataUsingEncoding:NSUTF8StringEncoding]:
        [NSJSONSerialization dataWithJSONObject:obj options:0 error:&err];
    check(d&&[d writeToFile:[dir stringByAppendingPathComponent:name] atomically:YES],"workshop fixture");
}
inline int run(NSString* out,bool full){
    auto path=[&](NSString* name){
        auto p=[out stringByAppendingPathComponent:name];
        check([NSFileManager.defaultManager createDirectoryAtPath:p withIntermediateDirectories:YES attributes:nil error:nullptr],"QA path");
        return p;
    };
    NSString* folder=path(@"Parser");
    NSArray* ids=@[@1,@3,@4,@7,@(-1),@24530421298,@"5",@NO];
    NSMutableArray* records=[NSMutableArray new];
    auto row=[](id era,id n,id xyz)->NSDictionary*{return @{@"era":era,@"id":n,@"offset":xyz};};
    auto makeDoc=[&](id ver){return @{@"version":ver,@"objects":records};};
    auto expected=[](World& w,int k,V3 p){check(simd_distance(origin(w.objects[k].matrix),p)<.0001,"unexpected object movement");};
    auto unit=@[@1,@2,@3];
    auto valid=row(@1,@1,unit);
    [records addObjectsFromArray:@[valid,valid,row(@0,@1,unit),row(@1,@2,unit),row(@1,@3,unit),row(@1,@4,@[@(-8),@0,@8]),
        row(@1,@5,unit),row(@1,@7,@[@8.0001,@0,@0]),row(@1,@7,@[@0,@-9,@0]),row(@1,@7,@[@1,@2]),
        row(@1,@7,@[@1,@2,@3,@0]),row(@1,@7,@[@YES,@2,@3]),row(@1,@7,@[@"1",@2,@3]),row(@1,@7,@[NSNull.null,@2,@3]),
        row(@"1",@7,unit),row(@YES,@7,unit),row(@1,@(-99),unit),row(@1,@24530421298,unit),row(@1,@7.1,unit),
        row(@1,@"7",unit),row(@1,@7,NSNull.null),NSNull.null,@[],@"not an object"]];
    World w{};w.era=1;w.objects.resize(8);w.fixed={0,1,2,4,5,6,7};
    check(!NileWorkshop::apply(w,path(@"NoFiles")),"no workshop");
    put(folder,@"WorkshopAllowed.json",@{@"modern":ids,@"old":ids});
    for(id invalid in @[@"{",@"null",@"[{}]",@"{}",makeDoc(@2),makeDoc(@YES),makeDoc(@"1"),
        @{@"version":@1,@"objects":@{}},@{@"version":@1,@"objects":NSNull.null}]) {
        put(folder,@"Workshop.json",invalid);
        check(!NileWorkshop::apply(w,folder),"malformed workshop");
    }
    put(folder,@"Workshop.json",makeDoc(@1));
    check(NileWorkshop::apply(w,folder)==2,"two valid changes");
    for(int i=0;i<int(w.objects.size());i++)expected(w,i,i==1?V3{1,2,3}:i==4?V3{-8,0,8}:V3{});
    w.era=0;
    check(NileWorkshop::apply(w,folder)==1,"one ancient change");
    expected(w,1,V3{2,4,6});
    for(id invalid in @[@"{",@"[]",@{@"old":@"1"},@{@"old":@[@3]}]){
        put(folder,@"WorkshopAllowed.json",invalid);
        check(!NileWorkshop::apply(w,folder),"malformed or non-fixed permission");
    }
    fprintf(stderr,"PASS workshop parser: absent, malformed, wrong era, unsupported version, invalid slot, invalid type, fixed filter, whitelist, repeated ids, +/-8 m limit\n");
    if(!full)return 0;
    Renderer r;
    NSDictionary* allowed=NileWorkshop::read(file(@"WorkshopAllowed.json"));
    check(allowed!=nil,"workshop source whitelist");
    for(int era:{0,1}){
        r.load(era);auto& real=r.world[era];
        NSString* k=era?@"modern":@"old";
        NSArray* list=allowed[k];
        NSString* loc=path(k);
        [records removeAllObjects];
        vector<Mat> before;
        for(auto& o:real.objects)before.push_back(o.matrix);
        V3 delta={.315f,-.118f,.021f};
        for(NSNumber* idx in list)[records addObject:row(@(era),idx,encode3(delta))];
        put(loc,@"WorkshopAllowed.json",allowed);put(loc,@"Workshop.json",makeDoc(@1));
        int touched=NileWorkshop::apply(real,loc);
        check(touched==int(list.count),"all workshop decorations must be fixed");
        for(int i=0;i<int(real.objects.size());i++){
            V3 offset=[list containsObject:@(i)]?delta:V3{};
            expected(real,i,origin(before[i])+offset);
            for(int j=0;j<3;j++)check(simd_length(real.objects[i].matrix.columns[j]-before[i].columns[j])==0,"no rotation/scale changes");
        }
        Frame frame(real);frame.fixed();
        for(NSNumber* n in list){
            auto it=std::find_if(frame.items.begin(),frame.items.end(),[&](const Place& e){return e.key==n.intValue+1;});
            check(it!=frame.items.end()&&simd_distance(origin(it->inst.model),origin(before[n.intValue])+delta)<.0001,"fixed offset reflected in live scene");
        }
        fprintf(stderr,"PASS workshop era=%d count=%d checked=%zu unchanged_other=%zu\n",era,touched,before.size(),before.size()-touched);
    }
    return 0;
}
}
