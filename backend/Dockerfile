FROM python@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg poppler-utils tesseract-ocr tesseract-ocr-eng tesseract-ocr-tel libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 fonts-noto-core fonts-noto-extra ca-certificates && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.12.7
WORKDIR /srv/backend
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY app ./app
RUN useradd -m -u 10001 dealpilot && mkdir -p /var/lib/celery && chown dealpilot /var/lib/celery
USER dealpilot
ENV PATH="/srv/backend/.venv/bin:$PATH" PYTHONUNBUFFERED=1 LANGGRAPH_STRICT_MSGPACK=true
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
