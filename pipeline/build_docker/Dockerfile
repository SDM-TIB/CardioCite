FROM python:3.12-slim AS base
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pipeline/ pipeline/
COPY retrieval/ retrieval/
ENTRYPOINT ["python", "-m", "pipeline.run"]

FROM base AS pages
RUN pip install --no-cache-dir -r pipeline/pages/requirements.txt -r pipeline/captions/requirements.txt
CMD ["pages"]

FROM base AS ocr
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libgl1 libglib2.0-0 libgomp1 git && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r pipeline/ocr/requirements.txt
CMD ["ocr"]

FROM base AS embeddings
ENV HF_HUB_DISABLE_TELEMETRY=1
RUN pip install --no-cache-dir torch torchvision -r pipeline/embeddings/requirements.txt
CMD ["embeddings"]
