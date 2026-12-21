// Rolled core and three overlapping whorls. The angular offset alternates
// between tiers. Each petal curves inward and flares out near the lip.
float petals(vec3 p,float count,float radius,float top,float phase,float spread){
    float a=atan(p.y,p.x)+phase+.28*p.z;
    float sector=2.*pi/count;
    float local=mod(a+.5*sector,sector)-.5*sector;
    float r=length(p.xy);
    float h=clamp((p.z+.30)/(top+.30),0.,1.);
    float u=2.*local/sector;
    float tip=top-.137*u*u+.034*sin(3.*a);
    float target=radius*(.53+.49*h)+spread*h*h*h-.044*u*u+.032*sin(pi*u);
    float wall=abs(r-target)-(.062+.019*(1.-h));
    return unionSoft(-wall,-max(p.z-tip,-p.z-.31),.121)*(-.65);
}
float bud(vec3 p){
    float lower=length(p.xy)-.443;
    if(lower>.028) return lower;
    vec3 start=vec3(-.004,.016,.476);
    float d=1.;
    for(int i=1;i<=38;i++){
        float t=float(i)/38.;
        float a=pi*(.57+3.14*t);
        vec3 end=vec3(.322*t*vec2(cos(a),sin(a)),.476-.081*t+.018*sin(a)+.012*cos(2.*a));
        vec3 ab=end-start;
        float f=clamp(dot(p-start,ab)/dot(ab,ab),0.,1.);
        d=unionSoft(d,length(p-start-f*ab)-(.063+.021*t),.014);
        start=end;
    }
    return d;
}
vec2 model(vec3 p){
    p.xy=spin(-.19)*p.xy;
    float d=petals(p,5.,.73,.194,.2,.095);
    d=min(d,petals(p,5.,.57,.322,1.01,.072));
    d=min(d,petals(p,4.,.416,.412,.28,.046));
    d=min(d,bud(p));
    d=max(d,-p.z-.26);
    d=min(d,oval(p-vec3(0.,0.,.13),vec3(.474,.45,.275)));
    d=unionSoft(d,oval(p+vec3(0.,0.,.186),vec3(.645,.645,.207)),.048);
    float back=oval(p+vec3(0.,0.,.337),vec3(.43,.43,.125));
    float pin=box(p+vec3(0.,0.,.463),vec3(.154,.252,.083),.063);
    pin=max(pin,-box(p+vec3(0.,0.,.481),vec3(.19,.136,.038),.016));
    return nearer(vec2(d,0.),nearer(vec2(back,1.),vec2(pin,2.)));
}
