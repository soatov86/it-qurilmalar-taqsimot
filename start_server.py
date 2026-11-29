"""Serverni fon rejimida ishga tushiradi (Windows va Linux).

Jarayon terminal yopilganda ham ishlayveradi. Log: server.log, PID: server.pid
Argumentlar run.py ga uzatiladi, masalan:  python start_server.py --ssl --host 0.0.0.0
To'xtatish:  python stop_server.py
"""
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))

log = open(os.path.join(BASE, "server.log"), "w", encoding="utf-8")
kwargs = {"cwd": BASE, "stdout": log, "stderr": subprocess.STDOUT, "stdin": subprocess.DEVNULL}
if os.name == "nt":
    DETACHED_PROCESS = 0x00000008
    CREATE_NEW_PROCESS_GROUP = 0x00000200
    kwargs["creationflags"] = DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
else:
    kwargs["start_new_session"] = True  # terminal yopilganda ham to'xtamaydi

proc = subprocess.Popen([sys.executable, os.path.join(BASE, "run.py"), *sys.argv[1:]], **kwargs)
with open(os.path.join(BASE, "server.pid"), "w") as f:
    f.write(str(proc.pid))
print(f"Server ishga tushdi! PID: {proc.pid}")
print("Log:", os.path.join(BASE, "server.log"))
