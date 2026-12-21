#version 300 es
precision highp float;
precision highp int;

uniform vec2 u_resolution;
/* OUTPUTS */
const vec4 shapes[] = vec4[](
    /* GEOMETRY */
);
const vec3 palette[] = vec3[](
    /* PALETTE */
);
const float MISS = -10000.0;

/* INTERSECTIONS */

void main() {
    vec2 xy = vec2(gl_FragCoord.x, u_resolution.y - gl_FragCoord.y);
    float z[palette.length()];
    for (int i=0; i<palette.length(); i++) z[i] = MISS;
    for (int i=0; i<shapes.length(); i+=4) {
        vec4 s = shapes[i], u = shapes[i+1], v = shapes[i+2], d = shapes[i+3];
        vec2 offset = xy - s.xy;
        float t = shape(offset.x*u.xyz + offset.y*v.xyz, d.xyz, u.w, v.w, d.w);
        int layer = int(s.w);
        if (t > MISS) z[layer] = max(z[layer],s.z+t);
    }
    int owner = 0;
    for (int i=1; i<palette.length(); i++) if (z[i] > z[owner]) owner = i;
    vec3 visible = z[owner] > MISS ? palette[owner] : vec3(0.);
    // Only apply stripes to hidden wearable components. Covered skin and
    // garment surfaces would obscure the small details we are inspecting.
    vec3 diagram = z[owner] > MISS ? visible : vec3(30.,44.,57.);
    if (owner < 6 && z[owner] > MISS) diagram *= .58;
    if (mod(xy.x+xy.y,8.)<4.) {
        float nearest = MISS;
        for (int i=/* FIRST_ITEM */; i<palette.length(); i++) {
            if (i != owner && z[i] > nearest) {
                diagram = palette[i];
                nearest = z[i];
            }
        }
    }
    /* WRITE */
}
