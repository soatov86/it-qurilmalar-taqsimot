"""Fon rejimidagi serverni to'xtatadi (server.pid dan o'qib) — Windows va Linux."""
import os
import signal
import subprocess

BASE = os.path.dirname(os.path.abspath(__file__))
pid_file = os.path.join(BASE, "server.pid")

if not os.path.exists(pid_file):
    print("server.pid topilmadi - server fon rejimida ishga tushirilmagan")
else:
    with open(pid_file) as f:
        pid = f.read().strip()
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", pid], capture_output=True)
    else:
        try:
            os.killpg(int(pid), signal.SIGTERM)  # start_new_session bilan ochilgan butun guruh
        except ProcessLookupError:
            pass
        except PermissionError:
            os.kill(int(pid), signal.SIGTERM)
    os.remove(pid_file)
    print(f"Server (PID {pid}) to'xtatildi")
