"""Shader de la muestra: raymarching de SDFs, todo procedural (sin mallas ni texturas).

Un solo quad a pantalla completa. La forma, el material y el contenido (líquido, gas,
granallas) llegan por uniforms desde `materials.Material`; por eso los 118 elementos
usan el mismo shader.
"""

VERT = """#version 330 core
const vec2 P[3] = vec2[3](vec2(-1.0, -1.0), vec2(3.0, -1.0), vec2(-1.0, 3.0));
void main() { gl_Position = vec4(P[gl_VertexID], 0.0, 1.0); }
"""

FRAG = r"""#version 330 core
out vec4 fragColor;

uniform vec2  uRes;
uniform float uTime;
uniform vec3  uCamPos;
uniform vec3  uCamTarget;
uniform int   uAA;

uniform int   uShape;    // 0 esfera/gota, 1 cubo, 2 roca, 3 lingote, 4 vaso, 5 matraz, 6 frasco
uniform int   uContent;  // 0 nada, 1 líquido, 2 gas, 3 granallas
uniform float uFill;
uniform float uSeed;

uniform vec3  uBase;
uniform float uMetal;
uniform float uRough;
uniform float uTransp;
uniform vec3  uTint;
uniform float uAbsorb;
uniform float uIor;
uniform float uGrain;
uniform float uSparkle;
uniform float uGasAmt;
uniform float uGasSpeed;
uniform float uGasSize;

uniform vec3  uBgTop;
uniform vec3  uBgBot;
uniform float uDark;

#define PI 3.14159265
vec3 lin(vec3 c) { return pow(max(c, 0.0), vec3(2.2)); }

// ------------------------------------------------------------------ ruido
float h13(vec3 p) { p = fract(p * 0.1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
vec3  h33(vec3 p) {
    p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33);
    return fract((p.xxy + p.yxx) * p.zyx);
}
float vnoise(vec3 p) {
    vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(h13(i), h13(i + vec3(1, 0, 0)), f.x), mix(h13(i + vec3(0, 1, 0)), h13(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(h13(i + vec3(0, 0, 1)), h13(i + vec3(1, 0, 1)), f.x), mix(h13(i + vec3(0, 1, 1)), h13(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
float fbm(vec3 p) { return 0.55 * vnoise(p) + 0.3 * vnoise(p * 2.07 + 1.7) + 0.15 * vnoise(p * 4.1 + 5.3); }

mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, -s, s, c); }
float smin(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h * h * k * 0.25; }
float smax(float a, float b, float k) { return -smin(-a, -b, k); }
float sdBox(vec3 p, vec3 b) { vec3 q = abs(p) - b; return length(max(q, 0.0)) + min(max(q.x, max(q.y, q.z)), 0.0); }
float sdCyl(vec3 p, float r, float h) { vec2 d = vec2(length(p.xz) - r, abs(p.y) - h); return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)); }

// ------------------------------------------------------------------ formas sólidas (shape < 4)
float sdBody(vec3 p) {
    if (uShape == 0) {                                  // esfera / gota (un poco aplastada por la gravedad)
        vec3 q = p - vec3(0.0, 0.76, 0.0);
        float sq = (uContent == 1) ? 1.18 : 1.0;
        return (length(vec3(q.x, q.y * sq, q.z)) - 0.82) * 0.85;
    }
    if (uShape == 1) {                                  // cubo con aristas redondeadas
        vec3 q = p - vec3(0.0, 0.74, 0.0);
        q.xz *= rot(0.6);
        float d = sdBox(q, vec3(0.68)) - 0.06;
        return d + (fbm(q * 7.0 + uSeed) - 0.5) * 0.02 * uGrain;
    }
    if (uShape == 2) {                                  // roca: elipsoide facetado + relieve
        vec3 q = p - vec3(0.0, 0.7, 0.0);
        q.xz *= rot(uSeed);
        float d = length(q * vec3(0.86, 1.08, 0.95)) - 0.88;
        for (int k = 0; k < 9; k++) {
            vec3 n = normalize(h33(vec3(float(k) * 1.37 + uSeed, float(k) * 0.71, uSeed * 0.3)) * 2.0 - 1.0);
            float off = 0.5 + 0.2 * h13(vec3(float(k), uSeed, 3.1));
            d = smax(d, dot(q, n) - off, 0.06);
        }
        d = smax(d, -(q.y + 0.58), 0.12);             // base más o menos plana
        d += (fbm(q * 3.2 + uSeed) - 0.5) * 0.3 * uGrain;
        d += (fbm(q * 13.0 + uSeed) - 0.5) * 0.05 * uGrain;
        return d * 0.6;
    }
    // lingote: prisma trapezoidal con la cara superior hundida
    vec3 q = p - vec3(0.0, 0.34, 0.0);
    float t = clamp(q.y / 0.68 + 0.5, 0.0, 1.0);
    float s = mix(1.0, 0.8, t);
    q.xz /= s;
    float d = (sdBox(q, vec3(1.18, 0.34, 0.6)) - 0.05) * s;
    d = smax(d, -(sdBox(q - vec3(0.0, 0.40, 0.0), vec3(0.85, 0.09, 0.34)) - 0.05), 0.05);
    return d + (fbm(q * 9.0 + uSeed) - 0.5) * 0.012 * uGrain;
}

// ------------------------------------------------------------------ recipientes (shape >= 4)
// outer = vidrio por fuera, inner = hueco, interior = hueco hasta el tapón (donde va el contenido)
float cOuter(vec3 p) {
    if (uShape == 4) return sdCyl(p - vec3(0.0, 0.9, 0.0), 0.79, 0.87) - 0.03;
    if (uShape == 5) {
        float d = smin(length(p - vec3(0.0, 0.96, 0.0)) - 0.92, sdCyl(p - vec3(0.0, 2.05, 0.0), 0.26, 0.5), 0.34);
        d = smax(d, 0.1 - p.y, 0.1);
        return max(d, p.y - 2.55);
    }
    float d = smin(sdCyl(p - vec3(0.0, 0.75, 0.0), 0.68, 0.65) - 0.1, sdCyl(p - vec3(0.0, 1.6, 0.0), 0.52, 0.2), 0.22);
    return d;
}
float cInner(vec3 p) {
    if (uShape == 4) return sdCyl(p - vec3(0.0, 1.0, 0.0), 0.77, 0.9);
    if (uShape == 5) {
        float d = smin(length(p - vec3(0.0, 0.96, 0.0)) - 0.87, sdCyl(p - vec3(0.0, 2.05, 0.0), 0.21, 0.55), 0.34);
        return smax(d, 0.15 - p.y, 0.1);
    }
    return smin(sdCyl(p - vec3(0.0, 0.8, 0.0), 0.63, 0.65) - 0.1, sdCyl(p - vec3(0.0, 1.6, 0.0), 0.47, 0.3), 0.22);
}
float cInterior(vec3 p) {
    float cap = (uShape == 4) ? 1.72 : (uShape == 5) ? 2.45 : 1.72;
    return max(cInner(p), p.y - cap);
}
float sdGlass(vec3 p) { return max(cOuter(p), -cInner(p)); }
float sdPlug(vec3 p) {
    if (uShape == 5) return sdCyl(p - vec3(0.0, 2.58, 0.0), 0.235 + 0.06 * clamp((p.y - 2.4) / 0.36, 0.0, 1.0), 0.19) - 0.015;
    if (uShape == 6) return sdCyl(p - vec3(0.0, 1.82, 0.0), 0.58, 0.14) - 0.03;
    return 1e3;
}
vec2 fillSpan() { return uShape == 4 ? vec2(0.1, 1.6) : uShape == 5 ? vec2(0.15, 1.5) : vec2(0.09, 1.4); }
float liqLevel(vec3 p) {
    vec2 f = fillSpan();
    float r = length(p.xz);
    return f.x + uFill * f.y + 0.03 * smoothstep(0.35, 0.8, r);           // menisco
}
float sdContentLiquid(vec3 p) {
    if (uShape < 4) return sdBody(p);
    return max(cInterior(p), p.y - liqLevel(p)) * 0.9;
}
float sdGrains(vec3 p) {
    vec2 f = fillSpan();
    float r2 = dot(p.xz, p.xz);
    float h = f.x + 0.1 + 0.3 * exp(-r2 * 1.6) + (vnoise(vec3(p.xz * 11.0, uSeed)) - 0.5) * 0.07 * uGrain
              + (vnoise(vec3(p.xz * 3.0, uSeed + 2.0)) - 0.5) * 0.12;
    return max(cInterior(p), p.y - h) * 0.6;
}

// ------------------------------------------------------------------ escena
#define ID_FLOOR 0
#define ID_BODY 1
#define ID_GLASS 2
#define ID_LIQ 3
#define ID_PLUG 5
#define ID_GRAINS 6

bool transmissive() { return uContent == 1 && uTransp > 0.1; }

vec2 map(vec3 p) {
    vec2 r = vec2(p.y, float(ID_FLOOR));
    if (uShape < 4) {
        float d = sdBody(p);
        if (d < r.x) r = vec2(d, transmissive() ? float(ID_LIQ) : float(ID_BODY));
        return r;
    }
    float g = sdGlass(p);
    if (g < r.x) r = vec2(g, float(ID_GLASS));
    float pl = sdPlug(p);
    if (pl < r.x) r = vec2(pl, float(ID_PLUG));
    if (uContent == 1) {
        float d = sdContentLiquid(p);
        if (d < r.x) r = vec2(d, transmissive() ? float(ID_LIQ) : float(ID_BODY));
    } else if (uContent == 3) {
        float d = sdGrains(p);
        if (d < r.x) r = vec2(d, float(ID_GRAINS));
    }
    return r;
}
float sdById(vec3 p, int id) {
    if (id == ID_GLASS) return sdGlass(p);
    if (id == ID_PLUG) return sdPlug(p);
    if (id == ID_LIQ) return sdContentLiquid(p);
    if (id == ID_GRAINS) return sdGrains(p);
    if (uShape < 4) return sdBody(p);
    return uContent == 1 ? sdContentLiquid(p) : sdGlass(p);
}
vec3 normalOf(vec3 p, int id) {
    const vec2 k = vec2(1.0, -1.0);
    const float e = 0.0012;
    return normalize(k.xyy * sdById(p + k.xyy * e, id) + k.yyx * sdById(p + k.yyx * e, id) +
                     k.yxy * sdById(p + k.yxy * e, id) + k.xxx * sdById(p + k.xxx * e, id));
}

// distancia sólo de lo que ocluye luz (sombras / AO)
bool gFloor = false;   // true mientras se sombrea el piso: ahí el recipiente entero tapa la luz
float sdOccl(vec3 p) {
    if (uShape < 4) return sdBody(p);
    float d = sdPlug(p);
    if (gFloor) return min(d, cOuter(p) + 0.04);
    if (uContent == 1) d = min(d, sdContentLiquid(p));
    else if (uContent == 3) d = min(d, sdGrains(p));
    return d;
}
float shadowFactor(vec3 ro, vec3 rd) {
    float res = 1.0, t = 0.03;
    for (int i = 0; i < 28; i++) {
        float h = sdOccl(ro + rd * t);
        res = min(res, 9.0 * h / t);
        t += clamp(h, 0.025, 0.28);
        if (res < 0.004 || t > 6.0) break;
    }
    res = clamp(res, 0.0, 1.0);
    return res * res * (3.0 - 2.0 * res);
}
float ambientOcc(vec3 p, vec3 n) {
    float occ = 0.0, sc = 1.0;
    for (int i = 0; i < 5; i++) {
        float h = 0.02 + 0.12 * float(i) / 4.0;
        occ += (h - sdOccl(p + n * h)) * sc;
        sc *= 0.82;
    }
    return clamp(1.0 - 2.2 * occ, 0.0, 1.0);
}

// ------------------------------------------------------------------ entorno (estudio)
vec3 backdrop(vec2 uv) {
    vec3 top = lin(uBgTop), bot = lin(uBgBot);
    vec3 c = mix(bot, top, smoothstep(0.0, 1.0, uv.y));
    float spot = exp(-dot((uv - vec2(0.5, 0.38)) * vec2(1.0, 1.35), (uv - vec2(0.5, 0.38)) * vec2(1.0, 1.35)) * 5.0);
    float vig = 1.0 - 0.55 * dot(uv - 0.5, uv - 0.5);
    return c * (0.8 + 0.5 * spot) * vig;
}
vec3 envMap(vec3 d, float rough) {
    float soft = mix(0.07, 0.9, rough);
    float peak = mix(1.0, 0.22, rough);
    vec3 c = mix(vec3(0.3, 0.32, 0.36), vec3(0.78, 0.8, 0.86), smoothstep(-0.15, 0.95, d.y));
    if (d.y < 0.0) c = mix(c, lin(uBgBot) * 0.8 + vec3(0.2, 0.21, 0.24), smoothstep(0.0, -0.35, d.y));
    // softbox principal (arriba a la izquierda)
    vec3 k = normalize(vec3(-0.55, 0.75, 0.5));
    c += vec3(1.0, 0.98, 0.95) * 3.2 * peak * smoothstep(cos(0.62 + soft * 0.5) - soft * 0.25, cos(0.62 + soft * 0.5) + soft * 0.1, dot(d, k));
    // tira de relleno (derecha)
    vec3 f = normalize(vec3(0.85, 0.25, 0.1));
    c += vec3(0.85, 0.92, 1.0) * 1.5 * peak * smoothstep(cos(0.3 + soft * 0.5) - soft * 0.2, cos(0.3 + soft * 0.5) + soft * 0.08, dot(d, f));
    // contraluz
    vec3 b = normalize(vec3(0.15, 0.55, -0.85));
    c += vec3(1.0) * 1.3 * peak * smoothstep(cos(0.45 + soft * 0.5) - soft * 0.2, cos(0.45 + soft * 0.5) + soft * 0.08, dot(d, b));
    // tiras verticales alrededor (las que hacen las rayas en cilindros y esferas pulidas)
    float az = atan(d.x, d.z);
    float strips = smoothstep(0.78, 0.97, sin(az * 3.0 + 0.4)) * smoothstep(-0.2, 0.3, d.y) * smoothstep(1.0, 0.45, d.y);
    c += vec3(0.9, 0.95, 1.0) * 1.8 * strips * peak;
    return c;
}
const vec3 KEY_DIR = normalize(vec3(-0.55, 0.75, 0.5));

vec3 shadeOpaque(vec3 p, vec3 n, vec3 rd, int id) {
    vec3 base = lin(uBase);
    float metal = uMetal, rough = uRough;
    vec3 nn = n;
    if (id == ID_BODY) {
        float v = fbm(p * 5.0 + uSeed);
        base *= 1.0 + (v - 0.5) * 0.45 * uGrain;
        vec3 g = vec3(vnoise(p * 24.0), vnoise(p * 24.0 + 7.3), vnoise(p * 24.0 + 3.1)) - 0.5;
        nn = normalize(n + g * 0.7 * uGrain * max(rough - 0.25, 0.0));
        if (uSparkle > 0.0) {                        // destellos de cristalitos
            vec3 cell = floor(p * 95.0);
            vec3 cn = normalize(h33(cell) * 2.0 - 1.0);
            nn = normalize(mix(nn, cn, uSparkle * 0.55 * step(0.45, h13(cell + 4.0))));
            base *= 1.0 + uSparkle * (h13(cell + 9.0) - 0.4) * 0.8;
        }
    } else if (id == ID_GRAINS) {
        vec3 cell = floor(p * 38.0);
        base *= 0.55 + 0.9 * h13(cell);
        vec3 cn = normalize(h33(cell + 3.0) * 2.0 - 1.0);
        nn = normalize(mix(n, cn, 0.55));
        rough = max(rough, 0.45);
    } else if (id == ID_PLUG) {
        if (uShape == 5) { base = lin(vec3(0.34, 0.2, 0.16)); metal = 0.0; rough = 0.8; }
        else { base = lin(vec3(0.1, 0.11, 0.13)); metal = 0.9; rough = 0.35; }
    }
    vec3 r = reflect(rd, nn);
    float ndv = clamp(dot(nn, -rd), 0.0, 1.0);
    float sh = shadowFactor(p + n * 0.02, KEY_DIR);
    float ao = ambientOcc(p, n);
    vec3 F0 = mix(vec3(0.04), pow(base, vec3(1.0 / 1.3)), metal);   // reflectancia del metal: más clara que el albedo lineal
    vec3 F = F0 + (max(vec3(1.0 - rough), F0) - F0) * pow(1.0 - ndv, 5.0);
    vec3 diff = base * (1.0 - metal);
    float ndl = max(dot(nn, KEY_DIR), 0.0);
    vec3 amb = mix(vec3(0.07, 0.075, 0.09), vec3(0.3, 0.32, 0.36), nn.y * 0.5 + 0.5);
    vec3 col = diff * (vec3(1.0, 0.97, 0.93) * 2.6 * ndl * sh + amb * ao * 1.3) * (1.0 - F);
    float so = (uShape >= 4 && id != ID_GRAINS) ? 1.0 : mix(0.35, 1.0, ao) * mix(0.55, 1.0, sh * 0.5 + 0.5);       // oclusión especular
    col += envMap(r, rough) * F * so;
    // brillo directo (sol de estudio)
    vec3 hh = normalize(KEY_DIR - rd);
    float sp = pow(max(dot(nn, hh), 0.0), mix(220.0, 8.0, rough)) * (1.0 - rough * 0.8);
    col += F * sp * 2.5 * sh;
    return col;
}

vec3 shadeFloor(vec3 p, vec2 uv, vec3 rd) {
    vec3 col = backdrop(uv);
    gFloor = true;
    float sh = shadowFactor(p + vec3(0, 0.02, 0), KEY_DIR);
    float ao = ambientOcc(p, vec3(0, 1, 0));
    float near = exp(-dot(p.xz, p.xz) * 0.25);
    gFloor = false;
    float soft = (uShape >= 4) ? 0.5 : 1.0;       // un recipiente deja pasar parte de la luz
    col *= mix(1.0, 0.45, (1.0 - sh) * near * soft) * mix(1.0, 0.6, (1.0 - ao) * soft);
    // la sombra de un recipiente es más débil: se deja pasar luz
    return col;
}

// ------------------------------------------------------------------ gas
void gasAccum(vec3 ro, vec3 rd, float tEnd, vec2 frag, inout vec3 gasCol, inout vec3 gasT) {
    // caja que contiene todos los recipientes
    vec3 bmin = vec3(-1.0, 0.0, -1.0), bmax = vec3(1.0, 2.7, 1.0);
    vec3 inv = 1.0 / rd, t0 = (bmin - ro) * inv, t1 = (bmax - ro) * inv;
    vec3 tm = min(t0, t1), tM = max(t0, t1);
    float ta = max(max(tm.x, tm.y), max(tm.z, 0.0)), tb = min(min(tM.x, tM.y), min(tM.z, tEnd));
    if (tb <= ta) return;
    const int N = 44;
    float ds = (tb - ta) / float(N);
    float jit = h13(vec3(frag, uTime * 0.0 + 1.0));
    vec3 sig = -log(max(lin(uTint), 0.03)) * uAbsorb * 0.55 + 0.012;
    vec3 pcol = mix(vec3(1.0), lin(uTint), 0.6) * mix(0.6, 1.2, uDark);
    float cell = 0.2 / max(uGasSize, 0.4);
    for (int i = 0; i < N; i++) {
        float t = ta + (float(i) + jit) * ds;
        vec3 p = ro + rd * t;
        float ins = smoothstep(0.02, -0.05, cInterior(p));
        if (ins <= 0.0) continue;
        gasT *= exp(-sig * ds * ins);
        gasCol += gasT * lin(uTint) * 0.035 * ds * 6.0 * ins;                 // neblina tenue
        vec3 cp = p / cell;
        vec3 id = floor(cp);
        vec3 rnd = h33(id);
        if (rnd.x < uGasAmt) {
            vec3 ph = h33(id + 11.0) * 6.28;
            vec3 c = vec3(0.5) + 0.3 * sin(ph + uTime * uGasSpeed * (0.6 + rnd.yzx * 1.4));
            float d = length(fract(cp) - c) * cell;
            float w = exp(-d * d / (0.0025 * uGasSize * uGasSize));
            gasCol += gasT * pcol * w * 0.5 * ins * (0.5 + 0.8 * rnd.z);
        }
    }
}

// ------------------------------------------------------------------ render
vec3 render(vec3 ro, vec3 rd, vec2 uv, vec2 frag, out float tEndOut) {
    vec3 col = vec3(0.0), tp = vec3(1.0);
    float tAcc = 0.0;
    float t = 0.0;
    bool inLiq = false;
    int glassHits = 0, bounces = 0;
    bool ended = false, refr = false;
    float tFirstEnd = 1e4;
    vec3 sigma = -log(max(lin(uTint), 0.02)) * uAbsorb * 1.4;

    for (int i = 0; i < 150; i++) {
        vec3 p = ro + rd * t;
        // ¿entramos a un líquido (cruzando el vidrio o su superficie)?
        if (!inLiq && transmissive() && sdContentLiquid(p) < 0.0005) {
            vec3 n = normalOf(p, ID_LIQ);
            vec3 r = refract(rd, n, 1.0 / uIor);
            rd = (dot(r, r) > 0.0) ? normalize(r) : reflect(rd, n);
            ro = p - n * 0.004; t = 0.0; inLiq = true; refr = true;
            continue;
        }
        if (inLiq) {
            float d = -sdContentLiquid(p);
            if (d < 0.0006) {                                    // salida del líquido
                vec3 n = -normalOf(p, ID_LIQ);                    // normal hacia el interior del medio
                vec3 r = refract(rd, n, uIor);
                if (dot(r, r) > 0.0) {
                    rd = normalize(r); ro = p + rd * 0.02; t = 0.0; inLiq = false;
                    tp *= 0.96;
                } else {                                         // reflexión interna total
                    rd = reflect(rd, n); ro = p + rd * 0.01; t = 0.0;
                    if (++bounces > 5) { tp = vec3(0.0); ended = true; }
                }
                if (ended) break;
                continue;
            }
            tp *= exp(-sigma * d);
            t += max(d, 0.003);
            if (t > 14.0) break;
            continue;
        }
        vec2 h = map(p);
        float d = h.x, tol = 0.0007 + 0.0012 * t;
        int id = int(h.y + 0.5);
        if (id == ID_GLASS) d = abs(d);
        if (d < tol) {
            if (id == ID_FLOOR) {
                col += tp * (refr ? backdrop(uv) * 3.5 + envMap(rd, 0.6) * 0.2 : shadeFloor(p, uv, rd));
                tFirstEnd = min(tFirstEnd, tAcc + t); ended = true; break;
            }
            if (id == ID_GLASS) {
                vec3 n = normalOf(p, ID_GLASS);
                if (dot(n, rd) > 0.0) n = -n;
                float ndv = clamp(dot(n, -rd), 0.0, 1.0);
                float F = 0.045 + 0.955 * pow(1.0 - ndv, 5.0);
                col += tp * F * envMap(reflect(rd, n), 0.0) * 0.9;
                tp *= (1.0 - F) * vec3(0.985, 1.0, 0.99);
                t += 0.014;
                if (++glassHits > 6) { /* demasiadas caras: ignorar el vidrio */ }
                continue;
            }
            if (id == ID_LIQ) {                                  // superficie desde afuera
                vec3 n = normalOf(p, ID_LIQ);
                float ndv = clamp(dot(n, -rd), 0.0, 1.0);
                float F0 = pow((uIor - 1.0) / (uIor + 1.0), 2.0);
                float F = F0 + (1.0 - F0) * pow(1.0 - ndv, 5.0);
                col += tp * F * envMap(reflect(rd, n), uRough);
                tp *= 1.0 - F;
                t += 0.012;
                continue;
            }
            vec3 n = normalOf(p, id);
            col += tp * shadeOpaque(p, n, rd, id);
            tFirstEnd = min(tFirstEnd, tAcc + t); ended = true; break;
        }
        t += d * ((id == ID_BODY || id == ID_GRAINS) ? 0.9 : 0.95);
        if (t > 14.0) break;
    }
    if (!ended) col += tp * (refr ? backdrop(uv) * 3.5 + envMap(rd, 0.6) * 0.2 : backdrop(uv));
    tEndOut = tFirstEnd;
    return col;
}

void main() {
    vec3 fwd = normalize(uCamTarget - uCamPos);
    vec3 right = normalize(cross(fwd, vec3(0.0, 1.0, 0.0)));
    vec3 up = cross(right, fwd);
    vec3 acc = vec3(0.0);
    int aa = max(uAA, 1);
    for (int j = 0; j < aa; j++) for (int i = 0; i < aa; i++) {
        vec2 off = (vec2(float(i), float(j)) + 0.5) / float(aa) - 0.5;
        vec2 frag = gl_FragCoord.xy + off;
        vec2 q = (frag * 2.0 - uRes) / uRes.y;
        vec3 rd = normalize(fwd * 2.5 + right * q.x + up * q.y);
        vec2 uv = frag / uRes;
        float tEnd;
        vec3 c = render(uCamPos, rd, uv, frag, tEnd);
        if (uContent == 2 && uShape >= 4) {
            // gas: se integra el volumen interior (recto: el vidrio fino no desvía)
            vec3 gc = vec3(0.0), gt = vec3(1.0);
            gasAccum(uCamPos, rd, tEnd, frag, gc, gt);
            c = gc + gt * c;
        }
        acc += c;
    }
    vec3 c = acc / float(aa * aa) * 0.62;
    // tone mapping (ACES de Narkowicz) y gamma
    c = clamp((c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14), 0.0, 1.0);
    c = pow(c, vec3(1.0 / 2.2));
    // grano muy suave contra el banding del degradé
    c += (h13(vec3(gl_FragCoord.xy, 3.0)) - 0.5) / 255.0;
    fragColor = vec4(c, 1.0);
}
"""


def _ascii(src: str) -> str:
    """Los drivers de GLSL esperan ASCII: los comentarios con tildes se normalizan."""
    import unicodedata
    return unicodedata.normalize("NFKD", src).encode("ascii", "ignore").decode()


VERT, FRAG = _ascii(VERT), _ascii(FRAG)
