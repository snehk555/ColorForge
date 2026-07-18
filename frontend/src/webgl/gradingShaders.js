/**
 * ═══════════════════════════════════════════════════════
 * gradingShaders.js — GLSL Shaders for real-time color grading
 * Replicates grade_pipeline.py (OKLab) math in GPU fragment shader
 * ═══════════════════════════════════════════════════════
 */

export const VERTEX_SHADER = `#version 300 es
  in vec2 a_position;
  in vec2 a_texCoord;
  out vec2 v_texCoord;
  void main() {
    gl_Position = vec4(a_position, 0.0, 1.0);
    v_texCoord = a_texCoord;
  }
`

export const FRAGMENT_SHADER = `#version 300 es
  precision mediump float;
  in vec2 v_texCoord;
  out vec4 fragColor;

  uniform sampler2D u_video;
  uniform sampler2D u_mask;    // FG/BG mask (0=BG, 1=FG)
  uniform sampler2D u_curves;  // 1D LUT (RGBA = R,G,B,Master)
  uniform bool u_hasMask;

  // ── Global params ──
  uniform float u_g_exposure;
  uniform float u_g_brightness;
  uniform float u_g_contrast;
  uniform float u_g_saturation;
  uniform float u_g_temperature;
  uniform float u_g_tint;
  uniform float u_g_highlights;
  uniform float u_g_shadows;
  uniform float u_g_whites;
  uniform float u_g_blacks;
  uniform float u_g_hue_shift;
  uniform float u_g_vibrance;
  uniform float u_g_color_boost;
  uniform float u_g_vignette;
  uniform float u_g_vignette_size;
  uniform float u_g_vignette_roundness;
  uniform float u_g_vignette_feather;
  uniform float u_g_vignette_expos;
  uniform float u_g_vignette_high;
  uniform vec2  u_g_lift;
  uniform vec2  u_g_gamma;
  uniform vec2  u_g_gain;
  uniform vec3  u_g_hsl[8]; // Array of 8 vec3(h, s, l)

  // ── Foreground params ──
  uniform float u_fg_exposure;
  uniform float u_fg_brightness;
  uniform float u_fg_contrast;
  uniform float u_fg_saturation;
  uniform float u_fg_temperature;
  uniform float u_fg_tint;
  uniform float u_fg_highlights;
  uniform float u_fg_shadows;
  uniform float u_fg_whites;
  uniform float u_fg_blacks;
  uniform float u_fg_hue_shift;
  uniform float u_fg_vibrance;
  uniform float u_fg_color_boost;
  uniform float u_fg_vignette;
  uniform float u_fg_vignette_size;
  uniform float u_fg_vignette_roundness;
  uniform float u_fg_vignette_feather;
  uniform float u_fg_vignette_expos;
  uniform float u_fg_vignette_high;
  uniform vec2  u_fg_lift;
  uniform vec2  u_fg_gamma;
  uniform vec2  u_fg_gain;
  uniform vec3  u_fg_hsl[8]; // Array of 8 vec3(h, s, l)

  // ── Background params ──
  uniform float u_bg_exposure;
  uniform float u_bg_brightness;
  uniform float u_bg_contrast;
  uniform float u_bg_saturation;
  uniform float u_bg_temperature;
  uniform float u_bg_tint;
  uniform float u_bg_highlights;
  uniform float u_bg_shadows;
  uniform float u_bg_whites;
  uniform float u_bg_blacks;
  uniform float u_bg_hue_shift;
  uniform float u_bg_vibrance;
  uniform float u_bg_color_boost;
  uniform float u_bg_vignette;
  uniform float u_bg_vignette_size;
  uniform float u_bg_vignette_roundness;
  uniform float u_bg_vignette_feather;
  uniform float u_bg_vignette_expos;
  uniform float u_bg_vignette_high;
  uniform vec2  u_bg_lift;
  uniform vec2  u_bg_gamma;
  uniform vec2  u_bg_gain;
  uniform vec3  u_bg_hsl[8]; // Array of 8 vec3(h, s, l)

  // Resolution for vignette
  uniform vec2 u_resolution;

  // ════════════════════════════════════
  //  sRGB <-> Linear <-> OKLab conversions
  // ════════════════════════════════════

  float srgb_to_linear(float c) {
    return c <= 0.04045 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4);
  }

  float linear_to_srgb(float c) {
    return c <= 0.0031308 ? c * 12.92 : 1.055 * pow(c, 1.0 / 2.4) - 0.055;
  }

  vec3 srgb_to_linear_v(vec3 rgb) {
    return vec3(srgb_to_linear(rgb.r), srgb_to_linear(rgb.g), srgb_to_linear(rgb.b));
  }

  vec3 linear_to_srgb_v(vec3 rgb) {
    return vec3(linear_to_srgb(rgb.r), linear_to_srgb(rgb.g), linear_to_srgb(rgb.b));
  }

  vec3 linear_to_oklab(vec3 rgb) {
    float l = 0.4122214708 * rgb.r + 0.5363325363 * rgb.g + 0.0514459929 * rgb.b;
    float m = 0.2119034982 * rgb.r + 0.6806995451 * rgb.g + 0.1073969566 * rgb.b;
    float s = 0.0883024619 * rgb.r + 0.2817188376 * rgb.g + 0.6299787005 * rgb.b;
    l = pow(max(l, 0.0), 1.0 / 3.0);
    m = pow(max(m, 0.0), 1.0 / 3.0);
    s = pow(max(s, 0.0), 1.0 / 3.0);
    return vec3(
      0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    );
  }

  vec3 oklab_to_linear(vec3 lab) {
    float l = lab.x + 0.3963377774 * lab.y + 0.2158037573 * lab.z;
    float m = lab.x - 0.1055613458 * lab.y - 0.0638541728 * lab.z;
    float s = lab.x - 0.0894841775 * lab.y - 1.2914855480 * lab.z;
    l = l * l * l;
    m = m * m * m;
    s = s * s * s;
    return vec3(
       4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s
    );
  }

  // ════════════════════════════════════
  //  Grading operations (in OKLab space)
  // ════════════════════════════════════

  vec3 applyExposure(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    lab.x *= pow(2.0, amount * 0.5); // non-linear exposure shift
    return lab;
  }

  vec3 applyBrightness(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    lab.x += amount * 0.005; // linear brightness shift
    return lab;
  }

  vec3 applyWhites(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float w = smoothstep(0.7, 1.0, lab.x); // hard whites emphasis
    lab.x += w * amount * 0.005;
    return lab;
  }

  vec3 applyBlacks(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float w = 1.0 - smoothstep(0.0, 0.3, lab.x); // hard blacks emphasis
    lab.x += w * amount * 0.005;
    return lab;
  }

  vec3 applyContrast(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float factor = 1.0 + amount * 0.01;
    lab.x = 0.5 + (lab.x - 0.5) * factor;
    return lab;
  }

  vec3 applySaturation(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float factor = 1.0 + amount * 0.01;
    lab.y *= factor;
    lab.z *= factor;
    return lab;
  }

  vec3 applyTemperature(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    lab.y += amount * 0.003;
    return lab;
  }

  vec3 applyTint(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    lab.z += amount * 0.003;
    return lab;
  }

  vec3 applyHighlights(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float w = smoothstep(0.5, 1.0, lab.x); // broad highlights
    lab.x += w * amount * 0.005;
    return lab;
  }

  vec3 applyShadows(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float w = 1.0 - smoothstep(0.0, 0.5, lab.x); // broad shadows
    lab.x += w * amount * 0.005;
    return lab;
  }

  vec3 applyHslSpecific(vec3 lab, vec3 hsl_adjusts[8]) {
    float chroma = sqrt(lab.y * lab.y + lab.z * lab.z);
    if (chroma < 0.001) return lab;

    float current_angle = atan(lab.z, lab.y) * 180.0 / 3.14159265;
    if (current_angle < 0.0) current_angle += 360.0;

    vec3 total_shift = vec3(0.0);
    float total_weight = 0.0;

    for (int i = 0; i < 8; i++) {
        vec3 adjust = hsl_adjusts[i];
        if (adjust.x == 0.0 && adjust.y == 0.0 && adjust.z == 0.0) continue;

        float target = 0.0;
        if (i == 1) target = 30.0;
        else if (i == 2) target = 60.0;
        else if (i == 3) target = 120.0;
        else if (i == 4) target = 180.0;
        else if (i == 5) target = 240.0;
        else if (i == 6) target = 280.0;
        else if (i == 7) target = 320.0;

        float diff = abs(current_angle - target);
        if (diff > 180.0) diff = 360.0 - diff;

        // Gaussian-like falloff for hue proximity
        float w = exp(-(diff * diff) / 800.0);
        
        total_shift += adjust * w;
        total_weight += w;
    }

    if (total_weight > 0.0) {
        // Apply Hue Shift
        if (total_shift.x != 0.0) {
            float angle_shift = total_shift.x * 3.14159265 / 180.0;
            float cosA = cos(angle_shift);
            float sinA = sin(angle_shift);
            float a = lab.y;
            float b = lab.z;
            lab.y = a * cosA - b * sinA;
            lab.z = a * sinA + b * cosA;
        }
        // Apply Saturation Shift
        if (total_shift.y != 0.0) {
            float factor = 1.0 + total_shift.y * 0.01;
            lab.y *= factor;
            lab.z *= factor;
        }
        // Apply Luminance Shift
        if (total_shift.z != 0.0) {
            lab.x += total_shift.z * 0.002 * (lab.x); // scale luminance shift by current lightness
        }
    }
    return lab;
  }

  vec3 applyHueShift(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float angle = amount * 3.14159265 / 180.0;
    float cosA = cos(angle);
    float sinA = sin(angle);
    float a = lab.y;
    float b = lab.z;
    lab.y = a * cosA - b * sinA;
    lab.z = a * sinA + b * cosA;
    return lab;
  }

  vec3 applyVibrance(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float chroma = sqrt(lab.y * lab.y + lab.z * lab.z);
    float boost = 1.0 + amount * 0.01 * (1.0 - min(chroma * 4.0, 1.0));
    lab.y *= boost;
    lab.z *= boost;
    return lab;
  }

  vec3 applyColorBoost(vec3 lab, float amount) {
    if (amount == 0.0) return lab;
    float factor = 1.0 + amount * 0.015;
    lab.y *= factor;
    lab.z *= factor;
    return lab;
  }

  vec3 applyLift(vec3 lab, vec2 liftAB) {
    if (liftAB.x == 0.0 && liftAB.y == 0.0) return lab;
    float w = 1.0 - lab.x;
    lab.y += liftAB.x * 0.05 * w;
    lab.z += liftAB.y * 0.05 * w;
    return lab;
  }

  vec3 applyGamma(vec3 lab, vec2 gammaAB) {
    if (gammaAB.x == 0.0 && gammaAB.y == 0.0) return lab;
    float w = 1.0 - abs(lab.x - 0.5) * 2.0;
    lab.y += gammaAB.x * 0.05 * w;
    lab.z += gammaAB.y * 0.05 * w;
    return lab;
  }

  vec3 applyGain(vec3 lab, vec2 gainAB) {
    if (gainAB.x == 0.0 && gainAB.y == 0.0) return lab;
    float w = lab.x;
    lab.y += gainAB.x * 0.05 * w;
    lab.z += gainAB.y * 0.05 * w;
    return lab;
  }

  vec3 applyVignette(vec3 lab, float amount, float size, float roundness, float feather, float expos, float high, vec2 uv, vec2 res) {
    if (amount == 0.0 && expos == 0.0 && high == 0.0) return lab;
    
    vec2 center = uv - 0.5;
    // apply roundness 
    float aspect = res.x / res.y;
    // Map roundness (-100 to 100) to aspect ratio multiplier
    float aspect_mult = 1.0 + (roundness * 0.01) * (1.0 - aspect);
    center.x *= aspect * aspect_mult;

    float dist = length(center);
    
    // Map size (0 to 100) and feather (0 to 100)
    float base_radius = 0.5 * (1.1 - size * 0.01);
    float feather_blur = 0.1 + (feather * 0.005);
    
    float vig = smoothstep(base_radius - feather_blur, base_radius + feather_blur, dist);
    
    if (amount != 0.0) {
      lab.x *= mix(1.0, 1.0 - (amount * 0.01), vig);
    }
    if (expos != 0.0) {
      lab.x *= mix(1.0, pow(2.0, (expos * 0.01) * -0.5), vig);
    }
    if (high != 0.0) {
      float w = smoothstep(0.5, 1.0, lab.x);
      lab.x += w * ((high - 50.0) * -0.01) * vig;
    }

    return lab;
  }

  // ═══ Apply all params as a single layer ═══
  vec3 applyGradingLayer(vec3 lab, float exposure, float brightness, float contrast, float saturation,
                         float temperature, float tint, float highlights, float shadows, float whites, float blacks,
                         float hue_shift, float vibrance, float color_boost, 
                         float vig_amt, float vig_sz, float vig_rnd, float vig_fth, float vig_exp, float vig_hi,
                         vec2 lift, vec2 gamma, vec2 gain, vec3 hsl_arr[8], vec2 uv, vec2 res) {
    lab = applyExposure(lab, exposure);
    lab = applyBrightness(lab, brightness);
    lab = applyContrast(lab, contrast);
    lab = applyHighlights(lab, highlights);
    lab = applyShadows(lab, shadows);
    lab = applyWhites(lab, whites);
    lab = applyBlacks(lab, blacks);
    
    lab = applyTemperature(lab, temperature);
    lab = applyTint(lab, tint);
    lab = applySaturation(lab, saturation);
    lab = applyVibrance(lab, vibrance);
    lab = applyColorBoost(lab, color_boost);
    lab = applyHueShift(lab, hue_shift);
    lab = applyHslSpecific(lab, hsl_arr);

    lab = applyLift(lab, lift);
    lab = applyGamma(lab, gamma);
    lab = applyGain(lab, gain);
    
    lab = applyVignette(lab, vig_amt, vig_sz, vig_rnd, vig_fth, vig_exp, vig_hi, uv, res);
    return lab;
  }

  // ═══ MAIN ═══
  void main() {
    vec4 texColor = texture(u_video, v_texCoord);
    vec3 srgb = texColor.rgb;

    // sRGB → Linear → OKLab
    vec3 linear_rgb = srgb_to_linear_v(srgb);
    vec3 lab = linear_to_oklab(linear_rgb);

    // 1 & 2) Grading Application (Global vs Masked)
    if (u_hasMask) {
      float maskVal = texture(u_mask, v_texCoord).r;

      // FG layer
      vec3 fg_lab = applyGradingLayer(lab,
        u_fg_exposure, u_fg_brightness, u_fg_contrast, u_fg_saturation,
        u_fg_temperature, u_fg_tint, u_fg_highlights, u_fg_shadows, u_fg_whites, u_fg_blacks,
        u_fg_hue_shift, u_fg_vibrance, u_fg_color_boost, 
        u_fg_vignette, u_fg_vignette_size, u_fg_vignette_roundness, u_fg_vignette_feather, u_fg_vignette_expos, u_fg_vignette_high,
        u_fg_lift, u_fg_gamma, u_fg_gain, u_fg_hsl, v_texCoord, u_resolution);

      // BG layer
      vec3 bg_lab = applyGradingLayer(lab,
        u_bg_exposure, u_bg_brightness, u_bg_contrast, u_bg_saturation,
        u_bg_temperature, u_bg_tint, u_bg_highlights, u_bg_shadows, u_bg_whites, u_bg_blacks,
        u_bg_hue_shift, u_bg_vibrance, u_bg_color_boost, 
        u_bg_vignette, u_bg_vignette_size, u_bg_vignette_roundness, u_bg_vignette_feather, u_bg_vignette_expos, u_bg_vignette_high,
        u_bg_lift, u_bg_gamma, u_bg_gain, u_bg_hsl, v_texCoord, u_resolution);

      // Blend FG+BG by mask
      lab = mix(bg_lab, fg_lab, maskVal);
    } else {
      // Global grading (entire frame)
      lab = applyGradingLayer(lab,
        u_g_exposure, u_g_brightness, u_g_contrast, u_g_saturation,
        u_g_temperature, u_g_tint, u_g_highlights, u_g_shadows, u_g_whites, u_g_blacks,
        u_g_hue_shift, u_g_vibrance, u_g_color_boost, 
        u_g_vignette, u_g_vignette_size, u_g_vignette_roundness, u_g_vignette_feather, u_g_vignette_expos, u_g_vignette_high,
        u_g_lift, u_g_gamma, u_g_gain, u_g_hsl, v_texCoord, u_resolution);
    }

    // Apply Master Curve to OKLab L channel
    lab.x = texture(u_curves, vec2(clamp(lab.x, 0.0, 1.0), 0.5)).a;

    // OKLab → Linear → sRGB
    vec3 result_linear = oklab_to_linear(lab);
    vec3 result_srgb = linear_to_srgb_v(result_linear);

    // Apply RGB Curves to sRGB layer
    float r = texture(u_curves, vec2(clamp(result_srgb.r, 0.0, 1.0), 0.5)).r;
    float g = texture(u_curves, vec2(clamp(result_srgb.g, 0.0, 1.0), 0.5)).g;
    float b = texture(u_curves, vec2(clamp(result_srgb.b, 0.0, 1.0), 0.5)).b;
    result_srgb = vec3(r, g, b);

    fragColor = vec4(clamp(result_srgb, 0.0, 1.0), texColor.a);
  }
`

/**
 * List of all uniform param names per layer prefix.
 * Used by useWebGLGrading to set uniforms from React state.
 */
export const PARAM_UNIFORMS = [
  'exposure', 'brightness', 'contrast', 'saturation', 'temperature', 'tint',
  'highlights', 'shadows', 'whites', 'blacks',
  'hue_shift', 'vibrance', 'color_boost',
  'vignette', 'vignette_size', 'vignette_roundness', 'vignette_feather', 'vignette_expos', 'vignette_high'
]

export const VEC2_UNIFORMS = ['lift', 'gamma', 'gain']
