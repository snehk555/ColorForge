#version 300 es
precision highp float;
//  PREVIEW.FRAG — Fragment Shader for Dynamic Crop + Color Grade
//  Crops video texture and applies real-time color adjustments on GPU

in vec2 v_texCoord;
out vec4 fragColor;

uniform sampler2D u_videoTexture;

// Crop region (normalized 0-1)
uniform vec4 u_cropRect;  // x, y, w, h

// Color Grade Uniforms
uniform float u_exposure;     // -2.0 to +2.0
uniform float u_contrast;     // -1.0 to +1.0
uniform float u_saturation;   // 0.0 to 2.0
uniform float u_temperature;  // -100 to +100
uniform float u_tint;         // -100 to +100
uniform float u_highlights;   // -1.0 to +1.0
uniform float u_shadows;      // -1.0 to +1.0
uniform float u_vibrance;     // -1.0 to +1.0
uniform float u_vignette;     // 0.0 to 1.0

// ── Color Space Conversions ──
vec3 rgb2hsl(vec3 c) {
  float maxC = max(c.r, max(c.g, c.b));
  float minC = min(c.r, min(c.g, c.b));
  float l = (maxC + minC) * 0.5;
  float s = 0.0, h = 0.0;
  if (maxC != minC) {
    float d = maxC - minC;
    s = l > 0.5 ? d / (2.0 - maxC - minC) : d / (maxC + minC);
    if (maxC == c.r) h = (c.g - c.b) / d + (c.g < c.b ? 6.0 : 0.0);
    else if (maxC == c.g) h = (c.b - c.r) / d + 2.0;
    else h = (c.r - c.g) / d + 4.0;
    h /= 6.0;
  }
  return vec3(h, s, l);
}

float hue2rgb(float p, float q, float t) {
  if (t < 0.0) t += 1.0;
  if (t > 1.0) t -= 1.0;
  if (t < 1.0/6.0) return p + (q - p) * 6.0 * t;
  if (t < 0.5) return q;
  if (t < 2.0/3.0) return p + (q - p) * (2.0/3.0 - t) * 6.0;
  return p;
}

vec3 hsl2rgb(vec3 hsl) {
  if (hsl.y == 0.0) return vec3(hsl.z);
  float q = hsl.z < 0.5 ? hsl.z * (1.0 + hsl.y) : hsl.z + hsl.y - hsl.z * hsl.y;
  float p = 2.0 * hsl.z - q;
  return vec3(
    hue2rgb(p, q, hsl.x + 1.0/3.0),
    hue2rgb(p, q, hsl.x),
    hue2rgb(p, q, hsl.x - 1.0/3.0)
  );
}

void main() {
  // Map texture coords through crop rect
  vec2 uv = u_cropRect.xy + v_texCoord * u_cropRect.zw;
  vec3 color = texture(u_videoTexture, uv).rgb;

  // ── Exposure ──
  color *= pow(2.0, u_exposure);

  // ── Contrast ──
  color = (color - 0.5) * (1.0 + u_contrast) + 0.5;

  // ── Temperature (warm/cool shift) ──
  float temp = u_temperature / 100.0;
  color.r += temp * 0.1;
  color.b -= temp * 0.1;

  // ── Tint (green/magenta shift) ──
  float tintVal = u_tint / 100.0;
  color.g += tintVal * 0.1;

  // ── Highlights & Shadows ──
  float lum = dot(color, vec3(0.2126, 0.7152, 0.0722));
  float highlightMask = smoothstep(0.5, 1.0, lum);
  float shadowMask = 1.0 - smoothstep(0.0, 0.5, lum);
  color += u_highlights * highlightMask * 0.3;
  color += u_shadows * shadowMask * 0.3;

  // ── Saturation ──
  vec3 grey = vec3(lum);
  color = mix(grey, color, u_saturation);

  // ── Vibrance (saturation boost for desaturated colors) ──
  float maxChannel = max(color.r, max(color.g, color.b));
  float minChannel = min(color.r, min(color.g, color.b));
  float currentSat = (maxChannel - minChannel) / (maxChannel + 0.001);
  float vibranceBoost = u_vibrance * (1.0 - currentSat);
  color = mix(grey, color, 1.0 + vibranceBoost);

  // ── Vignette ──
  if (u_vignette > 0.0) {
    float dist = distance(v_texCoord, vec2(0.5));
    float vig = 1.0 - smoothstep(0.3, 0.8, dist) * u_vignette;
    color *= vig;
  }

  // Clamp and output
  fragColor = vec4(clamp(color, 0.0, 1.0), 1.0);
}
