#version 300 es
precision highp float;
precision highp int;

uniform vec2 u_resolution;
layout(location=0) out vec4 fragColor0;

const vec3 base = /* BASE */;
const vec3 accent = /* ACCENT */;
const vec3 trim = /* TRIM */;
const float pi=3.14159265359;
const vec3 paper=vec3(247.,244.,236.)/255.;
mat2 spin(float a){return mat2(cos(a),sin(a),-sin(a),cos(a));}
float box(vec3 p,vec3 b,float radius){
    vec3 q=abs(p)-b+radius;
    return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-radius;
}
float oval(vec3 p,vec3 size){
    float a=length(p/size), b=length(p/(size*size));
    return a*(a-1.)/max(b,.0001);
}
float unionSoft(float a,float b,float w){
    float x=max(w-abs(a-b),0.);
    return min(a,b)-x*x*.25/w;
}
vec2 nearer(vec2 a,vec2 b){return a.x<b.x?a:b;}
/* MODEL */

float surface(vec3 p){return model(p).x;}
vec3 normalAt(vec3 p){
    vec2 e=vec2(.0027,0.);
    return normalize(vec3(surface(p+e.xyy)-surface(p-e.xyy),
                          surface(p+e.yxy)-surface(p-e.yxy),
                          surface(p+e.yyx)-surface(p-e.yyx)));
}
float grain(vec3 p){
    vec3 i=floor(p), f=fract(p);
    f=f*f*(3.-2.*f);
    vec4 h=dot(i,vec3(1.,57.,113.))+vec4(0.,57.,113.,170.);
    vec4 v=mix(fract(sin(h)*43758.55),fract(sin(h+1.)*43758.55),f.x);
    return mix(mix(v.x,v.y,f.y),mix(v.z,v.w,f.y),f.z)-.5;
}
vec3 trace(vec2 xy){
    float yaw=radians(/* YAW */), pitch=radians(/* PITCH */);
    vec3 eye=vec3(sin(yaw)*cos(pitch),sin(pitch),cos(yaw)*cos(pitch));
    vec3 right=vec3(cos(yaw),0.,-sin(yaw)), up=cross(eye,right);
    vec3 start=xy.x*right+xy.y*up;
    float t=1.45;
    vec3 p;
    vec2 hit=vec2(1.,0.);
    // Tangent rays can skim the flap, petals or a sleeve for many steps
    // before meeting the next surface. Avoid cutting pinholes through it.
    for(int i=0;i<384;i++){
        p=start+t*eye;
        hit=model(p);
        if(hit.x<.00125 || t< -1.4) break;
        t-=max(.00145,hit.x*.68);
    }
    if(hit.x>=.00125 || t< -1.4)return paper;
    vec3 n=normalAt(p);
    vec3 light=normalize(-.58*right+.76*up+.62*eye);
    float visibility=1.;
    float distance=.016;
    for(int i=0;i<17;i++){
        float gap=surface(p+.009*n+distance*light);
        visibility=min(visibility,5.*gap/distance);
        distance+=clamp(gap,.021,.12);
        if(visibility<0. || distance>1.4)break;
    }
    float ao=0.;
    for(int i=1;i<=4;i++){
        float d=.023*float(i*i);
        ao+=max(0.,1.-surface(p+d*n)/d)*.16;
    }
    float open=clamp(1.-ao,.45,1.);
    float key=clamp(visibility,0.,1.)*max(0.,dot(n,light));
    float edge=pow(1.-clamp(dot(n,eye),0.,1.),2.);
    float spec=pow(max(dot(n,normalize(light+eye)),0.),24.);
    float bounce=max(dot(n,normalize(right+up*.3-eye*.5)),0.);
    vec3 pigment=hit.y<.5 ? base : (hit.y<1.5 ? accent : trim);
    if(/* GUIDE */)pigment=vec3(.61);
    float rough=.027*grain(116.*p)+.036*grain(15.*p)+.012*grain(253.*p);
    vec3 shade=pigment*(.68+.5*key+.13*bounce+.065*n.y+rough)*open;
    return shade+vec3(1.,.98,.96)*((.065+.105*key)*spec+.13*edge*bounce+.023*key)*open;
}
void main(){
    vec2 pt=(gl_FragCoord.xy/u_resolution-.5)*/* EXTENT */;
    fragColor0=vec4(clamp(trace(pt),0.,1.),1.);
}
