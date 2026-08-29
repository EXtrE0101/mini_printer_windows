import shutil
import os

src = os.path.join("dist", "WalkPrint_Studio.exe")
dst = "WalkPrint_Studio.exe"

if os.path.exists(src):
    shutil.copy(src, dst)
    print(f"[+] Successfully copied {src} to {dst} ({os.path.getsize(dst) / (1024*1024):.1f} MB)")
else:
    print(f"[-] {src} not found")
