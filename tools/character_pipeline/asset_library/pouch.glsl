// Plump leather body with a rounded flap, turned edges and rear belt loop.
vec2 model(vec3 p){
    vec3 q=p;
    float bulge=max(0.,1.-pow(abs(p.y+.155)/.73,2.));
    q.x*=1.06-.115*bulge;
    q.z*=1.08-.215*bulge;
    q.y+=.07*q.x*q.x+.065;
    float crease=exp(-110.*p.z*p.z)*smoothstep(.40,.69,abs(p.x));
    q.x*=1.+.054*crease;
    float body=box(q,vec3(.661,.665,.322),.217)*.76;
    vec3 f=p;
    f.y-=.097;
    f.y+=.50*f.x*f.x*(1.-smoothstep(-.25,.44,p.y));
    f.z+=.13*f.x*f.x-.055*bulge;
    float flap=box(f-vec3(0.,.162,.326),vec3(.656,.37,.091),.089)*.80;
    float bridge=box(p-vec3(0.,.476,.051),vec3(.654,.185,.350),.134);
    flap=unionSoft(flap,bridge,.068);
    float lip=length(vec2(f.y+.137,f.z-.416))-.012;
    lip=max(lip,abs(f.x)-.538);
    flap=max(flap,-lip);
    float stitches=max(length(vec2(f.y+.112,f.z-.412))-.012,
                       max(abs(mod(f.x+.03,.06)-.03)-.016,abs(f.x)-.509));
    float band=box(p-vec3(0.,.402,-.374),vec3(.242,.414,.112),.082);
    band=max(band,-box(p-vec3(0.,.466,-.364),vec3(.262,.230,.062),.038));
    float loop=box(p-vec3(0.,.666,-.264),vec3(.242,.146,.162),.075);
    band=unionSoft(band,loop,.03);
    float edge=max(abs(abs(p.x)-.204)-.009,abs(p.y-.415)-.31);
    band=max(band,-max(edge,abs(p.z+.485)-.009));
    return nearer(nearer(vec2(body,0.),vec2(min(flap,band),1.)),vec2(stitches,2.));
}
