FROM python:3.12-slim-bookworm

RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng poppler-utils \
 && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 10001 ocr
COPY extract.py /opt/dcstudio-ocr/extract.py
USER ocr
WORKDIR /home/ocr

ENTRYPOINT ["python", "/opt/dcstudio-ocr/extract.py"]
