"""Build the portable app for the current OS with PyInstaller.

    pip install pyinstaller
    python packaging/build.py

Output: dist/SolarTroubleshooter.exe (Windows) or dist/SolarTroubleshooter/ (Linux; wrap with packaging/appimage.sh).
"""
import os
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEP = os.pathsep  # PyInstaller's --add-data uses ';' on Windows and ':' elsewhere

data = [("docs/demo/*.pdf", "docs/demo"), ("eval/questions.jsonl", "eval"), ("src/ui.html", "src")]
args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--name", "SolarTroubleshooter",
        "--paths", "src", "--distpath", "dist", "--workpath", "build"]
for src, dest in data:
    args += ["--add-data", f"{src}{SEP}{dest}"]

if platform.system() == "Windows":
    args += ["--onefile", "--icon", "packaging/icon.ico"]   # one portable .exe
else:
    args += ["--onedir"]                                    # folder that appimage.sh turns into an AppImage
args.append("src/app.py")

print(" ".join(args))
subprocess.run(args, cwd=ROOT, check=True)
