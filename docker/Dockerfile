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
ENV PYTHONUNBUFFERED=1
EXPOSE 8765
CMD ["python", "-m", "uvicorn", "polaris.api:app", "--host", "0.0.0.0", "--port", "8765"]
