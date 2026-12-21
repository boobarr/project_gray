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

/* INTERSECTIONS */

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
