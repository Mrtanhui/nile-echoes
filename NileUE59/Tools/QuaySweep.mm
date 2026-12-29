// Test the original and corrected obstruction query with the exact QA orbit.
#include "Game.hpp"
int main(int argc,const char**argv){
    @autoreleasepool{
        if(argc!=3)return 64;
        try{
            root=ns(argv[1]);
            NSString* dest=ns(argv[2]);
            Game g;
            g.configure([dest stringByAppendingPathComponent:@"TestProfile"]);
            g.settings.sound=false;
            auto out=fopen([[dest stringByAppendingPathComponent:@"boom.csv"]fileSystemRepresentation],"w");
            check(out,"output");
            fprintf(out,"method,pier,hz,index,seconds,reach,eye_x,eye_y,eye_z,gap,retreat,forward_x,forward_y\n");
            g.pilotSpot(8);
            check(!g.first&&g.era==0&&!g.aboard(),"quay start");
            static constexpr int postCells[]={
#include "QuayCells.inl"
            };
            auto& grid=g.map.town[0];
            check(std::is_sorted(std::begin(postCells),std::end(postCells)),"unsorted cells");
            int opened=0;
            for(int i=0;i<grid.w*grid.h;i++){
                const V2 p=grid.at(i);
                if(!grid.covers(p))continue;
                bool solid=grid.wall[i]!=0;
                bool marked=std::binary_search(std::begin(postCells),std::end(postCells),i);
                check(g.map.solid(0,p)==solid,"walk grid changed");
                check(g.cameraWall(vec(p,2.79f))==solid,"low obstruction removed");
                bool high=g.cameraWall(vec(p,3.01f));
                check(high==(solid&&!marked),"wrong high ray");
                opened+=solid&&!high;
            }
            check(opened==std::size(postCells),"cells");
            for(int pass=0;pass<2;pass++)for(int rate:{30,40,60,120})for(int at:{362,257,285,303,315,344,425}){
                g.pilotSpot(8);
                if(at!=362)g.warp(V2{float(at),-224.6f},1.91f,0);
                check(g.cameraOverLowPosts,"actual game must use calibrated camera clearance");
                g.cameraOverLowPosts=pass!=0;
                g.camSpring=0;g.cut=true;
                float prev=0;V3 last={};
                for(int j=0;j<9*rate;j++){
                    float a=float(j)/rate;
                    g.camYaw=1.91f+.73f*sinf(a*.75f);
                    g.lookRest=1;
                    g.tick(1.f/rate);
                    Camera cam=g.camera(1.f/rate);
                    check(g.cameraOverLowPosts==bool(pass),"camera mode");
                    const float movement=j?simd_distance(cam.eye,last):0;
                    const float compression=j?std::max(0.f,prev-g.camSpring):0;
                    fprintf(out,"%d,%d,%d,%d,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f,%.7f\n",pass,at,rate,j,a,g.camSpring,cam.eye.x,cam.eye.y,cam.eye.z,movement,compression,cam.aim.x,cam.aim.y);
                    prev=g.camSpring;last=cam.eye;g.cut=false;
                }
            }
            fclose(out);
            fprintf(stderr,"PASS %d measured posts. Pedestrian collision and low rays intact.\n",opened);
            return 0;
        }catch(const std::exception& e){fprintf(stderr,"FAIL %s\n",e.what());return 1;}
    }
}
