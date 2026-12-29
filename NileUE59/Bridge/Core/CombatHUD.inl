    void combatVitals(Game&g,const Camera&cam,float x,float y){
        // Keep the selected opponent readable when a sidestep takes their
        // head off screen. No floating nameplates for bystanders or shops.
        const Human*target=(g.duel||g.focusTime>0)?g.opponent():nullptr;
        auto number=[](float n){return std::to_string(int(ceilf(n)));};
        auto state=[](const Wound&b){
            if(b.fallen>0)return string(b.fallen>.59f?"倒地  ":"起身  ")+fmt(b.fallen)+" 秒";
            if(b.guardFlash>0)return string("挡住了");
            if(b.hit>0)return string("受击");
            if(b.invul>0)return string("起身保护");
            if(b.punch>0)return string(b.hand==2?"勾拳":b.hand==1?"后手直拳":"刺拳");
            return string();
        };
        auto bars=[&](float top,const Wound&b,float energy,bool self){
            text("生命",x+11,top,17,white,1);
            gauge(x+65,top-3,167,b.hp*.01f,self&&b.hp>=33?green:red);
            text(number(b.hp),x+278,top,18,b.hit>0?red:white,4,2);
            text("体力",x+11,top+29,17,white,1);
            gauge(x+65,top+26,167,energy*.01f,ochre);
            text(number(energy),x+278,top+29,17,energy<13?red:pale,4,2);
        };
        if(target){
            auto&b=target->health;
            const string name=target->role==Raider?"拦路人 "+std::to_string(target->route+1):"路人";
            box(x-9,y-193,308,106,deep,.85f,4);
            box(x-9,y-193,3,106,red);
            text(name,x+11,y-172,18,pale,1);
            string action=state(b);
            if(action.empty())action=fmt(g.dist(target->p.xy))+" 米";
            text(action,x+278,y-172,16,white,1,2);
            bars(y-140,b,target->stamina,false);
            float z;V2 p=project(target->p+up((1.94f-1.28f*ease(b.lean/1.5f))*target->size),cam,z);
            if(z>.1f&&p.y>186&&p.y<height-145&&p.x>90&&p.x<width-90&&
               (p.x>x+345||p.y<y-229)&&g.lineOfReach(g.pos.xy,target->p.xy)){
                box(p.x-57,p.y-20,114,35,deep,.82f,4);
                text(name,p.x,p.y-6,16,pale,1,1);
                gauge(p.x-47,p.y+5,94,b.hp*.01f,red);
            }
        }
        string status=state(g.life);
        if(status.empty()){
            if(g.blocking)status=g.stamina>=11?"格挡":"体力不足";
            else if(g.life.hp<100&&g.life.calm<=0)status="生命恢复中";
            else if(g.stamina<99.9f&&g.attack<=0)status="体力恢复中";
        }
        box(x-9,y-77,308,116,deep,.84f,4);
        box(x-9,y-77,3,116,g.life.hp<33?red:green);
        text("H   干粮 × "+std::to_string(g.medicine),x+11,y-54,16,pale,1);
        text(status,x+278,y-54,16,g.life.hit>0?red:green,1,2);
        bars(y-20,g.life,g.stamina,true);
        if(g.life.fallen>0){
            shadow(true);
            text(g.life.fallen<.59f?"正在起身":g.life.hp<=0?"失去意识":"被击倒",cx(),cy()-44,44,pale,2,1,5);
            shadow(false);
        }
    }
