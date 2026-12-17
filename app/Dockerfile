FROM node:22-bookworm-slim AS ui
WORKDIR /build/app/chat
COPY app/chat/ ./
RUN npm ci && npm run build

FROM python:3.12-slim-bookworm AS runtime
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HOME=/tmp OMP_THREAD_LIMIT=1
COPY harness/requirements.lock.txt harness/requirements-vertex.txt harness/
RUN pip install --no-cache-dir -r harness/requirements-vertex.txt && python -c "from qwen_agent.agents import FnCallAgent; import google.auth, starlette, uvicorn"
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng tesseract-ocr && rm -rf /var/lib/apt/lists/*

FROM runtime AS web
ENV PYTHONPATH=/app/harness:/app
COPY harness/ harness/
COPY pipeline/__init__.py pipeline/corpus.py pipeline/
COPY pipeline/ocr/__init__.py pipeline/ocr/blocks.py pipeline/ocr/otsl_tables.py pipeline/ocr/
RUN pip install --no-cache-dir beautifulsoup4==4.15.0 markdownify==1.2.4
COPY pipeline/pages/documents.csv pipeline/pages/
COPY app/*.py app/
COPY app/web/ app/web/
COPY --from=ui /build/app/web/ app/web/
USER 1000:1000
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8080/health',timeout=4)"
CMD ["python", "-m", "app.start"]
