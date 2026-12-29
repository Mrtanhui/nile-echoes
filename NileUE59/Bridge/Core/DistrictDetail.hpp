#pragma once
#include <climits>
// A workshop changes local set dressing only. The simulation, collision grid,
// tracks, moving actors and story identifiers remain untouched. Ignore invalid
// optional data and apply a valid object's first delta once per world load.
namespace NileWorkshop {
inline NSDictionary *read(NSString* path) {
    NSDictionary *attributes=[NSFileManager.defaultManager attributesOfItemAtPath:path error:nullptr];
    if(![attributes[NSFileType] isEqualToString:NSFileTypeRegular] ||
       [attributes[NSFileSize] unsignedLongLongValue] > 4ull*1024*1024)return nil;
    NSData* bytes=[NSData dataWithContentsOfFile:path options:0 error:nullptr];
    if(!bytes.length)return nil;
    id document=[NSJSONSerialization JSONObjectWithData:bytes options:0 error:nullptr];
    return [document isKindOfClass:NSDictionary.class]?document:nil;
}
inline bool numeric(id value) {
    return [value isKindOfClass:NSNumber.class] &&
        CFGetTypeID((__bridge CFTypeRef)value)!=CFBooleanGetTypeID() &&
        std::isfinite([value doubleValue]);
}
inline int objectIndex(id value,size_t size) {
    if(!numeric(value))return -1;
    double index=[value doubleValue];
    return index>=0 && index<size && index<=INT_MAX && index==trunc(index)?int(index):-1;
}
inline int apply(World& w,NSString* directory) {
    NSDictionary *changes=read([directory stringByAppendingPathComponent:@"Workshop.json"]);
    NSArray* objects=changes[@"objects"];
    if(!numeric(changes[@"version"])||[changes[@"version"] doubleValue]!=1. ||
            ![objects isKindOfClass:NSArray.class]||!objects.count)return 0;
    NSDictionary *permissions=read([directory stringByAppendingPathComponent:@"WorkshopAllowed.json"]);
    NSArray *ids=permissions[w.era?@"modern":@"old"];
    if(![ids isKindOfClass:NSArray.class]||!ids.count)return 0;
    vector<uint8_t> allowed(w.objects.size(),0);
    for(int index:w.fixed)if(index>=0&&index<int(allowed.size()))allowed[index]=1;
    for(id n in ids){
        int index=objectIndex(n,allowed.size());
        if(index>=0&&allowed[index]==1)allowed[index]=2;
    }
    int applied=0;
    for(id raw in objects){
        if(![raw isKindOfClass:NSDictionary.class])continue;
        NSDictionary *entry=raw;
        if(objectIndex(entry[@"era"],2)!=w.era)continue;
        int index=objectIndex(entry[@"id"],allowed.size());
        if(index<0||allowed[index]!=2)continue;
        NSArray* xyz=entry[@"offset"];
        if(![xyz isKindOfClass:NSArray.class]||xyz.count!=3)continue;
        V3 delta={};bool valid=true;
        for(int axis=0;axis<3;axis++){
            if(!numeric(xyz[axis])||std::abs([xyz[axis] doubleValue])>8.){valid=false;break;}
            delta[axis]=[xyz[axis] floatValue];
        }
        if(!valid)continue;
        w.objects[index].matrix.columns[3].xyz+=delta;
        allowed[index]=0;
        applied++;
    }
    if(applied)fprintf(stderr,"NILE WORKSHOP era=%d applied=%d\n",w.era,applied);
    return applied;
}
}
// Separate static batches, appended after numbered story props and actors.
// Retain the World ABI and every old ID for mission scripts and nav queries.
inline void populateDistrict(GPU &gpu,World &w) {
    NSString *base=w.era?@"Detail-modern":@"Detail-old";
    NSDictionary *meta=json([base stringByAppendingPathExtension:@"json"]);
    check(w.surfaces.length==[meta[@"base"] unsignedLongValue]*sizeof(Surface),"trial palette differs");
    NSData *v=readData(file([base stringByAppendingPathExtension:@"raw"]));
    NSData *i=readData(file([base stringByAppendingPathExtension:@"idx"]));
    check(v.length%24==0&&i.length%12==0&&w.exVertices.length%24==0,"trial detail layout");
    auto append=[&](Buf b,const void *start,size_t len){
        Buf v=gpu.buffer(b.length+len);
        if(b.length)memcpy(v.contents,b.contents,b.length);
        memcpy((uint8_t*)v.contents+b.length,start,len);return v;
    };
    uint32_t offset=w.exVertices.length/24,first=w.exIndices.length/4;
    w.exVertices=append(w.exVertices,v.bytes,v.length);w.exIndices=append(w.exIndices,i.bytes,i.length);
    vector<Surface> mats;
    for(NSArray *v in meta[@"materials"])mats.push_back({v4(v),v4(v,4),v4(v,8),v4(v,12)});
    w.surfaces=append(w.surfaces,mats.data(),mats.size()*sizeof(Surface));
    for(NSDictionary *entry in meta[@"parts"]){
        Model m{};Object o{};m.extension=true;
        m.name=o.name=str(entry[@"title"]);m.kind="prop";m.type=[entry[@"kind"] intValue];
        m.lo=v3(entry[@"lo"]);m.hi=v3(entry[@"hi"]);m.center=(m.lo+m.hi)*.5f;m.radius=simd_length(m.hi-m.center);
        m.begin=offset+[entry[@"begin"] intValue];m.count=[entry[@"count"] intValue];
        for(int j=0;j<3;++j){
            m.first[j]=first+[entry[@"start"] unsignedIntValue];
            m.length[j]=[entry[@"length"] unsignedIntValue];
        }
        check(size_t(m.begin+m.count)*24<=w.exVertices.length&&4ull*(m.first[0]+m.length[0])<=w.exIndices.length,"bad trial geometry");
        o.role="fixed";o.mesh=int(w.models.size());w.fixed.push_back(int(w.objects.size()));
        w.models.push_back(m);w.objects.push_back(o);
    }
    NileWorkshop::apply(w,root);
    fprintf(stderr,"DETAIL %d %lu batches, %lu triangles\n",w.era,(unsigned long)[meta[@"parts"] count],i.length/12);
}
