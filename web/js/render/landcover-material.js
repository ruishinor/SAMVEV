// WorldCover colors in the same light as the terrain relief. All patterns use map coordinates.
export const LAND_COVER_MATERIAL = `
float patternSeed(ivec2 p) {
  uint n = uint(p.x) * 1664525u ^ uint(p.y) * 1013904223u;
  n ^= n >> 16;
  n *= 2246822519u;
  return float(n & 65535u) / 65535.0;
}

vec3 coverMaterial(int code, vec3 prior, float detail) {
  vec2 metres = v_world * 1000.0;
  vec3 base;
  if (code == 10 || code == 95) {
    base = vec3(0.32, 0.44, 0.30);
    if (detail > 0.0) {
      vec2 plot = metres / 17.0;
      ivec2 id = ivec2(floor(plot));
      vec2 offset = vec2(patternSeed(id), patternSeed(id.yx + 91)) * 0.36 + 0.32;
      vec2 d = fract(plot) - offset;
      float crown = 1.0 - smoothstep(0.12, 0.28, length(d));
      float light = 0.11 - 0.23 * smoothstep(-0.14, 0.16, d.x + d.y);
      base *= 1.0 + detail * crown * light;
    }
  } else if (code == 40) {
    base = vec3(0.66, 0.64, 0.40);
    // Show cultivated ground without drawing field boundaries.
    base *= 1.0 + detail * 0.055 * sin(dot(metres, vec2(0.15, 0.56)));
  } else if (code == 20) base = vec3(0.43, 0.48, 0.35);
  else if (code == 30) base = vec3(0.57, 0.62, 0.39);
  else if (code == 50) base = vec3(0.64, 0.61, 0.55);
  else if (code == 60) base = vec3(0.64, 0.62, 0.58);
  else if (code == 70) base = vec3(0.83, 0.88, 0.89);
  else if (code == 90) base = vec3(0.40, 0.52, 0.42);
  else if (code == 100) base = vec3(0.54, 0.55, 0.39);
  else return prior;
  float lighting = mix(0.8, 1.12, dot(prior, vec3(0.2126, 0.7152, 0.0722)));
  return mix(base * lighting, prior, 0.23);
}
`;
