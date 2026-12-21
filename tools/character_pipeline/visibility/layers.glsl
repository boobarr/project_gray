#version 300 es
precision highp float;
precision highp int;

uniform vec2 u_resolution;
// ComfyUI discovers multiple outputs by their fragColorN names.
layout(location=0) out vec4 fragColor0;
layout(location=1) out vec4 fragColor1;
layout(location=2) out vec4 fragColor2;
layout(location=3) out vec4 fragColor3;

// Per shape: center & layer, then the camera-to-local basis with
// shape type, half-height and taper in the spare components.
const vec4 shapes[] = vec4[](
    /* GEOMETRY */
);

const float MISS = -10000.0;
const vec3 palette[5] = vec3[](
    vec3(153.,172.,184.), vec3(255.,214.,120.), vec3(131.,211.,255.),
    vec3(238.,119.,48.), vec3(23.,176.,150.)
);

float sphere(vec3 p, vec3 d) {
    float a = dot(d,d), b = dot(p,d);
    float delta = b*b - a*(dot(p,p)-1.0);
    return delta < 0.0 ? MISS : (sqrt(delta)-b)/a;
}

// A capsule is a cylinder plus two hemispheres. A basket is a capped
// frustum. Test both roots because an axial ray can exit through a cap.
float shape(vec3 p, vec3 d, float kind, float h, float slope) {
    if (kind < 0.5) return sphere(p,d);
    float best = MISS;
    float r = 1.0 + p.y*slope;
    float k = d.y*slope;
    float a = dot(d.xz,d.xz) - k*k;
    float b = dot(p.xz,d.xz) - k*r;
    float c = dot(p.xz,p.xz) - r*r;
    float delta = b*b - a*c;
    if (delta >= 0.0 && abs(a) > 1.e-10) {
        vec2 ts = (vec2(-1.,1.)*sqrt(delta)-b)/a;
        if (abs(p.y+ts.x*d.y) <= h) best = ts.x;
        if (abs(p.y+ts.y*d.y) <= h) best = max(best,ts.y);
    } else if (abs(a) <= 1.e-10 && abs(b) > 1.e-8) {
        float t = -0.5*c/b;
        if (abs(p.y+t*d.y) <= h) best = t;
    }
    if (kind < 1.5) {
        vec3 offset = vec3(0.,h,0.);
        best = max(best,max(sphere(p+offset,d),sphere(p-offset,d)));
    } else if (abs(d.y) > 1.e-8) {
        for (int i=-1; i<=1; i+=2) {
            float y = h*float(i);
            float t = (y-p.y)/d.y;
            vec2 q = p.xz + d.xz*t;
            float radius = 1.0 + slope*y;
            if (dot(q,q) <= radius*radius) best = max(best,t);
        }
    }
    return best;
}

float packDepth(float t) {
    // Zero is empty. One byte step = two projected pixels toward the camera.
    return t <= MISS ? 0. : clamp(floor(t*.5 + 128.5),1.,255.);
}

vec4 rgb(vec3 values) {
    return vec4((values + .15)/255.,1.);
}

void main() {
    vec2 xy = vec2(gl_FragCoord.x, u_resolution.y - gl_FragCoord.y);
    float z[5] = float[](MISS,MISS,MISS,MISS,MISS);
    for (int i=0; i<shapes.length(); i+=4) {
        vec4 s = shapes[i], u = shapes[i+1], v = shapes[i+2], d = shapes[i+3];
        vec2 offset = xy - s.xy;
        float t = shape(offset.x*u.xyz + offset.y*v.xyz, d.xyz, u.w, v.w, d.w);
        int layer = int(s.w);
        if (t > MISS) z[layer] = max(z[layer],s.z+t);
    }
    int owner = 0;
    for (int i=1; i<5; i++) if (z[i] > z[owner]) owner = i;
    vec3 visible = z[owner] > MISS ? palette[owner] : vec3(0.);
    fragColor0 = rgb(visible);
    fragColor1 = rgb(vec3(packDepth(z[0]),packDepth(z[1]),packDepth(z[2])));
    fragColor2 = rgb(vec3(packDepth(z[3]),packDepth(z[4]),packDepth(z[owner])));

    // Diagnostic only. Stripe the occluded parts while retaining context.
    vec3 diagram = z[owner] > MISS ? visible : vec3(30.,44.,57.);
    if (owner == 0 && z[0] > MISS) diagram *= 0.50 + clamp(z[0]/420.,-.25,.25);
    for (int i=1; i<5; i++) {
        if (z[i] > MISS && owner != i && mod(xy.x+xy.y,10.) < 5.) diagram = palette[i];
    }
    fragColor3 = rgb(diagram);
}
