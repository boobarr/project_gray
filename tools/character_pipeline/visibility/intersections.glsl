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
