"""
Launch-time update check -- launch.bat runs this before the app starts.

Compares version.txt in this install with the one on GitHub. If they differ,
asks "update now?"; on Yes it copies the latest code over this install (venv,
models, Working Models photos, settings and the Kinetix key are not in git,
so the download doesn't contain them and they stay as they are), then re-runs
setup.ps1 for any new dependencies or model files.

Maintainers: bump version.txt on main to make every install offer the update
on its next launch. Commits that don't touch version.txt prompt nobody.

Any failure (offline, GitHub down, a crash here) just starts the current
version: an update check must never stop the app from starting.
"""

import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

REPO = "wooshdigital/Deep-Live-Cam"
REF = os.environ.get("DLC_REF", "main")  # lets a maintainer test a branch
ROOT = os.path.dirname(os.path.abspath(__file__))


def fetch(url, timeout):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read()


def local_version():
    try:
        with open(os.path.join(ROOT, "version.txt")) as f:
            return f.read().strip()
    except OSError:
        return ""


def ask(current, new):
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)  # don't open hidden behind the console
    try:
        return messagebox.askyesno(
            "Deep-Live-Cam update",
            f"A new version of Deep-Live-Cam is available ({new}).\n"
            f"You have {current or 'an older version'}.\n\n"
            "Update now? It takes a few minutes, then the app starts.",
            parent=root,
        )
    finally:
        root.destroy()


def update():
    with tempfile.TemporaryDirectory() as tmp:
        zpath = os.path.join(tmp, "dlc.zip")
        with open(zpath, "wb") as f:
            f.write(fetch(f"https://api.github.com/repos/{REPO}/zipball/{REF}", timeout=300))
        with zipfile.ZipFile(zpath) as zf:
            zf.extractall(tmp)
        # the zipball holds one wooshdigital-Deep-Live-Cam-<sha> folder
        src = next(e.path for e in os.scandir(tmp) if e.is_dir())
        # shortcut: copies new/changed files only, never deletes files removed
        # from the repo; fine while removed files are harmless leftovers.
        shutil.copytree(src, ROOT, dirs_exist_ok=True)
    return subprocess.call(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(ROOT, "setup.ps1")],
        cwd=ROOT,
    )


def main():
    if os.path.isdir(os.path.join(ROOT, ".git")):
        return  # a developer checkout updates with git, not this
    current = local_version()
    try:
        new = fetch(f"https://raw.githubusercontent.com/{REPO}/refs/heads/{REF}/version.txt", timeout=5).decode().strip()
    except Exception:
        return  # offline or GitHub unreachable: start the current version
    if not new or new == current or not ask(current, new):
        return
    print(f"Updating Deep-Live-Cam to {new}...")
    try:
        if update() != 0:
            print("Setup reported a problem during the update (see above). Starting the app anyway.")
    except Exception as e:
        print(f"Update failed ({e}). Starting the current version.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # never block the launch
        print(f"Update check skipped: {e}")
