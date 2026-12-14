# Q-AGENT: one container = FastAPI backend + built React frontend (same origin, no CORS needed).
# Expected repo layout:   ./backend  ./tests  ./requirements.txt  ./frontend (M4's Vite app)
# Works on Hugging Face Spaces (Docker SDK, port 7860), Render, Railway, Fly.io.
#
#   docker build -t qagent .
#   docker run -p 7860:7860 -e GEMINI_API_KEY=... -e GEMINI_MODEL=... qagent
#
ARG PYTHON_VERSION=3.12

FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:${PYTHON_VERSION}-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=7860 STATIC_DIR=/app/static
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend ./backend
COPY --from=web /web/dist ./static
RUN useradd -m appuser && chown -R appuser /app
USER appuser
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/api/health')"
CMD ["sh", "-c", "uvicorn backend.api:app --host 0.0.0.0 --port ${PORT} --workers 1"]
