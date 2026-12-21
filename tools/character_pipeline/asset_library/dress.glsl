// One flared dress. The scarf, cord, daisies and belt never enter this shell.
vec2 model(vec3 p){
    float hem=-.831;
    float lower=clamp((.03-p.y)/.87,0.,1.);
    float a=atan(p.z,p.x);
    float folds=lower*lower*(.022*sin(10.*a+1.63)+.012*sin(7.*a-.51));
    float radius=.49+.057*exp(-19.*(p.y-.29)*(p.y-.29))+.243*lower+folds;
    float face=p.z-.036*exp(-9.*(p.y+.16)*(p.y+.16));
    float wall=length(vec2(p.x,face*1.19))-radius;
    float shoulder=p.y-.774+.30*p.x*p.x+.57*p.z*p.z;
    float bottom=hem-p.y+.017*sin(a*5.)+.01*sin(a*9.+.4);
    float solid=max(max(wall,shoulder),bottom);
    float inside=max(wall+.050,shoulder+.055);
    float neck=length(vec2(p.x,p.z*1.08))-.233;
    solid=max(solid,-min(inside,neck));
    vec3 s=vec3(abs(p.x)-.634,p.y-.495,p.z);
    s.xy=spin(-.77)*s.xy;
    float tube=length(s.xz)-.202+.036*s.y;
    float sleeve=max(tube,-s.y-.233);
    sleeve=max(sleeve,length(vec3(s.x,max(0.,s.y-.073),s.z))-.214);
    float outer=unionSoft(solid,sleeve,.137);
    outer=max(outer,-max(s.y-.019,tube+.043));
    float cuff=max(abs(tube)-.012,abs(s.y+.181)-.016);
    float rim=max(abs(neck)-.023,abs(shoulder+.005)-.024);
    float seam=max(abs(bottom+.071)-.009,abs(wall)-.012);
    float join=max(abs(p.x)-.012,max(abs(wall)-.009,max(p.z,abs(p.y-.39)-.318)));
    join=max(join,shoulder+.015);
    float binding=min(min(cuff,rim),seam);
    return nearer(vec2(outer*.78,0.),nearer(vec2(binding*.73,1.),vec2(join,2.)));
}
