"""
═══════════════════════════════════════════════════════
SAM3 Model Manager — Lazy loader for Segment Anything 3
═══════════════════════════════════════════════════════
Single class: SAM3ModelManager

SAM3 is a single large model (~3.4GB, 848M params).
Supports: point prompts, box prompts, text prompts (PCS).
"""

import os
import gc

# SAM3 is ONE model — not multiple sizes like SAM2.1
# The Ultralytics integration uses 'sam3.pt'
SAM3_REGISTRY = {
    'sam3': {
        'file': 'sam3.pt',
        'desc': '🏆 SAM3 — Segment Anything 3 (~3.4GB, text+point+box prompts)',
    },
}


class SAM3ModelManager:
    """
    Lazy SAM3 model loader with GPU auto-detection.
    SAM3 requires ~16GB VRAM for GPU. Falls back to CPU if not enough.
    """

    def __init__(self):
        self._model = None
        self._model_name = None
        self._device = None

    def get_model(self, model_name='sam3'):
        """Load SAM3 model (reuses if already loaded)."""
        if self._model is not None and self._model_name == model_name:
            return self._model

        # Unload previous
        self._unload()

        try:
            from ultralytics import SAM
        except ImportError:
            raise ImportError(
                "ultralytics not installed or SAM3 not available. "
                "Run: pip install -U ultralytics"
            )

        entry = SAM3_REGISTRY.get(model_name, SAM3_REGISTRY['sam3'])
        filename = entry['file']

        # Check locally first
        models_dir = self._get_models_dir()
        local_path = os.path.join(models_dir, filename)

        if os.path.exists(local_path):
            print(f"[SAM3] 📂 Loading SAM3 from: {local_path}")
            self._model = SAM(local_path)
        else:
            print(f"[SAM3] 📥 Downloading SAM3 (~3.4GB). This may take a while...")
            self._model = SAM(filename)

            # Move to models dir
            cwd_path = os.path.join(os.getcwd(), filename)
            if os.path.exists(cwd_path) and os.path.abspath(cwd_path) != os.path.abspath(local_path):
                try:
                    import shutil
                    shutil.move(cwd_path, local_path)
                    print(f"[SAM3] 📦 Saved to: {local_path}")
                except Exception:
                    print(f"[SAM3] ⚠️ Could not move model to {local_path}")

        self._model_name = model_name

        # GPU auto-detect
        try:
            import torch
            if torch.cuda.is_available():
                vram = torch.cuda.get_device_properties(0).total_mem / (1024**3)
                if vram >= 12:
                    self._model.to('cuda')
                    self._device = 'cuda'
                    print(f"[SAM3] ✅ Loaded on CUDA GPU ({vram:.0f}GB VRAM)")
                else:
                    self._device = 'cpu'
                    print(f"[SAM3] ⚠️ Only {vram:.0f}GB VRAM — using CPU (SAM3 needs ~16GB)")
            else:
                self._device = 'cpu'
                print(f"[SAM3] ✅ Loaded on CPU")
        except ImportError:
            self._device = 'cpu'
            print(f"[SAM3] ✅ Loaded (CPU mode)")

        return self._model

    def _unload(self):
        """Unload current model and free memory."""
        if self._model is not None:
            try:
                self._model.cpu()
            except Exception:
                pass
            del self._model
            self._model = None
            self._model_name = None
            try:
                import torch
                if torch.cuda.is_available():
                    torch.cuda.empty_cache()
            except Exception:
                pass
            gc.collect()

    def _get_models_dir(self):
        """Return models/sam3/ directory, creating if needed."""
        script_dir = os.path.dirname(os.path.abspath(__file__))
        models_dir = os.path.join(script_dir, '..', 'models', 'sam3')
        os.makedirs(models_dir, exist_ok=True)
        return models_dir

    @property
    def device(self):
        return self._device or 'cpu'

    @property
    def is_loaded(self):
        return self._model is not None


# Global singleton
_sam3_manager = SAM3ModelManager()
