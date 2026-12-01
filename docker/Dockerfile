FROM node:22-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
COPY pyproject.toml ./
COPY polaris/ polaris/
RUN pip install --no-cache-dir .
COPY configs/ configs/
COPY data/ data/
COPY --from=frontend /build/dist frontend/dist
RUN useradd --system --uid 10001 --no-create-home polaris
USER polaris
ENV PYTHONUNBUFFERED=1
EXPOSE 8765
HEALTHCHECK --interval=30s --timeout=3s --start-period=15s \
  CMD python -c "from urllib.request import urlopen; urlopen('http://127.0.0.1:8765/health', timeout=2).close()"

CMD ["python", "-m", "uvicorn", "polaris.api:app", "--host", "0.0.0.0", "--port", "8765", "--limit-concurrency", "32"]
