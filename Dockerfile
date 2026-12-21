# One container: builds the web app, then serves it and the API from a single process.
FROM node:22-alpine AS web
WORKDIR /w/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
RUN pip install --no-cache-dir uv
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/app ./app
COPY backend/fixtures/sample.json ./fixtures/sample.json
COPY --from=web /w/frontend/dist /app/frontend/dist
ENV WINGDROP_HOSTED=1 PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips=*"]
