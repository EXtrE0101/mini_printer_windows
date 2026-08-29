import os
import sys
import subprocess
import shutil
import zipfile
import urllib.request

REPO_PATH = r"C:\Users\THOMSON\Desktop\My_projects\bt_printer"
MINGIT_DIR = r"C:\Users\THOMSON\AppData\Local\Programs\MinGit"
GIT_EXE = os.path.join(MINGIT_DIR, "cmd", "git.exe")

def ensure_git():
    if os.path.exists(GIT_EXE):
        return GIT_EXE
    
    # Check standard locations
    std_paths = [
        r"C:\Program Files\Git\cmd\git.exe",
        r"C:\Program Files (x86)\Git\cmd\git.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Git\cmd\git.exe")
    ]
    for p in std_paths:
        if os.path.exists(p):
            return p

    print("[*] Downloading portable Git...")
    url = "https://github.com/git-for-windows/git/releases/download/v2.44.0.windows.1/MinGit-2.44.0-64-bit.zip"
    zip_path = os.path.join(REPO_PATH, "mingit_temp.zip")
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req) as resp, open(zip_path, 'wb') as out:
        shutil.copyfileobj(resp, out)
    
    print("[+] Extracting Git...")
    os.makedirs(MINGIT_DIR, exist_ok=True)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        zf.extractall(MINGIT_DIR)
    if os.path.exists(zip_path):
        os.remove(zip_path)
    return GIT_EXE

git = ensure_git()
print(f"[+] Using Git executable: {git}")

def run_git(args):
    cmd = [git] + args
    print(f">> git {' '.join(args)}")
    res = subprocess.run(cmd, cwd=REPO_PATH, capture_output=True, text=True)
    if res.stdout:
        print(res.stdout.strip())
    if res.stderr:
        print(res.stderr.strip())
    return res.returncode

# 1. Update .gitignore to include WalkPrint_Studio.exe if requested, or keep it clean
# 2. Stage all files & folders
run_git(["init"])
run_git(["config", "user.name", "EXtrE0101"])
run_git(["config", "user.email", "user@users.noreply.github.com"])
run_git(["remote", "remove", "origin"])
run_git(["remote", "add", "origin", "git@github.com:EXtrE0101/mini_printer_windows.git"])
run_git(["branch", "-M", "main"])
run_git(["add", "-A"])
run_git(["status"])
run_git(["commit", "-m", "Initial commit: WalkPrint Studio for Windows (Complete Source & App)"])

print("\n--- Pushing to git@github.com:EXtrE0101/mini_printer_windows.git ---")
res = run_git(["push", "-u", "origin", "main", "--force"])

if res != 0:
    print("\n[INFO] If SSH authentication is needed or prompted:")
    print("       You can also push via HTTPS:")
    print("       git remote set-url origin https://github.com/EXtrE0101/mini_printer_windows.git")
    print("       git push -u origin main")
