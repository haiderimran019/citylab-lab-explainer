# The whole app in one container: docker build -t citylab . && docker run -p 8000:8000 citylab
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY api/ api/
COPY backend/app/ backend/app/
COPY data/lab_reports/ data/lab_reports/
COPY --from=web /web/dist/ frontend/dist/
RUN useradd --create-home app && mkdir -p backend/logs && chown app backend/logs
USER app
EXPOSE 8000
HEALTHCHECK CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=3)"]
CMD ["uvicorn", "api.index:app", "--host", "0.0.0.0", "--port", "8000"]
