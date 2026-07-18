"""
═══════════════════════════════════════════════════════
Grading Presets — Built-in color grade looks
═══════════════════════════════════════════════════════
"""


def get_builtin_presets():
    """Return list of built-in grading presets with slider values."""
    return [
        {
            'name': 'Cinematic Warm',
            'icon': '🎬',
            'params': {'exposure': 10, 'contrast': 20, 'saturation': -10, 'temperature': 30,
                       'tint': 5, 'highlights': -15, 'shadows': 10, 'hue_shift': 0,
                       'vibrance': 15, 'vignette': 35, 'color_boost': 10},
        },
        {
            'name': 'Cinematic Cool',
            'icon': '❄️',
            'params': {'exposure': -5, 'contrast': 25, 'saturation': -15, 'temperature': -35,
                       'tint': -5, 'highlights': -20, 'shadows': 5, 'hue_shift': 0,
                       'vibrance': 10, 'vignette': 30, 'color_boost': -5},
        },
        {
            'name': 'Teal & Orange',
            'icon': '🟠',
            'params': {'exposure': 5, 'contrast': 15, 'saturation': 10, 'temperature': 20,
                       'tint': -10, 'highlights': 10, 'shadows': -5, 'hue_shift': -10,
                       'vibrance': 25, 'vignette': 20, 'color_boost': 15},
        },
        {
            'name': 'Film Noir',
            'icon': '🖤',
            'params': {'exposure': -15, 'contrast': 45, 'saturation': -90, 'temperature': 0,
                       'tint': 0, 'highlights': -30, 'shadows': -20, 'hue_shift': 0,
                       'vibrance': -50, 'vignette': 60, 'color_boost': -40},
        },
        {
            'name': 'Vintage',
            'icon': '📷',
            'params': {'exposure': 10, 'contrast': -10, 'saturation': -25, 'temperature': 15,
                       'tint': 10, 'highlights': -20, 'shadows': 20, 'hue_shift': 5,
                       'vibrance': -15, 'vignette': 40, 'color_boost': -10},
        },
        {
            'name': 'Bleach Bypass',
            'icon': '🧪',
            'params': {'exposure': 5, 'contrast': 40, 'saturation': -50, 'temperature': -5,
                       'tint': 0, 'highlights': 10, 'shadows': -15, 'hue_shift': 0,
                       'vibrance': -30, 'vignette': 25, 'color_boost': -20},
        },
        {
            'name': 'High Contrast',
            'icon': '⚡',
            'params': {'exposure': 0, 'contrast': 50, 'saturation': 10, 'temperature': 0,
                       'tint': 0, 'highlights': 15, 'shadows': -20, 'hue_shift': 0,
                       'vibrance': 15, 'vignette': 15, 'color_boost': 5},
        },
        {
            'name': 'Muted Pastel',
            'icon': '🌸',
            'params': {'exposure': 15, 'contrast': -20, 'saturation': -30, 'temperature': 10,
                       'tint': 5, 'highlights': 20, 'shadows': 15, 'hue_shift': 10,
                       'vibrance': -20, 'vignette': 10, 'color_boost': -15},
        },
        {
            'name': 'Neon Pop',
            'icon': '🌈',
            'params': {'exposure': 5, 'contrast': 20, 'saturation': 50, 'temperature': -10,
                       'tint': -5, 'highlights': 10, 'shadows': 5, 'hue_shift': 0,
                       'vibrance': 50, 'vignette': 0, 'color_boost': 40},
        },
        {
            'name': 'Natural Skin',
            'icon': '👤',
            'params': {'exposure': 5, 'contrast': 5, 'saturation': -5, 'temperature': 10,
                       'tint': 5, 'highlights': -10, 'shadows': 5, 'hue_shift': 0,
                       'vibrance': 10, 'vignette': 10, 'color_boost': 15},
        },
    ]
