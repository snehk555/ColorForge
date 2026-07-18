"""
═══════════════════════════════════════════════════════
OKLab Color Space Conversion
═══════════════════════════════════════════════════════
Two functions:
  - srgb_to_oklab(frame_rgb)  → OKLab frame
  - oklab_to_srgb(oklab_frame) → sRGB frame

Reference: https://bottosson.github.io/posts/oklab/
OKLab is perceptually uniform — ideal for color grading
"""

import numpy as np


def srgb_to_oklab(frame_rgb):
    """
    Convert sRGB (0–255 uint8) frame to OKLab color space.

    Args:
        frame_rgb: np.array (H, W, 3) uint8 in RGB order (0–255)

    Returns:
        np.array (H, W, 3) float32 — [L, a, b] channels
        L: lightness (0.0 – 1.0)
        a: green↔red axis (~-0.4 – +0.4)
        b: blue↔yellow axis (~-0.4 – +0.4)
    """
    # sRGB → linear RGB (inverse gamma)
    rgb_float = frame_rgb.astype(np.float32) / 255.0
    linear = np.where(
        rgb_float <= 0.04045,
        rgb_float / 12.92,
        np.power((rgb_float + 0.055) / 1.055, 2.4)
    )

    r, g, b = linear[..., 0], linear[..., 1], linear[..., 2]

    # Linear RGB → LMS (cone response)
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b

    # LMS → cube root LMS
    l_ = np.cbrt(l)
    m_ = np.cbrt(m)
    s_ = np.cbrt(s)

    # Cube root LMS → OKLab
    L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_
    a_ch = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_
    b_ch = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_

    return np.stack([L, a_ch, b_ch], axis=-1).astype(np.float32)


def oklab_to_srgb(oklab_frame):
    """
    Convert OKLab frame back to sRGB (0–255 uint8).

    Args:
        oklab_frame: np.array (H, W, 3) float32 — [L, a, b] channels

    Returns:
        np.array (H, W, 3) uint8 in RGB order (0–255)
    """
    L = oklab_frame[..., 0]
    a_ch = oklab_frame[..., 1]
    b_ch = oklab_frame[..., 2]

    # OKLab → cube root LMS
    l_ = L + 0.3963377774 * a_ch + 0.2158037573 * b_ch
    m_ = L - 0.1055613458 * a_ch - 0.0638541728 * b_ch
    s_ = L - 0.0894841775 * a_ch - 1.2914855480 * b_ch

    # Cube root LMS → LMS (cube)
    l = l_ * l_ * l_
    m = m_ * m_ * m_
    s = s_ * s_ * s_

    # LMS → linear RGB
    r = +4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    b = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    linear = np.stack([r, g, b], axis=-1)
    linear = np.clip(linear, 0.0, 1.0)

    # Linear RGB → sRGB (gamma)
    srgb = np.where(
        linear <= 0.0031308,
        linear * 12.92,
        1.055 * np.power(linear, 1.0 / 2.4) - 0.055
    )

    return np.clip(srgb * 255.0, 0, 255).astype(np.uint8)
