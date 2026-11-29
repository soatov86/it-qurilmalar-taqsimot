#!/usr/bin/env sh
# ============================================================
#  IT Qurilmalar Taqsimot Tizimi - Linux / macOS'da ishga tushirish
#  ./start.sh [--ssl] [--host 0.0.0.0] [--port 8080]
#  Birinchi marta: virtual muhit (.venv) yaratiladi va kutubxonalar o'rnatiladi.
# ============================================================
set -e
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
if ! command -v "$PY" >/dev/null 2>&1; then
    echo "XATO: python3 topilmadi. O'rnating, masalan: sudo apt install python3 python3-venv"
    exit 1
fi

if [ ! -x .venv/bin/python ]; then
    echo "[1/2] Virtual muhit yaratilmoqda (.venv)..."
    if ! "$PY" -m venv .venv; then
        echo "XATO: venv yaratib bo'lmadi. Debian/Ubuntu: sudo apt install python3-venv"
        rm -rf .venv
        exit 1
    fi
fi

# Kutubxonalar faqat requirements.txt o'zgarganda qayta o'rnatiladi
if ! cmp -s requirements.txt .venv/requirements.installed; then
    echo "[2/2] Kutubxonalar o'rnatilmoqda (bir marta, internet kerak)..."
    .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt
    cp requirements.txt .venv/requirements.installed
fi

exec .venv/bin/python run.py "$@"
