"""
DynamicMode — ONE-CLICK INSTALLER
Run: python setup.py
Auto-downloads all dependencies + checks FFmpeg/FFprobe
"""
import subprocess
import sys
import os
import shutil

def main():
    print("=" * 60)
    print("  🎬 DynamicMode — One-Click Setup")
    print("=" * 60)

    # 1. Install Python packages
    print("\n[1/3] Installing Python packages...")
    req_file = os.path.join(os.path.dirname(__file__), 'requirements.txt')
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-r', req_file])
        print("  ✅ All Python packages installed")
    except subprocess.CalledProcessError as e:
        print(f"  ❌ pip install failed: {e}")
        print("  Try manually: pip install flask opencv-python numpy scenedetect Pillow")

    # 2. Check FFmpeg
    print("\n[2/3] Checking FFmpeg...")
    ffmpeg_ok = shutil.which('ffmpeg') is not None
    ffprobe_ok = shutil.which('ffprobe') is not None
    if ffmpeg_ok and ffprobe_ok:
        try:
            ver = subprocess.check_output(['ffmpeg', '-version'], universal_newlines=True).split('\n')[0]
            print(f"  ✅ FFmpeg found: {ver}")
        except Exception:
            print("  ✅ FFmpeg found")
    else:
        print("  ⚠️ FFmpeg/FFprobe NOT FOUND in PATH!")
        print("  Download from: https://ffmpeg.org/download.html")
        print("  Or: winget install FFmpeg")
        print("  Make sure ffmpeg.exe and ffprobe.exe are in your PATH")

    # 3. Create output directories
    print("\n[3/3] Creating output directories...")
    dirs = [
        os.path.join(os.path.dirname(__file__), 'outputs'),
        os.path.join(os.path.dirname(__file__), 'outputs', 'dynamic'),
    ]
    for d in dirs:
        os.makedirs(d, exist_ok=True)
        print(f"  📁 {d}")

    print("\n" + "=" * 60)
    print("  ✅ Setup Complete!")
    print("  Run: python app.py")
    print("  Open: http://127.0.0.1:5005")
    print("=" * 60)

if __name__ == '__main__':
    main()
