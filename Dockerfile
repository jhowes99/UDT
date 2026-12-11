# Forge (formerly UDT Studio). Python standard library only, plus git for commits and
# Tesseract/Poppler for reading register maps (the same script as ocr/).
FROM python:3.12-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends git tesseract-ocr tesseract-ocr-eng poppler-utils \
 && rm -rf /var/lib/apt/lists/* \
 && git config --system --add safe.directory /app \
 && git config --system core.autocrlf true \
 && git config --system core.filemode false

COPY ocr/extract.py /opt/dcstudio-ocr/extract.py
RUN useradd --create-home --uid 10001 studio
USER studio
WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    FORGE_HOST=0.0.0.0 \
    FORGE_OCR_COMMAND="python /opt/dcstudio-ocr/extract.py"

EXPOSE 8420
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8420/api/v1/workspace', timeout=4)"
CMD ["python", "-m", "dcstudio.server"]
