#import "Core/Game.hpp"
#import "Core/Photography.hpp"
#include "Tests/Checks.hpp"
#include "Tests/Visual.hpp"
#include "Tests/Endings.hpp"
#include "Tests/Systems.hpp"
#include "Tests/Boxing.hpp"
#include "Tests/Album.hpp"
#include "Tests/District.hpp"
#include "Tests/Pilot.hpp"
#include "Tests/Workshop.hpp"
int main(int argc,const char** argv) {
    @autoreleasepool {
        try {
            if(argc!=4)return 64;
            root=ns(argv[1]);NSString* dest=ns(argv[2]);
            check([root isAbsolutePath]&&[dest isAbsolutePath]&&![root isEqualToString:dest],"absolute isolated test paths");
            NSError* err=nil;check([NSFileManager.defaultManager createDirectoryAtPath:dest withIntermediateDirectories:YES attributes:nil error:&err],"QA directory");
            string mode=argv[3];fprintf(stderr,"BEGIN %s\n",mode.c_str());
            if(mode=="play")return Checks::play(dest);
            if(mode=="ride")return Checks::ride(dest);
            if(mode=="district")return Checks::district(dest);
            if(mode=="album"){Game g;return Checks::visit(dest,g);}
            if(mode=="boxing")return Boxing::run(dest,"test");
            if(mode=="story"){Renderer r;return Checks::play(dest,&r);}
            if(mode=="sides"){Renderer r;return Checks::systems(dest,r);}
            if(mode=="endings"){EndingChecks s(dest);return s.run();}
            if(mode=="pilot")return pilotChecks(dest);
            if(mode=="parser"||mode=="workshop")return WorkshopChecks::run(dest,mode=="workshop");
            return 64;
        }catch(const std::exception& e){fprintf(stderr,"FAIL %s\n",e.what());return 1;}
    }
}
