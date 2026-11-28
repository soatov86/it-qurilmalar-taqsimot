"""Serverni detached (ajratilgan) background jarayon sifatida ishga tushiradi.
Jarayon terminal yopilganda ham tirik qoladi. Log: server.log, PID: server.pid"""
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200

log = open(os.path.join(BASE, "server.log"), "w", encoding="utf-8")
proc = subprocess.Popen(
    [sys.executable, os.path.join(BASE, "run.py")],
    cwd=BASE,
    stdout=log,
    stderr=subprocess.STDOUT,
    creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
)
with open(os.path.join(BASE, "server.pid"), "w") as f:
    f.write(str(proc.pid))
print(f"Server ishga tushdi! PID: {proc.pid}")
print("Log:", os.path.join(BASE, "server.log"))
