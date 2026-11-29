# IT Qurilmalar Taqsimot Tizimi — Docker image
#
#   docker compose up -d                 -> http://localhost:8000
#   HTTPS (443):  docker compose -f docker-compose.yml -f docker-compose.https.yml up -d
#
# Baza, sessiya kaliti va sertifikatlar /data papkasida (volume) saqlanadi.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Tashkent \
    DATA_DIR=/data \
    HOST=0.0.0.0 \
    PORT=8000 \
    IN_DOCKER=1

# tzdata — sana/vaqtlar mahalliy vaqt zonasida yozilishi uchun
RUN apt-get update \
    && apt-get install -y --no-install-recommends tzdata \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY run.py copy_db.py ./
COPY app ./app
COPY templates ./templates
COPY static ./static

# root bo'lmagan foydalanuvchi; /data unga tegishli (named volume shu egalikni oladi)
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /data \
    && chown appuser:appuser /data
USER appuser

VOLUME ["/data"]
EXPOSE 8000 8443 8080

# Sog'liqni tekshirish: login sahifasi javob beryaptimi (HTTP yoki HTTPS)
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os,ssl,urllib.request as u; s=os.environ.get('SSL','').lower() in ('1','true','yes','on','ha'); u.urlopen(('https' if s else 'http')+'://127.0.0.1:'+os.environ.get('PORT','8000')+'/login', timeout=4, context=ssl._create_unverified_context() if s else None)" || exit 1

CMD ["python", "run.py"]
