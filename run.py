"""IT Qurilmalar Taqsimot Tizimi — serverni ishga tushirish (Windows va Linux).

Eng oddiy:            python run.py                 -> http://127.0.0.1:8000
Tarmoqda (LAN):       python run.py --host 0.0.0.0
HTTPS (443-port):     python run.py --ssl           -> https://..., sertifikat bo'lmasa avtomatik yaratiladi
O'z sertifikatingiz:  python run.py --ssl --cert server.crt --key server.key
HTTP -> HTTPS:        python run.py --ssl --redirect-http   (80-portdan 443 ga yo'naltirish)

Barcha sozlamalarni .env faylida ham berish mumkin (.env.example ga qarang).
Buyruq qatoridagi argumentlar .env dagidan ustun turadi.
"""
import argparse
import ipaddress
import os
import shutil
import socket
import subprocess
import sys
import threading
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))


def cert_dir() -> str:
    """Avtomatik sertifikatlar papkasi: DATA_DIR/certs (Docker'da /data/certs) yoki loyiha/certs."""
    return os.path.join(os.environ.get("DATA_DIR") or BASE, "certs")


# ---------- .env ----------
def load_env(path: str) -> None:
    """Oddiy .env o'qish (KEY=VALUE). Muhitda allaqachon bor qiymatlar ustun turadi."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def env_bool(name: str, default: bool = False) -> bool:
    v = os.environ.get(name)
    if v is None or v.strip() == "":
        return default
    return v.strip().lower() in ("1", "true", "yes", "on", "ha")


# ---------- Tarmoq ----------
def primary_ip():
    """Asosiy tarmoq IP manzili (standart marshrut qaysi adapterdan o'tsa) yoki None."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))  # paket yuborilmaydi — faqat marshrut tanlanadi
        ip = s.getsockname()[0]
        s.close()
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


def lan_ips() -> list:
    """Kompyuterning tarmoqdagi barcha IP manzillari (sertifikat uchun)."""
    ips = set()
    p = primary_ip()
    if p:
        ips.add(p)
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.add(ip)
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith("127."))


def check_port(host: str, port: int) -> None:
    """Port bo'shligini va unga ruxsat borligini oldindan tekshirib, tushunarli xabar beradi."""
    bind_host = "0.0.0.0" if host in ("0.0.0.0", "") else host
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if os.name != "nt":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((bind_host, port))
    except PermissionError:
        print(f"\nXATO: {port}-portni ochishga ruxsat yo'q.")
        if os.name != "nt" and port < 1024:
            py = os.path.realpath(sys.executable)
            print("Linux'da 1024 dan kichik portlar uchun quyidagilardan birini qiling:")
            print(f"  1) Python'ga ruxsat bering (bir marta):  sudo setcap 'cap_net_bind_service=+ep' {py}")
            print("  2) systemd xizmati sifatida ishga tushiring (deploy/it-qurilmalar.service)")
            print("  3) Boshqa port ishlating, masalan:  ./start.sh --ssl --port 8443")
        sys.exit(1)
    except OSError:
        print(f"\nXATO: {port}-port band - boshqa dastur ishlatmoqda (yoki server allaqachon ishlayapti).")
        print("Boshqa port tanlang, masalan:  --port 8080")
        sys.exit(1)
    finally:
        s.close()


# ---------- Sertifikat ----------
def ensure_self_signed_cert() -> tuple:
    """certs/ ichida o'z-o'zidan imzolangan sertifikat; yo'q bo'lsa yaratadi.

    Avval `cryptography` kutubxonasi, u bo'lmasa `openssl` buyrug'i ishlatiladi.
    """
    cdir = cert_dir()
    cert = os.path.join(cdir, "selfsigned.crt")
    key = os.path.join(cdir, "selfsigned.key")
    if os.path.exists(cert) and os.path.exists(key):
        return cert, key
    os.makedirs(cdir, exist_ok=True)
    hostname = socket.gethostname()
    names = {"localhost", hostname}
    ips = ["127.0.0.1"] + lan_ips()
    # SSL_HOSTS — sertifikatga qo'shimcha nom/IP'lar (vergul bilan), masalan Docker'da
    # server kompyuterning tarmoq IP'si:  SSL_HOSTS=192.168.1.10,it.example.local
    for item in (os.environ.get("SSL_HOSTS") or "").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            ipaddress.ip_address(item)
            if item not in ips:
                ips.append(item)
        except ValueError:
            names.add(item)
    names = sorted(names)
    print("O'z-o'zidan imzolangan SSL sertifikat yaratilmoqda:", ", ".join(names + ips))
    try:
        _cert_with_cryptography(cert, key, hostname, names, ips)
    except ImportError:
        _cert_with_openssl(cert, key, hostname, names, ips)
    try:
        os.chmod(key, 0o600)
    except OSError:
        pass
    return cert, key


def _cert_with_cryptography(cert_path, key_path, cn, names, ips):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, cn),
                         x509.NameAttribute(NameOID.ORGANIZATION_NAME, "IT Qurilmalar Taqsimot Tizimi")])
    san = [x509.DNSName(n) for n in names] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject).issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=825))
        .add_extension(x509.SubjectAlternativeName(san), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    with open(key_path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
                                  serialization.NoEncryption()))
    with open(cert_path, "wb") as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))


def _find_openssl():
    exe = shutil.which("openssl")
    if exe:
        return exe
    for p in (r"C:\Program Files\Git\usr\bin\openssl.exe", r"C:\Program Files (x86)\Git\usr\bin\openssl.exe"):
        if os.path.exists(p):
            return p
    return None


def _cert_with_openssl(cert_path, key_path, cn, names, ips):
    exe = _find_openssl()
    if not exe:
        print("\nXATO: sertifikat yaratib bo'lmadi - `cryptography` kutubxonasi ham, `openssl` ham topilmadi.")
        print("Yechim:  python -m pip install cryptography   (yoki start.bat / start.sh orqali ishga tushiring)")
        sys.exit(1)
    san = ",".join([f"DNS:{n}" for n in names] + [f"IP:{i}" for i in ips])
    cmd = [exe, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-sha256", "-days", "825",
           "-keyout", key_path, "-out", cert_path,
           "-subj", f"/CN={cn}/O=IT Qurilmalar Taqsimot Tizimi",
           "-addext", f"subjectAltName={san}"]
    env = dict(os.environ, MSYS_NO_PATHCONV="1")  # Git Bash openssl'i "/CN=..." ni yo'l deb o'zgartirmasin
    r = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if r.returncode != 0:
        print("\nXATO: openssl sertifikat yarata olmadi:\n" + r.stderr.strip())
        sys.exit(1)


# ---------- HTTP -> HTTPS yo'naltirish ----------
def start_redirect_server(host: str, http_port: int, https_port: int) -> None:
    """Fon oqimida kichik HTTP server: har qanday so'rovni HTTPS manziliga yo'naltiradi."""
    import uvicorn

    async def redirect_app(scope, receive, send):
        if scope["type"] != "http":
            return
        headers = dict(scope.get("headers") or [])
        h = headers.get(b"host", b"localhost").decode("latin-1").split(":")[0]
        port = "" if https_port == 443 else f":{https_port}"
        path = scope.get("raw_path", scope["path"].encode()).decode("latin-1")
        qs = scope.get("query_string", b"").decode("latin-1")
        location = f"https://{h}{port}{path}" + (f"?{qs}" if qs else "")
        await send({"type": "http.response.start", "status": 301,
                    "headers": [(b"location", location.encode("latin-1")), (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})

    check_port(host, http_port)
    server = uvicorn.Server(uvicorn.Config(redirect_app, host=host, port=http_port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()


def enable_console_colors():
    """Windows konsolida rangli loglar ko'rinishi uchun ANSI (VT) rejimini yoqadi.

    Eski cmd.exe oynasida bu rejim o'chiq bo'lsa, loglarda "←[32mINFO←[0m" kabi
    tushunarsiz belgilar chiqadi. Yoqib bo'lmasa — ranglar o'chiriladi (False).
    Linux/macOS'da None — uvicorn o'zi aniqlaydi.
    """
    if os.name != "nt":
        return None
    if not sys.stdout.isatty():
        return False  # faylga yozilayotgan log — ranglar kerak emas
    try:
        import ctypes
        from ctypes import wintypes
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = wintypes.DWORD()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        if mode.value & ENABLE_VIRTUAL_TERMINAL_PROCESSING:
            return True
        return bool(kernel32.SetConsoleMode(handle, mode.value | ENABLE_VIRTUAL_TERMINAL_PROCESSING))
    except Exception:
        return False


# ---------- Asosiy ----------
def main() -> None:
    load_env(os.path.join(BASE, ".env"))
    p = argparse.ArgumentParser(description="IT Qurilmalar Taqsimot Tizimi serveri")
    p.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"),
                   help="tinglash manzili: 127.0.0.1 — faqat shu kompyuter, 0.0.0.0 — tarmoqdagi barcha kompyuterlar")
    p.add_argument("--port", type=int, default=int(os.environ["PORT"]) if os.environ.get("PORT") else None,
                   help="port (standart: 8000, --ssl bilan 443)")
    p.add_argument("--ssl", action="store_true", default=env_bool("SSL"), help="HTTPS rejimi")
    p.add_argument("--cert", default=os.environ.get("SSL_CERT"), help="SSL sertifikat fayli (.crt / .pem)")
    p.add_argument("--key", default=os.environ.get("SSL_KEY"), help="SSL kalit fayli (.key)")
    p.add_argument("--redirect-http", action="store_true", default=env_bool("REDIRECT_HTTP"),
                   help="HTTP so'rovlarni HTTPS ga yo'naltirish (--http-port dan)")
    p.add_argument("--http-port", type=int, default=int(os.environ.get("HTTP_PORT") or 80),
                   help="yo'naltirish uchun HTTP port (standart: 80)")
    args = p.parse_args()

    if (args.cert or args.key) and not args.ssl:
        args.ssl = True
    port = args.port or (443 if args.ssl else 8000)

    cert = key = None
    if args.ssl:
        if args.cert or args.key:
            if not (args.cert and args.key):
                p.error("--cert va --key ikkalasi birga berilishi kerak")
            for f in (args.cert, args.key):
                if not os.path.exists(f):
                    p.error(f"fayl topilmadi: {f}")
            cert, key = args.cert, args.key
        else:
            cert, key = ensure_self_signed_cert()

    # PUBLIC_PORT — tashqaridan ko'rinadigan port (Docker: konteynerdagi 8443 -> hostdagi 443).
    # Yo'naltirish manzili va konsoldagi havolalar shu port bilan yoziladi.
    public_port = int(os.environ.get("PUBLIC_PORT") or port)
    in_docker = os.path.exists("/.dockerenv") or env_bool("IN_DOCKER")

    check_port(args.host, port)
    if args.ssl and args.redirect_http:
        start_redirect_server(args.host, args.http_port, public_port)

    scheme = "https" if args.ssl else "http"
    suffix = "" if (args.ssl and public_port == 443) or (not args.ssl and public_port == 80) else f":{public_port}"
    other_ips = []
    if in_docker:
        hosts = ["localhost"]  # konteyner ichki IP'lari tashqaridan ochilmaydi
    elif args.host in ("127.0.0.1", "localhost"):
        hosts = ["127.0.0.1"]
    elif args.host in ("0.0.0.0", ""):
        main_ip = primary_ip()
        hosts = ["localhost"] + ([main_ip] if main_ip else [])
        # Virtual adapterlar (WSL, VirtualBox, VMware) manzillari — alohida, qisqa qatorda
        other_ips = [ip for ip in lan_ips() if ip != main_ip]
    else:
        hosts = [args.host]
    use_colors = enable_console_colors()
    print("=" * 60)
    print("  IT Qurilmalar Taqsimot Tizimi")
    print(f"  Shu kompyuterda:             {scheme}://{hosts[0]}{suffix}")
    for h in hosts[1:]:
        print(f"  Tarmoqdagi kompyuterlardan:  {scheme}://{h}{suffix}")
    if other_ips:
        print("  (boshqa adapterlar: " + ", ".join(other_ips) + ")")
    if args.ssl and args.redirect_http:
        print(f"  HTTP ({args.http_port}-port) -> HTTPS ga yo'naltiriladi")
    if args.ssl and not args.cert:
        print("  Sertifikat o'z-o'zidan imzolangan: brauzer ogohlantirsa,")
        print("  \"Kengaytirilgan\" -> \"Saytga o'tish\" ni bosing (yoki haqiqiy sertifikat bering).")
    if args.host in ("127.0.0.1", "localhost") and not in_docker:
        print("  Faqat shu kompyuterdan ochiladi. Tarmoq uchun:  --host 0.0.0.0")
    if os.environ.get("DATABASE_URL"):
        from app.database import database_label
        print(f"  Baza: {database_label()}")
    print("  Birinchi kirish: admin / admin  (yoki .env dagi ADMIN_PASSWORD)")
    print("  To'xtatish: Ctrl+C")
    print("=" * 60, flush=True)

    import uvicorn
    os.chdir(BASE)
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=port,
        ssl_certfile=cert,
        ssl_keyfile=key,
        proxy_headers=True,
        forwarded_allow_ips=os.environ.get("FORWARDED_ALLOW_IPS", "127.0.0.1"),
        log_level=os.environ.get("LOG_LEVEL", "info"),
        use_colors=use_colors,
    )


if __name__ == "__main__":
    main()
