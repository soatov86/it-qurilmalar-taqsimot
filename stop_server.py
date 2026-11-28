"""Server jarayonini to'xtatadi (server.pid dan o'qib)."""
import os
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
pid_file = os.path.join(BASE, "server.pid")

if not os.path.exists(pid_file):
    print("server.pid topilmadi — server ishlayotgan bo'lishi kerak")
else:
    with open(pid_file) as f:
        pid = f.read().strip()
    subprocess.run(["taskkill", "/F", "/T", "/PID", pid], capture_output=True)
    print(f"Server (PID {pid}) to'xtatildi")
