// Palette changes for the existing seasonal artwork control. The cover class
// still comes from WorldCover, including when the artwork is on.
export const COVER_SEASON_TINTS = {
  off: { wood: [0, 0, 0], crop: [0, 0, 0] },
  spring: { wood: [0.025, 0.045, -0.015], crop: [-0.065, 0.045, -0.015] },
  summer: { wood: [0.015, 0.025, 0], crop: [0.015, 0.02, 0] },
  autumn: { wood: [0.075, 0.01, -0.01], crop: [0.025, -0.045, -0.02] },
  winter: { wood: [0.035, 0.055, 0.08], crop: [-0.065, -0.025, 0.08] },
};

// Match the relief's light. The textures stay fixed in map coordinates as the camera moves.
export const LAND_COVER_MATERIAL = `
float patternSeed(ivec2 p) {
  uint n = uint(p.x) * 1664525u ^ uint(p.y) * 1013904223u;
  n ^= n >> 16;
  n *= 2246822519u;
  return float(n & 65535u) / 65535.0;
}

float groundMottle(vec2 p) {
  // Fade each patch to the ground colour at its edges. One seed per patch
  // gives variation without tracing rows, tree positions or field edges.
  vec2 gridPoint = vec2(p.x + 0.45 * p.y, p.y - 0.28 * p.x);
  vec2 f = fract(gridPoint);
  vec2 fade = 4.0 * f * (1.0 - f);
  return fade.x * fade.y * (patternSeed(ivec2(floor(gridPoint))) - 0.5);
}

vec3 coverMaterial(int code, vec3 prior, float detail) {
  vec2 metres = v_world * 1000.0;
  vec3 base;
  if (code == 10 || code == 95) {
    base = vec3(0.29, 0.41, 0.31) + u_woodTint;
    if (detail > 0.0) base *= 1.0 + detail * 0.29 * groundMottle(metres / 23.0);
  } else if (code == 40) {
    base = vec3(0.70, 0.62, 0.38) + u_cropTint;
    if (detail > 0.0) base *= 1.0 + detail * 0.13 * groundMottle(metres / 46.0);
  } else if (code == 20) base = vec3(0.45, 0.50, 0.38);
  else if (code == 30) base = vec3(0.54, 0.59, 0.40);
  else if (code == 50) base = vec3(0.55, 0.53, 0.49);
  else if (code == 60) base = vec3(0.60, 0.59, 0.56);
  else if (code == 70) base = vec3(0.83, 0.88, 0.89);
  else if (code == 90) base = vec3(0.40, 0.52, 0.42);
  else if (code == 100) base = vec3(0.54, 0.55, 0.39);
  else return prior;
  float lighting = mix(0.72, 1.25, dot(prior, vec3(0.2126, 0.7152, 0.0722)));
  return mix(base * lighting, prior, 0.23);
}
`;
