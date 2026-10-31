# Build context is the REPOSITORY ROOT (the image needs both backend/ and ml/):
#   docker build -f backend/Dockerfile -t satark-backend .
# WITH_MEDIA=true adds OCR, audio transcription and language ID (torch CPU, tesseract, ffmpeg, fastText).
# Set it to false for a small text/URL/email image.

FROM python:3.13-slim AS build
ARG WITH_MEDIA=true
RUN apt-get update && apt-get install -y --no-install-recommends build-essential \
    && rm -rf /var/lib/apt/lists/*
RUN python -m venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
COPY backend/requirements.txt /tmp/backend.txt
COPY ml/requirements.txt /tmp/ml.txt
COPY ml/requirements-media.txt /tmp/media.txt
RUN pip install -r /tmp/backend.txt -r /tmp/ml.txt
# CPU-only torch first, so the media requirements do not pull the multi-gigabyte CUDA build.
# fastText's C++ source lacks <cstdint>, which current GCC no longer includes implicitly.
RUN if [ "$WITH_MEDIA" = "true" ]; then \
      pip install torch==2.13.0 --index-url https://download.pytorch.org/whl/cpu \
      && CXXFLAGS="-include cstdint" pip install -r /tmp/media.txt; \
    fi

FROM python:3.13-slim
ARG WITH_MEDIA=true
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 $( [ "$WITH_MEDIA" = "true" ] && echo "tesseract-ocr ffmpeg" ) \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --system --uid 10001 --no-create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /data/uploads && chown appuser /data/uploads
COPY --from=build /opt/venv /opt/venv
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    HF_HOME=/tmp/hf TRANSFORMERS_OFFLINE=1 HF_HUB_OFFLINE=1 \
    ML_SOURCE_DIR=/srv/ml ML_RESOURCES_DIR=/resources UPLOAD_DIR=/data/uploads
WORKDIR /srv
# The model bundles pin the SHA-256 of these source files, so they are copied unchanged.
COPY ml/src ml/src
COPY backend/app backend/app
WORKDIR /srv/backend
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live',timeout=4).status==200 else 1)"
# One worker: login lockout and the job dispatcher keep state in the process.
# --proxy-headers makes the rate limiter see the real client address behind nginx.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
